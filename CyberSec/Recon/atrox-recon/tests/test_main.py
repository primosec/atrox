from __future__ import annotations

import io
import json
import logging
import subprocess
import sys
from pathlib import Path

import pytest

from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.options import ReconOptions
from atrox_recon.application.service import ReconService
from atrox_recon.cli.app import EXIT_CANCELLED, EXIT_INVALID, EXIT_OK, EXIT_PARTIAL, run
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.errors import NetworkError
from atrox_recon.domain.intel import TlsHandshake
from atrox_recon.domain.result import ReconResult
from atrox_recon.domain.target import Target
from tests.fakes import (
    FakeDirectory,
    FakeHttpProbe,
    FakeJsonFetcher,
    FakeResolver,
    FakeTlsProbe,
    FixedClock,
    populated_resolver,
)
from tests.test_service_api import full_service

TOOL_ROOT = Path(__file__).resolve().parent.parent


class Factory:
    def __init__(self, service: ReconService | None = None) -> None:
        self.service = service or full_service()
        self.received: list[tuple[ReconConfig, str | None]] = []

    def __call__(self, config: ReconConfig, resolver: str | None, logger: logging.Logger) -> ReconService:
        self.received.append((config, resolver))
        return self.service


def invoke(*arguments: str, factory: Factory | None = None, home: Path | None = None) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    code = run(
        list(arguments),
        stdout=stdout,
        stderr=stderr,
        service_factory=factory or Factory(),
        environment={},
        home=home or Path("/nao/usado"),
        handle_signals=False,
    )
    return code, stdout.getvalue(), stderr.getvalue()


def test_without_arguments_shows_help() -> None:
    factory = Factory()

    code, out, _ = invoke(factory=factory)

    assert code == EXIT_OK
    assert "Uso: atrox-recon" in out
    assert "mostra a versão e sai" in out
    assert "show program" not in out
    assert factory.received == []


def test_plan_does_not_touch_network() -> None:
    resolver = populated_resolver()
    tls_probe = FakeTlsProbe(TlsHandshake(verified=True))

    code, out, _ = invoke(
        "example.com",
        "--plan",
        "--tls",
        "--http",
        factory=Factory(full_service(resolver=resolver, tls_probe=tls_probe)),
    )

    assert code == EXIT_OK
    assert "Consultas ATIVAS ao alvo solicitadas" in out
    assert resolver.calls == []
    assert tls_probe.calls == []


def test_plan_in_json() -> None:
    code, out, _ = invoke("example.com", "--plan", "--format=json")

    assert code == EXIT_OK
    assert json.loads(out)["target"]["value"] == "example.com"


def test_full_run_writes_reports(tmp_path: Path) -> None:
    code, out, err = invoke("example.com", "--output-dir", str(tmp_path / "saida"), "--report-format=txt")

    assert code == EXIT_OK, err
    assert "Consultas planejadas:" in out
    assert "Relatório de reconhecimento de example.com" in out
    reports = list((tmp_path / "saida").iterdir())
    assert len(reports) == 1
    assert reports[0].suffix == ".txt"


def test_default_report_directory_uses_home(tmp_path: Path) -> None:
    code, out, _ = invoke("example.com", home=tmp_path)

    assert code == EXIT_OK
    assert len(list((tmp_path / ".local/share/atrox-recon/reports").iterdir())) == 3
    assert "Relatórios gravados:" in out


def test_json_output_is_pure_json() -> None:
    code, out, _ = invoke("example.com", "--format", "json", "--no-report")

    assert code == EXIT_OK
    assert json.loads(out)["status"] == "ok"


def test_options_reach_service_configuration() -> None:
    factory = Factory()

    invoke("example.com", "--resolver", "192.0.2.53", "--timeout=12", "--budget=60", "--no-report", factory=factory)

    config, resolver = factory.received[0]
    assert resolver == "192.0.2.53"
    assert config.query_timeout == 12
    assert config.budget_seconds == 60


@pytest.mark.parametrize(
    "arguments",
    [
        ("not a target",),
        ("example.com", "--tls-inspect-invalid"),
        ("192.0.2.1", "--subdomains=www.example.com"),
    ],
)
def test_invalid_input_returns_code_two(arguments: tuple[str, ...]) -> None:
    code, _, err = invoke(*arguments, "--no-report")

    assert code == EXIT_INVALID
    assert err.startswith("Erro:")


@pytest.mark.parametrize("arguments", [("example.com", "--timeout=0"), ("example.com", "--resolver=dns.local")])
def test_argument_errors_exit_with_code_two(arguments: tuple[str, ...]) -> None:
    with pytest.raises(SystemExit) as error:
        invoke(*arguments)

    assert error.value.code == EXIT_INVALID


def test_partial_result_returns_code_one() -> None:
    directory = FakeDirectory()
    directory.error = NetworkError("fora")

    code, _, _ = invoke("example.com", "--no-report", factory=Factory(full_service(directory=directory)))

    assert code == EXIT_PARTIAL


class CancellingService(ReconService):
    def analyze(
        self,
        target: Target | str,
        options: ReconOptions | None = None,
        cancellation: CancellationToken | None = None,
    ) -> ReconResult:
        if cancellation is not None:
            cancellation.cancel()
        return super().analyze(target, options, cancellation)


def test_cancelled_result_returns_code_three() -> None:
    service = CancellingService(
        config=ReconConfig(),
        resolver=FakeResolver(),
        rdap_directory=FakeDirectory(),
        json_fetcher=FakeJsonFetcher(),
        tls_probe=FakeTlsProbe(TlsHandshake(verified=True)),
        http_probe=FakeHttpProbe(),
        clock=FixedClock(),
    )

    code, _, _ = invoke("example.com", "--no-report", factory=Factory(service))

    assert code == EXIT_CANCELLED


def test_report_failure_is_reported(tmp_path: Path) -> None:
    blocker = tmp_path / "arquivo"
    blocker.write_text("x")

    code, _, err = invoke("example.com", "--output-dir", str(blocker / "sub"))

    assert code == EXIT_PARTIAL
    assert "Erro ao gravar relatórios" in err


def test_entrypoint_runs_as_script() -> None:
    completed = subprocess.run(
        [sys.executable, str(TOOL_ROOT / "main.py"), "example.com", "--plan", "--resolver", "192.0.2.53"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=TOOL_ROOT,
    )

    assert completed.returncode == EXIT_OK, completed.stderr
    assert "Consultas planejadas:" in completed.stdout
