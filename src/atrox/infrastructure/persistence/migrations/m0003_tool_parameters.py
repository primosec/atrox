from __future__ import annotations

VERSION = 3

STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE tools ADD COLUMN parameters TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(parameters) AND json_type(parameters) = 'array')
    """,
)
