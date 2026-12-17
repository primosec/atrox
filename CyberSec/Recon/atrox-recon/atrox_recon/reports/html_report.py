from __future__ import annotations

from html import escape

from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.sections import Row, Section, build_sections, report_title

STYLE = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; color: #1d2330; background: #f6f7f9; }
h1 { font-size: 1.5rem; margin-bottom: 1.5rem; }
section { background: #fff; border: 1px solid #d9dde3; border-radius: 6px; margin-bottom: 1.25rem;
  padding: 0 1rem 1rem; }
h2 { font-size: 1.1rem; border-bottom: 1px solid #d9dde3; padding: .75rem 0 .5rem; margin: 0 0 .5rem; }
table { border-collapse: collapse; width: 100%; font-size: .9rem; }
td { border-top: 1px solid #eef0f3; padding: .35rem .5rem; vertical-align: top; overflow-wrap: anywhere; }
td.label { width: 30%; color: #4a5263; }
p.empty { color: #6b7385; font-style: italic; }
span.severity { display: inline-block; min-width: 6rem; font-weight: 600; }
.severity-high { color: #a3141e; }
.severity-medium { color: #9a5b00; }
.severity-low { color: #305f9e; }
.severity-info { color: #4a5263; }
footer { color: #6b7385; font-size: .8rem; }
"""
CONTENT_SECURITY_POLICY = "default-src 'none'; style-src 'unsafe-inline'"


def render_html(result: ReconResult) -> str:
    title = escape(report_title(result))
    body = "\n".join(_section(section) for section in build_sections(result))
    return (
        "<!DOCTYPE html>\n"
        '<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{CONTENT_SECURITY_POLICY}">\n'
        '<meta name="referrer" content="no-referrer">\n'
        f"<title>{title}</title>\n<style>{STYLE}</style>\n</head>\n<body>\n"
        f"<h1>{title}</h1>\n{body}\n"
        f"<footer>Gerado por {escape(result.tool_id)} {escape(result.tool_version)}. "
        "Uso restrito a reconhecimento autorizado.</footer>\n</body>\n</html>\n"
    )


def _section(section: Section) -> str:
    heading = f"<h2>{escape(section.title)}</h2>"
    if not section.rows:
        return f'<section>{heading}<p class="empty">nenhum item</p></section>'
    rows = "\n".join(_row(row) for row in section.rows)
    return f"<section>{heading}<table>\n{rows}\n</table></section>"


def _row(row: Row) -> str:
    value = escape(row.value)
    if row.severity is not None:
        badge = escape(row.severity.label.upper())
        value = f'<span class="severity severity-{escape(row.severity.value)}">{badge}</span> {value}'
    if not row.label:
        return f'<tr><td colspan="2">{value}</td></tr>'
    return f'<tr><td class="label">{escape(row.label)}</td><td>{value}</td></tr>'
