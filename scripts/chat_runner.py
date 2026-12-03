"""Natural-language AI Chat + Hugging Face Inference runner for BugArcade.

Supports:
- Hugging Face Router API (https://router.huggingface.co/v1/chat/completions) with open-source
  models from huggingface.co (Qwen2.5-VL, Qwen2.5-72B, Llama-3.3-70B, DeepSeek-R1, Mistral).
- Local Playwright multi-device execution (38+ devices) & APK/IPA build inspection.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from devices import BY_ID, DEVICES
import live_test
import report

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)

HF_MODELS = [
    {"id": "Qwen/Qwen2.5-VL-72B-Instruct", "label": "Qwen2.5-VL-72B-Instruct (Vision + UI QA)"},
    {"id": "Qwen/Qwen2.5-72B-Instruct", "label": "Qwen2.5-72B-Instruct (Fast QA Agent)"},
    {"id": "meta-llama/Llama-3.3-70B-Instruct", "label": "Llama-3.3-70B-Instruct (General QA)"},
    {"id": "deepseek-ai/DeepSeek-R1", "label": "DeepSeek-R1 (Deep Bug Reasoning)"},
    {"id": "mistralai/Mistral-Small-24B-Instruct-2501", "label": "Mistral-Small-24B (Lightweight)"},
]


def pick_devices_from_prompt(prompt, fallback_screens=None):
    """Selects matching device IDs from natural language, or falls back to the user's setup screens."""
    low = prompt.lower()
    chosen = []
    for d in sorted(DEVICES, key=lambda x: len(x["name"]), reverse=True):
        base = re.sub(r'\s*\([^)]*\)|\s*\d+"', '', d["name"]).lower().strip()
        if d["id"] in low or d["name"].lower() in low or (len(base) >= 5 and base in low):
            if not any(d["id"] in c for c in chosen):
                chosen.append(d["id"])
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
    if not chosen and fallback_screens:
        return [s["id"] if isinstance(s, dict) else s for s in fallback_screens if (s["id"] if isinstance(s, dict) else s) in BY_ID]
    if not chosen:
        chosen = ["iphone-16-pro", "galaxy-s24", "macbook-air-13", "desktop-fhd"]
    seen, out = set(), []
    for cid in chosen:
        if cid in BY_ID and cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out


def call_huggingface(prompt, model, token, context_summary):
    """Calls Hugging Face's OpenAI-compatible inference router for QA analysis."""
    if not token or not model:
        return None, None
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are BugArcade AI, a senior QA engineer. Given the user's test prompt and the real "
                    "browser/device test results below, give a concise, actionable QA analysis (3-5 bullet points) "
                    "highlighting critical bugs, layout/accessibility risks, and exact fixes."
                ),
            },
            {"role": "user", "content": f"User prompt: {prompt}\n\nTest telemetry:\n{context_summary}"},
        ],
        "max_tokens": 450,
        "temperature": 0.3,
    }
    req = Request(
        "https://router.huggingface.co/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf-8"))
        text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
        return text, None
    except HTTPError as e:
        return None, f"Hugging Face API HTTP {e.code}"
    except (URLError, OSError, ValueError) as e:
        return None, f"Hugging Face error: {e}"


def handle_chat(
    prompt,
    app_path="",
    selected_url="",
    screens=None,
    theme="dark",
    hf_model="",
    hf_token="",
    app_loader=None,
):
    """Processes a user chat prompt, executes tests, and optionally enriches with Hugging Face AI."""
    text = (prompt or "").strip()
    if not text:
        return {"ok": False, "reply": "Type a prompt, e.g. 'Test https://nerja.ai on iPhone and Desktop'."}

    token = (hf_token or os.environ.get("HF_TOKEN") or "").strip()
    model = (hf_model or HF_MODELS[0]["id"]).strip()

    urls = URL_RE.findall(text)
    target_url = urls[0] if urls else (selected_url.strip() if selected_url and URL_RE.match(selected_url.strip()) else "")

    # 1. Website / URL testing
    if target_url and not (app_path and any(k in text.lower() for k in ("apk", "ipa", "android app", "ios app", "uploaded"))):
        dev_ids = pick_devices_from_prompt(text, fallback_screens=screens)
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
        top_issues = "\n".join(f"• [{f['severity'].upper()}] {f['title']} ({f['device']})" for f in rdata["findings"][:6])
        telemetry = (
            f"URL: {target_url}\nDevices ({s['devices']}): {dev_names}\n"
            f"Health Score: {rdata['score']}/100 ({rdata['grade']})\nFindings ({s['totalFindings']}):\n{top_issues or 'None'}"
        )
        ai_note, ai_err = call_huggingface(text, model, token, telemetry)
        reply = (
            f"Tested {target_url} across {s['devices']} devices ({dev_names}).\n"
            f"Health Score: {rdata['score']}/100 ({rdata['grade']}) · Findings: {s['totalFindings']}\n"
            + (f"\nTop findings:\n{top_issues}" if top_issues else "\nNo issues detected!")
        )
        if ai_note:
            reply += f"\n\n🤖 Hugging Face ({model}):\n{ai_note}"
        elif ai_err:
            reply += f"\n\n({ai_err} — showing local Playwright results)"
        return {
            "ok": True,
            "reply": reply,
            "runDir": str(run_dir),
            "runLoaded": True,
            "score": rdata["score"],
            "grade": rdata["grade"],
            "reportUrl": "/api/report.html",
        }

    # 2. Mobile App (.apk / .ipa) testing
    path_match = re.search(r"([^\s\"']+\.(?:apk|ipa|app|zip))", text, re.I)
    resolved_app = (path_match.group(1) if path_match else app_path).strip()
    if resolved_app or any(k in text.lower() for k in ("apk", "ipa", "android", "ios", "app")):
        p = Path(resolved_app) if resolved_app else None
        exists = bool(p and p.exists())
        size_kb = round(p.stat().st_size / 1024) if exists and p.is_file() else 0
        adb = shutil.which("adb")
        devices_out = "No Android emulator/device booted locally."
        if adb:
            try:
                res = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=3)
                lines = [l for l in res.stdout.splitlines()[1:] if l.strip()]
                if lines:
                    devices_out = f"Connected ADB devices: {len(lines)} ({', '.join(l.split()[0] for l in lines)})"
            except Exception:
                pass
        telemetry = (
            f"App path: {resolved_app or 'none'}\n"
            f"Exists: {exists} ({size_kb} KB)\n"
            f"ADB: {devices_out}\n"
        )
        ai_note, _ = call_huggingface(text, model, token, telemetry)
        reply = (
            f"App Target: {resolved_app or '(not uploaded yet)'}\n"
            f"Status: {'Ready on disk (' + str(size_kb) + ' KB)' if exists else 'Not found locally'}\n"
            f"Emulator: {devices_out}"
        )
        if ai_note:
            reply += f"\n\n🤖 Hugging Face ({model}) Test Plan:\n{ai_note}"
        return {"ok": True, "reply": reply, "runLoaded": False}

    # 3. General QA / Hugging Face conversation
    ai_note, _ = call_huggingface(text, model, token, f"Active URL: {selected_url or 'none'} · Model: {model}")
    return {
        "ok": True,
        "reply": ai_note or (
            "Setup is ready! Type a prompt like:\n"
            "• \"Test https://nerja.ai on iPhone 16 Pro and MacBook Air\"\n"
            "• \"Run full check on my setup\"\n"
            "• Or upload an .apk / .ipa in Start a Test → App Testing and ask me to test it."
        ),
        "runLoaded": False,
    }
