from __future__ import annotations

import pytest

from atrox.domain.entities import IsolationAssessment, MachineConfiguration, NetworkAttachment
from atrox.domain.services import IsolationPolicy
from atrox.domain.value_objects import FindingSeverity, LabPurpose, MachineState, NetworkAttachmentKind

DISCLAIMER_FRAGMENT = "não garante isolamento absoluto"


@pytest.fixture
def policy() -> IsolationPolicy:
    return IsolationPolicy()


def _machine(
    *kinds: NetworkAttachmentKind,
    shared_folders: tuple[str, ...] = (),
    clipboard: bool | None = False,
    usb: bool | None = False,
) -> MachineConfiguration:
    return MachineConfiguration(
        name="lab-vm",
        state=MachineState.SHUT_OFF,
        network_attachments=tuple(NetworkAttachment(kind, "br0") for kind in kinds),
        shared_folders=shared_folders,
        clipboard_sharing=clipboard,
        usb_redirection=usb,
    )


def _severities(assessment: IsolationAssessment) -> list[FindingSeverity]:
    return [finding.severity for finding in assessment.findings]


def _non_info(assessment: IsolationAssessment) -> list[FindingSeverity]:
    return [severity for severity in _severities(assessment) if severity is not FindingSeverity.INFO]


@pytest.mark.parametrize("purpose", list(LabPurpose))
def test_evaluate_always_includes_info_disclaimer(policy: IsolationPolicy, purpose: LabPurpose) -> None:
    assessment = policy.evaluate(_machine(), purpose)

    disclaimers = [finding for finding in assessment.findings if DISCLAIMER_FRAGMENT in finding.message]
    assert len(disclaimers) == 1
    assert disclaimers[0].severity is FindingSeverity.INFO


def test_evaluate_isolated_machine_for_general_purpose_is_clean(policy: IsolationPolicy) -> None:
    assessment = policy.evaluate(_machine(NetworkAttachmentKind.ISOLATED), LabPurpose.GENERAL)

    assert _non_info(assessment) == []
    assert assessment.is_acceptable


@pytest.mark.parametrize("purpose", list(LabPurpose))
@pytest.mark.parametrize("kind", [NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.DIRECT])
def test_evaluate_host_network_attachment_is_always_critical(
    policy: IsolationPolicy, kind: NetworkAttachmentKind, purpose: LabPurpose
) -> None:
    assessment = policy.evaluate(_machine(kind), purpose)

    assert _non_info(assessment) == [FindingSeverity.CRITICAL]
    assert "br0" in assessment.findings[0].message
    assert not assessment.is_acceptable


@pytest.mark.parametrize("kind", [NetworkAttachmentKind.NAT, NetworkAttachmentKind.USER])
@pytest.mark.parametrize(
    ("purpose", "expected"),
    [
        (LabPurpose.GENERAL, FindingSeverity.WARNING),
        (LabPurpose.PENTEST, FindingSeverity.WARNING),
        (LabPurpose.MALWARE_ANALYSIS, FindingSeverity.CRITICAL),
    ],
)
def test_evaluate_outbound_network_severity_depends_on_purpose(
    policy: IsolationPolicy, kind: NetworkAttachmentKind, purpose: LabPurpose, expected: FindingSeverity
) -> None:
    assessment = policy.evaluate(_machine(kind), purpose)

    assert _non_info(assessment) == [expected]


def test_evaluate_unknown_network_mode_is_warning(policy: IsolationPolicy) -> None:
    assessment = policy.evaluate(_machine(NetworkAttachmentKind.UNKNOWN), LabPurpose.GENERAL)

    assert _non_info(assessment) == [FindingSeverity.WARNING]


def test_evaluate_isolated_network_in_malware_lab_adds_info_recommendation(policy: IsolationPolicy) -> None:
    assessment = policy.evaluate(_machine(NetworkAttachmentKind.ISOLATED), LabPurpose.MALWARE_ANALYSIS)

    assert _severities(assessment).count(FindingSeverity.INFO) == 2
    assert assessment.is_acceptable


def test_evaluate_machine_without_network_in_malware_lab_is_acceptable(policy: IsolationPolicy) -> None:
    assessment = policy.evaluate(_machine(NetworkAttachmentKind.NONE), LabPurpose.MALWARE_ANALYSIS)

    assert _non_info(assessment) == []
    assert assessment.is_acceptable


@pytest.mark.parametrize(
    ("machine", "fragment"),
    [
        (_machine(shared_folders=("/home/user", "/srv")), "/home/user, /srv"),
        (_machine(clipboard=True), "Clipboard"),
        (_machine(usb=True), "USB"),
    ],
)
@pytest.mark.parametrize(
    ("purpose", "expected"),
    [(LabPurpose.PENTEST, FindingSeverity.WARNING), (LabPurpose.MALWARE_ANALYSIS, FindingSeverity.CRITICAL)],
)
def test_evaluate_host_sharing_severity_depends_on_purpose(
    policy: IsolationPolicy,
    machine: MachineConfiguration,
    fragment: str,
    purpose: LabPurpose,
    expected: FindingSeverity,
) -> None:
    assessment = policy.evaluate(machine, purpose)

    matching = [finding for finding in assessment.findings if fragment in finding.message]
    assert [finding.severity for finding in matching] == [expected]


def test_evaluate_unknown_clipboard_state_is_warning(policy: IsolationPolicy) -> None:
    assessment = policy.evaluate(_machine(clipboard=None), LabPurpose.MALWARE_ANALYSIS)

    assert _non_info(assessment) == [FindingSeverity.WARNING]
    assert "clipboard" in assessment.findings[0].message


def test_evaluate_keeps_machine_and_purpose(policy: IsolationPolicy) -> None:
    machine = _machine()

    assessment = policy.evaluate(machine, LabPurpose.PENTEST)

    assert assessment.machine is machine
    assert assessment.purpose is LabPurpose.PENTEST


def test_evaluate_accumulates_findings_for_every_interface(policy: IsolationPolicy) -> None:
    machine = _machine(NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.NAT, usb=True)

    assessment = policy.evaluate(machine, LabPurpose.MALWARE_ANALYSIS)

    assert _non_info(assessment) == [FindingSeverity.CRITICAL] * 3
