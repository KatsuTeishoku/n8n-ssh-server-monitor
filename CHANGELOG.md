# Changelog

All notable changes to **n8n Server Health Monitor over SSH** are documented here.

## [1.0.0] - 2026-12-24 (PHT)
### Fixed (2026-12-23)
- Redrew the architecture diagrams so text stays inside its boxes and connector lines no longer cut through them. The deck and PDF report use the corrected versions.
- `bootstrap.sh` and `bootstrap.ps1` now wait for `/healthz/readiness`, so the import no longer collides with the first database migration.
- Both scripts now delete the copied credentials and workflow files as `root`. On Windows the old cleanup failed and left the SSH key and database password in the container.
- Added `.gitattributes` so Windows clones keep LF line endings in the container scripts.
- The `bootstrap.ps1` changes are syntax-checked only, because PowerShell 7 is not installed on this PC.

### Verified on Windows 11 (2026-12-23)
- `verify.sh` passed 16/17 from a fresh standalone setup (n8n 3.5.8): `benchmarks/verify-windows-standalone-2026-12-23-0052.txt`. The run before the fix passed 12/17.
- The remaining check expects SSH key mode 0600, which Git Bash cannot set on an NTFS drive.

### Added
- 7-container Docker Compose stack (`sshmon_net`, loopback-only host bindings `:3004`, `:8102`, `:5682`, internal-only PostgreSQL 16).
- Hardened Alpine 3.20 OpenSSH target image (`ssh-web-01`, `ssh-api-02`, `ssh-db-03`) with non-root user `n8nmon`, `PermitRootLogin no`, `PasswordAuthentication no`, and StrictModes-safe Ed25519 key installation.
- FastAPI Mock Alert Sink &amp; Fleet Control UI (`mock-sink/app.py`) with constant-time HMAC-SHA256 verification, 5-class deterministic fault injection, diagnostic viewer, and 503 outage toggle.
- Three production n8n workflows (`01-ssh-fleet-health-collector.json`, `02-ssh-incident-diagnostics-and-ack.json`, `03-ssh-monitor-watchdog.json`).
- Provisioned Grafana 13 PostgreSQL datasource &amp; 12-panel SSH Fleet Health dashboard.
- Cross-platform Linux/WSL2 Bash (`bootstrap.sh`, `verify.sh`) and Windows 11 PowerShell 7 (`bootstrap.ps1`, `verify.ps1`) scripts passing `PSScriptAnalyzer` with 0 findings.
- Live 135-probe benchmark suite (`scripts/benchmark.py`), Playwright portfolio demo (`demo.mp4` + `demo.gif` + screenshots), monochrome SVG workflow diagram, and 12-page formal PDF documentation.
