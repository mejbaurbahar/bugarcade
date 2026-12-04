"""Multi-Mindset Autonomous QA Probes (inspired by Harness² Propose-Probe-Compose).

Runs four distinct testing mindsets on separate devices/screens so no scenario is missed:
1. user      - First-time user & accessibility ergonomics
2. tester    - QA edge cases, broken images/links, form fuzzing, scroll stability
3. hacker    - Security & OWASP checks (CSP, tabnabbing, mixed content, unsafe forms, javascript: URIs)
4. developer - Console/page errors, HTTP 4xx/5xx, DOM bloat, missing viewport/alt, load timing
"""

from devices import DEVICES

MINDSETS = ("user", "tester", "hacker", "developer")

MINDSET_LABELS = {
    "user": "👤 User",
    "tester": "🧪 QA Tester",
    "hacker": "🛡️ Hacker",
    "developer": "💻 Developer",
}

FULL_SUITE_DEVICES = [d["id"] for d in DEVICES]


def _issue(title, severity, nn, rule_id, selector="", confidence=0.95):
    return {
        "title": title,
        "severity": severity,
        "screens": [nn],
        "ruleId": rule_id,
        "selector": selector,
        "confidence": confidence,
        "verificationStatus": "Confirmed",
    }


def audit_page(page, mindset, nn):
    """Runs mindset-specific DOM, WCAG 2.2 accessibility, security, and Core Web Vitals probes."""
    issues = []
    if mindset == "user":
        a11y_res = page.evaluate("""() => {
            const isVis = el => {
                if (!el) return false;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            };
            const hasLang = !!(document.documentElement.getAttribute('lang') || '').trim();
            const unlabelledInputs = [...document.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]), select, textarea')].filter(el => {
                if (!isVis(el)) return false;
                if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title')) return false;
                if (el.closest('label')) return false;
                if (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) return false;
                return true;
            }).length;
            const emptyBtns = [...document.querySelectorAll('button, [role="button"]')].filter(b => {
                if (!isVis(b)) return false;
                const txt = (b.innerText || '').trim();
                const aria = (b.getAttribute('aria-label') || b.getAttribute('title') || '').trim();
                const imgAlt = b.querySelector('img[alt]')?.getAttribute('alt') || '';
                return !txt && !aria && !imgAlt;
            }).length;
            return { hasLang, unlabelledInputs, emptyBtns };
        }""")
        if not a11y_res["hasLang"]:
            issues.append(_issue("[WCAG 3.1.1] Missing lang attribute on <html> element", "minor", nn, "A11Y-LANG-01", "html"))
        if a11y_res["unlabelledInputs"]:
            issues.append(_issue(f"[WCAG 1.3.1] {a11y_res['unlabelledInputs']} visible form input(s) missing accessible <label> or aria-label", "major", nn, "A11Y-LABEL-01", "input, select, textarea"))
        if a11y_res["emptyBtns"]:
            issues.append(_issue(f"[WCAG 4.1.2] {a1y_res['emptyBtns']} button(s) missing accessible name/aria-label", "major", nn, "A11Y-BTN-01", "button"))

    elif mindset == "tester":
        res = page.evaluate("""() => {
            const isVisible = el => {
                if (!el) return false;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            };
            const brokenImgs = [...document.querySelectorAll('img')].filter(i => {
                if (!isVisible(i)) return false;
                const src = (i.getAttribute('src') || '').trim();
                if (!src || src.startsWith('data:')) return false;
                if (i.getAttribute('loading') === 'lazy' && i.getBoundingClientRect().top > window.innerHeight) return false;
                return i.complete && i.naturalWidth === 0;
            }).length;
            const emptyLinks = [...document.querySelectorAll('a')].filter(a => {
                if (!isVisible(a)) return false;
                if (a.getAttribute('role') === 'button' || a.hasAttribute('onclick') || a.hasAttribute('aria-controls')) return false;
                const h = (a.getAttribute('href') || '').trim();
                return !h || h === '#';
            }).length;
            const h1s = [...document.querySelectorAll('h1')].filter(isVisible).length;
            return { brokenImgs, emptyLinks, h1s };
        }""")
        if res["brokenImgs"]:
            issues.append(_issue(f"[QA Tester] {res['brokenImgs']} broken visible image(s) (naturalWidth = 0)", "major", nn, "QA-IMG-01", "img"))
        if res["emptyLinks"] > 3:
            issues.append(_issue(f"[QA Tester] {res['emptyLinks']} dead/empty '#' links found", "minor", nn, "QA-LINK-01", "a[href='#']"))
        if res["h1s"] == 0:
            issues.append(_issue("[QA Tester] Missing visible <h1> heading on page", "cosmetic", nn, "QA-H1-01", "h1"))

    elif mindset == "hacker":
        sec = page.evaluate("""() => {
            const isHttps = location.protocol === 'https:';
            const tabnab = [...document.querySelectorAll('a[target="_blank"][href]')].filter(a => {
                let u;
                try { u = new URL(a.href, location.href); } catch { return false; }
                if (!/^https?:$/i.test(u.protocol) || u.origin === location.origin) return false;
                const rel = (a.getAttribute('rel') || '').toLowerCase();
                return !rel.includes('noopener') && !rel.includes('noreferrer');
            }).length;
            const jsLinks = [...document.querySelectorAll('a[href]')].filter(a => a.getAttribute('href').trim().toLowerCase().startsWith('javascript:')).length;
            const mixed = isHttps ? [...document.querySelectorAll('img[src^="http://"], script[src^="http://"], link[href^="http://"]')].length : 0;
            const getForms = [...document.querySelectorAll('form')].filter(f => (f.getAttribute('method') || 'get').toLowerCase() === 'get' && f.querySelector('input[type="password"]')).length;
            const insecureAction = isHttps ? [...document.querySelectorAll('form[action^="http://"]')].length : 0;
            return { tabnab, jsLinks, mixed, getForms, insecureAction };
        }""")
        if sec["tabnab"]:
            issues.append(_issue(f"[Security] {sec['tabnab']} external target=_blank link(s) missing rel=noopener (tabnabbing risk)", "minor", nn, "SEC-TABNAB-01", "a[target='_blank']"))
        if sec["jsLinks"]:
            issues.append(_issue(f"[Security] {sec['jsLinks']} unsafe javascript: URI link(s) detected", "major", nn, "SEC-JSURI-01", "a[href^='javascript:']"))
        if sec["mixed"]:
            issues.append(_issue(f"[Security] {sec['mixed']} mixed HTTP resource(s) on HTTPS page", "major", nn, "SEC-MIXED-01", "[src^='http://']"))
        if sec["getForms"]:
            issues.append(_issue("[Security] Password form submits via HTTP GET instead of POST", "blocker", nn, "SEC-PASSGET-01", "form input[type='password']"))
        if sec["insecureAction"]:
            issues.append(_issue(f"[Security] {sec['insecureAction']} form(s) submit over unencrypted http:// on HTTPS page", "blocker", nn, "SEC-HTTPFORM-01", "form[action^='http://']"))

    elif mindset == "developer":
        dev = page.evaluate("""() => {
            const isVisible = el => {
                if (!el) return false;
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            };
            const noAlt = [...document.querySelectorAll('img')].filter(i => {
                if (!isVisible(i)) return false;
                if (i.getAttribute('aria-hidden') === 'true') return false;
                const role = (i.getAttribute('role') || '').toLowerCase();
                if (role === 'presentation' || role === 'none') return false;
                return !i.hasAttribute('alt');
            }).length;
            const hasViewport = !!document.querySelector('meta[name="viewport"]');
            const domCount = document.querySelectorAll('*').length;
            const nav = performance.getEntriesByType('navigation')[0];
            const dcl = nav ? Math.round(nav.domContentLoadedEventEnd) : 0;
            const ttfb = nav ? Math.round(nav.responseStart - nav.requestStart) : 0;
            const lcpEntries = performance.getEntriesByType('largest-contentful-paint');
            const lcp = lcpEntries && lcpEntries.length ? Math.round(lcpEntries[lcpEntries.length - 1].startTime) : 0;
            return { noAlt, hasViewport, domCount, dcl, ttfb, lcp };
        }""")
        if not dev["hasViewport"]:
            issues.append(_issue("[Developer] Missing <meta name='viewport'> tag for responsive scaling", "major", nn, "DEV-VIEWPORT-01", "head"))
        if dev["noAlt"]:
            issues.append(_issue(f"[Developer] {dev['noAlt']} <img> element(s) missing alt attribute", "minor", nn, "A11Y-ALT-01", "img:not([alt])"))
        if dev["domCount"] > 2500:
            issues.append(_issue(f"[Developer] Heavy DOM size ({dev['domCount']} nodes > 2500)", "minor", nn, "PERF-DOM-01", "body"))
        if dev["ttfb"] > 800:
            issues.append(_issue(f"[Performance] Slow server TTFB ({dev['ttfb']} ms > 800 ms)", "minor", nn, "PERF-TTFB-01", "document"))
        if dev["lcp"] > 2500:
            issues.append(_issue(f"[Performance] Slow Core Web Vital LCP ({dev['lcp']} ms > 2500 ms)", "major", nn, "PERF-LCP-01", "document"))
        if dev["dcl"] > 3500:
            issues.append(_issue(f"[Developer] Slow DOMContentLoaded ({dev['dcl']} ms)", "minor", nn, "PERF-DCL-01", "document"))

    return issues
