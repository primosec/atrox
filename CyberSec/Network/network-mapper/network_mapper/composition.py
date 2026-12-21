from __future__ import annotations

from pathlib import Path

from network_mapper.application.service import NetworkMapService
from network_mapper.infrastructure.clock import SystemClock
from network_mapper.infrastructure.linux_host import PROC_ROOT, LinuxHostEnvironment
from network_mapper.infrastructure.reverse_resolver import SystemReverseResolver
from network_mapper.infrastructure.tcp_prober import TcpConnectProber
from network_mapper.infrastructure.threaded_sweeper import ThreadedSweeper
from network_mapper.infrastructure.vendor_loader import load_vendors


def create_map_service(proc_root: Path = PROC_ROOT) -> NetworkMapService:
    return NetworkMapService(
        ThreadedSweeper(TcpConnectProber()),
        LinuxHostEnvironment(proc_root),
        SystemReverseResolver(),
        load_vendors(),
        SystemClock(),
    )
