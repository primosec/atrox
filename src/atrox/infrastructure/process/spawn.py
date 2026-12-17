from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SpawnOptions:
    start_new_session: bool = False
    creation_flags: int = 0


@dataclass(frozen=True, slots=True)
class CompletedCommand:
    exit_code: int
    stdout: str
    stderr: str


def spawn_piped(
    argv: Sequence[str],
    working_directory: Path,
    environment: Mapping[str, str],
    options: SpawnOptions,
) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        list(argv),
        shell=False,
        cwd=working_directory,
        env=dict(environment),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        close_fds=True,
        start_new_session=options.start_new_session,
        creationflags=options.creation_flags,
    )


def run_captured(
    argv: Sequence[str],
    environment: Mapping[str, str],
    timeout_seconds: float,
    options: SpawnOptions | None = None,
) -> CompletedCommand:
    effective = options or SpawnOptions()
    completed = subprocess.run(
        list(argv),
        shell=False,
        env=dict(environment),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout_seconds,
        check=False,
        close_fds=True,
        creationflags=effective.creation_flags,
    )
    return CompletedCommand(
        exit_code=completed.returncode,
        stdout=completed.stdout.decode("utf-8", errors="replace"),
        stderr=completed.stderr.decode("utf-8", errors="replace"),
    )
