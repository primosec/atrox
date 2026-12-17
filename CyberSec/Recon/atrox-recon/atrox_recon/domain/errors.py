from __future__ import annotations


class ReconError(Exception):
    pass


class InvalidTargetError(ReconError):
    pass


class ConfigurationError(ReconError):
    pass


class QueryLimitExceededError(ReconError):
    pass


class NetworkError(ReconError):
    pass


class QueryTimeoutError(NetworkError):
    pass


class ResponseTooLargeError(NetworkError):
    pass


class ResourceNotFoundError(NetworkError):
    pass


class ProtocolError(NetworkError):
    pass


class TlsProtocolError(NetworkError):
    pass


class OperationCancelledError(Exception):
    pass
