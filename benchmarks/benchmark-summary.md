# Project 12 — Live Benchmark Results (v1.0.0)

- **Measured UTC:** 2026-12-21T05:02:05.263689+00:00
- **Fleet Poll Benchmark:** 135/135 probes (100.0% capture rate) across 45 cycles
- **Throughput:** 2.56 SSH probes/s
- **SSH Probe Latency:** p50 = 369.0 ms | p95 = 377.3 ms | mean = 369.11 ms
- **End-to-End Poll Cycle Latency:** p50 = 1169.96 ms | p95 = 1192.71 ms
- **Postgres Insert Latency:** p50 = 83.17 ms | p95 = 99.13 ms
- **5-Class Fault Detection Accuracy:** 100.0% (Precision=100.0%, Recall=100.0%, TP=5, TN=13, FP=0, FN=0)
- **Flap Guard & Dedupe:** Transient spike alerts = 0 (100.0% suppression), Sustained alerts = 1, Cooldown duplicates = 0, Recovery alerts = 1
- **Auth & Security:** WF02 missing token = HTTP 401, bad token = HTTP 401, bad HMAC = HTTP 401, SSH password login rejected = True
- **Watchdog Outage/Recovery:** 503 outage detected = True, recovered = True in 0.031s
- **Total Stack RAM:** 745.79 MiB across 7 containers
