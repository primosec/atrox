from __future__ import annotations

import errno
import io
import json
import signal
import socket
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from network_mapper.application.options import MapOptions
from network_mapper.application.service import NetworkMapService
from network_mapper.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from network_mapper.composition import create_map_service
from network_mapper.domain.environment import HostContext, NeighborReading
from network_mapper.domain.result import ProbeOutcome, ProbeState
from network_mapper.reports.atrox_result import MAX_VALUE_LENGTH, RESULT_FILE_VARIABLE, result_fields, write_result_file
from network_mapper.reports.json_report import render_json
from network_mapper.reports.text_report import render_text
from tests.fakes import OPEN, REFUSED, FakeEnvironment, FakeResolver, FakeSweeper, build_service, neighbor

TOOL_ROOT = Path(__file__).resolve().parent.parent
LAN_READING = NeighborReading(True, (neighbor("192.168.10.30", "52:54:00:12:34:56"),))


def _sweeper() -> FakeSweeper:
    return FakeSweeper({("192.168.10.1", 80): OPEN, ("192.168.10.1", 53): OPEN, ("192.168.10.20", 22): REFUSED})


def _run(
    argv: list[str],
    sweeper: FakeSweeper | None = None,
    environment: FakeEnvironment | None = None,
    variables: dict[str, str] | None = None,
) -> tuple[int, str, str, FakeSweeper]:
    chosen = sweeper or _sweeper()
    place = environment or FakeEnvironment(reading=LAN_READING)
    out, err = io.StringIO(), io.StringIO()

    def factory() -> NetworkMapService:
        return build_service(chosen, place, FakeResolver({"192.168.10.1": "roteador.lab"}))

    code = run(argv, stdout=out, stderr=err, service_factory=factory, environment=variables or {}, handle_signals=False)
    return code, out.getvalue(), err.getvalue(), chosen


def test_help_is_portuguese() -> None:
    code, out, _, sweeper = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: network-mapper")
    assert "show program" not in out
    assert sweeper.settings == []


def test_plan_never_connects() -> None:
    code, out, _, sweeper = _run(["192.168.10.0/24", "--plan"])

    assert code == EXIT_OK
    assert "1.778, no máximo 100 por segundo" in out
    assert "22 SSH, 53 DNS, 80 HTTP" in out
    assert sweeper.settings == []


def test_local_plan_in_json() -> None:
    environment = FakeEnvironment()

    code, out, _, sweeper = _run(["--local", "--plan", "--format=json"], environment=environment)

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["target"] == {
        "kind": "local",
        "value": "redes deste computador (--local)",
        "networks": ["192.168.10.0/24"],
    }
    assert document["plan"]["connections"] == 1_778
    assert sweeper.settings == []
    assert environment.calls == ["context", "source 192.168.10.1"]


def test_text_report_has_table_and_map() -> None:
    code, out, _, _ = _run(["192.168.10.0/24", "--names"])

    assert code == EXIT_OK
    assert "Hosts ativos            3 de 254 (1 só pelo ARP)" in out
    assert "192.168.10.1   TCP aberta 53,80" in out
    assert "roteador.lab" in out
    assert "QEMU/KVM (máquina virtual)" in out
    assert "+-- 192.168.10.1    [gateway padrão] roteador.lab; serviços: DNS, HTTP" in out
    assert "+-- 192.168.10.20   [este computador]" in out


def test_json_report() -> None:
    code, out, _, _ = _run(["192.168.10.0/24", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["schema_version"] == 1
    assert document["status"] == "ok"
    assert document["connections"] == {"planned": 1_778, "tested": 1_778, "untested": 0, "failed": 0}
    assert document["environment"] == {
        "arp_cache": True,
        "default_gateways": ["192.168.10.1"],
        "this_computer": ["192.168.10.20"],
    }
    assert document["active_hosts"] == 3
    gateway, this_computer, virtual = document["hosts"]
    assert gateway["evidence"] == {"open_ports": [53, 80], "refused_ports": [], "arp": False}
    assert gateway["services"] == ["DNS", "HTTP"]
    assert gateway["markers"] == ["default-gateway"]
    assert this_computer["markers"] == ["this-computer"]
    assert virtual["mac"] == "52:54:00:12:34:56"
    assert (virtual["vendor"], virtual["device_kind"], virtual["mac_kind"]) == ("QEMU/KVM", "virtual", "local")


@pytest.mark.parametrize(
    "argv",
    [
        ["8.8.8.8"],
        ["8.8.8.0/24"],
        ["169.254.169.254"],
        ["servidor.lab"],
        ["10.0.0.0/16"],
        ["--rate=10"],
        ["--local", "10.0.0.1"],
        ["192.168.10.0/24", "--rate=1"],
    ],
)
def test_invalid_or_out_of_scope_input(argv: list[str]) -> None:
    code, _, err, sweeper = _run(argv)

    assert code == EXIT_INVALID
    assert err.startswith("Erro: ")
    assert sweeper.settings == []


def test_local_without_proc_explains_itself() -> None:
    code, _, err, _ = _run(["--local"], environment=FakeEnvironment(host_context=HostContext(available=False)))

    assert code == EXIT_INVALID
    assert "/proc/net" in err


@pytest.mark.parametrize("argv", [["--loc"], ["10.0.0.1", "--name"], ["10.0.0.1", "--rate=0"], ["10.0.0.1", "--x"]])
def test_bad_arguments_exit_with_two(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        _run(argv)
    assert caught.value.code == EXIT_INVALID


def test_interrupted_and_partial_results() -> None:
    code, out, _, _ = _run(["10.0.0.1"], FakeSweeper(limit=2, interrupted=True))
    assert code == EXIT_INTERRUPTED
    assert "interrompido, resultado parcial" in out

    code, out, _, _ = _run(["10.0.0.1", "--format=json"], FakeSweeper(limit=2, out_of_time=True))
    assert code == EXIT_OK
    assert json.loads(out)["status"] == "partial"


def test_only_local_failures_exit_with_one() -> None:
    broken = FakeSweeper(default=ProbeOutcome(ProbeState.ERROR, detail="Falha local ao conectar: Permission denied"))

    code, out, _, _ = _run(["10.0.0.1"], broken, FakeEnvironment())

    assert code == EXIT_FAILED
    assert "Permission denied" in out


def test_result_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    _run(["192.168.10.0/24", "--names"], variables={RESULT_FILE_VARIABLE: str(path)})

    fields = json.loads(path.read_text(encoding="utf-8"))
    assert fields["Hosts ativos"] == "3 de 254 (1 só pelo ARP)"
    assert fields["Quantidade de ativos"] == 3
    assert fields["Gateway padrão"] == "192.168.10.1"
    assert fields["Este computador"] == "192.168.10.20"
    assert fields["Ativos"].startswith("192.168.10.1 (gateway padrão, roteador.lab)")
    assert fields["Fabricantes ou tipos"] == "QEMU/KVM (máquina virtual): 1"
    assert fields["Nomes"] == "192.168.10.1 roteador.lab"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_result_file_does_not_follow_symlinks(tmp_path: Path) -> None:
    secret = tmp_path / "segredo"
    secret.write_text("intacto", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(secret)

    code, _, err, _ = _run(["10.0.0.1"], variables={RESULT_FILE_VARIABLE: str(link)})

    assert code == EXIT_OK
    assert "Aviso" in err
    assert secret.read_text(encoding="utf-8") == "intacto"


def test_worst_case_output_fits_the_atrox_limits(tmp_path: Path) -> None:
    neighbors = tuple(
        neighbor(f"10.4.{index // 256}.{index % 256}", f"52:54:00:00:{index // 256:02x}:{index % 256:02x}")
        for index in range(1, 1_023)
    )
    names = {str(item.address): "n" * 250 for item in neighbors}
    service = build_service(
        FakeSweeper(default=OPEN), FakeEnvironment(reading=NeighborReading(True, neighbors)), FakeResolver(names)
    )

    result = service.map("10.4.0.0/22", MapOptions(names=True))

    assert len(result.hosts) == 1_022
    assert len(render_text(result).encode()) < 1_048_576
    assert len(render_json(result).encode()) < 1_048_576
    fields = result_fields(result)
    assert len(fields) <= 50
    assert all(len(str(value)) <= MAX_VALUE_LENGTH for value in fields.values())
    write_result_file(result, tmp_path / "r.json")
    assert (tmp_path / "r.json").stat().st_size < 65_536


def test_real_map_on_loopback(tmp_path: Path, serve: Callable[..., int]) -> None:
    try:
        serve("127.88.77.66", 8080)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        pytest.skip("porta 8080 ocupada neste endereço de loopback")

    result = create_map_service(tmp_path).map("127.88.77.64/29", MapOptions(rate=500, timeout_ms=500))

    hosts = {str(host.address): host for host in result.hosts}
    served, sibling = hosts["127.88.77.66"], hosts["127.88.77.65"]
    assert len(hosts) == 6
    assert 8080 in served.open_ports
    assert 8080 in sibling.refused_ports
    for host in hosts.values():
        assert sorted((*host.open_ports, *host.refused_ports)) == sorted(result.plan.ports)
    assert set(served.open_ports) - {8080} == set(sibling.open_ports)
    assert not result.arp_available


def test_real_ipv6_loopback_is_mapped(tmp_path: Path) -> None:
    if not socket.has_ipv6:
        pytest.skip("sem IPv6")

    result = create_map_service(tmp_path).map("::1", MapOptions(rate=500, timeout_ms=500))

    assert [str(host.address) for host in result.hosts] in (["::1"], [])


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM do POSIX")
def test_sigterm_delivers_partial_result() -> None:
    with subprocess.Popen(
        [sys.executable, "main.py", "127.0.0.0/24", "--rate=10", "--format=json"],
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
    assert 0 < document["connections"]["tested"] < 1_778
    assert document["active_hosts"] > 0
