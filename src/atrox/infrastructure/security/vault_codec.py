from __future__ import annotations

import base64
import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from atrox.domain.entities import KdfParameters, LockoutState, VaultHeader
from atrox.domain.entities.vault import VAULT_FORMAT_VERSION
from atrox.domain.errors import ConfigurationError, DomainValidationError
from atrox.domain.value_objects import DatabaseEncryption

SUPPORTED_FORMAT_VERSIONS = frozenset({VAULT_FORMAT_VERSION})
INVALID_VAULT_MESSAGE = "Arquivo de cofre inválido"


class InvalidVaultDocumentError(ConfigurationError):
    def __init__(self, detail: str) -> None:
        super().__init__(f"{INVALID_VAULT_MESSAGE}: {detail}")


def encode_vault(header: VaultHeader) -> str:
    document = {
        "format_version": header.format_version,
        "password_hash": header.password_hash,
        "key_salt": base64.b64encode(header.key_salt).decode("ascii"),
        "kdf": _encode_kdf(header.kdf),
        "encryption": header.encryption.value,
        "lockout": _encode_lockout(header.lockout),
        "created_at": header.created_at.isoformat(),
        "updated_at": header.updated_at.isoformat(),
    }
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def decode_vault(text: str) -> VaultHeader:
    document = _parse_object(text)
    format_version = _require_int(document, "format_version")
    if format_version not in SUPPORTED_FORMAT_VERSIONS:
        raise InvalidVaultDocumentError(f"versão de formato não suportada ({format_version})")
    try:
        return VaultHeader(
            password_hash=_require_text(document, "password_hash"),
            key_salt=_require_base64(document, "key_salt"),
            kdf=_decode_kdf(_require_object(document, "kdf")),
            encryption=_require_encryption(document, "encryption"),
            created_at=_require_datetime(document, "created_at"),
            updated_at=_require_datetime(document, "updated_at"),
            lockout=_decode_lockout(_require_object(document, "lockout")),
            format_version=format_version,
        )
    except DomainValidationError as error:
        raise InvalidVaultDocumentError(str(error)) from error


def _encode_kdf(kdf: KdfParameters) -> dict[str, int]:
    return {
        "time_cost": kdf.time_cost,
        "memory_cost_kib": kdf.memory_cost_kib,
        "parallelism": kdf.parallelism,
        "key_length": kdf.key_length,
        "version": kdf.version,
    }


def _encode_lockout(lockout: LockoutState) -> dict[str, object]:
    return {
        "failed_attempts": lockout.failed_attempts,
        "locked_until": lockout.locked_until.isoformat() if lockout.locked_until else None,
    }


def _decode_kdf(document: Mapping[str, Any]) -> KdfParameters:
    return KdfParameters(
        time_cost=_require_int(document, "time_cost"),
        memory_cost_kib=_require_int(document, "memory_cost_kib"),
        parallelism=_require_int(document, "parallelism"),
        key_length=_require_int(document, "key_length"),
        version=_require_int(document, "version"),
    )


def _decode_lockout(document: Mapping[str, Any]) -> LockoutState:
    failed_attempts = _require_int(document, "failed_attempts")
    if failed_attempts < 0:
        raise InvalidVaultDocumentError("número de tentativas negativo")
    locked_until = None if document.get("locked_until") is None else _require_datetime(document, "locked_until")
    return LockoutState(failed_attempts=failed_attempts, locked_until=locked_until)


def _parse_object(text: str) -> Mapping[str, Any]:
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        raise InvalidVaultDocumentError("JSON malformado") from error
    if not isinstance(document, dict):
        raise InvalidVaultDocumentError("o conteúdo deve ser um objeto JSON")
    return document


def _require(document: Mapping[str, Any], key: str) -> object:
    if key not in document:
        raise InvalidVaultDocumentError(f"campo ausente '{key}'")
    value: object = document[key]
    return value


def _require_object(document: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = _require(document, key)
    if not isinstance(value, dict):
        raise InvalidVaultDocumentError(f"o campo '{key}' deve ser um objeto")
    return value


def _require_int(document: Mapping[str, Any], key: str) -> int:
    value = _require(document, key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidVaultDocumentError(f"o campo '{key}' deve ser um número inteiro")
    return value


def _require_text(document: Mapping[str, Any], key: str) -> str:
    value = _require(document, key)
    if not isinstance(value, str) or not value:
        raise InvalidVaultDocumentError(f"o campo '{key}' deve ser um texto não vazio")
    return value


def _require_base64(document: Mapping[str, Any], key: str) -> bytes:
    try:
        return base64.b64decode(_require_text(document, key), validate=True)
    except ValueError as error:
        raise InvalidVaultDocumentError(f"o campo '{key}' não está em base64 válido") from error


def _require_encryption(document: Mapping[str, Any], key: str) -> DatabaseEncryption:
    try:
        return DatabaseEncryption(_require_text(document, key))
    except ValueError as error:
        raise InvalidVaultDocumentError(f"modo de criptografia desconhecido no campo '{key}'") from error


def _require_datetime(document: Mapping[str, Any], key: str) -> datetime:
    try:
        value = datetime.fromisoformat(_require_text(document, key))
    except ValueError as error:
        raise InvalidVaultDocumentError(f"o campo '{key}' não é uma data ISO 8601 válida") from error
    if value.tzinfo is None:
        raise InvalidVaultDocumentError(f"o campo '{key}' deve informar o fuso horário")
    return value
