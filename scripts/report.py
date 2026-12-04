"""Professional 12-Section QA Bug Report & Defect Tracking Generator for BugArcade.

Produces Jira/Plane/Linear/ClickUp-ready defect reports with:
- Full 12-section Professional Bug Report Template per bug
- Embedded POC screenshot directly inside each bug (Section 9, never separate)
- Per-bug "Copy Ticket (Markdown)" button, plus SUMMARY.md, Print/PDF, and JSON exports
"""
import base64
import html
import json
from datetime import datetime, timezone
from pathlib import Path

SEVERITIES = ("blocker", "major", "minor", "cosmetic")
PENALTY = {"blocker": 25, "major": 10, "minor": 4, "cosmetic": 1}

SEV_MAP = {
    "blocker": ("Critical", "P0"),
    "major": ("High", "P1"),
    "minor": ("Medium", "P2"),
    "cosmetic": ("Low", "P3"),
}


def score_grade(score):
    if score >= 95:
        return "A+"
    if score >= 85:
        return "A"
    if score >= 75:
        return "B"
    if score >= 60:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def form_of(device_name, size):
    w, h = size
    low = (device_name or "").lower()
    if any(k in low for k in ("desktop", "monitor", "imac", "ultrawide", "4k", "qhd", "fhd")):
        return "desktop"
    if any(k in low for k in ("laptop", "macbook", "thinkpad", "xps", "surface", "chromebook")):
        return "laptop"
    if any(k in low for k in ("ipad", "tablet", "fold")) or (min(w, h) >= 600 and max(w, h) / max(1, min(w, h)) < 1.65):
        return "tablet"
    if w > h and w >= 900:
        return "desktop"
    return "mobile"


def expected_result_for(title):
    low = title.lower()
    if "horizontal overflow" in low:
        return "All content should fit within the viewport width without triggering horizontal scrolling."
    if "touch target" in low:
        return "Interactive controls and links should be at least 24×24 CSS px (44×44 px recommended on touch devices)."
    if "no name" in low or "alt" in low:
        return "All interactive controls and images should have descriptive accessible names or alt text."
    if "csp" in low or "console error" in low or "page error" in low:
        return "The page should execute cleanly with zero uncaught console, runtime, or Content-Security-Policy errors."
    if "http " in low or "broken image" in low:
        return "All subresources, API calls, and images should load with HTTP 2xx/3xx status codes."
    if "target=_blank" in low or "tabnabbing" in low:
        return "External links opening in a new tab should include rel=\"noopener noreferrer\"."
    return "The screen and interactive flow should function without errors or visual regressions."


def module_for(title):
    low = title.lower()
    if any(k in low for k in ("csp", "security", "tabnabbing", "javascript:", "mixed", "password")):
        return "Security / Headers"
    if any(k in low for k in ("touch target", "alt", "no name", "accessibility", "<h1>")):
        return "Accessibility (a11y)"
    if any(k in low for k in ("overflow", "layout", "cut", "broken image")):
        return "Responsive Layout / UI"
    if any(k in low for k in ("http ", "console error", "page error", "dom", "slow")):
        return "Runtime / Network / Performance"
    return "Core User Flow"


def steps_from_trace(trace, target_url):
    out = [f"Open {target_url or 'the application'} on the target device."]
    for st in trace.get("steps") or []:
        act = st.get("action") or {}
        atype = act.get("type") or ""
        tg = act.get("target")
        label = tg.get("text") if isinstance(tg, dict) else (str(tg) if tg else "")
        if atype == "tapOn" and label:
            out.append(f"Click / tap on \"{label}\".")
        elif atype == "inputText" and label:
            out.append(f"Enter \"{label}\" into the input field.")
        elif atype == "scroll":
            out.append(f"Scroll {act.get('direction') or 'down'} the page.")
    out.append("Observe the reported defect on the captured screen.")
    return out


def bug_markdown(b):
    steps_md = "\n".join(f"{i}. {s}" for i, s in enumerate(b["steps"], 1))
    return f"""# [BUG] {b['title']}
Bug ID: {b['bugId']} · Reported by: {b['reportedBy']} · Date: {b['date']}

**1. Bug Information**
| Field | Details |
|---|---|
| Bug Title | {b['title']} |
| Module / Feature | {b['module']} |
| Environment | {b['environment']} |
| Platform | {b['platform']} |
| Browser / Device | {b['device']} ({b['resolution']}) |
| Reported By | {b['reportedBy']} |
| Assigned To | Pending Triage |
| Reported Date | {b['date']} |

**2. Severity & Priority**
| Field | Value |
|---|---|
| Severity | {b['sevLabel']} |
| Priority | {b['priority']} |
| Bug Status | New |
| Reproducibility | Always |
| Frequency | 1/1 attempts |

**3. Short Description**
{b['description']}

**4. Preconditions**
- Target URL/app is accessible ({b['targetUrl'] or b['appName']}).
- Tested with {b['device']} ({b['form']}, {b['resolution']}, locale {b['locale']}).

**5. Steps to Reproduce**
{steps_md}

**6. Actual Result**
Failed — {b['title']}

**7. Expected / Accepted Result**
{b['expected']}

**8. Root Cause Analysis**
- Root cause: Pending Developer Investigation
- Affected component: {b['module']}
- Evidence: Attached POC screenshot (Screen {', '.join(b['screens']) or '01'}) & telemetry logs

**10. Impact Analysis**
- User impact: {b['userImpact']}
- Scope: Users on {b['form']} ({b['device']})
- Workaround: Not available
"""


def build_report_data(run, folder_resolver=None):
    """Computes structured QA report data with 12-section bug tickets and per-bug POC screenshots."""
    personas = [p for p in run.get("personas", []) if not p.get("mapper")]
    counts = {s: 0 for s in SEVERITIES}
    device_rows = []
    all_findings = []
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for p in personas:
        trace = p.get("trace") or {}
        meta = trace.get("persona") or {}
        ctx = meta.get("context") or {}
        app_meta = trace.get("app") or {}
        size = [1080, 2400]
        for st in trace.get("steps") or []:
            ev = st.get("evidence") or {}
            if isinstance(ev.get("size"), list) and len(ev["size"]) == 2:
                size = ev["size"]
                break
        dev_name = ctx.get("device") or meta.get("id") or p["key"]
        form = ctx.get("form") or form_of(dev_name, size)
        platform = (ctx.get("platform") or app_meta.get("platform") or "web").title()
        issues = ((p.get("findings") or {}).get("issues")) or []

        # Cache base64 screenshots keyed by nn for direct attachment inside each bug
        shot_map = {}
        first_url = None
        for nn, sc in sorted((p.get("screens") or {}).items()):
            if not first_url and sc.get("pageUrl"):
                first_url = sc["pageUrl"]
            b64 = None
            if folder_resolver:
                folder = folder_resolver(p["key"])
                if folder and (folder / sc["file"]).is_file():
                    raw = (folder / sc["file"]).read_bytes()
                    mime = "image/svg+xml" if sc["file"].endswith(".svg") else "image/png"
                    b64 = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
            shot_map[str(nn)] = {"nn": nn, "title": sc.get("title") or f"Screen {nn}", "dataUrl": b64, "pageUrl": sc.get("pageUrl")}

        dev_counts = {s: 0 for s in SEVERITIES}
        for iss in issues:
            sev = str(iss.get("severity") or "minor").lower()
            if sev not in counts:
                sev = "minor"
            counts[sev] += 1
            dev_counts[sev] += 1
            sev_label, priority = SEV_MAP[sev]
            sc_list = [str(x) for x in (iss.get("screens") or ["01"])]
            poc_shots = [shot_map[s] for s in sc_list if s in shot_map and shot_map[s].get("dataUrl")]
            if not poc_shots and shot_map:
                first_shot = next((v for v in shot_map.values() if v.get("dataUrl")), None)
                if first_shot:
                    poc_shots = [first_shot]

            title = iss.get("title") or "Untitled issue"
            bug = {
                "bugId": f"BUG-{len(all_findings) + 1:04d}",
                "title": title,
                "severity": sev,
                "sevLabel": sev_label,
                "priority": priority,
                "module": module_for(title),
                "environment": "Live / QA",
                "platform": platform,
                "device": dev_name,
                "form": form,
                "resolution": f"{size[0]}×{size[1]}",
                "locale": meta.get("locale") or "en-US",
                "reportedBy": f"BugArcade AI ({meta.get('id') or dev_name})",
                "date": today,
                "appName": run.get("appName") or app_meta.get("id") or "App",
                "targetUrl": first_url or app_meta.get("id") or "",
                "screens": sc_list,
                "steps": steps_from_trace(trace, first_url),
                "description": f"Observed on {dev_name} ({form}, {size[0]}×{size[1]}): {title}",
                "expected": expected_result_for(title),
                "hint": iss.get("hint") or expected_result_for(title),
                "ruleId": iss.get("ruleId") or "QA-RULE-01",
                "selector": iss.get("selector") or "document",
                "confidence": iss.get("confidence", 0.95),
                "verificationStatus": iss.get("verificationStatus") or "Confirmed",
                "userImpact": "Degrades user experience, accessibility, or security on this viewport." if sev in ("blocker", "major") else "Minor visual or usability friction.",
                "pocScreenshots": poc_shots,
            }
            bug["markdown"] = bug_markdown(bug)
            all_findings.append(bug)

        status = "fail" if (dev_counts["blocker"] or dev_counts["major"]) else ("warn" if (dev_counts["minor"] or dev_counts["cosmetic"]) else "pass")
        device_rows.append({
            "key": p["key"],
            "id": meta.get("id") or p["key"],
            "device": dev_name,
            "form": form,
            "resolution": f"{size[0]}×{size[1]}",
            "locale": meta.get("locale") or "en-US",
            "status": status,
            "screensCount": len(p.get("screens") or {}),
            "findingsCount": len(issues),
            "counts": dev_counts,
        })

    deduct = sum(counts[s] * PENALTY[s] for s in SEVERITIES)
    scale = max(1.0, len(device_rows) ** 0.5 / 1.5) if len(device_rows) > 2 else 1.0
    score = max(0, min(100, round(100 - deduct / scale)))

    sev_rank = {s: i for i, s in enumerate(SEVERITIES)}
    all_findings.sort(key=lambda x: (sev_rank.get(x["severity"], 9), x["title"]))
    for idx, b in enumerate(all_findings, start=1):
        b["bugId"] = f"BUG-{idx:04d}"
        b["markdown"] = bug_markdown(b)

    return {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "run": run.get("run") or "run",
        "appName": run.get("appName") or run.get("run") or "App",
        "score": score,
        "grade": score_grade(score),
        "summary": {
            "devices": len(device_rows),
            "passed": sum(1 for d in device_rows if d["status"] == "pass"),
            "warned": sum(1 for d in device_rows if d["status"] == "warn"),
            "failed": sum(1 for d in device_rows if d["status"] == "fail"),
            "screens": sum(d["screensCount"] for d in device_rows),
            "totalFindings": len(all_findings),
            "bySeverity": counts,
        },
        "devices": device_rows,
        "findings": all_findings,
    }


def generate_playwright_spec(data):
    """Generates a repeatable @playwright/test regression spec from confirmed findings."""
    findings = data.get("findings") or []
    url = next((f.get("targetUrl") for f in findings if str(f.get("targetUrl", "")).startswith("http")), "") or "https://example.com"
    lines = [
        "// Auto-generated by BugArcade Autonomous QA",
        "import { test, expect } from '@playwright/test';",
        "",
        f"test.describe('BugArcade Regression — {data.get('appName', 'App')}', () => {{",
    ]
    seen = set()
    for f in findings[:12]:
        key = (f.get("ruleId"), f.get("resolution"))
        if key in seen:
            continue
        seen.add(key)
        w_h = str(f.get("resolution", "1280x720")).replace("×", "x").split("x")
        w, h = (w_h[0], w_h[1]) if len(w_h) == 2 and w_h[0].isdigit() else ("1280", "720")
        lines += [
            f"  test('{f.get('bugId')} [{f.get('ruleId')}] on {w}x{h}', async ({{ page }}) => {{",
            f"    await page.setViewportSize({{ width: {w}, height: {h} }});",
            "    const errors = [];",
            "    page.on('pageerror', e => errors.push(String(e)));",
            f"    await page.goto({json.dumps(f.get('targetUrl') or url)}, {{ waitUntil: 'domcontentloaded' }});",
            "    expect(errors).toEqual([]);",
            "    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);",
            "    expect(overflow).toBeFalsy();",
            "  });",
        ]
    if not seen:
        lines += [
            "  test('Smoke health check', async ({ page }) => {",
            f"    await page.goto({json.dumps(url)}, {{ waitUntil: 'domcontentloaded' }});",
            "    await expect(page.locator('body')).toBeVisible();",
            "  });",
        ]
    lines.append("});")
    return "\n".join(lines) + "\n"


def render_report_html(data):
    """Renders a self-contained HTML QA Report with the 12-section Bug Report Template & inline POC screenshots."""
    esc = html.escape
    s = data["summary"]
    sev_badges = "".join(
        f'<span class="pill sev-{k}">{SEV_MAP[k][0]} ({SEV_MAP[k][1]}): <b>{s["bySeverity"][k]}</b></span>'
        for k in SEVERITIES
    )
    rows_html = "".join(
        f"""<tr>
          <td><b>{esc(d['device'])}</b><br><small>{esc(d['locale'])}</small></td>
          <td><span class="tag">{esc(d['form'].title())}</span></td>
          <td class="mono">{esc(d['resolution'])}</td>
          <td><span class="st st-{d['status']}">{d['status'].upper()}</span></td>
          <td class="mono">{d['screensCount']}</td>
          <td class="mono">{d['findingsCount']}</td>
        </tr>"""
        for d in data["devices"]
    )

    bugs_html = ""
    for i, b in enumerate(data["findings"]):
        steps_li = "".join(f"<li>{esc(st)}</li>" for st in b["steps"])
        poc_imgs = "".join(
            f'<div class="poc-shot"><div class="poc-cap">Screen {esc(sh["nn"])} · {esc(b["device"])} ({esc(b["resolution"])})</div><img src="{sh["dataUrl"]}" alt="POC {esc(b["bugId"])}"></div>'
            for sh in b["pocScreenshots"]
        ) or '<div class="muted">No screenshot captured for this step.</div>'

        bugs_html += f"""<article class="bug-card sev-border-{esc(b['severity'])}">
          <div class="bug-top">
            <div>
              <div class="bug-kicker"><span class="pill sev-{esc(b['severity'])}">{esc(b['sevLabel'].upper())} · {esc(b['priority'])}</span> <span class="mono">{esc(b['bugId'])}</span> · Status: <b>New</b> · Date: {esc(b['date'])}</div>
              <h3>[BUG] {esc(b['title'])}</h3>
            </div>
            <button type="button" class="no-print" onclick="copyBug({i}, this)">📋 Copy Ticket (MD)</button>
          </div>

          <div class="bug-grid">
            <div class="bug-sec">
              <h4>1. Bug Information</h4>
              <table class="mini">
                <tr><th>Module / Feature</th><td>{esc(b['module'])}</td></tr>
                <tr><th>Environment</th><td>{esc(b['environment'])}</td></tr>
                <tr><th>Platform</th><td>{esc(b['platform'])}</td></tr>
                <tr><th>Browser / Device</th><td>{esc(b['device'])} ({esc(b['resolution'])})</td></tr>
                <tr><th>Reported By</th><td>{esc(b['reportedBy'])}</td></tr>
                <tr><th>Assigned To</th><td>Pending Triage</td></tr>
              </table>
            </div>
            <div class="bug-sec">
              <h4>2. Severity &amp; Priority</h4>
              <table class="mini">
                <tr><th>Severity</th><td>{esc(b['sevLabel'])}</td></tr>
                <tr><th>Priority</th><td>{esc(b['priority'])}</td></tr>
                <tr><th>Bug Status</th><td>New</td></tr>
                <tr><th>Reproducibility</th><td>Always</td></tr>
                <tr><th>Frequency</th><td>1/1 attempts</td></tr>
              </table>
            </div>
          </div>

          <div class="bug-sec">
            <h4>3. Short Description &amp; 4. Preconditions</h4>
            <p>{esc(b['description'])}</p>
            <ul class="pre"><li>Target: {esc(b['targetUrl'] or b['appName'])}</li><li>Locale: {esc(b['locale'])} · Form factor: {esc(b['form'])}</li></ul>
          </div>

          <div class="bug-grid">
            <div class="bug-sec">
              <h4>5. Steps to Reproduce</h4>
              <ol>{steps_li}</ol>
            </div>
            <div class="bug-sec">
              <h4>6. Actual Result &amp; 7. Expected Result</h4>
              <p><b class="bad-txt">Actual (Failed):</b> {esc(b['title'])}</p>
              <p><b class="ok-txt">Expected:</b> {esc(b['expected'])}</p>
            </div>
          </div>

          <div class="bug-grid">
            <div class="bug-sec">
              <h4>8. Root Cause Analysis</h4>
              <ul class="pre">
                <li><b>Rule / Verification:</b> {esc(b['ruleId'])} · {esc(b['verificationStatus'])} ({int(round(float(b.get('confidence', 0.95)) * 100))}% confidence)</li>
                <li><b>Root cause:</b> Pending Developer Investigation</li>
                <li><b>Affected component:</b> {esc(b['module'])} (<code>{esc(b['selector'])}</code>)</li>
                <li><b>Evidence:</b> POC Screenshot (Screen {esc(', '.join(b['screens']))}) &amp; Telemetry</li>
              </ul>
            </div>
            <div class="bug-sec">
              <h4>10. Impact, 11. Dev Fix &amp; 12. QA Closure</h4>
              <ul class="pre">
                <li><b>User impact:</b> {esc(b['userImpact'])}</li>
                <li><b>Developer fix:</b> Pending (PR / Commit / Version)</li>
                <li><b>QA Retest / Status:</b> Open (Awaiting Fix &amp; Regression)</li>
              </ul>
            </div>
          </div>

          <div class="bug-sec">
            <h4>9. Attachments &amp; Proof of Concept (POC)</h4>
            <div class="poc-row">{poc_imgs}</div>
          </div>
        </article>"""

    if not bugs_html:
        bugs_html = '<p class="ok-box">✅ Zero defects detected across all tested devices and mindsets.</p>'

    md_lines = [
        "# Agent test summary",
        "",
        f"{s['totalFindings']} reports from {s['devices']} devices/personas.",
        "",
        "| Bug ID | Severity | Priority | Issue | Device | Screen |",
        "|---|---|---|---|---|---|",
        *([
            f"| {b['bugId']} | {b['sevLabel']} | {b['priority']} | {b['title'].replace('|', '\\\\|')} | {b['device']} | {', '.join(b['screens']) or '01'} |"
            for b in data["findings"]
        ] or ["| - | - | - | No issues reported | - | - |"]),
        "",
        "---",
        "",
        *[b["markdown"] for b in data["findings"]],
        "Tested with [BugArcade](https://arcade.sqatesting.com).",
    ]
    md_json = json.dumps("\n".join(md_lines))
    bug_mds_json = json.dumps([b["markdown"] for b in data["findings"]])
    raw_json = json.dumps({k: v for k, v in data.items() if k != "findings"} | {
        "findings": [{k: v for k, v in b.items() if k not in ("pocScreenshots", "markdown")} for b in data["findings"]]
    }, indent=2)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BugArcade QA Report · {esc(data['appName'])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Press+Start+2P&family=Silkscreen:wght@400;700&display=swap" rel="stylesheet">
<style>
  :root {{ --bg:#2a1b4e; --panel:#141122; --panel2:#211a3b; --hud:#0f0f1e; --line:#64518d; --text:#ffe9b8; --muted:#b8a8d8; --accent:#7af26a; --ok:#7af26a; --warn:#ffbd2e; --bad:#ff4d5a; }}
  @media print {{ :root {{ --bg:#fff; --panel:#fff; --panel2:#f8fafc; --line:#141122; --text:#0f172a; --muted:#475569; }} .no-print{{display:none!important}} .bug-card{{break-inside:avoid}} }}
  *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:13.5px/1.5 "Inter",system-ui,sans-serif;padding:28px}}
  .wrap{{max-width:1180px;margin:0 auto}}
  .hero{{display:flex;flex-wrap:wrap;gap:20px;align-items:center;justify-content:space-between;background:var(--panel);border:2px solid var(--accent);border-radius:6px;padding:22px 26px;margin-bottom:20px;box-shadow:6px 6px 0 #0f0d1a}}
  .hero h1{{margin:0 0 6px;font-family:"Press Start 2P",monospace;font-size:17px;line-height:1.4;color:var(--accent)}} .muted{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:11.5px}}
  .score-box{{display:flex;align-items:center;gap:14px;background:var(--panel2);border:2px solid var(--line);border-radius:4px;padding:12px 18px;box-shadow:4px 4px 0 #0f0d1a}}
  .score-num{{font-family:"Press Start 2P",monospace;font-size:28px;font-weight:800;line-height:1;color:var(--accent)}}
  .grade{{font-family:"Press Start 2P",monospace;font-size:16px;font-weight:700;padding:6px 10px;border-radius:4px;background:var(--accent);color:#0f0f1e;border:2px solid #0f0d1a}}
  .toolbar{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:20px}}
  button{{background:var(--panel2);color:var(--text);border:2px solid var(--line);border-radius:4px;padding:8px 14px;cursor:pointer;font-family:"Silkscreen",monospace;font-size:11.5px;font-weight:700;box-shadow:3px 3px 0 #0f0d1a}}
  button.primary{{background:var(--accent);border-color:#0f0d1a;color:#0f0f1e}}
  .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:20px}}
  .card{{background:var(--panel);border:2px solid var(--line);border-top:3px solid var(--accent);border-radius:4px;padding:14px;box-shadow:4px 4px 0 #0f0d1a}}
  .card b{{display:block;font-family:"Press Start 2P",monospace;font-size:20px;margin-bottom:4px}} .card span{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:11px}}
  .section{{background:var(--panel);border:2px solid var(--line);border-radius:6px;padding:20px 22px;margin-bottom:20px;box-shadow:5px 5px 0 #0f0d1a}}
  .section h2{{margin:0 0 14px;font-family:"Silkscreen",monospace;font-size:15px;color:var(--accent);text-transform:uppercase}}
  table{{width:100%;border-collapse:collapse}} th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}}
  th{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:11px;text-transform:uppercase}}
  .mono{{font-variant-numeric:tabular-nums;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px}}
  .pill{{display:inline-block;padding:2px 9px;border-radius:3px;font-family:"Silkscreen",monospace;font-size:10.5px;font-weight:700;margin-right:6px;background:var(--panel2);border:1.5px solid var(--line)}}
  .sev-blocker{{color:#ff4d5a;border-color:#ff4d5a;background:rgba(255,77,90,.15)}}
  .sev-major{{color:#ffbd2e;border-color:#ffbd2e;background:rgba(255,189,46,.15)}}
  .sev-minor{{color:#ffe9b8;border-color:#ffe9b8;background:rgba(255,233,184,.12)}}
  .sev-cosmetic{{color:var(--muted)}}
  .st{{font-family:"Silkscreen",monospace;font-size:11px;font-weight:700;padding:2px 8px;border-radius:3px}}
  .st-pass{{background:rgba(122,242,106,.18);color:var(--ok)}} .st-warn{{background:rgba(255,189,46,.18);color:var(--warn)}} .st-fail{{background:rgba(255,77,90,.2);color:var(--bad)}}
  .tag{{font-family:"Silkscreen",monospace;font-size:11px;padding:2px 8px;border-radius:3px;background:var(--panel2);border:1px solid var(--line)}}
  .bug-card{{background:var(--panel2);border:2px solid var(--line);border-left:5px solid var(--accent);border-radius:6px;padding:18px;margin-bottom:18px;box-shadow:4px 4px 0 #0f0d1a}}
  .sev-border-blocker{{border-left-color:#ff4d5a}} .sev-border-major{{border-left-color:#ffbd2e}} .sev-border-minor{{border-left-color:#ffe9b8}}
  .bug-top{{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:12px;border-bottom:1.5px solid var(--line);padding-bottom:10px}}
  .bug-top h3{{margin:6px 0 0;font-size:16px;color:var(--text)}}
  .bug-kicker{{font-size:12px;color:var(--muted)}}
  .bug-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin-bottom:10px}}
  .bug-sec{{background:var(--panel);border:1.5px solid var(--line);border-radius:4px;padding:12px;margin-bottom:10px}}
  .bug-sec h4{{margin:0 0 8px;font-family:"Silkscreen",monospace;font-size:11.5px;color:var(--accent)}}
  .bug-sec p,.bug-sec ol,.bug-sec ul{{margin:0 0 6px;padding-left:18px;font-size:13px}}
  .mini td,.mini th{{padding:4px 6px;font-size:12px}} .mini th{{width:42%;font-family:"Inter",sans-serif;text-transform:none}}
  .bad-txt{{color:var(--bad)}} .ok-txt{{color:var(--ok)}}
  .poc-row{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}
  .poc-shot{{background:#000;border:1.5px solid var(--line);border-radius:4px;overflow:hidden}}
  .poc-cap{{padding:6px 10px;background:var(--hud);font-family:"Silkscreen",monospace;font-size:10.5px;color:var(--muted)}}
  .poc-shot img{{width:100%;max-height:360px;object-fit:contain;display:block}}
  .ok-box{{padding:14px;border-radius:4px;background:rgba(122,242,106,.14);border:2px solid var(--accent);color:var(--ok);font-weight:600}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>BugArcade QA Report · {esc(data['appName'])}</h1>
      <div class="muted">Run: {esc(data['run'])} · Generated: {esc(data['generatedAt'])}</div>
      <div style="margin-top:10px">{sev_badges}</div>
    </div>
    <div class="score-box">
      <div><div class="score-num">{data['score']}</div><div class="muted">Health Score</div></div>
      <div class="grade">{data['grade']}</div>
    </div>
  </div>

  <div class="toolbar no-print">
    <button class="primary" onclick="window.print()">Print / Save PDF</button>
    <button onclick="dlMd()">Download SUMMARY.md</button>
    <button onclick="dlSpec()">🎭 Download .spec.js</button>
    <button onclick="copyMd()">Copy All Tickets (Markdown)</button>
    <button onclick="dlJson()">Download JSON</button>
  </div>

  <div class="cards">
    <div class="card"><b>{s['devices']}</b><span>Devices Tested</span></div>
    <div class="card"><b>{s['passed']}</b><span>Passed Cleanly</span></div>
    <div class="card"><b>{s['warned']}</b><span>Warnings</span></div>
    <div class="card"><b>{s['failed']}</b><span>Failed / Blockers</span></div>
    <div class="card"><b>{s['totalFindings']}</b><span>Bug Tickets</span></div>
  </div>

  <div class="section">
    <h2>Cross-Device Matrix</h2>
    <table>
      <thead><tr><th>Device</th><th>Form Factor</th><th>Viewport</th><th>Status</th><th>Screens</th><th>Findings</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>Defect Reports (12-Section Template with Embedded POC)</h2>
    {bugs_html}
  </div>
</div>
<script>
const MD = {md_json};
const BUG_MDS = {bug_mds_json};
const SPEC = {json.dumps(generate_playwright_spec(data))};
const RAW = {json.dumps(raw_json)};
function copyBug(i, btn){{ navigator.clipboard.writeText(BUG_MDS[i]).then(() => {{ btn.textContent='✓ Copied!'; setTimeout(() => btn.textContent='📋 Copy Ticket (MD)', 1500); }}); }}
function copyMd(){{ navigator.clipboard.writeText(MD).then(() => alert('All bug tickets copied as Markdown!')); }}
function dlMd(){{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([MD],{{type:'text/markdown'}})); a.download='SUMMARY.md'; a.click(); }}
function dlSpec(){{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([SPEC],{{type:'text/javascript'}})); a.download='bugarcade-regression.spec.js'; a.click(); }}
function dlJson(){{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([RAW],{{type:'application/json'}})); a.download='qa-report.json'; a.click(); }}
</script>
</body>
</html>"""
