"""Unit and CLI integration tests for ctxflame v0.2.0 (zero external dependencies)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ctxflame import __version__
from ctxflame.card import render_share_card_svg
from ctxflame.cli import main, run_scan
from ctxflame.collisions import detect_collisions
from ctxflame.demo_fixture import create_demo_workspace
from ctxflame.diet import build_diet_profiles
from ctxflame.html_report import render_html_flamegraph
from ctxflame.replay import create_demo_session_jsonl, parse_jsonl_session, render_replay_html
from ctxflame.security import RULES, to_sarif
from ctxflame.switcher import apply_profile, restore_backup
from ctxflame.tokenizer import estimate_tokens


class TestTokenizer(unittest.TestCase):
    def test_empty_and_basic_english(self) -> None:
        self.assertEqual(estimate_tokens(""), 0)
        tok = estimate_tokens("Hello world, this is a simple test sentence.")
        self.assertGreaterEqual(tok, 8)
        self.assertLessEqual(tok, 16)

    def test_cjk_and_code_tokens(self) -> None:
        cjk = estimate_tokens("这是一个用于测试中文字符估算的示例句子。")
        self.assertGreaterEqual(cjk, 18)
        code = estimate_tokens("def calculate_total_budget(items_list): return sum(x.tokens for x in items_list)", kind="code")
        self.assertGreaterEqual(code, 16)


class TestDemoWorkspaceAndPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        create_demo_workspace(self.root)
        self.report = run_scan([self.root])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_multi_harness_discovery(self) -> None:
        harnesses = {i.harness for i in self.report.items}
        for h in ("claude", "cursor", "codex", "gemini", "mcp"):
            self.assertIn(h, harnesses)
        self.assertGreater(self.report.total_tokens, 25_000)

    def test_security_rules_catch_demo_traps(self) -> None:
        self.assertEqual(len(RULES), 18)
        rule_ids = {f.rule_id for f in self.report.findings}
        for expected in ("CF-SEC-001", "CF-SEC-002", "CF-SEC-003", "CF-SEC-004", "CF-SEC-006", "CF-SEC-010"):
            self.assertIn(expected, rule_ids)

    def test_sarif_export_valid_schema(self) -> None:
        sarif = to_sarif(self.report)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"][0]["results"]), len(self.report.findings))

    def test_collision_detection_catches_overlaps(self) -> None:
        pairs = detect_collisions(self.report.items)
        self.assertGreaterEqual(len(pairs), 2)

    def test_diet_profiles_save_tokens(self) -> None:
        profiles = build_diet_profiles(self.report.items)
        by_name = {p.name: p for p in profiles}
        self.assertGreater(by_name["minimal"].pct_saved, 75.0)
        self.assertLess(by_name["frontend"].tokens_after, self.report.total_tokens)

    def test_html_flamegraph_and_share_card_svg(self) -> None:
        html_out = render_html_flamegraph(self.report)
        self.assertIn("Interactive Context Flamegraph", html_out)
        self.assertNotIn("https:" + "//cdn.", html_out)

        svg = render_share_card_svg(self.report)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("PRE-TURN CONTEXT TAX", svg)
        self.assertIn("GRADE F", svg)

    def test_apply_profile_and_reversible_restore(self) -> None:
        orig_mcp = (self.root / ".mcp.json").read_text(encoding="utf-8")
        orig_count = len(self.report.items)

        dry = apply_profile(self.root, self.report, "minimal", execute=False)
        self.assertTrue(dry.dry_run)
        self.assertGreater(len(dry.disabled_mcps), 0)

        applied = apply_profile(self.root, self.report, "minimal", execute=True)
        self.assertFalse(applied.dry_run)
        self.assertIsNotNone(applied.backup_id)

        slim_report = run_scan([self.root])
        self.assertLess(slim_report.total_tokens, self.report.total_tokens * 0.25)

        restored = restore_backup(self.root)
        self.assertGreaterEqual(restored["restored_mcp_configs"], 1)
        self.assertEqual((self.root / ".mcp.json").read_text(encoding="utf-8"), orig_mcp)

        after_restore = run_scan([self.root])
        self.assertEqual(len(after_restore.items), orig_count)
        self.assertEqual(after_restore.total_tokens, self.report.total_tokens)


class TestReplayEngine(unittest.TestCase):
    def test_demo_session_detects_doom_loops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sess = create_demo_session_jsonl(Path(tmp) / "demo.jsonl")
            rep = parse_jsonl_session(sess)
            self.assertEqual(len(rep.turns), 12)
            self.assertGreaterEqual(len(rep.loops), 2)
            self.assertGreater(rep.wasted_loop_tokens, 100_000)
            html_out = render_replay_html(rep)
            self.assertIn("Agent Session Time-Travel Debugger", html_out)


class TestCLIIntegration(unittest.TestCase):
    def test_cli_scan_card_audit_replay_and_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_demo_workspace(root)
            out_json = root / "snap.json"
            self.assertEqual(main(["scan", str(root), "--format", "json", "-o", str(out_json)]), 0)
            self.assertEqual(main(["audit", str(root), "--fail-on", "critical", "--no-color"]), 2)

            card_svg = root / "card.svg"
            self.assertEqual(main(["card", str(root), "-o", str(card_svg)]), 0)
            self.assertTrue(card_svg.exists())

            replay_html = root / "replay.html"
            self.assertEqual(main(["replay", "--demo", "-o", str(replay_html)]), 0)
            self.assertTrue(replay_html.exists())

            self.assertEqual(main(["apply", "devops", str(root), "--yes"]), 0)
            self.assertEqual(main(["restore", str(root)]), 0)

    def test_module_entrypoint_version(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "ctxflame", "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn(f"ctxflame {__version__}", proc.stdout)

    def test_empty_workspace_and_resilience(self) -> None:
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rc_scan = main(["scan", str(root), "--format", "json", "--no-color"])
            self.assertEqual(rc_scan, 0)
            rc_apply = main(["apply", "minimal", str(root)])
            self.assertEqual(rc_apply, 0)

            import os
            weird_name = "my [weird] & 'quoted' repo" if os.name == "nt" else "my <weird> & quoted repo"
            weird = root / weird_name
            weird.mkdir()
            (weird / ".mcp.json").write_text("{broken json!!!", encoding="utf-8")
            (weird / "CLAUDE.md").write_bytes(b"\xff\xfe\x00invalid utf8")
            card_path = root / "weird_card.svg"
            self.assertEqual(main(["card", str(weird), "-o", str(card_path)]), 0)
            ET.fromstring(card_path.read_text(encoding="utf-8"))

    def test_diff_and_ctxflame_dir_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            create_demo_workspace(root)
            snap1 = root / "s1.json"
            snap2 = root / "s2.json"
            self.assertEqual(main(["scan", str(root), "--format", "json", "-o", str(snap1)]), 0)
            self.assertEqual(main(["apply", "devops", str(root), "--yes"]), 0)
            self.assertEqual(main(["scan", str(root), "--format", "json", "-o", str(snap2)]), 0)
            self.assertEqual(main(["diff", "--base", str(snap1), "--head", str(snap2)]), 0)
            d1 = json.loads(snap1.read_text(encoding="utf-8"))
            d2 = json.loads(snap2.read_text(encoding="utf-8"))
            self.assertLess(d2["summary"]["total_tokens"], d1["summary"]["total_tokens"])
            self.assertEqual(main(["restore", str(root)]), 0)


if __name__ == "__main__":
    unittest.main()
