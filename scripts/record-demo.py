#!/usr/bin/env python3
"""
Records a 1280x720 Playwright portfolio demo touring:
  1. Fleet Control & HMAC Alert Sink UI (127.0.0.1:8102)
  2. Grafana SSH Fleet Health Dashboard (127.0.0.1:3004)
  3. Standalone n8n Active SSH Workflow Canvas (127.0.0.1:5682)
Converts to demo/demo.mp4 (H.264 yuv420p) and demo/demo.gif (palettegen/paletteuse).
"""
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"
SHOTS_DIR = DEMO_DIR / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
TMP_VID_DIR = DEMO_DIR / "_tmp_video"
if TMP_VID_DIR.exists():
    shutil.rmtree(TMP_VID_DIR)
TMP_VID_DIR.mkdir(parents=True, exist_ok=True)


def load_env():
    env = dict(os.environ)
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env


ENV = load_env()
SINK_URL = f"http://127.0.0.1:{ENV.get('MOCK_SINK_HOST_PORT', '8102')}"
GRAFANA_URL = f"http://127.0.0.1:{ENV.get('GRAFANA_HOST_PORT', '3004')}"
N8N_URL = f"http://127.0.0.1:{ENV.get('N8N_HOST_PORT', '5682')}"


def post_json(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode("utf-8")
    except Exception:
        return ""


def main():
    # Ensure n8n owner account exists with a valid strong password (8+ chars, 1 digit, 1 upper)
    owner_pw = ENV.get("N8N_OWNER_PASSWORD", "SshMon1234!A")
    if not any(c.isdigit() for c in owner_pw):
        owner_pw = owner_pw + "9"
    post_json(f"{N8N_URL}/rest/owner/setup", {
        "email": ENV.get("N8N_OWNER_EMAIL", "admin@sshmon.local"),
        "firstName": "Jhaycee",
        "lastName": "Acain",
        "password": owner_pw,
    })

    # Seed one clean alert + recovery in the fresh mock-sink container so inbox & incidents are populated
    post_json(f"{SINK_URL}/api/faults/ssh-web-01", {"fault_type": "high_cpu"})
    post_json(f"{N8N_URL}/webhook/ssh-health-poll", {})
    post_json(f"{N8N_URL}/webhook/ssh-health-poll", {})
    post_json(f"{SINK_URL}/api/faults/ssh-web-01", {"fault_type": "none"})
    post_json(f"{N8N_URL}/webhook/ssh-health-poll", {})

    exe = "/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=exe)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(TMP_VID_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        # Scene 1: Fleet Control & Alert Sink UI
        print("[demo] Scene 1: Fleet Control & Alert Sink UI")
        page.goto(SINK_URL, wait_until="networkidle")
        page.wait_for_timeout(2200)
        page.screenshot(path=str(SHOTS_DIR / "fleet-control-ui.png"), full_page=False)
        page.mouse.wheel(0, 360)
        page.wait_for_timeout(1600)
        page.mouse.wheel(0, -360)
        page.wait_for_timeout(1000)

        # Scene 2: Grafana Dashboard
        print("[demo] Scene 2: Grafana Dashboard")
        page.goto(f"{GRAFANA_URL}/login", wait_until="networkidle")
        page.wait_for_timeout(800)
        user_input = page.locator('input[name="user"]')
        if user_input.count() > 0:
            user_input.fill(ENV.get("GRAFANA_ADMIN_USER", "admin"))
            page.locator('input[name="password"]').fill(ENV.get("GRAFANA_ADMIN_PASSWORD", ""))
            page.locator('button[type="submit"]').click()
            page.wait_for_timeout(2000)
        page.goto(f"{GRAFANA_URL}/d/ssh-fleet-health?orgId=1&from=now-10m&to=now&kiosk", wait_until="networkidle")
        page.wait_for_timeout(3200)
        page.screenshot(path=str(SHOTS_DIR / "grafana-dashboard.png"), full_page=False)
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(1800)
        page.mouse.wheel(0, 420)
        page.wait_for_timeout(1500)

        # Scene 3: Standalone n8n Workflow Canvas
        print("[demo] Scene 3: Standalone n8n Workflow Canvas")
        page.goto(f"{N8N_URL}/signin", wait_until="networkidle")
        page.wait_for_timeout(1500)
        # Handle either setup or signin screen cleanly
        if page.locator('input[name="firstName"]').count() > 0:
            page.locator('input[name="email"]').fill(ENV.get("N8N_OWNER_EMAIL", "admin@sshmon.local"))
            page.locator('input[name="firstName"]').fill("Jhaycee")
            page.locator('input[name="lastName"]').fill("Acain")
            page.locator('input[name="password"]').fill(owner_pw)
            page.locator('button[type="submit"]').first.click()
            page.wait_for_timeout(2500)
        elif page.locator('input[type="email"], input[name="emailOrLdapLoginId"]').count() > 0:
            page.locator('input[type="email"], input[name="emailOrLdapLoginId"]').first.fill(ENV.get("N8N_OWNER_EMAIL", "admin@sshmon.local"))
            page.locator('input[type="password"]').first.fill(owner_pw)
            page.locator('button[type="submit"], button[data-test-id="form-submit-button"]').first.click()
            page.wait_for_timeout(2500)

        page.goto(f"{N8N_URL}/workflow/sshmon-wf-01", wait_until="networkidle")
        page.wait_for_timeout(3500)
        fit_btn = page.locator('button[data-test-id="zoom-to-fit"]')
        if fit_btn.count() > 0:
            fit_btn.first.click()
            page.wait_for_timeout(1200)
        page.screenshot(path=str(SHOTS_DIR / "n8n-workflow.png"), full_page=False)
        page.wait_for_timeout(2000)

        context.close()
        browser.close()

    webm_files = list(TMP_VID_DIR.glob("*.webm"))
    assert webm_files, "No Playwright webm video recorded"
    src_webm = webm_files[0]
    out_mp4 = DEMO_DIR / "demo.mp4"
    out_gif = DEMO_DIR / "demo.gif"
    palette = TMP_VID_DIR / "palette.png"

    print("[demo] Encoding demo/demo.mp4 (H.264 yuv420p)...")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src_webm),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-movflags", "+faststart",
        str(out_mp4)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print("[demo] Encoding demo/demo.gif (palettegen/paletteuse)...")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src_webm),
        "-vf", "fps=7,scale=860:-1:flags=lanczos,palettegen=stats_mode=diff",
        str(palette)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src_webm), "-i", str(palette),
        "-lavfi", "fps=7,scale=860:-1:flags=lanczos [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=3",
        str(out_gif)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    shutil.rmtree(TMP_VID_DIR)
    print(f"[demo] Done! mp4={out_mp4.stat().st_size/1024:.1f} KiB, gif={out_gif.stat().st_size/1024:.1f} KiB")


if __name__ == "__main__":
    main()
