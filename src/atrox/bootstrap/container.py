from __future__ import annotations

from dataclasses import dataclass

from atrox import __version__
from atrox.application.common import AppPaths
from atrox.application.services import (
    AuditService,
    AuthService,
    BackupService,
    CatalogSeeder,
    CatalogService,
    DashboardService,
    ExecutionService,
    LabService,
    ReportService,
    ScanService,
    SettingsService,
    ToolOverviewService,
    ToolScaffoldService,
)
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.entities import KdfParameters
from atrox.domain.services import IsolationPolicy, LockoutPolicy, PasswordPolicy, RiskAssessor, SecretRedactor
from atrox.domain.value_objects import SemanticVersion
from atrox.infrastructure.config.toml_settings_store import TomlSettingsStore
from atrox.infrastructure.filesystem.execution_log_store import FileExecutionLogStore
from atrox.infrastructure.filesystem.export_store import FileExportStore
from atrox.infrastructure.filesystem.hasher import Sha256FileHasher
from atrox.infrastructure.filesystem.path_inspector import LocalPathInspector
from atrox.infrastructure.filesystem.report_store import MarkdownReportStore
from atrox.infrastructure.filesystem.result_store import FileResultStore
from atrox.infrastructure.filesystem.scaffold_writer import FileToolScaffoldWriter
from atrox.infrastructure.filesystem.scanner import FilesystemScanner
from atrox.infrastructure.logging.setup import configure_logging
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from atrox.infrastructure.platform.clock import SystemClock
from atrox.infrastructure.platform.paths import ensure_private_directories, resolve_app_paths
from atrox.infrastructure.platform.privileges import SystemPrivilegeInspector
from atrox.infrastructure.process.environment import MinimalEnvironmentProvider
from atrox.infrastructure.process.launch_resolver import SystemLaunchResolver
from atrox.infrastructure.process.subprocess_runner import SubprocessRunner
from atrox.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from atrox.infrastructure.security.argon2_key_deriver import Argon2KeyDeriver
from atrox.infrastructure.security.secure_random import SystemSecureRandom
from atrox.infrastructure.security.vault_store import JsonVaultStore
from atrox.infrastructure.virtualization.factory import create_hypervisor_gateway

APP_VERSION = SemanticVersion.parse(__version__)


@dataclass(frozen=True, slots=True)
class Container:
    paths: AppPaths
    session: Session
    settings_store: SettingsStore
    audit: AuditService
    auth: AuthService
    catalog: CatalogService
    tool_overview: ToolOverviewService
    scaffold: ToolScaffoldService
    scanner: ScanService
    executions: ExecutionService
    dashboard: DashboardService
    labs: LabService
    reports: ReportService
    backups: BackupService
    settings: SettingsService

    def shutdown(self) -> None:
        self.auth.logout()


def build_container(paths: AppPaths | None = None, *, console_logging: bool = False) -> Container:
    resolved_paths = paths or resolve_app_paths()
    ensure_private_directories(resolved_paths)
    settings_store = TomlSettingsStore(resolved_paths.config_file)
    redactor = SecretRedactor()
    configure_logging(resolved_paths, settings_store.load().logging, redactor, console=console_logging)

    def current_lockout_policy() -> LockoutPolicy:
        return settings_store.load().security.lockout_policy()

    clock = SystemClock()
    session = Session()
    audit = AuditService(session, clock, redactor)
    file_hasher = Sha256FileHasher()
    file_scanner = FilesystemScanner(file_hasher)
    risk_assessor = RiskAssessor()
    hypervisor = create_hypervisor_gateway()

    auth = AuthService(
        vault=JsonVaultStore(resolved_paths.vault_file),
        hasher=Argon2PasswordHasher(),
        deriver=Argon2KeyDeriver(),
        random=SystemSecureRandom(),
        database=SqliteDatabaseGateway(resolved_paths.database_file),
        session=session,
        clock=clock,
        audit=audit,
        seeder=CatalogSeeder(),
        password_policy=PasswordPolicy(),
        lockout_policy=current_lockout_policy,
        kdf_parameters=KdfParameters(),
    )
    path_inspector = LocalPathInspector()
    execution_logs = FileExecutionLogStore(resolved_paths.execution_logs_dir, clock)
    executions = ExecutionService(
        session=session,
        settings=settings_store,
        runner=SubprocessRunner(clock),
        resolver=SystemLaunchResolver(),
        environment=MinimalEnvironmentProvider(),
        privileges=SystemPrivilegeInspector(),
        hasher=file_hasher,
        paths=path_inspector,
        logs=execution_logs,
        results=FileResultStore(resolved_paths.results_dir, clock),
        redactor=redactor,
        clock=clock,
        audit=audit,
        app_version=APP_VERSION,
    )
    catalog = CatalogService(
        session=session,
        scanner=file_scanner,
        hasher=file_hasher,
        settings=settings_store,
        clock=clock,
        audit=audit,
    )
    return Container(
        paths=resolved_paths,
        session=session,
        settings_store=settings_store,
        audit=audit,
        auth=auth,
        catalog=catalog,
        tool_overview=ToolOverviewService(
            catalog=catalog,
            hasher=file_hasher,
            paths=path_inspector,
            logs=execution_logs,
            redactor=redactor,
            settings=settings_store,
            app_version=APP_VERSION,
        ),
        scaffold=ToolScaffoldService(
            session=session,
            scanner=file_scanner,
            writer=FileToolScaffoldWriter(),
            risk_assessor=risk_assessor,
            clock=clock,
            audit=audit,
            app_version=APP_VERSION,
        ),
        scanner=ScanService(
            session=session,
            scanner=file_scanner,
            settings=settings_store,
            risk_assessor=risk_assessor,
            clock=clock,
            audit=audit,
            app_version=APP_VERSION,
        ),
        executions=executions,
        dashboard=DashboardService(session, hypervisor, settings_store, clock),
        labs=LabService(
            session=session,
            hypervisor=hypervisor,
            settings=settings_store,
            policy=IsolationPolicy(),
            clock=clock,
            audit=audit,
        ),
        reports=ReportService(session, MarkdownReportStore(resolved_paths.reports_dir), file_hasher, clock, audit),
        backups=BackupService(session, resolved_paths, FileExportStore(resolved_paths.exports_dir), clock, audit),
        settings=SettingsService(settings_store, audit),
    )
