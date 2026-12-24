import hashlib
import hmac
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

app = FastAPI(title="n8n SSH Server Health Monitor — Alert Sink & Fleet Control", version="1.0.0")

PG_HOST = os.environ.get("POSTGRES_HOST", "sshmon-postgres")
PG_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
PG_DB = os.environ.get("POSTGRES_DB", "sshmon")
PG_USER = os.environ.get("POSTGRES_USER", "sshmon_admin")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "")
HMAC_SECRET = os.environ.get("SSHMON_HMAC_SECRET", "")
FAULT_DIR = Path(os.environ.get("FAULT_STATE_DIR", "/var/lib/sshmon-faults"))
FAULT_DIR.mkdir(parents=True, exist_ok=True)

VALID_HOSTS = {"ssh-web-01", "ssh-api-02", "ssh-db-03"}

_lock = threading.Lock()
_alerts: List[Dict[str, Any]] = []
_outage_mode = False
_hmac_rejected_count = 0


def get_conn():
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        connect_timeout=3,
    )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class FaultRequest(BaseModel):
    fault_type: str = "none"


class OutageRequest(BaseModel):
    enabled: bool


@app.get("/health")
def health():
    with _lock:
        outage = _outage_mode
    if outage:
        return JSONResponse(
            status_code=503,
            content={"status": "outage_simulated", "timestamp": utc_now_iso()},
        )
    return {
        "status": "ok",
        "service": "sshmon-mock-sink",
        "alerts_received": len(_alerts),
        "timestamp": utc_now_iso(),
    }


@app.post("/api/outage")
def set_outage(req: OutageRequest):
    global _outage_mode
    with _lock:
        _outage_mode = req.enabled
    return {"outage_mode": _outage_mode, "timestamp": utc_now_iso()}


@app.post("/alerts/webhook")
async def receive_alert(
    request: Request,
    x_sshmon_signature: Optional[str] = Header(default=None),
):
    global _hmac_rejected_count
    with _lock:
        if _outage_mode:
            return JSONResponse(status_code=503, content={"detail": "alert sink in simulated 503 outage"})

    raw_body = await request.body()
    expected_sig = "sha256=" + hmac.new(
        HMAC_SECRET.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()

    if not x_sshmon_signature or not hmac.compare_digest(x_sshmon_signature, expected_sig):
        with _lock:
            _hmac_rejected_count += 1
        raise HTTPException(status_code=401, detail="Invalid or missing X-SSHMon-Signature HMAC")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}") from exc

    with _lock:
        record = {
            "id": len(_alerts) + 1,
            "received_at": utc_now_iso(),
            "hmac_verified": True,
            "signature_prefix": x_sshmon_signature[:22] + "...",
            "event_type": payload.get("event_type", "alert"),
            "host_id": payload.get("host_id", "unknown"),
            "severity": payload.get("severity", "info"),
            "fault_class": payload.get("fault_class", "none"),
            "summary": payload.get("summary", ""),
            "incident_id": payload.get("incident_id"),
            "payload": payload,
        }
        _alerts.insert(0, record)
        if len(_alerts) > 250:
            _alerts.pop()

    return {"accepted": True, "hmac_verified": True, "alert_id": record["id"]}


@app.get("/api/alerts")
def list_alerts():
    with _lock:
        return {
            "total": len(_alerts),
            "hmac_rejected_count": _hmac_rejected_count,
            "alerts": list(_alerts),
        }


@app.delete("/api/alerts")
def clear_alerts():
    with _lock:
        _alerts.clear()
    return {"cleared": True}


def read_faults() -> Dict[str, Dict[str, Any]]:
    result: Dict[str, Dict[str, Any]] = {}
    for host in sorted(VALID_HOSTS):
        fp = FAULT_DIR / f"{host}.json"
        if fp.exists():
            try:
                result[host] = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                result[host] = {"fault_type": "none"}
        else:
            result[host] = {"fault_type": "none"}
    return result


@app.post("/api/faults/clear-all")
def clear_all_faults():
    for host in VALID_HOSTS:
        fp = FAULT_DIR / f"{host}.json"
        if fp.exists():
            fp.unlink()
    return {"cleared": True, "faults": read_faults()}


@app.post("/api/faults/{host_id}")
def set_fault(host_id: str, req: FaultRequest):
    if host_id not in VALID_HOSTS:
        raise HTTPException(status_code=404, detail=f"Unknown host: {host_id}")

    fp = FAULT_DIR / f"{host_id}.json"
    ft = req.fault_type.strip().lower()

    if ft in ("none", "clear", "healthy"):
        if fp.exists():
            fp.unlink()
        return {"host_id": host_id, "fault_type": "none", "active": False}

    presets: Dict[str, Dict[str, Any]] = {
        "high_cpu": {"fault_type": "high_cpu", "cpu_pct": 94.6},
        "high_ram": {"fault_type": "high_ram", "ram_pct": 92.4},
        "high_disk": {"fault_type": "high_disk", "disk_pct": 91.8},
        "service_down": {"fault_type": "service_down", "service_down": True},
        "ssh_unreachable": {"fault_type": "ssh_unreachable", "ssh_unreachable": True},
    }
    if ft not in presets:
        raise HTTPException(status_code=400, detail=f"Unsupported fault_type: {ft}")

    data = dict(presets[ft])
    data["updated_at"] = utc_now_iso()
    fp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"host_id": host_id, "fault_type": ft, "active": True, "config": data}


@app.get("/api/state")
def get_state():
    faults = read_faults()
    with _lock:
        alerts = list(_alerts[:30])
        outage = _outage_mode
        rejected = _hmac_rejected_count

    hosts: List[Dict[str, Any]] = []
    incidents: List[Dict[str, Any]] = []
    diagnostics: List[Dict[str, Any]] = []
    watchdog: List[Dict[str, Any]] = []
    stats: Dict[str, Any] = {}

    try:
        with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                  h.host_id, h.display_name, h.role, h.ssh_host, h.ssh_port, h.service_name,
                  s.collected_at, s.ssh_ok, s.ssh_latency_ms, s.cpu_pct, s.ram_pct, s.disk_pct,
                  s.load_1m, s.uptime_sec, s.service_status, s.overall_status, s.fault_class, s.error_message,
                  COALESCE(f.consecutive_breaches, 0) AS consecutive_breaches
                FROM fleet_hosts h
                LEFT JOIN LATERAL (
                  SELECT * FROM host_health_samples s2
                  WHERE s2.host_id = h.host_id
                  ORDER BY s2.collected_at DESC
                  LIMIT 1
                ) s ON TRUE
                LEFT JOIN host_flap_state f ON f.host_id = h.host_id
                ORDER BY h.host_id;
                """
            )
            hosts = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT id, host_id, severity, fault_class, summary, status,
                       opened_at, acknowledged_at, resolved_at, operator_note
                FROM host_incidents
                ORDER BY opened_at DESC
                LIMIT 20;
                """
            )
            incidents = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT id, incident_id, host_id, captured_at, requested_by, ssh_latency_ms,
                       disk_summary, memory_summary, uptime_summary, service_status,
                       top_cpu_json, top_mem_json
                FROM diagnostic_bundles
                ORDER BY captured_at DESC
                LIMIT 10;
                """
            )
            diagnostics = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT id, checked_at, collector_fresh, latest_sample_age_sec,
                       sink_healthy, sink_http_status, hosts_reachable, hosts_total, status, details
                FROM watchdog_runs
                ORDER BY checked_at DESC
                LIMIT 8;
                """
            )
            watchdog = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT
                  COUNT(*) AS total_samples,
                  COUNT(*) FILTER (WHERE ssh_ok) AS ok_samples,
                  ROUND(AVG(ssh_latency_ms)::numeric, 1) AS avg_ssh_ms,
                  (SELECT COUNT(*) FROM host_incidents WHERE status IN ('open', 'acknowledged')) AS active_incidents
                FROM host_health_samples;
                """
            )
            stats = dict(cur.fetchone() or {})
    except Exception as exc:
        stats = {"db_error": str(exc)}

    def serialize(obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, bool):
            return obj
        if hasattr(obj, "__float__"):
            return float(obj)
        return obj

    def clean_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [{k: serialize(v) for k, v in r.items()} for r in rows]

    return {
        "timestamp": utc_now_iso(),
        "outage_mode": outage,
        "hmac_rejected_count": rejected,
        "faults": faults,
        "stats": {k: serialize(v) for k, v in stats.items()},
        "hosts": clean_rows(hosts),
        "incidents": clean_rows(incidents),
        "diagnostics": clean_rows(diagnostics),
        "watchdog": clean_rows(watchdog),
        "alerts": alerts,
    }


UI_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>n8n SSH Server Health Monitor — Fleet Control &amp; Alert Sink</title>
<style>
  :root {
    --bg: #f6f7f9; --card: #ffffff; --border: #dde2e8; --text: #111827; --muted: #5b6472;
    --ok-bg: #e7f6ec; --ok-fg: #146c37; --warn-bg: #fef3c7; --warn-fg: #92400e;
    --crit-bg: #fee2e2; --crit-fg: #991b1b; --ink: #1f2937;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); font-size: 13px; }
  header { background: #111827; color: #fff; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }
  header h1 { margin: 0; font-size: 16px; font-weight: 600; letter-spacing: .2px; }
  header .meta { font-size: 12px; color: #cbd5e1; display: flex; gap: 14px; align-items: center; }
  main { max-width: 1240px; margin: 18px auto; padding: 0 20px 30px; display: grid; gap: 16px; }
  .kpi-row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
  .kpi { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; }
  .kpi .label { font-size: 11px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); }
  .kpi .val { font-size: 22px; font-weight: 700; margin-top: 4px; color: var(--ink); }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
  .card-head { padding: 11px 16px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; background: #fafbfc; }
  .card-head h2 { margin: 0; font-size: 14px; font-weight: 600; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 9px 12px; border-bottom: 1px solid #eef1f5; text-align: left; vertical-align: middle; }
  th { font-size: 11px; text-transform: uppercase; color: var(--muted); font-weight: 600; background: #fafbfc; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }
  .ok { background: var(--ok-bg); color: var(--ok-fg); }
  .warning { background: var(--warn-bg); color: var(--warn-fg); }
  .critical { background: var(--crit-bg); color: var(--crit-fg); }
  .neutral { background: #e5e7eb; color: #374151; }
  .btn { border: 1px solid #cbd5e1; background: #fff; color: #111827; padding: 4px 9px; border-radius: 5px; font-size: 11px; font-weight: 600; cursor: pointer; }
  .btn:hover { background: #f1f5f9; }
  .btn-danger { border-color: #fca5a5; color: #991b1b; }
  .btn-dark { background: #111827; color: #fff; border-color: #111827; }
  .btn-row { display: flex; flex-wrap: wrap; gap: 5px; }
  .two-col { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; }
  .scroll { max-height: 280px; overflow-y: auto; }
  .empty { padding: 18px; color: var(--muted); text-align: center; }
</style>
</head>
<body>
<header>
  <h1>n8n SSH Server Health Monitor — Fleet Control &amp; HMAC Alert Sink</h1>
  <div class="meta">
    <span>Ed25519 Key-Only OpenSSH Fleet</span>
    <span id="sink-badge" class="badge ok">Sink: 200 OK</span>
    <button class="btn" onclick="toggleOutage()">Toggle 503 Outage</button>
    <button class="btn" onclick="clearAllFaults()">Clear All Faults</button>
  </div>
</header>
<main>
  <section class="kpi-row">
    <div class="kpi"><div class="label">SSH Hosts Monitored</div><div class="val" id="kpi-hosts">3</div></div>
    <div class="kpi"><div class="label">Total Health Probes</div><div class="val" id="kpi-samples">0</div></div>
    <div class="kpi"><div class="label">Avg SSH Latency</div><div class="val" id="kpi-lat">-</div></div>
    <div class="kpi"><div class="label">Active Incidents</div><div class="val" id="kpi-inc">0</div></div>
    <div class="kpi"><div class="label">HMAC-Verified Alerts</div><div class="val" id="kpi-alerts">0</div></div>
  </section>
  <section class="card">
    <div class="card-head">
      <h2>Linux SSH Fleet Status &amp; Deterministic Fault Injection</h2>
      <span class="mono" id="last-sync">syncing...</span>
    </div>
    <table>
      <thead><tr><th>Host</th><th>Role</th><th>SSH</th><th>CPU %</th><th>RAM %</th><th>Disk %</th><th>Service</th><th>Flap</th><th>Status</th><th>Fault Injection Controls</th></tr></thead>
      <tbody id="fleet-body"></tbody>
    </table>
  </section>
  <div class="two-col">
    <section class="card">
      <div class="card-head"><h2>HMAC-SHA256 Verified Alert Inbox</h2><span class="mono" id="hmac-meta">Rejected: 0</span></div>
      <div class="scroll"><table><thead><tr><th>#</th><th>Host</th><th>Event</th><th>Severity</th><th>Summary</th><th>HMAC</th></tr></thead><tbody id="alerts-body"></tbody></table></div>
    </section>
    <section class="card">
      <div class="card-head"><h2>SSH Diagnostic Bundles (Workflow 02)</h2><span class="mono">Read-Only SSH Snapshots</span></div>
      <div class="scroll"><table><thead><tr><th>Host</th><th>Latency</th><th>Service</th><th>Memory / Disk</th></tr></thead><tbody id="diag-body"></tbody></table></div>
    </section>
  </div>
  <section class="card">
    <div class="card-head"><h2>Recent Incidents &amp; Flap-Guarded Lifecycle</h2><span class="mono">2-Consecutive-Breach Guard • 300s Cooldown</span></div>
    <div class="scroll"><table><thead><tr><th>ID</th><th>Host</th><th>Severity</th><th>Fault Class</th><th>Status</th><th>Summary</th><th>Opened</th></tr></thead><tbody id="inc-body"></tbody></table></div>
  </section>
</main>
<script>
let currentOutage = false;
function badge(val) {
  var v = String(val || "ok").toLowerCase();
  var cls = "neutral";
  if (v === "ok" || v === "up" || v === "resolved") cls = "ok";
  else if (v === "warning" || v === "acknowledged") cls = "warning";
  else if (v === "critical" || v === "down" || v === "open") cls = "critical";
  return '<span class="badge ' + cls + '">' + val + '</span>';
}
async function injectFault(host, faultType) {
  await fetch("/api/faults/" + host, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({fault_type:faultType})});
  refresh();
}
async function clearAllFaults() { await fetch("/api/faults/clear-all", {method:"POST"}); refresh(); }
async function toggleOutage() { await fetch("/api/outage", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({enabled:!currentOutage})}); refresh(); }
document.addEventListener("click", function(ev) {
  var btn = ev.target.closest("button[data-host]");
  if (btn) injectFault(btn.getAttribute("data-host"), btn.getAttribute("data-fault"));
});
function fbtn(host, ft, label, af, danger) {
  var cls = "btn" + (danger ? " btn-danger" : "") + (af === ft ? " btn-dark" : "");
  return '<button class="' + cls + '" data-host="' + host + '" data-fault="' + ft + '">' + label + '</button>';
}
async function refresh() {
  var res = await fetch("/api/state");
  var d = await res.json();
  currentOutage = d.outage_mode;
  var sb = document.getElementById("sink-badge");
  sb.className = "badge " + (currentOutage ? "critical" : "ok");
  sb.textContent = currentOutage ? "Sink: 503 OUTAGE" : "Sink: 200 OK";
  document.getElementById("last-sync").textContent = "Updated " + new Date(d.timestamp).toLocaleTimeString();
  document.getElementById("kpi-hosts").textContent = d.hosts.length;
  document.getElementById("kpi-samples").textContent = d.stats.total_samples || 0;
  document.getElementById("kpi-lat").textContent = d.stats.avg_ssh_ms ? (d.stats.avg_ssh_ms + " ms") : "-";
  document.getElementById("kpi-inc").textContent = d.stats.active_incidents || 0;
  document.getElementById("kpi-alerts").textContent = d.alerts.length;
  document.getElementById("hmac-meta").textContent = "Rejected Invalid HMAC: " + d.hmac_rejected_count;
  document.getElementById("fleet-body").innerHTML = d.hosts.map(function(h) {
    var af = (d.faults[h.host_id] || {}).fault_type || "none";
    var sshB = h.ssh_ok === true ? badge("UP") : (h.ssh_ok === false ? badge("DOWN") : badge("PENDING"));
    return "<tr>" +
      '<td><strong>' + h.host_id + '</strong><div class="mono" style="color:#6b7280">' + h.display_name + '</div></td>' +
      '<td>' + h.role + '</td>' +
      '<td>' + sshB + '</td>' +
      '<td class="mono">' + (h.cpu_pct != null ? Number(h.cpu_pct).toFixed(1) + "%" : "-") + '</td>' +
      '<td class="mono">' + (h.ram_pct != null ? Number(h.ram_pct).toFixed(1) + "%" : "-") + '</td>' +
      '<td class="mono">' + (h.disk_pct != null ? Number(h.disk_pct).toFixed(1) + "%" : "-") + '</td>' +
      '<td>' + h.service_name + ' ' + badge(h.service_status || "unknown") + '</td>' +
      '<td class="mono">' + (h.consecutive_breaches || 0) + '/2</td>' +
      '<td>' + badge(h.overall_status || "ok") + '</td>' +
      '<td><div class="btn-row">' +
        fbtn(h.host_id, "high_cpu", "CPU", af, false) +
        fbtn(h.host_id, "high_ram", "RAM", af, false) +
        fbtn(h.host_id, "high_disk", "Disk", af, false) +
        fbtn(h.host_id, "service_down", "Svc Down", af, false) +
        fbtn(h.host_id, "ssh_unreachable", "SSH Cut", af, true) +
        fbtn(h.host_id, "none", "Clear", "", false) +
      '</div></td></tr>';
  }).join("");
  document.getElementById("alerts-body").innerHTML = d.alerts.length ? d.alerts.map(function(a) {
    return '<tr><td class="mono">#' + a.id + '</td><td class="mono">' + a.host_id + '</td><td>' + a.event_type + '</td><td>' + badge(a.severity) + '</td><td>' + a.summary + '</td><td><span class="badge ok">SHA256 OK</span></td></tr>';
  }).join("") : '<tr><td colspan="6" class="empty">No alerts received yet</td></tr>';
  document.getElementById("diag-body").innerHTML = d.diagnostics.length ? d.diagnostics.map(function(x) {
    return '<tr><td class="mono"><strong>' + x.host_id + '</strong></td><td class="mono">' + x.ssh_latency_ms + ' ms</td><td>' + badge(x.service_status || "unknown") + '</td><td class="mono">' + (x.memory_summary || "-") + '<br/>' + (x.disk_summary || "") + '</td></tr>';
  }).join("") : '<tr><td colspan="4" class="empty">No diagnostic bundles captured yet</td></tr>';
  document.getElementById("inc-body").innerHTML = d.incidents.length ? d.incidents.map(function(i) {
    return '<tr><td class="mono">#' + i.id + '</td><td class="mono">' + i.host_id + '</td><td>' + badge(i.severity) + '</td><td class="mono">' + i.fault_class + '</td><td>' + badge(i.status) + '</td><td>' + i.summary + '</td><td class="mono">' + (i.opened_at ? new Date(i.opened_at).toLocaleTimeString() : "-") + '</td></tr>';
  }).join("") : '<tr><td colspan="7" class="empty">No incidents recorded yet</td></tr>';
}
refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(content=UI_HTML)
