#!/usr/bin/env python3
"""Generates clean monochrome vector SVG architecture & n8n workflow diagrams for Project 12."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIAG_DIR = ROOT / "docs" / "diagrams"
DIAG_DIR.mkdir(parents=True, exist_ok=True)

WORKFLOW_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 540" width="1100" height="540" font-family="DejaVu Sans, Arial, sans-serif">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#111827"/>
    </marker>
    <style>
      .title { font-size: 16px; font-weight: 700; fill: #111827; }
      .sub { font-size: 11px; fill: #4b5563; }
      .lane-title { font-size: 12px; font-weight: 700; fill: #111827; }
      .box { fill: #ffffff; stroke: #111827; stroke-width: 1.5; rx: 6; }
      .box-dark { fill: #111827; stroke: #111827; stroke-width: 1.5; rx: 6; }
      .box-gray { fill: #f3f4f6; stroke: #374151; stroke-width: 1.3; rx: 6; }
      .lane { fill: #fafafa; stroke: #d1d5db; stroke-width: 1.2; stroke-dasharray: 5 3; rx: 8; }
      .txt { font-size: 11px; font-weight: 600; fill: #111827; text-anchor: middle; }
      .txt-sm { font-size: 9.5px; fill: #4b5563; text-anchor: middle; }
      .txt-w { font-size: 11px; font-weight: 600; fill: #ffffff; text-anchor: middle; }
      .txt-wsm { font-size: 9.5px; fill: #d1d5db; text-anchor: middle; }
      .edge { stroke: #111827; stroke-width: 1.4; fill: none; marker-end: url(#arrow); }
    </style>
  </defs>

  <rect x="0" y="0" width="1100" height="540" fill="#ffffff"/>
  <text x="24" y="28" class="title">n8n Server Health Monitor over SSH — End-to-End Workflow Topology (v1.0.0)</text>
  <text x="24" y="45" class="sub">3 Active n8n Workflows • Ephemeral Ed25519 Key-Only SSH • 2-Breach Flap Guard • HMAC-SHA256 Alert Sink • Postgres 16 + Grafana</text>

  <!-- Lane 1: Workflow 01 -->
  <rect x="20" y="60" width="1060" height="190" class="lane"/>
  <text x="34" y="80" class="lane-title">Workflow 01: SSH Fleet Health Collector &amp; Flap-Guarded Alerting (Schedule 1m + POST /webhook/ssh-health-poll)</text>

  <rect x="34" y="118" width="118" height="52" class="box-dark"/>
  <text x="93" y="140" class="txt-w">Trigger + Init</text>
  <text x="93" y="156" class="txt-wsm">1m Cron / Webhook</text>

  <rect x="184" y="92" width="136" height="36" class="box"/>
  <text x="252" y="109" class="txt">SSH: ssh-web-01</text>
  <text x="252" y="122" class="txt-sm">Ed25519 • nginx</text>

  <rect x="184" y="136" width="136" height="36" class="box"/>
  <text x="252" y="153" class="txt">SSH: ssh-api-02</text>
  <text x="252" y="166" class="txt-sm">Ed25519 • api-worker</text>

  <rect x="184" y="180" width="136" height="36" class="box"/>
  <text x="252" y="197" class="txt">SSH: ssh-db-03</text>
  <text x="252" y="210" class="txt-sm">Ed25519 • pg-exporter</text>

  <rect x="354" y="118" width="112" height="52" class="box-gray"/>
  <text x="410" y="140" class="txt">Merge + Eval</text>
  <text x="410" y="156" class="txt-sm">5 Fault Classes</text>

  <rect x="498" y="118" width="150" height="52" class="box"/>
  <text x="573" y="140" class="txt">Postgres 16 CTE</text>
  <text x="573" y="156" class="txt-sm">Sample + 2-Breach Flap</text>

  <rect x="680" y="118" width="130" height="52" class="box-gray"/>
  <text x="745" y="140" class="txt">HMAC-SHA256</text>
  <text x="745" y="156" class="txt-sm">300s Cooldown Gate</text>

  <rect x="842" y="96" width="112" height="44" class="box-dark"/>
  <text x="898" y="115" class="txt-w">Alert Sink</text>
  <text x="898" y="130" class="txt-wsm">POST :8102</text>

  <rect x="842" y="152" width="112" height="44" class="box"/>
  <text x="898" y="171" class="txt">Webhook Resp</text>
  <text x="898" y="186" class="txt-sm">JSON Summary</text>

  <rect x="976" y="118" width="90" height="52" class="box-gray"/>
  <text x="1021" y="140" class="txt">Grafana</text>
  <text x="1021" y="156" class="txt-sm">:3004 SQL</text>

  <path d="M 152 144 L 184 110" class="edge"/>
  <path d="M 152 144 L 184 154" class="edge"/>
  <path d="M 152 144 L 184 198" class="edge"/>
  <path d="M 320 110 L 354 138" class="edge"/>
  <path d="M 320 154 L 354 144" class="edge"/>
  <path d="M 320 198 L 354 150" class="edge"/>
  <path d="M 466 144 L 498 144" class="edge"/>
  <path d="M 648 144 L 680 144" class="edge"/>
  <path d="M 810 136 L 842 118" class="edge"/>
  <path d="M 810 152 L 842 174" class="edge"/>
  <path d="M 648 168 L 648 232 L 1021 232 L 1021 170" class="edge"/>

  <!-- Lane 2: Workflow 02 -->
  <rect x="20" y="264" width="1060" height="128" class="lane"/>
  <text x="34" y="284" class="lane-title">Workflow 02: SSH Incident Diagnostics &amp; Operator Ack/Resolve (POST /webhook/ssh-incident-action)</text>

  <rect x="34" y="308" width="128" height="50" class="box-dark"/>
  <text x="98" y="330" class="txt-w">Token Auth</text>
  <text x="98" y="345" class="txt-wsm">X-SSHMon-Token</text>

  <rect x="196" y="308" width="126" height="50" class="box-gray"/>
  <text x="259" y="330" class="txt">Action Switch</text>
  <text x="259" y="345" class="txt-sm">diagnose | ack | 401</text>

  <rect x="358" y="296" width="180" height="36" class="box"/>
  <text x="448" y="313" class="txt">SSH: /usr/local/bin/sshmon-diag</text>
  <text x="448" y="326" class="txt-sm">Top 5 CPU/RAM, df -h, free -m</text>

  <rect x="358" y="342" width="180" height="36" class="box"/>
  <text x="448" y="359" class="txt">Update host_incidents</text>
  <text x="448" y="372" class="txt-sm">ack / resolve + operator_note</text>

  <rect x="576" y="296" width="176" height="36" class="box-gray"/>
  <text x="664" y="313" class="txt">Insert diagnostic_bundles</text>
  <text x="664" y="326" class="txt-sm">Sanitized JSONB Snapshot</text>

  <rect x="576" y="342" width="176" height="36" class="box-gray"/>
  <text x="664" y="359" class="txt">Sign &amp; Notify Alert Sink</text>
  <text x="664" y="372" class="txt-sm">HMAC-SHA256 Update</text>

  <rect x="790" y="308" width="136" height="50" class="box"/>
  <text x="858" y="330" class="txt">Respond 200 / 401</text>
  <text x="858" y="345" class="txt-sm">Bundle or Ack JSON</text>

  <path d="M 162 333 L 196 333" class="edge"/>
  <path d="M 322 324 L 358 314" class="edge"/>
  <path d="M 322 342 L 358 360" class="edge"/>
  <path d="M 538 314 L 576 314" class="edge"/>
  <path d="M 538 360 L 576 360" class="edge"/>
  <path d="M 752 314 L 790 326" class="edge"/>
  <path d="M 752 360 L 790 342" class="edge"/>

  <!-- Lane 3: Workflow 03 -->
  <rect x="20" y="406" width="1060" height="114" class="lane"/>
  <text x="34" y="426" class="lane-title">Workflow 03: Watchdog &amp; Retention Hygiene (Schedule 5m + POST /webhook/ssh-watchdog)</text>

  <rect x="34" y="446" width="144" height="48" class="box-dark"/>
  <text x="106" y="467" class="txt-w">5m Cron / Webhook</text>
  <text x="106" y="482" class="txt-wsm">Self-Monitoring</text>

  <rect x="216" y="446" width="196" height="48" class="box"/>
  <text x="314" y="467" class="txt">Heartbeat &amp; 30d Retention</text>
  <text x="314" y="482" class="txt-sm">Latest sample age + purge SQL</text>

  <rect x="450" y="446" width="184" height="48" class="box"/>
  <text x="542" y="467" class="txt">Probe Sink GET /health</text>
  <text x="542" y="482" class="txt-sm">Detects HTTP 503 Outage</text>

  <rect x="672" y="446" width="166" height="48" class="box-gray"/>
  <text x="755" y="467" class="txt">Log watchdog_runs</text>
  <text x="755" y="482" class="txt-sm">ok / degraded / critical</text>

  <rect x="876" y="446" width="150" height="48" class="box"/>
  <text x="951" y="467" class="txt">Respond Status</text>
  <text x="951" y="482" class="txt-sm">JSON Telemetry</text>

  <path d="M 178 470 L 216 470" class="edge"/>
  <path d="M 412 470 L 450 470" class="edge"/>
  <path d="M 634 470 L 672 470" class="edge"/>
  <path d="M 838 470 L 876 470" class="edge"/>
</svg>
"""

(DIAG_DIR / "n8n-ssh-workflow.svg").write_text(WORKFLOW_SVG.strip() + "\n", encoding="utf-8")
print("[diagrams] Wrote docs/diagrams/n8n-ssh-workflow.svg")
