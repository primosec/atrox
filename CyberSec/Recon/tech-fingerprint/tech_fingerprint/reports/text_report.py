from __future__ import annotations

from collections.abc import Sequence

from tech_fingerprint import TOOL_NAME, TOOL_VERSION
from tech_fingerprint.domain.detection import Detection
from tech_fingerprint.domain.result import FingerprintResult, PlannedRequest
from tech_fingerprint.domain.target import WebTarget

INDENT = "  "


def render_plan(target: WebTarget, plan: Sequence[PlannedRequest]) -> str:
    lines = [f"{TOOL_NAME} {TOOL_VERSION}", f"Alvo: {target.url}", "Requisições planejadas:"]
    lines.extend(
        f"{INDENT}[{request.traffic}] {request.method} {request.destination}: {request.description}" for request in plan
    )
    lines.append("Use somente em alvos próprios ou com autorização.")
    return "\n".join(lines) + "\n"


def render_text(result: FingerprintResult) -> str:
    sections = [
        _response(result),
        _technologies(result.detections),
        _versions(result),
        _declarations(result),
        _problems(result),
    ]
    return "\n".join(section for section in sections if section)


def _response(result: FingerprintResult) -> str:
    page = result.page
    if page is None:
        return _section("Resposta", [f"Não foi possível obter a página ({result.duration_seconds:.2f} s)"])
    redirects = " -> ".join(redirect.location for redirect in page.redirects) or "nenhum"
    rows = [
        _row("URL final", page.final_url),
        _row("Status HTTP", f"{page.status} {page.reason}".strip()),
        _row("Redirecionamentos", redirects),
        _row("Tipo de conteúdo", page.content_type or "não informado"),
        _row("Corpo analisado", f"{page.body_bytes} bytes" + (" (parcial)" if page.truncated else "")),
        _row("Certificado TLS", _tls_label(page.tls_verified)),
        _row("Duração", f"{result.duration_seconds:.2f} s"),
    ]
    return _section("Resposta", rows)


def _technologies(detections: Sequence[Detection]) -> str:
    title = f"Tecnologias identificadas ({len(detections)})"
    if not detections:
        return _section(title, ["Nenhuma tecnologia identificada pelas assinaturas atuais"])
    rows: list[str] = []
    for detection in detections:
        confidence = f"confiança {detection.confidence_label}, {detection.confidence}%"
        rows.append(f"{detection.category.label}: {detection.label} ({confidence})")
        if detection.implied:
            rows.append(f"{INDENT}inferida a partir de {', '.join(detection.implied_by)}")
        rows.extend(f"{INDENT}{evidence.describe}" for evidence in detection.evidence)
    return _section(title, rows)


def _versions(result: FingerprintResult) -> str:
    exposed = result.exposed_versions
    if not exposed:
        return ""
    rows = [
        f"{detection.label} (via {detection.version_source.label if detection.version_source else 'evidência'})"
        for detection in exposed
    ]
    rows.append("Versões visíveis facilitam a busca por vulnerabilidades conhecidas: avalie ocultá-las.")
    return _section("Versões expostas", rows)


def _declarations(result: FingerprintResult) -> str:
    if not result.declarations:
        return ""
    rows = [evidence.describe for evidence in result.declarations]
    rows.append("Valores declarados pelo servidor que nenhuma assinatura reconheceu.")
    return _section("Declarações não identificadas", rows)


def _problems(result: FingerprintResult) -> str:
    notes = result.page.notes if result.page else ()
    rows = [*(f"Erro: {error}" for error in result.errors), *notes]
    return _section("Observações", rows) if rows else ""


def _tls_label(verified: bool | None) -> str:
    if verified is None:
        return "não se aplica (HTTP)"
    return "validado" if verified else "NÃO validado (--tls-no-verify)"


def _row(label: str, value: str) -> str:
    return f"{label:<18}{value}"


def _section(title: str, rows: Sequence[str]) -> str:
    lines = [title, "-" * len(title), *(f"{INDENT}{row}" for row in rows)]
    return "\n".join(lines) + "\n"
