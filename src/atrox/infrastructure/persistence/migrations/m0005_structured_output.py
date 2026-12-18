from __future__ import annotations

VERSION = 5

STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE tools ADD COLUMN output_format TEXT NOT NULL DEFAULT ''
        CHECK (output_format IN ('', 'json'))
    """,
    """
    ALTER TABLE execution_history ADD COLUMN result_status TEXT NOT NULL DEFAULT 'none'
        CHECK (result_status IN ('none', 'captured', 'empty', 'invalid', 'too_large', 'unreadable'))
    """,
    """
    ALTER TABLE execution_history ADD COLUMN result_fields TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(result_fields) AND json_type(result_fields) = 'array')
    """,
    """
    ALTER TABLE execution_history ADD COLUMN result_truncated INTEGER NOT NULL DEFAULT 0
        CHECK (result_truncated IN (0, 1))
    """,
)
