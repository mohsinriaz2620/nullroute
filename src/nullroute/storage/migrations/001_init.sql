-- Initial NullRoute SQLite schema

CREATE TABLE IF NOT EXISTS blocklist_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    format TEXT NOT NULL DEFAULT 'hosts',
    enabled INTEGER NOT NULL DEFAULT 1,
    domain_count INTEGER NOT NULL DEFAULT 0,
    etag TEXT,
    last_modified TEXT,
    last_synced_at REAL,
    last_error TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('allow', 'deny', 'regex')),
    match_type TEXT NOT NULL DEFAULT 'suffix' CHECK (match_type IN ('exact', 'suffix', 'regex')),
    value TEXT NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    UNIQUE(kind, match_type, value)
);

CREATE TABLE IF NOT EXISTS client_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    network TEXT NOT NULL UNIQUE,
    blocking_mode TEXT,
    extra_lists TEXT NOT NULL DEFAULT '[]',
    paused_until REAL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS query_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    client_ip TEXT NOT NULL,
    transport TEXT NOT NULL,
    qname TEXT NOT NULL,
    qtype INTEGER NOT NULL,
    action TEXT NOT NULL,
    rcode INTEGER NOT NULL,
    reason TEXT NOT NULL,
    matched_rule TEXT,
    list_id INTEGER,
    cname_chain TEXT NOT NULL DEFAULT '[]',
    upstream TEXT,
    latency_ms REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
