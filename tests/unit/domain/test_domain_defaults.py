from __future__ import annotations

from atrox.domain.entities import ExecutionProfile
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES, UNCATEGORIZED_SLUG
from atrox.domain.value_objects import IsolationLevel


def _profile(slug: str) -> ExecutionProfile:
    return next(profile for profile in DEFAULT_EXECUTION_PROFILES if profile.slug == slug)


def test_default_category_slugs_are_unique() -> None:
    slugs = [category.slug for category in DEFAULT_CATEGORIES]

    assert len(slugs) == len(set(slugs))


def test_default_categories_include_uncategorized_fallback() -> None:
    assert UNCATEGORIZED_SLUG in {category.slug for category in DEFAULT_CATEGORIES}


def test_default_categories_cover_specification_groups() -> None:
    expected = {"exploitation", "malware", "pentest", "recon", "forensics", "network", "scripts", "reports"}

    assert expected <= {category.slug for category in DEFAULT_CATEGORIES}


def test_default_profile_slugs_are_unique() -> None:
    slugs = [profile.slug for profile in DEFAULT_EXECUTION_PROFILES]

    assert len(slugs) == len(set(slugs))


def test_default_profiles_match_specification() -> None:
    profiles = {profile.slug: profile.isolation for profile in DEFAULT_EXECUTION_PROFILES}

    assert profiles == {
        "inspect-only": IsolationLevel.NONE,
        "host-safe": IsolationLevel.HOST,
        "lab-container": IsolationLevel.CONTAINER,
        "vm-lab": IsolationLevel.VM,
        "malware-analysis-vm": IsolationLevel.DISPOSABLE_VM,
    }


def test_inspect_only_profile_blocks_execution() -> None:
    inspect_only = _profile("inspect-only")

    assert not inspect_only.permits_execution
    assert not inspect_only.allowed_interpreters


def test_host_safe_profile_allows_common_interpreters_but_not_native_binaries() -> None:
    host_safe = _profile("host-safe")

    assert {"python3", "bash", "sh", "node"} <= host_safe.allowed_interpreters
    assert "native" not in host_safe.allowed_interpreters
    assert host_safe.runs_on_host


def test_malware_analysis_profile_has_network_disabled() -> None:
    malware = _profile("malware-analysis-vm")

    assert not malware.network_allowed
    assert malware.isolation is IsolationLevel.DISPOSABLE_VM


def test_only_host_safe_profile_runs_on_host() -> None:
    on_host = [profile.slug for profile in DEFAULT_EXECUTION_PROFILES if profile.runs_on_host]

    assert on_host == ["host-safe"]
