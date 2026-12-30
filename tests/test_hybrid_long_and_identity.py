"""Unit tests for:
  - 9:16 -> 16:9 `landscape_16x9_projection` remapping
  - Full 7-aspect `viral_long_blueprint.json` + hybrid long-form merge (never forcing short-form cut rates)
  - `generate_longform_plan.build_longform_storyboard` unified `format="long"` wiring
  - `render_long_chunked.py` contiguous chapter/scene chunk planning + real ffmpeg concat
  - Locked Identity Anchors (`Presenter2D`, `en-US-AndrewMultilingualNeural`) + Full Creative Freedom enforcement
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief
import generate_longform_plan
import identity_guard
import reference_blueprint
import render_long_chunked
from scripts import competitor_agent, self_coder


def _make_mp4(path: Path, scenes_bgr: list[tuple[int, int, int]], *, width: int, height: int, sec_per_scene: float = 2.0, fps: int = 8) -> None:
    import cv2
    import numpy as np

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"VideoWriter failed for {path}")
    frames_per_scene = max(1, int(round(sec_per_scene * fps)))
    for s_idx, bgr in enumerate(scenes_bgr):
        for f_idx in range(frames_per_scene):
            frame = np.full((height, width, 3), bgr, dtype=np.uint8)
            x0 = int((f_idx * 11 + s_idx * 19) % max(1, width - 48))
            y0 = int((f_idx * 7 + s_idx * 29) % max(1, height - 48))
            cv2.rectangle(frame, (x0, y0), (min(width - 1, x0 + 44), min(height - 1, y0 + 44)), (240, 240, 255), -1)
            writer.write(frame)
    writer.release()


class TestLandscapeProjectionAndHybridLongform(unittest.TestCase):
    def test_drive_9x16_blueprint_attaches_landscape_16x9_projection_without_mutating_vertical_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_mp4 = p / "drive_9x16.mp4"
            _make_mp4(
                drive_mp4,
                [(20, 40, 180), (190, 90, 20), (30, 170, 50), (170, 30, 170)],
                width=180,
                height=320,
                sec_per_scene=1.5,
            )
            bp = reference_blueprint.extract_reference_blueprint(str(drive_mp4), role="drive")
            self.assertTrue(bp["available"])
            self.assertEqual(bp["orientation"], "portrait_9x16")
            self.assertIn("typography_zones", bp)
            self.assertIn("landscape_16x9_projection", bp)
            proj = bp["landscape_16x9_projection"]
            self.assertEqual(proj["target_aspect"], "16:9")
            self.assertEqual(proj["target_resolution"], [1920, 1080])
            self.assertGreater(proj["parallax_travel_scale"], 1.0)
            self.assertIn("content_left", proj["safe_zones_16x9"])
            self.assertIn("host_right", proj["safe_zones_16x9"])
            # Content stays strictly left of host lane (zero overlap with Presenter2D!)
            self.assertLess(proj["safe_zones_16x9"]["content_left"][1], proj["safe_zones_16x9"]["host_right"][0])
            # Raw vertical safe zones untouched for MainShort.tsx
            self.assertEqual(bp["typography_zones"]["safe_zones"]["top"], [0.06, 0.30])

    def test_hybrid_longform_merge_never_forces_short_form_cut_rate(self) -> None:
        drive_bp = {
            "available": True,
            "role": "drive",
            "orientation": "portrait_9x16",
            "cuts_per_min": 36.0,
            "avg_shot_duration_sec": 1.67,
            "dominant_palette": {"hex_codes": ["#0a1020", "#38bdf8", "#facc15"], "primary_hex": "#38bdf8", "secondary_hex": "#facc15", "background_hex": "#0a1020"},
            "transition_types": {"dominant": "whip_slide", "counts": {"whip_slide": 6}, "events": []},
            "audio_transients": {"has_audio": True, "peak_count": 12, "peaks_per_min": 34.0, "rms_mean_db": -16.5, "peaks": []},
            "typography_zones": {"text_zone_ratio": 0.16, "primary_text_zone": "mid"},
            "depth_motion_profile": {"parallax_score": 28.0, "layer_separation_ratio": 1.35},
            "visual_density": {"avg_subject_clusters": 2.5},
        }
        drive_bp["landscape_16x9_projection"] = reference_blueprint.build_landscape_16x9_projection(drive_bp)

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            vl_mp4 = p / "viral_long_16x9.mp4"
            # Slow long-form landscape clip: ~10 cuts/min (1 cut every 6s)
            _make_mp4(
                vl_mp4,
                [(15, 30, 80), (40, 120, 190)],
                width=320,
                height=180,
                sec_per_scene=6.0,
            )
            viral_long_bp = reference_blueprint.extract_reference_blueprint(str(vl_mp4), role="viral_long")
            self.assertEqual(viral_long_bp["orientation"], "landscape_16x9")
            self.assertLessEqual(viral_long_bp["recommended_pacing"]["target_cuts_per_min"], 20.0)

            hybrid = reference_blueprint.merge_hybrid_longform_blueprint(drive_bp, viral_long_bp)
            self.assertEqual(hybrid["format"], "long")
            self.assertEqual(hybrid["width"], 1920)
            self.assertEqual(hybrid["height"], 1080)
            self.assertTrue(hybrid["sources"]["short_form_cut_rate_blocked"])
            # MUST NOT inherit 36 cpm from drive_bp!
            self.assertLessEqual(hybrid["cuts_per_min"], 20.0)
            self.assertGreaterEqual(hybrid["avg_shot_duration_sec"], 3.0)
            # Palette & SFX tone come from Drive ref
            self.assertEqual(hybrid["dominant_palette"]["primary_hex"], "#38bdf8")
            self.assertEqual(hybrid["audio_transients"]["sfx_tone_source"], "drive_blueprint")

            # Fallback without viral_long_bp stays long-form native (10 cpm / 6.0s), NOT 36 cpm!
            hybrid_default = reference_blueprint.merge_hybrid_longform_blueprint(drive_bp, {})
            self.assertEqual(hybrid_default["cuts_per_min"], 10.0)
            self.assertEqual(hybrid_default["avg_shot_duration_sec"], 6.0)
            self.assertEqual(hybrid_default["sources"]["pacing_motion_framing"], "longform_native_default")

            # Parity check in long mode allows 8 cpm while short mode strictly flags < 10 cpm
            ren_long = {"available": True, "cuts_per_min": 8.0, "avg_shot_duration_sec": 7.5, "motion_summary": {"avg_energy": 10.0}}
            ref_long = {"available": True, "cuts_per_min": 10.0, "avg_shot_duration_sec": 6.0, "motion_summary": {"avg_energy": 10.0}}
            diff_long = reference_blueprint.compare_blueprint_parity(ren_long, ref_long, label="viral_long", format_mode="long")
            diff_short = reference_blueprint.compare_blueprint_parity(ren_long, ref_long, label="viral", format_mode="short")
            self.assertTrue(diff_long["parity_passed"], diff_long)
            self.assertFalse(diff_short["parity_passed"], diff_short)

    def test_generate_longform_plan_wires_hybrid_assets_chunks_and_locks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_path = p / "drive_blueprint.json"
            viral_long_path = p / "viral_long_blueprint.json"
            weekly_path = p / "weekly_stories.json"
            drive_path.write_text(json.dumps({
                "available": True,
                "role": "drive",
                "orientation": "portrait_9x16",
                "cuts_per_min": 32.0,
                "avg_shot_duration_sec": 1.85,
                "dominant_palette": {"hex_codes": ["#0a1020", "#38bdf8", "#facc15"], "primary_hex": "#38bdf8", "secondary_hex": "#facc15", "background_hex": "#0a1020"},
            }), encoding="utf-8")
            viral_long_path.write_text(json.dumps({
                "available": True,
                "role": "viral_long",
                "orientation": "landscape_16x9",
                "cuts_per_min": 10.0,
                "avg_shot_duration_sec": 6.0,
            }), encoding="utf-8")
            def _rich_body(idx: int) -> str:
                sentences = [
                    f"Release update {idx} introduces lower latency inference for small engineering teams running mobile and desktop applications.",
                    f"Engineers documented exact benchmark results comparing memory footprint, energy draw, and response speed across consumer hardware.",
                    f"Privacy teams reviewed default telemetry settings so customers can inspect which requests leave local devices before opting in.",
                    f"Independent testers confirmed the documentation covers rollback steps, migration warnings, and clear budget limits for production workloads.",
                    f"Smaller startups said predictable monthly billing matters more than headline model size when shipping reliable tools for everyday users.",
                    f"Security reviewers recommended keeping a secondary provider configured in case sudden quota caps interrupt live customer support flows.",
                    f"Product managers highlighted simpler onboarding guides aimed at students, solo builders, and designers without deep systems backgrounds.",
                    f"Early adopters shared practical lessons about prompt caching, offline fallbacks, and clean error messages during peak traffic hours.",
                    f"Analysts noted that competitive pressure keeps pushing hosting prices lower while improving audit logs and compliance guarantees.",
                    f"Teams planning upgrades next quarter are running side by side trials to compare accuracy, cost, and long term maintenance effort.",
                ]
                return " ".join(sentences * 2)

            weekly_path.write_text(json.dumps([
                {
                    "date": "2026-12-28",
                    "headline": f"OpenAI ships major developer reliability update number {i}",
                    "summary": f"Concrete update {i} cuts latency and adds clear privacy controls for everyday builders.",
                    "articleBody": _rich_body(i),
                    "subject": "OpenAI",
                    "sourceName": "The Verge",
                    "sourceDomain": "theverge.com",
                    "url": f"https://theverge.com/2026/12/28/openai-update-{i}",
                }
                for i in range(1, 7)
            ]), encoding="utf-8")
            plan = generate_longform_plan.build_longform_storyboard(
                rules_path=str(ROOT / "config" / "longform_rules.json"),
                weekly_state_path=str(weekly_path),
                story_count=6,
                drive_blueprint_path=str(drive_path),
                viral_long_blueprint_path=str(viral_long_path),
            )
            self.assertEqual(plan["format"], "long")
            self.assertEqual(plan["voice"], identity_guard.LOCKED_VOICE_ID)
            self.assertTrue(plan["voiceLocked"])
            self.assertIn("hybridBlueprint", plan)
            self.assertLessEqual(plan["hybridBlueprint"]["cuts_per_min"], 20.0)
            self.assertGreaterEqual(len(plan["sceneBlocks"]), 4)
            self.assertGreaterEqual(len(plan["sfxCues"]), 2)
            for cue in plan["sfxCues"]:
                self.assertGreaterEqual(cue["volume"], 0.28)
                self.assertLessEqual(cue["volume"], 0.35)
            self.assertEqual(len({a["filename"] for a in plan["blenderAssets"] if a["kind"] == "glb"}), 3)
            self.assertGreaterEqual(len(plan["chunkPlan"]), 4)
            self.assertEqual(plan["identityLocks"]["lockedComponents"], ["Presenter2D", "OriginalTTSVoice"])

    def test_chunk_plan_contiguous_and_ffmpeg_concat(self) -> None:
        sb = {
            "durationSeconds": 180.0,
            "chapters": [
                {"id": "intro", "startSec": 0.0, "endSec": 30.0},
                {"id": "deep_dive", "startSec": 30.0, "endSec": 150.0},  # > 75s -> subdivided
                {"id": "outro", "startSec": 150.0, "endSec": 180.0},
            ],
        }
        chunks = render_long_chunked.build_longform_chunk_plan(sb, fps=30, chunk_max_sec=75.0)
        self.assertEqual(len(chunks), 4, chunks)
        self.assertEqual(chunks[0]["startFrame"], 0)
        self.assertEqual(chunks[-1]["endFrame"], 180 * 30 - 1)
        for i in range(1, len(chunks)):
            self.assertEqual(chunks[i]["startFrame"], chunks[i - 1]["endFrame"] + 1)
        self.assertEqual(sum(c["frameCount"] for c in chunks), 180 * 30)

        if shutil.which("ffmpeg"):
            with tempfile.TemporaryDirectory() as td:
                p = Path(td)
                c1, c2, out = p / "c1.mp4", p / "c2.mp4", p / "merged.mp4"
                _make_mp4(c1, [(10, 20, 150)], width=160, height=90, sec_per_scene=1.0, fps=10)
                _make_mp4(c2, [(150, 40, 20)], width=160, height=90, sec_per_scene=1.0, fps=10)
                res = render_long_chunked.concat_chunks_with_ffmpeg([str(c1), str(c2)], str(out))
                self.assertTrue(Path(res).exists())
                self.assertGreater(Path(res).stat().st_size, 1000)


class TestLockedIdentityAnchorsAndCreativeFreedom(unittest.TestCase):
    def test_creative_redesigns_pass_while_character_or_voice_alterations_fail(self) -> None:
        creative_sb = {
            "voice": "en-US-AndrewMultilingualNeural",
            "voiceLocked": True,
            "optimizationRules": {
                "layoutTemplate": "bento_stat_grid",
                "backgroundPreset": "gradient_aurora",
                "dominantBg": "#091529",
                "accentPrimary": "#f97316",
                "accentSecondary": "#22d3ee",
                "fontStyle": "space_grotesk",
                "transitionStyle": "scale_through",
                "sfxPack": "cinematic_impact",
                "duckingDepthDb": -13.0,
            },
            "sfxCues": [{"type": "impact_hit", "volume": 0.34}],
            "hostBounds": {"x": 1280, "y": 240, "w": 560, "h": 840},
            "captionBounds": {"x": 96, "y": 840, "w": 1100, "h": 180},
        }
        ok = identity_guard.check_identity_locks(creative_sb)
        self.assertTrue(ok["passed"], ok)
        self.assertTrue(ok["creativeFreedomAllowed"])

        # Voice altered -> immediate fail
        bad_voice = dict(creative_sb, voice="en-US-GuyNeural")
        self.assertFalse(identity_guard.check_identity_locks(bad_voice)["passed"])

        # Character recolor / obscure / overlap -> immediate fail
        bad_rules = dict(creative_sb["optimizationRules"], characterRecolor=True)
        self.assertFalse(identity_guard.check_identity_locks(creative_sb, bad_rules)["passed"])
        overlap_sb = dict(creative_sb, captionBounds={"x": 900, "y": 800, "w": 500, "h": 200})
        self.assertFalse(identity_guard.check_identity_locks(overlap_sb)["passed"])

        # Forbidden locked file targeted -> immediate fail
        self.assertFalse(identity_guard.check_identity_locks(creative_sb, target_files=["remotion/src/components/Presenter.tsx"])["passed"])

    def test_vision_critic_self_coder_and_editor_chief_fail_on_identity_violation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            mp4 = p / "v.mp4"
            mp4.write_bytes(b"v" * 30_000)
            sb_path = p / "sb.json"
            sb = {
                "voice": "en-US-AndrewMultilingualNeural",
                "voiceLocked": True,
                "fullScript": "PlayStation updated privacy terms with no opt-out. Players lose control of voice chats. Should opting out be mandatory?",
                "lead": {
                    "headline": "PlayStation updates privacy policy for AI training with no opt-out",
                    "summary": (
                        "Sony expanded its terms to cover AI training on voice chats, gameplay recordings, and error screenshots. "
                        "Players have no opt-out switch, meaning anyone who keeps using a PS5 automatically accepts the new terms."
                    ),
                    "summarySentences": [
                        "Sony expanded its terms to cover AI training on voice chats, gameplay recordings, and error screenshots.",
                        "Players have no opt-out switch, meaning anyone who keeps using a PS5 automatically accepts the new terms.",
                    ],
                },
                "beats": [
                    {"module": "kinetic_headline", "narration": "PlayStation updated privacy terms with no opt-out.", "subFrames": [{"startSec": 0, "endSec": 1.6}]},
                    {"module": "comparison_cards", "narration": "Players lose control of voice chats.", "subFrames": [{"startSec": 1.6, "endSec": 3.2}]},
                    {"module": "closing_split", "narration": "Should opting out be mandatory?", "subFrames": [{"startSec": 3.2, "endSec": 4.8}]},
                ],
                "sfxEvents": [{}, {}, {}],
            }
            sb_path.write_text(json.dumps(sb), encoding="utf-8")

            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 20.0, "cutCount": 8, "cutsPerMin": 24.0, "avgShotLengthSec": 2.5}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 20.0}),
            ):
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(mp4),
                    {},
                    critic_mode_override="gemini_full_video_dual_benchmark",
                    side_by_side_res={"hookClarity": 96, "visualPacing": 96, "captionReadability": 96, "audioMix": 96, "characterObscured": True},
                )
            self.assertTrue(scored["details"]["identityLockFailed"])
            self.assertLessEqual(scored["scores"]["overallScore"], 40.0)

            # self_coder refuses to finalize when characterObscured is True
            qr = p / "qr.json"
            rules_p = p / "rules.json"
            state_p = p / "state.json"
            qr.write_text(json.dumps({
                "comparison": {
                    "ourQuality": {"overallScore": 95.0, "hookClarity": 95, "visualPacing": 95, "captionReadability": 95, "audioMix": 95, "scriptTightness": 95},
                    "competitorQuality": {"overallScore": 85.0},
                },
                "dualBenchmarks": {"driveReference": {"score": 92.0}, "liveViralCompetitor": {"score": 93.0}},
                "ourDetails": {"characterObscured": True},
            }), encoding="utf-8")
            rules_p.write_text(json.dumps({"layoutTemplate": "bento_stat_grid"}), encoding="utf-8")
            res = self_coder.apply_bootcamp_step(str(qr), str(rules_p), str(state_p), dry_run=True)
            self.assertFalse(res["passed"])
            self.assertFalse(res["finalized"])

            # editor_chief refuses to approve when characterObscured is True
            with mock.patch.object(editor_chief, "_call_strongest_gemini", return_value=({}, "", "offline")):
                ec = editor_chief.evaluate_script(sb, {"lead": sb["lead"]}, str(ROOT / "data" / "editorial_playbook.json"), str(qr), require_visual_critic=True)
            self.assertFalse(ec["identityLockCheck"]["passed"])
            self.assertFalse(ec["journalismPassed"])
            self.assertFalse(ec["publishApproved"])
            self.assertTrue(any("identity_lock_violation" in hf for hf in ec["hardFails"]), ec["hardFails"])


if __name__ == "__main__":
    unittest.main()
