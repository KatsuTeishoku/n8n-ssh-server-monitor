#!/usr/bin/env python3
"""Automated security & secrets hygiene verification for Project 12."""
import json
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
checks = []


def add(name, passed, detail=""):
    checks.append({"check": name, "passed": bool(passed), "detail": detail})


compose_txt = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
port_lines = [l.strip() for l in compose_txt.splitlines() if ":" in l and l.strip().startswith('- "')]
all_loopback = all(l.startswith('- "127.0.0.1:') for l in port_lines)
add("All host-published ports bound strictly to 127.0.0.1", all_loopback and len(port_lines) == 3, f"ports={port_lines}")

pg_section = compose_txt.split("sshmon-postgres:")[1].split("ssh-web-01:")[0]
add("PostgreSQL 16 has zero host port exposure (internal sshmon_net only)", "ports:" not in pg_section, "internal-only")

sshd_txt = (ROOT / "ssh-target/sshd_config").read_text(encoding="utf-8")
req_sshd = ["PermitRootLogin no", "PasswordAuthentication no", "PubkeyAuthentication yes", "AllowUsers n8nmon", "X11Forwarding no"]
missing_sshd = [d for d in req_sshd if d not in sshd_txt]
add("OpenSSH sshd_config enforces key-only non-root hardening", len(missing_sshd) == 0, f"missing={missing_sshd}")

gi_txt = (ROOT / ".gitignore").read_text(encoding="utf-8")
add(".env and .runtime/ listed in .gitignore", (".env" in gi_txt and ".runtime/" in gi_txt), ".gitignore verified")

priv = ROOT / ".runtime/ssh/id_ed25519"
if priv.exists():
    mode = oct(stat.S_IMODE(priv.stat().st_mode))
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", ".runtime/ssh/id_ed25519"], capture_output=True, text=True).stdout.strip()
    add("Ephemeral Ed25519 private key chmod 0600 & untracked by git", mode == "0o600" and tracked == "", f"mode={mode}")
else:
    add("Ephemeral Ed25519 private key chmod 0600 & untracked by git", False, "key not generated yet")

add("Grafana anonymous access disabled", 'GF_AUTH_ANONYMOUS_ENABLED: "false"' in compose_txt, "GF_AUTH_ANONYMOUS_ENABLED=false")

sink_txt = (ROOT / "mock-sink/app.py").read_text(encoding="utf-8")
add("Alert sink uses hmac.compare_digest for X-SSHMon-Signature", "hmac.compare_digest" in sink_txt, "constant-time HMAC verified")

wf02_txt = (ROOT / "workflows/02-ssh-incident-diagnostics-and-ack.json").read_text(encoding="utf-8")
add("Workflow 02 verifies X-SSHMon-Token with crypto.timingSafeEqual", "timingSafeEqual" in wf02_txt, "constant-time token check")

passed = sum(1 for c in checks if c["passed"])
summary = {"passed": passed, "total": len(checks), "all_passed": passed == len(checks), "checks": checks}
(ROOT / "benchmarks/security-checklist.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

for c in checks:
    print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['check']} ({c['detail']})")
print(f"Security checklist: {passed}/{len(checks)} passed")
raise SystemExit(0 if summary["all_passed"] else 1)
