from __future__ import annotations

import shlex
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from atrox.application.dto import ExecutionPlan, ExecutionRequest
from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.entities import ExecutionProfile, ExecutionRecord, ParameterKind, ResultField, Tool
from atrox.domain.errors import (
    ConfirmationRequiredError,
    EntityNotFoundError,
    ExecutionBlockedError,
    PathOutsideRootError,
)
from atrox.domain.ports import (
    CancellationToken,
    Clock,
    CommandSpec,
    EnvironmentProvider,
    ExecutionLogStore,
    FileHasher,
    LaunchResolver,
    OutputSink,
    PathInspector,
    PrivilegeInspector,
    ProcessRunner,
    ResultFileStore,
    UnitOfWork,
)
from atrox.domain.services import (
    PathArgument,
    SecretRedactor,
    bind_arguments,
    ensure_within,
    parse_result,
)
from atrox.domain.value_objects import (
    MAX_RESULT_BYTES,
    RESULT_FILE_VARIABLE,
    AuditEventType,
    ExecutionStatus,
    OutputStream,
    ResultStatus,
    RiskLevel,
    SemanticVersion,
)

MAX_ARGUMENTS = 128
MAX_ARGUMENT_LENGTH = 4_096


class ExecutionService:
    def __init__(
        self,
        *,
        session: Session,
        settings: SettingsStore,
        runner: ProcessRunner,
        resolver: LaunchResolver,
        environment: EnvironmentProvider,
        privileges: PrivilegeInspector,
        hasher: FileHasher,
        paths: PathInspector,
        logs: ExecutionLogStore,
        results: ResultFileStore,
        redactor: SecretRedactor,
        clock: Clock,
        audit: AuditService,
        app_version: SemanticVersion,
    ) -> None:
        self._session = session
        self._settings = settings
        self._runner = runner
        self._resolver = resolver
        self._environment = environment
        self._privileges = privileges
        self._hasher = hasher
        self._paths = paths
        self._logs = logs
        self._results = results
        self._redactor = redactor
        self._clock = clock
        self._audit = audit
        self._app_version = app_version

    def plan(self, request: ExecutionRequest) -> ExecutionPlan:
        with self._session.unit_of_work() as uow:
            tool = uow.tools.get(request.tool_id)
            if tool is None:
                raise EntityNotFoundError("Ferramenta", request.tool_id)
            profile = self._resolve_profile(uow, tool)
        blockers: list[str] = []
        warnings: list[str] = []
        arguments = self._bound_arguments(tool, request, blockers)
        blockers.extend(self._argument_blockers(arguments))
        blockers.extend(self._profile_request_blockers(tool, request.profile_id))
        blockers.extend(self._policy_blockers(tool, profile))
        command = None
        if not blockers and profile is not None:
            command = self._build_command(tool, profile, arguments, blockers)
        if profile is not None and profile.runs_on_host:
            warnings.append("A execução ocorrerá diretamente no host, sem isolamento de sistema de arquivos ou rede")
        if tool.risk_level.weight >= RiskLevel.HIGH.weight:
            warnings.append(f"Nível de risco estimado: {tool.risk_level.value}")
        return ExecutionPlan(
            request=request,
            tool=tool,
            profile=profile,
            command=command,
            blockers=tuple(blockers),
            warnings=tuple(warnings),
            network_policy=self._network_policy(profile),
            mounted_paths=(tool.root_path,) if profile is not None and profile.runs_on_host else (),
            display_arguments=self._redactor.redact_arguments(arguments),
            structured_output=tool.output_format is not None,
        )

    def execute(
        self,
        plan: ExecutionPlan,
        *,
        confirmed: bool,
        sink: OutputSink,
        cancel: CancellationToken,
    ) -> ExecutionRecord:
        if not confirmed:
            raise ConfirmationRequiredError(f"executar {plan.tool.name}")
        fresh = self.plan(plan.request)
        if not fresh.can_execute or fresh.command is None or fresh.profile is None:
            self._audit.record(
                AuditEventType.EXECUTION_REJECTED,
                f"Execução recusada: {plan.tool.name}",
                {"tool_id": str(plan.tool.id), "reasons": "; ".join(fresh.blockers)},
            )
            raise ExecutionBlockedError(fresh.blockers or ("Plano de execução inválido",))
        summary = self._summary(fresh)
        result_path = self._results.prepare(f"tool-{fresh.tool.id}") if fresh.structured_output else None
        command = (
            fresh.command
            if result_path is None
            else replace(
                fresh.command,
                environment={**fresh.command.environment, RESULT_FILE_VARIABLE: str(result_path)},
            )
        )
        log_writer = self._logs.create(f"tool-{fresh.tool.id}")
        with self._session.unit_of_work() as uow:
            record = uow.executions.add(
                ExecutionRecord(
                    tool_id=fresh.tool.id or 0,
                    profile_id=fresh.profile.id or 0,
                    status=ExecutionStatus.RUNNING,
                    started_at=self._clock.now(),
                    command_summary=summary,
                    log_path=log_writer.path,
                )
            )
            self._audit.record(
                AuditEventType.EXECUTION_STARTED,
                f"Execução iniciada: {fresh.tool.name}",
                {"execution_id": str(record.id), "profile": fresh.profile.slug, "command": summary},
                uow=uow,
            )
            uow.commit()

        def tee(stream: OutputStream, chunk: str) -> None:
            log_writer.write(stream, chunk)
            sink(stream, chunk)

        raw_result: bytes | None = None
        try:
            outcome = self._runner.run(command, tee, cancel)
        except Exception:
            self._record_crash(record, fresh.tool.name)
            raise
        finally:
            log_writer.close()
            if result_path is not None:
                raw_result = self._results.collect(result_path, MAX_RESULT_BYTES + 1)
        finished = self._with_result(
            replace(
                record,
                status=outcome.status,
                exit_code=outcome.exit_code,
                started_at=outcome.started_at,
                finished_at=outcome.finished_at,
            ),
            raw_result,
            declared=result_path is not None,
        )
        with self._session.unit_of_work() as uow:
            stored = uow.executions.update(finished)
            event_type = (
                AuditEventType.PROCESS_INTERRUPTED
                if outcome.status in (ExecutionStatus.CANCELLED, ExecutionStatus.TIMED_OUT)
                else AuditEventType.EXECUTION_FINISHED
            )
            self._audit.record(
                event_type,
                f"Execução finalizada: {fresh.tool.name}",
                {
                    "execution_id": str(record.id),
                    "status": outcome.status.value,
                    "exit_code": str(outcome.exit_code),
                    "output_truncated": str(outcome.output_truncated).lower(),
                    "result": finished.result_status.value,
                },
                uow=uow,
            )
            uow.commit()
            return stored

    def _with_result(self, record: ExecutionRecord, raw: bytes | None, *, declared: bool) -> ExecutionRecord:
        if not declared:
            return record
        parsed = parse_result(raw, MAX_RESULT_BYTES)
        if parsed.status is not ResultStatus.CAPTURED:
            return replace(record, result_status=parsed.status)
        return replace(
            record,
            result_status=parsed.status,
            result_fields=self._redacted_fields(parsed.fields),
            result_truncated=parsed.truncated,
        )

    def _redacted_fields(self, fields: tuple[ResultField, ...]) -> tuple[ResultField, ...]:
        return tuple(
            ResultField(field.name, self._redactor.redact_mapping({field.name: field.value})[field.name])
            for field in fields
        )

    def _record_crash(self, record: ExecutionRecord, tool_name: str) -> None:
        with self._session.unit_of_work() as uow:
            uow.executions.update(replace(record, status=ExecutionStatus.FAILED, finished_at=self._clock.now()))
            self._audit.record(
                AuditEventType.EXECUTION_FINISHED,
                f"Execução abortada por falha interna: {tool_name}",
                {"execution_id": str(record.id), "status": ExecutionStatus.FAILED.value},
                uow=uow,
            )
            uow.commit()

    def history(self, limit: int = 100) -> Sequence[ExecutionRecord]:
        with self._session.unit_of_work() as uow:
            return uow.executions.recent(limit)

    @staticmethod
    def _resolve_profile(uow: UnitOfWork, tool: Tool) -> ExecutionProfile | None:
        if tool.execution_profile_id is None:
            return None
        profile = uow.profiles.get(tool.execution_profile_id)
        if profile is None:
            raise EntityNotFoundError("Perfil de execução", tool.execution_profile_id)
        return profile

    def _bound_arguments(self, tool: Tool, request: ExecutionRequest, blockers: list[str]) -> tuple[str, ...]:
        names = [name for name, _ in request.parameter_values]
        if len(set(names)) != len(names):
            blockers.append("Parâmetro informado mais de uma vez")
            return request.arguments
        bound = bind_arguments(tool.parameters, dict(request.parameter_values))
        blockers.extend(bound.errors)
        blockers.extend(self._path_blocker(argument) for argument in bound.paths if not self._path_exists(argument))
        return (*bound.arguments, *request.arguments)

    def _path_exists(self, argument: PathArgument) -> bool:
        if argument.parameter.kind is ParameterKind.DIRECTORY:
            return self._paths.is_directory(argument.path)
        return self._paths.is_file(argument.path)

    @staticmethod
    def _path_blocker(argument: PathArgument) -> str:
        expected = argument.parameter.kind.label
        return f"{argument.parameter.display_label}: {expected} não encontrado em {argument.path}"

    @staticmethod
    def _profile_request_blockers(tool: Tool, requested_profile_id: int | None) -> list[str]:
        if requested_profile_id is None or requested_profile_id == tool.execution_profile_id:
            return []
        return ["O perfil solicitado difere do perfil revisado e associado à ferramenta"]

    def _policy_blockers(self, tool: Tool, profile: ExecutionProfile | None) -> list[str]:
        blockers: list[str] = []
        if self._privileges.is_elevated():
            blockers.append("O ATROX está executando com privilégios elevados; execuções são proibidas")
        if not tool.enabled:
            blockers.append("A ferramenta está desativada")
        if tool.requires_newer_atrox(self._app_version):
            blockers.append(
                f"A ferramenta requer ATROX {tool.minimum_atrox_version} ou superior (instalado: {self._app_version})"
            )
        if tool.entrypoint is None:
            blockers.append("Arquivo de entrada não definido")
        if profile is None:
            blockers.append("Nenhum perfil de execução associado; revise a ferramenta e associe um perfil")
            return blockers
        if not profile.enabled:
            blockers.append(f"O perfil {profile.slug} está desativado")
        if not profile.permits_execution:
            blockers.append(f"O perfil {profile.slug} não permite execução")
        elif not profile.runs_on_host:
            blockers.append(
                f"Execução em {profile.isolation.label.lower()} em desenvolvimento: "
                "o ambiente isolado ainda não está integrado ao executor"
            )
        if profile.runs_on_host and tool.risk_level is RiskLevel.CRITICAL:
            blockers.append("Ferramentas de risco crítico nunca são executadas no host")
        return blockers

    def _build_command(
        self,
        tool: Tool,
        profile: ExecutionProfile,
        arguments: tuple[str, ...],
        blockers: list[str],
    ) -> CommandSpec | None:
        entry = tool.entrypoint_path
        if entry is None:
            return None
        try:
            resolved_entry = ensure_within(entry, tool.root_path)
        except PathOutsideRootError as error:
            blockers.append(str(error))
            return None
        integrity_blocker = self._integrity_blocker(tool, resolved_entry)
        if integrity_blocker is not None:
            blockers.append(integrity_blocker)
            return None
        target = self._resolver.resolve(tool.language, resolved_entry, tool_root=tool.root_path)
        if target is None:
            blockers.append("Não foi encontrado um interpretador compatível para a linguagem da ferramenta")
            return None
        if target.executable != resolved_entry and target.interpreter_name not in profile.allowed_interpreters:
            blockers.append(f"Interpretador {target.interpreter_name} não permitido pelo perfil {profile.slug}")
            return None
        if target.executable == resolved_entry and "native" not in profile.allowed_interpreters:
            blockers.append(f"Execução de binários nativos não permitida pelo perfil {profile.slug}")
            return None
        runs_directly = target.executable == resolved_entry
        launch_arguments = () if runs_directly else (*target.prefix_arguments, str(resolved_entry))
        return CommandSpec(
            executable=target.executable,
            arguments=(*launch_arguments, *arguments),
            working_directory=tool.root_path,
            environment=dict(self._environment.minimal_environment()),
            timeout_seconds=profile.timeout_seconds,
            max_output_bytes=profile.max_output_bytes,
        )

    def _integrity_blocker(self, tool: Tool, entry: Path) -> str | None:
        if tool.content_hash is None:
            return (
                "Nenhum hash de integridade revisado; associe o perfil novamente "
                "para fixar o hash do arquivo de entrada"
            )
        max_bytes = self._settings.load().scanner.max_hash_megabytes * 1_024 * 1_024
        if self._hasher.hash_file(entry, max_bytes) != tool.content_hash:
            return "O arquivo de entrada mudou desde a última revisão; reindexe e revise a ferramenta"
        return None

    def _summary(self, plan: ExecutionPlan) -> str:
        if plan.command is None:
            return ""
        visible = (
            str(plan.command.executable),
            *plan.command.arguments[: len(plan.command.arguments) - len(plan.display_arguments)],
            *plan.display_arguments,
        )
        return shlex.join(visible)[:2_000]

    @staticmethod
    def _argument_blockers(arguments: tuple[str, ...]) -> list[str]:
        blockers: list[str] = []
        if len(arguments) > MAX_ARGUMENTS:
            blockers.append(f"Quantidade de argumentos excede o limite de {MAX_ARGUMENTS}")
        for argument in arguments:
            if "\x00" in argument:
                blockers.append("Argumento contém byte nulo")
                break
            if len(argument) > MAX_ARGUMENT_LENGTH:
                blockers.append(f"Argumento excede {MAX_ARGUMENT_LENGTH} caracteres")
                break
        return blockers

    @staticmethod
    def _network_policy(profile: ExecutionProfile | None) -> str:
        if profile is None:
            return "Indefinida"
        if profile.runs_on_host:
            return "Sem restrição: o host não aplica isolamento de rede"
        return "Permitida" if profile.network_allowed else "Bloqueada pelo ambiente isolado"
