# n8n Server Health Monitor over SSH (v1.0.0)

[![Version](https://img.shields.io/badge/version-1.0.0-111827)](#version-history)
[![License: MIT](https://img.shields.io/badge/License-MIT-111827)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011%20%7C%20Linux%20%7C%20Docker-111827)](#quick-start)

Agentless, self-hosted Linux server health monitoring orchestrated by **n8n** over hardened **Ed25519 key-only OpenSSH**, with **PostgreSQL 16** telemetry history, **Grafana 13** observability, an atomic **2-consecutive-breach flap guard**, **HMAC-SHA256** signed alerting, and read-only SSH incident diagnostics.

![Demo Preview](demo/demo.gif)

---

## Key Capabilities
- **3 Active n8n Workflows:**
  1. `workflows/01-ssh-fleet-health-collector.json` — Parallel Ed25519 SSH polling every 1 min (or via `POST /webhook/ssh-health-poll`) across 3 Linux hosts (`ssh-web-01`, `ssh-api-02`, `ssh-db-03`), 5-class fault evaluation, atomic PostgreSQL CTE 2-breach flap guard + 300s cooldown dedupe, and HMAC-SHA256 alert/recovery dispatch.
  2. `workflows/02-ssh-incident-diagnostics-and-ack.json` — `X-SSHMon-Token` authenticated webhook (`POST /webhook/ssh-incident-action`) for read-only SSH diagnostic bundle capture (top-5 CPU/RAM processes, `df -h`, `free -m`, uptime) and operator incident `ack`/`resolve`.
  3. `workflows/03-ssh-monitor-watchdog.json` — Self-monitoring every 5 min (or via `POST /webhook/ssh-watchdog`) for collector heartbeat freshness, 30-day retention hygiene, and downstream alert sink HTTP 503 outage/recovery detection.
- **Zero Host Exposure for Databases & SSH Targets:** Only Grafana (`127.0.0.1:3004`), Mock Alert Sink & Fleet Control UI (`127.0.0.1:8102`), and standalone n8n (`127.0.0.1:5682`) bind to loopback.
- **Ephemeral Ed25519 SSH Keys:** Generated at runtime in `.runtime/ssh/` (`chmod 600`, strictly `.gitignore`d) — zero secrets or keys committed to git.

---

## Prerequisites
- **Windows 11 + Docker Desktop (WSL2 backend) + PowerShell 7 (`pwsh`)** — or **Linux/WSL2 + Docker Engine + Bash 5+**
- **OpenSSH Client Tools** (`ssh-keygen`, built into Windows 11 & Linux)
- **4 GB free RAM, 3 GB free disk** (measured 7-container footprint: **745.79 MiB RAM**)

---

## Quick Start

### Windows 11 (PowerShell 7)
```powershell
pwsh -NoProfile -File .\scripts\bootstrap.ps1 -Mode standalone
pwsh -NoProfile -File .\scripts\verify.ps1
```

### Linux / WSL2 (Bash)
```bash
./scripts/bootstrap.sh standalone
./scripts/verify.sh
python3 scripts/security-checklist.py
```

> **Project 1 Attach Mode:** Pass `attach` (`./scripts/bootstrap.sh attach` or `-Mode attach`) to connect your existing Project 1 n8n container (`https://localhost:8443`) to `sshmon_net`.

### Endpoints (Loopback `127.0.0.1` Only)
| Service | URL |
| --- | --- |
| Fleet Control & HMAC Alert Sink UI | `http://127.0.0.1:8102` |
| Grafana SSH Fleet Health Dashboard | `http://127.0.0.1:3004/d/ssh-fleet-health` |
| Standalone n8n Editor & Webhooks | `http://127.0.0.1:5682` |

---

## Live Quantified Benchmark Results (v1.0.0)
Measured live against the 7-container stack via `scripts/benchmark.py` (`benchmarks/benchmark-results.json`):

| Metric | Measured Result |
| --- | --- |
| Real SSH Probes Captured (45 cycles &times; 3 hosts) | **135 / 135 (100.0%)** |
| Sustained Throughput | **2.56 SSH probes/s** |
| SSH Probe Latency (p50 / p95 / mean) | **369.0 ms / 377.3 ms / 369.11 ms** |
| End-to-End Poll Cycle Latency (p50 / p95) | **1,169.96 ms / 1,192.71 ms** |
| PostgreSQL Insert Latency (p50 / p95) | **83.17 ms / 99.13 ms** |
| 5-Class Fault Detection Accuracy (Precision / Recall) | **100.0% (100.0% / 100.0%, TP=5, TN=13, FP=0, FN=0)** |
| Single Transient Spike Suppression | **100.0% (0 false alerts)** |
| Cooldown Duplicate Alerts | **0 duplicates** |
| Watchdog 503 Outage Detection &amp; Recovery | **Detected &amp; recovered in 0.031 s** |
| Total 7-Container RAM Footprint | **745.79 MiB (~0.73 GiB)** |
| Verification &amp; Security Gates | **17/17 Bash, 7/7 PowerShell 7, 0 PSScriptAnalyzer, 8/8 Security, 0 Secret Hits** |
| Self-Hosted Monthly Cost | **₱0 / mo ($0 / mo)** |

---

## Documentation & Artifacts
- Formal 12-Page PDF Documentation: [`docs/n8n-SSH-Server-Health-Monitor-Documentation.pdf`](docs/n8n-SSH-Server-Health-Monitor-Documentation.pdf)
- Workflow Topology Diagram (SVG): [`docs/diagrams/n8n-ssh-workflow.svg`](docs/diagrams/n8n-ssh-workflow.svg)
- Security &amp; Secrets Checklist: [`docs/SECURITY-CHECKLIST.md`](docs/SECURITY-CHECKLIST.md)
- Troubleshooting &amp; FAQ: [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)
- Portfolio Demo Video &amp; Screenshots: [`demo/demo.mp4`](demo/demo.mp4), [`demo/demo.gif`](demo/demo.gif), [`demo/screenshots/`](demo/screenshots/)

## Version History
See [`CHANGELOG.md`](CHANGELOG.md). Licensed under the [MIT License](LICENSE).
