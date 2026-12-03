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


def audit_page(page, mindset, nn):
    """Runs mindset-specific DOM, security, and performance probes on a Playwright page."""
    issues = []
    if mindset == "tester":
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
            issues.append({"title": f"[QA Tester] {res['brokenImgs']} broken visible image(s) (naturalWidth = 0)", "severity": "major", "screens": [nn]})
        if res["emptyLinks"] > 3:
            issues.append({"title": f"[QA Tester] {res['emptyLinks']} dead/empty '#' links found", "severity": "minor", "screens": [nn]})
        if res["h1s"] == 0:
            issues.append({"title": "[QA Tester] Missing visible <h1> heading on page", "severity": "cosmetic", "screens": [nn]})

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
            return { tabnab, jsLinks, mixed, getForms };
        }""")
        if sec["tabnab"]:
            issues.append({"title": f"[Security] {sec['tabnab']} external target=_blank link(s) missing rel=noopener (tabnabbing risk)", "severity": "minor", "screens": [nn]})
        if sec["jsLinks"]:
            issues.append({"title": f"[Security] {sec['jsLinks']} unsafe javascript: URI link(s) detected", "severity": "major", "screens": [nn]})
        if sec["mixed"]:
            issues.append({"title": f"[Security] {sec['mixed']} mixed HTTP resource(s) on HTTPS page", "severity": "major", "screens": [nn]})
        if sec["getForms"]:
            issues.append({"title": "[Security] Password form submits via HTTP GET instead of POST", "severity": "blocker", "screens": [nn]})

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
            return { noAlt, hasViewport, domCount, dcl };
        }""")
        if not dev["hasViewport"]:
            issues.append({"title": "[Developer] Missing <meta name='viewport'> tag for responsive scaling", "severity": "major", "screens": [nn]})
        if dev["noAlt"]:
            issues.append({"title": f"[Developer] {dev['noAlt']} <img> element(s) missing alt attribute", "severity": "minor", "screens": [nn]})
        if dev["domCount"] > 2500:
            issues.append({"title": f"[Developer] Heavy DOM size ({dev['domCount']} nodes > 2500)", "severity": "minor", "screens": [nn]})
        if dev["dcl"] > 3500:
            issues.append({"title": f"[Developer] Slow DOMContentLoaded ({dev['dcl']} ms)", "severity": "minor", "screens": [nn]})

    return issues
