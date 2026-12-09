-- Query log and rule lookup indexes

CREATE INDEX IF NOT EXISTS idx_query_log_ts ON query_log(ts DESC);
CREATE INDEX IF NOT EXISTS idx_query_log_qname ON query_log(qname);
CREATE INDEX IF NOT EXISTS idx_query_log_action ON query_log(action);
CREATE INDEX IF NOT EXISTS idx_query_log_client_ip ON query_log(client_ip);
CREATE INDEX IF NOT EXISTS idx_rules_kind_enabled ON rules(kind, enabled);
CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at);
