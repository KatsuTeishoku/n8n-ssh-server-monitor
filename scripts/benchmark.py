#!/usr/bin/env python3
"""
Project 12: n8n Server Health Monitor over SSH — Live Quantified Benchmark Suite.
"""
import json
import os
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = ROOT / "benchmarks"
BENCH_DIR.mkdir(parents=True, exist_ok=True)


def load_env():
    env = dict(os.environ)
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


ENV = load_env()
N8N_BASE = f"http://127.0.0.1:{ENV.get('N8N_HOST_PORT', '5682')}"
SINK_BASE = f"http://127.0.0.1:{ENV.get('MOCK_SINK_HOST_PORT', '8102')}"
API_TOKEN = ENV.get("SSHMON_API_TOKEN", "")
PG_DB = ENV.get("POSTGRES_DB", "sshmon")
PG_USER = ENV.get("POSTGRES_USER", "sshmon_admin")
DK = ["docker"] if subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0 else ["sudo", "docker"]


def http_json(method, url, body=None, headers=None, timeout=20):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            dt_ms = (time.perf_counter() - t0) * 1000.0
            return resp.status, (json.loads(raw) if raw else {}), dt_ms
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw}
        return e.code, parsed, dt_ms


def pct(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return round(s[f] + (s[c] - s[f]) * (k - f), 2)


def psql_exec(sql):
    cmd = DK + ["exec", "sshmon-postgres", "psql", "-U", PG_USER, "-d", PG_DB, "-tAc", sql]
    return subprocess.check_output(cmd, text=True).strip()


def reset_clean_state():
    http_json("POST", f"{SINK_BASE}/api/faults/clear-all")
    http_json("POST", f"{SINK_BASE}/api/outage", {"enabled": False})
    http_json("DELETE", f"{SINK_BASE}/api/alerts")
    psql_exec("UPDATE host_flap_state SET consecutive_breaches = 0, last_fault_class = 'none', last_status = 'ok', last_alert_at = NULL;")
    psql_exec("UPDATE host_incidents SET status = 'resolved', resolved_at = NOW() WHERE status IN ('open', 'acknowledged');")
    time.sleep(1.0)


def main():
    started_at = datetime.now(timezone.utc).isoformat()
    print("[bench] Resetting fleet & alert state...")
    reset_clean_state()

    print("[bench] 1/6 Running 45-cycle SSH fleet poll benchmark (135 real SSH probes)...")
    cycles = 45
    cycle_latencies = []
    ssh_latencies = []
    pg_insert_latencies = []
    total_probes = 0
    ok_probes = 0

    t_bench_start = time.perf_counter()
    for i in range(cycles):
        status, data, dt_ms = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
        assert status == 200, f"Poll {i} failed: HTTP {status} {data}"
        cycle_latencies.append(dt_ms)
        for h in data.get("hosts", []):
            total_probes += 1
            if h.get("ssh_ok"):
                ok_probes += 1
            ssh_latencies.append(float(h.get("ssh_latency_ms", 0)))
    bench_elapsed_s = time.perf_counter() - t_bench_start

    for _ in range(40):
        t0 = time.perf_counter()
        psql_exec("BEGIN; INSERT INTO host_health_samples (poll_cycle_id, host_id, ssh_ok, ssh_latency_ms, cpu_pct, ram_pct, disk_pct, service_name, service_status, overall_status, fault_class) VALUES ('bench-pg', 'ssh-web-01', true, 12.5, 10.0, 20.0, 30.0, 'nginx', 'up', 'ok', 'none'); ROLLBACK;")
        pg_insert_latencies.append((time.perf_counter() - t0) * 1000.0)

    poll_bench = {
        "cycles": cycles,
        "hosts_per_cycle": 3,
        "total_ssh_probes": total_probes,
        "successful_ssh_probes": ok_probes,
        "capture_rate_pct": round(100.0 * ok_probes / max(1, total_probes), 2),
        "elapsed_seconds": round(bench_elapsed_s, 2),
        "throughput_probes_per_sec": round(total_probes / max(0.001, bench_elapsed_s), 2),
        "ssh_probe_latency_ms": {
            "min": round(min(ssh_latencies), 2),
            "p50": pct(ssh_latencies, 50),
            "p95": pct(ssh_latencies, 95),
            "max": round(max(ssh_latencies), 2),
            "mean": round(statistics.mean(ssh_latencies), 2),
        },
        "poll_cycle_latency_ms": {
            "min": round(min(cycle_latencies), 2),
            "p50": pct(cycle_latencies, 50),
            "p95": pct(cycle_latencies, 95),
            "max": round(max(cycle_latencies), 2),
            "mean": round(statistics.mean(cycle_latencies), 2),
        },
        "postgres_insert_latency_ms": {
            "p50": pct(pg_insert_latencies, 50),
            "p95": pct(pg_insert_latencies, 95),
            "mean": round(statistics.mean(pg_insert_latencies), 2),
        },
    }
    print(f"  -> {ok_probes}/{total_probes} probes ({poll_bench['capture_rate_pct']}%), {poll_bench['throughput_probes_per_sec']} probes/s, SSH p50={poll_bench['ssh_probe_latency_ms']['p50']}ms p95={poll_bench['ssh_probe_latency_ms']['p95']}ms")

    print("[bench] 2/6 Running 5-class fault-injection detection accuracy matrix...")
    reset_clean_state()
    scenarios = [
        ("ssh-web-01", "high_cpu", "high_cpu", "critical"),
        ("ssh-api-02", "high_ram", "high_ram", "critical"),
        ("ssh-db-03",  "high_disk", "high_disk", "critical"),
        ("ssh-web-01", "service_down", "service_down", "critical"),
        ("ssh-db-03",  "ssh_unreachable", "ssh_unreachable", "critical"),
        ("ssh-api-02", "none", "none", "ok"),
    ]
    tp = tn = fp = fn = 0
    scenario_results = []
    for host, fault_in, expected_class, expected_status in scenarios:
        http_json("POST", f"{SINK_BASE}/api/faults/clear-all")
        if fault_in != "none":
            http_json("POST", f"{SINK_BASE}/api/faults/{host}", {"fault_type": fault_in})
        time.sleep(1.5 if fault_in == "ssh_unreachable" else 0.3)

        status, data, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
        assert status == 200
        hmap = {h["host_id"]: h for h in data.get("hosts", [])}
        observed = hmap[host]
        matched = (observed["fault_class"] == expected_class and observed["overall_status"] == expected_status)
        if expected_class != "none":
            if matched:
                tp += 1
            else:
                fn += 1
        else:
            if matched:
                tn += 1
            else:
                fp += 1
        for peer_id, peer in hmap.items():
            if peer_id == host:
                continue
            if peer["fault_class"] == "none" and peer["overall_status"] == "ok":
                tn += 1
            else:
                fp += 1
        scenario_results.append({
            "host_id": host,
            "injected_fault": fault_in,
            "expected_class": expected_class,
            "observed_class": observed["fault_class"],
            "observed_status": observed["overall_status"],
            "matched": matched,
        })
        http_json("POST", f"{SINK_BASE}/api/faults/clear-all")
        time.sleep(1.5 if fault_in == "ssh_unreachable" else 0.2)

    precision = round(100.0 * tp / max(1, tp + fp), 2)
    recall = round(100.0 * tp / max(1, tp + fn), 2)
    accuracy = round(100.0 * (tp + tn) / max(1, tp + tn + fp + fn), 2)
    fault_matrix = {
        "total_host_evaluations": tp + tn + fp + fn,
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "precision_pct": precision,
        "recall_pct": recall,
        "accuracy_pct": accuracy,
        "scenarios": scenario_results,
    }
    print(f"  -> Accuracy={accuracy}%, Precision={precision}%, Recall={recall}% (TP={tp} TN={tn} FP={fp} FN={fn})")

    print("[bench] 3/6 Testing 2-consecutive-breach flap guard, cooldown dedupe, and recovery...")
    reset_clean_state()
    http_json("POST", f"{SINK_BASE}/api/faults/ssh-web-01", {"fault_type": "high_cpu"})
    _, p1, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    w1_action = {h["host_id"]: h["alert_action"] for h in p1["hosts"]}["ssh-web-01"]
    http_json("POST", f"{SINK_BASE}/api/faults/ssh-web-01", {"fault_type": "none"})
    http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, alerts_after_transient, _ = http_json("GET", f"{SINK_BASE}/api/alerts")
    transient_alerts = alerts_after_transient["total"]

    http_json("POST", f"{SINK_BASE}/api/faults/ssh-web-01", {"fault_type": "high_cpu"})
    _, s1, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, s2, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, s3, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, s4, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, alerts_after_sustained, _ = http_json("GET", f"{SINK_BASE}/api/alerts")
    sustained_alerts = alerts_after_sustained["total"]

    http_json("POST", f"{SINK_BASE}/api/faults/ssh-web-01", {"fault_type": "none"})
    _, rec, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, alerts_after_recovery, _ = http_json("GET", f"{SINK_BASE}/api/alerts")
    recovery_events = [a for a in alerts_after_recovery["alerts"] if a.get("event_type") == "recovery"]

    flap_test = {
        "transient_spike_action": w1_action,
        "transient_spike_alerts_sent": transient_alerts,
        "false_positive_suppression_pct": 100.0 if transient_alerts == 0 else 0.0,
        "sustained_poll1_action": {h["host_id"]: h["alert_action"] for h in s1["hosts"]}["ssh-web-01"],
        "sustained_poll2_action": {h["host_id"]: h["alert_action"] for h in s2["hosts"]}["ssh-web-01"],
        "sustained_poll3_action": {h["host_id"]: h["alert_action"] for h in s3["hosts"]}["ssh-web-01"],
        "sustained_poll4_action": {h["host_id"]: h["alert_action"] for h in s4["hosts"]}["ssh-web-01"],
        "sustained_alerts_sent": sustained_alerts,
        "duplicate_alerts_during_cooldown": max(0, sustained_alerts - 1),
        "recovery_action": {h["host_id"]: h["alert_action"] for h in rec["hosts"]}["ssh-web-01"],
        "recovery_notifications_sent": len(recovery_events),
        "all_alerts_hmac_verified": all(a.get("hmac_verified") for a in alerts_after_recovery["alerts"]),
    }
    print(f"  -> Transient alerts={transient_alerts}, Sustained alerts={sustained_alerts} (dupes={flap_test['duplicate_alerts_during_cooldown']}), Recovery={len(recovery_events)}")

    print("[bench] 4/6 Verifying auth, HMAC rejection, and SSH password-auth denial...")
    c_no_tok, _, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-incident-action", {"action": "diagnose", "host_id": "ssh-web-01"})
    c_bad_tok, _, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-incident-action", {"action": "diagnose", "host_id": "ssh-web-01"}, headers={"X-SSHMon-Token": "wrong-token"})
    c_bad_hmac, _, _ = http_json("POST", f"{SINK_BASE}/alerts/webhook", {"host_id": "ssh-web-01"}, headers={"X-SSHMon-Signature": "sha256=deadbeef"})

    ssh_pw_proc = subprocess.run(
        DK + ["exec", "ssh-api-02", "ssh", "-o", "BatchMode=yes", "-o", "PreferredAuthentications=password", "-o", "PubkeyAuthentication=no", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=3", "n8nmon@ssh-web-01", "id"],
        capture_output=True, text=True
    )
    ssh_password_rejected = (ssh_pw_proc.returncode != 0)

    security_tests = {
        "wf02_missing_token_http": c_no_tok,
        "wf02_invalid_token_http": c_bad_tok,
        "sink_invalid_hmac_http": c_bad_hmac,
        "ssh_password_auth_rejected": ssh_password_rejected,
        "ssh_password_stderr": ssh_pw_proc.stderr.strip()[:200],
    }

    print("[bench] 5/6 Running Workflow 02 live SSH diagnostic bundle & operator ack...")
    c_diag, diag_data, diag_ms = http_json(
        "POST", f"{N8N_BASE}/webhook/ssh-incident-action",
        {"action": "diagnose", "host_id": "ssh-web-01", "requested_by": "benchmark.py"},
        headers={"X-SSHMon-Token": API_TOKEN}
    )
    http_json("POST", f"{SINK_BASE}/api/faults/ssh-api-02", {"fault_type": "service_down"})
    http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    _, inc_poll, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})
    inc_id = {h["host_id"]: h["incident_id"] for h in inc_poll["hosts"]}["ssh-api-02"]
    c_ack, ack_data, _ = http_json(
        "POST", f"{N8N_BASE}/webhook/ssh-incident-action",
        {"action": "ack", "host_id": "ssh-api-02", "incident_id": inc_id, "operator_note": "Investigating api-worker restart"},
        headers={"X-SSHMon-Token": API_TOKEN}
    )
    http_json("POST", f"{SINK_BASE}/api/faults/ssh-api-02", {"fault_type": "none"})
    http_json("POST", f"{N8N_BASE}/webhook/ssh-health-poll", {})

    diag_test = {
        "diagnose_http": c_diag,
        "diagnose_e2e_ms": round(diag_ms, 2),
        "diagnostic_bundle_id": diag_data.get("id"),
        "host_id": diag_data.get("host_id"),
        "memory_summary": diag_data.get("memory_summary"),
        "disk_summary": diag_data.get("disk_summary"),
        "ack_http": c_ack,
        "ack_incident_id": inc_id,
        "ack_status": (ack_data.get("incident") or {}).get("status"),
    }

    print("[bench] 6/6 Testing Workflow 03 watchdog 503 outage detection & recovery...")
    http_json("POST", f"{SINK_BASE}/api/outage", {"enabled": True})
    _, wd_outage, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-watchdog", {})
    t_rec0 = time.perf_counter()
    http_json("POST", f"{SINK_BASE}/api/outage", {"enabled": False})
    _, wd_rec, _ = http_json("POST", f"{N8N_BASE}/webhook/ssh-watchdog", {})
    recovery_sec = round(time.perf_counter() - t_rec0, 3)

    watchdog_test = {
        "outage_detected": (wd_outage.get("sink_healthy") is False and wd_outage.get("sink_http_status") == 503),
        "outage_status": wd_outage.get("status"),
        "outage_http_status": wd_outage.get("sink_http_status"),
        "recovered": (wd_rec.get("sink_healthy") is True and wd_rec.get("sink_http_status") == 200 and wd_rec.get("status") == "ok"),
        "recovery_detection_sec": recovery_sec,
    }

    stats_out = subprocess.check_output(
        DK + ["stats", "--no-stream", "--format", "table {{.Name}}	{{.CPUPerc}}	{{.MemUsage}}	{{.MemPerc}}",
              "sshmon-postgres", "ssh-web-01", "ssh-api-02", "ssh-db-03", "sshmon-mock-sink", "sshmon-grafana", "sshmon-n8n"],
        text=True
    )
    (BENCH_DIR / "docker-stats.txt").write_text(stats_out, encoding="utf-8")

    raw_mem = subprocess.check_output(
        DK + ["stats", "--no-stream", "--format", "{{.Name}},{{.MemUsage}},{{.CPUPerc}}",
              "sshmon-postgres", "ssh-web-01", "ssh-api-02", "ssh-db-03", "sshmon-mock-sink", "sshmon-grafana", "sshmon-n8n"],
        text=True
    ).strip().splitlines()
    total_mib = 0.0
    container_stats = []
    for line in raw_mem:
        name, mem_u, cpu_p = line.split(",")
        used = mem_u.split("/")[0].strip()
        if used.endswith("GiB"):
            mib = float(used[:-3]) * 1024.0
        elif used.endswith("MiB"):
            mib = float(used[:-3])
        elif used.endswith("KiB"):
            mib = float(used[:-3]) / 1024.0
        else:
            mib = 0.0
        total_mib += mib
        container_stats.append({"container": name, "mem_mib": round(mib, 2), "cpu_pct": cpu_p.strip()})

    report = {
        "project": "n8n-ssh-server-monitor",
        "version": "1.0.0",
        "started_at_utc": started_at,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "poll_benchmark": poll_bench,
        "fault_detection_accuracy": fault_matrix,
        "flap_guard_and_dedupe": flap_test,
        "security_tests": security_tests,
        "diagnostic_and_ack": diag_test,
        "watchdog_outage_recovery": watchdog_test,
        "resources": {
            "total_ram_mib": round(total_mib, 2),
            "containers": container_stats,
        },
    }

    (BENCH_DIR / "benchmark-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = f"""# Project 12 — Live Benchmark Results (v1.0.0)

- **Measured UTC:** {report['finished_at_utc']}
- **Fleet Poll Benchmark:** {poll_bench['successful_ssh_probes']}/{poll_bench['total_ssh_probes']} probes ({poll_bench['capture_rate_pct']}% capture rate) across {poll_bench['cycles']} cycles
- **Throughput:** {poll_bench['throughput_probes_per_sec']} SSH probes/s
- **SSH Probe Latency:** p50 = {poll_bench['ssh_probe_latency_ms']['p50']} ms | p95 = {poll_bench['ssh_probe_latency_ms']['p95']} ms | mean = {poll_bench['ssh_probe_latency_ms']['mean']} ms
- **End-to-End Poll Cycle Latency:** p50 = {poll_bench['poll_cycle_latency_ms']['p50']} ms | p95 = {poll_bench['poll_cycle_latency_ms']['p95']} ms
- **Postgres Insert Latency:** p50 = {poll_bench['postgres_insert_latency_ms']['p50']} ms | p95 = {poll_bench['postgres_insert_latency_ms']['p95']} ms
- **5-Class Fault Detection Accuracy:** {fault_matrix['accuracy_pct']}% (Precision={fault_matrix['precision_pct']}%, Recall={fault_matrix['recall_pct']}%, TP={fault_matrix['true_positives']}, TN={fault_matrix['true_negatives']}, FP={fault_matrix['false_positives']}, FN={fault_matrix['false_negatives']})
- **Flap Guard & Dedupe:** Transient spike alerts = {flap_test['transient_spike_alerts_sent']} ({flap_test['false_positive_suppression_pct']}% suppression), Sustained alerts = {flap_test['sustained_alerts_sent']}, Cooldown duplicates = {flap_test['duplicate_alerts_during_cooldown']}, Recovery alerts = {flap_test['recovery_notifications_sent']}
- **Auth & Security:** WF02 missing token = HTTP {security_tests['wf02_missing_token_http']}, bad token = HTTP {security_tests['wf02_invalid_token_http']}, bad HMAC = HTTP {security_tests['sink_invalid_hmac_http']}, SSH password login rejected = {security_tests['ssh_password_auth_rejected']}
- **Watchdog Outage/Recovery:** 503 outage detected = {watchdog_test['outage_detected']}, recovered = {watchdog_test['recovered']} in {watchdog_test['recovery_detection_sec']}s
- **Total Stack RAM:** {report['resources']['total_ram_mib']} MiB across 7 containers
"""
    (BENCH_DIR / "benchmark-summary.md").write_text(md, encoding="utf-8")
    print("[bench] Saved benchmarks/benchmark-results.json and benchmarks/benchmark-summary.md")


if __name__ == "__main__":
    main()
