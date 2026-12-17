from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

REPOSITORY_SCRIPT = Path(__file__).resolve().parents[3] / "packaging" / "repository_check.py"


@pytest.fixture(scope="module")
def repository() -> ModuleType:
    spec = importlib.util.spec_from_file_location("atrox_packaging_repository_check", REPOSITORY_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "path",
    [
        "src/atrox/domain/services/credentials_policy.py",
        "CyberSec/Recon/atrox-recon/atrox_recon/reports/writer.py",
        "CyberSec/Recon/atrox-recon/tests/fixtures/certificate.der.b64",
        "CyberSec/Recon/scanner/config.toml",
        "docs/changelog-notes.md",
        "pyproject.toml",
    ],
)
def test_source_files_are_allowed(repository: ModuleType, tmp_path: Path, path: str) -> None:
    assert repository.find_violations(tmp_path, [path]) == []


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        ("brain/progress.md", "pasta privada"),
        ("tools/list-malwares.md", "pasta privada"),
        ("CyberSec/Malware/dropper/samples/readme.txt", "samples/"),
        ("CyberSec/Malware/dropper/quarantine/a.txt", "quarantine/"),
        ("CyberSec/Malware/dropper/payload.EXE", ".exe"),
        ("CyberSec/Malware/dropper/amostras.zip", ".zip"),
        ("CyberSec/Forensics/caso/evidence/disco.txt", "evidence/"),
        ("CyberSec/Malware/dropper/stage2.bin", ".bin"),
        ("tests/fixtures/server.pem", ".pem"),
        ("data/atrox.db-wal", ".db-wal"),
        ("captures/rede.pcapng", ".pcapng"),
        (".atrox/install.toml", ".atrox/"),
        ("config.toml", "configuração local"),
        ("vault.json", "segredo"),
        ("deploy/credentials-prod.json", "credenciais"),
        (".env.local", "segredo"),
        ("keys/id_ed25519.pub", "segredo"),
        ("logs-app/atrox.log.1", "log"),
    ],
)
def test_forbidden_files_are_rejected(repository: ModuleType, tmp_path: Path, path: str, reason: str) -> None:
    violations = repository.find_violations(tmp_path, [path])

    assert len(violations) == 1
    assert violations[0].startswith(f"{path}: ")
    assert reason in violations[0]


def test_oversized_file_is_rejected(repository: ModuleType, tmp_path: Path) -> None:
    (tmp_path / "grande.txt").write_bytes(b"x" * 2048)
    (tmp_path / "pequeno.txt").write_bytes(b"x" * 1024)

    violations = repository.find_violations(tmp_path, ["grande.txt", "pequeno.txt"], limit=1024)

    assert violations == ["grande.txt: arquivo acima do limite de 1024 bytes"]


def test_paths_are_read_from_git_ls_files_output(repository: ModuleType) -> None:
    assert repository.split_paths(b"a.py\0dir/b.py\0") == ["a.py", "dir/b.py"]
    assert repository.split_paths(b"a.py\ndir/b.py\n") == ["a.py", "dir/b.py"]


def test_main_reports_and_fails(
    repository: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stdin = tmp_path / "stdin"
    stdin.write_bytes(b"src/ok.py\0vault.json\0")
    with stdin.open("rb") as stream:
        monkeypatch.setattr(sys, "stdin", type("Stdin", (), {"buffer": stream})())

        assert repository.main(["--root", str(tmp_path)]) == 1

    captured = capsys.readouterr()
    assert "vault.json: arquivo de segredo" in captured.err
    assert "2 arquivo(s) verificado(s), 1 proibido(s)" in captured.out
