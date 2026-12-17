from __future__ import annotations

VERSION = 2

STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE tools ADD COLUMN manifest_id TEXT
        CHECK (manifest_id IS NULL OR length(manifest_id) BETWEEN 3 AND 97)
    """,
    """
    ALTER TABLE tools ADD COLUMN suggested_profile TEXT NOT NULL DEFAULT ''
        CHECK (length(suggested_profile) <= 64)
    """,
    """
    ALTER TABLE tools ADD COLUMN minimum_atrox_version TEXT NOT NULL DEFAULT ''
        CHECK (length(minimum_atrox_version) <= 32)
    """,
    "CREATE UNIQUE INDEX idx_tools_manifest_id ON tools (manifest_id) WHERE manifest_id IS NOT NULL",
)
