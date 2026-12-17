from __future__ import annotations

from pathlib import Path, PurePath

import pytest

from atrox.domain.errors import DomainValidationError
from atrox.domain.services import assess_integrity, derive_state
from atrox.domain.value_objects import ContentHash, IntegrityStatus, SemanticVersion, ToolState
from tests.fakes import DEFAULT_NOW, content_hash, make_tool

pytestmark = pytest.mark.unit

ROOT = Path("/opt/tools/hash-identifier")
REVIEWED_HASH = content_hash("v1")
APP_VERSION = SemanticVersion(0, 1, 0)


def test_integrity_is_verified_when_current_hash_matches_reviewed_hash() -> None:
    tool = make_tool(ROOT, content_hash=REVIEWED_HASH, execution_profile_id=1)

    assert assess_integrity(tool, entry_exists=True, current_hash=REVIEWED_HASH) is IntegrityStatus.VERIFIED


def test_integrity_reports_change_after_review() -> None:
    tool = make_tool(ROOT, content_hash=REVIEWED_HASH, execution_profile_id=1)

    assert assess_integrity(tool, entry_exists=True, current_hash=content_hash("v2")) is IntegrityStatus.CHANGED


@pytest.mark.parametrize(
    ("entrypoint", "exists", "current", "profile_id", "expected"),
    [
        (None, False, None, None, IntegrityStatus.NO_ENTRYPOINT),
        (PurePath("main.py"), False, None, 1, IntegrityStatus.MISSING),
        (PurePath("main.py"), True, None, 1, IntegrityStatus.UNVERIFIABLE),
        (PurePath("main.py"), True, REVIEWED_HASH, None, IntegrityStatus.NOT_REVIEWED),
    ],
)
def test_integrity_covers_unreviewed_and_unavailable_entrypoints(
    entrypoint: PurePath | None,
    exists: bool,
    current: ContentHash | None,
    profile_id: int | None,
    expected: IntegrityStatus,
) -> None:
    tool = make_tool(ROOT, entrypoint=entrypoint, content_hash=REVIEWED_HASH, execution_profile_id=profile_id)

    assert assess_integrity(tool, entry_exists=exists, current_hash=current) is expected


@pytest.mark.parametrize(
    ("integrity", "expected"),
    [
        (IntegrityStatus.VERIFIED, ToolState.REVIEWED),
        (IntegrityStatus.CHANGED, ToolState.CHANGED),
        (IntegrityStatus.NOT_REVIEWED, ToolState.PENDING_REVIEW),
        (IntegrityStatus.MISSING, ToolState.UNAVAILABLE),
        (IntegrityStatus.NO_ENTRYPOINT, ToolState.UNAVAILABLE),
        (IntegrityStatus.UNVERIFIABLE, ToolState.UNAVAILABLE),
    ],
)
def test_state_follows_integrity(integrity: IntegrityStatus, expected: ToolState) -> None:
    tool = make_tool(ROOT, content_hash=REVIEWED_HASH, execution_profile_id=1)

    assert derive_state(tool, integrity, APP_VERSION) is expected


def test_disabled_tool_is_reported_as_disabled_before_anything_else() -> None:
    tool = make_tool(ROOT, enabled=False)

    assert derive_state(tool, IntegrityStatus.CHANGED, APP_VERSION) is ToolState.DISABLED


def test_reviewed_tool_requiring_newer_atrox_is_incompatible() -> None:
    tool = make_tool(ROOT, execution_profile_id=1, minimum_atrox_version=SemanticVersion(9, 0, 0))

    assert derive_state(tool, IntegrityStatus.VERIFIED, APP_VERSION) is ToolState.INCOMPATIBLE


def test_every_status_has_a_label() -> None:
    assert all(status.label for status in IntegrityStatus)
    assert all(state.label for state in ToolState)


def test_approve_profile_pins_hash_and_records_approval_time() -> None:
    approved = make_tool(ROOT).approve_profile(3, REVIEWED_HASH, DEFAULT_NOW)

    assert (approved.execution_profile_id, approved.content_hash, approved.profile_approved_at) == (
        3,
        REVIEWED_HASH,
        DEFAULT_NOW,
    )


def test_revoke_profile_clears_profile_and_approval_time() -> None:
    approved = make_tool(ROOT).approve_profile(3, REVIEWED_HASH, DEFAULT_NOW)

    revoked = approved.revoke_profile()

    assert (revoked.execution_profile_id, revoked.profile_approved_at) == (None, None)
    assert revoked.content_hash == REVIEWED_HASH


def test_approval_time_without_profile_is_rejected() -> None:
    with pytest.raises(DomainValidationError):
        make_tool(ROOT, profile_approved_at=DEFAULT_NOW)
