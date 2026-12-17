from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_BYTES = 5 * 1024 * 1024

FORBIDDEN_SUFFIXES = frozenset(
    {
        ".db",
        ".db-wal",
        ".db-shm",
        ".db-journal",
        ".sqlite",
        ".sqlite3",
        ".sqlite-wal",
        ".sqlite-shm",
        ".pem",
        ".key",
        ".crt",
        ".p12",
        ".pfx",
        ".jks",
        ".keystore",
        ".gpg",
        ".asc",
        ".kdbx",
        ".ovpn",
        ".log",
        ".pcap",
        ".pcapng",
        ".cap",
        ".mem",
        ".dmp",
        ".vmem",
        ".raw",
        ".qcow2",
        ".vmdk",
        ".vdi",
        ".iso",
        ".exe",
        ".bin",
        ".dll",
        ".sys",
        ".scr",
        ".cpl",
        ".ocx",
        ".elf",
        ".apk",
        ".msi",
        ".jar",
        ".vir",
        ".malware",
        ".infected",
        ".zip",
        ".7z",
        ".rar",
        ".pyc",
        ".pyo",
    }
)
FORBIDDEN_NAMES = frozenset({"vault.json", ".env", ".netrc", ".pypirc"})
FORBIDDEN_NAME_PREFIXES = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".env.")
FORBIDDEN_ROOT_FILES = frozenset({"config.toml"})
FORBIDDEN_ANYWHERE = frozenset(
    {".atrox", ".venv", "venv", "__pycache__", "samples", "quarantine", "evidence", "secrets"}
)
FORBIDDEN_AT_ROOT = frozenset({"brain", "tools", "reports", "exports", "backups", "malware", "logs", "build", "dist"})


def violation_of(path: PurePosixPath) -> str | None:
    name = path.name.lower()
    directories = {part.lower() for part in path.parts[:-1]}
    if path.parts and path.parts[0].lower() in FORBIDDEN_AT_ROOT and len(path.parts) > 1:
        return f"pasta privada ou de dados ({path.parts[0]}/)"
    blocked_directories = sorted(directories & FORBIDDEN_ANYWHERE)
    if blocked_directories:
        return f"pasta proibida ({blocked_directories[0]}/)"
    if len(path.parts) == 1 and name in FORBIDDEN_ROOT_FILES:
        return "configuração local"
    if name.startswith("credentials") and name.endswith(".json"):
        return "arquivo de credenciais"
    if name in FORBIDDEN_NAMES or name.startswith(FORBIDDEN_NAME_PREFIXES):
        return "arquivo de segredo, configuração local ou estado"
    if ".log." in name:
        return "log"
    suffix = next(
        (suffix for suffix in sorted(FORBIDDEN_SUFFIXES, key=len, reverse=True) if name.endswith(suffix)), None
    )
    if suffix is not None:
        return f"extensão proibida ({suffix})"
    return None


def oversized(root: Path, path: PurePosixPath, limit: int) -> bool:
    candidate = root.joinpath(*path.parts)
    return candidate.is_file() and not candidate.is_symlink() and candidate.stat().st_size > limit


def find_violations(root: Path, paths: Iterable[str], limit: int = MAX_FILE_BYTES) -> list[str]:
    violations: list[str] = []
    for raw in paths:
        if not raw:
            continue
        path = PurePosixPath(raw)
        reason = violation_of(path)
        if reason is None and oversized(root, path, limit):
            reason = f"arquivo acima do limite de {limit} bytes"
        if reason is not None:
            violations.append(f"{raw}: {reason}")
    return violations


def split_paths(data: bytes) -> list[str]:
    separator = b"\0" if b"\0" in data else b"\n"
    return [item.decode("utf-8", errors="surrogateescape") for item in data.split(separator) if item]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Recusa arquivos proibidos no repositório. Leia a lista de 'git ls-files -z' na entrada padrão."
    )
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT, help="raiz do repositório")
    parser.add_argument("--max-bytes", type=int, default=MAX_FILE_BYTES, help="tamanho máximo por arquivo")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    paths = split_paths(sys.stdin.buffer.read())
    violations = find_violations(arguments.root.resolve(), paths, arguments.max_bytes)
    for violation in violations:
        print(f"Erro: {violation}", file=sys.stderr)
    print(f"{len(paths)} arquivo(s) verificado(s), {len(violations)} proibido(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
