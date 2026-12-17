from __future__ import annotations

from atrox.domain.ports import UnitOfWork
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES


class CatalogSeeder:
    def seed(self, uow: UnitOfWork) -> None:
        for category in DEFAULT_CATEGORIES:
            if uow.categories.get_by_slug(category.slug) is None:
                uow.categories.add(category)
        for profile in DEFAULT_EXECUTION_PROFILES:
            if uow.profiles.get_by_slug(profile.slug) is None:
                uow.profiles.add(profile)
