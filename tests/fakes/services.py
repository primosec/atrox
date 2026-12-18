from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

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
from atrox.application.settings import AppSettings
from atrox.domain.entities import Category, ExecutionProfile, KdfParameters, Tool
from atrox.domain.errors import EntityNotFoundError
from atrox.domain.services import IsolationPolicy, LockoutPolicy, PasswordPolicy, RiskAssessor, SecretRedactor
from atrox.domain.value_objects import AuditEventType, SemanticVersion
from tests.fakes.clock import FixedClock
from tests.fakes.database import InMemoryDatabase, InMemoryDatabaseGateway
from tests.fakes.filesystem import (
    FakeExecutionLogStore,
    FakeExportStore,
    FakeFileHasher,
    FakeFileScanner,
    FakePathInspector,
    FakeReportStore,
    FakeResultFileStore,
    FakeToolScaffoldWriter,
)
from tests.fakes.process import (
    FakeEnvironmentProvider,
    FakeLaunchResolver,
    FakePrivilegeInspector,
    FakeProcessRunner,
)
from tests.fakes.security import FakeKeyDeriver, FakePasswordHasher, FakeSecureRandom, InMemoryVaultStore
from tests.fakes.settings import InMemorySettingsStore
from tests.fakes.virtualization import FakeHypervisorGateway

APP_VERSION = SemanticVersion(0, 1, 0)


@dataclass(frozen=True, slots=True)
class FakeInfrastructure:
    paths: AppPaths
    clock: FixedClock
    vault: InMemoryVaultStore
    password_hasher: FakePasswordHasher
    key_deriver: FakeKeyDeriver
    secure_random: FakeSecureRandom
    gateway: InMemoryDatabaseGateway
    settings_store: InMemorySettingsStore
    file_scanner: FakeFileScanner
    file_hasher: FakeFileHasher
    path_inspector: FakePathInspector
    runner: FakeProcessRunner
    resolver: FakeLaunchResolver
    environment: FakeEnvironmentProvider
    privileges: FakePrivilegeInspector
    execution_logs: FakeExecutionLogStore
    result_files: FakeResultFileStore
    scaffold_writer: FakeToolScaffoldWriter
    report_store: FakeReportStore
    export_store: FakeExportStore
    hypervisor: FakeHypervisorGateway

    @property
    def database(self) -> InMemoryDatabase:
        return self.gateway.current


@dataclass(frozen=True, slots=True)
class ServiceGraph:
    infra: FakeInfrastructure
    session: Session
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

    def add_tool(self, tool: Tool) -> Tool:
        with self.session.unit_of_work() as uow:
            stored = uow.tools.add(tool)
            uow.commit()
            return stored

    def stored_tool(self, tool_id: int) -> Tool:
        with self.session.unit_of_work() as uow:
            tool = uow.tools.get(tool_id)
        if tool is None:
            raise EntityNotFoundError("Ferramenta", tool_id)
        return tool

    def profile(self, slug: str) -> ExecutionProfile:
        with self.session.unit_of_work() as uow:
            profile = uow.profiles.get_by_slug(slug)
        if profile is None:
            raise EntityNotFoundError("Perfil de execução", slug)
        return profile

    def category(self, slug: str) -> Category:
        with self.session.unit_of_work() as uow:
            category = uow.categories.get_by_slug(slug)
        if category is None:
            raise EntityNotFoundError("Categoria", slug)
        return category

    def audit_types(self, limit: int = 200) -> list[AuditEventType]:
        return [event.event_type for event in self.audit.recent(limit)]


def _lockout_policy_reader(store: InMemorySettingsStore) -> Callable[[], LockoutPolicy]:
    def current_policy() -> LockoutPolicy:
        return store.load().security.lockout_policy()

    return current_policy


def build_fake_infrastructure(
    paths: AppPaths,
    *,
    clock: FixedClock | None = None,
    encryption_available: bool = True,
    settings: AppSettings | None = None,
) -> FakeInfrastructure:
    effective_clock = clock or FixedClock()
    return FakeInfrastructure(
        paths=paths,
        clock=effective_clock,
        vault=InMemoryVaultStore(),
        password_hasher=FakePasswordHasher(),
        key_deriver=FakeKeyDeriver(),
        secure_random=FakeSecureRandom(),
        gateway=InMemoryDatabaseGateway(paths.database_file, encryption_available=encryption_available),
        settings_store=InMemorySettingsStore(settings),
        file_scanner=FakeFileScanner(),
        file_hasher=FakeFileHasher(),
        path_inspector=FakePathInspector(),
        runner=FakeProcessRunner(effective_clock),
        resolver=FakeLaunchResolver(),
        environment=FakeEnvironmentProvider(),
        privileges=FakePrivilegeInspector(),
        execution_logs=FakeExecutionLogStore(paths.execution_logs_dir),
        result_files=FakeResultFileStore(paths.results_dir),
        scaffold_writer=FakeToolScaffoldWriter(),
        report_store=FakeReportStore(paths.reports_dir),
        export_store=FakeExportStore(paths.exports_dir),
        hypervisor=FakeHypervisorGateway(),
    )


def build_service_graph(infra: FakeInfrastructure) -> ServiceGraph:
    redactor = SecretRedactor()
    session = Session()
    audit = AuditService(session, infra.clock, redactor)
    settings_store = infra.settings_store
    auth = AuthService(
        vault=infra.vault,
        hasher=infra.password_hasher,
        deriver=infra.key_deriver,
        random=infra.secure_random,
        database=infra.gateway,
        session=session,
        clock=infra.clock,
        audit=audit,
        seeder=CatalogSeeder(),
        password_policy=PasswordPolicy(),
        lockout_policy=_lockout_policy_reader(settings_store),
        kdf_parameters=KdfParameters(),
    )
    executions = ExecutionService(
        session=session,
        settings=settings_store,
        runner=infra.runner,
        resolver=infra.resolver,
        environment=infra.environment,
        privileges=infra.privileges,
        hasher=infra.file_hasher,
        paths=infra.path_inspector,
        logs=infra.execution_logs,
        results=infra.result_files,
        redactor=redactor,
        clock=infra.clock,
        audit=audit,
        app_version=APP_VERSION,
    )
    catalog = CatalogService(
        session=session,
        scanner=infra.file_scanner,
        hasher=infra.file_hasher,
        settings=settings_store,
        clock=infra.clock,
        audit=audit,
    )
    return ServiceGraph(
        infra=infra,
        session=session,
        audit=audit,
        auth=auth,
        catalog=catalog,
        tool_overview=ToolOverviewService(
            catalog=catalog,
            hasher=infra.file_hasher,
            paths=infra.path_inspector,
            logs=infra.execution_logs,
            redactor=redactor,
            settings=settings_store,
            app_version=APP_VERSION,
        ),
        scaffold=ToolScaffoldService(
            session=session,
            scanner=infra.file_scanner,
            writer=infra.scaffold_writer,
            risk_assessor=RiskAssessor(),
            clock=infra.clock,
            audit=audit,
            app_version=APP_VERSION,
        ),
        scanner=ScanService(
            session=session,
            scanner=infra.file_scanner,
            settings=settings_store,
            risk_assessor=RiskAssessor(),
            clock=infra.clock,
            audit=audit,
            app_version=APP_VERSION,
        ),
        executions=executions,
        dashboard=DashboardService(session, infra.hypervisor, settings_store, infra.clock),
        labs=LabService(
            session=session,
            hypervisor=infra.hypervisor,
            settings=settings_store,
            policy=IsolationPolicy(),
            clock=infra.clock,
            audit=audit,
        ),
        reports=ReportService(session, infra.report_store, infra.file_hasher, infra.clock, audit),
        backups=BackupService(session, infra.paths, infra.export_store, infra.clock, audit),
        settings=SettingsService(settings_store, audit),
    )
