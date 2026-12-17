from __future__ import annotations

VERSION = 4

STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE tools ADD COLUMN profile_approved_at TEXT
        CHECK (profile_approved_at IS NULL OR length(profile_approved_at) BETWEEN 10 AND 40)
    """,
)
