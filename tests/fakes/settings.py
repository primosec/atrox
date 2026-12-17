from __future__ import annotations

from atrox.application.settings import AppSettings


class InMemorySettingsStore:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()
        self.saved: list[AppSettings] = []

    def load(self) -> AppSettings:
        return self._settings

    def save(self, settings: AppSettings) -> None:
        self._settings = settings
        self.saved.append(settings)
