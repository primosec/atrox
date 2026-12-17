from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import TYPE_CHECKING

import typer

from atrox.domain.errors import AccountLockedError, AtroxError, InvalidCredentialsError, VaultNotInitializedError
from atrox.presentation.cli.console import print_warning
from atrox.presentation.cli.errors import logger
from atrox.presentation.cli.prompts import ask_password

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

ContainerFactory = Callable[[], "Container"]
PasswordAttempt = Callable[[str], None]

CONTAINER_MODULE = "atrox.bootstrap.container"
MAX_PASSWORD_ATTEMPTS = 3


def build_default_container() -> Container:
    module = importlib.import_module(CONTAINER_MODULE)
    container: Container = module.build_container()
    return container


class CliState:
    def __init__(
        self,
        container_factory: ContainerFactory = build_default_container,
        *,
        interactive: bool = False,
    ) -> None:
        self._container_factory = container_factory
        self._container: Container | None = None
        self.interactive = interactive

    @property
    def is_authenticated(self) -> bool:
        return self._container is not None and self._container.session.is_open

    @property
    def is_locked(self) -> bool:
        return self._container is not None and self._container.session.is_locked

    def container(self) -> Container:
        if self._container is None:
            self._container = self._container_factory()
        return self._container

    def authenticated(self) -> Container:
        container = self.container()
        if container.session.is_locked:
            self._prompt_until_accepted(container.auth.unlock)
        elif not container.session.is_open:
            self._ensure_login_allowed(container)
            self._prompt_until_accepted(container.auth.login)
        return container

    def authenticate_with(self, password: str) -> Container:
        container = self.container()
        if container.session.is_locked:
            container.auth.unlock(password)
        elif not container.session.is_open:
            self._ensure_login_allowed(container)
            container.auth.login(password)
        return container

    def lock(self) -> bool:
        if self._container is None or not self._container.session.is_open or self._container.session.is_locked:
            return False
        self._container.auth.lock()
        return True

    def shutdown(self) -> None:
        container, self._container = self._container, None
        if container is None:
            return
        try:
            container.shutdown()
        except AtroxError:
            logger.warning("Falha ao encerrar a sessão do ATROX", exc_info=True)

    @staticmethod
    def _ensure_login_allowed(container: Container) -> None:
        if not container.auth.is_initialized:
            raise VaultNotInitializedError()
        remaining = container.auth.lockout_remaining_seconds()
        if remaining > 0:
            raise AccountLockedError(remaining)

    @staticmethod
    def _prompt_until_accepted(attempt: PasswordAttempt) -> None:
        for remaining in reversed(range(MAX_PASSWORD_ATTEMPTS)):
            try:
                attempt(ask_password())
            except InvalidCredentialsError:
                if remaining == 0:
                    raise
                print_warning("Credenciais inválidas.")
            else:
                return


def cli_state(ctx: typer.Context) -> CliState:
    return ctx.ensure_object(CliState)


def container_of(ctx: typer.Context) -> Container:
    return cli_state(ctx).container()


def authenticated(ctx: typer.Context) -> Container:
    return cli_state(ctx).authenticated()
