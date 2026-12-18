from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from port_inventory.domain.errors import ServiceCatalogError

SYSTEM_PORTS = tuple(range(1, 1_025))


class ServiceGroup(Enum):
    WEB = "web"
    DATABASE = "database"
    REMOTE = "remote"
    OTHER = "other"


class PortSet(Enum):
    COMMON = "common"
    WEB = "web"
    DATABASE = "database"
    REMOTE = "remote"
    SYSTEM = "system"


@dataclass(frozen=True, slots=True)
class ServiceInfo:
    port: int
    name: str
    group: ServiceGroup
    attention: str = ""


class ServiceCatalog:
    def __init__(self, services: Iterable[ServiceInfo]) -> None:
        self._services: dict[int, ServiceInfo] = {}
        for service in services:
            if service.port in self._services:
                raise ServiceCatalogError(f"Porta repetida no catálogo de serviços: {service.port}")
            self._services[service.port] = service

    def __len__(self) -> int:
        return len(self._services)

    def find(self, port: int) -> ServiceInfo | None:
        return self._services.get(port)

    def ports(self, port_set: PortSet) -> tuple[int, ...]:
        if port_set is PortSet.SYSTEM:
            return SYSTEM_PORTS
        if port_set is PortSet.COMMON:
            return tuple(sorted(self._services))
        group = ServiceGroup(port_set.value)
        return tuple(sorted(service.port for service in self._services.values() if service.group is group))
