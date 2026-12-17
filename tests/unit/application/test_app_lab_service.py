from __future__ import annotations

from dataclasses import replace

import pytest

from atrox.domain.entities import (
    LabEnvironment,
    MachineConfiguration,
    NetworkAttachment,
    Snapshot,
    VirtualMachine,
    VirtualNetwork,
)
from atrox.domain.errors import (
    ConfirmationRequiredError,
    DomainValidationError,
    DuplicateEntityError,
    EntityNotFoundError,
    ExecutionBlockedError,
)
from atrox.domain.value_objects import (
    AuditEventType,
    FindingSeverity,
    LabPurpose,
    MachineState,
    NetworkAttachmentKind,
)
from tests.fakes import DEFAULT_NOW, ServiceGraph

DOMAIN = "flare-vm"
SESSION_URI = "qemu:///session"


def _configure(app: ServiceGraph, *kinds: NetworkAttachmentKind) -> None:
    app.infra.hypervisor.configurations[DOMAIN] = MachineConfiguration(
        name=DOMAIN,
        state=MachineState.SHUT_OFF,
        network_attachments=tuple(NetworkAttachment(kind, "virbr0") for kind in kinds),
        clipboard_sharing=False,
        usb_redirection=False,
    )


@pytest.fixture
def malware_lab(app: ServiceGraph) -> LabEnvironment:
    _configure(app, NetworkAttachmentKind.NONE)
    return app.labs.register("Análise", LabPurpose.MALWARE_ANALYSIS, DOMAIN, clean_snapshot="limpo")


@pytest.fixture
def pentest_lab(app: ServiceGraph) -> LabEnvironment:
    _configure(app, NetworkAttachmentKind.BRIDGE)
    return app.labs.register("Pentest", LabPurpose.PENTEST, DOMAIN)


def test_status_queries_hypervisor_with_configured_uri(app: ServiceGraph) -> None:
    store = app.infra.settings_store
    store.save(replace(store.load(), virtualization=replace(store.load().virtualization, connection_uri=SESSION_URI)))

    status = app.labs.status()

    assert status.operational
    assert app.infra.hypervisor.queried_uris == [SESSION_URI]


def test_machines_and_networks_come_from_hypervisor(app: ServiceGraph) -> None:
    machine = VirtualMachine("kali", MachineState.RUNNING)
    network = VirtualNetwork("isolated", NetworkAttachmentKind.ISOLATED, active=True)
    app.infra.hypervisor.machine_list.append(machine)
    app.infra.hypervisor.network_list.append(network)

    assert app.labs.machines() == (machine,)
    assert app.labs.networks() == (network,)


def test_register_persists_lab_with_defaults_and_audits(app: ServiceGraph) -> None:
    lab = app.labs.register("  Lab Web  ", LabPurpose.PENTEST, "  kali  ", clean_snapshot=" base ", notes="n")

    assert lab.id is not None
    assert (lab.name, lab.domain_name, lab.clean_snapshot) == ("Lab Web", "kali", "base")
    assert lab.connection_uri == "qemu:///system"
    assert lab.created_at == DEFAULT_NOW
    assert app.labs.labs() == (lab,)
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.LAB_REGISTERED
    assert event.details == {"domain": "kali", "purpose": "pentest"}


def test_register_accepts_explicit_connection_uri(app: ServiceGraph) -> None:
    lab = app.labs.register("Lab", LabPurpose.GENERAL, "kali", connection_uri=SESSION_URI)

    assert lab.connection_uri == SESSION_URI


def test_register_duplicate_name_is_rejected(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    with pytest.raises(DuplicateEntityError):
        app.labs.register(malware_lab.name, LabPurpose.GENERAL, "other-vm")


def test_register_invalid_domain_name_is_rejected(app: ServiceGraph) -> None:
    with pytest.raises(DomainValidationError):
        app.labs.register("Lab", LabPurpose.GENERAL, "--connect=evil")


def test_remove_deletes_and_audits(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    app.labs.remove(malware_lab.id or 0)

    assert app.labs.labs() == ()
    assert app.audit_types()[0] is AuditEventType.LAB_REMOVED


@pytest.mark.parametrize("operation", ["remove", "assess", "snapshots"])
def test_operations_on_unknown_lab_raise(app: ServiceGraph, operation: str) -> None:
    with pytest.raises(EntityNotFoundError):
        getattr(app.labs, operation)(404)


def test_assess_evaluates_described_machine(app: ServiceGraph, pentest_lab: LabEnvironment) -> None:
    assessment = app.labs.assess(pentest_lab.id or 0)

    assert assessment.purpose is LabPurpose.PENTEST
    assert not assessment.is_acceptable


@pytest.mark.parametrize("operation", ["start", "shutdown"])
def test_power_operations_require_confirmation(app: ServiceGraph, malware_lab: LabEnvironment, operation: str) -> None:
    with pytest.raises(ConfirmationRequiredError):
        getattr(app.labs, operation)(malware_lab.id or 0, confirmed=False)

    assert app.infra.hypervisor.started == []
    assert app.infra.hypervisor.stopped == []


def test_start_isolated_malware_lab_starts_and_audits(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    assessment = app.labs.start(malware_lab.id or 0, confirmed=True)

    assert assessment.is_acceptable
    assert app.infra.hypervisor.started == [("qemu:///system", DOMAIN)]
    assert app.audit_types()[0] is AuditEventType.VM_STARTED


@pytest.mark.parametrize(
    "kind", [NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.NAT, NetworkAttachmentKind.DIRECT]
)
def test_start_malware_lab_with_critical_findings_is_refused(
    app: ServiceGraph, malware_lab: LabEnvironment, kind: NetworkAttachmentKind
) -> None:
    _configure(app, kind)

    with pytest.raises(ExecutionBlockedError) as raised:
        app.labs.start(malware_lab.id or 0, confirmed=True)

    assert raised.value.reasons
    assert app.infra.hypervisor.started == []
    assert AuditEventType.VM_STARTED not in app.audit_types()


def test_start_non_malware_lab_returns_findings_without_blocking(
    app: ServiceGraph, pentest_lab: LabEnvironment
) -> None:
    assessment = app.labs.start(pentest_lab.id or 0, confirmed=True)

    assert FindingSeverity.CRITICAL in {finding.severity for finding in assessment.findings}
    assert app.infra.hypervisor.started == [("qemu:///system", DOMAIN)]


def test_shutdown_stops_vm_and_audits(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    app.labs.shutdown(malware_lab.id or 0, confirmed=True)

    assert app.infra.hypervisor.stopped == [("qemu:///system", DOMAIN)]
    assert app.audit_types()[0] is AuditEventType.VM_STOPPED


def test_snapshots_lists_hypervisor_snapshots(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    snapshot = Snapshot("limpo", is_current=True)
    app.infra.hypervisor.snapshot_map[DOMAIN] = [snapshot]

    assert app.labs.snapshots(malware_lab.id or 0) == (snapshot,)


def test_revert_requires_confirmation(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    app.infra.hypervisor.snapshot_map[DOMAIN] = [Snapshot("limpo")]

    with pytest.raises(ConfirmationRequiredError):
        app.labs.revert(malware_lab.id or 0, "limpo", confirmed=False)

    assert app.infra.hypervisor.reverted == []


def test_revert_unknown_snapshot_is_rejected(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    app.infra.hypervisor.snapshot_map[DOMAIN] = [Snapshot("limpo")]

    with pytest.raises(EntityNotFoundError):
        app.labs.revert(malware_lab.id or 0, "inexistente", confirmed=True)

    assert app.infra.hypervisor.reverted == []


def test_revert_known_snapshot_reverts_and_audits(app: ServiceGraph, malware_lab: LabEnvironment) -> None:
    app.infra.hypervisor.snapshot_map[DOMAIN] = [Snapshot("limpo")]

    app.labs.revert(malware_lab.id or 0, "limpo", confirmed=True)

    assert app.infra.hypervisor.reverted == [("qemu:///system", DOMAIN, "limpo")]
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.SNAPSHOT_REVERTED
    assert event.details["snapshot"] == "limpo"
