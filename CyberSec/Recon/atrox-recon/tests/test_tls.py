from __future__ import annotations

import ssl
from datetime import UTC, datetime, timedelta

import pytest

from atrox_recon.domain.errors import NetworkError, ProtocolError, QueryTimeoutError, TlsProtocolError
from atrox_recon.domain.findings import Severity
from atrox_recon.domain.intel import TlsHandshake
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.infrastructure.tls_probe import SocketTlsProbe, TlsSession
from atrox_recon.infrastructure.x509_der import parse_certificate
from atrox_recon.modules.tls_inspector import build_report, certificate_covers, inspect_tls, tls_findings
from tests.fakes import NOW, FakeTlsProbe, certificate, make_context


def test_parse_certificate_fixture(certificate_der: bytes) -> None:
    info = parse_certificate(certificate_der)

    assert info.subject == "C=BR, O=ATROX Teste, CN=teste.example"
    assert info.issuer == info.subject
    assert info.common_name == "teste.example"
    assert info.subject_alternative_names == ("DNS:teste.example", "DNS:*.teste.example", "IP:192.0.2.10")
    assert info.not_before == datetime(2026, 12, 17, 21, 39, 13, tzinfo=UTC)
    assert info.not_after == datetime(2054, 5, 4, 21, 39, 13, tzinfo=UTC)
    assert info.serial_number == "37:26:93:D2:3F:F7:E2:E8:84:95:94:A4:00:7D:8C:58:84:8B:B3:85"
    assert info.signature_algorithm == "ecdsa-with-SHA256"
    assert info.sha256_fingerprint.startswith("07:8F:03:1F")
    assert info.self_signed


@pytest.mark.parametrize("damage", [lambda der: der[:-1], lambda der: der + b"\x00", lambda der: b"\x30\x84" + der])
def test_parse_certificate_rejects_damaged_der(certificate_der: bytes, damage: object) -> None:
    assert callable(damage)
    with pytest.raises(ProtocolError):
        parse_certificate(damage(certificate_der))


def test_parse_certificate_rejects_garbage() -> None:
    with pytest.raises(ProtocolError):
        parse_certificate(b"\x30\x03\x02\x01\x01")


@pytest.mark.parametrize(
    ("host", "covered"),
    [
        ("example.com", True),
        ("www.example.com", True),
        ("a.b.example.com", False),
        ("example.org", False),
    ],
)
def test_certificate_covers_dns_names(host: str, covered: bool) -> None:
    assert certificate_covers(host, certificate()) is covered


def test_certificate_covers_ip_names() -> None:
    info = certificate(names=("IP:192.0.2.10", "IP:2001:db8::1"))

    assert certificate_covers("192.0.2.10", info)
    assert certificate_covers("2001:DB8::1", info)
    assert not certificate_covers("192.0.2.11", info)


def test_tls_findings_for_problematic_certificate() -> None:
    handshake = TlsHandshake(
        verified=False,
        tls_version="TLSv1.1",
        verification_error="certificate has expired",
        certificate=certificate(not_after=NOW - timedelta(days=2), self_signed=True, algorithm="sha1WithRSAEncryption"),
    )
    report = build_report("outro.test", 443, handshake, NOW, inspected_without_verification=True)

    findings = {finding.code: finding.severity for finding in tls_findings(report, NOW, expiring_days=30)}

    assert findings == {
        "tls.unverified": Severity.HIGH,
        "tls.weak_protocol": Severity.HIGH,
        "tls.expired": Severity.HIGH,
        "tls.self_signed": Severity.MEDIUM,
        "tls.weak_signature": Severity.MEDIUM,
        "tls.name_mismatch": Severity.HIGH,
    }
    assert report.days_remaining == -2


def test_tls_findings_for_expiring_and_future_certificate() -> None:
    handshake = TlsHandshake(
        verified=True,
        tls_version="TLSv1.3",
        certificate=certificate(not_after=NOW + timedelta(days=5), not_before=NOW + timedelta(days=1)),
    )
    report = build_report("example.com", 443, handshake, NOW, inspected_without_verification=False)

    codes = {finding.code for finding in tls_findings(report, NOW, expiring_days=30)}

    assert codes == {"tls.expiring", "tls.not_yet_valid"}


def test_inspect_tls_with_valid_certificate() -> None:
    probe = FakeTlsProbe(TlsHandshake(verified=True, tls_version="TLSv1.3", certificate=certificate()))

    with make_context() as context:
        outcome = inspect_tls(context, probe, "example.com", allow_unverified=False)

    assert outcome.status is ModuleStatus.OK
    assert outcome.findings == ()
    assert probe.calls == [("example.com", 443, True)]


def test_inspect_tls_does_not_bypass_validation_without_flag() -> None:
    probe = FakeTlsProbe(TlsHandshake(verified=False, verification_error="self-signed certificate"))

    with make_context() as context:
        outcome = inspect_tls(context, probe, "example.com", allow_unverified=False)

    assert probe.calls == [("example.com", 443, True)]
    assert outcome.data is not None
    assert outcome.data.certificate is None
    assert "--tls-inspect-invalid" in outcome.note
    assert outcome.findings[0].code == "tls.unverified"


def test_inspect_tls_reads_invalid_certificate_only_when_allowed() -> None:
    probe = FakeTlsProbe(
        TlsHandshake(verified=False, verification_error="self-signed certificate"),
        TlsHandshake(verified=False, tls_version="TLSv1.3", certificate=certificate(self_signed=True)),
    )

    with make_context() as context:
        outcome = inspect_tls(context, probe, "example.com", allow_unverified=True)

    assert [call[2] for call in probe.calls] == [True, False]
    assert outcome.data is not None
    assert outcome.data.inspected_without_verification
    assert outcome.data.verification_error == "self-signed certificate"
    assert "tls.self_signed" in {finding.code for finding in outcome.findings}


def test_inspect_tls_reports_protocol_refusal() -> None:
    probe = FakeTlsProbe(TlsProtocolError("versões de TLS recusadas"))

    with make_context() as context:
        outcome = inspect_tls(context, probe, "legado.test", allow_unverified=False)

    assert outcome.findings[0].code == "tls.protocol"


class ScriptedConnector:
    def __init__(self, result: TlsSession | Exception) -> None:
        self.result = result
        self.contexts: list[ssl.SSLContext] = []

    def __call__(self, host: str, port: int, context: ssl.SSLContext, timeout: float) -> TlsSession:
        self.contexts.append(context)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_probe_parses_certificate_with_verified_context(certificate_der: bytes) -> None:
    connector = ScriptedConnector(TlsSession(certificate_der, "TLSv1.3", "TLS_AES_256_GCM_SHA384", "192.0.2.10"))

    handshake = SocketTlsProbe(connector).handshake("teste.example", 443, verify=True, timeout=1)

    assert handshake.verified
    assert handshake.certificate is not None
    assert handshake.certificate.common_name == "teste.example"
    assert connector.contexts[0].verify_mode is ssl.CERT_REQUIRED
    assert connector.contexts[0].check_hostname


def test_probe_uses_unverified_context_only_on_request(certificate_der: bytes) -> None:
    connector = ScriptedConnector(TlsSession(certificate_der, "TLSv1.2", "x", "192.0.2.10"))

    handshake = SocketTlsProbe(connector).handshake("teste.example", 443, verify=False, timeout=1)

    assert not handshake.verified
    assert connector.contexts[0].verify_mode is ssl.CERT_NONE


def test_probe_reports_verification_failure_without_raising() -> None:
    error = ssl.SSLCertVerificationError("falhou")
    error.verify_message = "certificate has expired"

    handshake = SocketTlsProbe(ScriptedConnector(error)).handshake("example.com", 443, verify=True, timeout=1)

    assert not handshake.verified
    assert handshake.verification_error == "certificate has expired"


def protocol_error(reason: str) -> ssl.SSLError:
    error = ssl.SSLError(1, reason)
    error.reason = reason
    return error


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (protocol_error("UNSUPPORTED_PROTOCOL"), TlsProtocolError),
        (protocol_error("WRONG_VERSION_NUMBER"), NetworkError),
        (TimeoutError(), QueryTimeoutError),
        (ConnectionRefusedError(111, "recusada"), NetworkError),
    ],
)
def test_probe_translates_errors(failure: Exception, expected: type[Exception]) -> None:
    with pytest.raises(expected):
        SocketTlsProbe(ScriptedConnector(failure)).handshake("example.com", 443, verify=True, timeout=1)


def test_default_connector_is_blocked_in_tests() -> None:
    with pytest.raises((NetworkError, RuntimeError)):
        SocketTlsProbe().handshake("example.com", 443, verify=True, timeout=0.5)
