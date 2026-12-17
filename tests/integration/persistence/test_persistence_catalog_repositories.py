from __future__ import annotations

from dataclasses import replace

import pytest

from atrox.application.services.catalog_seeder import CatalogSeeder
from atrox.domain.errors import DomainValidationError, DuplicateEntityError, EntityNotFoundError
from atrox.domain.ports import UnitOfWork
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES
from atrox.domain.value_objects import IsolationLevel
from tests.integration.persistence.persistence_support import make_category, make_profile

pytestmark = pytest.mark.integration


def test_category_round_trip_and_lookup_by_slug(uow: UnitOfWork) -> None:
    stored = uow.categories.add(make_category("network", "Network"))

    assert stored.id is not None
    assert uow.categories.get(stored.id) == stored
    assert uow.categories.get_by_slug("network") == stored
    assert uow.categories.get_by_slug("missing") is None
    assert uow.categories.get(999) is None


def test_categories_are_listed_by_name(uow: UnitOfWork) -> None:
    uow.categories.add(make_category("zeta", "Zeta"))
    uow.categories.add(make_category("alpha", "alpha"))

    assert [category.slug for category in uow.categories.list()] == ["alpha", "zeta"]


def test_category_slug_is_unique(uow: UnitOfWork) -> None:
    uow.categories.add(make_category("recon", "Recon"))

    with pytest.raises(DuplicateEntityError):
        uow.categories.add(make_category("recon", "Outro"))


def test_category_with_identifier_is_rejected(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.categories.add(replace(make_category(), id=7))


def test_profile_round_trip_preserves_interpreters_and_flags(uow: UnitOfWork) -> None:
    stored = uow.profiles.add(make_profile())

    assert stored.id is not None
    assert uow.profiles.get(stored.id) == stored
    assert uow.profiles.get_by_slug("host-test") == stored
    assert uow.profiles.get_by_slug("missing") is None


def test_profile_update_persists_changes(uow: UnitOfWork) -> None:
    stored = uow.profiles.add(make_profile())
    changed = replace(stored, enabled=False, allowed_interpreters=frozenset({"node"}), timeout_seconds=60)

    uow.profiles.update(changed)

    assert uow.profiles.get(stored.id or 0) == changed


def test_profile_update_requires_existing_identifier(uow: UnitOfWork) -> None:
    with pytest.raises(DomainValidationError):
        uow.profiles.update(make_profile())
    with pytest.raises(EntityNotFoundError):
        uow.profiles.update(replace(make_profile(), id=404))


def test_profile_slug_is_unique(uow: UnitOfWork) -> None:
    uow.profiles.add(make_profile())

    with pytest.raises(DuplicateEntityError):
        uow.profiles.add(make_profile())


@pytest.mark.parametrize("isolation", list(IsolationLevel))
def test_every_isolation_level_is_accepted_by_schema(uow: UnitOfWork, isolation: IsolationLevel) -> None:
    stored = uow.profiles.add(make_profile(slug=f"profile-{isolation.value.replace('_', '-')}", isolation=isolation))

    loaded = uow.profiles.get(stored.id or 0)

    assert loaded is not None
    assert loaded.isolation is isolation


def test_catalog_seeder_populates_defaults_idempotently(uow: UnitOfWork) -> None:
    seeder = CatalogSeeder()

    seeder.seed(uow)
    seeder.seed(uow)

    assert len(uow.categories.list()) == len(DEFAULT_CATEGORIES)
    assert [profile.slug for profile in uow.profiles.list()] == [profile.slug for profile in DEFAULT_EXECUTION_PROFILES]
