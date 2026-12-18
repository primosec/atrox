from __future__ import annotations

import io
import json
import signal
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from port_inventory.application.options import InventoryOptions
from port_inventory.application.service import InventoryService
from port_inventory.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from port_inventory.composition import create_inventory_service
from port_inventory.domain.result import PortState, ProbeOutcome
from port_inventory.reports.atrox_result import MAX_VALUE_LENGTH, RESULT_FILE_VARIABLE, result_fields, write_result_file
from port_inventory.reports.json_report import render_json
from port_inventory.reports.text_report import render_text
from tests.fakes import OPEN, FakeResolver, FakeSweeper, build_service

TOOL_ROOT = Path(__file__).resolve().parent.parent


def _run(
    argv: list[str], sweeper: FakeSweeper | None = None, environment: dict[str, str] | None = None
) -> tuple[int, str, str, FakeSweeper]:
    chosen = sweeper or FakeSweeper({("10.0.0.1", 23): ProbeOutcome(PortState.OPEN, banner="login:")})
    out, err = io.StringIO(), io.StringIO()

    def factory() -> InventoryService:
        return build_service(chosen, FakeResolver({"fora.lab": ("8.8.8.8",)}))

    code = run(
        argv, stdout=out, stderr=err, service_factory=factory, environment=environment or {}, handle_signals=False
    )
    return code, out.getvalue(), err.getvalue(), chosen


def test_help_is_portuguese() -> None:
    code, out, _, sweeper = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: port-inventory")
    assert "show program" not in out
    assert sweeper.settings == []


def test_plan_never_connects() -> None:
    code, out, _, sweeper = _run(["10.0.0.1", "--plan", "--ports=22,80-81"])

    assert code == EXIT_OK
    assert "3 (informadas em --ports): 22,80-81" in out
    assert "ativa, contato direto com o alvo" in out
    assert sweeper.settings == []


def test_plan_in_json() -> None:
    _, out, _, _ = _run(["10.0.0.1", "--plan", "--format=json", "--ports=22"])

    assert json.loads(out)["plan"]["connections"] == 1


def test_text_report() -> None:
    code, out, _, _ = _run(["10.0.0.1", "--ports=22,23", "--banner"])

    assert code == EXIT_OK
    assert "Host 10.0.0.1 (1 aberta(s))" in out
    assert "banner: login:" in out
    assert "10.0.0.1:23 Telnet: protocolo sem criptografia" in out


def test_json_report() -> None:
    code, out, _, _ = _run(["10.0.0.1", "--ports=22,23", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["status"] == "ok"
    assert document["connections"] == {"planned": 2, "tested": 2, "untested": 0}
    assert document["hosts"][0]["open"][0]["port"] == 23
    assert document["hosts"][0]["closed"] == 1


@pytest.mark.parametrize(
    "argv", [["8.8.8.8"], ["fora.lab"], ["8.8.8.0/24", "--authorized-public"], ["10.0.0.1", "--ports="], ["10.0.0.1/8"]]
)
def test_invalid_or_out_of_scope_input(argv: list[str]) -> None:
    code, _, err, sweeper = _run(argv)

    assert code == EXIT_INVALID
    assert err.startswith("Erro: ")
    assert sweeper.settings == []


def test_abbreviated_authorization_is_not_accepted() -> None:
    with pytest.raises(SystemExit) as caught:
        _run(["8.8.8.8", "--auth"])
    assert caught.value.code == EXIT_INVALID


def test_interrupted_and_partial_results() -> None:
    code, out, _, _ = _run(["10.0.0.1"], FakeSweeper(limit=2, interrupted=True))
    assert code == EXIT_INTERRUPTED
    assert "interrompido, resultado parcial" in out

    code, out, _, _ = _run(["10.0.0.1", "--format=json"], FakeSweeper(limit=2, out_of_time=True))
    assert code == EXIT_OK
    assert json.loads(out)["status"] == "partial"


def test_resolution_failure_exits_with_one() -> None:
    code, out, _, _ = _run(["nada.lab"])

    assert code == EXIT_FAILED
    assert "Não foi possível resolver nada.lab" in out


def test_result_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    _run(["10.0.0.1", "--ports=22,23"], environment={RESULT_FILE_VARIABLE: str(path)})

    fields = json.loads(path.read_text(encoding="utf-8"))
    assert fields["Portas abertas"] == 1
    assert fields["Abertas"] == "10.0.0.1:23 Telnet"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_result_file_does_not_follow_symlinks(tmp_path: Path) -> None:
    secret = tmp_path / "segredo"
    secret.write_text("intacto", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(secret)

    code, _, err, _ = _run(["10.0.0.1"], environment={RESULT_FILE_VARIABLE: str(link)})

    assert code == EXIT_OK
    assert "Aviso" in err
    assert secret.read_text(encoding="utf-8") == "intacto"


def test_worst_case_output_fits_the_atrox_limits(tmp_path: Path) -> None:
    noisy = FakeSweeper(default=ProbeOutcome(PortState.OPEN, banner="x" * 160))
    result = build_service(noisy).inventory("192.168.1.0/24")

    assert len(render_text(result).encode()) < 1_048_576
    assert len(render_json(result).encode()) < 1_048_576
    fields = result_fields(result)
    assert all(len(str(value)) <= MAX_VALUE_LENGTH for value in fields.values())
    write_result_file(result, tmp_path / "r.json")
    assert (tmp_path / "r.json").stat().st_size < 65_536
    assert "além do limite de listagem" in render_text(result)


def test_ipv6_addresses_are_bracketed() -> None:
    result = build_service(FakeSweeper(default=OPEN)).inventory("::1", InventoryOptions(ports=(22,)))

    assert result_fields(result)["Abertas"] == "[::1]:22 SSH"


def test_real_inventory_against_local_server(serve: Callable[[bytes], int]) -> None:
    port = serve(b"SSH-2.0-laboratorio\r\n")

    result = create_inventory_service().inventory("127.0.0.1", InventoryOptions(ports=(port,), banner=True))

    assert result.hosts[0].open_ports[0].banner == "SSH-2.0-laboratorio"


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM do POSIX")
def test_sigterm_delivers_partial_result() -> None:
    with subprocess.Popen(
        [sys.executable, "main.py", "127.0.0.1", "--ports=1-200", "--rate=10", "--format=json"],
        cwd=TOOL_ROOT,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        time.sleep(1.5)
        process.send_signal(signal.SIGTERM)
        out, _ = process.communicate(timeout=5)

    document = json.loads(out)
    assert process.returncode == EXIT_INTERRUPTED
    assert document["status"] == "interrupted"
    assert 0 < document["connections"]["tested"] < 200
