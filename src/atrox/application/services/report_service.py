from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.domain.entities import ReportReference
from atrox.domain.entities.report import MAX_TITLE_LENGTH
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.ports import Clock, FileHasher, ReportStore
from atrox.domain.value_objects import AuditEventType

MAX_REPORT_BYTES = 16 * 1_024 * 1_024
_SLUG_INVALID = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = _SLUG_INVALID.sub("-", normalized.lower()).strip("-")
    return slug[:60] or "relatorio"


class ReportService:
    def __init__(
        self,
        session: Session,
        store: ReportStore,
        hasher: FileHasher,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._session = session
        self._store = store
        self._hasher = hasher
        self._clock = clock
        self._audit = audit

    def create(
        self,
        title: str,
        body: str,
        *,
        tool_id: int | None = None,
        execution_id: int | None = None,
        scope: str = "",
        environment: str = "",
    ) -> ReportReference:
        if not title.strip() or len(title.strip()) > MAX_TITLE_LENGTH:
            raise DomainValidationError("Título do relatório vazio ou acima do limite permitido")
        if len(body.encode("utf-8")) > MAX_REPORT_BYTES:
            raise DomainValidationError("O conteúdo do relatório excede o limite permitido")
        created_at = self._clock.now()
        with self._session.unit_of_work() as uow:
            tool = uow.tools.get(tool_id) if tool_id is not None else None
            if tool_id is not None and tool is None:
                raise EntityNotFoundError("Ferramenta", tool_id)
            if execution_id is not None and uow.executions.get(execution_id) is None:
                raise EntityNotFoundError("Execução", execution_id)
        markdown = self._render(
            title=title.strip(),
            body=body,
            created_at=created_at.isoformat(timespec="seconds"),
            tool_name=tool.name if tool else "",
            execution_id=execution_id,
            scope=scope.strip(),
            environment=environment.strip(),
        )
        slug = f"{created_at.strftime('%Y%m%d-%H%M%S')}-{slugify(title)}"
        path = self._store.write(slug, markdown)
        reference = ReportReference(
            title=title.strip(),
            path=path,
            created_at=created_at,
            content_hash=self._hasher.hash_file(path, MAX_REPORT_BYTES),
            tool_id=tool_id,
            execution_id=execution_id,
            scope=scope.strip(),
            environment=environment.strip(),
        )
        with self._session.unit_of_work() as uow:
            stored = uow.reports.add(reference)
            self._audit.record(
                AuditEventType.REPORT_CREATED,
                f"Relatório criado: {stored.title}",
                {"report_id": str(stored.id), "path": str(stored.path)},
                uow=uow,
            )
            uow.commit()
            return stored

    def recent(self, limit: int = 50) -> Sequence[ReportReference]:
        with self._session.unit_of_work() as uow:
            return uow.reports.recent(limit)

    def read(self, report_id: int) -> str:
        return self._store.read(self._require(report_id).path)

    def export(self, report_id: int, destination: Path) -> Path:
        report = self._require(report_id)
        exported = self._store.export(report.path, destination)
        self._audit.record(
            AuditEventType.REPORT_EXPORTED,
            f"Relatório exportado: {report.title}",
            {"report_id": str(report_id), "destination": str(exported)},
        )
        return exported

    def _require(self, report_id: int) -> ReportReference:
        with self._session.unit_of_work() as uow:
            report = uow.reports.get(report_id)
        if report is None:
            raise EntityNotFoundError("Relatório", report_id)
        return report

    @staticmethod
    def _render(
        *,
        title: str,
        body: str,
        created_at: str,
        tool_name: str,
        execution_id: int | None,
        scope: str,
        environment: str,
    ) -> str:
        metadata = [
            ("Data", created_at),
            ("Ferramenta", tool_name),
            ("Execução", str(execution_id) if execution_id is not None else ""),
            ("Escopo", scope),
            ("Ambiente", environment),
        ]
        lines = [f"# {title}", ""]
        lines.extend(f"- **{label}:** {value}" for label, value in metadata if value)
        lines.extend(["", "---", "", body.rstrip(), ""])
        return "\n".join(lines)
