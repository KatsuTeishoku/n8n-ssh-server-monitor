# Security & Secrets Checklist (v1.0.0)

Run automated verification at any time:
```bash
python3 scripts/security-checklist.py
python3 scripts/scan-secrets.py
```

| # | Control | Verification |
| --- | --- | --- |
| 1 | Loopback-only host ports (`127.0.0.1:3004`, `:8102`, `:5682`) | Verified in `docker-compose.yml` |
| 2 | PostgreSQL 16 internal-only (zero host ports) | Verified on `sshmon_net` |
| 3 | Hardened OpenSSH (`PermitRootLogin no`, `PasswordAuthentication no`, `AllowUsers n8nmon`, `StrictModes yes`) | Verified in `ssh-target/sshd_config` + live password-auth rejection test |
| 4 | Ephemeral Ed25519 keypair in `.runtime/ssh/` (`chmod 600`, `.gitignore`d) | Verified untracked by git |
| 5 | Zero secrets in git (`.env` gitignored, `.env.example` uses placeholders only) | Verified by `scan-secrets.py` (0 hits) |
| 6 | Constant-time HMAC-SHA256 alert verification (`hmac.compare_digest`) | Verified HTTP 401 on invalid signature |
| 7 | Constant-time API token authentication (`crypto.timingSafeEqual`) on Workflow 02 | Verified HTTP 401 on missing/bad token |
| 8 | Grafana anonymous access disabled (`GF_AUTH_ANONYMOUS_ENABLED=false`) | Verified in `docker-compose.yml` |
