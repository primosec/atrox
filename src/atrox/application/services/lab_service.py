from __future__ import annotations

from collections.abc import Sequence

from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.entities import (
    IsolationAssessment,
    LabEnvironment,
    Snapshot,
    VirtualMachine,
    VirtualNetwork,
)
from atrox.domain.errors import (
    ConfirmationRequiredError,
    DuplicateEntityError,
    EntityNotFoundError,
    ExecutionBlockedError,
)
from atrox.domain.ports import Clock, HypervisorGateway, VirtualizationStatus
from atrox.domain.services import IsolationPolicy
from atrox.domain.value_objects import AuditEventType, FindingSeverity, LabPurpose


class LabService:
    def __init__(
        self,
        *,
        session: Session,
        hypervisor: HypervisorGateway,
        settings: SettingsStore,
        policy: IsolationPolicy,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._session = session
        self._hypervisor = hypervisor
        self._settings = settings
        self._policy = policy
        self._clock = clock
        self._audit = audit

    def status(self) -> VirtualizationStatus:
        return self._hypervisor.status(self._default_uri())

    def machines(self) -> Sequence[VirtualMachine]:
        return self._hypervisor.list_machines(self._default_uri())

    def networks(self) -> Sequence[VirtualNetwork]:
        return self._hypervisor.networks(self._default_uri())

    def labs(self) -> Sequence[LabEnvironment]:
        with self._session.unit_of_work() as uow:
            return uow.labs.list()

    def register(
        self,
        name: str,
        purpose: LabPurpose,
        domain_name: str,
        *,
        clean_snapshot: str = "",
        notes: str = "",
        connection_uri: str | None = None,
    ) -> LabEnvironment:
        lab = LabEnvironment(
            name=name.strip(),
            purpose=purpose,
            domain_name=domain_name.strip(),
            connection_uri=connection_uri or self._default_uri(),
            clean_snapshot=clean_snapshot.strip(),
            notes=notes,
            created_at=self._clock.now(),
        )
        with self._session.unit_of_work() as uow:
            if uow.labs.get_by_name(lab.name) is not None:
                raise DuplicateEntityError("Laboratório", lab.name)
            stored = uow.labs.add(lab)
            self._audit.record(
                AuditEventType.LAB_REGISTERED,
                f"Laboratório cadastrado: {stored.name}",
                {"domain": stored.domain_name, "purpose": stored.purpose.value},
                uow=uow,
            )
            uow.commit()
            return stored

    def remove(self, lab_id: int) -> None:
        with self._session.unit_of_work() as uow:
            lab = uow.labs.get(lab_id)
            if lab is None:
                raise EntityNotFoundError("Laboratório", lab_id)
            uow.labs.delete(lab_id)
            self._audit.record(
                AuditEventType.LAB_REMOVED, f"Laboratório removido: {lab.name}", {"domain": lab.domain_name}, uow=uow
            )
            uow.commit()

    def assess(self, lab_id: int) -> IsolationAssessment:
        lab = self._require(lab_id)
        machine = self._hypervisor.describe(lab.connection_uri, lab.domain_name)
        return self._policy.evaluate(machine, lab.purpose)

    def snapshots(self, lab_id: int) -> Sequence[Snapshot]:
        lab = self._require(lab_id)
        return self._hypervisor.snapshots(lab.connection_uri, lab.domain_name)

    def start(self, lab_id: int, *, confirmed: bool) -> IsolationAssessment:
        lab = self._require(lab_id)
        if not confirmed:
            raise ConfirmationRequiredError(f"iniciar a VM {lab.domain_name}")
        assessment = self._policy.evaluate(self._hypervisor.describe(lab.connection_uri, lab.domain_name), lab.purpose)
        if lab.purpose is LabPurpose.MALWARE_ANALYSIS and not assessment.is_acceptable:
            reasons = tuple(
                finding.message for finding in assessment.findings if finding.severity is FindingSeverity.CRITICAL
            )
            raise ExecutionBlockedError(reasons)
        self._hypervisor.start(lab.connection_uri, lab.domain_name)
        self._audit.record(AuditEventType.VM_STARTED, f"VM iniciada: {lab.domain_name}", {"lab": lab.name})
        return assessment

    def shutdown(self, lab_id: int, *, confirmed: bool) -> None:
        lab = self._require(lab_id)
        if not confirmed:
            raise ConfirmationRequiredError(f"desligar a VM {lab.domain_name}")
        self._hypervisor.shutdown(lab.connection_uri, lab.domain_name)
        self._audit.record(AuditEventType.VM_STOPPED, f"VM desligada: {lab.domain_name}", {"lab": lab.name})

    def revert(self, lab_id: int, snapshot_name: str, *, confirmed: bool) -> None:
        lab = self._require(lab_id)
        if not confirmed:
            raise ConfirmationRequiredError(f"reverter a VM {lab.domain_name} para {snapshot_name}")
        available = {snapshot.name for snapshot in self._hypervisor.snapshots(lab.connection_uri, lab.domain_name)}
        if snapshot_name not in available:
            raise EntityNotFoundError("Snapshot", snapshot_name)
        self._hypervisor.revert(lab.connection_uri, lab.domain_name, snapshot_name)
        self._audit.record(
            AuditEventType.SNAPSHOT_REVERTED,
            f"Snapshot revertido: {lab.domain_name}",
            {"lab": lab.name, "snapshot": snapshot_name},
        )

    def _require(self, lab_id: int) -> LabEnvironment:
        with self._session.unit_of_work() as uow:
            lab = uow.labs.get(lab_id)
        if lab is None:
            raise EntityNotFoundError("Laboratório", lab_id)
        return lab

    def _default_uri(self) -> str:
        return self._settings.load().virtualization.connection_uri
