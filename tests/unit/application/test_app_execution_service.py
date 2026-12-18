from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path, PurePath
from typing import Any

import pytest

from atrox.application.common import CancellationSource
from atrox.application.dto import ExecutionRequest
from atrox.domain.entities import ExecutionProfile, ParameterKind, Tool, ToolParameter
from atrox.domain.errors import ConfirmationRequiredError, EntityNotFoundError, ExecutionBlockedError
from atrox.domain.ports import CommandSpec, LaunchTarget
from atrox.domain.services import REDACTED
from atrox.domain.value_objects import (
    MAX_RESULT_BYTES,
    RESULT_FILE_VARIABLE,
    AuditEventType,
    ExecutionStatus,
    Language,
    OutputFormat,
    OutputStream,
    ResultStatus,
    RiskLevel,
    SemanticVersion,
)
from tests.fakes import RecordingSink, ServiceGraph, content_hash, make_tool

ENTRY_HASH = content_hash("main.py v1")


@pytest.fixture
def host_safe(app: ServiceGraph) -> ExecutionProfile:
    return app.profile("host-safe")


@pytest.fixture
def tool(app: ServiceGraph, tools_root: Path, host_safe: ExecutionProfile) -> Tool:
    app.infra.file_hasher.set(tools_root / "main.py", ENTRY_HASH)
    return app.add_tool(
        make_tool(
            tools_root,
            content_hash=ENTRY_HASH,
            execution_profile_id=host_safe.id,
            risk_level=RiskLevel.MEDIUM,
        )
    )


@pytest.fixture
def sink() -> RecordingSink:
    return RecordingSink()


def _request(tool: Tool, *arguments: str, profile_id: int | None = None) -> ExecutionRequest:
    return ExecutionRequest(tool_id=tool.id or 0, profile_id=profile_id, arguments=arguments)


def _replace_tool(app: ServiceGraph, tool: Tool, **changes: Any) -> Tool:
    with app.session.unit_of_work() as uow:
        stored = uow.tools.update(replace(tool, **changes))
        uow.commit()
        return stored


def _assert_blocked(app: ServiceGraph, tool: Tool, fragment: str, *arguments: str) -> None:
    plan = app.executions.plan(_request(tool, *arguments))

    assert not plan.can_execute
    assert plan.command is None
    assert any(fragment in blocker for blocker in plan.blockers), plan.blockers


def test_plan_for_reviewed_tool_builds_command(
    app: ServiceGraph, tool: Tool, tools_root: Path, host_safe: ExecutionProfile
) -> None:
    plan = app.executions.plan(_request(tool, "-t", "10.0.0.1"))

    assert plan.can_execute
    assert plan.command == CommandSpec(
        executable=Path("/usr/bin/python3"),
        arguments=("-I", str(tools_root / "main.py"), "-t", "10.0.0.1"),
        working_directory=tools_root,
        environment={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        timeout_seconds=host_safe.timeout_seconds,
        max_output_bytes=host_safe.max_output_bytes,
    )
    assert plan.profile == host_safe
    assert plan.mounted_paths == (tools_root,)
    assert plan.network_policy.startswith("Sem restrição")


def test_plan_on_host_always_warns_about_missing_isolation(app: ServiceGraph, tool: Tool) -> None:
    plan = app.executions.plan(_request(tool))

    assert any("diretamente no host" in warning for warning in plan.warnings)


def test_plan_warns_about_high_risk(app: ServiceGraph, tool: Tool) -> None:
    risky = _replace_tool(app, tool, risk_level=RiskLevel.HIGH)

    plan = app.executions.plan(_request(risky))

    assert plan.can_execute
    assert any("high" in warning for warning in plan.warnings)


def test_plan_redacts_display_arguments(app: ServiceGraph, tool: Tool) -> None:
    plan = app.executions.plan(_request(tool, "--password", "hunter2", "--token=abc"))

    assert plan.display_arguments == ("--password", REDACTED, f"--token={REDACTED}")
    assert plan.command is not None
    assert "hunter2" in plan.command.arguments


def test_plan_hashes_entrypoint_with_configured_limit(app: ServiceGraph, tool: Tool, tools_root: Path) -> None:
    app.executions.plan(_request(tool))

    assert app.infra.file_hasher.calls == [(tools_root / "main.py", 64 * 1_024 * 1_024)]


def test_plan_unknown_tool_raises(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.executions.plan(ExecutionRequest(tool_id=404))


def test_plan_with_requested_profile_different_from_assigned_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    plan = app.executions.plan(_request(tool, profile_id=999))

    assert any("difere do perfil revisado" in blocker for blocker in plan.blockers)


def test_plan_without_profile_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    unprofiled = _replace_tool(app, tool, execution_profile_id=None)

    _assert_blocked(app, unprofiled, "Nenhum perfil de execução associado")
    assert app.executions.plan(_request(unprofiled)).network_policy == "Indefinida"


def test_plan_with_inspect_only_profile_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    inspect_only = _replace_tool(app, tool, execution_profile_id=app.profile("inspect-only").id)

    _assert_blocked(app, inspect_only, "não permite execução")


@pytest.mark.parametrize("slug", ["lab-container", "vm-lab", "malware-analysis-vm"])
def test_plan_with_isolated_profile_is_blocked_as_in_development(app: ServiceGraph, tool: Tool, slug: str) -> None:
    isolated = _replace_tool(app, tool, execution_profile_id=app.profile(slug).id)

    _assert_blocked(app, isolated, "em desenvolvimento")
    assert app.executions.plan(_request(isolated)).network_policy == "Bloqueada pelo ambiente isolado"


def test_plan_with_disabled_profile_is_blocked(app: ServiceGraph, tool: Tool, host_safe: ExecutionProfile) -> None:
    with app.session.unit_of_work() as uow:
        uow.profiles.update(replace(host_safe, enabled=False))
        uow.commit()

    _assert_blocked(app, tool, "está desativado")


def test_plan_when_process_is_elevated_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    app.infra.privileges.elevated = True

    _assert_blocked(app, tool, "privilégios elevados")


def test_plan_for_disabled_tool_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, _replace_tool(app, tool, enabled=False), "desativada")


def test_plan_without_entrypoint_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, _replace_tool(app, tool, entrypoint=None), "Arquivo de entrada não definido")


def test_plan_for_critical_risk_on_host_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, _replace_tool(app, tool, risk_level=RiskLevel.CRITICAL), "risco crítico")


def test_plan_with_changed_entrypoint_hash_is_blocked(app: ServiceGraph, tool: Tool, tools_root: Path) -> None:
    app.infra.file_hasher.set(tools_root / "main.py", content_hash("tampered"))

    _assert_blocked(app, tool, "mudou desde a última revisão")


def test_plan_with_unreadable_entrypoint_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    app.infra.file_hasher.hashes.clear()

    _assert_blocked(app, tool, "mudou desde a última revisão")


def test_plan_with_entrypoint_symlink_escaping_root_is_blocked(
    app: ServiceGraph, tool: Tool, tools_root: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "evil.py"
    outside.write_text("print()", encoding="utf-8")
    (tools_root / "link.py").symlink_to(outside)
    linked = _replace_tool(app, tool, entrypoint=PurePath("link.py"))

    _assert_blocked(app, linked, "fora da raiz autorizada")


def test_plan_without_compatible_interpreter_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, _replace_tool(app, tool, language=Language.GO), "interpretador compatível")


def test_plan_with_interpreter_outside_profile_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    app.infra.resolver.targets[Language.PYTHON] = LaunchTarget(Path("/usr/bin/perl"))

    _assert_blocked(app, tool, "Interpretador perl não permitido")


def test_plan_for_native_binary_on_host_safe_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, _replace_tool(app, tool, language=Language.BINARY), "binários nativos")


def test_plan_with_too_many_arguments_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, tool, "limite de 128", *(["x"] * 129))


def test_plan_with_exactly_max_arguments_is_allowed(app: ServiceGraph, tool: Tool) -> None:
    assert app.executions.plan(_request(tool, *(["x"] * 128))).can_execute


def test_plan_with_nul_byte_argument_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, tool, "byte nulo", "ok", "bad\x00arg")


def test_plan_with_oversized_argument_is_blocked(app: ServiceGraph, tool: Tool) -> None:
    _assert_blocked(app, tool, "4096", "a" * 4_097)


def test_plan_rejects_profile_override_for_unreviewed_tool(
    app: ServiceGraph, tool: Tool, host_safe: ExecutionProfile
) -> None:
    unreviewed = _replace_tool(app, tool, execution_profile_id=None)

    plan = app.executions.plan(_request(unreviewed, profile_id=host_safe.id))

    assert not plan.can_execute


def test_plan_requires_catalogued_hash_before_running(app: ServiceGraph, tool: Tool) -> None:
    unpinned = _replace_tool(app, tool, content_hash=None)

    plan = app.executions.plan(_request(unpinned))

    assert not plan.can_execute


def test_execute_without_confirmation_raises_and_runs_nothing(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    plan = app.executions.plan(_request(tool))

    with pytest.raises(ConfirmationRequiredError):
        app.executions.execute(plan, confirmed=False, sink=sink, cancel=CancellationSource())

    assert app.infra.runner.specs == []
    assert app.executions.history() == ()


def test_execute_runs_command_and_records_final_status(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    plan = app.executions.plan(_request(tool, "-v"))

    record = app.executions.execute(plan, confirmed=True, sink=sink, cancel=CancellationSource())

    assert app.infra.runner.specs == [plan.command]
    assert record.status is ExecutionStatus.SUCCEEDED
    assert record.exit_code == 0
    assert record.duration_seconds == 2
    assert record.tool_id == tool.id
    assert record.profile_id == tool.execution_profile_id
    assert app.executions.history() == (record,)


def test_execute_stores_running_record_before_process_starts(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    observed: list[ExecutionStatus] = []
    app.infra.runner.before_run = lambda _spec: observed.extend(r.status for r in app.executions.history())

    app.executions.execute(app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource())

    assert observed == [ExecutionStatus.RUNNING]


def test_execute_tees_output_to_log_and_sink(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    output = [(OutputStream.STDOUT, "linha 1\n"), (OutputStream.STDERR, "aviso\n")]
    app.infra.runner.output = output

    record = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    writer = app.infra.execution_logs.writers[0]
    assert sink.chunks == output
    assert writer.chunks == output
    assert writer.closed
    assert record.log_path == writer.path


def test_execute_audits_start_and_finish(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    record = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    started, finished = app.audit.recent(2)[::-1]
    assert started.event_type is AuditEventType.EXECUTION_STARTED
    assert started.details["profile"] == "host-safe"
    assert finished.event_type is AuditEventType.EXECUTION_FINISHED
    assert finished.details["execution_id"] == str(record.id)
    assert finished.details["status"] == "succeeded"


@pytest.mark.parametrize("status", [ExecutionStatus.CANCELLED, ExecutionStatus.TIMED_OUT])
def test_execute_interrupted_process_is_audited_as_interruption(
    app: ServiceGraph, tool: Tool, sink: RecordingSink, status: ExecutionStatus
) -> None:
    app.infra.runner.status = status
    app.infra.runner.exit_code = None

    record = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    assert record.status is status
    assert app.audit_types()[0] is AuditEventType.PROCESS_INTERRUPTED


def test_execute_failed_process_keeps_exit_code(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    app.infra.runner.status = ExecutionStatus.FAILED
    app.infra.runner.exit_code = 2
    app.infra.runner.output_truncated = True

    record = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    finished = app.audit.recent(1)[0]
    assert (record.status, record.exit_code) == (ExecutionStatus.FAILED, 2)
    assert finished.event_type is AuditEventType.EXECUTION_FINISHED
    assert finished.details["output_truncated"] == "true"


def test_execute_redacts_secrets_in_command_summary_and_audit(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    plan = app.executions.plan(_request(tool, "--password", "hunter2", "--url", "https://u:s3cr3t@host"))

    record = app.executions.execute(plan, confirmed=True, sink=sink, cancel=CancellationSource())

    started = next(e for e in app.audit.recent(10) if e.event_type is AuditEventType.EXECUTION_STARTED)
    for text in (record.command_summary, started.details["command"]):
        assert "hunter2" not in text
        assert "s3cr3t" not in text
        assert REDACTED in text
        assert "/usr/bin/python3" in text
    assert app.infra.runner.specs[0].arguments[-3] == "hunter2"


def test_execute_replans_and_blocks_when_hash_changes_after_plan(
    app: ServiceGraph, tool: Tool, tools_root: Path, sink: RecordingSink
) -> None:
    plan = app.executions.plan(_request(tool))
    app.infra.file_hasher.set(tools_root / "main.py", content_hash("swapped"))

    with pytest.raises(ExecutionBlockedError) as raised:
        app.executions.execute(plan, confirmed=True, sink=sink, cancel=CancellationSource())

    assert any("mudou" in reason for reason in raised.value.reasons)
    assert app.infra.runner.specs == []
    assert app.audit_types()[0] is AuditEventType.EXECUTION_REJECTED


def test_execute_replans_and_blocks_when_profile_revoked_after_plan(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    plan = app.executions.plan(_request(tool))
    app.catalog.assign_profile(tool.id or 0, None)

    with pytest.raises(ExecutionBlockedError):
        app.executions.execute(plan, confirmed=True, sink=sink, cancel=CancellationSource())

    assert app.infra.runner.specs == []
    assert app.executions.history() == ()


def test_execute_replans_and_blocks_when_privileges_elevated_after_plan(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    plan = app.executions.plan(_request(tool))
    app.infra.privileges.elevated = True

    with pytest.raises(ExecutionBlockedError):
        app.executions.execute(plan, confirmed=True, sink=sink, cancel=CancellationSource())

    assert app.infra.runner.specs == []


def test_execute_blocked_plan_audits_rejection_reasons(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    blocked = _replace_tool(app, tool, enabled=False)

    with pytest.raises(ExecutionBlockedError):
        app.executions.execute(
            app.executions.plan(_request(blocked)), confirmed=True, sink=sink, cancel=CancellationSource()
        )

    rejection = app.audit.recent(1)[0]
    assert rejection.event_type is AuditEventType.EXECUTION_REJECTED
    assert "desativada" in rejection.details["reasons"]


def test_execute_closes_log_when_runner_fails(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    app.infra.runner.error = OSError("exec format error")

    with pytest.raises(OSError, match="exec format error"):
        app.executions.execute(
            app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
        )

    assert app.infra.execution_logs.writers[0].closed


def test_execute_marks_record_failed_when_runner_raises(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    app.infra.runner.error = OSError("exec format error")

    with pytest.raises(OSError, match="exec format error"):
        app.executions.execute(
            app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
        )

    assert app.executions.history()[0].status is ExecutionStatus.FAILED


def test_history_returns_newest_first(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    first = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )
    app.infra.clock.advance(minutes=1)
    second = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    assert app.executions.history(limit=1) == (second,)
    assert app.executions.history() == (second, first)


def test_plan_blocks_tool_that_requires_newer_atrox(app: ServiceGraph, tool: Tool) -> None:
    newer = _replace_tool(app, tool, minimum_atrox_version=SemanticVersion(9, 0, 0))

    _assert_blocked(app, newer, "requer ATROX 9.0.0 ou superior (instalado: 0.1.0)")


def test_plan_accepts_tool_whose_minimum_version_is_installed(app: ServiceGraph, tool: Tool) -> None:
    compatible = _replace_tool(app, tool, minimum_atrox_version=SemanticVersion(0, 1, 0))

    assert app.executions.plan(_request(compatible)).can_execute


SAMPLE = Path("/evidencias/amostra.bin")
FILE_PARAMETER = ToolParameter("file", ParameterKind.FILE, label="Arquivo", flag="--file", required=True)
MODE_PARAMETER = ToolParameter(
    "mode", ParameterKind.CHOICE, flag="--mode", choices=("rapido", "completo"), default="rapido"
)


@pytest.fixture
def parameterized(app: ServiceGraph, tool: Tool) -> Tool:
    app.infra.path_inspector.files.add(SAMPLE)
    return _replace_tool(app, tool, parameters=(FILE_PARAMETER, MODE_PARAMETER))


def _parameter_request(tool: Tool, *values: tuple[str, str], arguments: tuple[str, ...] = ()) -> ExecutionRequest:
    return ExecutionRequest(tool_id=tool.id or 0, arguments=arguments, parameter_values=values)


def test_plan_binds_parameters_before_free_arguments(app: ServiceGraph, parameterized: Tool, tools_root: Path) -> None:
    plan = app.executions.plan(_parameter_request(parameterized, ("file", str(SAMPLE)), arguments=("-v",)))

    assert plan.can_execute, plan.blockers
    assert plan.command is not None
    assert plan.command.arguments == ("-I", str(tools_root / "main.py"), f"--file={SAMPLE}", "--mode=rapido", "-v")
    assert plan.display_arguments == (f"--file={SAMPLE}", "--mode=rapido", "-v")


def test_plan_blocks_missing_required_parameter(app: ServiceGraph, parameterized: Tool) -> None:
    plan = app.executions.plan(_parameter_request(parameterized))

    assert plan.command is None
    assert "Parâmetro obrigatório não informado: Arquivo" in plan.blockers


def test_plan_blocks_path_that_does_not_exist(app: ServiceGraph, parameterized: Tool) -> None:
    plan = app.executions.plan(_parameter_request(parameterized, ("file", "/evidencias/sumiu.bin")))

    assert "Arquivo: arquivo não encontrado em /evidencias/sumiu.bin" in plan.blockers


def test_plan_blocks_directory_given_for_file_parameter(app: ServiceGraph, parameterized: Tool) -> None:
    app.infra.path_inspector.directories.add(Path("/evidencias"))

    plan = app.executions.plan(_parameter_request(parameterized, ("file", "/evidencias")))

    assert not plan.can_execute


def test_plan_blocks_invalid_unknown_and_repeated_parameters(app: ServiceGraph, parameterized: Tool) -> None:
    invalid = app.executions.plan(
        _parameter_request(parameterized, ("file", str(SAMPLE)), ("mode", "total"), ("shell", "sh"))
    )
    repeated = app.executions.plan(_parameter_request(parameterized, ("file", str(SAMPLE)), ("file", "/etc/passwd")))

    assert "Parâmetro desconhecido: 'shell'" in invalid.blockers
    assert any("mode aceita somente" in blocker for blocker in invalid.blockers)
    assert repeated.blockers == ("Parâmetro informado mais de uma vez",)


def test_plan_redacts_secret_parameters_for_display(app: ServiceGraph, tool: Tool) -> None:
    secret = ToolParameter("password", ParameterKind.TEXT, flag="--password", required=True)
    stored = _replace_tool(app, tool, parameters=(secret,))

    plan = app.executions.plan(_parameter_request(stored, ("password", "s3gredo")))

    assert plan.command is not None
    assert plan.command.arguments[-1] == "--password=s3gredo"
    assert plan.display_arguments == (f"--password={REDACTED}",)


def _declare_output(app: ServiceGraph, tool: Tool) -> Tool:
    return _replace_tool(app, tool, output_format=OutputFormat.JSON)


def test_plan_reports_structured_output_channel(app: ServiceGraph, tool: Tool) -> None:
    assert not app.executions.plan(_request(tool)).structured_output

    declared = _declare_output(app, tool)

    plan = app.executions.plan(_request(declared))
    assert plan.structured_output
    assert plan.command is not None
    assert RESULT_FILE_VARIABLE not in plan.command.environment


def test_execute_passes_private_result_file_and_stores_redacted_fields(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    declared = _declare_output(app, tool)
    app.infra.result_files.next_content = json.dumps(
        {"SHA-256": "e3b0c442", "api_token": "abc123", "Observação": "password=hunter2"}
    ).encode("utf-8")

    record = app.executions.execute(
        app.executions.plan(_request(declared)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    prepared = app.infra.result_files.prepared[0]
    assert app.infra.runner.specs[0].environment[RESULT_FILE_VARIABLE] == str(prepared)
    assert app.infra.result_files.collected == [(prepared, MAX_RESULT_BYTES + 1)]
    assert record.result_status is ResultStatus.CAPTURED
    assert [(field.name, field.value) for field in record.result_fields] == [
        ("SHA-256", "e3b0c442"),
        ("api_token", REDACTED),
        ("Observação", f"password={REDACTED}"),
    ]
    stored = app.executions.history(1)[0]
    assert stored.result_fields == record.result_fields
    finished = next(event for event in app.audit.recent(10) if event.event_type is AuditEventType.EXECUTION_FINISHED)
    assert finished.details["result"] == "captured"


def test_execute_records_invalid_result_without_fields(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    declared = _declare_output(app, tool)
    app.infra.result_files.next_content = b"nao e json"

    record = app.executions.execute(
        app.executions.plan(_request(declared)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    assert (record.result_status, record.result_fields) == (ResultStatus.INVALID, ())


def test_execute_without_declaration_never_creates_result_file(
    app: ServiceGraph, tool: Tool, sink: RecordingSink
) -> None:
    record = app.executions.execute(
        app.executions.plan(_request(tool)), confirmed=True, sink=sink, cancel=CancellationSource()
    )

    assert record.result_status is ResultStatus.NOT_DECLARED
    assert app.infra.result_files.prepared == []
    assert RESULT_FILE_VARIABLE not in app.infra.runner.specs[0].environment


def test_result_file_is_collected_even_when_runner_crashes(app: ServiceGraph, tool: Tool, sink: RecordingSink) -> None:
    declared = _declare_output(app, tool)
    app.infra.runner.error = RuntimeError("falha interna")

    with pytest.raises(RuntimeError):
        app.executions.execute(
            app.executions.plan(_request(declared)), confirmed=True, sink=sink, cancel=CancellationSource()
        )

    assert len(app.infra.result_files.collected) == 1
