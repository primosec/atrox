from __future__ import annotations

import sys

from atrox.domain.ports import HypervisorGateway
from atrox.infrastructure.virtualization.unsupported_gateway import UnsupportedHypervisorGateway
from atrox.infrastructure.virtualization.virsh_gateway import VirshHypervisorGateway


def create_hypervisor_gateway(platform: str = sys.platform) -> HypervisorGateway:
    if platform.startswith("linux"):
        return VirshHypervisorGateway()
    return UnsupportedHypervisorGateway()
