from __future__ import annotations


class InventoryError(Exception):
    pass


class InvalidTargetError(InventoryError):
    pass


class OutOfScopeError(InvalidTargetError):
    pass


class InvalidOptionError(InventoryError):
    pass


class ServiceCatalogError(InventoryError):
    pass


class ResolutionError(InventoryError):
    pass
