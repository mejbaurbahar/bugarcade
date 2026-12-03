"""Advanced QA Report Generator for mobile-agent-testers.

Works on any run (live multi-screen tests or full AI persona runs) and produces:
- Structured JSON summary (score, severity breakdown, per-device matrix, findings)
- Self-contained HTML report with embedded screenshots, print/PDF support, and Markdown export
"""
import base64
import html
import json
from datetime import datetime, timezone
from pathlib import Path

SEVERITIES = ("blocker", "major", "minor", "cosmetic")
PENALTY = {"blocker": 25, "major": 10, "minor": 4, "cosmetic": 1}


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


def remediation_hint(title):
    low = title.lower()
    if "horizontal overflow" in low:
        return "Check fixed-width containers, flex/grid items without min-width: 0, or oversized media; apply max-width: 100% / overflow-x checks."
    if "touch target" in low:
        return "Increase interactive button/link hit area (padding or min-height/min-width) to at least 24×24 CSS px (44×44 px recommended on touch devices)."
    if "control with no name" in low or "no name" in low:
        return "Add an accessible aria-label, visible text, or title attribute to icon-only buttons and inputs."
    if "http " in low or "request failed" in low:
        return "Verify asset/API URLs, CORS headers, and server responses so no subresource returns 4xx/5xx."
    if "console error" in low or "page error" in low:
        return "Inspect the browser console stack trace and guard against uncaught runtime exceptions."
    if "failed to load" in low:
        return "Verify the target URL is reachable and responds within timeout without blocking headless browsers."
    return "Inspect the captured screenshot and DOM bounds on affected devices to verify layout and interaction."


def build_report_data(run, folder_resolver=None):
    """Computes structured QA report data from a dashboard `load_run()` dictionary."""
    personas = [p for p in run.get("personas", []) if not p.get("mapper")]
    counts = {s: 0 for s in SEVERITIES}
    device_rows = []
    all_findings = []

    for p in personas:
        trace = p.get("trace") or {}
        meta = trace.get("persona") or {}
        ctx = meta.get("context") or {}
        size = [1080, 2400]
        for st in trace.get("steps") or []:
            ev = st.get("evidence") or {}
            if isinstance(ev.get("size"), list) and len(ev["size"]) == 2:
                size = ev["size"]
                break
        dev_name = ctx.get("device") or meta.get("id") or p["key"]
        form = ctx.get("form") or form_of(dev_name, size)
        issues = ((p.get("findings") or {}).get("issues")) or []

        dev_counts = {s: 0 for s in SEVERITIES}
        for iss in issues:
            sev = str(iss.get("severity") or "minor").lower()
            if sev not in counts:
                sev = "minor"
            counts[sev] += 1
            dev_counts[sev] += 1
            all_findings.append({
                "title": iss.get("title") or "Untitled issue",
                "severity": sev,
                "device": dev_name,
                "form": form,
                "resolution": f"{size[0]}×{size[1]}",
                "screens": iss.get("screens") or [],
                "hint": remediation_hint(iss.get("title") or ""),
            })

        status = "fail" if (dev_counts["blocker"] or dev_counts["major"]) else ("warn" if (dev_counts["minor"] or dev_counts["cosmetic"]) else "pass")
        shots = []
        for nn, sc in sorted((p.get("screens") or {}).items()):
            b64 = None
            if folder_resolver:
                folder = folder_resolver(p["key"])
                if folder and (folder / sc["file"]).is_file():
                    raw = (folder / sc["file"]).read_bytes()
                    mime = "image/svg+xml" if sc["file"].endswith(".svg") else "image/png"
                    b64 = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
            shots.append({"nn": nn, "title": sc.get("title") or f"Screen {nn}", "dataUrl": b64, "url": sc.get("url")})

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
            "screenshots": shots,
        })

    deduct = sum(counts[s] * PENALTY[s] for s in SEVERITIES)
    # Normalize penalty slightly for large multi-device runs so 10 devices with 1 minor each don't tank to 60
    scale = max(1.0, len(device_rows) ** 0.5 / 1.5) if len(device_rows) > 2 else 1.0
    score = max(0, min(100, round(100 - deduct / scale)))

    sev_rank = {s: i for i, s in enumerate(SEVERITIES)}
    all_findings.sort(key=lambda x: (sev_rank.get(x["severity"], 9), x["title"]))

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


def render_report_html(data):
    """Renders a self-contained, print-ready HTML QA Report."""
    esc = html.escape
    s = data["summary"]
    sev_badges = "".join(
        f'<span class="pill sev-{k}">{k.title()}: <b>{s["bySeverity"][k]}</b></span>'
        for k in SEVERITIES
    )
    rows_html = "".join(
        f"""<tr>
          <td><b>{esc(d['device'])}</b><br><small>{esc(d['locale'])}</small></td>
          <td><span class="tag tag-{esc(d['form'])}">{esc(d['form'].title())}</span></td>
          <td class="mono">{esc(d['resolution'])}</td>
          <td><span class="st st-{d['status']}">{d['status'].upper()}</span></td>
          <td class="mono">{d['screensCount']}</td>
          <td class="mono">{d['findingsCount']}</td>
        </tr>"""
        for d in data["devices"]
    )
    findings_html = "".join(
        f"""<div class="finding sev-border-{esc(f['severity'])}">
          <div class="f-head">
            <span class="pill sev-{esc(f['severity'])}">{esc(f['severity'].upper())}</span>
            <b>{esc(f['title'])}</b>
          </div>
          <div class="f-meta">Device: <b>{esc(f['device'])}</b> ({esc(f['form'])}, {esc(f['resolution'])})</div>
          <div class="f-hint">💡 <b>Fix:</b> {esc(f['hint'])}</div>
        </div>"""
        for f in data["findings"]
    ) or '<p class="ok-box">✅ Zero issues detected across all tested devices and viewports.</p>'

    gallery_html = ""
    for d in data["devices"]:
        for sc in d["screenshots"]:
            if not sc.get("dataUrl"):
                continue
            gallery_html += f"""<div class="shot-card form-{esc(d['form'])}">
              <div class="shot-head"><span>{esc(d['device'])}</span><span class="mono">{esc(d['resolution'])}</span></div>
              <div class="shot-img"><img src="{sc['dataUrl']}" alt="{esc(d['device'])}"></div>
              <div class="shot-foot"><span class="st st-{d['status']}">{d['status'].upper()}</span><span>{d['findingsCount']} issue(s)</span></div>
            </div>"""

    md_lines = [
        "# Agent test summary",
        "",
        f"{s['totalFindings']} reports from {s['devices']} devices/personas.",
        "",
        "| Severity | Issue | Personas / Devices | Screen |",
        "|---|---|---|---|",
        *([
            f"| {f['severity']} | {f['title'].replace('|', '\\\\|')} | 1 ({f['device']}) | {', '.join(f['screens']) or '01'} |"
            for f in data["findings"]
        ] or ["| - | No issues reported | - | - |"]),
        "",
        "## Per-Device Matrix",
        "",
        "| Device | Form | Resolution | Status | Screens | Findings |",
        "|---|---|---|---|---|---|",
        *[f"| {d['device']} | {d['form']} | {d['resolution']} | {d['status'].upper()} | {d['screensCount']} | {d['findingsCount']} |" for d in data["devices"]],
        "",
        "Tested with [BugArcade](https://arcade.sqatesting.com).",
    ]
    md_text = "\n".join(md_lines)
    md_json = json.dumps(md_text)
    raw_json = json.dumps({k: v for k, v in data.items() if k != "devices"} | {
        "devices": [{k: v for k, v in d.items() if k != "screenshots"} for d in data["devices"]]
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
  @media print {{ :root {{ --bg:#fff; --panel:#fff; --panel2:#f8fafc; --line:#141122; --text:#0f172a; --muted:#475569; }} .no-print{{display:none!important}} }}
  *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 "Inter",system-ui,sans-serif;padding:28px}}
  .wrap{{max-width:1180px;margin:0 auto}}
  .hero{{display:flex;flex-wrap:wrap;gap:20px;align-items:center;justify-content:space-between;background:var(--panel);border:2px solid var(--accent);border-radius:6px;padding:22px 26px;margin-bottom:20px;box-shadow:6px 6px 0 #0f0d1a}}
  .hero h1{{margin:0 0 6px;font-family:"Press Start 2P",monospace;font-size:18px;line-height:1.4;color:var(--accent)}} .muted{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:12px}}
  .score-box{{display:flex;align-items:center;gap:14px;background:var(--panel2);border:2px solid var(--line);border-radius:4px;padding:12px 18px;box-shadow:4px 4px 0 #0f0d1a}}
  .score-num{{font-family:"Press Start 2P",monospace;font-size:28px;font-weight:800;line-height:1;color:var(--accent)}}
  .grade{{font-family:"Press Start 2P",monospace;font-size:16px;font-weight:700;padding:6px 10px;border-radius:4px;background:var(--accent);color:#0f0f1e;border:2px solid #0f0d1a}}
  .toolbar{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:20px}}
  button{{background:var(--panel2);color:var(--text);border:2px solid var(--line);border-radius:4px;padding:8px 14px;cursor:pointer;font-family:"Silkscreen",monospace;font-size:12px;font-weight:700;box-shadow:3px 3px 0 #0f0d1a}}
  button.primary{{background:var(--accent);border-color:#0f0d1a;color:#0f0f1e}}
  .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:20px}}
  .card{{background:var(--panel);border:2px solid var(--line);border-top:3px solid var(--accent);border-radius:4px;padding:14px;box-shadow:4px 4px 0 #0f0d1a}}
  .card b{{display:block;font-family:"Press Start 2P",monospace;font-size:20px;margin-bottom:4px}} .card span{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:11px}}
  .section{{background:var(--panel);border:2px solid var(--line);border-radius:6px;padding:20px 22px;margin-bottom:20px;box-shadow:5px 5px 0 #0f0d1a}}
  .section h2{{margin:0 0 14px;font-family:"Silkscreen",monospace;font-size:15px;color:var(--accent);text-transform:uppercase}}
  table{{width:100%;border-collapse:collapse}} th,td{{text-align:left;padding:10px 12px;border-bottom:1.5px solid var(--line)}}
  th{{color:var(--muted);font-family:"Silkscreen",monospace;font-size:11px;text-transform:uppercase;letter-spacing:.05em}}
  .mono{{font-variant-numeric:tabular-nums;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}}
  .pill{{display:inline-block;padding:2px 9px;border-radius:3px;font-family:"Silkscreen",monospace;font-size:11px;font-weight:700;margin-right:6px;background:var(--panel2);border:1.5px solid var(--line)}}
  .sev-blocker{{color:#ff4d5a;border-color:#ff4d5a;background:rgba(255,77,90,.15)}}
  .sev-major{{color:#ffbd2e;border-color:#ffbd2e;background:rgba(255,189,46,.15)}}
  .sev-minor{{color:#ffe9b8;border-color:#ffe9b8;background:rgba(255,233,184,.12)}}
  .sev-cosmetic{{color:var(--muted)}}
  .st{{font-family:"Silkscreen",monospace;font-size:11px;font-weight:700;padding:2px 8px;border-radius:3px}}
  .st-pass{{background:rgba(122,242,106,.18);color:var(--ok)}} .st-warn{{background:rgba(255,189,46,.18);color:var(--warn)}} .st-fail{{background:rgba(255,77,90,.2);color:var(--bad)}}
  .tag{{font-family:"Silkscreen",monospace;font-size:11px;padding:2px 8px;border-radius:3px;background:var(--panel2);border:1px solid var(--line)}}
  .finding{{background:var(--panel2);border:2px solid var(--line);border-left:4px solid var(--accent);border-radius:4px;padding:12px 14px;margin-bottom:10px}}
  .sev-border-blocker{{border-left-color:#ff4d5a}} .sev-border-major{{border-left-color:#ffbd2e}} .sev-border-minor{{border-left-color:#ffe9b8}}
  .f-head{{display:flex;align-items:center;gap:8px;margin-bottom:4px}} .f-meta{{font-size:12.5px;color:var(--muted)}} .f-hint{{font-size:12.5px;margin-top:6px}}
  .ok-box{{padding:14px;border-radius:4px;background:rgba(122,242,106,.14);border:2px solid var(--accent);color:var(--ok);font-weight:600}}
  .gallery{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}}
  .shot-card{{background:var(--panel2);border:2px solid var(--line);border-radius:4px;overflow:hidden;display:flex;flex-direction:column;box-shadow:3px 3px 0 #0f0d1a}}
  .shot-head,.shot-foot{{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;font-family:"Silkscreen",monospace;font-size:11px}}
  .shot-img{{background:#000;height:220px;display:grid;place-items:center;overflow:hidden}}
  .shot-img img{{max-width:100%;max-height:100%;object-fit:contain}}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>QA Test Report · {esc(data['appName'])}</h1>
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
    <button onclick="copyMd()">Copy Markdown Summary</button>
    <button onclick="dlJson()">Download JSON</button>
  </div>

  <div class="cards">
    <div class="card"><b>{s['devices']}</b><span>Devices Tested</span></div>
    <div class="card"><b>{s['passed']}</b><span>Passed Cleanly</span></div>
    <div class="card"><b>{s['warned']}</b><span>Warnings</span></div>
    <div class="card"><b>{s['failed']}</b><span>Failed / Blockers</span></div>
    <div class="card"><b>{s['totalFindings']}</b><span>Total Findings</span></div>
  </div>

  <div class="section">
    <h2>Cross-Device Matrix</h2>
    <table>
      <thead><tr><th>Device</th><th>Form Factor</th><th>Viewport</th><th>Status</th><th>Screens</th><th>Findings</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>Detailed Findings &amp; Remediation</h2>
    {findings_html}
  </div>

  <div class="section">
    <h2>Visual Screenshot Gallery</h2>
    <div class="gallery">{gallery_html}</div>
  </div>
</div>
<script>
const MD = {md_json};
const RAW = {json.dumps(raw_json)};
function copyMd(){{ navigator.clipboard.writeText(MD).then(() => alert('SUMMARY.md copied!')); }}
function dlMd(){{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([MD],{{type:'text/markdown'}})); a.download='SUMMARY.md'; a.click(); }}
function dlJson(){{ const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([RAW],{{type:'application/json'}})); a.download='qa-report.json'; a.click(); }}
</script>
</body>
</html>"""
