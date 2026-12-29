"""Unit tests for Editor-in-Chief (`agents/editor_chief.py`) and Meta-Supervisor (`agents/supervisor.py`)."""

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief, supervisor


class TestEditorChiefAndSupervisor(unittest.TestCase):
    def test_editor_rejects_hollow_anthropic_trojan_script(self):
        """Must reject the exact hollow 2026-12-28 'Anthropic trojan / 267 comments / twitter.com' pattern."""
        hollow_news = {
            "lead": {
                "headline": "Anthropic engineer confirms putting a trojan in Claude Desktop",
                "summary": "Anthropic engineer confirms putting a trojan in Claude Desktop.",
                "sourceName": "Hacker News",
                "sourceDomain": "twitter.com",
                "url": "https://twitter.com/addyosmani/status/2137276318526148657",
                "points": 956,
                "comments": 267,
            }
        }
        hollow_sb = {
            "lead": hollow_news["lead"],
            "fullScript": (
                "Anthropic engineer confirms putting a trojan in Claude Desktop. "
                "Anthropic engineer confirms putting a trojan in Claude Desktop. "
                "In short, Anthropic engineer confirms putting a trojan in Claude Desktop. "
                "Over 267 comments are discussing this on twitter.com. "
                "Would you try Anthropic based on this update, or wait for more details?"
            ),
            "beats": [
                {"module": "kinetic_headline", "narration": "Anthropic engineer confirms putting a trojan in Claude Desktop."},
                {"module": "workflow_diagram", "narration": "Anthropic engineer confirms putting a trojan in Claude Desktop.",
                 "data": {"nodes": [
                     {"num": 1, "sub": "Anthropic trojan confirmed"},
                     {"num": 2, "sub": "267 comments"},
                     {"num": 3, "sub": "twitter.com"},
                     {"num": 4, "sub": "Anthropic trojan confirmed"},
                 ]}},
                {"module": "quote_debate", "narration": "In short, Anthropic engineer confirms putting a trojan in Claude Desktop."},
                {"module": "comparison_cards", "narration": "Over 267 comments are discussing this on twitter.com.",
                 "data": {"comparison": {"leftLabel": "REPLIES", "leftValue": "267 comments", "rightLabel": "LINK", "rightValue": "twitter.com"}}},
                {"module": "closing_split", "narration": "Would you try Anthropic based on this update, or wait for more details?",
                 "data": {"question": "Would you try Anthropic based on this update, or wait for more details?",
                          "sideALabel": "TRY IT", "sideASub": "Anthropic", "sideBLabel": "WAIT & SEE", "sideBSub": "Need more details"}},
            ],
        }
        with patch.object(editor_chief, "_call_strongest_gemini", return_value=({}, "", "offline_test")):
            report = editor_chief.evaluate_script(
                storyboard=hollow_sb,
                news=hollow_news,
                playbook_path=str(ROOT / "data" / "editorial_playbook.json"),
                require_visual_critic=False,
            )
        self.assertFalse(report["journalismPassed"])
        self.assertFalse(report["publishApproved"])
        self.assertLess(report["overallScore"], 9.0)
        hard_blob = " | ".join(report["hardFails"]).lower()
        self.assertIn("context_depth", hard_blob)
        self.assertIn("no_repetition", hard_blob)
        self.assertIn("clean_metadata", hard_blob)
        self.assertIn("tone_matched_cta", hard_blob)
        self.assertIn("trojan", report["diagnostics"]["unexplainedJargon"])

    def test_editor_approves_rich_grounded_script_and_checks_visual_critic(self):
        rich_news = {
            "lead": {
                "headline": "Security researchers find hidden backdoor inside fake coding plugin",
                "summary": (
                    "Independent researchers discovered a fake editor plugin that secretly installed malware on developer laptops. "
                    "The harmful add-on disguised itself as a popular helper tool and copied saved login tokens to an outside server. "
                    "The store removed the package within hours and advised users to revoke active sign-in keys and run a scan."
                ),
                "sourceName": "TechCrunch",
                "sourceDomain": "techcrunch.com",
                "url": "https://techcrunch.com/2026/12/28/fake-plugin-malware",
            }
        }
        rich_sb = {
            "lead": rich_news["lead"],
            "fullScript": (
                "A fake coding plugin quietly stole passwords from developers. "
                "It disguised itself as a popular helper add-on before slipping malware, meaning harmful software, onto laptops. "
                "Once installed, that secret entry copied saved sign-in keys to an outside server. "
                "The plugin store pulled the package and urged anyone affected to reset logins right away. "
                "After a scare like this, would you audit every add-on, or uninstall third-party plugins entirely?"
            ),
            "beats": [
                {"module": "kinetic_headline", "narration": "A fake coding plugin quietly stole passwords from developers."},
                {"module": "workflow_diagram", "narration": "It disguised itself as a popular helper add-on before slipping malware, meaning harmful software, onto laptops.",
                 "data": {"nodes": [
                     {"num": 1, "sub": "Fake helper plugin"},
                     {"num": 2, "sub": "Hidden harmful software"},
                     {"num": 3, "sub": "Stole sign-in keys"},
                     {"num": 4, "sub": "Store removed package"},
                 ]}},
                {"module": "timeline_scrubber", "narration": "Once installed, that secret entry copied saved sign-in keys to an outside server.",
                 "data": {"events": [
                     {"tag": "01", "label": "DISGUISE", "desc": "Cloned popular tool name"},
                     {"tag": "02", "label": "LEAK", "desc": "Sent login keys out"},
                 ]}},
                {"module": "quote_debate", "narration": "The plugin store pulled the package and urged anyone affected to reset logins right away."},
                {"module": "closing_split", "narration": "After a scare like this, would you audit every add-on, or uninstall third-party plugins entirely?",
                 "data": {"question": "Audit every add-on, or uninstall third-party plugins?",
                          "sideALabel": "AUDIT THEM", "sideASub": "Check permissions", "sideBLabel": "UNINSTALL", "sideBSub": "Cut the risk"}},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            vc_fail = Path(td) / "vc_fail.json"
            vc_pass = Path(td) / "vc_pass.json"
            vc_fail.write_text(json.dumps({"comparison": {"passedTarget": False}}))
            vc_pass.write_text(json.dumps({"comparison": {"passedTarget": True}}))

            with patch.object(editor_chief, "_call_strongest_gemini", return_value=({}, "", "offline_test")):
                rep_fail_vc = editor_chief.evaluate_script(
                    rich_sb, rich_news, str(ROOT / "data" / "editorial_playbook.json"), str(vc_fail), require_visual_critic=True
                )
                rep_pass = editor_chief.evaluate_script(
                    rich_sb, rich_news, str(ROOT / "data" / "editorial_playbook.json"), str(vc_pass), require_visual_critic=True
                )
            self.assertTrue(rep_fail_vc["journalismPassed"], rep_fail_vc)
            self.assertGreaterEqual(rep_fail_vc["overallScore"], 9.2, rep_fail_vc)
            self.assertFalse(rep_fail_vc["publishApproved"])
            self.assertTrue(rep_pass["publishApproved"])

    def test_supervisor_blocks_locked_files_logs_decision_and_prepends_summary(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "data").mkdir(parents=True)
            (td / "config").mkdir(parents=True)
            (td / "state").mkdir(parents=True)
            shutil.copy2(ROOT / "data" / "editorial_playbook.json", td / "data" / "editorial_playbook.json")
            shutil.copy2(ROOT / "config" / "optimization_rules.json", td / "config" / "optimization_rules.json")
            decisions_path = td / "data" / "supervisor_decisions.json"
            decisions_path.write_text(json.dumps({"version": 1, "decisions": []}))
            ec_path = td / "state" / "editor_chief_report.json"
            ec_path.write_text(json.dumps({"overallScore": 5.2, "journalismPassed": False, "publishApproved": False, "hardFails": ["clean_metadata"]}))
            vc_path = td / "state" / "quality_comparison.json"
            vc_path.write_text(json.dumps({"comparison": {"passedTarget": True, "ourQuality": {"overallScore": 88.0}}}))
            sum_path = td / "step_summary.md"
            sum_path.write_text("EXISTING STEP CONTENT\n")

            # 1. Attempting to edit a locked workflow file MUST be blocked
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(sum_path)}):
                res_blocked = supervisor.run_supervisor(
                    report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                    decisions_path=str(decisions_path),
                    repo_root=str(td),
                    skip_tests=True,
                    proposed_override={
                        "weakestAgent": "editor_chief",
                        "diagnosis": "Tried modifying workflow",
                        "proposedFile": ".github/workflows/daily_run.yml",
                        "proposedPatch": {"bad": True},
                    },
                )
            self.assertEqual(res_blocked["decision"]["status"], "blocked_safety_guard")

            # 2. Attempting to lower minJournalismScore below 9.2 (including 9.0) MUST be blocked
            res_floor = supervisor.run_supervisor(
                report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                decisions_path=str(decisions_path),
                repo_root=str(td),
                skip_tests=True,
                proposed_override={
                    "weakestAgent": "editor_chief",
                    "diagnosis": "Tried lowering bar",
                    "proposedFile": "data/editorial_playbook.json",
                    "proposedPatch": {"minJournalismScore": 9.0, "requireVisualCriticPass": False},
                },
            )
            self.assertEqual(res_floor["decision"]["status"], "blocked_safety_guard")
            pb_after = json.loads((td / "data" / "editorial_playbook.json").read_text())
            self.assertGreaterEqual(pb_after["minJournalismScore"], 9.2)
            self.assertTrue(pb_after["requireVisualCriticPass"])

            # 3. Valid allowlisted patch waits for >=2 consecutive same-bottleneck runs, then applies, saves backupBefore, and auto-reverts on score drop!
            opt_before = json.loads((td / "config" / "optimization_rules.json").read_text())
            old_hook = opt_before["introHookSec"]
            new_hook = 1.9 if old_hook != 1.9 else 1.75
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(sum_path)}):
                res_first = supervisor.run_supervisor(
                    report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                    decisions_path=str(decisions_path),
                    repo_root=str(td),
                    skip_tests=True,
                    proposed_override={
                        "weakestAgent": "vision_critic",
                        "diagnosis": "Tighten intro hook",
                        "proposedFile": "config/optimization_rules.json",
                        "proposedPatch": {"introHookSec": new_hook},
                    },
                )
            self.assertEqual(res_first["decision"]["status"], "skipped_streak")
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(sum_path)}):
                res_ok = supervisor.run_supervisor(
                    report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                    decisions_path=str(decisions_path),
                    repo_root=str(td),
                    skip_tests=True,
                    proposed_override={
                        "weakestAgent": "vision_critic",
                        "diagnosis": "Tighten intro hook",
                        "proposedFile": "config/optimization_rules.json",
                        "proposedPatch": {"introHookSec": new_hook},
                    },
                )
            self.assertEqual(res_ok["decision"]["status"], "applied")
            self.assertEqual(json.loads((td / "config" / "optimization_rules.json").read_text())["introHookSec"], new_hook)

            # Next run drops score -> must auto-revert introHookSec back to old_hook!
            ec_path.write_text(json.dumps({"overallScore": 3.0, "journalismPassed": False, "publishApproved": False, "hardFails": ["drop"]}))
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(sum_path)}):
                res_rev = supervisor.run_supervisor(
                    report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                    decisions_path=str(decisions_path),
                    repo_root=str(td),
                    skip_tests=True,
                    proposed_override={"weakestAgent": "none", "diagnosis": "Regression detected", "proposedFile": "", "proposedPatch": {}},
                )
            self.assertEqual(json.loads((td / "config" / "optimization_rules.json").read_text())["introHookSec"], old_hook)
            stored = json.loads(decisions_path.read_text())["decisions"]
            self.assertTrue(any(d["status"] == "reverted_regression" for d in stored))
            self.assertEqual(len(res_rev["executiveSummary"]), 5)

            summary_txt = sum_path.read_text()
            self.assertTrue(summary_txt.startswith("## Executive Summary (Meta-Supervisor)"))
            self.assertLess(summary_txt.index("## Executive Summary"), summary_txt.index("EXISTING STEP CONTENT"))

        # Confirm real repo protected files remain untouched in tests
        ok, _ = supervisor.is_path_allowed("data/posted_stories.json")
        self.assertFalse(ok)
        ok_hist, _ = supervisor.is_path_allowed("data/posted_history.json")
        self.assertFalse(ok_hist)
        ok2, _ = supervisor.is_path_allowed("remotion/src/components/Presenter.tsx")
        self.assertFalse(ok2)
        ok3, _ = supervisor.is_path_allowed("generate_audio.py")
        self.assertFalse(ok3)

    def test_self_coder_blocks_finalization_when_journalism_fails(self):
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import self_coder

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            qr_path = td / "quality_comparison.json"
            er_path = td / "editor_chief_report.json"
            sr_path = td / "optimization_rules.json"
            ps_path = td / "pipeline_state.json"
            shutil.copy2(ROOT / "config" / "optimization_rules.json", sr_path)
            ps_path.write_text(json.dumps({
                "version": 2, "finalized": False, "mode": "bootcamp", "iteration": 0,
                "consecutivePasses": 0, "requiredConsecutivePasses": 1,
                "targetQualityScore": 90, "minDimensionScore": 82,
                "minDriveScore": 88, "minViralScore": 88,
                "best_score": None, "best_config": {}, "history": [],
            }))
            # Strong visual score (92.0 overall, every dimension >= 90, Drive/Viral >= 89)
            qr_path.write_text(json.dumps({
                "dualBenchmarks": {
                    "driveReference": {"score": 89.0},
                    "liveViralCompetitor": {"score": 89.0},
                },
                "comparison": {
                    "ourQuality": {"hookClarity": 92, "visualPacing": 90, "captionReadability": 94, "audioMix": 92, "scriptTightness": 92, "overallScore": 92.0},
                    "competitorQuality": {"hookClarity": 88, "visualPacing": 88, "captionReadability": 88, "audioMix": 88, "scriptTightness": 88, "overallScore": 88.0},
                },
            }))

            # 1. Missing editor report blocks finalization
            r_miss = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertTrue(r_miss["visualPassed"])
            self.assertFalse(r_miss["journalismPassed"])
            self.assertFalse(r_miss["finalized"])
            self.assertEqual(r_miss["mode"], "bootcamp")

            # 2. Failed journalism report (6.4/10 with hard fail) blocks finalization
            er_path.write_text(json.dumps({"overallScore": 6.4, "journalismPassed": False, "hardFails": ["clean_metadata"]}))
            r_fail = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertFalse(r_fail["journalismPassed"])
            self.assertFalse(r_fail["finalized"])

            # 3. Borderline score 9.1/10 blocks finalization even if flag were true
            er_path.write_text(json.dumps({"overallScore": 9.1, "journalismPassed": True, "hardFails": []}))
            r_low = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertFalse(r_low["journalismPassed"])
            self.assertFalse(r_low["finalized"])

            # 4. Passing visual (92.0), dual benchmarks (89/89), and journalism (9.2/10, 0 hard fails) finalizes
            er_path.write_text(json.dumps({"overallScore": 9.2, "journalismPassed": True, "hardFails": []}))
            r_pass = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertTrue(r_pass["visualPassed"])
            self.assertTrue(r_pass["journalismPassed"])
            self.assertTrue(r_pass["passed"])
            self.assertTrue(r_pass["finalized"])
            self.assertEqual(r_pass["mode"], "daily")


if __name__ == "__main__":
    unittest.main()
