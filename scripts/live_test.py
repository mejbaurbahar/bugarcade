"""Live multi-screen web tester invoked from the dashboard or CLI by any AI/user.

Launches Playwright for each selected screen profile (Mobile, Tablet, Laptop, Desktop, Custom),
captures screenshots, DOM interactive elements, accessibility checks, overflow checks, and
console/network errors, and writes a standard run folder (`runs/live-<timestamp>/`) plus
`report.html` and `report.json`.
"""
import argparse
import contextlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "web"))

import a11y  # noqa: E402
from devices import BY_ID, DEVICES  # noqa: E402
import mindsets  # noqa: E402
from page_js import ELEMENTS_JS  # noqa: E402
import security_guard  # noqa: E402
import visual_diff  # noqa: E402


def slug(text):
    return re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-") or "screen"


def _capture_step(page, pdir, nn, url, w, h, errors, http_errors, load_err=None, mindset=None):
    png_path = pdir / f"{nn}.png"
    page.screenshot(path=str(png_path), scale="css", timeout=30000)
    state = page.evaluate(ELEMENTS_JS)
    overflow = page.evaluate("""() => {
        const htmlOx = getComputedStyle(document.documentElement).overflowX;
        const bodyOx = document.body ? getComputedStyle(document.body).overflowX : 'visible';
        const clipped = (htmlOx === 'hidden' || htmlOx === 'clip' || bodyOx === 'hidden' || bodyOx === 'clip');
        return { sw: document.documentElement.scrollWidth, iw: window.innerWidth, clipped };
    }""")
    title = (page.title() or url)[:80]
    raw_els = state.get("elements", [])
    dash_els = []
    for el in raw_els:
        name = (el.get("name") or el.get("value") or "").strip()
        if not name:
            continue
        x1, y1 = int(round(el["x"])), int(round(el["y"]))
        x2, y2 = int(round(el["x"] + el["w"])), int(round(el["y"] + el["h"]))
        dash_els.append({
            "label": name[:120],
            "id": "",
            "bounds": [x1, y1, x2, y2],
            "clickable": el.get("kind") in ("button", "field"),
            "selected": False,
        })
    (pdir / f"{nn}.json").write_text(
        json.dumps({"title": title, "url": page.url or url, "elements": dash_els}, ensure_ascii=False),
        encoding="utf-8",
    )
    issues = []
    if load_err:
        issues.append({"title": f"Page failed to load cleanly: {load_err}", "severity": "blocker", "screens": [nn], "ruleId": "NET-LOAD-01", "selector": "document", "confidence": 1.0, "verificationStatus": "Confirmed"})
    if not overflow["clipped"] and max(overflow["sw"], overflow["iw"]) > w + 2:
        actual_w = max(overflow["sw"], overflow["iw"])
        issues.append({
            "title": f"Horizontal overflow detected ({actual_w}px content on {w}px viewport)",
            "severity": "major",
            "screens": [nn],
            "ruleId": "LAYOUT-OVERFLOW-01",
            "selector": "html",
            "confidence": 0.98,
            "verificationStatus": "Confirmed",
        })
    a11y_line = a11y.web(raw_els, w, h)
    if a11y_line:
        issues.append({"title": a11y_line, "severity": "minor", "screens": [nn], "ruleId": "A11Y-TOUCH-01", "selector": "button, a", "confidence": 0.95, "verificationStatus": "Confirmed"})
    with contextlib.suppress(Exception):
        vdiff = visual_diff.compare_or_save_baseline(url, pdir.name, nn, png_path, load_err=load_err)
        if vdiff.get("regression"):
            issues.append({
                "title": f"[Visual Regression] {vdiff['diffPct']}% pixel change vs baseline on {pdir.name}",
                "severity": "major",
                "screens": [nn],
                "ruleId": "VIS-DIFF-01",
                "selector": "viewport",
                "confidence": 0.92,
                "verificationStatus": "Confirmed",
            })

    # Deduplicate errors and suppress generic Chromium console duplicates when HTTP status is already recorded
    seen_msgs = set()
    has_http = bool(http_errors)
    for msg in errors:
        if has_http and "Failed to load resource: the server responded with a status of" in msg:
            continue
        short = msg[:160]
        if short not in seen_msgs:
            seen_msgs.add(short)
            issues.append({"title": short, "severity": "major", "screens": [nn], "ruleId": "JS-CONSOLE-01", "selector": "console", "confidence": 0.95, "verificationStatus": "Confirmed"})
            if len(seen_msgs) >= 5:
                break
    seen_http = set()
    for msg in http_errors:
        short = msg[:160]
        if short not in seen_http:
            seen_http.add(short)
            issues.append({"title": short, "severity": "minor", "screens": [nn], "ruleId": "NET-HTTP-01", "selector": "network", "confidence": 0.98, "verificationStatus": "Confirmed"})
            if len(seen_http) >= 5:
                break
    if mindset:
        with contextlib.suppress(Exception):
            issues.extend(mindsets.audit_page(page, mindset, nn))
    errors.clear()
    http_errors.clear()
    return issues


def run_screen_test(url, screens, theme="dark", locale="en-US", runs_dir=None, actions=None, on_progress=None, browser="chromium", explore=False, allow_local=None):
    """Captures one or more screen profiles on `url` and returns the created run Path."""
    url = security_guard.validate_target_url(url, allow_local=allow_local)
    parsed = urlsplit(url)
    if not screens:
        raise ValueError("Select at least one screen to test")

    from playwright.sync_api import sync_playwright

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    base_runs = Path(runs_dir) if runs_dir else (ROOT / "runs")
    run_dir = base_runs / f"live-{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)
    app_name = parsed.netloc
    (run_dir / "demo.json").write_text(json.dumps({"name": app_name, "url": url}), encoding="utf-8")
    manifest = {"url": url, "status": "running", "startedAt": ts, "browser": browser, "devices": len(screens)}
    (run_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Pre-compute device metadata so live progress UI can display the full queue immediately
    planned = []
    used_pids = set()
    for idx, item in enumerate(screens):
        preset = BY_ID.get(item.get("id", ""), {})
        w = int(item.get("w") or preset.get("w") or 1440)
        h = int(item.get("h") or preset.get("h") or 900)
        form = item.get("form") or preset.get("form") or ("desktop" if w >= 900 and w > h else "mobile")
        brand = item.get("brand") or preset.get("brand") or ""
        base_name = item.get("label") or preset.get("name") or f"{form.title()} {w}×{h}"
        m_role = item.get("mindset")
        label = f"{brand} {base_name}".strip() if brand and brand.lower() not in base_name.lower() else base_name
        if m_role:
            label = f"{mindsets.MINDSET_LABELS.get(m_role, m_role)} · {label}"
        pid = slug((f"{m_role}-" if m_role else "") + (item.get("id") or f"{form}-{w}x{h}"))
        if pid in used_pids:
            pid = f"{pid}-{idx + 1}"
        used_pids.add(pid)
        planned.append({
            "idx": idx, "pid": pid, "label": label, "w": w, "h": h,
            "form": form, "brand": brand, "mindset": m_role, "preset": preset,
            "browser": (item.get("browser") or browser or "chromium").lower(),
            "status": "queued", "step": "Queued", "issues": 0, "latestScreen": "",
        })

    def emit(current_idx=-1, step_msg="Starting browser..."):
        if not on_progress:
            return
        done_count = sum(1 for p in planned if p["status"] == "done")
        cur = planned[current_idx] if 0 <= current_idx < len(planned) else None
        on_progress({
            "active": True,
            "url": url,
            "runDir": str(run_dir),
            "total": len(planned),
            "completed": done_count,
            "currentDevice": cur["label"] if cur else "",
            "currentKey": cur["pid"] if cur else "",
            "currentStep": step_msg,
            "devices": [
                {
                    "key": p["pid"], "label": p["label"], "w": p["w"], "h": p["h"],
                    "form": p["form"], "mindset": p["mindset"] or "",
                    "status": p["status"], "step": p["step"],
                    "issues": p["issues"], "latestScreen": p["latestScreen"],
                }
                for p in planned
            ],
        })

    emit(-1, "Launching Playwright browser...")
    with sync_playwright() as pw:
        browsers = {}
        def get_browser(eng):
            key = eng if eng in ("chromium", "firefox", "webkit") else "chromium"
            if key not in browsers:
                try:
                    browsers[key] = getattr(pw, key).launch(headless=True)
                except Exception:
                    if "chromium" not in browsers:
                        browsers["chromium"] = pw.chromium.launch(headless=True)
                    return browsers["chromium"], "chromium"
            return browsers[key], key

        try:
            for plan in planned:
                idx = plan["idx"]
                pid = plan["pid"]
                label = plan["label"]
                w, h = plan["w"], plan["h"]
                form, brand, m_role, preset = plan["form"], plan["brand"], plan["mindset"], plan["preset"]
                browser, actual_eng = get_browser(plan["browser"])
                pdir = run_dir / pid
                pdir.mkdir(parents=True, exist_ok=True)
                plan["status"] = "running"
                plan["step"] = f"Opening {url}..."
                emit(idx, f"Opening {url} on {label}...")

                has_touch = form in ("mobile", "tablet")
                is_mobile = form == "mobile"
                ctx_opts = {
                    "viewport": {"width": w, "height": h},
                    "locale": locale or "en-US",
                    "color_scheme": theme if theme in ("light", "dark") else "dark",
                    "has_touch": has_touch,
                    "is_mobile": is_mobile,
                }
                if preset.get("emulate") in pw.devices:
                    dev = dict(pw.devices[preset["emulate"]])
                    dev.pop("default_browser_type", None)
                    dev["viewport"] = {"width": w, "height": h}
                    dev["has_touch"] = has_touch
                    dev["is_mobile"] = is_mobile
                    ctx_opts.update(dev)

                context = browser.new_context(**ctx_opts)
                page = context.new_page()
                errors, http_errors = [], []
                page.on("pageerror", lambda e: errors.append(f"Page error: {e}"))
                page.on("console", lambda m: m.type == "error" and errors.append(f"Console error: {m.text}"))
                page.on("response", lambda r: r.status >= 400 and http_errors.append(f"HTTP {r.status} on {r.url}"))

                load_err = None
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    with contextlib.suppress(Exception):
                        page.wait_for_load_state("networkidle", timeout=4000)
                    page.wait_for_timeout(500)
                except Exception as e:
                    load_err = str(e).splitlines()[0][:200]

                issues = _capture_step(page, pdir, "01", url, w, h, errors, http_errors, load_err, mindset=m_role)
                steps = [{"id": "s1", "action": {"type": "launchApp"}, "evidence": {"screen": "01", "size": [w, h]}}]
                plan["latestScreen"] = "01"
                plan["issues"] = len(issues)
                plan["step"] = "Captured initial screen & running audits..."
                emit(idx, f"Captured screen 01 on {label} ({len(issues)} issue(s))")

                for a_idx, act in enumerate(actions or [], start=2):
                    nn = f"{a_idx:02d}"
                    atype = act.get("type")
                    target = act.get("target") or ""
                    plan["step"] = f"Running {atype} {target}..."
                    emit(idx, f"Running {atype} {target} on {label}...")
                    try:
                        if atype == "scroll":
                            dy = round(h * 0.75) * (-1 if target == "up" else 1)
                            page.mouse.wheel(0, dy) if not has_touch else page.evaluate(f"window.scrollBy(0, {dy})")
                            page.wait_for_timeout(500)
                            steps.append({"id": f"s{a_idx}", "action": {"type": "scroll", "direction": target or "down"}, "evidence": {"screen": nn, "size": [w, h]}})
                        elif atype == "click" and target:
                            loc = page.get_by_text(target, exact=False).first
                            loc.click(timeout=5000)
                            with contextlib.suppress(Exception):
                                page.wait_for_load_state("domcontentloaded", timeout=5000)
                            page.wait_for_timeout(600)
                            steps.append({"id": f"s{a_idx}", "action": {"type": "tapOn", "target": {"text": target}}, "evidence": {"screen": nn, "size": [w, h]}})
                        elif atype == "type" and target:
                            inp = page.locator("input:visible, textarea:visible").first
                            inp.fill(target, timeout=4000)
                            page.wait_for_timeout(400)
                            steps.append({"id": f"s{a_idx}", "action": {"type": "inputText", "target": {"text": target}}, "evidence": {"screen": nn, "size": [w, h]}})
                        else:
                            continue
                        issues.extend(_capture_step(page, pdir, nn, url, w, h, errors, http_errors, mindset=m_role))
                        plan["latestScreen"] = nn
                        plan["issues"] = len(issues)
                    except Exception as e:
                        issues.append({"title": f"Action '{atype} {target}' failed: {str(e).splitlines()[0][:120]}", "severity": "major", "screens": [steps[-1]["evidence"]["screen"]]})

                # State-aware autonomous exploration when explore=True (avoids duplicate DOM states)
                if explore:
                    try:
                        def _state_sig():
                            return page.evaluate("() => location.href + '|' + document.querySelectorAll('*').length + '|' + (document.title || '') + '|' + (document.body?.innerText?.slice(0, 180) || '')")
                        seen_states = {_state_sig()}
                        candidates = page.evaluate("""() => {
                            const seen = new Set([location.href]);
                            const out = [];
                            for (const a of document.querySelectorAll('a[href]')) {
                                const txt = (a.innerText || '').trim().replace(/\\s+/g, ' ');
                                if (!txt || txt.length > 40) continue;
                                if (/log\\s*out|sign\\s*out|delete|remove/i.test(txt)) continue;
                                const cs = getComputedStyle(a);
                                const r = a.getBoundingClientRect();
                                if (cs.display === 'none' || cs.visibility === 'hidden' || r.width < 10 || r.height < 10) continue;
                                let u;
                                try { u = new URL(a.href, location.href); } catch { continue; }
                                if (u.origin !== location.origin || !/^https?:$/.test(u.protocol)) continue;
                                if (seen.has(u.href) || u.pathname === location.pathname && u.hash) continue;
                                seen.add(u.href);
                                out.push({ kind: 'href', text: txt, href: u.href });
                                if (out.length >= 2) break;
                            }
                            if (out.length < 2) {
                                for (const b of document.querySelectorAll('[role="tab"]:not([aria-selected="true"]), button[aria-expanded="false"]')) {
                                    const txt = (b.innerText || '').trim().replace(/\\s+/g, ' ');
                                    if (!txt || txt.length > 36) continue;
                                    const cs = getComputedStyle(b);
                                    const r = b.getBoundingClientRect();
                                    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width < 10 || r.height < 10) continue;
                                    out.push({ kind: 'state', text: txt });
                                    if (out.length >= 3) break;
                                }
                            }
                            return out;
                        }""")
                        for cand in (candidates or []):
                            nn = f"{len(steps) + 1:02d}"
                            plan["step"] = f"Exploring '{cand['text']}'..."
                            emit(idx, f"Exploring '{cand['text']}' on {label}...")
                            try:
                                if cand.get("kind") == "href":
                                    page.goto(cand["href"], wait_until="domcontentloaded", timeout=15000)
                                    with contextlib.suppress(Exception):
                                        page.wait_for_load_state("networkidle", timeout=2500)
                                    page.wait_for_timeout(350)
                                    target_url_step = cand["href"]
                                else:
                                    page.get_by_text(cand["text"], exact=False).first.click(timeout=4000)
                                    page.wait_for_timeout(400)
                                    target_url_step = page.url or url
                                sig = _state_sig()
                                if sig in seen_states:
                                    continue
                                seen_states.add(sig)
                                steps.append({"id": f"s{len(steps) + 1}", "action": {"type": "tapOn", "target": {"text": cand["text"]}}, "evidence": {"screen": nn, "size": [w, h]}})
                                issues.extend(_capture_step(page, pdir, nn, target_url_step, w, h, errors, http_errors, mindset=m_role))
                                plan["latestScreen"] = nn
                                plan["issues"] = len(issues)
                            except Exception:
                                pass
                    except Exception:
                        pass

                context.close()
                (pdir / "findings.json").write_text(json.dumps({"issues": issues}, ensure_ascii=False), encoding="utf-8")

                trace = {
                    "schema": "ecr/0.1",
                    "app": {"id": app_name, "platform": "web"},
                    "persona": {
                        "id": label,
                        "locale": locale or "en-US",
                        "context": {"device": label, "platform": "web", "form": form, "brand": brand},
                    },
                    "steps": steps,
                }
                (pdir / "trace.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
                plan["status"] = "done"
                plan["issues"] = len(issues)
                plan["step"] = f"Done ({len(issues)} issue{'s' if len(issues) != 1 else ''})"
                emit(idx, f"Completed {label} ({len(issues)} issue(s))")
            manifest["status"] = "completed"
        except Exception as exc:
            manifest["status"] = "crashed"
            manifest["error"] = repr(exc)
            raise
        finally:
            manifest["finishedAt"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            with contextlib.suppress(Exception):
                (run_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            for b in browsers.values():
                with contextlib.suppress(Exception):
                    b.close()

    return run_dir


def main(argv=None):
    parser = argparse.ArgumentParser(description="Test a URL across Mobile, Tablet, Laptop, and Desktop devices.")
    parser.add_argument("--url", help="Target http(s) URL to test")
    parser.add_argument("--devices", default="iphone-15,galaxy-s24,ipad-air-11,macbook-air-13,desktop-fhd",
                        help="Comma-separated device IDs from scripts/devices.py, or 'all'")
    parser.add_argument("--theme", default="dark", choices=("dark", "light"))
    parser.add_argument("--locale", default="en-US")
    parser.add_argument("--list-devices", action="store_true", help="Print all available device IDs as JSON and exit")
    parser.add_argument("--report", action="store_true", help="Write report.html and report.json inside the run folder")
    args = parser.parse_args(argv)

    if args.list_devices:
        print(json.dumps(DEVICES, indent=2))
        return 0
    if not args.url:
        parser.error("--url is required unless --list-devices is set")

    ids = [d["id"] for d in DEVICES] if args.devices == "all" else [x.strip() for x in args.devices.split(",") if x.strip()]
    run_dir = run_screen_test(args.url, [{"id": i} for i in ids], theme=args.theme, locale=args.locale)
    out = {"run": str(run_dir)}
    if args.report:
        import dashboard
        import report
        run_data = dashboard.load_run([run_dir])
        rdata = report.build_report_data(run_data, folder_resolver=lambda k: dashboard.locate([run_dir], k))
        (run_dir / "report.json").write_text(json.dumps(rdata, indent=2), encoding="utf-8")
        (run_dir / "report.html").write_text(report.render_report_html(rdata), encoding="utf-8")
        out.update({"score": rdata["score"], "grade": rdata["grade"], "reportHtml": str(run_dir / "report.html")})
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
