-- Project 12: n8n Server Health Monitor over SSH
-- PostgreSQL 16 schema & seed data

CREATE TABLE IF NOT EXISTS fleet_hosts (
  host_id       TEXT PRIMARY KEY,
  display_name  TEXT NOT NULL,
  role          TEXT NOT NULL,
  ssh_host      TEXT NOT NULL,
  ssh_port      INTEGER NOT NULL DEFAULT 22,
  ssh_user      TEXT NOT NULL DEFAULT 'n8nmon',
  service_name  TEXT NOT NULL,
  enabled       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS host_health_samples (
  id              BIGSERIAL PRIMARY KEY,
  poll_cycle_id   TEXT NOT NULL,
  host_id         TEXT NOT NULL REFERENCES fleet_hosts(host_id) ON DELETE CASCADE,
  collected_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  ssh_ok          BOOLEAN NOT NULL,
  ssh_latency_ms  NUMERIC(10,2) NOT NULL DEFAULT 0,
  cpu_pct         NUMERIC(6,2),
  ram_pct         NUMERIC(6,2),
  disk_pct        NUMERIC(6,2),
  load_1m         NUMERIC(8,2),
  load_5m         NUMERIC(8,2),
  load_15m        NUMERIC(8,2),
  uptime_sec      BIGINT,
  service_name    TEXT,
  service_status  TEXT NOT NULL DEFAULT 'unknown',
  overall_status  TEXT NOT NULL DEFAULT 'ok',
  fault_class     TEXT NOT NULL DEFAULT 'none',
  error_message   TEXT
);

CREATE INDEX IF NOT EXISTS idx_samples_host_time ON host_health_samples (host_id, collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_samples_time ON host_health_samples (collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_samples_cycle ON host_health_samples (poll_cycle_id);

CREATE TABLE IF NOT EXISTS host_flap_state (
  host_id               TEXT PRIMARY KEY REFERENCES fleet_hosts(host_id) ON DELETE CASCADE,
  consecutive_breaches  INTEGER NOT NULL DEFAULT 0,
  last_fault_class      TEXT NOT NULL DEFAULT 'none',
  last_status           TEXT NOT NULL DEFAULT 'ok',
  last_alert_at         TIMESTAMPTZ,
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS host_incidents (
  id               BIGSERIAL PRIMARY KEY,
  host_id          TEXT NOT NULL REFERENCES fleet_hosts(host_id) ON DELETE CASCADE,
  severity         TEXT NOT NULL,
  fault_class      TEXT NOT NULL,
  summary          TEXT NOT NULL,
  status           TEXT NOT NULL DEFAULT 'open',
  opened_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  acknowledged_at  TIMESTAMPTZ,
  resolved_at      TIMESTAMPTZ,
  operator_note    TEXT,
  alert_sent       BOOLEAN NOT NULL DEFAULT FALSE,
  recovery_sent    BOOLEAN NOT NULL DEFAULT FALSE,
  last_notified_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_incidents_host_status ON host_incidents (host_id, status, opened_at DESC);

CREATE TABLE IF NOT EXISTS diagnostic_bundles (
  id              BIGSERIAL PRIMARY KEY,
  incident_id     BIGINT REFERENCES host_incidents(id) ON DELETE SET NULL,
  host_id         TEXT NOT NULL REFERENCES fleet_hosts(host_id) ON DELETE CASCADE,
  captured_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  requested_by    TEXT NOT NULL DEFAULT 'operator',
  ssh_latency_ms  NUMERIC(10,2) NOT NULL DEFAULT 0,
  top_cpu_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
  top_mem_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
  disk_summary    TEXT,
  memory_summary  TEXT,
  uptime_summary  TEXT,
  service_status  TEXT,
  raw_payload     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_diag_host_time ON diagnostic_bundles (host_id, captured_at DESC);

CREATE TABLE IF NOT EXISTS watchdog_runs (
  id                    BIGSERIAL PRIMARY KEY,
  checked_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  collector_fresh       BOOLEAN NOT NULL,
  latest_sample_age_sec NUMERIC(10,2),
  sink_healthy          BOOLEAN NOT NULL,
  sink_http_status      INTEGER,
  hosts_reachable       INTEGER NOT NULL DEFAULT 0,
  hosts_total           INTEGER NOT NULL DEFAULT 0,
  purged_samples        INTEGER NOT NULL DEFAULT 0,
  status                TEXT NOT NULL DEFAULT 'ok',
  details               TEXT
);

CREATE INDEX IF NOT EXISTS idx_watchdog_time ON watchdog_runs (checked_at DESC);

-- Seed 3 real OpenSSH fleet targets
INSERT INTO fleet_hosts (host_id, display_name, role, ssh_host, ssh_port, ssh_user, service_name)
VALUES
  ('ssh-web-01', 'Web Edge 01',       'web-frontend', 'ssh-web-01', 22, 'n8nmon', 'nginx'),
  ('ssh-api-02', 'API Worker 02',     'api-backend',  'ssh-api-02', 22, 'n8nmon', 'api-worker'),
  ('ssh-db-03',  'Database Node 03',  'database',     'ssh-db-03',  22, 'n8nmon', 'postgres-exporter')
ON CONFLICT (host_id) DO NOTHING;

INSERT INTO host_flap_state (host_id, consecutive_breaches, last_fault_class, last_status)
VALUES
  ('ssh-web-01', 0, 'none', 'ok'),
  ('ssh-api-02', 0, 'none', 'ok'),
  ('ssh-db-03',  0, 'none', 'ok')
ON CONFLICT (host_id) DO NOTHING;
