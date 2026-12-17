from __future__ import annotations

VERSION = 1

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE app_settings (
        key TEXT PRIMARY KEY NOT NULL CHECK (length(key) BETWEEN 1 AND 128),
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE tool_categories (
        id INTEGER PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE CHECK (length(slug) BETWEEN 1 AND 64),
        name TEXT NOT NULL CHECK (length(trim(name)) > 0),
        description TEXT NOT NULL DEFAULT ''
    )
    """,
    """
    CREATE TABLE execution_profiles (
        id INTEGER PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE CHECK (length(slug) BETWEEN 1 AND 64),
        name TEXT NOT NULL CHECK (length(trim(name)) > 0),
        description TEXT NOT NULL DEFAULT '',
        isolation TEXT NOT NULL CHECK (isolation IN ('none', 'host', 'container', 'vm', 'disposable_vm')),
        allowed_interpreters TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(allowed_interpreters)),
        network_allowed INTEGER NOT NULL DEFAULT 0 CHECK (network_allowed IN (0, 1)),
        timeout_seconds INTEGER NOT NULL CHECK (timeout_seconds BETWEEN 1 AND 86400),
        max_output_bytes INTEGER NOT NULL CHECK (max_output_bytes BETWEEN 1024 AND 268435456),
        enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1))
    )
    """,
    """
    CREATE TABLE tools (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 200),
        description TEXT NOT NULL DEFAULT '',
        category_id INTEGER REFERENCES tool_categories (id) ON DELETE SET NULL,
        root_path TEXT NOT NULL CHECK (length(root_path) > 0),
        source_path TEXT UNIQUE,
        entrypoint TEXT,
        language TEXT NOT NULL CHECK (
            language IN (
                'python', 'shell', 'javascript', 'typescript', 'ruby', 'go', 'rust', 'powershell',
                'java', 'binary', 'documentation', 'configuration', 'unknown'
            )
        ),
        version TEXT NOT NULL DEFAULT '',
        content_hash TEXT CHECK (content_hash IS NULL OR content_hash GLOB 'sha256:*'),
        risk_level TEXT NOT NULL CHECK (risk_level IN ('unknown', 'low', 'medium', 'high', 'critical')),
        execution_profile_id INTEGER REFERENCES execution_profiles (id) ON DELETE SET NULL,
        enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
        favorite INTEGER NOT NULL DEFAULT 0 CHECK (favorite IN (0, 1)),
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT,
        updated_at TEXT,
        last_scanned_at TEXT
    )
    """,
    "CREATE INDEX idx_tools_name ON tools (name COLLATE NOCASE)",
    "CREATE INDEX idx_tools_category ON tools (category_id)",
    "CREATE INDEX idx_tools_language ON tools (language)",
    "CREATE INDEX idx_tools_risk_level ON tools (risk_level)",
    "CREATE INDEX idx_tools_favorite_name ON tools (favorite DESC, name COLLATE NOCASE)",
    "CREATE INDEX idx_tools_updated_at ON tools (updated_at)",
    "CREATE INDEX idx_tools_profile ON tools (execution_profile_id)",
    """
    CREATE TABLE tool_tags (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE CHECK (name = lower(name) AND length(name) BETWEEN 1 AND 40)
    )
    """,
    """
    CREATE TABLE tool_tag_map (
        tool_id INTEGER NOT NULL REFERENCES tools (id) ON DELETE CASCADE,
        tag_id INTEGER NOT NULL REFERENCES tool_tags (id) ON DELETE CASCADE,
        PRIMARY KEY (tool_id, tag_id)
    ) WITHOUT ROWID
    """,
    "CREATE INDEX idx_tool_tag_map_tag ON tool_tag_map (tag_id)",
    """
    CREATE TABLE lab_environments (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
        purpose TEXT NOT NULL CHECK (purpose IN ('general', 'pentest', 'malware_analysis')),
        domain_name TEXT NOT NULL CHECK (length(domain_name) BETWEEN 1 AND 128),
        connection_uri TEXT NOT NULL,
        clean_snapshot TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT
    )
    """,
    """
    CREATE TABLE execution_history (
        id INTEGER PRIMARY KEY,
        tool_id INTEGER NOT NULL REFERENCES tools (id) ON DELETE CASCADE,
        profile_id INTEGER NOT NULL REFERENCES execution_profiles (id) ON DELETE RESTRICT,
        command_summary TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL CHECK (
            status IN ('running', 'succeeded', 'failed', 'cancelled', 'timed_out', 'rejected')
        ),
        exit_code INTEGER,
        log_path TEXT,
        environment_id INTEGER REFERENCES lab_environments (id) ON DELETE SET NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT
    )
    """,
    "CREATE INDEX idx_execution_history_started_at ON execution_history (started_at)",
    "CREATE INDEX idx_execution_history_status ON execution_history (status)",
    "CREATE INDEX idx_execution_history_tool ON execution_history (tool_id, started_at)",
    "CREATE INDEX idx_execution_history_profile ON execution_history (profile_id)",
    "CREATE INDEX idx_execution_history_environment ON execution_history (environment_id)",
    """
    CREATE TABLE audit_events (
        id INTEGER PRIMARY KEY,
        event_type TEXT NOT NULL CHECK (length(event_type) BETWEEN 1 AND 64 AND event_type = lower(event_type)),
        occurred_at TEXT NOT NULL,
        message TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(details) AND json_type(details) = 'object')
    )
    """,
    "CREATE INDEX idx_audit_events_occurred_at ON audit_events (occurred_at)",
    "CREATE INDEX idx_audit_events_type ON audit_events (event_type)",
    """
    CREATE TABLE report_index (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
        path TEXT NOT NULL CHECK (length(path) > 0),
        created_at TEXT NOT NULL,
        content_hash TEXT CHECK (content_hash IS NULL OR content_hash GLOB 'sha256:*'),
        tool_id INTEGER REFERENCES tools (id) ON DELETE SET NULL,
        execution_id INTEGER REFERENCES execution_history (id) ON DELETE SET NULL,
        scope TEXT NOT NULL DEFAULT '',
        environment TEXT NOT NULL DEFAULT ''
    )
    """,
    "CREATE INDEX idx_report_index_created_at ON report_index (created_at)",
    "CREATE INDEX idx_report_index_tool ON report_index (tool_id)",
    "CREATE INDEX idx_report_index_execution ON report_index (execution_id)",
    """
    CREATE TABLE watched_directories (
        id INTEGER PRIMARY KEY,
        path TEXT NOT NULL UNIQUE CHECK (length(path) > 0),
        enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
        added_at TEXT
    )
    """,
)
