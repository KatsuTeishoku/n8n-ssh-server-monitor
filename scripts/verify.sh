#!/usr/bin/env bash
set -euo pipefail
# shellcheck disable=SC1091
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

PASS=0
FAIL=0
check() {
  local name="$1"
  shift
  if "$@" >/dev/null 2>&1; then
    echo "  [PASS] ${name}"
    PASS=$((PASS + 1))
  else
    echo "  [FAIL] ${name}"
    FAIL=$((FAIL + 1))
  fi
}

check_wf01() {
  local resp
  resp=$(curl -sf -X POST "http://127.0.0.1:${N8N_HOST_PORT}/webhook/ssh-health-poll" -H "Content-Type: application/json" -d '{}')
  python3 -c 'import sys,json; d=json.loads(sys.argv[1]); assert d.get("hosts_polled")==3 and all(h.get("ssh_ok") for h in d.get("hosts",[]))' "$resp"
}

check_wf02_unauth() {
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "http://127.0.0.1:${N8N_HOST_PORT}/webhook/ssh-incident-action" -H "Content-Type: application/json" -d '{"action":"diagnose","host_id":"ssh-web-01"}')
  test "$code" = "401"
}

check_wf02_diag() {
  local resp
  resp=$(curl -sf -X POST "http://127.0.0.1:${N8N_HOST_PORT}/webhook/ssh-incident-action" -H "Content-Type: application/json" -H "X-SSHMon-Token: ${SSHMON_API_TOKEN}" -d '{"action":"diagnose","host_id":"ssh-web-01","requested_by":"verify.sh"}')
  python3 -c 'import sys,json; d=json.loads(sys.argv[1]); assert d.get("host_id")=="ssh-web-01" and "total=" in str(d.get("memory_summary",""))' "$resp"
}

check_wf03() {
  local resp
  resp=$(curl -sf -X POST "http://127.0.0.1:${N8N_HOST_PORT}/webhook/ssh-watchdog" -H "Content-Type: application/json" -d '{}')
  python3 -c 'import sys,json; d=json.loads(sys.argv[1]); assert d.get("sink_healthy") is True and d.get("status")=="ok"' "$resp"
}

check_bad_hmac() {
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "http://127.0.0.1:${MOCK_SINK_HOST_PORT}/alerts/webhook" -H "Content-Type: application/json" -H "X-SSHMon-Signature: sha256=invalid" -d '{"host_id":"ssh-web-01"}')
  test "$code" = "401"
}

echo "=== Project 12 Live Verification (Linux/WSL2) ==="

check "Docker container sshmon-postgres healthy" test "$(${DK} inspect -f '{{.State.Health.Status}}' sshmon-postgres)" = "healthy"
check "Docker container ssh-web-01 running" test "$(${DK} inspect -f '{{.State.Running}}' ssh-web-01)" = "true"
check "Docker container ssh-api-02 running" test "$(${DK} inspect -f '{{.State.Running}}' ssh-api-02)" = "true"
check "Docker container ssh-db-03 running" test "$(${DK} inspect -f '{{.State.Running}}' ssh-db-03)" = "true"
check "Docker container sshmon-mock-sink healthy" test "$(${DK} inspect -f '{{.State.Health.Status}}' sshmon-mock-sink)" = "healthy"
check "Docker container sshmon-grafana healthy" test "$(${DK} inspect -f '{{.State.Health.Status}}' sshmon-grafana)" = "healthy"
check "Docker container sshmon-n8n healthy" test "$(${DK} inspect -f '{{.State.Health.Status}}' sshmon-n8n)" = "healthy"
check "Postgres seeded with 3 fleet_hosts" test "$(${DK} exec sshmon-postgres psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -tAc 'SELECT COUNT(*) FROM fleet_hosts;')" = "3"
check "Mock Alert Sink /health returns 200 OK" curl -sf "http://127.0.0.1:${MOCK_SINK_HOST_PORT}/health"
check "Grafana /api/health returns 200 OK" curl -sf "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/health"
check "Grafana dashboard ssh-fleet-health provisioned" curl -sf -u "${GRAFANA_ADMIN_USER}:${GRAFANA_ADMIN_PASSWORD}" "http://127.0.0.1:${GRAFANA_HOST_PORT}/api/dashboards/uid/ssh-fleet-health"
check "Workflow 01 live SSH fleet poll returns 3 hosts" check_wf01
check "Workflow 02 rejects missing X-SSHMon-Token with HTTP 401" check_wf02_unauth
check "Workflow 02 captures live SSH diagnostic bundle with valid token" check_wf02_diag
check "Workflow 03 watchdog returns status=ok" check_wf03
check "Alert sink rejects invalid HMAC signature with HTTP 401" check_bad_hmac
check "Ephemeral SSH private key permissions are 0600" test "$(stat -c '%a' .runtime/ssh/id_ed25519)" = "600"

echo "=== Summary: ${PASS} passed, ${FAIL} failed ==="
test "${FAIL}" -eq 0
