from __future__ import annotations

from atrox.application.services import CatalogSeeder
from atrox.domain.entities import Category
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES
from tests.fakes import InMemoryStorage, InMemoryUnitOfWork


def test_seed_inserts_all_default_categories_and_profiles() -> None:
    storage = InMemoryStorage()

    with InMemoryUnitOfWork(storage) as uow:
        CatalogSeeder().seed(uow)

        assert {category.slug for category in uow.categories.list()} == {c.slug for c in DEFAULT_CATEGORIES}
        assert {profile.slug for profile in uow.profiles.list()} == {p.slug for p in DEFAULT_EXECUTION_PROFILES}


def test_seed_is_idempotent_and_preserves_existing_rows() -> None:
    storage = InMemoryStorage()
    seeder = CatalogSeeder()

    with InMemoryUnitOfWork(storage) as uow:
        custom = uow.categories.add(Category("recon", "Recon personalizado"))
        seeder.seed(uow)
        seeder.seed(uow)

        assert len(uow.categories.list()) == len(DEFAULT_CATEGORIES)
        assert len(uow.profiles.list()) == len(DEFAULT_EXECUTION_PROFILES)
        assert uow.categories.get_by_slug("recon") == custom
