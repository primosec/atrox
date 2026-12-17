from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from atrox.domain.entities import ScanEvent, ScanFailed, ScanOptions
from atrox.domain.errors import DomainValidationError
from atrox.domain.ports import CancellationToken, FileHasher
from atrox.infrastructure.filesystem.directory_walk import DirectoryWalk
from atrox.infrastructure.filesystem.file_inspector import StandaloneFileInspector
from atrox.infrastructure.filesystem.language_detector import LanguageDetector
from atrox.infrastructure.filesystem.manifest_reader import ManifestReader
from atrox.infrastructure.filesystem.project_inspector import ProjectInspector
from atrox.infrastructure.filesystem.project_survey import ProjectSurveyor


class FilesystemScanner:
    def __init__(self, hasher: FileHasher) -> None:
        detector = LanguageDetector()
        self._files = StandaloneFileInspector(hasher, detector)
        self._projects = ProjectInspector(hasher, detector, ManifestReader(), ProjectSurveyor(detector))

    def validate_root(self, path: Path) -> Path:
        try:
            resolved = path.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise DomainValidationError(f"O diretório não existe ou não pode ser acessado: {path}") from error
        if not resolved.is_dir():
            raise DomainValidationError(f"O caminho informado não é um diretório: {resolved}")
        if resolved == Path(resolved.anchor):
            raise DomainValidationError(f"A raiz do sistema de arquivos não pode ser monitorada: {resolved}")
        if not os.access(resolved, os.R_OK | os.X_OK):
            raise DomainValidationError(f"Sem permissão de leitura no diretório: {resolved}")
        return resolved

    def scan(self, root: Path, options: ScanOptions, cancel: CancellationToken) -> Iterator[ScanEvent]:
        try:
            validated_root = self.validate_root(root)
        except DomainValidationError as error:
            yield ScanFailed(root, str(error))
            return
        walk = DirectoryWalk(validated_root, options, cancel, self._files, self._projects)
        yield from walk.events()
