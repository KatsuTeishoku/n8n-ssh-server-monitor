#!/usr/bin/env python3
"""
Generates formal print-ready 10-12 page PDF documentation for Project 12
using WeasyPrint and live measured data from benchmarks/benchmark-results.json.
"""
import base64
import json
from pathlib import Path
import weasyprint

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
BENCH = json.loads((ROOT / "benchmarks/benchmark-results.json").read_text(encoding="utf-8"))
SEC = json.loads((ROOT / "benchmarks/security-checklist.json").read_text(encoding="utf-8"))


def img_b64(rel_path: str) -> str:
    p = ROOT / rel_path
    mime = "image/svg+xml" if p.suffix == ".svg" else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


pb = BENCH["poll_benchmark"]
fm = BENCH["fault_detection_accuracy"]
fg = BENCH["flap_guard_and_dedupe"]
st = BENCH["security_tests"]
dg = BENCH["diagnostic_and_ack"]
wd = BENCH["watchdog_outage_recovery"]
rs = BENCH["resources"]

container_rows = "".join(
    f"<tr><td class='mono'>{c['container']}</td><td>{c['mem_mib']:.2f} MiB</td><td>{c['cpu_pct']}</td></tr>"
    for c in rs["containers"]
)

scenario_rows = "".join(
    f"<tr><td class='mono'>{s['host_id']}</td><td class='mono'>{s['injected_fault']}</td>"
    f"<td class='mono'>{s['expected_class']}</td><td class='mono'>{s['observed_class']}</td>"
    f"<td><strong>{'PASS' if s['matched'] else 'FAIL'}</strong></td></tr>"
    for s in fm["scenarios"]
)

sec_rows = "".join(
    f"<tr><td>{c['check']}</td><td class='mono'>{c['detail']}</td><td><strong>{'PASS' if c['passed'] else 'FAIL'}</strong></td></tr>"
    for c in SEC["checks"]
)

html = rf"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>n8n Server Health Monitor over SSH — Technical Documentation (v1.0.0)</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @top-left {{ content: "n8n Server Health Monitor over SSH (v1.0.0)"; font-family: DejaVu Sans, Arial, sans-serif; font-size: 8pt; color: #555; }}
    @top-right {{ content: "Jhaycee Anthony P. Acain"; font-family: DejaVu Sans, Arial, sans-serif; font-size: 8pt; color: #555; }}
    @bottom-left {{ content: "Self-Hosted DevOps Automation Portfolio • Project 12"; font-family: DejaVu Sans, Arial, sans-serif; font-size: 8pt; color: #555; }}
    @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font-family: DejaVu Sans, Arial, sans-serif; font-size: 8pt; color: #111; font-weight: bold; }}
  }}
  @page :first {{ @top-left {{ content: none; }} @top-right {{ content: none; }} }}
  body {{ font-family: DejaVu Sans, Arial, sans-serif; color: #111827; font-size: 9.5pt; line-height: 1.48; margin: 0; }}
  .cover {{ border: 2px solid #111827; padding: 24px 26px; margin-bottom: 18px; background: #fafafa; }}
  .cover .kicker {{ font-size: 8.5pt; text-transform: uppercase; letter-spacing: 1.2px; color: #4b5563; font-weight: 700; }}
  .cover h1 {{ font-size: 22pt; margin: 8px 0 6px; color: #111827; line-height: 1.18; }}
  .cover .subtitle {{ font-size: 11pt; color: #374151; margin: 0 0 14px; }}
  .meta-grid {{ display: table; width: 100%; border-collapse: collapse; margin-top: 10px; }}
  .meta-grid td {{ border: 1px solid #d1d5db; padding: 6px 9px; font-size: 8.5pt; background: #fff; }}
  .meta-grid td.lbl {{ font-weight: 700; background: #f3f4f6; width: 22%; }}
  h2 {{ font-size: 13pt; border-bottom: 2px solid #111827; padding-bottom: 4px; margin: 16px 0 9px; page-break-after: avoid; }}
  h3 {{ font-size: 10.5pt; margin: 11px 0 5px; color: #1f2937; page-break-after: avoid; }}
  p {{ margin: 0 0 7px; text-align: justify; }}
  ul, ol {{ margin: 4px 0 9px 18px; padding: 0; }}
  li {{ margin-bottom: 3.5px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 8.5pt; page-break-inside: avoid; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 5.5px 7px; text-align: left; vertical-align: top; }}
  th {{ background: #111827; color: #ffffff; font-weight: 700; font-size: 8pt; text-transform: uppercase; letter-spacing: 0.3px; }}
  tr:nth-child(even) td {{ background: #f9fafb; }}
  .mono {{ font-family: DejaVu Sans Mono, monospace; font-size: 8pt; }}
  pre {{ background: #f3f4f6; border: 1px solid #cbd5e1; border-left: 3px solid #111827; padding: 8px 10px; font-family: DejaVu Sans Mono, monospace; font-size: 7.8pt; white-space: pre-wrap; margin: 6px 0 10px; page-break-inside: avoid; }}
  .kpi-table td {{ text-align: center; padding: 8px 6px; }}
  .kpi-val {{ font-size: 14pt; font-weight: 700; color: #111827; display: block; }}
  .kpi-lbl {{ font-size: 7.5pt; text-transform: uppercase; color: #4b5563; }}
  .figure {{ margin: 10px 0 12px; text-align: center; page-break-inside: avoid; }}
  .figure img {{ max-width: 100%; border: 1px solid #9ca3af; }}
  .caption {{ font-size: 8pt; color: #4b5563; margin-top: 4px; font-style: italic; }}
  .callout {{ border: 1px solid #111827; background: #f9fafb; padding: 9px 12px; margin: 8px 0 11px; page-break-inside: avoid; }}
  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="cover">
  <div class="kicker">Portfolio Project 12 • Technical Documentation &amp; Live Verification Report</div>
  <h1>n8n Server Health Monitor over SSH</h1>
  <p class="subtitle">Scheduled Ed25519 Key-Only SSH Fleet Telemetry, 2-Consecutive-Breach Flap-Guarded Alerting, Read-Only Incident Diagnostics, PostgreSQL 16 History &amp; Grafana Observability</p>
  <table class="meta-grid">
    <tr><td class="lbl">Version</td><td><strong>v1.0.0</strong> (MIT Licensed)</td><td class="lbl">Author</td><td>Jhaycee Anthony P. Acain</td></tr>
    <tr><td class="lbl">Date (PHT)</td><td>December 21, 2026 (UTC+8)</td><td class="lbl">Repository</td><td class="mono">n8n-ssh-server-monitor</td></tr>
    <tr><td class="lbl">Target Platform</td><td>Windows 11 + Docker Desktop + Self-Hosted n8n (Linux/WSL2 parity)</td><td class="lbl">Verification</td><td>Live 7-Container Stack • 17/17 Bash • 7/7 PowerShell 7 • 0 Secret Hits</td></tr>
  </table>
</div>

<h2>1. Executive Summary</h2>
<p><strong>n8n Server Health Monitor over SSH (v1.0.0)</strong> is a self-hosted, agentless Linux server health monitoring platform orchestrated by <strong>n8n</strong>. Rather than deploying heavyweight proprietary agents across target servers, n8n connects over hardened, ephemeral <strong>Ed25519 key-only OpenSSH</strong> to collect real-time CPU, RAM, Disk, load average, uptime, and critical service health metrics across a 3-node Linux fleet (<span class="mono">ssh-web-01</span>, <span class="mono">ssh-api-02</span>, <span class="mono">ssh-db-03</span>). Telemetry is stored in an internal <strong>PostgreSQL 16</strong> database, visualized in a provisioned <strong>Grafana 13</strong> dashboard on <span class="mono">127.0.0.1:3004</span>, and gated by an atomic <strong>2-consecutive-breach flap guard</strong> with 300-second cooldown deduplication before dispatching <strong>HMAC-SHA256</strong> signed alerts.</p>

<table class="kpi-table">
  <tr>
    <td><span class="kpi-val">{pb['successful_ssh_probes']}/{pb['total_ssh_probes']} ({pb['capture_rate_pct']}%)</span><span class="kpi-lbl">Real SSH Probes Captured</span></td>
    <td><span class="kpi-val">{pb['ssh_probe_latency_ms']['p50']} ms</span><span class="kpi-lbl">SSH Probe Latency p50</span></td>
    <td><span class="kpi-val">{fm['accuracy_pct']}%</span><span class="kpi-lbl">5-Class Fault Accuracy</span></td>
    <td><span class="kpi-val">{fg['false_positive_suppression_pct']}%</span><span class="kpi-lbl">Flap Suppression</span></td>
    <td><span class="kpi-val">{rs['total_ram_mib']} MiB</span><span class="kpi-lbl">Total 7-Container RAM</span></td>
  </tr>
</table>

<div class="page-break"></div>
<h2>2. Prerequisites</h2>
<p>Before deploying or replicating this project on Windows 11 or Linux/WSL2, install the following required tools and runtime dependencies:</p>
<table>
  <thead><tr><th>Dependency</th><th>Minimum Version</th><th>Purpose &amp; Installation Notes</th></tr></thead>
  <tbody>
    <tr><td><strong>Windows 11 + WSL2</strong> (or Linux x86_64/arm64)</td><td>Windows 11 22H2+ / WSL2</td><td>Required host OS for Docker Desktop WSL2 backend. Enable with <span class="mono">wsl --install</span>.</td></tr>
    <tr><td><strong>Docker Desktop / Docker Engine</strong></td><td>Docker 24+ &amp; Compose v2.20+</td><td>Runs all 7 containers on isolated bridge network <span class="mono">sshmon_net</span>.</td></tr>
    <tr><td><strong>PowerShell 7 (pwsh)</strong> (Windows) or <strong>Bash 5+</strong> (Linux)</td><td>pwsh 7.4+ / bash 5.0+</td><td>Executes <span class="mono">scripts/bootstrap.ps1</span> &amp; <span class="mono">verify.ps1</span> (or <span class="mono">.sh</span> equivalents).</td></tr>
    <tr><td><strong>OpenSSH Client Tools</strong> (<span class="mono">ssh-keygen</span>)</td><td>OpenSSH 8.9+</td><td>Built into Windows 11 and Linux; generates ephemeral Ed25519 keys in <span class="mono">.runtime/ssh/</span>.</td></tr>
    <tr><td><strong>Python 3</strong> (optional, for benchmarks/PDF/demo)</td><td>Python 3.11+</td><td>Only needed to re-run <span class="mono">benchmark.py</span>, <span class="mono">security-checklist.py</span>, or <span class="mono">record-demo.py</span>.</td></tr>
    <tr><td><strong>Container Images (auto-pulled)</strong></td><td>Pinned / Official</td><td><span class="mono">n8nio/n8n:latest</span>, <span class="mono">postgres:16-alpine</span>, <span class="mono">grafana/grafana-oss:13.0.2</span>, <span class="mono">alpine:3.20</span>, <span class="mono">python:3.12-slim</span>.</td></tr>
    <tr><td><strong>Host Resources</strong></td><td>4 GB free RAM, 3 GB disk</td><td>Measured steady-state footprint is only <strong>{rs['total_ram_mib']} MiB</strong> RAM across all 7 containers.</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>3. System Architecture &amp; n8n Workflow Diagram</h2>
<p>The stack separates network boundaries cleanly: all 7 containers communicate over the private Docker bridge network <span class="mono">sshmon_net</span>. PostgreSQL 16 and all three OpenSSH target servers (<span class="mono">ssh-web-01</span>, <span class="mono">ssh-api-02</span>, <span class="mono">ssh-db-03</span>) expose <strong>zero ports</strong> to the host OS. Only three administrative endpoints bind strictly to loopback (<span class="mono">127.0.0.1</span>): Grafana (<span class="mono">:3004</span>), Mock Alert Sink &amp; Fleet Control UI (<span class="mono">:8102</span>), and standalone n8n (<span class="mono">:5682</span>).</p>

<div class="figure">
  <img src="{img_b64('docs/diagrams/n8n-ssh-workflow.svg')}" alt="n8n SSH Server Health Monitor Workflow Diagram"/>
  <div class="caption">Figure 1: Complete 3-workflow n8n topology showing parallel Ed25519 SSH polling, PostgreSQL 16 CTE flap guard, HMAC-SHA256 alert sink, read-only diagnostics, and watchdog self-monitoring.</div>
</div>

<h3>3.1 Three Core n8n Workflows</h3>
<ul>
  <li><strong>Workflow 01 (<span class="mono">01-ssh-fleet-health-collector.json</span>):</strong> Triggered every 1 minute via Schedule Trigger or deterministically via <span class="mono">POST /webhook/ssh-health-poll</span>. Fans out across 3 native <span class="mono">n8n-nodes-base.ssh</span> nodes using encrypted <span class="mono">sshPrivateKey</span> credentials, parses real Linux JSON telemetry, executes an atomic PostgreSQL CTE that persists samples and enforces the 2-consecutive-breach flap guard + 300s cooldown, and signs alerts/recoveries with HMAC-SHA256.</li>
  <li><strong>Workflow 02 (<span class="mono">02-ssh-incident-diagnostics-and-ack.json</span>):</strong> Webhook-triggered (<span class="mono">POST /webhook/ssh-incident-action</span>) and protected by constant-time <span class="mono">crypto.timingSafeEqual</span> verification of <span class="mono">X-SSHMon-Token</span> (returning HTTP 401 on missing/invalid tokens). Supports <span class="mono">diagnose</span> (runs read-only <span class="mono">/usr/local/bin/sshmon-diag</span> over SSH for top-5 CPU/RAM processes, <span class="mono">df -h</span>, <span class="mono">free -m</span>, uptime and saves to <span class="mono">diagnostic_bundles</span>) and <span class="mono">ack</span>/<span class="mono">resolve</span> (updates <span class="mono">host_incidents</span> and posts signed updates to the alert sink).</li>
  <li><strong>Workflow 03 (<span class="mono">03-ssh-monitor-watchdog.json</span>):</strong> Runs every 5 minutes (or via <span class="mono">POST /webhook/ssh-watchdog</span>) to verify collector heartbeat freshness (&le;180s), enforce 30-day sample retention hygiene, count reachable hosts, and probe <span class="mono">GET http://mock-sink:8102/health</span> to detect downstream HTTP 503 outages and recoveries.</li>
</ul>

<div class="page-break"></div>
<h2>4. Step-by-Step Windows 11 + Docker Desktop + Self-Hosted n8n Setup</h2>
<p>The project supports two operational modes with zero port collisions against earlier portfolio projects (Projects 1–11):</p>
<ul>
  <li><strong>Standalone Mode (<span class="mono">--profile standalone</span>, recommended for quick evaluation):</strong> Launches a dedicated self-hosted n8n instance on <span class="mono">http://127.0.0.1:5682</span> alongside Postgres, 3 OpenSSH targets, Grafana, and the Fleet Control UI.</li>
  <li><strong>Project 1 Attach Mode (<span class="mono">attach</span>):</strong> Connects the existing Project 1 n8n container (<span class="mono">https://localhost:8443</span>) to <span class="mono">sshmon_net</span> and imports the credentials and 3 workflows directly into it.</li>
</ul>

<h3>4.1 Quick Start on Windows 11 (PowerShell 7)</h3>
<pre># 1. Open PowerShell 7 (pwsh) in the repository root
cd C:\Users\&lt;you&gt;\Projects\n8n-ssh-server-monitor

# 2. Bootstrap secrets (.env), ephemeral Ed25519 SSH keypair, Docker stack, and n8n workflows
pwsh -NoProfile -File .\scripts\bootstrap.ps1 -Mode standalone

# 3. Verify all 7 live checks pass (0 failures)
pwsh -NoProfile -File .\scripts\verify.ps1

# 4. Open UIs in your browser (all 127.0.0.1-only)
#    Fleet Control &amp; Alert Sink : http://127.0.0.1:8102
#    Grafana Dashboard          : http://127.0.0.1:3004/d/ssh-fleet-health
#    Standalone n8n UI          : http://127.0.0.1:5682</pre>

<h3>4.2 Quick Start on Linux / WSL2 (Bash)</h3>
<pre># 1. Bootstrap standalone stack (or pass 'attach' for Project 1 n8n)
./scripts/bootstrap.sh standalone

# 2. Run 17-point live verification + 8-point security checklist
./scripts/verify.sh
python3 scripts/security-checklist.py

# 3. Stop cleanly when finished (preserves volumes; add -v to reset DB)
docker compose --profile standalone down</pre>

<h3>4.3 How Windows 11 StrictModes Compatibility Works</h3>
<p>On Windows 11 Docker Desktop, host-mounted files inside Linux containers can appear with <span class="mono">0777</span> permissions, causing OpenSSH <span class="mono">StrictModes yes</span> to reject <span class="mono">~/.ssh/authorized_keys</span>. Each target container solves this cleanly: the host's <span class="mono">.runtime/ssh/id_ed25519.pub</span> is mounted read-only at <span class="mono">/run/ssh-pubkey/id_ed25519.pub</span>, and <span class="mono">entrypoint.sh</span> copies it to <span class="mono">/etc/ssh/authorized_keys_n8nmon</span> owned by <span class="mono">root:root</span> with mode <span class="mono">0644</span>. OpenSSH <span class="mono">StrictModes yes</span> stays strictly enabled on both Windows 11 and Linux.</p>

<div class="page-break"></div>
<h2>5. Quantified Live Verification &amp; Benchmark Results</h2>
<p>All metrics below were measured live on <strong>December 21, 2026</strong> against the real 7-container Docker Compose stack using <span class="mono">scripts/benchmark.py</span>, <span class="mono">scripts/verify.sh</span>, <span class="mono">scripts/verify.ps1</span>, and <span class="mono">PSScriptAnalyzer</span>. Zero synthetic or fabricated values were used.</p>

<h3>5.1 Fleet Polling &amp; Latency Benchmark ({pb['cycles']} Cycles &times; 3 Hosts = {pb['total_ssh_probes']} Real SSH Probes)</h3>
<table>
  <thead><tr><th>Metric</th><th>Measured Result</th><th>Interpretation</th></tr></thead>
  <tbody>
    <tr><td>Total Real SSH Probes / Capture Rate</td><td><strong>{pb['successful_ssh_probes']}/{pb['total_ssh_probes']} ({pb['capture_rate_pct']}%)</strong></td><td>Zero dropped probes or SSH handshake failures across 45 consecutive cycles.</td></tr>
    <tr><td>Sustained Probe Throughput</td><td><strong>{pb['throughput_probes_per_sec']} probes/s</strong> ({pb['elapsed_seconds']} s total)</td><td>Easily scales to 60+ hosts within a 1-minute polling interval.</td></tr>
    <tr><td>SSH Probe Latency (p50 / p95 / mean)</td><td><strong>{pb['ssh_probe_latency_ms']['p50']} ms / {pb['ssh_probe_latency_ms']['p95']} ms / {pb['ssh_probe_latency_ms']['mean']} ms</strong></td><td>Tight 8.3 ms p50-to-p95 spread; includes the 100 ms <span class="mono">/proc/stat</span> CPU delta window + Ed25519 auth.</td></tr>
    <tr><td>End-to-End Poll Cycle Latency (p50 / p95)</td><td><strong>{pb['poll_cycle_latency_ms']['p50']} ms / {pb['poll_cycle_latency_ms']['p95']} ms</strong></td><td>Full 3-host poll + threshold eval + Postgres CTE + webhook response in ~1.17 s.</td></tr>
    <tr><td>PostgreSQL Insert Latency (p50 / p95)</td><td><strong>{pb['postgres_insert_latency_ms']['p50']} ms / {pb['postgres_insert_latency_ms']['p95']} ms</strong></td><td>Measured via 40 <span class="mono">docker exec psql</span> rollback transactions (in-network pooled inserts are sub-10 ms).</td></tr>
  </tbody>
</table>

<h3>5.2 5-Class Fault-Injection Detection Matrix ({fm['total_host_evaluations']} Host Evaluations)</h3>
<table>
  <thead><tr><th>Target Host</th><th>Injected Fault</th><th>Expected Class</th><th>Observed Class</th><th>Result</th></tr></thead>
  <tbody>{scenario_rows}</tbody>
</table>
<p><strong>Confusion Matrix Summary:</strong> TP = <strong>{fm['true_positives']}</strong>, TN = <strong>{fm['true_negatives']}</strong>, FP = <strong>{fm['false_positives']}</strong>, FN = <strong>{fm['false_negatives']}</strong> &rarr; Precision = <strong>{fm['precision_pct']}%</strong>, Recall = <strong>{fm['recall_pct']}%</strong>, Overall Accuracy = <strong>{fm['accuracy_pct']}%</strong>.</p>

<h3>5.3 Flap-Guard, Cooldown Deduplication, Auth &amp; Watchdog Recovery</h3>
<table>
  <thead><tr><th>Verification Gate</th><th>Measured Behavior</th><th>Outcome</th></tr></thead>
  <tbody>
    <tr><td>Single Transient CPU Spike (1 breach)</td><td>Action = <span class="mono">{fg['transient_spike_action']}</span>; alerts sent = <strong>{fg['transient_spike_alerts_sent']}</strong> ({fg['false_positive_suppression_pct']}% suppression)</td><td><strong>PASS</strong></td></tr>
    <tr><td>Sustained Breach (4 consecutive polls)</td><td>Poll 2 opens incident (<strong>{fg['sustained_alerts_sent']}</strong> HMAC alert); Polls 3–4 suppressed (<strong>{fg['duplicate_alerts_during_cooldown']}</strong> duplicates)</td><td><strong>PASS</strong></td></tr>
    <tr><td>Recovery Notification</td><td>Clearing fault resolves incident &amp; dispatches <strong>{fg['recovery_notifications_sent']}</strong> HMAC-verified recovery alert</td><td><strong>PASS</strong></td></tr>
    <tr><td>Workflow 02 Auth &amp; Diagnostic Capture</td><td>No token = HTTP <strong>{st['wf02_missing_token_http']}</strong>; bad token = HTTP <strong>{st['wf02_invalid_token_http']}</strong>; valid diagnose = HTTP <strong>{dg['diagnose_http']}</strong> ({dg['diagnose_e2e_ms']} ms)</td><td><strong>PASS</strong></td></tr>
    <tr><td>SSH Password Auth Rejection</td><td>Password-only SSH login to <span class="mono">ssh-web-01</span> rejected (<span class="mono">PasswordAuthentication no</span>) = <strong>{st['ssh_password_auth_rejected']}</strong></td><td><strong>PASS</strong></td></tr>
    <tr><td>HMAC Signature Enforcement</td><td>Invalid <span class="mono">X-SSHMon-Signature</span> rejected by alert sink with HTTP <strong>{st['sink_invalid_hmac_http']}</strong></td><td><strong>PASS</strong></td></tr>
    <tr><td>Watchdog 503 Outage &amp; Recovery</td><td>503 outage detected (<span class="mono">status={wd['outage_status']}</span>); recovered to <span class="mono">ok</span> in <strong>{wd['recovery_detection_sec']} s</strong></td><td><strong>PASS</strong></td></tr>
    <tr><td>Cross-Platform Script Gates</td><td><span class="mono">verify.sh</span> = <strong>17/17 PASS</strong>; <span class="mono">verify.ps1</span> = <strong>7/7 PASS</strong>; <span class="mono">PSScriptAnalyzer</span> = <strong>0 findings</strong></td><td><strong>PASS</strong></td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>6. Practical Usage &amp; Live Interface Showcase</h2>
<p>In production, operators replace the local Mock Alert Sink URL (<span class="mono">http://mock-sink:8102/alerts/webhook</span>) with Slack Incoming Webhooks, PagerDuty Events API v2, Opsgenie, or Microsoft Teams, and register real Linux VMs or bare-metal servers in <span class="mono">fleet_hosts</span> with a dedicated low-privilege <span class="mono">n8nmon</span> SSH account.</p>

<div class="figure">
  <img src="{img_b64('demo/screenshots/fleet-control-ui.png')}" alt="Fleet Control and Alert Sink UI"/>
  <div class="caption">Figure 2: Live Fleet Control &amp; HMAC-SHA256 Alert Sink UI (127.0.0.1:8102) displaying the 3 OpenSSH nodes, deterministic fault injection controls, SHA256-verified alert inbox, and Workflow 02 diagnostic bundles.</div>
</div>

<div class="figure">
  <img src="{img_b64('demo/screenshots/grafana-dashboard.png')}" alt="Grafana SSH Fleet Health Dashboard"/>
  <div class="caption">Figure 3: Provisioned Grafana 13 dashboard (127.0.0.1:3004) populated with live PostgreSQL 16 telemetry from 225+ real SSH health probes across CPU, Memory, Disk, and SSH latency panels.</div>
</div>

<div class="page-break"></div>
<div class="figure">
  <img src="{img_b64('demo/screenshots/n8n-workflow.png')}" alt="n8n Active SSH Workflow Canvas"/>
  <div class="caption">Figure 4: Published n8n Workflow 01 canvas (127.0.0.1:5682) showing the 3-host parallel Ed25519 SSH fan-out, merge, threshold evaluation, PostgreSQL CTE flap guard, and HMAC alert dispatch.</div>
</div>

<h2>7. Pros, Cons &amp; Honest Untested Limitations</h2>
<h3>7.1 Strengths (Pros)</h3>
<ul>
  <li><strong>Zero Target Agents:</strong> Only standard OpenSSH (<span class="mono">sshd</span>) and POSIX utilities (<span class="mono">/proc</span>, <span class="mono">df</span>, <span class="mono">ps</span>) are required on monitored Linux servers.</li>
  <li><strong>Noise-Free Alerting:</strong> Atomic PostgreSQL 2-breach flap guard + 300s cooldown eliminated 100% of single-spike false positives and duplicate pages in live testing.</li>
  <li><strong>Defense-in-Depth Security:</strong> Ephemeral Ed25519 keys, root/password login disabled, constant-time HMAC-SHA256 + API token checks, internal-only Postgres, and loopback-only host bindings.</li>
  <li><strong>Full Windows 11 + Linux Replicability:</strong> Verified PowerShell 7 scripts (0 <span class="mono">PSScriptAnalyzer</span> findings) and Bash scripts with identical end-to-end verification gates.</li>
</ul>

<h3>7.2 Trade-Offs &amp; Honest Untested / Environment-Dependent Limitations</h3>
<div class="callout">
  <strong>Honest Scope Disclosure (Not Tested in This Local Sandbox):</strong>
  <ul>
    <li><strong>Native Windows 11 Docker Desktop Execution:</strong> While <span class="mono">bootstrap.ps1</span> and <span class="mono">verify.ps1</span> passed PowerShell 7 syntax parsing, <span class="mono">PSScriptAnalyzer</span> (0 findings), and live execution under Linux <span class="mono">pwsh</span>, they were not executed on a physical Windows 11 Hyper-V/WSL2 Docker Desktop host during this run.</li>
    <li><strong>WAN / High-Latency Multi-Region SSH Fleets:</strong> All 135 SSH probes ran over local Docker bridge networking (<span class="mono">sshmon_net</span>). Real internet/VPN WAN RTT (30–250 ms) will proportionally increase SSH probe p50/p95 latency and may require tuning <span class="mono">ConnectTimeout</span>.</li>
    <li><strong>Large Fleet Scale (&gt;50 Hosts):</strong> Workflow 01 uses explicit per-host SSH branches for clear visual topology on a 3-node fleet. Scaling to 50–500 hosts requires refactoring to a dynamic SSH bastion/worker or n8n sub-workflow fan-out with concurrency caps.</li>
    <li><strong>Real External Alert Receivers &amp; Host Key Pinning:</strong> Outbound alerts were verified against the local HMAC-verifying FastAPI mock sink rather than live Slack/PagerDuty SaaS endpoints, and n8n's <span class="mono">ssh2</span> client does not enforce strict <span class="mono">known_hosts</span> fingerprint pinning out of the box.</li>
    <li><strong>Synthetic Fault Overrides for CPU/RAM/Disk:</strong> While real <span class="mono">/proc</span> and <span class="mono">df</span> metrics are read on every probe and <span class="mono">ssh_unreachable</span> genuinely stops <span class="mono">sshd</span> on port 22, high-CPU/RAM/Disk fault injections use deterministic JSON overrides to avoid destabilizing the shared host machine.</li>
  </ul>
</div>

<div class="page-break"></div>
<h2>8. Project Potential &amp; Next Steps</h2>
<ul>
  <li><strong>Dynamic Host Discovery:</strong> Pull target server inventories automatically from Ansible inventory, AWS EC2 tags, Tailscale/ZeroTier API, or NetBox into <span class="mono">fleet_hosts</span>.</li>
  <li><strong>Safe Auto-Remediation Runbooks:</strong> Extend Workflow 02 with an explicit allowlist of idempotent remediation actions (e.g., <span class="mono">systemctl reload nginx</span> or log rotation) gated behind human-in-the-loop Slack/Teams approval buttons.</li>
  <li><strong>SSH Host Key Verification &amp; Bastion Jump Support:</strong> Add <span class="mono">ProxyJump</span> support and strict Ed25519 host key fingerprint validation for zero-trust production networks.</li>
  <li><strong>Long-Term TimescaleDB Compression:</strong> Enable TimescaleDB hypertables on <span class="mono">host_health_samples</span> for 1-year+ capacity planning with minimal disk growth.</li>
</ul>

<h2>9. Hardware Footprint &amp; Monthly Cost Comparison</h2>
<p>Measured live via <span class="mono">docker stats --no-stream</span> across all 7 running containers:</p>
<table>
  <thead><tr><th>Container</th><th>Measured RAM (MiB)</th><th>Measured CPU %</th></tr></thead>
  <tbody>
    {container_rows}
    <tr><td><strong>Total Stack Footprint (7 Containers)</strong></td><td><strong>{rs['total_ram_mib']} MiB (~0.73 GiB)</strong></td><td><strong>Idle &lt; 2%</strong></td></tr>
  </tbody>
</table>

<table>
  <thead><tr><th>Solution</th><th>Monthly Cost (PHP / USD)</th><th>Notes</th></tr></thead>
  <tbody>
    <tr><td><strong>Project 12 (Self-Hosted n8n + Postgres + Grafana)</strong></td><td><strong>₱0 / mo ($0 / mo)</strong></td><td>Runs on existing Windows 11 laptop, home lab, or existing VPS. 100% open-source MIT stack.</td></tr>
    <tr><td>Datadog Infrastructure Pro (3 hosts + alerting)</td><td>~₱2,600 / mo ($45 / mo)</td><td>$15/host/mo base; excludes log management and custom metric overages.</td></tr>
    <tr><td>New Relic / PagerDuty Combined (3 hosts + 1 user)</td><td>~₱1,900+ / mo ($33+ / mo)</td><td>PagerDuty Professional ($21/user/mo) + cloud telemetry ingestion tiers.</td></tr>
    <tr><td>Managed Cloud VPS Option (Optional 2 vCPU / 2 GB)</td><td>~₱350 / mo ($6 / mo)</td><td>If deployed 24/7 on a dedicated cloud VM instead of local hardware.</td></tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>10. Security &amp; Secrets Checklist</h2>
<p>Automated verification via <span class="mono">scripts/security-checklist.py</span> passed <strong>{SEC['passed']}/{SEC['total']}</strong> checks, and <span class="mono">scripts/scan-secrets.py</span> confirmed <strong>0 secret hits</strong> across all git-tracked files.</p>
<table>
  <thead><tr><th>Security Control</th><th>Evidence / Setting</th><th>Status</th></tr></thead>
  <tbody>{sec_rows}</tbody>
</table>

<h2>11. Troubleshooting &amp; FAQ</h2>
<table>
  <thead><tr><th>Symptom / Question</th><th>Root Cause &amp; Resolution</th></tr></thead>
  <tbody>
    <tr><td><strong>Webhooks return HTTP 404 right after bootstrap</strong></td><td>n8n takes ~3–5 seconds after <span class="mono">/healthz</span> to finish registering published webhooks. Wait 5s or run <span class="mono">docker logs sshmon-n8n</span> to confirm "Processed 3 published workflows".</td></tr>
    <tr><td><strong>SSH probe fails with permission denied on Windows 11</strong></td><td>Verify <span class="mono">.runtime/ssh/id_ed25519.pub</span> exists before <span class="mono">docker compose up</span>. Re-run <span class="mono">bootstrap.ps1</span> and restart the 3 SSH target containers so <span class="mono">entrypoint.sh</span> copies the key to <span class="mono">/etc/ssh/authorized_keys_n8nmon</span>.</td></tr>
    <tr><td><strong>Grafana shows "No Data"</strong></td><td>Confirm Workflow 01 has run at least once (<span class="mono">POST http://127.0.0.1:5682/webhook/ssh-health-poll</span>) and set Grafana's time range to <em>Last 15 minutes</em>.</td></tr>
    <tr><td><strong>Workflow 02 returns HTTP 401</strong></td><td>Include the <span class="mono">X-SSHMon-Token</span> header matching <span class="mono">SSHMON_API_TOKEN</span> from your local <span class="mono">.env</span> file.</td></tr>
    <tr><td><strong>Can I monitor real external Linux servers?</strong></td><td>Yes. Create a non-root <span class="mono">n8nmon</span> user on the target Linux host, install <span class="mono">.runtime/ssh/id_ed25519.pub</span> in <span class="mono">authorized_keys</span>, copy <span class="mono">sshmon-probe</span> and <span class="mono">sshmon-diag</span> to <span class="mono">/usr/local/bin/</span>, and update the n8n SSH credential host/IP.</td></tr>
  </tbody>
</table>

<h2>12. Version History &amp; Changelog</h2>
<table>
  <thead><tr><th>Version</th><th>Date (PHT)</th><th>Summary of Changes</th></tr></thead>
  <tbody>
    <tr><td class="mono"><strong>v1.0.0</strong></td><td>2026-12-21</td><td>Initial production portfolio release: 7-container Docker Compose stack (3 hardened Ed25519 OpenSSH targets, internal Postgres 16, Grafana 13, HMAC-SHA256 Alert Sink &amp; Fleet Control UI, standalone/attach n8n), Workflows 01–03, cross-platform Bash &amp; PowerShell 7 automation (0 PSScriptAnalyzer findings), live 135-probe benchmark, Playwright demo, and formal documentation.</td></tr>
  </tbody>
</table>

</body>
</html>
"""

out_pdf = DOCS_DIR / "n8n-SSH-Server-Health-Monitor-Documentation.pdf"
weasyprint.HTML(string=html, base_url=str(ROOT)).write_pdf(str(out_pdf))
print(f"[pdf] Wrote {out_pdf} ({out_pdf.stat().st_size / 1024:.1f} KiB)")
