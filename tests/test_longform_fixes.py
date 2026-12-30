"""Unit tests for bootcamp-long run 52583647023 fixes and bootcamp-short .gitignore exit-code-1 fix."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief
import generate_longform_audio
import generate_longform_plan


def _rich_article_body(label: str) -> str:
    sents = [
        f"{label} gives small engineering teams faster local workflows with predictable monthly costs.",
        f"Engineers measured memory usage, startup latency, and energy draw across consumer laptops and desktops.",
        f"Privacy reviewers checked every default data setting so customers understand what leaves their device.",
        f"Documentation explains rollback procedures, billing alerts, and practical backup plans before production rollouts.",
        f"Independent testers ran week-long stability checks covering heavy traffic spikes and graceful error recovery.",
        f"Small startups noted that reliable support and transparent limits matter more than flashy benchmark headlines.",
        f"Security teams advised keeping a secondary provider configured to protect apps from sudden service blocks.",
        f"Product designers praised clearer onboarding guides built for everyday users without deep coding experience.",
        f"Early adopters shared tips on caching repeated requests, lowering wait times, and cutting cloud bills.",
        f"Industry analysts expect stronger competition to push prices lower while raising baseline reliability standards.",
    ]
    return " ".join(sents * 2)


class TestLongformChunkedAudioParity(unittest.TestCase):
    def test_split_narration_chunks_caps_word_count_without_dropping_words(self):
        long_text = " ".join(
            f"Sentence {i} explains how developers test local tools safely without surprise outages."
            for i in range(1, 35)
        )
        chunks = generate_longform_audio.split_narration_chunks(long_text, max_words=100)
        self.assertGreaterEqual(len(chunks), 3)
        for ch in chunks:
            self.assertLessEqual(len(ch.split()), 100)
        self.assertEqual(" ".join(chunks).split(), long_text.split())

    def test_chunked_concat_preserves_duration_parity_and_prevents_short_probe_bleed(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg required")

        calls = []

        def fake_synth(text: str, out_mp3: str):
            words = text.split()
            calls.append(len(words))
            # Emit real audible tone MP3 (~0.30s per word ≈ 200 WPM, min 1.2s)
            dur = max(1.2, round(len(words) * 0.30, 2))
            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={dur}",
                    "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k", out_mp3,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            step = (dur - 0.1) / max(1, len(words))
            return [
                {"word": w, "start": round(0.05 + i * step, 3), "end": round(0.05 + (i + 0.9) * step, 3)}
                for i, w in enumerate(words)
            ]

        ch1_text = " ".join(f"Chapter one line {i} describes practical updates cleanly." for i in range(1, 10))
        ch2_text = " ".join(f"Chapter two line {i} explains real consumer privacy impact." for i in range(1, 10))
        plan = {
            "format": "long",
            "title": "Weekly Tech Deep Dive",
            "lead": {
                "headline": "Weekly Tech Deep Dive",
                "summary": _rich_article_body("OpenAI"),
                "articleBody": _rich_article_body("OpenAI"),
            },
            "chapters": [
                {"index": 0, "id": "intro", "label": "INTRO", "title": "Intro", "narration": ch1_text, "statValue": "2 SHIFTS"},
                {"index": 1, "id": "outro", "label": "OUTRO", "title": "Outro", "narration": ch2_text + " Which update helps you most?", "statValue": "YOUR TAKE"},
            ],
            "audioMix": {"bgmMood": "ambient_pulse", "bgmVolumeDb": -25.0, "duckingDepthDb": -14.0, "sfxDensity": "low"},
        }

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            out_mp3 = p / "longform_mix.mp3"
            sfx_dir = p / "sfx"
            vc_path = p / "quality_comparison.json"
            # Simulate a 35.4s Short report sitting in state/quality_comparison.json!
            vc_path.write_text(
                json.dumps(
                    {
                        "comparison": {"passedTarget": True, "ourQuality": {"overallScore": 91.5}},
                        "ourDetails": {"audioProbe": {"videoPresent": True, "hasAudio": True, "durationSec": 35.37}},
                    }
                ),
                encoding="utf-8",
            )

            res = generate_longform_audio.build_chunked_longform_audio(
                plan,
                str(out_mp3),
                sfx_dir=str(sfx_dir),
                chunk_synth_fn=fake_synth,
                max_words_per_chunk=45,  # forces sub-chunking per chapter
            )
            self.assertGreaterEqual(len(calls), 4)
            self.assertGreaterEqual(res["durationSec"] + 0.5, res["lastWordEndSec"])
            self.assertEqual(plan["audioProbe"]["durationSec"], res["durationSec"])
            self.assertTrue(plan["audioProbe"]["hasAudio"])
            self.assertGreater(plan["chapters"][1]["startSec"], plan["chapters"][0]["startSec"])

            # editor_chief MUST NOT bleed the Short's 35.37s audioProbe onto format="long"!
            with mock.patch.object(editor_chief, "_call_strongest_gemini", return_value=({}, "", "disabled")):
                report = editor_chief.evaluate_script(
                    storyboard=plan,
                    news={},
                    visual_critic_path=str(vc_path),
                    require_visual_critic=True,
                )
            self.assertTrue(report["audioScriptAlignment"]["passed"], report["audioScriptAlignment"])
            self.assertEqual(report["audioScriptAlignment"]["audioDurationSec"], res["durationSec"])
            self.assertFalse(any("audio_script_alignment" in h for h in report["hardFails"]), report["hardFails"])
            self.assertFalse(any("context_depth" in h for h in report["hardFails"]), report["hardFails"])


class TestLongformContextGate(unittest.TestCase):
    def test_rejects_hollow_social_repo_meta_and_falls_back_to_full_body(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            weekly = p / "weekly_stories.json"
            weekly.write_text(
                json.dumps(
                    [
                        {
                            "headline": "Anthropic engineer confirms putting a trojan in Claude Desktop",
                            "summary": "Anthropic engineer confirms putting a trojan in Claude Desktop.",
                            "sourceDomain": "twitter.com",
                            "url": "https://twitter.com/example/status/123",
                        },
                        {
                            "headline": "Marlin model release details on GitHub repository",
                            "summary": "See CONTRIBUTING.md for code updates guidelines and SECURITY.md for vulnerability disclosure.",
                            "sourceDomain": "github.com",
                            "url": "https://github.com/example/marlin",
                        },
                        {
                            "headline": "Paywalled chip story with short teaser only",
                            "summary": "Subscribe to continue reading this article.",
                            "sourceDomain": "example.com",
                            "url": "https://example.com/paywalled-chip-story",
                        },
                        {
                            "headline": "Open-weight AI update cuts cloud bills for small teams",
                            "summary": "Short rss blurb that triggers full-body extraction.",
                            "sourceDomain": "techcrunch.com",
                            "url": "https://techcrunch.com/2026/12/29/open-weight-ai-update",
                        },
                    ]
                ),
                encoding="utf-8",
            )

            def fake_fetch(url: str) -> dict:
                if "paywalled" in url:
                    return {"articleBody": "Subscribe now.", "paywalled": True, "wordCount": 2}
                if "github.com" in url:
                    return {"articleBody": "See CONTRIBUTING.md and SECURITY.md.", "wordCount": 5}
                body = _rich_article_body("Mistral")
                return {
                    "articleBody": body,
                    "summary": " ".join(body.split(". ")[:3]) + ".",
                    "summarySentences": [s.strip() for s in body.split(". ") if len(s.strip()) > 20],
                    "wordCount": len(body.split()),
                    "paywalled": False,
                    "loginGated": False,
                    "botBlocked": False,
                }

            with mock.patch("fetch_news.fetch_url", side_effect=RuntimeError("offline")):
                stories = generate_longform_plan.collect_weekly_stories(
                    str(weekly),
                    target_count=4,
                    require_full_context=True,
                    min_required=1,
                    fetch_fn=fake_fetch,
                    hn_comments_fn=lambda *a, **kw: [],
                )
            self.assertEqual(len(stories), 1)
            self.assertIn("Open-weight AI update", stories[0]["facts"]["headline"])
            self.assertGreaterEqual(len(stories[0]["raw"]["articleBody"].split()), 250)

            plan = generate_longform_plan.build_longform_storyboard(
                rules_path=str(ROOT / "config" / "longform_rules.json"),
                weekly_state_path=str(weekly),
                story_count=1,
                require_full_context=True,
                min_required=1,
                fetch_fn=fake_fetch,
                hn_comments_fn=lambda *a, **kw: [],
            )
            self.assertTrue(plan["lead"]["articleBody"])
            self.assertTrue(plan["fullScript"])
            self.assertGreaterEqual(plan["lead"]["verifiedStoryCount"], 1)

            with mock.patch.object(editor_chief, "_call_strongest_gemini", return_value=({}, "", "disabled")):
                rep = editor_chief.evaluate_script(storyboard=plan, news={}, require_visual_critic=False)
            self.assertFalse(any("context_depth" in h for h in rep["hardFails"]), rep["hardFails"])
            self.assertGreaterEqual(rep["rubricScores"]["contextDepth"], 9.0)

    def test_refuses_hollow_script_when_zero_verified_stories_exist(self):
        with tempfile.TemporaryDirectory() as td:
            weekly = Path(td) / "weekly_stories.json"
            weekly.write_text(
                json.dumps(
                    [
                        {
                            "headline": "Bare tweet thread about AI rumors today",
                            "summary": "267 comments on twitter.com",
                            "sourceDomain": "twitter.com",
                            "url": "https://twitter.com/user/status/999",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            with mock.patch("fetch_news.fetch_url", side_effect=RuntimeError("offline")):
                with self.assertRaises(RuntimeError):
                    generate_longform_plan.build_longform_storyboard(
                        weekly_state_path=str(weekly),
                        story_count=3,
                        require_full_context=True,
                        min_required=1,
                        fetch_fn=lambda _u: {"articleBody": "", "wordCount": 0},
                    )


class TestBootcampGitignoreAndVideoFlag(unittest.TestCase):
    def test_ready_queue_files_are_not_gitignored_while_root_outputs_stay_ignored(self):
        not_ignored = [
            "ready_queue/short/20261229T182144Z_test/metadata.json",
            "ready_queue/short/20261229T182144Z_test/storyboard.json",
            "ready_queue/short/20261229T182144Z_test/video.mp4",
            "ready_queue/long/20261229T182144Z_test/metadata.json",
            "ready_queue/long/20261229T182144Z_test/storyboard.json",
            "ready_queue/long/20261229T182144Z_test/thumbnail.jpg",
            "ready_queue/long/20261229T182144Z_test/video.mp4",
        ]
        for rel in not_ignored:
            proc = subprocess.run(["git", "check-ignore", "-q", rel], cwd=str(ROOT))
            self.assertNotEqual(proc.returncode, 0, f"Path should NOT be ignored by .gitignore: {rel}")

        still_ignored = ["video.mp4", "metadata.json", "storyboard.json", "thumbnail.jpg"]
        for rel in still_ignored:
            proc = subprocess.run(["git", "check-ignore", "-q", rel], cwd=str(ROOT))
            self.assertEqual(proc.returncode, 0, f"Root build output should remain ignored: {rel}")

    def test_longform_workflows_pass_video_flag_to_editor_chief(self):
        bc = (ROOT / ".github" / "workflows" / "bootcamp.yml").read_text(encoding="utf-8")
        wk = (ROOT / ".github" / "workflows" / "weekly_longform.yml").read_text(encoding="utf-8")
        self.assertIn("--video output/bootcamp_long.mp4", bc)
        self.assertIn("--video video_longform.mp4", wk)


if __name__ == "__main__":
    unittest.main()
