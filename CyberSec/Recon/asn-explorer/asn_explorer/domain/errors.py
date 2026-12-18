from __future__ import annotations


class ExplorerError(Exception):
    pass


class InvalidTargetError(ExplorerError):
    pass


class InvalidOptionError(ExplorerError):
    pass


class NetworkError(ExplorerError):
    pass


class QueryTimeoutError(NetworkError):
    pass


class ResourceNotFoundError(NetworkError):
    pass


class ResponseTooLargeError(NetworkError):
    pass


class ProtocolError(NetworkError):
    pass
