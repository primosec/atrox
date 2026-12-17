from __future__ import annotations

from collections.abc import Sequence

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.application.ports import PassiveSubdomainSource
from atrox_recon.domain.dns import DnsStatus, RecordType
from atrox_recon.domain.errors import NetworkError, QueryLimitExceededError
from atrox_recon.domain.intel import SubdomainEntry, SubdomainReport, SubdomainResolution
from atrox_recon.domain.modules import ModuleStatus, SourceRef
from atrox_recon.modules.subdomain_names import split_candidates

USER_SOURCE = "informado pelo usuário"
MAX_DISCARDED_SAMPLES = 20


def collect_subdomains(
    context: RunContext,
    sources: Sequence[PassiveSubdomainSource],
    domain: str,
    user_names: Sequence[str],
    *,
    use_passive_sources: bool,
) -> ModuleOutcome[SubdomainReport]:
    origins: dict[str, list[str]] = {}
    user_split = split_candidates(domain, user_names)
    for name in user_split.valid:
        origins.setdefault(name, []).append(USER_SOURCE)
    discarded = list(user_split.discarded)
    errors: list[str] = []
    references: list[SourceRef] = []
    used: list[str] = [USER_SOURCE] if user_split.valid else []
    if use_passive_sources:
        for source in sources:
            references.append(SourceRef(source.name, source.location(domain)))
            try:
                context.consume_query()
                names = source.collect(
                    domain,
                    timeout=context.token.timeout(context.config.passive_source_timeout),
                    max_bytes=context.config.max_passive_bytes,
                )
            except (NetworkError, QueryLimitExceededError) as error:
                errors.append(f"{source.name}: {error}")
                continue
            used.append(source.name)
            found = split_candidates(domain, names)
            discarded.extend(found.discarded)
            for name in found.valid:
                origins.setdefault(name, []).append(source.name)
    ordered = sorted(origins, key=lambda name: (USER_SOURCE not in origins[name], name))
    kept = ordered[: context.config.max_subdomains]
    checked = kept[: context.config.max_resolved_subdomains]
    resolutions = dict(zip(checked, context.gather(lambda name: resolve_name(context, name), checked), strict=True))
    entries = tuple(
        SubdomainEntry(
            name=name,
            sources=tuple(origins[name]),
            resolution=resolutions.get(name, (SubdomainResolution.NOT_CHECKED, ()))[0],
            addresses=resolutions.get(name, (SubdomainResolution.NOT_CHECKED, ()))[1],
        )
        for name in kept
    )
    references.append(SourceRef("Resolvedor DNS configurado", context.resolver_server))
    report = SubdomainReport(
        domain=domain,
        entries=entries,
        sources_used=tuple(used),
        discarded_count=len(discarded),
        discarded_samples=tuple(discarded[:MAX_DISCARDED_SAMPLES]),
        truncated=len(ordered) > len(kept),
    )
    return ModuleOutcome(
        data=report,
        status=_status(errors, used),
        errors=tuple(errors),
        sources=tuple(references),
        note=f"{len(ordered) - len(kept)} nome(s) além do limite foram descartados" if report.truncated else "",
    )


def resolve_name(context: RunContext, name: str) -> tuple[SubdomainResolution, tuple[str, ...]]:
    answers = (context.resolve(name, RecordType.A), context.resolve(name, RecordType.AAAA))
    addresses = tuple(dict.fromkeys(address for answer in answers for address in answer.addresses))
    if addresses:
        return SubdomainResolution.RESOLVED, addresses
    if all(answer.status is DnsStatus.NXDOMAIN for answer in answers):
        return SubdomainResolution.NOT_FOUND, ()
    if all(answer.status.is_conclusive for answer in answers):
        return SubdomainResolution.NO_ADDRESS, ()
    return SubdomainResolution.INCONCLUSIVE, ()


def _status(errors: list[str], used: list[str]) -> ModuleStatus:
    if not errors:
        return ModuleStatus.OK
    if not used:
        return ModuleStatus.FAILED
    return ModuleStatus.PARTIAL
