from __future__ import annotations

from datetime import datetime

from atrox.application.dto import CategoryCount, DashboardSnapshot, DatabaseStatus
from atrox.application.services.backup_service import LAST_BACKUP_KEY
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.errors import AtroxError
from atrox.domain.ports import Clock, HypervisorGateway, ToolQuery
from atrox.domain.value_objects import DatabaseEncryption

RECENT_LIMIT = 10
FAVORITES_LIMIT = 12
REPORTS_LIMIT = 5


class DashboardService:
    def __init__(
        self,
        session: Session,
        hypervisor: HypervisorGateway,
        settings: SettingsStore,
        clock: Clock,
    ) -> None:
        self._session = session
        self._hypervisor = hypervisor
        self._settings = settings
        self._clock = clock

    def snapshot(self) -> DashboardSnapshot:
        database = self._session.database
        info = database.info()
        with self._session.unit_of_work() as uow:
            category_names = {category.id: category.name for category in uow.categories.list()}
            by_category = tuple(
                CategoryCount(category_names.get(category_id, "Sem categoria"), count)
                for category_id, count in uow.tools.count_by_category()
            )
            total_tools = uow.tools.count()
            favorites = tuple(uow.tools.search(ToolQuery(favorites_only=True, limit=FAVORITES_LIMIT)))
            recent_executions = tuple(uow.executions.recent(RECENT_LIMIT))
            running_executions = uow.executions.count_running()
            labs_count = uow.labs.count()
            recent_audit = tuple(uow.audit.recent(RECENT_LIMIT))
            recent_reports = tuple(uow.reports.recent(REPORTS_LIMIT))
            last_backup = uow.settings.get(LAST_BACKUP_KEY)
            has_directories = bool(uow.directories.list())
        warnings = list(self._environment_warnings(info.encryption))
        if not has_directories:
            warnings.append("Nenhum diretório de ferramentas configurado")
        return DashboardSnapshot(
            total_tools=total_tools,
            tools_by_category=tuple(sorted(by_category, key=lambda item: item.count, reverse=True)),
            favorites=favorites,
            recent_executions=recent_executions,
            running_executions=running_executions,
            labs_count=labs_count,
            recent_audit=recent_audit,
            recent_reports=recent_reports,
            warnings=tuple(warnings),
            database=DatabaseStatus(
                info=info,
                integrity_ok=database.integrity_ok(),
                last_backup_at=datetime.fromisoformat(last_backup) if last_backup else None,
            ),
            generated_at=self._clock.now(),
        )

    def _environment_warnings(self, encryption: DatabaseEncryption) -> tuple[str, ...]:
        warnings: list[str] = []
        if encryption is DatabaseEncryption.NONE:
            warnings.append("Banco de dados sem criptografia: SQLCipher indisponível neste ambiente")
        try:
            status = self._hypervisor.status(self._settings.load().virtualization.connection_uri)
        except AtroxError as error:
            return (*warnings, f"Não foi possível verificar a virtualização: {error}")
        if not status.supported_platform:
            warnings.append("Integração QEMU/KVM indisponível nesta plataforma")
            return tuple(warnings)
        if not status.kvm_available:
            warnings.append("KVM indisponível: /dev/kvm não acessível")
        if not status.qemu_installed:
            warnings.append("QEMU não encontrado")
        if not status.libvirt_client_installed:
            warnings.append("Cliente libvirt (virsh) não encontrado")
        elif not status.libvirt_reachable:
            warnings.append("libvirt instalado, mas a conexão não está acessível")
        return tuple(warnings)
