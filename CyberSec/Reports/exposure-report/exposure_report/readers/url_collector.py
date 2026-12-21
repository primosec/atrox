from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, joined, mappings, text, texts

TOOL_ID = "recon.url_collector"
TOOL_NAME = "ATROX URL Collector"
UNVERIFIED = "URL listada pela fonte; a ferramenta não acessa a URL, então a existência não foi verificada"
SENSITIVE_RECOMMENDATION = "Evite segredos na query string: eles ficam em logs, histórico e no cabeçalho Referer."
CREDENTIALS_RECOMMENDATION = "Remova credenciais das URLs publicadas e avalie trocar as senhas que apareceram."


@dataclass(frozen=True, slots=True)
class Interest:
    label: str
    severity: Severity
    recommendation: str


INTERESTS = {
    "version_control": Interest(
        "controle de versão possivelmente exposto",
        Severity.MEDIUM,
        "Confirme se o repositório (.git, .svn) responde e bloqueie o acesso a ele no servidor.",
    ),
    "backup": Interest(
        "backup ou cópia possivelmente exposto",
        Severity.MEDIUM,
        "Confirme se o arquivo responde e remova backups e cópias da área pública.",
    ),
    "config": Interest(
        "arquivo de configuração possivelmente exposto",
        Severity.MEDIUM,
        "Confirme se o arquivo responde e retire configurações da área pública.",
    ),
    "debug": Interest(
        "página de depuração ou diagnóstico",
        Severity.LOW,
        "Confirme se a página responde e desative depuração em produção.",
    ),
    "source_map": Interest(
        "mapa de código-fonte publicado",
        Severity.LOW,
        "Avalie não publicar mapas de código-fonte em produção.",
    ),
    "api_docs": Interest(
        "documentação de API publicada",
        Severity.LOW,
        "Confirme se a documentação da API deve ser pública.",
    ),
    "admin": Interest(
        "painel administrativo",
        Severity.LOW,
        "Restrinja o painel a quem administra (rede, VPN ou autenticação forte).",
    ),
    "upload": Interest(
        "envio de arquivos",
        Severity.LOW,
        "Inclua o envio de arquivos no teste autorizado (tipos aceitos, tamanho e local de gravação).",
    ),
    "login": Interest("login e autenticação", Severity.INFO, "Inclua a autenticação no teste autorizado."),
    "api": Interest("API", Severity.INFO, "Inclua a API no inventário e no teste autorizado."),
    "graphql": Interest("GraphQL", Severity.INFO, "Confira se a introspecção do GraphQL está desligada em produção."),
}
UNKNOWN_INTEREST = Interest("caminho de interesse", Severity.INFO, "Revise o caminho dentro do escopo autorizado.")


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    scope = child(document, "scope")
    domain = text(scope.get("domain"))
    label = domain or "sem domínio de escopo"
    assets = [
        Asset.of(AssetKind.DOMAIN, text(entry.get("host")), f"{text(entry.get('urls'))} URL(s) coletada(s)", source)
        for entry in mappings(document.get("hosts"))
    ]
    findings: list[Finding] = []
    for entry in mappings(document.get("interesting")):
        url = text(entry.get("url"), 2_048)
        reasons = texts(entry.get("reasons"), 12)
        interests = [INTERESTS.get(reason, UNKNOWN_INTEREST) for reason in reasons] or [UNKNOWN_INTEREST]
        assets.append(Asset.of(AssetKind.URL, url, joined([item.label for item in interests], ", "), source))
        strongest = max(interests, key=lambda item: item.severity.rank)
        findings.append(
            Finding.of(
                strongest.severity,
                SeverityBasis.MAPPED,
                FindingCategory.URL,
                asset=url,
                title=f"URL de interesse: {joined([item.label for item in interests], ', ')}",
                evidence=UNVERIFIED,
                recommendation=strongest.recommendation,
                source=source,
            )
        )
    findings.extend(_sensitive(document, label, source))
    counts = child(document, "counts")
    status = text(document.get("status"))
    highlights = (
        f"Escopo: {label}{' e subdomínios' if scope.get('include_subdomains') is True else ''}",
        f"URLs únicas: {text(counts.get('unique'))}; hosts: {text(counts.get('hosts'))}; "
        f"caminhos de interesse: {text(counts.get('interesting'))}",
        f"Fontes: {joined([text(item.get('kind')) for item in mappings(document.get('sources'), 10)], ', ')}",
    )
    notes = list(texts(document.get("observations"), 30))
    unlisted = integer(document.get("unlisted_interesting")) or 0
    if unlisted:
        notes.append(f"{unlisted} caminho(s) de interesse não listado(s) pela ferramenta (limite de tamanho)")
    section = ToolSection(source, tool_name, label, status, highlights, tuple(notes))
    return Extraction(label, status, tuple(assets), tuple(findings), section)


def _sensitive(document: Mapping[str, object], scope: str, source: int) -> list[Finding]:
    findings = [
        Finding.of(
            Severity.LOW,
            SeverityBasis.MAPPED,
            FindingCategory.URL,
            asset=scope,
            title=f"Parâmetro com valor sensível em URL: {text(entry.get('name'), 64)}",
            evidence=f"presente em {text(entry.get('count'))} URL(s); o valor foi ocultado pela ferramenta (***)",
            recommendation=SENSITIVE_RECOMMENDATION,
            source=source,
        )
        for entry in mappings(document.get("sensitive_parameters"))
    ]
    removed = integer(child(document, "counts").get("credentials_removed")) or 0
    if removed:
        findings.append(
            Finding.of(
                Severity.LOW,
                SeverityBasis.MAPPED,
                FindingCategory.URL,
                asset=scope,
                title="URLs com usuário e senha embutidos",
                evidence=f"{removed} URL(s); as credenciais foram removidas pela ferramenta e não aparecem aqui",
                recommendation=CREDENTIALS_RECOMMENDATION,
                source=source,
            )
        )
    return findings


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)
