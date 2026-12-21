from __future__ import annotations


class ExtractionError(Exception):
    pass


class InvalidTargetError(ExtractionError):
    pass


class InvalidOptionError(ExtractionError):
    pass


class MalformedContentError(ExtractionError):
    pass


class UnsafeContentError(MalformedContentError):
    pass
