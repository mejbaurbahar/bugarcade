"""Natural-language AI Chat + Multi-Provider AI Runner (Hugging Face, OpenAI, OpenRouter, Anthropic, Gemini).

Parses user prompts for URLs, device brands/categories, custom WxH viewports, themes, and locales,
runs Playwright multi-device tests automatically, and enriches findings with the user's verified AI key.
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
import mindsets
import report

ROOT = Path(__file__).resolve().parent.parent
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
DIM_RE = re.compile(r"\b(\d{3,4})\s*[x×]\s*(\d{3,4})\b", re.I)
LOCALE_RE = re.compile(r"\b([a-z]{2}-[A-Z]{2})\b")

LOCALE_HINTS = {
    "french": "fr-FR", "spanish": "es-ES", "arabic": "ar-SA", "japanese": "ja-JP",
    "german": "de-DE", "hindi": "hi-IN", "chinese": "zh-CN", "korean": "ko-KR",
    "portuguese": "pt-BR", "turkish": "tr-TR", "swedish": "sv-SE", "italian": "it-IT",
}

HF_MODELS = [
    {"id": "Qwen/Qwen2.5-VL-72B-Instruct", "label": "Qwen2.5-VL-72B-Instruct (Vision + UI QA)"},
    {"id": "Qwen/Qwen2.5-72B-Instruct", "label": "Qwen2.5-72B-Instruct (Fast QA Agent)"},
    {"id": "meta-llama/Llama-3.3-70B-Instruct", "label": "Llama-3.3-70B-Instruct (General QA)"},
    {"id": "deepseek-ai/DeepSeek-R1", "label": "DeepSeek-R1 (Deep Bug Reasoning)"},
    {"id": "mistralai/Mistral-Small-24B-Instruct-2501", "label": "Mistral-Small-24B (Lightweight)"},
]


def pick_actions_from_prompt(prompt):
    """Extracts interactive actions (click, scroll, type) from a natural-language prompt."""
    actions = []
    # Quoted or unquoted click/tap/open target: e.g. click "Pricing" or click Pricing
    for m in re.finditer(r'(?:click|tap|open|press)\s+(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z0-9 _-]{2,30}?)(?=\s+(?:and|then|on|in|to|scroll|$)|[,.;]|$))', prompt, re.I):
        target = (m.group(1) or m.group(2) or m.group(3) or "").strip()
        if target and not URL_RE.match(target):
            actions.append({"type": "click", "target": target})
    for m in re.finditer(r'(?:type|enter|fill|search)\s+(?:"([^"]+)"|\'([^\']+)\')', prompt, re.I):
        val = (m.group(1) or m.group(2) or "").strip()
        if val:
            actions.append({"type": "type", "target": val})
    if re.search(r"\bscroll\s+up\b", prompt, re.I):
        actions.append({"type": "scroll", "target": "up"})
    elif re.search(r"\b(scroll|scroll\s+down|footer)\b", prompt, re.I):
        actions.append({"type": "scroll", "target": "down"})
    return actions[:5]


def pick_locale_from_prompt(prompt, default="en-US"):
    m = LOCALE_RE.search(prompt)
    if m:
        return m.group(1)
    low = prompt.lower()
    for word, loc in LOCALE_HINTS.items():
        if word in low:
            return loc
    return default


def pick_screens_from_prompt(prompt, fallback_screens=None):
    """Resolves device IDs and any custom WxH viewports from natural language."""
    low = prompt.lower()
    screens = []
    seen_ids = set()

    def add_id(did):
        if did in BY_ID and did not in seen_ids:
            seen_ids.add(did)
            screens.append({"id": did})

    # 1. Custom WxH viewports in prompt (e.g. 1600x900)
    for mw, mh in DIM_RE.findall(prompt):
        w, h = int(mw), int(mh)
        if 280 <= w <= 3840 and 280 <= h <= 2400:
            cid = f"custom-{w}x{h}"
            if cid not in seen_ids:
                seen_ids.add(cid)
                form = "desktop" if w >= 900 and w > h else ("tablet" if min(w, h) >= 600 else "mobile")
                screens.append({"id": cid, "w": w, "h": h, "form": form, "label": f"Custom ({w}×{h})"})

    # 2. Group / brand / category requests ("all samsung", "all laptop", "all devices", etc.)
    if "all" in low:
        for brand in ("apple", "samsung", "google", "oneplus", "xiaomi", "nothing", "realme", "motorola", "sony", "oppo", "vivo", "huawei", "infinix", "lenovo", "dell", "microsoft", "lg", "monitor"):
            if brand in low:
                for d in DEVICES:
                    if d["brand"].lower() == brand:
                        add_id(d["id"])
        for form in ("mobile", "tablet", "laptop", "desktop"):
            if form in low or (form == "mobile" and "phone" in low):
                for d in DEVICES:
                    if d["form"] == form:
                        add_id(d["id"])

    # 3. Specific device names / IDs (longest first)
    for d in sorted(DEVICES, key=lambda x: len(x["name"]), reverse=True):
        base = re.sub(r'\s*\([^)]*\)|\s*\d+"', '', d["name"]).lower().strip()
        if d["id"] in low or d["name"].lower() in low or (len(base) >= 5 and base in low):
            if not any(d["id"] in cid for cid in seen_ids):
                add_id(d["id"])

    # 4. General keywords
    if not screens:
        if any(k in low for k in ("iphone", "ios")):
            add_id("iphone-16-pro")
        if any(k in low for k in ("samsung", "galaxy", "android")):
            add_id("galaxy-s24")
        if "pixel" in low:
            add_id("pixel-7")
        if any(k in low for k in ("ipad", "tablet")):
            add_id("ipad-air-11")
        if any(k in low for k in ("macbook", "laptop")):
            add_id("macbook-air-13")
        if any(k in low for k in ("desktop", "pc", "monitor", "1080", "web view")):
            add_id("desktop-fhd")
        if "4k" in low:
            add_id("desktop-4k")
        if "ultrawide" in low:
            add_id("ultrawide-34")
        if "chromeos" in low or "chromebook" in low:
            add_id("chromebook-1366")
            add_id("chromeos-large")
        if "fold" in low:
            add_id("galaxy-z-fold5-cover")
            add_id("galaxy-z-fold5-inner")
        if "320" in low or "compact" in low:
            add_id("compact-320")
        if "macos" in low or "mac " in low:
            add_id("macbook-air-13")
            add_id("macbook-retina-1600")
        if "windows" in low:
            add_id("desktop-fhd")
        if any(k in low for k in ("phone", "mobile")) and not any(x["id"] in ("iphone-16-pro", "galaxy-s24", "pixel-7") for x in screens):
            add_id("iphone-16-pro")
            add_id("galaxy-s24")

    if not screens:
        for did in mindsets.FULL_SUITE_DEVICES:
            add_id(did)
    return screens


def pick_devices_from_prompt(prompt, fallback_screens=None):
    return [s["id"] for s in pick_screens_from_prompt(prompt, fallback_screens=fallback_screens)]


def verify_api_key(provider, api_key):
    """Verifies an API key against Hugging Face, OpenAI, OpenRouter, Anthropic, or Gemini."""
    key = (api_key or "").strip()
    prov = (provider or "huggingface").lower().strip()
    if not key:
        return {"ok": False, "error": "API key is required"}

    checks = {
        "huggingface": ("https://huggingface.co/api/whoami-v2", {"Authorization": f"Bearer {key}"}),
        "openai": ("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"}),
        "openrouter": ("https://openrouter.ai/api/v1/auth/key", {"Authorization": f"Bearer {key}"}),
        "anthropic": ("https://api.anthropic.com/v1/models", {"x-api-key": key, "anthropic-version": "2023-06-01"}),
        "gemini": (f"https://generativelanguage.googleapis.com/v1beta/models?key={key}", {}),
    }
    if prov not in checks:
        return {"ok": False, "error": f"Unknown provider: {prov}"}

    url, headers = checks[prov]
    req = Request(url, headers={**headers, "User-Agent": "BugArcade/1.0"})
    try:
        with urlopen(req, timeout=12) as r:
            body = json.loads(r.read().decode("utf-8"))
        who = body.get("name") or body.get("fullname") or prov.title()
        return {"ok": True, "provider": prov, "label": f"Verified ({who})"}
    except HTTPError as e:
        if e.code in (401, 403):
            return {"ok": False, "error": f"Invalid or unauthorized {prov} key (HTTP {e.code})"}
        return {"ok": False, "error": f"{prov} returned HTTP {e.code}"}
    except (URLError, OSError, ValueError) as e:
        return {"ok": False, "error": f"Verification failed: {e}"}


def call_ai(prompt, provider, model, token, context_summary):
    """Calls the configured AI provider (Hugging Face, OpenAI, OpenRouter, Anthropic, or Gemini)."""
    if not token:
        return None, None
    prov = (provider or "huggingface").lower().strip()
    sys_msg = (
        "You are BugArcade AI, a senior QA engineer. Given the user's test prompt and the real "
        "browser/device test results below, give a concise, actionable QA analysis (3-5 bullet points) "
        "highlighting critical bugs, layout/accessibility risks, and exact fixes."
    )
    user_msg = f"User prompt: {prompt}\n\nTest telemetry:\n{context_summary}"

    try:
        if prov in ("huggingface", "openai", "openrouter"):
            endpoints = {
                "huggingface": "https://router.huggingface.co/v1/chat/completions",
                "openai": "https://api.openai.com/v1/chat/completions",
                "openrouter": "https://openrouter.ai/api/v1/chat/completions",
            }
            payload = {
                "model": model or ("Qwen/Qwen2.5-VL-72B-Instruct" if prov == "huggingface" else "gpt-4o-mini"),
                "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
                "max_tokens": 450,
                "temperature": 0.3,
            }
            req = Request(
                endpoints[prov],
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                method="POST",
            )
            with urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8"))
            return (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip(), None

        if prov == "anthropic":
            payload = {
                "model": model or "claude-3-5-sonnet-latest",
                "max_tokens": 450,
                "system": sys_msg,
                "messages": [{"role": "user", "content": user_msg}],
            }
            req = Request(
                "https://api.anthropic.com/v1/messages",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-api-key": token, "anthropic-version": "2023-06-01"},
                method="POST",
            )
            with urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8"))
            parts = [c.get("text", "") for c in data.get("content", []) if c.get("type") == "text"]
            return "\n".join(parts).strip(), None

        if prov == "gemini":
            candidates = [model or "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-2.5-flash"]
            tried = []
            last_err = None
            for gmodel in candidates:
                if not gmodel or gmodel in tried:
                    continue
                tried.append(gmodel)
                payload = {"contents": [{"parts": [{"text": f"{sys_msg}\n\n{user_msg}"}]}]}
                req = Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{gmodel}:generateContent?key={token}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urlopen(req, timeout=25) as r:
                        data = json.loads(r.read().decode("utf-8"))
                    parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    return "\n".join(p.get("text", "") for p in parts).strip(), None
                except HTTPError as he:
                    last_err = he
                    if he.code != 404:
                        raise
            if last_err:
                raise last_err
    except HTTPError as e:
        return None, f"{prov} API HTTP {e.code}"
    except (URLError, OSError, ValueError) as e:
        return None, f"{prov} error: {e}"
    return None, None


def _humanize_issue(title, hint=""):
    """Converts raw technical QA findings into plain-English title, impact, and fix."""
    raw = str(title or "").strip()
    low = raw.lower()
    if "content security policy" in low or "violates the following co" in low or "csp" in low:
        return (
            "Third-party script blocked by Content Security Policy (CSP)",
            "The browser blocked an external script because the site's security policy doesn't allow it.",
            "Add the script domain to your CSP script-src header, or remove the unused script.",
        )
    if "status of 403" in low or "http 403" in low:
        return (
            "Server blocked a resource request (HTTP 403 Forbidden)",
            "An asset or API call was denied access by the server.",
            "Check file/API permissions, CORS headers, or bot-protection rules.",
        )
    if "status of 404" in low or "http 404" in low:
        return (
            "Missing page resource (HTTP 404 Not Found)",
            "A file, image, or endpoint could not be found on the server.",
            "Fix the broken URL or restore the missing asset.",
        )
    if "status of 5" in low or "http 5" in low:
        return (
            "Backend server error (HTTP 5xx)",
            "The server returned an internal error during page load.",
            "Inspect backend logs and fix the failing endpoint.",
        )
    if "touch target" in low:
        return (
            "Buttons or links too small for touchscreens (< 24px)",
            "Users on phones and tablets may struggle to tap small controls accurately.",
            "Increase clickable padding/size to at least 24×24 px (44×44 px recommended).",
        )
    if "horizontal overflow" in low or "overflow" in low:
        return (
            "Horizontal layout overflow (sideways scrolling)",
            "Content extends past the screen edge, causing awkward sideways scrolling.",
            "Constrain wide elements with max-width: 100% and responsive CSS.",
        )
    if "broken image" in low:
        return (
            "Broken image(s) failed to load",
            "One or more images appear broken instead of displaying.",
            "Verify image paths, CDN availability, and permissions.",
        )
    if "noopener" in low or "tabnab" in low:
        return (
            "External links missing rel='noopener' security attribute",
            "Links opening in a new tab without rel='noopener' pose a tabnabbing risk.",
            "Add rel='noopener noreferrer' to all target='_blank' links.",
        )
    clean = re.sub(r"^\[[^\]]+\]\s*", "", raw)
    if len(clean) > 95:
        clean = clean[:92].rsplit(" ", 1)[0] + "…"
    return (clean, "Detected during automated multi-device browser inspection.", hint or "Inspect the attached screenshot in the full report.")


def format_chat_summary(rdata, target_url="", actions=None, theme="dark", locale="en-US", is_current_summary=False):
    """Formats QA findings into a deduplicated, plain-English summary anyone can understand."""
    s = rdata["summary"]
    findings = rdata.get("findings") or []
    sev_badge = {"blocker": "🚨 Critical", "major": "🔴 High", "minor": "🟡 Medium", "cosmetic": "🔵 Low"}
    sev_rank = {"blocker": 0, "major": 1, "minor": 2, "cosmetic": 3}

    grouped = {}
    for f in findings:
        headline, impact, fix = _humanize_issue(f.get("title", ""), f.get("hint", ""))
        sev = f.get("severity", "minor")
        key = (sev, headline)
        if key not in grouped:
            grouped[key] = {"sev": sev, "headline": headline, "impact": impact, "fix": fix, "devices": []}
        dev = f.get("device") or "Screen"
        if dev not in grouped[key]["devices"]:
            grouped[key]["devices"].append(dev)

    items = sorted(grouped.values(), key=lambda x: (sev_rank.get(x["sev"], 9), -len(x["devices"])))
    act_str = f" · Actions: {', '.join(a['type'] + ' ' + a['target'] for a in actions)}" if actions else ""
    header_target = target_url or rdata.get("appName") or "App"
    title_line = f"📋 Current Run Summary — {header_target}" if is_current_summary else f"✅ QA Test Complete — {header_target}"
    lines = [
        title_line,
        f"📊 Health Score: {rdata['score']}/100 (Grade {rdata['grade']}) · {s['devices']} screens tested · {len(items)} unique issue(s) ({s['totalFindings']} total){act_str}",
        f"🎨 Theme: {theme} · 🌐 Locale: {locale}",
    ]
    if not items:
        lines.append("\n🎉 No issues found! Everything rendered cleanly across all tested screens.")
    else:
        lines.append("\n📋 Plain-English Findings:")
        for idx, it in enumerate(items[:6], start=1):
            devs = it["devices"]
            dev_preview = ", ".join(devs[:3]) + (f" (+{len(devs) - 3} more)" if len(devs) > 3 else "")
            lines.append(
                f"{idx}. {sev_badge.get(it['sev'], '🟡 Medium')} — {it['headline']}\n"
                f"   • Affected: {len(devs)} screen(s): {dev_preview}\n"
                f"   • Why it matters: {it['impact']}\n"
                f"   • How to fix: {it['fix']}"
            )
        if len(items) > 6:
            lines.append(f"\n…and {len(items) - 6} more issue type(s) in the full report.")
    lines.append("\n👇 Click '📊 Open Full Report' below for the 12-section bug tickets with screenshots inside each bug.")
    return "\n".join(lines)


def handle_chat(
    prompt,
    app_path="",
    selected_url="",
    screens=None,
    theme="dark",
    provider="huggingface",
    hf_model="",
    hf_token="",
    app_loader=None,
    current_run=None,
    on_progress=None,
):
    """Processes a user chat prompt, executes tests across matched/custom devices, and enriches with AI."""
    text = (prompt or "").strip()
    if not text:
        return {"ok": False, "reply": "Type a prompt, e.g. 'Test https://nerja.ai on iPhone and Desktop'."}

    token = (hf_token or os.environ.get("HF_TOKEN") or "").strip()
    prov = (provider or "huggingface").strip().lower()
    model = (hf_model or HF_MODELS[0]["id"]).strip()

    # 0. Question about the currently loaded run (no new URL/test requested)
    is_add_cmd = bool(re.match(r"^/add\b", text, re.I))
    clean_text = re.sub(r"^/add\b\s*", "", text, flags=re.I).strip() or text
    low = clean_text.lower()
    urls = URL_RE.findall(clean_text)
    is_full_test = is_add_cmd or any(k in low for k in ("test fully", "full test", "full qa", "all scenario", "all device", "mindset", "hacker", "developer"))
    wants_run = bool(urls) or is_full_test or any(k in low for k in ("test ", "run ", "check ", "open ", "scroll", "click "))
    asks_about_current = any(k in low for k in ("what bug", "finding", "summary", "explain", "how to fix", "score")) and not urls and not is_full_test and current_run
    if asks_about_current:
        rdata = report.build_report_data(current_run)
        s = rdata["summary"]
        issues = "\n".join(f"• [{f['severity'].upper()}] {f['title']} ({f['device']}) — Fix: {f['hint']}" for f in rdata["findings"][:6])
        telemetry = f"Current Run: {rdata['appName']}\nScore: {rdata['score']}/100 ({rdata['grade']})\nFindings:\n{issues or 'None'}"
        ai_note, _ = call_ai(clean_text, prov, model, token, telemetry)
        reply = format_chat_summary(rdata, target_url=rdata["appName"], theme=theme, is_current_summary=True)
        if ai_note:
            reply += f"\n\n🤖 {prov.title()} ({model}):\n{ai_note}"
        return {"ok": True, "reply": reply, "runLoaded": False, "reportUrl": "/api/report.html"}

    path_match = re.search(r"([^\s\"']+\.(?:apk|ipa|app|zip))", text, re.I)
    resolved_app = (path_match.group(1) if path_match else app_path).strip()
    app_kw = bool(re.search(r"\b(?:apk|ipa|android app|ios app|uploaded|mobile app)\b", low))
    wants_app = bool(path_match) or (bool(resolved_app) and app_kw and not urls)

    current_page_url = ""
    if current_run and not urls and not selected_url:
        for p in (current_run.get("personas") or []):
            for sc in (p.get("screens") or {}).values():
                if sc.get("pageUrl") and URL_RE.match(str(sc["pageUrl"])):
                    current_page_url = str(sc["pageUrl"])
                    break
            if current_page_url:
                break

    target_url = urls[0] if urls else (
        "" if wants_app else (
            selected_url.strip() if selected_url and URL_RE.match(selected_url.strip()) and wants_run
            else (current_page_url if current_page_url and wants_run else "")
        )
    )

    # 1. Website / URL testing (with optional multi-step actions + multi-mindset full suite)
    if target_url and not wants_app:
        chosen_screens = pick_screens_from_prompt(clean_text, fallback_screens=screens)
        actions = pick_actions_from_prompt(clean_text)
        if is_full_test:
            # Assign all 4 mindsets (User, QA Tester, Hacker, Developer) across separate devices/screens
            chosen_screens = [
                {**s, "mindset": mindsets.MINDSETS[i % len(mindsets.MINDSETS)]}
                for i, s in enumerate(chosen_screens)
            ]
            if not actions:
                actions = [{"type": "scroll", "target": "down"}]
        run_theme = "light" if "light" in low else ("dark" if "dark" in low else theme)
        run_locale = pick_locale_from_prompt(clean_text)
        run_browser = "firefox" if "firefox" in low else ("webkit" if any(k in low for k in ("safari", "webkit")) else "chromium")
        run_dir = live_test.run_screen_test(
            target_url,
            chosen_screens,
            theme=run_theme,
            locale=run_locale,
            actions=actions,
            on_progress=on_progress,
            browser=run_browser,
            explore=is_full_test,
        )
        run_data = app_loader([run_dir]) if app_loader else {"run": run_dir.name, "personas": []}
        rdata = report.build_report_data(run_data)
        (run_dir / "report.json").write_text(json.dumps(rdata, indent=2), encoding="utf-8")
        (run_dir / "report.html").write_text(report.render_report_html(rdata), encoding="utf-8")

        s = rdata["summary"]
        dev_names = ", ".join(s_item.get("label") or BY_ID[s_item["id"]]["name"] for s_item in chosen_screens)
        act_str = f" · Actions: {', '.join(a['type'] + ' ' + a['target'] for a in actions)}" if actions else ""
        top_issues = "\n".join(f"• [{f['severity'].upper()}] {f['title']} ({f['device']})" for f in rdata["findings"][:6])
        telemetry = (
            f"URL: {target_url}\nDevices ({s['devices']}): {dev_names}{act_str}\nTheme: {run_theme} · Locale: {run_locale}\n"
            f"Health Score: {rdata['score']}/100 ({rdata['grade']})\nFindings ({s['totalFindings']}):\n{top_issues or 'None'}"
        )
        ai_note, ai_err = call_ai(text, prov, model, token, telemetry)
        reply = format_chat_summary(rdata, target_url=target_url, actions=actions, theme=run_theme, locale=run_locale)
        if ai_note:
            reply += f"\n\n🤖 {prov.title()} ({model}):\n{ai_note}"
        elif ai_err:
            reply += f"\n\n({ai_err} — showing local Playwright results)"
        return {
            "ok": True,
            "reply": reply,
            "runDir": str(run_dir),
            "runLoaded": True,
            "appliedUrl": target_url,
            "appliedScreens": chosen_screens,
            "appliedTheme": run_theme,
            "appliedLocale": run_locale,
            "score": rdata["score"],
            "grade": rdata["grade"],
            "reportUrl": "/api/report.html",
        }

    # 2. Mobile App (.apk / .ipa) testing
    if resolved_app or any(k in text.lower() for k in ("apk", "ipa", "android", "ios", "app")):
        import zipfile
        if resolved_app and re.match(r"^https?://", resolved_app, re.I):
            try:
                up_dir = ROOT / "runs" / "uploads"
                up_dir.mkdir(parents=True, exist_ok=True)
                fname = re.sub(r"[^A-Za-z0-9._-]+", "_", resolved_app.split("/")[-1].split("?")[0]) or "app.apk"
                dest = up_dir / fname
                with urlopen(Request(resolved_app, headers={"User-Agent": "BugArcade/1.0"}), timeout=20) as r:
                    dest.write_bytes(r.read())
                resolved_app = str(dest)
            except Exception:
                pass

        p = Path(resolved_app) if resolved_app else None
        exists = bool(p and p.exists())
        size_kb = round(p.stat().st_size / 1024) if exists and p.is_file() else 0
        pkg_info = []
        app_issues = []
        is_ios = resolved_app.lower().endswith((".ipa", ".app"))
        if exists and p.is_file() and zipfile.is_zipfile(p):
            try:
                with zipfile.ZipFile(p, "r") as zf:
                    names = zf.namelist()
                    pkg_info.append(f"{len(names)} archive entries")
                    if not is_ios:
                        if "AndroidManifest.xml" not in names:
                            app_issues.append({"title": "Missing AndroidManifest.xml in APK archive", "severity": "blocker", "screens": ["01"]})
                        if not any(n.startswith("lib/arm64-v8a/") for n in names) and any(n.startswith("lib/") for n in names):
                            app_issues.append({"title": "APK includes native libs without 64-bit arm64-v8a ABI (Google Play requirement)", "severity": "major", "screens": ["01"]})
                        if size_kb > 153600:
                            app_issues.append({"title": f"APK size ({round(size_kb / 1024)} MB) exceeds 150 MB Google Play APK limit — use Android App Bundle (.aab)", "severity": "major", "screens": ["01"]})
                        dex_count = sum(1 for n in names if n.startswith("classes") and n.endswith(".dex"))
                        if dex_count:
                            pkg_info.append(f"{dex_count} DEX file(s)")
                    else:
                        if not any(n.endswith("Info.plist") for n in names):
                            app_issues.append({"title": "Missing Info.plist in iOS IPA/App bundle", "severity": "blocker", "screens": ["01"]})
            except Exception:
                pass
        elif exists and p.is_file():
            pkg_info.append("Binary/Non-ZIP file")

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
        xcrun = shutil.which("xcrun")
        ios_out = "No iOS Simulator booted."
        if xcrun:
            try:
                res = subprocess.run([xcrun, "simctl", "list", "devices", "booted"], capture_output=True, text=True, timeout=3)
                booted = [l.strip() for l in res.stdout.splitlines() if "(Booted)" in l]
                if booted:
                    ios_out = f"Booted iOS Simulators: {len(booted)}"
            except Exception:
                pass

        report_url = None
        if exists and app_loader:
            from datetime import datetime, timezone
            run_dir = ROOT / "runs" / f"app-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
            pdir = run_dir / ("ios-app" if is_ios else "android-app")
            pdir.mkdir(parents=True, exist_ok=True)
            (run_dir / "demo.json").write_text(json.dumps({"name": p.name, "url": str(p)}), encoding="utf-8")
            (pdir / "findings.json").write_text(json.dumps({"issues": app_issues}, ensure_ascii=False), encoding="utf-8")
            svg_lines = [
                f"<svg xmlns='http://www.w3.org/2000/svg' width='402' height='874' viewBox='0 0 402 874'>",
                "<rect width='402' height='874' fill='#141126'/>",
                "<rect x='18' y='24' width='366' height='826' rx='16' fill='#1d1836' stroke='#73e65c' stroke-width='3'/>",
                f"<text x='36' y='74' fill='#73e65c' font-family='monospace' font-size='18' font-weight='bold'>BUGARCADE MOBILE AUDIT</text>",
                f"<text x='36' y='112' fill='#ffffff' font-family='sans-serif' font-size='16' font-weight='bold'>{p.name[:34]}</text>",
                f"<text x='36' y='142' fill='#b6b0d6' font-family='monospace' font-size='13'>Size: {round(size_kb / 1024, 1)} MB · {'iOS' if is_ios else 'Android'}</text>",
                f"<text x='36' y='170' fill='#b6b0d6' font-family='monospace' font-size='12'>{', '.join(pkg_info)[:44]}</text>",
                f"<text x='36' y='220' fill='#ffd166' font-family='monospace' font-size='14'>Findings: {len(app_issues)}</text>",
            ]
            for idx_i, iss in enumerate(app_issues[:8]):
                svg_lines.append(f"<text x='36' y='{256 + idx_i * 34}' fill='#ff8a8a' font-family='sans-serif' font-size='12'>• {iss['title'][:46]}</text>")
            if not app_issues:
                svg_lines.append("<text x='36' y='260' fill='#48d597' font-family='sans-serif' font-size='14'>✓ Package archive passed static checks</text>")
            svg_lines.append("</svg>")
            (pdir / "01.svg").write_text("\n".join(svg_lines), encoding="utf-8")
            (pdir / "01.json").write_text(json.dumps({"title": p.name, "elements": []}, ensure_ascii=False), encoding="utf-8")
            (pdir / "trace.json").write_text(json.dumps({
                "schema": "ecr/0.1",
                "app": {"id": p.name, "platform": "ios" if is_ios else "android"},
                "persona": {"id": "BugArcade Mobile AI", "locale": "en-US", "context": {"device": "iPhone 16 Pro" if is_ios else "Galaxy S25 Ultra", "platform": "ios" if is_ios else "android", "form": "mobile"}},
                "steps": [{"id": "s1", "action": {"type": "launchApp"}, "evidence": {"screen": "01", "size": [402, 874]}}],
            }, indent=2), encoding="utf-8")
            rdata = report.build_report_data(app_loader([run_dir]))
            (run_dir / "report.json").write_text(json.dumps(rdata, indent=2), encoding="utf-8")
            (run_dir / "report.html").write_text(report.render_report_html(rdata), encoding="utf-8")
            report_url = "/api/report.html"

        telemetry = f"App path: {resolved_app or 'none'}\nExists: {exists} ({size_kb} KB)\nPackage: {', '.join(pkg_info) or 'n/a'}\nADB: {devices_out}\niOS: {ios_out}\nIssues: {len(app_issues)}\n"
        ai_note, _ = call_ai(text, prov, model, token, telemetry)
        reply = (
            f"📱 App Target: {resolved_app or '(not uploaded yet)'}\n"
            f"• Status: {'Ready on disk (' + str(size_kb) + ' KB' + (', ' + ', '.join(pkg_info) if pkg_info else '') + ')' if exists else 'Not found locally'}\n"
            f"• Android: {devices_out}\n"
            f"• iOS: {ios_out}\n"
            f"• Package Audit: {len(app_issues)} issue(s) found"
        )
        if ai_note:
            reply += f"\n\n🤖 {prov.title()} ({model}) AI Analysis:\n{ai_note}"
        return {"ok": True, "reply": reply, "runLoaded": bool(report_url), "runDir": str(run_dir) if report_url else "", "reportUrl": report_url, "appliedAppPath": resolved_app}

    # 3. General QA / AI conversation
    ai_note, _ = call_ai(text, prov, model, token, f"Active URL: {selected_url or 'none'} · Provider: {prov} · Model: {model}")
    return {
        "ok": True,
        "reply": ai_note or (
            "Setup is ready! Try prompts like:\n"
            "• \"Test https://nerja.ai on all samsung and 1600x900 in light mode\"\n"
            "• \"Test https://arcade.sqatesting.com on iphone and macbook in french\"\n"
            "• Or upload an .apk / .ipa in App Testing and ask me to check it."
        ),
        "runLoaded": False,
    }
