from __future__ import annotations


class CollectorError(Exception):
    pass


class InvalidInputError(CollectorError):
    pass


class InputFileError(InvalidInputError):
    pass


class ExportError(InvalidInputError):
    pass


class SourceError(CollectorError):
    pass


class NetworkError(SourceError):
    pass


class ProtocolError(SourceError):
    pass


class QueryTimeoutError(NetworkError):
    pass
