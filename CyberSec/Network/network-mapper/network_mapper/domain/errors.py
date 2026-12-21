from __future__ import annotations


class MapperError(Exception):
    pass


class InvalidTargetError(MapperError):
    pass


class OutOfScopeError(InvalidTargetError):
    pass


class InvalidOptionError(MapperError):
    pass


class LocalNetworkError(MapperError):
    pass


class VendorCatalogError(MapperError):
    pass
