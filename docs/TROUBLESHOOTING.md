# Troubleshooting & FAQ (v1.0.0)

### 1. Webhooks return HTTP 404 right after `bootstrap.sh` / `bootstrap.ps1`
n8n needs ~3–5 seconds after `/healthz` turns green to finish registering published webhooks. Wait 5 seconds and re-run `./scripts/verify.sh`, or check `docker logs sshmon-n8n` for `Processed 3 published workflows`.

### 2. OpenSSH `StrictModes` permission issues on Windows 11 Docker Desktop
Windows host bind mounts often appear as `0777` inside Linux containers. Each SSH target container mounts `.runtime/ssh/id_ed25519.pub` at `/run/ssh-pubkey/id_ed25519.pub:ro` and copies it at startup to `/etc/ssh/authorized_keys_n8nmon` owned by `root:root` (`0644`). If you regenerate keys, restart the 3 SSH targets: `docker compose restart ssh-web-01 ssh-api-02 ssh-db-03`.

### 3. Workflow 02 returns HTTP 401 Unauthorized
Pass `-H "X-SSHMon-Token: <SSHMON_API_TOKEN>"` using the token generated in your local `.env` file.

### 4. Grafana dashboard panels show "No Data"
Trigger at least one poll via `curl -X POST http://127.0.0.1:5682/webhook/ssh-health-poll -H "Content-Type: application/json" -d '{}'` and set the Grafana time range to **Last 15 minutes**.

### 5. Stopping & cleaning up containers
- Keep Postgres/Grafana volumes: `docker compose --profile standalone down`
- Full reset (delete volumes): `docker compose --profile standalone down -v`
