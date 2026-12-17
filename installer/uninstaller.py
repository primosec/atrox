from __future__ import annotations

import shutil
import stat
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from installer.console import Console
from installer.errors import CorruptedStateError, ExitCode, InstallerError
from installer.layout import ProjectLayout
from installer.prompts import Prompter
from installer.shortcuts import WINDOWS_MENU_FOLDER, ShortcutInstaller
from installer.state import InstallStateStore
from installer.user_data import UserDataLocations, UserDataLocator

CONFIRMATION_PHRASE = "REMOVER"
MINIMUM_SAFE_DEPTH = 3


def is_safe_to_delete(path: Path, home: Path) -> bool:
    resolved = path.resolve()
    resolved_home = home.resolve()
    if len(resolved.parts) < MINIMUM_SAFE_DEPTH:
        return False
    if resolved == resolved_home or resolved in resolved_home.parents:
        return False
    return resolved != Path(resolved.anchor)


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_retry_with_write_permission)
    else:
        shutil.rmtree(path, onerror=_retry_with_write_permission)


def _retry_with_write_permission(function: Callable[[str], object], target: str, _error: object) -> None:
    Path(target).chmod(stat.S_IWRITE)
    function(target)


class Uninstaller:
    def __init__(
        self,
        *,
        layout: ProjectLayout,
        console: Console,
        prompter: Prompter,
        store: InstallStateStore,
        shortcuts: ShortcutInstaller,
        locator: UserDataLocator,
        home: Path,
    ) -> None:
        self._layout = layout
        self._console = console
        self._prompter = prompter
        self._store = store
        self._shortcuts = shortcuts
        self._locator = locator
        self._home = home

    def run(self) -> int:
        self._console.heading("Remoção do ATROX")
        user_data = self._locator.locate()
        self._remove_installation_artifacts()
        self._offer_user_data_removal(user_data)
        return ExitCode.SUCCESS

    def _remove_installation_artifacts(self) -> None:
        artifacts = self._installation_artifacts()
        if not artifacts:
            self._console.info("Nenhum artefato de instalação encontrado.")
            return
        self._console.info("Os seguintes itens de instalação serão removidos:")
        self._list_paths(artifacts)
        if not self._prompter.confirm("Remover os itens listados?", default=False):
            self._console.info("Nenhum artefato de instalação foi removido.")
            return
        self._remove_all(artifacts)
        self._remove_empty_menu_folder()
        self._console.success("Artefatos de instalação removidos.")

    def _offer_user_data_removal(self, locations: UserDataLocations) -> None:
        existing = locations.existing
        if not existing:
            self._console.info("Nenhum dado de usuário do ATROX encontrado.")
            return
        self._console.heading("Dados do usuário")
        self._console.info("Estes diretórios contêm o banco criptografado, o cofre de autenticação,")
        self._console.info("configurações, logs, relatórios, exportações e backups:")
        self._list_paths(existing)
        if locations.portable:
            self._console.warning("Modo portátil ativo (ATROX_HOME). Confira os caminhos com atenção.")
        self._console.warning("A remoção é definitiva e não pode ser desfeita. O padrão é preservar os dados.")
        unsafe = [path for path in existing if not is_safe_to_delete(path, self._home)]
        if unsafe:
            refused = ", ".join(str(path) for path in unsafe)
            self._console.warning(f"Remoção automática recusada para caminhos amplos demais: {refused}")
            self._console.info("Dados do usuário preservados.")
            return
        if not self._prompter.confirm("Deseja apagar também os dados do usuário?", default=False):
            self._console.info("Dados do usuário preservados.")
            return
        if not self._prompter.require_phrase(f"Digite {CONFIRMATION_PHRASE} para confirmar", CONFIRMATION_PHRASE):
            self._console.info("Confirmação não reconhecida. Dados do usuário preservados.")
            return
        self._remove_all(existing)
        self._console.success("Dados do usuário removidos.")

    def _installation_artifacts(self) -> tuple[Path, ...]:
        project_artifacts = [path for path in self._layout.installation_artifacts if path.exists()]
        return (*project_artifacts, *self._shortcuts.managed_paths(self._recorded_shortcut()))

    def _recorded_shortcut(self) -> str:
        try:
            state = self._store.load()
        except CorruptedStateError:
            return ""
        return state.shortcut if state is not None else ""

    def _remove_all(self, paths: Sequence[Path]) -> None:
        for path in paths:
            try:
                remove_path(path)
            except OSError as error:
                raise InstallerError(
                    f"Falha ao remover {path}: {error.strerror or error}",
                    "Feche processos que estejam usando o arquivo e execute novamente com --uninstall.",
                ) from error

    def _remove_empty_menu_folder(self) -> None:
        location = self._shortcuts.location()
        if location is None or location.parent.name != WINDOWS_MENU_FOLDER:
            return
        folder = location.parent
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()

    def _list_paths(self, paths: Sequence[Path]) -> None:
        for path in paths:
            self._console.info(f"  {path}")
