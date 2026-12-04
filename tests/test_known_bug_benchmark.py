"""v1.0 Release Gates:
1. SSRF / Target Safety Guard (security_guard)
2. Run Integrity & Baseline Safety Guard (visual_diff + run_manifest)
3. Controlled Known-Bug Accuracy Benchmark (Precision, Recall, FPR)
"""
import functools
import json
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "known_bugs"
sys.path.insert(0, str(ROOT / "scripts"))

import live_test  # noqa: E402
import security_guard  # noqa: E402
import visual_diff  # noqa: E402

EVALUATED_RULES = {"A11Y-LANG-01", "A11Y-LABEL-01", "A11Y-BTN-01", "SEC-PASSGET-01", "LAYOUT-OVERFLOW-01"}


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class SecurityGuardTests(unittest.TestCase):
    def test_blocks_ssrf_and_unsafe_urls_by_default(self):
        blocked = [
            "file:///etc/passwd",
            "javascript:alert(1)",
            "http://127.0.0.1:8777/",
            "http://localhost:3000/",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/",
            "http://192.168.1.1/",
            "http://metadata.google.internal/",
            "https://user:pass@example.com/",
        ]
        for url in blocked:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    security_guard.validate_target_url(url, allow_local=False)

    def test_allows_local_only_with_explicit_opt_in(self):
        self.assertEqual(security_guard.validate_target_url("http://127.0.0.1:8777/", allow_local=True), "http://127.0.0.1:8777/")
        with self.assertRaises(ValueError):
            security_guard.validate_target_url("file:///etc/passwd", allow_local=True)
        with self.assertRaises(ValueError):
            security_guard.validate_target_url("https://user:pass@127.0.0.1/", allow_local=True)


class RunIntegrityTests(unittest.TestCase):
    def test_incomplete_or_failed_run_never_saves_baseline(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            bdir = td_path / "baselines"
            shot = td_path / "01.png"
            Image.new("RGB", (80, 80), (20, 40, 60)).save(shot)

            r_crashed = visual_diff.compare_or_save_baseline("https://example.com", "dev1", "01", shot, baselines_dir=bdir, run_status="crashed")
            self.assertFalse(r_crashed["baselineCreated"])

            r_err = visual_diff.compare_or_save_baseline("https://example.com", "dev1", "01", shot, baselines_dir=bdir, load_err="Timeout")
            self.assertFalse(r_err["baselineCreated"])
            self.assertFalse((bdir / "example-com" / "dev1" / "01.png").exists())


class KnownBugBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(_QuietHandler, directory=str(FIXTURES))
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_precision_recall_and_false_positive_rate(self):
        ground_truth = {
            "01_missing_lang.html": ({"A11Y-LANG-01"}, "user"),
            "02_unlabeled_input.html": ({"A11Y-LABEL-01"}, "user"),
            "03_accessible_controls.html": (set(), "user"),
            "04_insecure_form.html": ({"SEC-PASSGET-01"}, "hacker"),
            "05_layout_overflow.html": ({"LAYOUT-OVERFLOW-01"}, "tester"),
        }
        tp = fp = fn = tn = 0
        with tempfile.TemporaryDirectory() as td:
            runs_dir = Path(td) / "runs"
            for fname, (expected_rules, mindset) in ground_truth.items():
                run_dir = live_test.run_screen_test(
                    f"{self.base}/{fname}",
                    [{"id": "iphone-se", "mindset": mindset}],
                    runs_dir=runs_dir,
                    allow_local=True,
                )
                manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["status"], "completed")
                pdir = next(p for p in run_dir.iterdir() if p.is_dir())
                issues = json.loads((pdir / "findings.json").read_text(encoding="utf-8"))["issues"]
                actual_rules = {i.get("ruleId") for i in issues if i.get("ruleId") in EVALUATED_RULES}

                for rule in EVALUATED_RULES:
                    in_exp = rule in expected_rules
                    in_act = rule in actual_rules
                    if in_exp and in_act:
                        tp += 1
                    elif not in_exp and in_act:
                        fp += 1
                    elif in_exp and not in_act:
                        fn += 1
                    else:
                        tn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        fpr = fp / (fp + tn) if (fp + tn) else 0.0

        self.assertGreaterEqual(precision, 0.95, f"Precision={precision:.2f} (TP={tp}, FP={fp})")
        self.assertGreaterEqual(recall, 0.95, f"Recall={recall:.2f} (TP={tp}, FN={fn})")
        self.assertLessEqual(fpr, 0.05, f"FPR={fpr:.2f} (FP={fp}, TN={tn})")


if __name__ == "__main__":
    unittest.main()
