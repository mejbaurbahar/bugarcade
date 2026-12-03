"""Comprehensive tests for BugArcade features:
- 38+ device catalog (Mobile, Tablet, Laptop, Desktop)
- AI Chat prompt parsing (brands, categories, custom WxH viewports, locales, themes, APK/IPA)
- Report generation (SUMMARY.md table, score/grade, HTML output, remediation hints)
- Dashboard server API (/api/devices, /api/hf-models, /api/verify-key, /api/upload-app, /api/report, /home, /projects/)
"""
import base64
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import chat_runner  # noqa: E402
import dashboard  # noqa: E402
import devices  # noqa: E402
import report  # noqa: E402


class DeviceCatalogTests(unittest.TestCase):
    def test_all_devices_have_unique_ids_and_valid_dimensions(self):
        self.assertGreaterEqual(len(devices.DEVICES), 38)
        ids = [d["id"] for d in devices.DEVICES]
        self.assertEqual(len(ids), len(set(ids)))
        for d in devices.DEVICES:
            self.assertIn(d["form"], ("mobile", "tablet", "laptop", "desktop"))
            self.assertGreaterEqual(d["w"], 280)
            self.assertGreaterEqual(d["h"], 320)


class ChatRunnerTests(unittest.TestCase):
    def test_custom_viewport_and_brand_and_locale_parsing(self):
        screens = chat_runner.pick_screens_from_prompt("Test https://nerja.ai on all samsung and 1600x900 in french")
        ids = [s["id"] for s in screens]
        self.assertIn("custom-1600x900", ids)
        self.assertIn("galaxy-s24", ids)
        self.assertIn("galaxy-s24-ultra", ids)
        self.assertEqual(chat_runner.pick_locale_from_prompt("Test in french"), "fr-FR")

    def test_iphone_16_pro_does_not_duplicate_iphone_16(self):
        ids = chat_runner.pick_devices_from_prompt("Test https://nerja.ai on iPhone 16 Pro and MacBook Air")
        self.assertEqual(ids, ["macbook-air-13", "iphone-16-pro"])

    def test_default_prompt_uses_full_device_suite(self):
        ids = chat_runner.pick_devices_from_prompt("Test https://nerja.ai")
        self.assertGreaterEqual(len(ids), 45)
        self.assertIn("desktop-4k", ids)
        self.assertIn("ultrawide-34", ids)
        self.assertIn("super-ultrawide-49", ids)
        self.assertIn("compact-320", ids)
        self.assertIn("galaxy-s24", ids)

    def test_actions_and_current_run_qa(self):
        acts = chat_runner.pick_actions_from_prompt('Test https://nerja.ai — click "See how it works" and scroll down')
        self.assertEqual(acts, [{"type": "click", "target": "See how it works"}, {"type": "scroll", "target": "down"}])
        fake_run = {
            "run": "live-1",
            "appName": "nerja.ai",
            "personas": [{
                "key": "iphone-16-pro", "mapper": False,
                "trace": {"persona": {"id": "iPhone 16 Pro", "context": {"device": "iPhone 16 Pro", "form": "mobile"}}, "steps": [{"id": "s1", "evidence": {"size": [402, 874]}}]},
                "findings": {"issues": [{"title": "CSP error", "severity": "major", "screens": ["01"]}]},
                "screens": {},
            }],
        }
        res = chat_runner.handle_chat("What bugs were found?", current_run=fake_run)
        self.assertTrue(res["ok"])
        self.assertIn("Content Security Policy (CSP)", res["reply"])

    def test_apk_prompt_handling(self):
        with tempfile.NamedTemporaryFile(suffix=".apk") as tf:
            res = chat_runner.handle_chat(f"Check my app {tf.name}")
            self.assertTrue(res["ok"])
            self.assertIn("Ready on disk", res["reply"])


class ReportTests(unittest.TestCase):
    def test_report_computes_score_and_renders_html_and_summary(self):
        fake_run = {
            "run": "live-test",
            "appName": "nerja.ai",
            "personas": [
                {
                    "key": "iphone-16-pro",
                    "mapper": False,
                    "trace": {"persona": {"id": "Apple iPhone 16 Pro", "locale": "en-US", "context": {"device": "Apple iPhone 16 Pro", "form": "mobile"}},
                              "steps": [{"id": "s1", "evidence": {"screen": "01", "size": [402, 874]}}]},
                    "findings": {"issues": [{"title": "Horizontal overflow detected", "severity": "major", "screens": ["01"]}]},
                    "screens": {},
                }
            ],
        }
        data = report.build_report_data(fake_run)
        self.assertEqual(data["score"], 90)
        self.assertEqual(data["grade"], "A")
        html_out = report.render_report_html(data)
        self.assertIn("BugArcade QA Report", html_out)
        self.assertIn("Horizontal overflow detected", html_out)
        self.assertIn("# Agent test summary", html_out)


class DashboardEndpointsTests(unittest.TestCase):
    def setUp(self):
        self.app = dashboard.App([ROOT / "dashboard" / "demo-data"])
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(self.app))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_port}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_get_endpoints(self):
        for path in ("/api/devices", "/api/hf-models", "/api/report", "/api/report.html", "/home", "/projects/web-view.html"):
            with urlopen(self.base + path, timeout=5) as r:
                self.assertEqual(r.status, 200)

    def test_verify_key_rejects_empty_and_upload_app_works(self):
        req = Request(
            self.base + "/api/verify-key",
            data=json.dumps({"provider": "huggingface", "apiKey": ""}).encode(),
            headers={"Content-Type": "application/json", "X-Dashboard": "1"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

        b64 = base64.b64encode(b"fake-apk-bytes").decode()
        up_req = Request(
            self.base + "/api/upload-app",
            data=json.dumps({"name": "test_build.apk", "data": f"data:application/octet-stream;base64,{b64}"}).encode(),
            headers={"Content-Type": "application/json", "X-Dashboard": "1"},
            method="POST",
        )
        with urlopen(up_req, timeout=5) as r:
            res = json.loads(r.read().decode())
        self.assertTrue(res["ok"])
        self.assertTrue(Path(res["path"]).exists())
        Path(res["path"]).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
