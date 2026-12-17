from __future__ import annotations

import os
from pathlib import Path

from atrox.infrastructure.virtualization.virsh_client import VirshClient

KVM_DEVICE = Path("/dev/kvm")
QEMU_PROGRAMS: tuple[str, ...] = ("qemu-system-x86_64", "qemu-kvm")
QEMU_FALLBACK_LOCATIONS: tuple[Path, ...] = (Path("/usr/libexec/qemu-kvm"),)


class HostProbe:
    def __init__(self, client: VirshClient) -> None:
        self._client = client

    def kvm_available(self) -> bool:
        return os.access(KVM_DEVICE, os.R_OK | os.W_OK)

    def qemu_installed(self) -> bool:
        if any(self._client.locate(program) is not None for program in QEMU_PROGRAMS):
            return True
        return any(location.is_file() for location in QEMU_FALLBACK_LOCATIONS)
