from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tech_fingerprint import TOOL_VERSION
from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.application.service import FingerprintService
from tech_fingerprint.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from tech_fingerprint.domain.errors import NetworkError
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.target import WebTarget
from tests.fakes import FakeFetcher, build_service, make_page

TOOL_ROOT = Path(__file__).resolve().parent.parent


class InterruptingFetcher(FakeFetcher):
    def fetch(self, target: WebTarget, options: FingerprintOptions) -> Page:
        raise KeyboardInterrupt


def _run(
    argv: list[str], fetcher: FakeFetcher | None = None, environment: dict[str, str] | None = None
) -> tuple[int, str, str, FakeFetcher]:
    chosen = fetcher or FakeFetcher(make_page(headers=[("Server", "nginx/1.25.3")]))
    out, err = io.StringIO(), io.StringIO()

    def factory() -> FingerprintService:
        return build_service(chosen)

    code = run(
        argv, stdout=out, stderr=err, service_factory=factory, environment=environment or {}, handle_signals=False
    )
    return code, out.getvalue(), err.getvalue(), chosen


def test_without_target_prints_help() -> None:
    code, out, _, fetcher = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: tech-fingerprint")
    assert "mostra a versão e sai" in out
    assert "show program" not in out
    assert fetcher.calls == []


def test_plan_does_not_touch_network() -> None:
    code, out, _, fetcher = _run(["example.com", "--plan", "--tls-no-verify"])

    assert code == EXIT_OK
    assert "[ativa, contato direto com o alvo] GET https://example.com/" in out
    assert "certificado TLS NÃO validado" in out
    assert fetcher.calls == []


def test_plan_in_json_identifies_the_tool() -> None:
    code, out, _, fetcher = _run(["example.com", "--plan", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["schema_version"] == 1
    assert document["tool"] == {"id": "recon.tech_fingerprint", "version": TOOL_VERSION}
    assert fetcher.calls == []


def test_text_run_prints_plan_then_result() -> None:
    code, out, _, fetcher = _run(["example.com", "--timeout=5", "--max-kb=64", "--max-redirects=1"])

    assert code == EXIT_OK
    assert out.index("Requisições planejadas") < out.index("Servidor web: nginx 1.25.3")
    _, options = fetcher.calls[0]
    assert options == FingerprintOptions(timeout=5.0, max_bytes=64 * 1_024, max_redirects=1, verify_tls=True)


def test_json_run_is_pure_json() -> None:
    code, out, _, _ = _run(["example.com", "--format=json"])

    assert code == EXIT_OK
    assert json.loads(out)["technologies"][0]["name"] == "nginx"


def test_failure_returns_exit_one() -> None:
    code, out, _, _ = _run(["example.com"], FakeFetcher(error=NetworkError("Falha de comunicação com example.com: x")))

    assert code == EXIT_FAILED
    assert "Erro: Falha de comunicação com example.com: x" in out


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["ftp://example.com"], "Erro: Somente URLs http:// e https://"),
        (["https://user:pw@example.com"], "Erro: URLs com usuário ou senha"),
    ],
)
def test_invalid_target_returns_exit_two(argv: list[str], message: str) -> None:
    code, _, err, fetcher = _run(argv)

    assert code == EXIT_INVALID
    assert message in err
    assert fetcher.calls == []


@pytest.mark.parametrize(
    "argv", [["example.com", "--timeout=0"], ["example.com", "--max-kb=8"], ["example.com", "--max-redirects=9"]]
)
def test_out_of_range_arguments_exit_two(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run(argv, handle_signals=False)

    assert exit_info.value.code == EXIT_INVALID
    assert "Erro nos argumentos" in capsys.readouterr().err


def test_interruption_returns_exit_three() -> None:
    code, _, err, _ = _run(["example.com"], InterruptingFetcher())

    assert code == EXIT_INTERRUPTED
    assert "Interrompido" in err


def test_result_file_is_written_when_atrox_asks(tmp_path: Path) -> None:
    destination = tmp_path / "resultado.json"
    destination.touch(mode=0o600)

    code, _, _, _ = _run(["example.com"], environment={"ATROX_RESULT_FILE": str(destination)})

    assert code == EXIT_OK
    assert json.loads(destination.read_text(encoding="utf-8"))["Servidor web"] == "nginx 1.25.3"


def test_result_file_problem_is_a_warning(tmp_path: Path) -> None:
    code, _, err, _ = _run(["example.com"], environment={"ATROX_RESULT_FILE": str(tmp_path / "nao" / "existe.json")})

    assert code == EXIT_OK
    assert "Aviso: não foi possível gravar o resultado estruturado" in err


def test_entrypoint_runs_plan_in_subprocess() -> None:
    completed = subprocess.run(
        [sys.executable, "main.py", "example.com", "--plan"],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode == EXIT_OK
    assert f"ATROX Tech Fingerprint {TOOL_VERSION}" in completed.stdout
