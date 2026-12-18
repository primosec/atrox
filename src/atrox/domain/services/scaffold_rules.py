from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from atrox.domain.entities import Category
from atrox.domain.errors import DomainValidationError
from atrox.domain.services.category_aliases import canonical_category_slug, normalize_category_name
from atrox.domain.services.defaults import DEFAULT_CATEGORIES, UNCATEGORIZED_SLUG
from atrox.domain.value_objects import RiskLevel

HOST_PROFILE_SLUG = "host-safe"
DISPOSABLE_VM_PROFILE_SLUG = "malware-analysis-vm"

SCAFFOLD_CATEGORIES: Mapping[str, Category] = MappingProxyType(
    {category.slug: category for category in DEFAULT_CATEGORIES if category.slug != UNCATEGORIZED_SLUG}
)


def resolve_scaffold_category(raw: str) -> Category:
    category = SCAFFOLD_CATEGORIES.get(canonical_category_slug(raw))
    if category is None:
        accepted = ", ".join(SCAFFOLD_CATEGORIES)
        raise DomainValidationError(f"Categoria desconhecida: {raw!r}; use uma destas: {accepted}")
    return category


def suggested_profile_for(risk: RiskLevel) -> str:
    return DISPOSABLE_VM_PROFILE_SLUG if risk is RiskLevel.CRITICAL else HOST_PROFILE_SLUG


def category_folder_for(category: Category, existing_folders: Iterable[str]) -> str:
    matching = sorted(name for name in existing_folders if canonical_category_slug(name) == category.slug)
    exact = [name for name in matching if normalize_category_name(name) == category.slug]
    return next(iter(exact or matching), category.name)
