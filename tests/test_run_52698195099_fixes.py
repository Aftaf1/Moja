"""Unit tests for run 52698195099 fixes:
  - Slowed Quality Bootcamp cron (once daily, no hourly loop) + always-run long-form summary
  - Failure-triggered Daily Self-Optimization Agent with cooldown & loop guards
  - self_coder finalized=true preservation guard
  - Scriptwriter plain-English jargon check ('vulnerability')
  - Edge-TTS 1006 close-code recovery via <=45-word sub-chunk ffmpeg fallback
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generate_longform_audio
import generate_scene_plan
from scripts import self_coder


def _load_yaml_via_ruby(path: Path) -> dict:
    script = "require 'yaml'; require 'json'; puts JSON.generate(YAML.load_file(ARGV[0]))"
    out = subprocess.check_output(["ruby", "-e", script, str(path)], text=True)
    return json.loads(out)


class TestRun52698195099Fixes(unittest.TestCase):
    def test_bootcamp_cron_slowed_to_daily_and_long_summary_present(self):
        bc_path = ROOT / ".github" / "workflows" / "bootcamp.yml"
        data = _load_yaml_via_ruby(bc_path)
        on_block = data.get("on") or data.get("true") or {}
        cron = on_block["schedule"][0]["cron"]
        self.assertEqual(cron, "0 3 * * *")
        self.assertNotIn("*/30", bc_path.read_text(encoding="utf-8"))
        self.assertIn("Log bootcamp-long editor_chief & Vision Critic summary", bc_path.read_text(encoding="utf-8"))

    def test_optimize_workflow_reacts_to_bootcamp_failures_with_cooldown(self):
        opt_path = ROOT / ".github" / "workflows" / "optimize_weekly.yml"
        data = _load_yaml_via_ruby(opt_path)
        on_block = data.get("on") or data.get("true") or {}
        self.assertEqual(on_block["schedule"][0]["cron"], "0 2 * * *")
        wf_run = on_block["workflow_run"]
        self.assertEqual(
            wf_run["workflows"],
            [
                "Quality Bootcamp (Sequential Clean-Runner Short + Long)",
                "Daily Run",
                "Weekly Long-Form Roundup (8-10 min)",
            ],
        )
        self.assertEqual(wf_run["types"], ["completed"])
        self.assertEqual(data["concurrency"]["group"], "self-optimizer")
        self.assertFalse(data["concurrency"]["cancel-in-progress"])
        self.assertEqual(data["permissions"]["issues"], "write")
        self.assertEqual(data["jobs"]["optimize"]["timeout-minutes"], 15)
        job_if = data["jobs"]["optimize"]["if"]
        self.assertIn("workflow_run.conclusion == 'failure'", job_if)
        self.assertIn("head_branch == 'main'", job_if)
        raw = opt_path.read_text(encoding="utf-8")
        self.assertIn("scripts/optimize_guard.py check", raw)
        self.assertIn("scripts/optimize_guard.py report-crash --open-issue", raw)
        self.assertIn("--max-fixes-24h 2", raw)
        self.assertIn("actions/checkout@v7", raw)

    def test_optimize_guard_enforces_dedup_cooldown_and_24h_cap(self):
        from datetime import datetime, timedelta, timezone
        from scripts import optimize_guard

        with tempfile.TemporaryDirectory() as td:
            st_path = str(Path(td) / "optimize_cooldown.json")
            t0 = datetime(2026, 12, 30, 8, 0, tzinfo=timezone.utc)

            # 1. First failure trigger allowed
            r1 = optimize_guard.evaluate_trigger_guard(
                event_name="workflow_run", workflow_name="Daily Run", run_id="101", conclusion="failure",
                state_path=st_path, cooldown_hours=6.0, max_fixes_24h=2, now_utc=t0,
            )
            self.assertFalse(r1["skip"])
            self.assertEqual(r1["fixesInLast24h"], 1)

            # 2. Duplicate run_id skipped
            r_dup = optimize_guard.evaluate_trigger_guard(
                event_name="workflow_run", workflow_name="Daily Run", run_id="101", conclusion="failure",
                state_path=st_path, cooldown_hours=6.0, max_fixes_24h=2, now_utc=t0 + timedelta(hours=8),
            )
            self.assertTrue(r_dup["skip"])
            self.assertIn("duplicate_run_id", r_dup["reason"])

            # 3. Cooldown active within 6h skipped
            r_cd = optimize_guard.evaluate_trigger_guard(
                event_name="workflow_run", workflow_name="Quality Bootcamp", run_id="102", conclusion="failure",
                state_path=st_path, cooldown_hours=6.0, max_fixes_24h=2, now_utc=t0 + timedelta(hours=2),
            )
            self.assertTrue(r_cd["skip"])
            self.assertIn("cooldown_active", r_cd["reason"])

            # 4. Second failure trigger after 6h allowed (hits 2/2)
            r2 = optimize_guard.evaluate_trigger_guard(
                event_name="workflow_run", workflow_name="Quality Bootcamp", run_id="102", conclusion="failure",
                state_path=st_path, cooldown_hours=6.0, max_fixes_24h=2, now_utc=t0 + timedelta(hours=7),
            )
            self.assertFalse(r2["skip"])
            self.assertEqual(r2["fixesInLast24h"], 2)

            # 5. Third failure trigger inside rolling 24h capped even after 6h cooldown!
            r_cap = optimize_guard.evaluate_trigger_guard(
                event_name="workflow_run", workflow_name="Daily Run", run_id="103", conclusion="failure",
                state_path=st_path, cooldown_hours=6.0, max_fixes_24h=2, now_utc=t0 + timedelta(hours=14),
            )
            self.assertTrue(r_cap["skip"])
            self.assertIn("max_auto_fix_cap_reached", r_cap["reason"])

            # 6. Hard-crash classifier flags exit code / Edge-TTS 1006 cleanly
            is_hard, detail = optimize_guard.classify_hard_crash(
                "Quality Bootcamp", ["bootcamp-long :: Synthesize locked-voice long-form audio (exit code 1)"]
            )
            self.assertTrue(is_hard)
            self.assertIn("Quality Bootcamp", detail)

    def test_self_coder_preserves_finalized_true_without_overwriting_rules(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            ps_path = p / "pipeline_state.json"
            rules_path = p / "optimization_rules.json"
            qr_path = p / "quality_comparison.json"

            orig_rules = {"maxMicroFrameHoldSec": 1.6, "endingStyle": "hybrid_loop_split"}
            rules_path.write_text(json.dumps(orig_rules), encoding="utf-8")
            ps_path.write_text(
                json.dumps(
                    {
                        "version": 2,
                        "finalized": True,
                        "mode": "daily",
                        "best_score": 91.5,
                        "best_iteration": 41,
                        "iteration": 41,
                        "lastOverallScore": 91.5,
                    }
                ),
                encoding="utf-8",
            )
            # Even with a low failing quality report, finalized=true MUST stay untouched!
            qr_path.write_text(
                json.dumps(
                    {
                        "comparison": {
                            "ourQuality": {
                                "overallScore": 55.0,
                                "hookClarity": 55.0,
                                "visualPacing": 40.0,
                                "captionReadability": 60.0,
                                "audioMix": 60.0,
                                "scriptTightness": 60.0,
                            },
                            "competitorQuality": {"overallScore": 90.0},
                        }
                    }
                ),
                encoding="utf-8",
            )

            res = self_coder.apply_bootcamp_step(
                quality_report_path=str(qr_path),
                shorts_rules_path=str(rules_path),
                pipeline_state_path=str(ps_path),
            )
            self.assertTrue(res["finalized"])
            self.assertTrue(res.get("skippedBecauseFinalized"))
            self.assertEqual(res["edits"], [])
            self.assertEqual(json.loads(rules_path.read_text(encoding="utf-8")), orig_rules)
            self.assertTrue(json.loads(ps_path.read_text(encoding="utf-8"))["finalized"])

    def test_plain_english_jargon_explains_vulnerability_once(self):
        raw = "Researchers disclosed a serious vulnerability in the desktop app today."
        explained = generate_scene_plan.explain_unexplained_jargon(raw)
        self.assertIn("weak spot", explained.lower())
        # Calling again on already-explained text must NOT duplicate the explanation
        twice = generate_scene_plan.explain_unexplained_jargon(explained)
        self.assertEqual(twice, explained)

    def test_synth_chapter_locked_recovers_from_edge_tts_1006_via_subchunks(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg required")

        seen_word_counts = []

        def flaky_attempt(text: str, out_mp3: str):
            wc = len(text.split())
            seen_word_counts.append(wc)
            # Simulate Microsoft Edge-TTS 1006 disconnect on full chapters (>45 words)
            if wc > generate_longform_audio.FALLBACK_SUBCHUNK_WORDS:
                raise RuntimeError("The service closed the connection before sending any audio (close code 1006).")
            dur = max(0.8, round(wc * 0.2, 2))
            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={dur}",
                    "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k", out_mp3,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            step = (dur - 0.1) / max(1, wc)
            return [
                {"word": w, "start": round(0.04 + i * step, 3), "end": round(0.04 + (i + 0.85) * step, 3)}
                for i, w in enumerate(text.split())
            ]

        long_chapter = " ".join(
            f"Sentence {i} explains concrete user privacy updates and practical backup habits clearly."
            for i in range(1, 10)
        )
        with tempfile.TemporaryDirectory() as td:
            out_mp3 = str(Path(td) / "recovered_chapter.mp3")
            words = generate_longform_audio.synth_chapter_locked(
                long_chapter,
                out_mp3,
                synth_attempt_fn=flaky_attempt,
                sleep_fn=lambda _s: None,
            )
            self.assertEqual(len(words), len(long_chapter.split()))
            self.assertGreater(generate_longform_audio.probe_duration(out_mp3), 5.0)
            self.assertTrue(any(wc <= generate_longform_audio.FALLBACK_SUBCHUNK_WORDS for wc in seen_word_counts))
            # Monotonic word timings across concatenated fallback sub-chunks
            for i in range(1, len(words)):
                self.assertGreaterEqual(words[i]["start"], words[i - 1]["start"])


if __name__ == "__main__":
    unittest.main()
