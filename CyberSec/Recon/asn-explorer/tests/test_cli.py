from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from asn_explorer import TOOL_VERSION
from asn_explorer.application.service import ExplorerService
from asn_explorer.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from asn_explorer.domain.errors import NetworkError
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import RoutingOverview
from asn_explorer.reports.atrox_result import RESULT_FILE_VARIABLE
from tests.fakes import FakeRegistry, FakeRouting, build_service

TOOL_ROOT = Path(__file__).resolve().parent.parent


class InterruptingRouting(FakeRouting):
    def overview(self, asn: int, *, timeout: float) -> RoutingOverview:
        raise KeyboardInterrupt


def _run(
    argv: list[str],
    registry: FakeRegistry | None = None,
    routing: FakeRouting | None = None,
    environment: dict[str, str] | None = None,
) -> tuple[int, str, str, FakeRegistry, FakeRouting]:
    chosen_registry = registry or FakeRegistry()
    chosen_routing = routing or FakeRouting()
    out, err = io.StringIO(), io.StringIO()

    def factory() -> ExplorerService:
        return build_service(chosen_registry, chosen_routing)

    code = run(
        argv, stdout=out, stderr=err, service_factory=factory, environment=environment or {}, handle_signals=False
    )
    return code, out.getvalue(), err.getvalue(), chosen_registry, chosen_routing


def test_without_target_prints_portuguese_help() -> None:
    code, out, _, registry, routing = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: asn-explorer")
    assert "mostra a versão e sai" in out
    assert "show program" not in out
    assert registry.calls == []
    assert routing.calls == []


def test_plan_does_not_touch_sources() -> None:
    code, out, _, registry, routing = _run(["AS13335", "--plan"])

    assert code == EXIT_OK
    assert "Consultas planejadas:" in out
    assert "autnum/13335" in out
    assert registry.calls == []
    assert routing.calls == []


def test_plan_in_json() -> None:
    code, out, _, _, _ = _run(["1.1.1.1", "--plan", "--format=json"])

    assert code == EXIT_OK
    assert json.loads(out)["plan"][0]["section"] == "origin"


def test_text_run_prints_plan_then_result() -> None:
    code, out, err, _, _ = _run(["AS13335"])

    assert code == EXIT_OK
    assert out.index("Consultas planejadas:") < out.index("Registro (RDAP)")
    assert err == ""


def test_json_run_is_pure_json() -> None:
    code, out, _, _, _ = _run(["13335", "--format=json", "--max-prefixes=1"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["status"] == "ok"
    assert len(document["prefixes"]["listed"]) == 1


def test_nothing_obtained_exits_with_failure() -> None:
    failure = NetworkError("sem rede")
    code, out, _, _, _ = _run(
        ["AS13335"], FakeRegistry(error=failure), FakeRouting(errors=dict.fromkeys(Section, failure))
    )

    assert code == EXIT_FAILED
    assert "Erro em Registro (RDAP): sem rede" in out


def test_partial_result_still_exits_ok() -> None:
    code, _, _, _, _ = _run(["AS13335"], routing=FakeRouting(errors={Section.PREFIXES: NetworkError("503")}))

    assert code == EXIT_OK


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["AS64512"], "uso privado"),
        (["example.com"], "Domínios não são aceitos"),
        (["1.1.1.1", "--registry-only"], "registry-only"),
    ],
)
def test_invalid_input_exits_with_usage_code(argv: list[str], message: str) -> None:
    code, out, err, registry, _ = _run(argv)

    assert code == EXIT_INVALID
    assert message in err
    assert out == ""
    assert registry.calls == []


@pytest.mark.parametrize("argument", ["--timeout=0", "--timeout=46", "--max-prefixes=10001", "--max-neighbours=x"])
def test_out_of_range_arguments_are_rejected(argument: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        _run(["AS13335", argument])

    assert caught.value.code == EXIT_INVALID
    assert "Erro nos argumentos" in capsys.readouterr().err


def test_interruption_exits_with_code_three() -> None:
    code, _, err, _, _ = _run(["AS13335"], routing=InterruptingRouting())

    assert code == EXIT_INTERRUPTED
    assert "Interrompido" in err


def test_result_file_is_written_when_requested(tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    code, _, _, _, _ = _run(["AS13335"], environment={RESULT_FILE_VARIABLE: str(path)})

    assert code == EXIT_OK
    assert json.loads(path.read_text(encoding="utf-8"))["Organização"] == "Example Networks, Inc."


def test_result_file_failure_is_only_a_warning(tmp_path: Path) -> None:
    code, _, err, _, _ = _run(["AS13335"], environment={RESULT_FILE_VARIABLE: str(tmp_path / "falta" / "r.json")})

    assert code == EXIT_OK
    assert "Aviso: não foi possível gravar o resultado estruturado" in err


def test_entrypoint_runs_plan_in_subprocess() -> None:
    completed = subprocess.run(
        [sys.executable, "main.py", "AS13335", "--plan"],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode == EXIT_OK
    assert "ATROX ASN Explorer" in completed.stdout


def test_version_flag() -> None:
    completed = subprocess.run(
        [sys.executable, "main.py", "--version"],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.stdout.strip() == f"ATROX ASN Explorer {TOOL_VERSION}"
