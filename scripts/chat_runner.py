"""Natural-language AI Chat handler for BugArcade.

Parses user prompts (e.g. 'test https://nerja.ai on iphone and macbook', 'check mobile overflow
on https://example.com', 'test app /path/to/app.apk'), executes Playwright multi-device tests
when a URL is targeted, or prepares/validates mobile app runs when an APK/IPA path is given.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from devices import BY_ID, DEVICES
import live_test
import report

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


def pick_devices_from_prompt(prompt):
    """Selects matching device IDs from natural language."""
    low = prompt.lower()
    chosen = []
    # 1. Exact ID or name matches (longest first so 'iPhone 16 Pro' doesn't also add 'iPhone 16')
    for d in sorted(DEVICES, key=lambda x: len(x["name"]), reverse=True):
        base = re.sub(r'\s*\([^)]*\)|\s*\d+"', '', d["name"]).lower().strip()
        if d["id"] in low or d["name"].lower() in low or (len(base) >= 5 and base in low):
            if not any(d["id"] in c for c in chosen):
                chosen.append(d["id"])
    # 2. Keyword shortcuts
    if not chosen:
        if "all" in low and ("device" in low or "screen" in low):
            return ["iphone-16-pro", "galaxy-s24", "ipad-air-11", "macbook-air-13", "desktop-fhd"]
        if any(k in low for k in ("iphone", "ios")):
            chosen.append("iphone-16-pro")
        if any(k in low for k in ("samsung", "galaxy", "android")):
            chosen.append("galaxy-s24")
        if "pixel" in low:
            chosen.append("pixel-7")
        if any(k in low for k in ("ipad", "tablet")):
            chosen.append("ipad-air-11")
        if any(k in low for k in ("macbook", "laptop")):
            chosen.append("macbook-air-13")
        if any(k in low for k in ("desktop", "pc", "monitor", "1080", "web view")):
            chosen.append("desktop-fhd")
        if "4k" in low:
            chosen.append("desktop-4k")
        if "ultrawide" in low:
            chosen.append("ultrawide-34")
        if any(k in low for k in ("phone", "mobile")) and not any(k in chosen for k in ("iphone-16-pro", "galaxy-s24", "pixel-7")):
            chosen.extend(["iphone-16-pro", "galaxy-s24"])
    if not chosen:
        chosen = ["iphone-16-pro", "galaxy-s24", "macbook-air-13", "desktop-fhd"]
    # Deduplicate preserving order
    seen, out = set(), []
    for cid in chosen:
        if cid in BY_ID and cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out


def handle_chat(prompt, app_path="", selected_url="", theme="dark", app_loader=None):
    """Processes a user chat prompt and runs the requested test."""
    text = (prompt or "").strip()
    if not text:
        return {"ok": False, "reply": "Type a prompt, e.g. 'Test https://nerja.ai on iPhone and Desktop'."}

    urls = URL_RE.findall(text)
    target_url = urls[0] if urls else (selected_url.strip() if selected_url and URL_RE.match(selected_url.strip()) else "")

    # Check if user is asking to test a website URL
    if target_url:
        dev_ids = pick_devices_from_prompt(text)
        run_theme = "light" if "light" in text.lower() else ("dark" if "dark" in text.lower() else theme)
        run_dir = live_test.run_screen_test(
            target_url,
            [{"id": i} for i in dev_ids],
            theme=run_theme,
            locale="en-US",
        )
        run_data = app_loader([run_dir]) if app_loader else {"run": run_dir.name, "personas": []}
        rdata = report.build_report_data(run_data)
        (run_dir / "report.json").write_text(json.dumps(rdata, indent=2), encoding="utf-8")
        (run_dir / "report.html").write_text(report.render_report_html(rdata), encoding="utf-8")

        s = rdata["summary"]
        dev_names = ", ".join(BY_ID[i]["name"] for i in dev_ids)
        top_issues = "\n".join(f"• [{f['severity'].upper()}] {f['title']} ({f['device']})" for f in rdata["findings"][:5])
        reply = (
            f"Tested {target_url} across {s['devices']} devices ({dev_names}).\n"
            f"Health Score: {rdata['score']}/100 ({rdata['grade']}) · Findings: {s['totalFindings']}\n"
            + (f"\nTop findings:\n{top_issues}" if top_issues else "\nNo issues detected!")
        )
        return {
            "ok": True,
            "reply": reply,
            "runDir": str(run_dir),
            "runLoaded": True,
            "score": rdata["score"],
            "grade": rdata["grade"],
            "reportUrl": "/api/report.html",
        }

    # Check if user provided or mentioned a mobile app / APK / IPA path
    path_match = re.search(r"([^\s\"']+\.(?:apk|ipa|app|zip))", text, re.I)
    resolved_app = (path_match.group(1) if path_match else app_path).strip()
    if resolved_app or any(k in text.lower() for k in ("apk", "ipa", "android", "ios", "app")):
        p = Path(resolved_app) if resolved_app else None
        exists = bool(p and p.exists())
        adb = shutil.which("adb")
        claude = shutil.which("claude")
        devices_out = ""
        if adb:
            try:
                res = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=3)
                lines = [l for l in res.stdout.splitlines()[1:] if l.strip()]
                devices_out = f"Connected ADB devices: {len(lines)}" if lines else "No Android emulator/device booted locally."
            except Exception:
                devices_out = ""
        info_lines = [
            f"App target: {resolved_app or '(none selected — upload an .apk/.ipa or enter a path in App Testing)'}",
            f"File status: {'Found on disk' if exists else 'Not found locally' if resolved_app else 'Waiting for file'}",
            devices_out or "Local emulator check: run via GitHub Actions or boot an Android/iOS simulator.",
            f"AI CLI: {'claude CLI detected' if claude else 'Run via GitHub Actions workflow (gh workflow run agent-testers.yml)'}",
        ]
        return {
            "ok": True,
            "reply": "\n".join(info_lines),
            "runLoaded": False,
        }

    # General help / guidance response
    return {
        "ok": True,
        "reply": (
            "I can test any live website or mobile app for you! Try:\n"
            "• \"Test https://nerja.ai on iPhone 16 Pro, Galaxy S24 and MacBook Air\"\n"
            "• \"Check https://arcade.sqatesting.com on all devices in light mode\"\n"
            "• Or select an .apk / .ipa file in App Testing and ask me to check it."
        ),
        "runLoaded": False,
    }
