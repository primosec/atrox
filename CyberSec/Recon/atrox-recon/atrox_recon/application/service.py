from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from typing import TypeVar

from atrox_recon import TOOL_ID, TOOL_VERSION
from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.context import RunContext
from atrox_recon.application.options import ReconOptions
from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.application.planner import build_plan
from atrox_recon.application.ports import (
    Clock,
    DnsResolver,
    HttpProbe,
    JsonFetcher,
    PassiveSubdomainSource,
    RdapDirectory,
    TlsProbe,
)
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.errors import InvalidTargetError, OperationCancelledError, ReconError
from atrox_recon.domain.intel import (
    DnsReport,
    HttpReport,
    IpReport,
    RdapDomainInfo,
    SubdomainReport,
    TlsReport,
)
from atrox_recon.domain.modules import ModuleName, ModuleResult, ModuleStatus, PlannedQuery
from atrox_recon.domain.result import ReconResult
from atrox_recon.domain.target import Target, estimate_registrable_domain, parse_target
from atrox_recon.modules.dns_mapper import map_dns
from atrox_recon.modules.domain_intel import build_domain_intel
from atrox_recon.modules.http_headers import collect_headers
from atrox_recon.modules.ip_intel import analyze_addresses
from atrox_recon.modules.rdap_intel import lookup_registration
from atrox_recon.modules.subdomains import collect_subdomains
from atrox_recon.modules.tls_inspector import inspect_tls

DataT = TypeVar("DataT")
LOGGER_NAME = "atrox_recon"
MODULE_WORKERS = 4
NOT_REQUESTED = {
    ModuleName.DNS: "Desativado (--skip dns)",
    ModuleName.RDAP: "Desativado (--skip rdap)",
    ModuleName.IP: "Desativado (--skip ip)",
    ModuleName.SUBDOMAINS: "Não solicitado: use --subdomain ou --passive-sources",
    ModuleName.TLS: "Consulta ativa não solicitada: use --tls",
    ModuleName.HTTP: "Consulta ativa não solicitada: use --http",
}
ModuleRun = tuple[ModuleResult, DataT | None]


class ReconService:
    def __init__(
        self,
        *,
        config: ReconConfig,
        resolver: DnsResolver,
        rdap_directory: RdapDirectory,
        json_fetcher: JsonFetcher,
        tls_probe: TlsProbe,
        http_probe: HttpProbe,
        clock: Clock,
        passive_sources: Sequence[PassiveSubdomainSource] = (),
        logger: logging.Logger | None = None,
    ) -> None:
        self._config = config
        self._resolver = resolver
        self._rdap_directory = rdap_directory
        self._json_fetcher = json_fetcher
        self._tls_probe = tls_probe
        self._http_probe = http_probe
        self._clock = clock
        self._passive_sources = tuple(passive_sources)
        self._logger = logger or logging.getLogger(LOGGER_NAME)

    @property
    def config(self) -> ReconConfig:
        return self._config

    @property
    def resolver(self) -> str:
        return self._resolver.server

    def plan(self, target: Target | str, options: ReconOptions | None = None) -> tuple[PlannedQuery, ...]:
        resolved = _as_target(target)
        chosen = options or ReconOptions()
        chosen.validate_for(resolved, self._config)
        return build_plan(
            resolved,
            chosen,
            resolver=self._resolver.server,
            rdap_bootstrap=self._rdap_directory.bootstrap_location,
            passive_sources=self._passive_sources,
            config=self._config,
        )

    def analyze_domain(
        self,
        domain: str,
        options: ReconOptions | None = None,
        cancellation: CancellationToken | None = None,
    ) -> ReconResult:
        target = parse_target(domain)
        if not target.is_domain:
            raise InvalidTargetError("Informe um domínio; para endereços IP use analyze_ip")
        return self.analyze(target, options, cancellation)

    def analyze_ip(
        self,
        address: str,
        options: ReconOptions | None = None,
        cancellation: CancellationToken | None = None,
    ) -> ReconResult:
        target = parse_target(address)
        if not target.is_ip:
            raise InvalidTargetError("Informe um endereço IP; para domínios use analyze_domain")
        return self.analyze(target, options, cancellation)

    def analyze(
        self,
        target: Target | str,
        options: ReconOptions | None = None,
        cancellation: CancellationToken | None = None,
    ) -> ReconResult:
        resolved = _as_target(target)
        chosen = options or ReconOptions()
        plan = self.plan(resolved, chosen)
        token = cancellation or CancellationToken(self._config.budget_seconds)
        started = self._clock.now()
        self._logger.info("Análise de %s iniciada", resolved.value)
        with _executor(self._config.max_workers, "atrox-recon-query") as queries:
            context = RunContext(
                config=self._config,
                resolver=self._resolver,
                clock=self._clock,
                token=token,
                executor=queries,
                logger=self._logger,
            )
            with _executor(MODULE_WORKERS, "atrox-recon-module") as modules:
                result = self._run(context, modules, resolved, chosen, plan=plan, started=started)
        self._logger.info(
            "Análise de %s finalizada: %s, %d consulta(s) de rede",
            resolved.value,
            result.status.label,
            context.queries_made,
        )
        return result

    def _run(
        self,
        context: RunContext,
        modules: ThreadPoolExecutor,
        target: Target,
        options: ReconOptions,
        *,
        plan: tuple[PlannedQuery, ...],
        started: datetime,
    ) -> ReconResult:
        dns_result, dns = self._dns_phase(context, target, options)
        domain_result, domain = (
            self._execute(ModuleName.DOMAIN, lambda: build_domain_intel(target, dns, options.subdomains))
            if target.is_domain
            else (self._skipped(ModuleName.DOMAIN, "O alvo é um endereço IP"), None)
        )
        rdap_future = self._submit(modules, ModuleName.RDAP, self._rdap_job(context, target, options))
        ip_future = self._submit(modules, ModuleName.IP, self._ip_job(context, target, options, dns))
        subdomain_future = self._submit(modules, ModuleName.SUBDOMAINS, self._subdomain_job(context, target, options))
        tls_future = self._submit(modules, ModuleName.TLS, self._tls_job(context, target, options))
        http_future = self._submit(modules, ModuleName.HTTP, self._http_job(context, target, options))
        rdap_result, rdap = rdap_future.result()
        ip_result, ip = ip_future.result()
        subdomain_result, subdomains = subdomain_future.result()
        tls_result, tls = tls_future.result()
        http_result, http = http_future.result()
        return ReconResult(
            target=target,
            tool_id=TOOL_ID,
            tool_version=TOOL_VERSION,
            started_at=started,
            finished_at=self._clock.now(),
            resolver=context.resolver_server,
            plan=plan,
            modules=(domain_result, dns_result, rdap_result, ip_result, subdomain_result, tls_result, http_result),
            domain=domain,
            dns=dns,
            rdap=rdap,
            ip=ip,
            subdomains=subdomains,
            tls=tls,
            http=http,
            cancelled=context.token.cancelled_by_request,
        )

    def _dns_phase(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
    ) -> ModuleRun[DnsReport]:
        if target.is_ip:
            return self._skipped(ModuleName.DNS, "O alvo é um endereço IP"), None
        if not options.dns:
            return self._skipped(ModuleName.DNS, NOT_REQUESTED[ModuleName.DNS]), None
        return self._execute(ModuleName.DNS, lambda: map_dns(context, target.value))

    def _rdap_job(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
    ) -> Callable[[], ModuleOutcome[RdapDomainInfo]] | str:
        if target.is_ip:
            return "O registro do bloco IP aparece no módulo de IP"
        if not options.rdap:
            return NOT_REQUESTED[ModuleName.RDAP]
        domain = estimate_registrable_domain(target.value)
        return lambda: lookup_registration(context, self._rdap_directory, self._json_fetcher, domain)

    def _ip_job(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
        dns: DnsReport | None,
    ) -> Callable[[], ModuleOutcome[IpReport]] | str:
        if not options.ip:
            return NOT_REQUESTED[ModuleName.IP]
        if target.is_ip:
            addresses: tuple[str, ...] = (target.value,)
        elif dns is None:
            return "Sem endereços: o mapeamento DNS não foi executado"
        else:
            addresses = (*dns.addresses(target.value, RecordType.A), *dns.addresses(target.value, RecordType.AAAA))
        if not addresses:
            return "Nenhum endereço IP encontrado para o alvo"
        return lambda: analyze_addresses(context, self._rdap_directory, self._json_fetcher, addresses)

    def _subdomain_job(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
    ) -> Callable[[], ModuleOutcome[SubdomainReport]] | str:
        if target.is_ip or not options.collects_subdomains:
            return NOT_REQUESTED[ModuleName.SUBDOMAINS]
        return lambda: collect_subdomains(
            context,
            self._passive_sources,
            target.value,
            options.subdomains,
            use_passive_sources=options.passive_sources,
        )

    def _tls_job(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
    ) -> Callable[[], ModuleOutcome[TlsReport]] | str:
        if not options.tls:
            return NOT_REQUESTED[ModuleName.TLS]
        return lambda: inspect_tls(
            context,
            self._tls_probe,
            target.value,
            allow_unverified=options.tls_inspect_invalid,
        )

    def _http_job(
        self,
        context: RunContext,
        target: Target,
        options: ReconOptions,
    ) -> Callable[[], ModuleOutcome[HttpReport]] | str:
        if not options.http:
            return NOT_REQUESTED[ModuleName.HTTP]
        return lambda: collect_headers(context, self._http_probe, target)

    def _submit(
        self,
        executor: ThreadPoolExecutor,
        module: ModuleName,
        job: Callable[[], ModuleOutcome[DataT]] | str,
    ) -> Future[ModuleRun[DataT]]:
        if isinstance(job, str):
            future: Future[ModuleRun[DataT]] = Future()
            future.set_result((self._skipped(module, job), None))
            return future
        return executor.submit(self._execute, module, job)

    def _execute(self, module: ModuleName, job: Callable[[], ModuleOutcome[DataT]]) -> ModuleRun[DataT]:
        started = self._clock.now()
        self._logger.info("Módulo %s iniciado", module.value)
        try:
            outcome = job()
        except OperationCancelledError as error:
            outcome = ModuleOutcome(None, ModuleStatus.CANCELLED, errors=(str(error),))
        except ReconError as error:
            outcome = ModuleOutcome(None, ModuleStatus.FAILED, errors=(str(error),))
        except Exception as error:
            self._logger.exception("Falha inesperada no módulo %s", module.value)
            outcome = ModuleOutcome(None, ModuleStatus.FAILED, errors=(f"Erro interno: {type(error).__name__}",))
        result = ModuleResult(
            module=module,
            status=outcome.status,
            started_at=started,
            finished_at=self._clock.now(),
            findings=outcome.findings,
            errors=outcome.errors,
            sources=outcome.sources,
            note=outcome.note,
        )
        self._logger.info("Módulo %s: %s (%.2f s)", module.value, result.status.label, result.duration_seconds)
        return result, outcome.data

    def _skipped(self, module: ModuleName, note: str) -> ModuleResult:
        now = self._clock.now()
        return ModuleResult(module=module, status=ModuleStatus.SKIPPED, started_at=now, finished_at=now, note=note)


def _as_target(target: Target | str) -> Target:
    return target if isinstance(target, Target) else parse_target(target)


@contextmanager
def _executor(workers: int, prefix: str) -> Iterator[ThreadPoolExecutor]:
    executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=prefix)
    try:
        yield executor
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
