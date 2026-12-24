#!/usr/bin/env python3
"""Scans all git-tracked files for leaked private keys, real secrets, or .env commits."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
files = subprocess.check_output(["git", "-C", str(ROOT), "ls-files"], text=True).splitlines()

PATTERNS = [
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (OPENSSH|RSA|EC|DSA)? ?PRIVATE KEY-----")),
    ("AWS_ACCESS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GITHUB_PAT", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("REAL_ENV_FILE", re.compile(r"^\.env$")),
    ("RUNTIME_SSH_FILE", re.compile(r"^\.runtime/")),
]

hits = []
for rel in files:
    for name, pat in PATTERNS:
        if name in ("REAL_ENV_FILE", "RUNTIME_SSH_FILE") and pat.search(rel):
            hits.append(f"{rel}: {name}")
    fp = ROOT / rel
    if not fp.is_file():
        continue
    if fp.suffix.lower() in (".png", ".jpg", ".gif", ".mp4", ".pdf", ".pptx", ".zip"):
        continue
    text = fp.read_text(encoding="utf-8", errors="ignore")
    for name, pat in PATTERNS:
        if name in ("REAL_ENV_FILE", "RUNTIME_SSH_FILE"):
            continue
        if pat.search(text):
            hits.append(f"{rel}: matched {name}")

print(f"Scanned {len(files)} git-tracked files. Secret hits: {len(hits)}")
for h in hits:
    print("  HIT:", h)
raise SystemExit(1 if hits else 0)
