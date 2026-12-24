#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

MODE="${1:-standalone}"
echo "[bootstrap] Project 12: n8n Server Health Monitor over SSH (mode=${MODE})"

# 1. Generate .env if missing
if [ ! -f .env ]; then
  echo "[bootstrap] Generating .env with cryptographically random secrets..."
  rand_hex() { python3 -c "import secrets; print(secrets.token_hex($1))"; }
  cat >.env <<EOF
PROJECT_VERSION=1.0.0
TZ=Asia/Manila

POSTGRES_DB=sshmon
POSTGRES_USER=sshmon_admin
POSTGRES_PASSWORD=$(rand_hex 20)

GRAFANA_HOST_PORT=3004
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=$(rand_hex 16)

MOCK_SINK_HOST_PORT=8102
SSHMON_HMAC_SECRET=$(rand_hex 32)
SSHMON_API_TOKEN=$(rand_hex 24)

N8N_HOST_PORT=5682
N8N_ENCRYPTION_KEY=$(rand_hex 24)
N8N_OWNER_EMAIL=admin@sshmon.local
N8N_OWNER_PASSWORD=SshMon!$(rand_hex 10)

N8N_WEBHOOK_BASE=http://127.0.0.1:5682
N8N_CONTAINER=sshmon-n8n

CPU_WARN_PCT=75
CPU_CRIT_PCT=85
RAM_WARN_PCT=75
RAM_CRIT_PCT=85
DISK_WARN_PCT=80
DISK_CRIT_PCT=85
FLAP_CONSECUTIVE_BREACHES=2
ALERT_COOLDOWN_SECONDS=300
SAMPLE_RETENTION_DAYS=30
EOF
  chmod 600 .env
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

# 2. Generate ephemeral Ed25519 SSH keypair (never committed)
mkdir -p .runtime/ssh
if [ ! -f .runtime/ssh/id_ed25519 ]; then
  echo "[bootstrap] Generating ephemeral Ed25519 SSH keypair in .runtime/ssh/..."
  ssh-keygen -t ed25519 -N "" -C "n8nmon@sshmon-fleet" -f .runtime/ssh/id_ed25519 >/dev/null
fi
chmod 700 .runtime/ssh
chmod 600 .runtime/ssh/id_ed25519
chmod 644 .runtime/ssh/id_ed25519.pub

# 3. Start Docker Compose stack
if [ "${MODE}" = "standalone" ]; then
  ${DK} compose --profile standalone up -d --build
else
  ${DK} compose up -d --build
  if ${DK} ps --format '{{.Names}}' | grep -qx "n8n"; then
    ${DK} network connect sshmon_net n8n 2>/dev/null || true
    N8N_CONTAINER="n8n"
  fi
fi

# 4. Wait for core services
echo "[bootstrap] Waiting for Postgres, Mock Sink, Grafana, and n8n..."
for i in $(seq 1 40); do
  if ${DK} exec sshmon-postgres pg_isready -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1      && curl -sf "http://127.0.0.1:${MOCK_SINK_HOST_PORT}/health" >/dev/null 2>&1      && curl -sf "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

if [ "${MODE}" = "standalone" ]; then
  for i in $(seq 1 40); do
    if curl -sf "http://127.0.0.1:${N8N_HOST_PORT}/healthz/readiness" >/dev/null 2>&1; then
      break
    fi
    sleep 2
  done

  # Initialize n8n owner account (idempotent)
  curl -s -X POST "http://127.0.0.1:${N8N_HOST_PORT}/rest/owner/setup"     -H "Content-Type: application/json"     -d "{\"email\":\"${N8N_OWNER_EMAIL}\",\"firstName\":\"Jhaycee\",\"lastName\":\"Acain\",\"password\":\"${N8N_OWNER_PASSWORD}\"}" >/dev/null 2>&1 || true
fi

# 5. Build temporary credentials JSON and import into n8n
echo "[bootstrap] Importing Postgres + 3 Ed25519 SSH credentials into ${N8N_CONTAINER}..."
CRED_FILE=".runtime/n8n-credentials.json"
python3 - <<'PY'
import json, os
from pathlib import Path

priv_key = Path(".runtime/ssh/id_ed25519").read_text(encoding="utf-8")
creds = [
  {
    "id": "sshmon-pg-cred",
    "name": "SSHMon Postgres",
    "type": "postgres",
    "data": {
      "host": "sshmon-postgres",
      "database": os.environ.get("POSTGRES_DB", "sshmon"),
      "user": os.environ.get("POSTGRES_USER", "sshmon_admin"),
      "password": os.environ["POSTGRES_PASSWORD"],
      "port": 5432,
      "ssl": "disable"
    }
  }
]
for host in ("ssh-web-01", "ssh-api-02", "ssh-db-03"):
  creds.append({
    "id": f"sshmon-{host}",
    "name": f"SSH {host} (Ed25519)",
    "type": "sshPrivateKey",
    "data": {
      "host": host,
      "port": 22,
      "username": "n8nmon",
      "privateKey": priv_key,
      "passphrase": ""
    }
  })
Path(".runtime/n8n-credentials.json").write_text(json.dumps(creds, indent=2), encoding="utf-8")
PY
chmod 600 "${CRED_FILE}"

${DK} cp "${CRED_FILE}" "${N8N_CONTAINER}:/tmp/sshmon-creds.json"
${DK} exec -u node "${N8N_CONTAINER}" n8n import:credentials --input=/tmp/sshmon-creds.json
${DK} exec -u root "${N8N_CONTAINER}" rm -f /tmp/sshmon-creds.json
rm -f "${CRED_FILE}"

# 6. Import and activate Workflows 01-03
echo "[bootstrap] Importing and activating Workflows 01-03..."
for wf in workflows/01-ssh-fleet-health-collector.json workflows/02-ssh-incident-diagnostics-and-ack.json workflows/03-ssh-monitor-watchdog.json; do
  ${DK} cp "${wf}" "${N8N_CONTAINER}:/tmp/$(basename "${wf}")"
  ${DK} exec -u node "${N8N_CONTAINER}" n8n import:workflow --input="/tmp/$(basename "${wf}")"
  ${DK} exec -u root "${N8N_CONTAINER}" rm -f "/tmp/$(basename "${wf}")"
done

for wf_id in sshmon-wf-01 sshmon-wf-02 sshmon-wf-03; do
  ${DK} exec -u node "${N8N_CONTAINER}" n8n publish:workflow --id="${wf_id}" >/dev/null 2>&1 ||   ${DK} exec -u node "${N8N_CONTAINER}" n8n update:workflow --id="${wf_id}" --active=true >/dev/null 2>&1 || true
done

echo "[bootstrap] Restarting ${N8N_CONTAINER} to register active webhooks..."
${DK} restart "${N8N_CONTAINER}" >/dev/null
for i in $(seq 1 40); do
  if curl -sf "http://127.0.0.1:${N8N_HOST_PORT}/healthz/readiness" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "[bootstrap] Stack ready!"
echo "  - Fleet Control & Alert Sink : http://127.0.0.1:${MOCK_SINK_HOST_PORT}"
echo "  - Grafana Dashboard          : http://127.0.0.1:${GRAFANA_HOST_PORT}/d/ssh-fleet-health"
echo "  - Standalone n8n UI          : http://127.0.0.1:${N8N_HOST_PORT}"
