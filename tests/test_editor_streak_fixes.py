"""Unit tests for editor_chief rejection-streak fixes:
  - Repo-meta boilerplate stripping (CONTRIBUTING.md, SECURITY.md, eval_results/)
  - Leading model subject extraction ('Marlin-4B ... beating Mistral 24B' -> 'Marlin-4B')
  - Rubric breakdown logging in editor_chief output & state
  - Targeted single rewrite pass for 8.5-9.19 drafts (keeping >= 9.2/10 untouched)
  - Workflow cadence check (no 30-min/hourly crons burning Actions minutes)
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief
import fetch_news
import generate_scene_plan
from scripts import targeted_rewrite


class TestEditorStreakFixes(unittest.TestCase):
    def test_fetch_news_strips_github_repo_meta_boilerplate(self):
        filler = "".join(
            f"<p>Marlin-4B runs local reasoning step {i} quickly on laptops using less memory than older models.</p>"
            for i in range(1, 20)
        )
        raw_html = (
            "<article class='markdown-body'>"
            f"{filler}"
            "<p>See CONTRIBUTING.md for code updates guidelines and SECURITY.md for vulnerability disclosure.</p>"
            "<p>Full benchmark logs live inside eval_results/summary.json for reproducible testing.</p>"
            "</article>"
        )
        res = fetch_news.extract_article_body(raw_html, url="https://github.com/simeronAI/marlin")
        body_low = res["articleBody"].lower()
        self.assertNotIn("contributing.md", body_low)
        self.assertNotIn("security.md", body_low)
        self.assertNotIn("eval_results/", body_low)
        self.assertIn("marlin-4b", body_low)

    def test_extract_facts_picks_leading_model_over_comparison_baseline(self):
        facts = generate_scene_plan.extract_facts(
            {
                "headline": "Marlin-4B, 2.6 GB model beating Mistral 24B and Gemma 12B at 115T/s",
                "summary": (
                    "See CONTRIBUTING.md for code updates guidelines and SECURITY.md for vulnerability disclosure. "
                    "Marlin-4B fits inside 2.6 GB of memory and runs locally on everyday laptops."
                ),
                "sourceDomain": "github.com",
            }
        )
        self.assertEqual(facts["subject"], "Marlin-4B")
        joined = " ".join(facts["sents"]).lower()
        self.assertNotIn("contributing.md", joined)
        self.assertNotIn("security.md", joined)

    def test_targeted_rewrite_lifts_near_miss_9_02_and_skips_other_bands(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            sb_path = p / "storyboard.json"
            news_path = p / "news_data.json"
            er_path = p / "editor_chief_report.json"

            sb = {
                "beats": [
                    {"id": "b1", "narration": "A tiny new model runs fast on everyday laptops."},
                    {"id": "b2", "narration": "It fixes a vulnerability without cloud bills."},
                    {"id": "b3", "narration": "Would you test local AI or stay on cloud?"},
                ],
                "fullScript": "A tiny new model runs fast on everyday laptops. It fixes a vulnerability without cloud bills. Would you test local AI or stay on cloud?",
            }
            news = {"lead": {"headline": "Marlin-4B beats larger models", "summary": "Marlin-4B runs locally in 2.6 GB.", "articleBody": "Marlin-4B runs locally in 2.6 GB on laptops."}}
            sb_path.write_text(json.dumps(sb), encoding="utf-8")
            news_path.write_text(json.dumps(news), encoding="utf-8")

            # 1. Near-miss 9.02 -> rewrite improves to 9.42 and keeps it!
            er_path.write_text(
                json.dumps(
                    {
                        "overallScore": 9.02,
                        "rubricScores": {"contextDepth": 9.4, "clarityForNonExperts": 7.6, "noRepetition": 9.5, "cleanMetadata": 9.5, "toneMatchedCta": 9.2},
                        "hardFails": [],
                        "issues": ["Unexplained technical jargon for non-coders: vulnerability."],
                        "journalismPassed": False,
                        "publishApproved": False,
                    }
                ),
                encoding="utf-8",
            )
            res = targeted_rewrite.run_targeted_rewrite(
                storyboard_path=str(sb_path),
                news_path=str(news_path),
                editor_report_path=str(er_path),
                rewrite_llm_fn=lambda _prompt: (
                    [
                        "Marlin-4B packs strong AI speed into everyday laptops.",
                        "It patches a security flaw before attackers can abuse it.",
                        "Would you run local AI or stick with cloud tools?",
                    ],
                    "mock-llm",
                ),
                evaluate_fn=lambda **kw: {
                    "overallScore": 9.42,
                    "rubricScores": {"contextDepth": 9.5, "clarityForNonExperts": 9.4, "noRepetition": 9.5, "cleanMetadata": 9.6, "toneMatchedCta": 9.2},
                    "hardFails": [],
                    "journalismPassed": True,
                    "publishApproved": True,
                },
            )
            self.assertTrue(res["attempted"])
            self.assertTrue(res["rewritten"])
            self.assertTrue(res["journalismPassed"])
            self.assertEqual(res["scoreAfter"], 9.42)
            saved_er = json.loads(er_path.read_text(encoding="utf-8"))
            self.assertEqual(saved_er["overallScore"], 9.42)

            # 2. Regression (9.02 -> 8.80) MUST NOT overwrite original storyboard/report!
            orig_sb_txt = sb_path.read_text(encoding="utf-8")
            er_path.write_text(
                json.dumps({"overallScore": 9.02, "rubricScores": {"clarityForNonExperts": 7.6}, "hardFails": [], "journalismPassed": False}),
                encoding="utf-8",
            )
            res_reg = targeted_rewrite.run_targeted_rewrite(
                storyboard_path=str(sb_path),
                news_path=str(news_path),
                editor_report_path=str(er_path),
                rewrite_llm_fn=lambda _p: (["A.", "B.", "C."], "mock-llm"),
                evaluate_fn=lambda **kw: {"overallScore": 8.80, "rubricScores": {}, "hardFails": [], "journalismPassed": False, "publishApproved": False},
            )
            self.assertTrue(res_reg["attempted"])
            self.assertFalse(res_reg["rewritten"])
            self.assertEqual(sb_path.read_text(encoding="utf-8"), orig_sb_txt)

            # 3. Below 8.5 -> skip rewrite
            er_path.write_text(json.dumps({"overallScore": 6.91, "hardFails": [], "journalismPassed": False}), encoding="utf-8")
            res_low = targeted_rewrite.run_targeted_rewrite(storyboard_path=str(sb_path), news_path=str(news_path), editor_report_path=str(er_path))
            self.assertFalse(res_low["attempted"])
            self.assertIn("below_rewrite_band", res_low["reason"])

            # 4. Hollow source hard fail even at 8.9 -> skip rewrite
            er_path.write_text(
                json.dumps({"overallScore": 8.9, "hardFails": ["context_depth: hollow source"], "journalismPassed": False}),
                encoding="utf-8",
            )
            res_hol = targeted_rewrite.run_targeted_rewrite(storyboard_path=str(sb_path), news_path=str(news_path), editor_report_path=str(er_path))
            self.assertFalse(res_hol["attempted"])
            self.assertEqual(res_hol["reason"], "hollow_source_not_rewritable")

    def test_no_workflow_runs_every_30m_or_hourly_and_rewrite_wired(self):
        wf_dir = ROOT / ".github" / "workflows"
        for wf in sorted(wf_dir.glob("*.yml")):
            raw = wf.read_text(encoding="utf-8")
            self.assertNotIn("*/30", raw, f"30-min cron found in {wf}")
            for m in re.finditer(r"cron:\s*['\"]([^'\"]+)['\"]", raw):
                expr = m.group(1).strip()
                minute, hour = expr.split()[:2]
                self.assertFalse(minute.startswith("*/") or hour == "*", f"Sub-daily loop cron in {wf}: {expr}")
        self.assertIn("scripts/targeted_rewrite.py", (wf_dir / "daily_run.yml").read_text(encoding="utf-8"))
        self.assertIn("scripts/targeted_rewrite.py", (wf_dir / "bootcamp.yml").read_text(encoding="utf-8"))

    def test_editor_chief_logs_rubric_breakdown_to_stdout_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            sb_path = p / "sb.json"
            out_path = p / "report.json"
            sb_path.write_text(
                json.dumps(
                    {
                        "lead": {"headline": "Test Story", "summary": "Test Story."},
                        "beats": [{"narration": "Test Story."}],
                    }
                ),
                encoding="utf-8",
            )
            env = dict(**{k: v for k, v in __import__("os").environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")})
            proc = subprocess.run(
                [sys.executable, str(ROOT / "agents" / "editor_chief.py"), "--storyboard", str(sb_path), "--news", str(p / "missing.json"), "--skip-visual-check", "--out", str(out_path)],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("[editor_chief] rubric", proc.stdout)
            self.assertIn("weakest=", proc.stdout)
            payload = json.loads(proc.stdout[proc.stdout.index("{"):])
            self.assertIn("rubricScores", payload)
            self.assertIn("weakestDimension", payload)


if __name__ == "__main__":
    unittest.main()
