from __future__ import annotations


class FingerprintError(Exception):
    pass


class InvalidTargetError(FingerprintError):
    pass


class InvalidOptionError(FingerprintError):
    pass


class SignatureError(FingerprintError):
    pass


class NetworkError(FingerprintError):
    pass


class RequestTimeoutError(NetworkError):
    pass


class TlsVerificationError(NetworkError):
    pass
