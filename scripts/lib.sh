#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

if docker info >/dev/null 2>&1; then
  DK="docker"
else
  DK="sudo docker"
fi

POSTGRES_DB="${POSTGRES_DB:-sshmon}"
POSTGRES_USER="${POSTGRES_USER:-sshmon_admin}"
GRAFANA_HOST_PORT="${GRAFANA_HOST_PORT:-3004}"
MOCK_SINK_HOST_PORT="${MOCK_SINK_HOST_PORT:-8102}"
N8N_HOST_PORT="${N8N_HOST_PORT:-5682}"
N8N_CONTAINER="${N8N_CONTAINER:-sshmon-n8n}"
N8N_WEBHOOK_BASE="${N8N_WEBHOOK_BASE:-http://127.0.0.1:${N8N_HOST_PORT}}"
