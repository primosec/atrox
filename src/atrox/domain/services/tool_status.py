from __future__ import annotations

from atrox.domain.entities import Tool
from atrox.domain.value_objects import ContentHash, IntegrityStatus, SemanticVersion, ToolState

_UNAVAILABLE_INTEGRITY = frozenset(
    {IntegrityStatus.NO_ENTRYPOINT, IntegrityStatus.MISSING, IntegrityStatus.UNVERIFIABLE}
)


def assess_integrity(tool: Tool, *, entry_exists: bool, current_hash: ContentHash | None) -> IntegrityStatus:
    if tool.entrypoint is None:
        return IntegrityStatus.NO_ENTRYPOINT
    if not entry_exists:
        return IntegrityStatus.MISSING
    if current_hash is None:
        return IntegrityStatus.UNVERIFIABLE
    if tool.execution_profile_id is None or tool.content_hash is None:
        return IntegrityStatus.NOT_REVIEWED
    if current_hash != tool.content_hash:
        return IntegrityStatus.CHANGED
    return IntegrityStatus.VERIFIED


def derive_state(tool: Tool, integrity: IntegrityStatus, app_version: SemanticVersion) -> ToolState:
    if not tool.enabled:
        return ToolState.DISABLED
    if integrity in _UNAVAILABLE_INTEGRITY:
        return ToolState.UNAVAILABLE
    if integrity is IntegrityStatus.CHANGED:
        return ToolState.CHANGED
    if integrity is IntegrityStatus.NOT_REVIEWED:
        return ToolState.PENDING_REVIEW
    if tool.requires_newer_atrox(app_version):
        return ToolState.INCOMPATIBLE
    return ToolState.REVIEWED
