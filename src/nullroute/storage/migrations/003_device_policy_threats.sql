-- Per-device policies and threat alerts

ALTER TABLE client_profiles ADD COLUMN policy TEXT NOT NULL DEFAULT '{}';

CREATE TABLE IF NOT EXISTS threat_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    client_ip TEXT NOT NULL,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL,
    domain TEXT NOT NULL,
    detail TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_threat_events_ts ON threat_events(ts);
