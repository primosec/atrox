from __future__ import annotations

import string
from dataclasses import dataclass

from atrox.domain.errors import WeakPasswordError

_COMMON_PASSWORDS = frozenset(
    {
        "password1234",
        "123456789012",
        "qwertyuiop12",
        "senha1234567",
        "administrator",
        "atrox1234567",
        "changeme1234",
    }
)


@dataclass(frozen=True, slots=True)
class PasswordPolicy:
    min_length: int = 12
    max_length: int = 1_024
    passphrase_length: int = 20
    min_character_classes: int = 3

    def validate(self, password: str) -> None:
        if len(password) < self.min_length:
            raise WeakPasswordError(f"A senha deve ter pelo menos {self.min_length} caracteres")
        if len(password) > self.max_length:
            raise WeakPasswordError("A senha excede o tamanho máximo permitido")
        if password.strip() != password:
            raise WeakPasswordError("A senha não pode começar ou terminar com espaços")
        if password.lower() in _COMMON_PASSWORDS:
            raise WeakPasswordError("A senha informada é comum demais")
        if len(set(password)) < 5:
            raise WeakPasswordError("A senha possui pouca variedade de caracteres")
        if len(password) < self.passphrase_length and self._character_classes(password) < self.min_character_classes:
            raise WeakPasswordError(
                "Use ao menos três tipos de caracteres (minúsculas, maiúsculas, dígitos, símbolos) "
                f"ou uma frase-senha com {self.passphrase_length} caracteres ou mais"
            )

    @staticmethod
    def _character_classes(password: str) -> int:
        groups = (
            any(char.islower() for char in password),
            any(char.isupper() for char in password),
            any(char.isdigit() for char in password),
            any(char in string.punctuation or char.isspace() for char in password),
        )
        return sum(groups)
