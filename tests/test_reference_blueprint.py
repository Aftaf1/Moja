"""Unit tests for reference_blueprint.py, dual Drive/viral blueprint wiring, parity diff gating, and <=55.0 fallback caps."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief
import generate_scene_plan
import reference_blueprint
from scripts import competitor_agent


def _write_synthetic_mp4(
    path: Path,
    scenes_bgr: list[tuple[int, int, int]],
    *,
    sec_per_scene: float = 2.0,
    fps: int = 10,
    width: int = 160,
    height: int = 284,
    animate_within_scene: bool = True,
) -> None:
    import cv2
    import numpy as np

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Could not open VideoWriter for {path}")
    frames_per_scene = max(1, int(round(sec_per_scene * fps)))
    for s_idx, bgr in enumerate(scenes_bgr):
        for f_idx in range(frames_per_scene):
            frame = np.full((height, width, 3), bgr, dtype=np.uint8)
            if animate_within_scene:
                # Add high-contrast moving geometric panel so real motion_energy & contrast_std register
                x0 = int(((f_idx * 9 + s_idx * 23) % (width - 52)))
                y0 = int(((f_idx * 7 + s_idx * 41) % (height - 72)))
                accent = (255 - bgr[0], 255 - bgr[1], min(255, bgr[2] + 90))
                cv2.rectangle(frame, (x0, y0), (x0 + 50, y0 + 70), accent, -1)
                cv2.circle(frame, (width // 2, 40 + (f_idx * 5) % (height - 80)), 18, (255, 255, 255), -1)
            writer.write(frame)
    writer.release()


class TestReferenceBlueprintAndDiffGate(unittest.TestCase):
    def test_extract_dual_blueprints_drive_and_viral_real_mp4s(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_mp4 = p / "drive_ref.mp4"
            viral_mp4 = p / "viral_ref.mp4"
            drive_bp_path = p / "drive_blueprint.json"
            viral_bp_path = p / "viral_blueprint.json"

            _write_synthetic_mp4(
                drive_mp4,
                [(20, 20, 120), (190, 90, 20), (30, 170, 50), (180, 30, 170), (20, 160, 220), (40, 40, 40)],
                sec_per_scene=2.0,
            )
            _write_synthetic_mp4(
                viral_mp4,
                [(10, 10, 10), (240, 200, 20), (20, 40, 230), (20, 220, 90), (230, 40, 190), (15, 130, 240), (240, 240, 240), (30, 30, 110)],
                sec_per_scene=1.5,
            )

            drive_bp = reference_blueprint.extract_reference_blueprint(str(drive_mp4), role="drive", output_path=str(drive_bp_path))
            viral_bp = reference_blueprint.extract_reference_blueprint(str(viral_mp4), role="viral", output_path=str(viral_bp_path))

            self.assertTrue(drive_bp_path.exists())
            self.assertTrue(viral_bp_path.exists())
            loaded_drive = json.loads(drive_bp_path.read_text(encoding="utf-8"))
            loaded_viral = json.loads(viral_bp_path.read_text(encoding="utf-8"))

            for bp, min_cuts in ((loaded_drive, 4), (loaded_viral, 6)):
                self.assertTrue(bp["available"], bp)
                self.assertGreaterEqual(len(bp["cut_timestamps"]), min_cuts, bp["cut_timestamps"])
                self.assertGreaterEqual(bp["cuts_per_min"], 20.0, bp)
                self.assertGreater(bp["avg_shot_duration_sec"], 0.0, bp)
                pal = bp["dominant_palette"]
                self.assertGreaterEqual(len(pal["hex_codes"]), 3, pal)
                for hx in pal["hex_codes"]:
                    self.assertRegex(hx, r"^#[0-9a-f]{6}$")
                self.assertGreater(len(pal["contrast_curve"]), 0, pal)
                self.assertGreater(len(bp["motion_energy_curve"]), 0, bp)
                self.assertGreater(bp["motion_summary"]["avg_energy"], 0.0, bp)

    def test_static_rendered_mp4_triggers_independent_drive_and_viral_hard_caps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_mp4 = p / "drive_ref.mp4"
            viral_mp4 = p / "viral_ref.mp4"
            static_mp4 = p / "static_rendered.mp4"
            sb_path = p / "sb.json"

            _write_synthetic_mp4(
                drive_mp4,
                [(20, 20, 120), (190, 90, 20), (30, 170, 50), (180, 30, 170), (20, 160, 220), (40, 40, 40)],
                sec_per_scene=2.0,
            )
            _write_synthetic_mp4(
                viral_mp4,
                [(10, 10, 10), (240, 200, 20), (20, 40, 230), (20, 220, 90), (230, 40, 190), (15, 130, 240)],
                sec_per_scene=2.0,
            )
            # Single frozen frame across 12 seconds -> 0 cuts/min, 0 motion energy
            _write_synthetic_mp4(static_mp4, [(25, 30, 40)], sec_per_scene=12.0, animate_within_scene=False)

            drive_bp = reference_blueprint.extract_reference_blueprint(str(drive_mp4), role="drive")
            viral_bp = reference_blueprint.extract_reference_blueprint(str(viral_mp4), role="viral")
            static_bp = reference_blueprint.extract_reference_blueprint(str(static_mp4), role="rendered")
            self.assertEqual(static_bp["cuts_per_min"], 0.0)

            diff = reference_blueprint.compare_dual_blueprints(static_bp, drive_bp, viral_bp)
            self.assertTrue(diff["driveHardCapTriggered"], diff)
            self.assertTrue(diff["viralHardCapTriggered"], diff)
            self.assertTrue(diff["anyHardCapTriggered"], diff)
            self.assertFalse(diff["parityPassed"], diff)
            self.assertTrue(any("drive_cuts_per_min_mismatch" in r for r in diff["reasons"]), diff["reasons"])
            self.assertTrue(any("viral_cuts_per_min_mismatch" in r for r in diff["reasons"]), diff["reasons"])

            # Attempt to mask the static slideshow with inflated audioMix, scriptTightness, hook, and caption scores
            sb = {
                "backgroundId": "indigo_nebula",
                "fullScript": "OpenAI updated API tools today for builders everywhere. Small teams ship faster workflows now. Would you switch today?",
                "groundingRule": "strict",
                "beats": [
                    {"module": "kinetic_headline", "narration": "OpenAI cut API costs today.", "subFrames": [{"startSec": 0, "endSec": 1.6}]},
                    {"module": "comparison_cards", "narration": "Small teams save fast.", "subFrames": [{"startSec": 1.6, "endSec": 3.2}]},
                    {"module": "workflow_diagram", "narration": "Workflows run smoother.", "subFrames": [{"startSec": 3.2, "endSec": 4.8}]},
                    {"module": "quote_debate", "narration": "Rivals may respond soon.", "subFrames": [{"startSec": 4.8, "endSec": 6.4}]},
                    {"module": "closing_split", "narration": "Would you switch today?", "subFrames": [{"startSec": 6.4, "endSec": 8.0}]},
                ],
                "sfxEvents": [{}, {}, {}, {}, {}],
            }
            sb_path.write_text(json.dumps(sb), encoding="utf-8")

            critic_meta = {
                "ourVideoSent": True,
                "refVideoSent": True,
                "driveVideoSent": True,
                "viralVideoSent": True,
                "blueprintDiff": diff,
                "driveBlueprint": drive_bp,
                "viralBlueprint": viral_bp,
                "renderedBlueprint": static_bp,
                "dualBenchmarks": {
                    "driveReference": {"score": 92.0, "mode": "gemini_full_video_side_by_side", "penalties": []},
                    "liveViralCompetitor": {"score": 93.0, "mode": "gemini_full_video_side_by_side", "penalties": []},
                },
            }
            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 12.0, "cutCount": 0, "cutsPerMin": 0.0, "avgShotLengthSec": 12.0}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 12.0}),
            ):
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(static_mp4),
                    {},
                    critic_mode_override="gemini_full_video_dual_benchmark",
                    critic_meta=critic_meta,
                    side_by_side_res={
                        "hookClarity": 96,
                        "visualPacing": 95,
                        "captionReadability": 96,
                        "audioMix": 98,
                        "motionAndTransitions": 95,
                        "overallVibe": 95,
                    },
                )

            self.assertLessEqual(scored["scores"]["visualPacing"], 40.0, scored["scores"])
            self.assertLessEqual(scored["scores"]["overallScore"], 60.0, scored["scores"])
            self.assertTrue(scored["details"]["blueprintParityFailed"])
            self.assertLessEqual(scored["details"]["dualBenchmarks"]["driveReference"]["score"], 60.0)
            self.assertLessEqual(scored["details"]["dualBenchmarks"]["liveViralCompetitor"]["score"], 60.0)
            comp = competitor_agent.compare_quality(scored, {"scores": {"hookClarity": 88, "visualPacing": 88, "captionReadability": 88, "audioMix": 88, "scriptTightness": 88, "overallScore": 88.0}})
            self.assertFalse(comp["passedTarget"])

    def test_dynamic_rendered_mp4_passes_blueprint_parity_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_mp4 = p / "drive_ref.mp4"
            viral_mp4 = p / "viral_ref.mp4"
            dyn_mp4 = p / "dynamic_rendered.mp4"
            palette_scenes = [(20, 20, 120), (190, 90, 20), (30, 170, 50), (180, 30, 170), (20, 160, 220), (40, 40, 40)]
            _write_synthetic_mp4(drive_mp4, palette_scenes, sec_per_scene=2.0)
            _write_synthetic_mp4(viral_mp4, palette_scenes, sec_per_scene=2.0)
            _write_synthetic_mp4(dyn_mp4, palette_scenes, sec_per_scene=2.0)

            diff = reference_blueprint.compare_dual_blueprints(
                reference_blueprint.extract_reference_blueprint(str(dyn_mp4), role="rendered"),
                reference_blueprint.extract_reference_blueprint(str(drive_mp4), role="drive"),
                reference_blueprint.extract_reference_blueprint(str(viral_mp4), role="viral"),
            )
            self.assertTrue(diff["parityPassed"], diff)
            self.assertFalse(diff["anyHardCapTriggered"], diff)
            self.assertGreaterEqual(diff["drive"]["palette_overlap_score"], 90.0)

    def test_dense_keyframe_fallback_strictly_capped_at_55(self) -> None:
        perfect = {
            "visualStyle": 99, "framing": 99, "depth3D": 99, "captionHierarchy": 99, "polish": 99,
            "hookClarity2s": 99, "pacingCutRhythm": 99, "audioEnergy": 99, "retentionFeel": 99,
            "hookClarity": 99, "visualPacing": 99, "captionReadability": 99, "audioMix": 99,
        }
        dr = competitor_agent._compute_drive_benchmark_record(
            perfect, available=True, mode="gemini_dense_keyframes_fallback", source="drive_refs(r.mp4)",
            video_uploaded=False, keyframes_count=10, fallback_reason="429_rate_limit",
        )
        vr = competitor_agent._compute_viral_benchmark_record(
            perfect, available=True, mode="gemini_dense_keyframes_fallback", source="competitor_video_clip",
            topic_query="claude explained #shorts", winner={"id": "v1"}, video_uploaded=False, keyframes_count=10,
            fallback_reason="429_rate_limit",
        )
        self.assertLessEqual(dr["score"], 55.0)
        self.assertLessEqual(vr["score"], 55.0)
        self.assertIsNone(vr["rubric"]["audioEnergy"])

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            mp4 = p / "our.mp4"
            mp4.write_bytes(b"o" * 30_000)
            sb_path = p / "sb.json"
            sb_path.write_text(json.dumps({
                "backgroundId": "indigo_nebula",
                "fullScript": "OpenAI added new workspace controls for developers today. Small teams ship faster apps right now. Would you switch today?",
                "groundingRule": "strict",
                "beats": [
                    {"module": "kinetic_headline", "narration": "OpenAI added workspace controls.", "subFrames": [{"startSec": 0, "endSec": 1.6}]},
                    {"module": "comparison_cards", "narration": "Small teams move faster.", "subFrames": [{"startSec": 1.6, "endSec": 3.2}]},
                    {"module": "workflow_diagram", "narration": "Workflows run cleaner.", "subFrames": [{"startSec": 3.2, "endSec": 4.8}]},
                    {"module": "quote_debate", "narration": "Rivals respond fast.", "subFrames": [{"startSec": 4.8, "endSec": 6.4}]},
                    {"module": "closing_split", "narration": "Would you switch today?", "subFrames": [{"startSec": 6.4, "endSec": 8.0}]},
                ],
                "sfxEvents": [{}, {}, {}, {}, {}],
            }), encoding="utf-8")
            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7, "avgShotLengthSec": 2.25}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0}),
            ):
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(mp4),
                    {},
                    critic_mode_override="gemini_dense_keyframes_fallback",
                    critic_meta={"dualBenchmarks": {"driveReference": dr, "liveViralCompetitor": vr}},
                    side_by_side_res=perfect,
                )
            self.assertLessEqual(scored["scores"]["overallScore"], 55.0)
            self.assertLessEqual(scored["details"]["dualBenchmarks"]["driveReference"]["score"], 55.0)
            self.assertLessEqual(scored["details"]["dualBenchmarks"]["liveViralCompetitor"]["score"], 55.0)

    def test_generate_scene_plan_wires_blueprints_and_hard_cuts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            drive_bp_path = p / "drive_blueprint.json"
            viral_bp_path = p / "viral_blueprint.json"
            drive_bp_path.write_text(json.dumps({
                "available": True,
                "role": "drive",
                "cuts_per_min": 24.0,
                "avg_shot_duration_sec": 2.5,
                "cut_timestamps": [2.5, 5.0, 7.5],
                "dominant_palette": {"hex_codes": ["#0a1020", "#38bdf8", "#facc15"], "primary_hex": "#38bdf8", "secondary_hex": "#facc15", "background_hex": "#0a1020"},
            }), encoding="utf-8")
            viral_bp_path.write_text(json.dumps({
                "available": True,
                "role": "viral",
                "cuts_per_min": 36.0,
                "avg_shot_duration_sec": 1.67,
                "cut_timestamps": [1.6, 3.2, 4.9, 6.6],
                "motion_energy_curve": [{"sec": 0, "motion_energy": 42.0, "peak_delta": 80.0}],
            }), encoding="utf-8")
            news = {
                "generatedAt": "2026-12-29T12:00:00Z",
                "lead": {
                    "headline": "OpenAI ships faster coding helper updates",
                    "summary": (
                        "OpenAI published new developer updates today focusing on faster local edits, clearer test previews, "
                        "and lower latency for startup teams shipping production apps. Engineers noted fewer stalled builds "
                        "during long coding sessions and stronger control over token budgets across shared repos."
                    ),
                    "sourceName": "TechCrunch AI",
                    "sourceDomain": "techcrunch.com",
                    "url": "https://techcrunch.com/2026/12/29/openai-coding/",
                },
            }
            sb = generate_scene_plan.build_storyboard(
                news,
                state_path=str(p / "last_render.json"),
                persist_state=False,
                drive_blueprint_path=str(drive_bp_path),
                viral_blueprint_path=str(viral_bp_path),
            )
            self.assertEqual(sb["driveBlueprint"]["dominant_palette"]["primary_hex"], "#38bdf8")
            self.assertEqual(sb["viralBlueprint"]["cuts_per_min"], 36.0)
            self.assertEqual(sb["palette"]["driveAccent"], "#38bdf8")
            self.assertGreaterEqual(len(sb["cutTimestamps"]), 8, sb["cutTimestamps"])
            for b in sb["beats"][1:]:
                self.assertEqual(b["transition"], "hard_cut")

    def test_locked_thresholds_and_v7_workflows_intact(self) -> None:
        self.assertEqual(competitor_agent.LOCKED_TARGET_SCORE, 90.0)
        self.assertEqual(competitor_agent.LOCKED_MIN_DIM_SCORE, 82.0)
        self.assertEqual(competitor_agent.LOCKED_MIN_DRIVE_SCORE, 88.0)
        self.assertEqual(competitor_agent.LOCKED_MIN_VIRAL_SCORE, 88.0)
        self.assertEqual(editor_chief.MIN_JOURNALISM_FLOOR, 9.2)
        for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
            raw = wf.read_text(encoding="utf-8")
            self.assertNotIn("actions/checkout@v4", raw, wf.name)
            self.assertIn("uses: actions/checkout@v7", raw, wf.name)

    def test_all_7_aspects_extracted_including_audio_transients_and_scene_sfx_mapping(self) -> None:
        import shutil
        import subprocess
        import wave
        import numpy as np

        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg, "ffmpeg required for audio-onset test")

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            silent_mp4 = p / "silent.mp4"
            audio_wav = p / "hits.wav"
            muxed_mp4 = p / "viral_with_sfx.mp4"

            _write_synthetic_mp4(
                silent_mp4,
                [(15, 25, 130), (220, 210, 200), (20, 180, 70), (190, 40, 170), (20, 120, 230), (25, 25, 35)],
                sec_per_scene=2.0,
            )
            # Synthesize crisp onset bursts at 1.0s (low hit), 3.0s (high pop), 5.0s (wide burst), 7.0s (low hit)
            sr = 16000
            dur = 12.0
            sig = np.zeros(int(sr * dur), dtype=np.float64)
            for hit_sec, freq in ((1.0, 90.0), (3.0, 3200.0), (5.0, 800.0), (7.0, 110.0)):
                s0 = int(hit_sec * sr)
                ln = int(0.18 * sr)
                t = np.arange(ln) / float(sr)
                sig[s0 : s0 + ln] += np.sin(2.0 * np.pi * freq * t) * np.exp(-t / 0.045) * 0.9
            pcm = np.clip(np.round(sig * 32767.0), -32768, 32767).astype("<i2")
            with wave.open(str(audio_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(pcm.tobytes())

            subprocess.run(
                [ffmpeg, "-y", "-i", str(silent_mp4), "-i", str(audio_wav), "-c:v", "copy", "-c:a", "aac", "-shortest", str(muxed_mp4)],
                check=True,
                capture_output=True,
            )

            bp = reference_blueprint.extract_reference_blueprint(str(muxed_mp4), role="viral")
            self.assertEqual(bp["schema_version"], 2)
            # Aspect 1: cuts
            self.assertGreaterEqual(bp["cut_count"], 4)
            # Aspect 2: visual_density
            self.assertGreater(bp["visual_density"]["avg_edge_density"], 0.0)
            self.assertGreater(bp["visual_density"]["avg_frame_coverage_ratio"], 0.0)
            # Aspect 3: depth_motion_profile
            self.assertIn(bp["depth_motion_profile"]["dominant_camera_mode"], ("static", "pan", "zoom_in", "parallax"))
            self.assertIn("parallax_score", bp["depth_motion_profile"])
            # Aspect 4: transition_types + motion_energy_curve
            self.assertGreaterEqual(len(bp["transition_types"]["events"]), 4)
            self.assertGreater(sum(bp["transition_types"]["counts"].values()), 0)
            self.assertGreater(len(bp["motion_energy_curve"]), 0)
            # Aspect 5: typography_zones & text_zone_ratio
            self.assertIn(bp["typography_zones"]["primary_text_zone"], ("top", "mid", "bottom"))
            self.assertIn("text_zone_ratio", bp["typography_zones"])
            # Aspect 6: dominant_palette & contrast_curve
            self.assertGreaterEqual(len(bp["dominant_palette"]["hex_codes"]), 3)
            self.assertGreater(len(bp["dominant_palette"]["contrast_curve"]), 0)
            # Aspect 7: sfx_timestamps & audio_transients
            self.assertTrue(bp["audio_transients"]["has_audio"])
            self.assertGreaterEqual(len(bp["sfx_timestamps"]), 3, bp["audio_transients"])
            self.assertGreater(bp["audio_transients"]["peaks_per_min"], 0.0)

            # Verify scene block rotation & onset-synced SFX cue mapping
            plan = reference_blueprint.build_scene_blocks_and_sfx_plan(
                16.0,
                [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0],
                drive_bp=bp,
                viral_bp=bp,
                has_blender_asset=True,
            )
            block_types = [b["blockType"] for b in plan["sceneBlocks"]]
            self.assertEqual(block_types[0], "KineticHookSlam")
            for name in ("KineticHookSlam", "Perspective3DStage", "DataSplitScene", "SpotlightCropScene"):
                self.assertIn(name, block_types, block_types)
            for i in range(1, len(block_types)):
                self.assertNotEqual(block_types[i], block_types[i - 1], block_types)
            cue_files = {c["file"] for c in plan["sfxCues"]}
            self.assertIn("sfx/impact_hit.wav", cue_files)
            self.assertIn("sfx/riser.wav", cue_files)
            self.assertTrue(cue_files & {"sfx/whoosh.wav", "sfx/ui_pop.wav"})
            for c in plan["sfxCues"]:
                self.assertGreaterEqual(c["volume"], 0.28, c)
                self.assertLessEqual(c["volume"], 0.35, c)
                self.assertTrue((ROOT / "remotion" / "public" / c["file"]).exists(), c["file"])

    def test_low_cuts_per_min_6_triggers_hard_cap_40_and_60(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            mp4 = p / "slow.mp4"
            mp4.write_bytes(b"s" * 30_000)
            sb_path = p / "sb.json"
            sb_path.write_text(json.dumps({
                "backgroundId": "indigo_nebula",
                "fullScript": "OpenAI added workspace controls today. Small teams ship faster. Would you switch today?",
                "groundingRule": "strict",
                "beats": [
                    {"module": "kinetic_headline", "narration": "OpenAI added workspace controls.", "subFrames": [{"startSec": 0, "endSec": 1.6}]},
                    {"module": "closing_split", "narration": "Would you switch today?", "subFrames": [{"startSec": 1.6, "endSec": 3.2}]},
                ],
                "sfxEvents": [{}, {}, {}, {}],
            }), encoding="utf-8")
            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 20.0, "cutCount": 2, "cutsPerMin": 6.0, "avgShotLengthSec": 10.0}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 20.0}),
            ):
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(mp4),
                    {},
                    critic_mode_override="gemini_full_video_dual_benchmark",
                    side_by_side_res={"hookClarity": 96, "visualPacing": 96, "captionReadability": 96, "audioMix": 98, "motionAndTransitions": 96, "overallVibe": 96},
                )
            self.assertLessEqual(scored["scores"]["visualPacing"], 40.0)
            self.assertLessEqual(scored["scores"]["overallScore"], 60.0)

    def test_cc0_glb_props_and_polished_sfx(self) -> None:
        import struct
        import wave
        import numpy as np

        expected_glbs = ("iso_city_cluster.glb", "holo_chip_core.glb", "orbital_ring_beacon.glb")
        for name in expected_glbs:
            src = ROOT / "assets" / "blender_3d" / name
            pub = ROOT / "remotion" / "public" / "blender_3d" / name
            self.assertTrue(src.exists(), f"Missing {src}")
            self.assertTrue(pub.exists(), f"Missing {pub}")
            raw = src.read_bytes()
            self.assertEqual(raw, pub.read_bytes(), f"Staged GLB mismatch for {name}")
            magic, version, total_len = struct.unpack_from("<III", raw, 0)
            self.assertEqual(magic, 0x46546C67, name)
            self.assertEqual(version, 2, name)
            self.assertEqual(total_len, len(raw), name)
            json_len, json_type = struct.unpack_from("<II", raw, 12)
            self.assertEqual(json_type, 0x4E4F534A, name)
            doc = json.loads(raw[20 : 20 + json_len].decode("utf-8").rstrip(" \x00"))
            self.assertGreaterEqual(len(doc.get("meshes", [])), 1, name)
            self.assertGreaterEqual(len(doc.get("materials", [])), 1, name)
            pos_accessors = [
                doc["accessors"][prim["attributes"]["POSITION"]]
                for mesh in doc["meshes"]
                for prim in mesh["primitives"]
            ]
            self.assertTrue(all("min" in acc and "max" in acc for acc in pos_accessors), name)
            bin_offset = 20 + json_len
            bin_len, bin_type = struct.unpack_from("<II", raw, bin_offset)
            self.assertEqual(bin_type, 0x004E4942, name)
            self.assertEqual(bin_offset + 8 + bin_len, len(raw), name)

        expected_sfx = ("whoosh.wav", "riser.wav", "impact_hit.wav", "ui_pop.wav")
        for sfx_name in expected_sfx:
            src = ROOT / "assets" / "sfx" / sfx_name
            pub = ROOT / "remotion" / "public" / "sfx" / sfx_name
            self.assertTrue(src.exists(), f"Missing {src}")
            self.assertTrue(pub.exists(), f"Missing {pub}")
            self.assertEqual(src.read_bytes(), pub.read_bytes(), f"Staged SFX mismatch for {sfx_name}")
            with wave.open(str(src), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1, sfx_name)
                self.assertEqual(wf.getsampwidth(), 2, sfx_name)
                self.assertEqual(wf.getframerate(), 44100, sfx_name)
                samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
            peak = float(np.max(np.abs(samples)))
            self.assertGreater(peak, 0.30, sfx_name)
            self.assertLessEqual(peak, 0.90, sfx_name)

        # Ensure generate_scene_plan.build_storyboard discovers all 3 staged GLB assets in blenderAssets
        with tempfile.TemporaryDirectory() as td:
            sb = generate_scene_plan.build_storyboard(
                {
                    "generatedAt": "2026-12-29T12:00:00Z",
                    "lead": {
                        "headline": "OpenAI ships faster coding helper updates",
                        "summary": (
                            "OpenAI published new developer updates today focusing on faster local edits, clearer test previews, "
                            "and lower latency for startup teams shipping production apps."
                        ),
                        "sourceName": "TechCrunch AI",
                        "sourceDomain": "techcrunch.com",
                        "url": "https://techcrunch.com/2026/12/29/openai-coding/",
                    },
                },
                state_path=str(Path(td) / "last_render.json"),
                persist_state=False,
            )
        found_glbs = {Path(a["publicPath"]).name for a in sb.get("blenderAssets", []) if a.get("kind") == "glb"}
        self.assertTrue(set(expected_glbs).issubset(found_glbs), found_glbs)


if __name__ == "__main__":
    unittest.main()
