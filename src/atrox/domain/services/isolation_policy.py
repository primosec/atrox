from __future__ import annotations

from atrox.domain.entities import IsolationAssessment, IsolationFinding, MachineConfiguration
from atrox.domain.value_objects import FindingSeverity, LabPurpose, NetworkAttachmentKind

_EXTERNAL_NETWORK_KINDS = frozenset(
    {NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.DIRECT, NetworkAttachmentKind.NAT, NetworkAttachmentKind.USER}
)


class IsolationPolicy:
    def evaluate(self, machine: MachineConfiguration, purpose: LabPurpose) -> IsolationAssessment:
        strict = purpose is LabPurpose.MALWARE_ANALYSIS
        findings = (
            *self._network_findings(machine, strict),
            *self._sharing_findings(machine, strict),
            *self._unverified_findings(machine),
        )
        return IsolationAssessment(machine=machine, purpose=purpose, findings=findings)

    def _network_findings(self, machine: MachineConfiguration, strict: bool) -> tuple[IsolationFinding, ...]:
        findings: list[IsolationFinding] = []
        for attachment in machine.network_attachments:
            if attachment.kind in (NetworkAttachmentKind.BRIDGE, NetworkAttachmentKind.DIRECT):
                findings.append(
                    IsolationFinding(
                        FindingSeverity.CRITICAL,
                        f"Interface em modo {attachment.kind.value} conectada a {attachment.source or 'rede do host'}",
                    )
                )
            elif attachment.kind in _EXTERNAL_NETWORK_KINDS:
                severity = FindingSeverity.CRITICAL if strict else FindingSeverity.WARNING
                findings.append(
                    IsolationFinding(severity, f"Interface com saída para rede externa ({attachment.kind.value})")
                )
            elif attachment.kind is NetworkAttachmentKind.UNKNOWN:
                findings.append(
                    IsolationFinding(FindingSeverity.WARNING, "Interface de rede com modo não identificado")
                )
            elif strict and attachment.kind is NetworkAttachmentKind.ISOLATED:
                findings.append(
                    IsolationFinding(FindingSeverity.INFO, "Rede isolada presente; recomenda-se desativar a rede")
                )
        return tuple(findings)

    def _sharing_findings(self, machine: MachineConfiguration, strict: bool) -> tuple[IsolationFinding, ...]:
        severity = FindingSeverity.CRITICAL if strict else FindingSeverity.WARNING
        findings: list[IsolationFinding] = []
        if machine.shared_folders:
            findings.append(
                IsolationFinding(severity, "Pastas compartilhadas com o host: " + ", ".join(machine.shared_folders))
            )
        if machine.clipboard_sharing:
            findings.append(IsolationFinding(severity, "Clipboard compartilhado com o host"))
        if machine.usb_redirection:
            findings.append(IsolationFinding(severity, "Redirecionamento USB habilitado"))
        return tuple(findings)

    def _unverified_findings(self, machine: MachineConfiguration) -> tuple[IsolationFinding, ...]:
        findings: list[IsolationFinding] = []
        if machine.clipboard_sharing is None:
            findings.append(
                IsolationFinding(FindingSeverity.WARNING, "Não foi possível verificar o compartilhamento de clipboard")
            )
        findings.append(
            IsolationFinding(
                FindingSeverity.INFO,
                "A avaliação cobre apenas a configuração declarada da VM e não garante isolamento absoluto",
            )
        )
        return tuple(findings)
