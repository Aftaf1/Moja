"""Unit tests verifying reference videos exclude total length and planner picks dynamic 25-45s (max 60s) duration."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generate_scene_plan
from scripts import competitor_agent


class TestDynamicDurationAndReferenceScope(unittest.TestCase):
    def test_reference_scoring_ignores_total_video_duration(self) -> None:
        craft = {
            "hookStyle": "fast stat pop",
            "visualMetaphors": "floating glass cards",
            "typographyAndColors": "crisp selection box",
        }
        cuts = {"cutsPerMin": 26.0, "avgShotLengthSec": 2.1}
        spec = {"sfxDensity": "medium"}

        with mock.patch.object(competitor_agent, "_get_gemini_client", return_value=None):
            short_ref = competitor_agent.score_competitor_reference_quality(
                {"title": "Short ref", "durationSec": 18, "craftNotes": craft},
                spec,
                cuts,
                craft,
            )
            long_ref = competitor_agent.score_competitor_reference_quality(
                {"title": "Long ref", "durationSec": 59, "craftNotes": craft},
                spec,
                cuts,
                craft,
            )

        self.assertEqual(short_ref["scores"], long_ref["scores"])
        self.assertTrue(short_ref["durationIgnoredForBenchmark"])
        self.assertIn("visual_style", short_ref["benchmarkScope"])
        self.assertIn("caption_layout", short_ref["benchmarkScope"])
        self.assertIn("pacing", short_ref["benchmarkScope"])

        comp = competitor_agent.compare_quality({"scores": short_ref["scores"]}, short_ref)
        self.assertTrue(comp["durationIgnoredForBenchmark"])
        self.assertEqual(comp["metricBasis"], "style_framing_captions_pacing_no_length_no_views")

    def test_local_reference_videos_do_not_benchmark_duration(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "ref_long.mp4").write_bytes(b"0" * 30_000)
            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"cutsPerMin": 25.0, "avgShotLengthSec": 2.1, "durationSec": 58.0}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"meanVolumeDb": -16.0, "durationSec": 58.0}),
            ):
                long_stats = competitor_agent.analyze_local_reference_videos(str(p))

            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"cutsPerMin": 25.0, "avgShotLengthSec": 2.1, "durationSec": 16.0}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"meanVolumeDb": -16.0, "durationSec": 16.0}),
            ):
                short_stats = competitor_agent.analyze_local_reference_videos(str(p))

        self.assertNotIn("avgDurationSec", long_stats)
        self.assertTrue(long_stats["durationIgnoredForBenchmark"])
        self.assertEqual(long_stats["scores"], short_stats["scores"])

    def test_planner_picks_duration_dynamically_by_story_depth(self) -> None:
        sparse_facts = {
            "headline": "Tool X adds dark mode",
            "sents": ["Tool X released a dark mode theme today."],
            "prices": [],
            "pcts": [],
            "mults": [],
            "stars_compact": "",
            "entities": ["Tool X"],
        }
        sparse_plan = generate_scene_plan.choose_target_duration(sparse_facts, "dev_tools", {"cutRhythm": "punchy"})
        self.assertGreaterEqual(sparse_plan["targetDurationSec"], 25)
        self.assertLessEqual(sparse_plan["targetDurationSec"], 30)
        self.assertEqual(sparse_plan["tier"], "tight_news_brief")
        self.assertTrue(sparse_plan["ignoreReferenceDuration"])

        medium_facts = {
            "headline": "OpenAI lowers API pricing by 40%",
            "sents": [
                "OpenAI cut developer API costs by 40% across its core reasoning model tier today.",
                "Smaller teams can now run automated customer support and code review workflows at lower cost.",
                "Competitors Anthropic and Google are expected to respond with updated enterprise tiers next week.",
            ],
            "prices": ["$2"],
            "pcts": ["40%"],
            "mults": [],
            "stars_compact": "",
            "entities": ["OpenAI", "Anthropic", "Google"],
        }
        med_plan = generate_scene_plan.choose_target_duration(medium_facts, "benchmarks_funding", {"cutRhythm": "punchy"})
        self.assertGreaterEqual(med_plan["targetDurationSec"], 31)
        self.assertLessEqual(med_plan["targetDurationSec"], 45)
        self.assertGreater(med_plan["targetDurationSec"], sparse_plan["targetDurationSec"])

        deep_sents = [
            "Independent security auditors discovered a critical memory isolation flaw inside three widely deployed enterprise AI inference gateways running across major public cloud regions today.",
            "The vulnerability allowed unauthenticated external callers to extract cached prompt history and system instructions across shared multi-tenant GPU servers under heavy traffic loads.",
            "Cloud providers immediately deployed emergency gateway patches covering roughly 78% of affected production clusters within four hours while warning smaller self-hosted teams to audit manually.",
            "Enterprise engineering teams running self-hosted Nvidia racks must manually rotate active API keys, revoke old session tokens, and flush shared Redis memory caches before Friday.",
            "Security researchers further cautioned that unpatched developer laptops connected to staging clusters could leak private repository credentials during automated code review agent runs.",
            "Regulators in Europe and the United States signaled fresh compliance guidance covering multi-tenant inference isolation audits and mandatory incident disclosure timelines starting next quarter.",
        ]
        deep_facts = {
            "headline": "Critical flaw hits AI inference gateways across major clouds",
            "sents": deep_sents,
            "prices": ["$4M"],
            "pcts": ["78%"],
            "mults": ["3x"],
            "stars_compact": "12K",
            "entities": ["Nvidia", "Redis", "Europe"],
        }
        deep_plan = generate_scene_plan.choose_target_duration(deep_facts, "safety_policy", {"cutRhythm": "punchy"})
        self.assertGreaterEqual(deep_plan["targetDurationSec"], 46)
        self.assertLessEqual(deep_plan["targetDurationSec"], 60)
        self.assertEqual(deep_plan["tier"], "deep_story_extended")
        self.assertGreaterEqual(deep_plan["extraGroundedBeats"], 1)

        # Rapid cutRhythm tightens target slightly without dropping under 25s
        rapid_plan = generate_scene_plan.choose_target_duration(deep_facts, "safety_policy", {"cutRhythm": "rapid"})
        self.assertLessEqual(rapid_plan["targetDurationSec"], deep_plan["targetDurationSec"])
        self.assertGreaterEqual(rapid_plan["targetDurationSec"], 25)

    def test_build_storyboard_emits_duration_plan_and_extra_grounded_beats(self) -> None:
        deep_summary = (
            "Independent security auditors discovered a critical memory isolation flaw inside three widely deployed enterprise AI inference gateways running across major clouds today. "
            "The vulnerability allowed unauthenticated callers to extract cached prompt history and system instructions across shared multi-tenant servers under heavy traffic loads. "
            "Cloud providers immediately issued emergency patches covering roughly 78% of affected production clusters within four hours while warning self-hosted teams to audit manually. "
            "Enterprise buyers running self-hosted setups must manually rotate API keys worth $4M in compute credits and flush shared memory caches before Friday. "
            "Security researchers warn that unpatched developer laptops connected to staging environments could expose private repository tokens during automated testing runs. "
            "Regulators in Europe and the United States signaled fresh policy compliance guidance covering multi-tenant inference isolation and incident reporting timelines next quarter."
        )
        news = {
            "generatedAt": "2026-12-28T17:00:00Z",
            "lead": {
                "headline": "OpenAI, Anthropic, and Google face critical $4M security flaw affecting 78% of clusters",
                "summary": deep_summary,
                "sourceName": "TechCrunch AI",
                "sourceDomain": "techcrunch.com",
                "url": "https://techcrunch.com/2026/12/28/ai-gateway-flaw",
                "points": 540,
                "comments": 190,
                "stars": 12000,
            },
        }
        with tempfile.TemporaryDirectory() as td:
            sb = generate_scene_plan.build_storyboard(
                news,
                state_path=str(Path(td) / "last_render.json"),
                rules_path=str(ROOT / "config" / "optimization_rules.json"),
                persist_state=False,
            )
            self.assertIn("targetDurationSec", sb)
            self.assertIn("durationPlan", sb)
            self.assertGreaterEqual(sb["targetDurationSec"], 46)
            self.assertLessEqual(sb["targetDurationSec"], 60)
            self.assertLessEqual(sb["durationSeconds"], 60.0)
            self.assertGreaterEqual(len(sb["beats"]), 6)
            self.assertEqual(sb["beats"][-1]["module"], "closing_split")
            self.assertEqual(sb["beats"][-1]["sfx"], "chime_payoff")
            self.assertEqual(sb["beats"][-1]["subFrames"][-1]["poseCue"], "thumbs_up")

            # score_our_video_quality must accept word count within the dynamic targetWordRange without penalizing >85 words
            sb_path = Path(td) / "sb.json"
            sb_path.write_text(json.dumps(sb), encoding="utf-8")
            scored = competitor_agent.score_our_video_quality(str(sb_path), "", sb["optimizationRules"])
            self.assertEqual(scored["details"]["targetDurationSec"], sb["targetDurationSec"])
            self.assertGreaterEqual(scored["scores"]["scriptTightness"], 80.0)


if __name__ == "__main__":
    unittest.main()
