"""Unit tests for side-by-side keyframe critic, gdown Drive sync fix, anti-generic penalties, and audio/script alignment."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief
from scripts import competitor_agent, sync_drive_refs


def _make_solid_jpg(path: Path, color: tuple[int, int, int], stripe: bool = False) -> None:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (180, 320), color)
    if stripe:
        draw = ImageDraw.Draw(img)
        draw.rectangle([20, 40, 160, 180], fill=(255, 255, 255))
        draw.rectangle([30, 220, 150, 270], fill=(250, 204, 21))
    img.save(path, format="JPEG")


class TestDriveSyncFix(unittest.TestCase):
    def test_sync_handles_gdown_without_remaining_ok_kwarg(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            calls = []

            def legacy_download_folder(url=None, output=None, quiet=False):
                calls.append({"url": url, "output": output, "quiet": quiet})
                out_file = Path(output) / "ref_sample.mp4"
                out_file.write_bytes(b"x" * 25_000)
                return [str(out_file)]

            fake_gdown = types.SimpleNamespace(download_folder=legacy_download_folder, download=mock.MagicMock())
            with (
                mock.patch.dict(sys.modules, {"gdown": fake_gdown}),
                mock.patch("utils.alerts.send_alert") as mock_alert,
            ):
                status = sync_drive_refs.sync_drive_folder(
                    "https://drive.google.com/drive/folders/abc123",
                    out_dir=p / "refs",
                    status_out=p / "status.json",
                )

            self.assertEqual(status["status"], "synced")
            self.assertEqual(status["syncedCount"], 1)
            self.assertEqual(status["totalLocalCount"], 1)
            self.assertEqual(len(calls), 1)
            self.assertFalse(mock_alert.called)


class TestSideBySideVisualCritic(unittest.TestCase):
    def test_zero_cuts_and_static_keyframes_cannot_rubber_stamp_90_plus(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            vid = p / "static.mp4"
            vid.write_bytes(b"fake")
            sb_path = p / "sb.json"
            sb = {
                "backgroundId": "indigo_nebula",
                "fullScript": "A concise news brief explaining the real update in plain words right now.",
                "groundingRule": "strict",
                "optimizationRules": {
                    "introHookSec": 2.0,
                    "maxMicroFrameHoldSec": 1.6,
                    "cutRhythm": "rapid",
                    "hookIntensity": "ultra",
                    "textWordCountMax": 3,
                    "captionAnimation": "selection_snap",
                    "keywordPopScale": 1.15,
                    "highlightColor": "#facc15",
                    "bgmVolumeDb": -22.0,
                    "duckingDepthDb": -12.0,
                    "sfxDensity": "high",
                    "endingStyle": "comment_bait_split",
                },
                "beats": [
                    {"module": "kinetic_headline", "narration": "OpenAI cut API costs today.", "subFrames": [{"startSec": 0, "endSec": 1.6}, {"startSec": 1.6, "endSec": 3.2}]},
                    {"module": "comparison_cards", "narration": "Small teams save money immediately.", "subFrames": [{"startSec": 3.2, "endSec": 4.8}, {"startSec": 4.8, "endSec": 6.4}]},
                    {"module": "workflow_diagram", "narration": "Workflows run faster now.", "subFrames": [{"startSec": 6.4, "endSec": 8.0}, {"startSec": 8.0, "endSec": 9.6}]},
                    {"module": "quote_debate", "narration": "Rivals may respond soon.", "subFrames": [{"startSec": 9.6, "endSec": 11.2}, {"startSec": 11.2, "endSec": 12.8}]},
                    {"module": "closing_split", "narration": "Would you switch today?", "subFrames": [{"startSec": 12.8, "endSec": 14.4}, {"startSec": 14.4, "endSec": 16.0}]},
                ],
                "sfxEvents": [{}, {}, {}, {}],
            }
            sb_path.write_text(json.dumps(sb), encoding="utf-8")

            kf1, kf2, kf3 = p / "our_1.jpg", p / "our_2.jpg", p / "our_3.jpg"
            _make_solid_jpg(kf1, (15, 20, 30))
            _make_solid_jpg(kf2, (15, 20, 30))
            _make_solid_jpg(kf3, (15, 20, 30))

            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 18.1, "cutCount": 0, "cutsPerMin": 0.0, "avgShotLengthSec": 18.1}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -18.0, "maxVolumeDb": -3.0, "durationSec": 18.1}),
            ):
                res = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(vid),
                    sb["optimizationRules"],
                    our_keyframes=[str(kf1), str(kf2), str(kf3)],
                )

            self.assertLessEqual(res["scores"]["visualPacing"], 68.0)
            self.assertLessEqual(res["scores"]["overallScore"], 78.0)
            self.assertTrue(res["details"]["flatStaticCardDetected"])
            self.assertTrue(any("low_real_scene_cuts" in x for x in res["details"]["visionPenalties"]))

            comp = competitor_agent.compare_quality(res, {"scores": {"hookClarity": 86, "visualPacing": 87, "captionReadability": 86, "audioMix": 85, "scriptTightness": 85, "overallScore": 85.9}})
            self.assertFalse(comp["passedTarget"])

    def test_duplicate_layouts_and_generic_stock_bg_penalized(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            sb_path = p / "sb.json"
            sb = {
                "backgroundId": "stock_generic_dark",
                "fullScript": "Short explainer covering distinct updates clearly without filler words here.",
                "beats": [
                    {"module": "kinetic_headline", "narration": "Hook line here."},
                    {"module": "comparison_cards", "narration": "Fact one here."},
                    {"module": "comparison_cards", "narration": "Fact two here."},
                    {"module": "comparison_cards", "narration": "Fact three here."},
                    {"module": "closing_split", "narration": "What do you think?"},
                ],
            }
            sb_path.write_text(json.dumps(sb), encoding="utf-8")
            res = competitor_agent.score_our_video_quality(str(sb_path), "", {})
            self.assertTrue(res["details"]["duplicateLayoutDetected"])
            self.assertTrue(res["details"]["genericStockBgDetected"])
            self.assertLessEqual(res["scores"]["visualPacing"], 68.0)
            self.assertLessEqual(res["scores"]["overallScore"], 78.0)

    def test_side_by_side_gemini_receives_rendered_and_reference_keyframes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            our1, our2 = p / "our_1.jpg", p / "our_2.jpg"
            ref1, ref2 = p / "ref_1.jpg", p / "ref_2.jpg"
            _make_solid_jpg(our1, (10, 30, 80), stripe=True)
            _make_solid_jpg(our2, (80, 20, 40), stripe=True)
            _make_solid_jpg(ref1, (20, 60, 40), stripe=True)
            _make_solid_jpg(ref2, (40, 20, 90), stripe=True)

            captured_contents = []
            fake_client = mock.MagicMock()

            def fake_generate(model, contents, config):
                captured_contents.extend(contents)
                return types.SimpleNamespace(
                    text=json.dumps({
                        "hookClarity": 91,
                        "visualPacing": 89,
                        "captionReadability": 92,
                        "visualVariety": 90,
                        "backgroundQuality": 88,
                        "flatStaticCardDetected": False,
                        "duplicateLayoutDetected": False,
                        "genericStockBgDetected": False,
                        "penalties": [],
                        "concreteFixes": [],
                        "critiqueSummary": "Strong contrast and variety matching reference keyframes.",
                    })
                )

            fake_client.models.generate_content.side_effect = fake_generate
            with mock.patch.object(competitor_agent, "_get_gemini_client", return_value=fake_client):
                sbs = competitor_agent.analyze_side_by_side_keyframes(
                    [str(our1), str(our2)],
                    [str(ref1), str(ref2)],
                    ref_source="drive_refs(sample.mp4)",
                    sb={"beats": [{"module": "kinetic_headline"}, {"module": "comparison_cards"}]},
                    cuts_info={"cutsPerMin": 24.0},
                    motion_stats={"meanAbsDiff": 28.0},
                )

            joined_text = " ".join(x for x in captured_contents if isinstance(x, str))
            self.assertIn("RENDERED SHORT KEYFRAME 1/2", joined_text)
            self.assertIn("RENDERED SHORT KEYFRAME 2/2", joined_text)
            self.assertIn("REFERENCE VIDEO KEYFRAME 1/2", joined_text)
            self.assertIn("REFERENCE VIDEO KEYFRAME 2/2", joined_text)
            self.assertEqual(sbs["visualPacing"], 89)
            # 1 prompt + 2 our labels + 2 our images + 2 ref labels + 2 ref images = 9 parts
            self.assertEqual(len(captured_contents), 9)

    def test_collect_reference_keyframes_prioritizes_drive_refs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            refs_dir = p / "refs"
            refs_dir.mkdir()
            (refs_dir / "drive_ref.mp4").write_bytes(b"z" * 25_000)
            kf1, kf2 = p / "d1.jpg", p / "d2.jpg"
            _make_solid_jpg(kf1, (10, 10, 10))
            _make_solid_jpg(kf2, (200, 200, 200))
            with mock.patch.object(competitor_agent, "extract_keyframes", return_value=[str(kf1), str(kf2)]):
                kfs, src = competitor_agent.collect_reference_keyframes(str(refs_dir), {"id": "abc"}, str(p))
            self.assertEqual(len(kfs), 2)
            self.assertIn("drive_refs(drive_ref.mp4)", src)


class TestAudioScriptAlignment(unittest.TestCase):
    def test_detects_truncated_captions_and_duplicated_card_text(self) -> None:
        sb = {
            "fullScript": "A fake coding plugin stole passwords from laptops. It hid harmful software inside a popular helper tool. Users should revoke old sign-in tokens today.",
            "wordTimings": [
                {"word": "A", "end": 0.2}, {"word": "fake", "end": 0.5},
                {"word": "coding", "end": 0.9}, {"word": "plugin", "end": 1.3},
            ],
            "captions": [{"text": "A fake coding plugin"}],
            "beats": [
                {"module": "kinetic_headline", "narration": "A fake coding plugin stole passwords from laptops.", "data": {"subline": "Hidden harmful software copied saved tokens"}},
                {"module": "workflow_diagram", "narration": "It hid harmful software inside a popular helper tool.", "data": {"nodes": [{"num": 1, "sub": "Hidden harmful software copied saved tokens"}]}},
            ],
        }
        res = editor_chief.check_audio_script_alignment(
            sb,
            audio_probe={"videoPresent": True, "hasAudio": True, "durationSec": 2.0},
        )
        self.assertFalse(res["passed"])
        blob = " | ".join(res["hardFails"])
        self.assertIn("wordTimings truncated", blob)
        self.assertIn("captions truncated", blob)
        self.assertIn("duplicated_card_text", blob)

    def test_aligned_script_and_audio_passes(self) -> None:
        script = "A fake coding plugin stole passwords from developer laptops today. Users should revoke active sign-in keys right away."
        words = script.split()
        sb = {
            "fullScript": script,
            "wordTimings": [{"word": w, "end": round((i + 1) * 0.35, 2)} for i, w in enumerate(words)],
            "captions": [{"text": script}],
            "beats": [
                {"module": "kinetic_headline", "narration": "A fake coding plugin stole passwords from developer laptops today.", "data": {"subline": "Fake helper plugin alert"}},
                {"module": "workflow_diagram", "narration": "Users should revoke active sign-in keys right away.", "data": {"nodes": [{"num": 1, "sub": "Reset sign-in keys now"}]}},
            ],
        }
        res = editor_chief.check_audio_script_alignment(
            sb,
            audio_probe={"videoPresent": True, "hasAudio": True, "durationSec": round(len(words) * 0.35 + 0.5, 2)},
        )
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["wordTimingsCoverage"], 1.0)
        self.assertEqual(res["captionsCoverage"], 1.0)


class TestOverallVideoCritic(unittest.TestCase):
    def _sample_storyboard(self) -> dict:
        script = "OpenAI cut API costs by half today for developers. Small teams build faster workflows right now. Would you switch your app today?"
        words = script.split()
        return {
            "backgroundId": "indigo_nebula",
            "fullScript": script,
            "groundingRule": "strict",
            "wordTimings": [{"word": w, "end": round((i + 1) * 0.4, 2)} for i, w in enumerate(words)],
            "optimizationRules": {
                "introHookSec": 1.9,
                "maxMicroFrameHoldSec": 1.6,
                "cutRhythm": "rapid",
                "hookIntensity": "ultra",
                "textWordCountMax": 3,
                "captionAnimation": "selection_snap",
                "keywordPopScale": 1.15,
                "highlightColor": "#facc15",
                "bgmVolumeDb": -22.0,
                "duckingDepthDb": -12.0,
                "sfxDensity": "high",
                "endingStyle": "comment_bait_split",
            },
            "beats": [
                {"module": "kinetic_headline", "narration": "OpenAI cut API costs today.", "subFrames": [{"startSec": 0, "endSec": 1.6}, {"startSec": 1.6, "endSec": 3.2}]},
                {"module": "comparison_cards", "narration": "Small teams save money immediately.", "subFrames": [{"startSec": 3.2, "endSec": 4.8}, {"startSec": 4.8, "endSec": 6.4}]},
                {"module": "workflow_diagram", "narration": "Workflows run faster now.", "subFrames": [{"startSec": 6.4, "endSec": 8.0}, {"startSec": 8.0, "endSec": 9.6}]},
                {"module": "quote_debate", "narration": "Rivals may respond soon.", "subFrames": [{"startSec": 9.6, "endSec": 11.2}, {"startSec": 11.2, "endSec": 12.8}]},
                {"module": "closing_split", "narration": "Would you switch today?", "subFrames": [{"startSec": 12.8, "endSec": 14.4}, {"startSec": 14.4, "endSec": 16.0}]},
            ],
            "sfxEvents": [{}, {}, {}, {}],
        }

    def test_full_video_side_by_side_uploads_polls_and_deletes_both_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            our_mp4 = p / "our.mp4"
            ref_mp4 = p / "ref_slice.mp4"
            our_mp4.write_bytes(b"o" * 30_000)
            ref_mp4.write_bytes(b"r" * 30_000)

            deleted = []
            uploads = []
            get_counts = {}

            class FakeState:
                def __init__(self, name: str):
                    self.name = name

            class FakeFile:
                def __init__(self, name: str, state: str):
                    self.name = name
                    self.state = FakeState(state)

            fake_client = mock.MagicMock()

            def fake_upload(file):
                idx = len(uploads) + 1
                uploads.append(file)
                return FakeFile(f"files/vid_{idx}", "PROCESSING")

            def fake_get(name):
                get_counts[name] = get_counts.get(name, 0) + 1
                return FakeFile(name, "ACTIVE")

            def fake_delete(name):
                deleted.append(name)

            captured_contents = []

            def fake_generate(model, contents, config):
                captured_contents.extend(contents)
                return types.SimpleNamespace(
                    text=json.dumps({
                        "hookClarity": 93,
                        "visualPacing": 91,
                        "captionReadability": 94,
                        "audioMix": 92,
                        "motionAndTransitions": 90,
                        "kineticTextTiming": 91,
                        "overallVibe": 92,
                        "visualVariety": 90,
                        "backgroundQuality": 91,
                        "flatStaticCardDetected": False,
                        "duplicateLayoutDetected": False,
                        "genericStockBgDetected": False,
                        "audioDesyncDetected": False,
                        "penalties": [],
                        "concreteFixes": [],
                        "critiqueSummary": "Snappy transitions, synced kinetic captions, balanced SFX mix.",
                    })
                )

            fake_client.files.upload.side_effect = fake_upload
            fake_client.files.get.side_effect = fake_get
            fake_client.files.delete.side_effect = fake_delete
            fake_client.models.generate_content.side_effect = fake_generate

            with (
                mock.patch.object(competitor_agent, "_get_gemini_client", return_value=fake_client),
                mock.patch.object(competitor_agent.time, "sleep", return_value=None),
            ):
                res, meta = competitor_agent.analyze_side_by_side_videos(
                    str(our_mp4),
                    str(ref_mp4),
                    ref_source="drive_refs(ref.mp4)",
                    sb=self._sample_storyboard(),
                    cuts_info={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7},
                    motion_stats={"meanAbsDiff": 24.0},
                    audio_beat_info={"hasAudio": True, "audioBeatAligned": True},
                    poll_timeout_sec=10.0,
                )

            self.assertEqual(meta["mode"], "gemini_full_video_side_by_side")
            self.assertTrue(meta["ourVideoSent"])
            self.assertTrue(meta["refVideoSent"])
            self.assertEqual(len(uploads), 2)
            self.assertEqual(set(deleted), {"files/vid_1", "files/vid_2"})
            self.assertEqual(res["overallVibe"], 92)
            joined = " ".join(x for x in captured_contents if isinstance(x, str))
            self.assertIn("FULL RENDERED SHORT MP4", joined)
            self.assertIn("REFERENCE VIDEO MP4 SLICE", joined)
            self.assertIn("audioMix", joined)
            self.assertIn("kineticTextTiming", joined)

    def test_upload_processing_timeout_cleans_up_and_returns_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "slow.mp4"
            mp4.write_bytes(b"v" * 5_000)
            deleted = []

            class FakeFile:
                def __init__(self, name: str, state: str):
                    self.name = name
                    self.state = types.SimpleNamespace(name=state)

            fake_client = mock.MagicMock()
            fake_client.files.upload.return_value = FakeFile("files/stuck", "PROCESSING")
            fake_client.files.get.return_value = FakeFile("files/stuck", "PROCESSING")
            fake_client.files.delete.side_effect = lambda name: deleted.append(name)

            ticks = iter([0.0, 0.2, 0.6, 1.2, 2.0])
            with (
                mock.patch.object(competitor_agent.time, "monotonic", side_effect=lambda: next(ticks)),
                mock.patch.object(competitor_agent.time, "sleep", return_value=None),
            ):
                uploaded, err = competitor_agent._upload_video_file(fake_client, str(mp4), poll_timeout_sec=1.0, poll_interval_sec=0.1)

            self.assertIsNone(uploaded)
            self.assertIn("file_processing_timeout", err)
            self.assertEqual(deleted, ["files/stuck"])

    def test_rate_limit_fallback_uses_dense_keyframes_and_caps_below_90(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            our_mp4 = p / "our.mp4"
            refs_dir = p / "refs"
            refs_dir.mkdir()
            ref_mp4 = refs_dir / "drive_ref.mp4"
            our_mp4.write_bytes(b"o" * 30_000)
            ref_mp4.write_bytes(b"r" * 30_000)

            our_kfs = []
            ref_kfs = []
            for i in range(10):
                okf = p / f"our_{i+1}.jpg"
                rkf = p / f"ref_{i+1}.jpg"
                _make_solid_jpg(okf, (20 * i % 255, 60, 180), stripe=(i % 2 == 0))
                _make_solid_jpg(rkf, (30, 22 * i % 255, 110), stripe=(i % 2 == 1))
                our_kfs.append(str(okf))
                ref_kfs.append(str(rkf))

            def fake_extract(vpath, out_dir, prefix="kf", count=3):
                return our_kfs[:count] if prefix == "our" else ref_kfs[:count]

            captured_kf_call = {}

            def fake_kf_critic(okfs, rkfs, **kwargs):
                captured_kf_call["our_count"] = len(okfs)
                captured_kf_call["ref_count"] = len(rkfs)
                captured_kf_call["fallback_reason"] = kwargs.get("fallback_reason")
                captured_kf_call["audio_beat_info"] = kwargs.get("audio_beat_info")
                return {
                    "hookClarity": 92,
                    "visualPacing": 91,
                    "captionReadability": 93,
                    "audioMix": 99,
                    "visualVariety": 90,
                    "backgroundQuality": 90,
                    "flatStaticCardDetected": False,
                    "duplicateLayoutDetected": False,
                    "genericStockBgDetected": False,
                    "penalties": [],
                    "concreteFixes": [],
                    "critiqueSummary": "Strong dense keyframes across start/middle/end.",
                }

            sb = self._sample_storyboard()
            sb_path = p / "sb.json"
            sb_path.write_text(json.dumps(sb), encoding="utf-8")

            with (
                mock.patch.object(competitor_agent, "extract_keyframes", side_effect=fake_extract),
                mock.patch.object(competitor_agent, "trim_video_for_gemini", side_effect=lambda vp, op, **kw: (vp, "")),
                mock.patch.object(
                    competitor_agent,
                    "analyze_side_by_side_videos",
                    return_value=({}, {"mode": "fallback_needed", "fallbackReason": "our_video_upload_failed:429_rate_limit"}),
                ),
                mock.patch.object(competitor_agent, "analyze_side_by_side_keyframes", side_effect=fake_kf_critic),
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7, "avgShotLengthSec": 2.25}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0}),
            ):
                critic_out = competitor_agent.run_overall_video_critic(
                    str(our_mp4),
                    str(refs_dir),
                    {"id": "abc"},
                    str(p),
                    sb=sb,
                    cuts_info={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7},
                    audio_info={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0},
                )
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(our_mp4),
                    sb["optimizationRules"],
                    our_keyframes=critic_out["ourKeyframes"],
                    ref_keyframes=critic_out["refKeyframes"],
                    ref_keyframe_source=critic_out["refKeyframeSource"],
                    side_by_side_res=critic_out["sideBySideRes"],
                    critic_mode_override=critic_out["criticMode"],
                    critic_meta=critic_out["criticMeta"],
                )

            self.assertEqual(critic_out["criticMode"], "gemini_dense_keyframes_fallback")
            self.assertEqual(captured_kf_call["our_count"], 10)
            self.assertEqual(captured_kf_call["ref_count"], 10)
            self.assertIn("429_rate_limit", captured_kf_call["fallback_reason"])
            self.assertTrue(captured_kf_call["audio_beat_info"]["hasAudio"])
            # Image-only fallback must NOT inflate audioMix from silent JPEGs and must cap overall below 90.
            self.assertNotIn("audioMixVision", scored["details"]["overallVideoMetrics"])
            self.assertLessEqual(scored["scores"]["overallScore"], 89.0)
            self.assertIn("429_rate_limit", scored["details"]["fallbackReason"])

    def test_audio_desync_and_weak_motion_trigger_hard_penalties(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            our_mp4 = p / "our.mp4"
            our_mp4.write_bytes(b"o" * 30_000)
            sb = self._sample_storyboard()
            sb_path = p / "sb.json"
            sb_path.write_text(json.dumps(sb), encoding="utf-8")
            with (
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 18.0, "cutCount": 7, "cutsPerMin": 23.3, "avgShotLengthSec": 2.4}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0}),
            ):
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(our_mp4),
                    sb["optimizationRules"],
                    critic_mode_override="gemini_full_video_side_by_side",
                    critic_meta={"ourVideoSent": True, "refVideoSent": True, "refVideoSource": "drive_refs(r.mp4)"},
                    side_by_side_res={
                        "hookClarity": 85,
                        "visualPacing": 84,
                        "captionReadability": 86,
                        "audioMix": 82,
                        "motionAndTransitions": 58,
                        "kineticTextTiming": 60,
                        "overallVibe": 62,
                        "audioDesyncDetected": True,
                        "flatStaticCardDetected": False,
                        "duplicateLayoutDetected": False,
                        "genericStockBgDetected": False,
                    },
                )
            self.assertLessEqual(scored["scores"]["visualPacing"], 63.0)
            self.assertLessEqual(scored["scores"]["captionReadability"], 65.0)
            self.assertLessEqual(scored["scores"]["audioMix"], 68.0)
            self.assertLessEqual(scored["scores"]["overallScore"], 78.0)
            self.assertTrue(scored["details"]["audioDesyncDetected"])
            self.assertIn("vision_audio_desync_detected", scored["details"]["visionPenalties"])

    def test_trim_video_for_gemini_slices_long_reference_to_20s_and_extract_spans_full_video(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            src = p / "long_ref.mp4"
            dst = p / "slice.mp4"
            src.write_bytes(b"m" * 30_000)

            ffmpeg_cmds = []

            def fake_run(cmd, **kwargs):
                ffmpeg_cmds.append(cmd)
                out_file = Path(cmd[-1])
                out_file.write_bytes(b"s" * 10_000)
                return types.SimpleNamespace(returncode=0, stderr="", stdout="")

            with (
                mock.patch.object(competitor_agent.shutil, "which", return_value="/usr/bin/ffmpeg"),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"durationSec": 48.0, "hasAudio": True}),
                mock.patch.object(competitor_agent.subprocess, "run", side_effect=fake_run),
            ):
                sliced, err = competitor_agent.trim_video_for_gemini(str(src), str(dst), max_sec=20.0)
                kfs = competitor_agent.extract_keyframes(str(src), str(p / "kfs"), prefix="our", count=10)

            self.assertEqual(sliced, str(dst))
            self.assertEqual(err, "")
            self.assertIn("-t", ffmpeg_cmds[0])
            self.assertIn("20.00", ffmpeg_cmds[0])
            self.assertEqual(len(kfs), 10)
            timestamps = [float(cmd[cmd.index("-ss") + 1]) for cmd in ffmpeg_cmds[1:]]
            self.assertLess(timestamps[0], 3.0)
            self.assertGreater(timestamps[-1], 44.0)

    def test_dual_benchmark_evaluates_drive_and_viral_separately_with_single_our_upload(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            refs_dir = p / "refs"
            refs_dir.mkdir()
            our_mp4 = p / "our.mp4"
            drive_mp4 = refs_dir / "drive_style.mp4"
            viral_mp4 = p / "viral_topic.mp4"
            our_mp4.write_bytes(b"o" * 30_000)
            drive_mp4.write_bytes(b"d" * 30_000)
            viral_mp4.write_bytes(b"v" * 30_000)

            uploaded_paths = []
            deleted_names = []
            prompts_seen = []

            class FakeFile:
                def __init__(self, name: str, state: str):
                    self.name = name
                    self.state = types.SimpleNamespace(name=state)

            fake_client = mock.MagicMock()

            def fake_upload(file):
                uploaded_paths.append(file)
                return FakeFile(f"files/f_{len(uploaded_paths)}", "ACTIVE")

            def fake_delete(name):
                deleted_names.append(name)

            def fake_generate(model, contents, config):
                text_blob = " ".join(x for x in contents if isinstance(x, str))
                prompts_seen.append(text_blob)
                if "CURATED DRIVE REFERENCE" in text_blob:
                    return types.SimpleNamespace(
                        text=json.dumps({
                            "visualStyle": 90,
                            "framing": 88,
                            "depth3D": 84,
                            "captionHierarchy": 92,
                            "polish": 86,
                            "visualPacing": 87,
                            "captionReadability": 91,
                            "visualVariety": 88,
                            "backgroundQuality": 86,
                            "motionAndTransitions": 85,
                            "flatStaticCardDetected": False,
                            "duplicateLayoutDetected": False,
                            "genericStockBgDetected": False,
                            "penalties": [],
                            "concreteFixes": [],
                            "critiqueSummary": "Clean 3D glass layering and crisp caption hierarchy.",
                        })
                    )
                return types.SimpleNamespace(
                    text=json.dumps({
                        "hookClarity2s": 82,
                        "pacingCutRhythm": 79,
                        "audioEnergy": 76,
                        "retentionFeel": 80,
                        "hookClarity": 82,
                        "visualPacing": 79,
                        "audioMix": 76,
                        "motionAndTransitions": 80,
                        "kineticTextTiming": 81,
                        "overallVibe": 80,
                        "flatStaticCardDetected": False,
                        "audioDesyncDetected": False,
                        "penalties": ["slightly_slow_hook"],
                        "concreteFixes": ["Punch zoom on word 1."],
                        "critiqueSummary": "Good energy but hook lags ~0.4s behind viral peer.",
                    })
                )

            fake_client.files.upload.side_effect = fake_upload
            fake_client.files.delete.side_effect = fake_delete
            fake_client.models.generate_content.side_effect = fake_generate

            sb = self._sample_storyboard()
            sb["theme"] = "dev_tools"
            sb_path = p / "sb.json"
            sb_path.write_text(json.dumps(sb), encoding="utf-8")
            summary_path = p / "step_summary.md"

            winner = {
                "id": "viral123",
                "title": "Claude Code Workflow in 40 Seconds",
                "channel": "DevExplainer",
                "url": "https://www.youtube.com/watch?v=viral123",
                "viewCount": 520000,
                "score": 680000.0,
                "query": "openai explained #shorts",
            }
            with (
                mock.patch.object(competitor_agent, "_get_gemini_client", return_value=fake_client),
                mock.patch.object(competitor_agent, "trim_video_for_gemini", side_effect=lambda vp, op, **kw: (vp, "")),
                mock.patch.object(competitor_agent, "extract_keyframes", return_value=[]),
                mock.patch.object(competitor_agent, "download_youtube_keyframes", return_value=[]),
                mock.patch.object(competitor_agent, "measure_cuts", return_value={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7, "avgShotLengthSec": 2.25}),
                mock.patch.object(competitor_agent, "_probe_audio_quality", return_value={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0}),
                mock.patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": str(summary_path)}),
            ):
                critic_out = competitor_agent.run_overall_video_critic(
                    str(our_mp4),
                    str(refs_dir),
                    winner,
                    str(p),
                    preextracted_ref_video=str(viral_mp4),
                    sb=sb,
                    cuts_info={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7},
                    audio_info={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0},
                    topic_query="openai explained #shorts",
                )
                scored = competitor_agent.score_our_video_quality(
                    str(sb_path),
                    str(our_mp4),
                    sb["optimizationRules"],
                    side_by_side_res=critic_out["sideBySideRes"],
                    critic_mode_override=critic_out["criticMode"],
                    critic_meta=critic_out["criticMeta"],
                )
                comp = competitor_agent.compare_quality(scored, {"scores": {"hookClarity": 85, "visualPacing": 85, "captionReadability": 85, "audioMix": 85, "scriptTightness": 85, "overallScore": 85.0}})
                competitor_agent.write_step_summary_comparison(comp, winner, "LIVE REFRESH", "daily", our_details=scored["details"])

            # our.mp4 uploaded ONCE + drive MP4 + viral MP4 = 3 uploads, ALL deleted cleanly!
            self.assertEqual(uploaded_paths.count(str(our_mp4)), 1)
            self.assertEqual(len(uploaded_paths), 3)
            self.assertEqual(set(deleted_names), {"files/f_1", "files/f_2", "files/f_3"})
            self.assertEqual(critic_out["criticMode"], "gemini_full_video_dual_benchmark")
            self.assertTrue(scored["details"]["driveVideoUploaded"])
            self.assertTrue(scored["details"]["viralVideoUploaded"])
            self.assertEqual(len(prompts_seen), 2)
            self.assertIn("depth3D", prompts_seen[0])
            self.assertIn("captionHierarchy", prompts_seen[0])
            self.assertIn("hookClarity2s", prompts_seen[1])
            self.assertIn("retentionFeel", prompts_seen[1])
            self.assertIn("openai explained #shorts", prompts_seen[1])

            dr = scored["details"]["dualBenchmarks"]["driveReference"]
            vr = scored["details"]["dualBenchmarks"]["liveViralCompetitor"]
            # Drive: 0.25*90 + 0.20*88 + 0.20*84 + 0.20*92 + 0.15*86 = 88.2
            # Viral: round(0.30*82 + 0.25*79 + 0.20*76 + 0.25*80, 1) = 79.5 (IEEE-754 float 79.55)
            self.assertEqual(dr["score"], 88.2)
            self.assertEqual(vr["score"], 79.5)
            self.assertNotEqual(dr["score"], vr["score"])

            md = summary_path.read_text(encoding="utf-8")
            self.assertIn("Dual Benchmark Scores (Clearly Separated)", md)
            self.assertIn("1. Drive Reference", md)
            self.assertIn("88.2/100", md)
            self.assertIn("2. Live Viral / Competitor", md)
            self.assertIn("79.5/100", md)
            self.assertIn("3D depth `84`", md)
            self.assertIn("audio energy `76`", md)

    def test_topic_query_and_competitor_selection_matches_story_topic(self) -> None:
        sb = {
            "theme": "dev_tools",
            "lead": {"headline": "Claude adds faster coding tool updates"},
            "beats": [{"narration": "Claude just upgraded coding workflows today."}],
        }
        queries = competitor_agent.build_story_topic_queries(sb, max_queries=3)
        self.assertEqual(queries[0], "claude explained #shorts")
        self.assertIn("ai coding tool #shorts", queries)

        cands = [
            {"id": "generic1", "title": "7 Simple steps to create AI Videos", "query": "ai workflow #shorts", "techAnchor": "ai", "score": 1_200_000.0},
            {"id": "claude1", "title": "4 Levels of Using Claude Code Tools", "query": "ai workflow #shorts", "techAnchor": "claude", "score": 450_000.0},
        ]
        picked = competitor_agent.select_topic_matched_competitor(cands, sb)
        self.assertEqual(picked["id"], "claude1")

    def test_dual_benchmark_429_fallback_skips_second_upload_and_drops_audio_energy(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            refs_dir = p / "refs"
            refs_dir.mkdir()
            our_mp4 = p / "our.mp4"
            drive_mp4 = refs_dir / "drive_ref.mp4"
            viral_mp4 = p / "viral_ref.mp4"
            our_mp4.write_bytes(b"o" * 30_000)
            drive_mp4.write_bytes(b"d" * 30_000)
            viral_mp4.write_bytes(b"v" * 30_000)

            our_kfs, drive_kfs, viral_kfs = [], [], []
            for i in range(10):
                for lst, pref, c in (
                    (our_kfs, "our", (20 * i % 255, 40, 160)),
                    (drive_kfs, "ref_drive", (30, 20 * i % 255, 90)),
                    (viral_kfs, "ref_comp", (160, 30, 20 * i % 255)),
                ):
                    kp = p / f"{pref}_{i+1}.jpg"
                    _make_solid_jpg(kp, c, stripe=(i % 2 == 0))
                    lst.append(str(kp))

            video_calls = []

            def fake_video_critic(*args, **kwargs):
                video_calls.append(kwargs.get("benchmark_kind"))
                return {}, {"mode": "fallback_needed", "fallbackReason": "our_video_upload_failed:429_rate_limit"}

            kf_kinds = []

            def fake_kf_critic(okfs, rkfs, **kwargs):
                kind = kwargs.get("benchmark_kind")
                kf_kinds.append((kind, len(okfs), len(rkfs)))
                if kind == "drive":
                    return {"visualStyle": 93, "framing": 92, "depth3D": 91, "captionHierarchy": 94, "polish": 92}
                return {"hookClarity2s": 94, "pacingCutRhythm": 92, "audioEnergy": 99, "retentionFeel": 93}

            def fake_extract(vp, out_dir, prefix="kf", count=3):
                return our_kfs[:count] if prefix == "our" else drive_kfs[:count]

            with (
                mock.patch.object(competitor_agent, "extract_keyframes", side_effect=fake_extract),
                mock.patch.object(competitor_agent, "trim_video_for_gemini", side_effect=lambda vp, op, **kw: (vp, "")),
                mock.patch.object(competitor_agent, "analyze_side_by_side_videos", side_effect=fake_video_critic),
                mock.patch.object(competitor_agent, "analyze_side_by_side_keyframes", side_effect=fake_kf_critic),
            ):
                out = competitor_agent.run_overall_video_critic(
                    str(our_mp4),
                    str(refs_dir),
                    {"id": "v1", "query": "claude explained #shorts"},
                    str(p),
                    preextracted_ref_video=str(viral_mp4),
                    preextracted_ref_kfs=viral_kfs,
                    sb=self._sample_storyboard(),
                    cuts_info={"durationSec": 18.0, "cutCount": 8, "cutsPerMin": 26.7},
                    audio_info={"videoPresent": True, "hasAudio": True, "meanVolumeDb": -17.0, "maxVolumeDb": -2.0, "durationSec": 18.0},
                )

            # Aborts second File API upload immediately after our.mp4 hits 429, runs 10-frame fallback for BOTH tracks.
            self.assertEqual(video_calls, ["drive"])
            self.assertEqual(kf_kinds, [("drive", 10, 10), ("viral", 10, 10)])
            self.assertEqual(out["criticMode"], "gemini_dense_keyframes_fallback")
            dr = out["dualBenchmarks"]["driveReference"]
            vr = out["dualBenchmarks"]["liveViralCompetitor"]
            self.assertLessEqual(dr["score"], 89.0)
            self.assertLessEqual(vr["score"], 89.0)
            self.assertIsNone(vr["rubric"]["audioEnergy"])


class TestTightenedQualityThresholds(unittest.TestCase):
    def _perfect_comp(self) -> dict:
        return {"scores": {"hookClarity": 88, "visualPacing": 88, "captionReadability": 88, "audioMix": 88, "scriptTightness": 88, "overallScore": 88.0}}

    def _strong_our(self, overall: float = 91.0, min_dim_override: tuple[str, float] | None = None, drive: float | None = 89.0, viral: float | None = 89.0) -> dict:
        scores = {
            "hookClarity": 91.0,
            "visualPacing": 90.0,
            "captionReadability": 92.0,
            "audioMix": 91.0,
            "scriptTightness": 91.0,
            "overallScore": overall,
        }
        if min_dim_override:
            scores[min_dim_override[0]] = min_dim_override[1]
        dual = {}
        if drive is not None:
            dual["driveReference"] = {"score": drive}
        if viral is not None:
            dual["liveViralCompetitor"] = {"score": viral}
        return {"scores": scores, "details": {"dualBenchmarks": dual}}

    def test_compare_quality_enforces_90_82_88_88_and_clamps_lower_args(self) -> None:
        comp = self._perfect_comp()
        # Overall 89.9 fails >= 90.0 even when caller tries lowering thresholds
        res_overall = competitor_agent.compare_quality(
            self._strong_our(overall=89.9), comp, target_score=80.0, min_dim_score=70.0, min_drive_score=75.0, min_viral_score=75.0
        )
        self.assertFalse(res_overall["passedTarget"])
        self.assertEqual(res_overall["targetScore"], 90.0)
        self.assertEqual(res_overall["minDimensionScore"], 82.0)
        self.assertEqual(res_overall["minDriveScore"], 88.0)
        self.assertEqual(res_overall["minViralScore"], 88.0)

        # Single dimension 81.9 fails >= 82.0
        res_dim = competitor_agent.compare_quality(self._strong_our(min_dim_override=("audioMix", 81.9)), comp)
        self.assertFalse(res_dim["passedTarget"])
        self.assertIn("audioMix", res_dim["weakDimensions"])

        # Independent Drive Reference benchmark 87.9 fails >= 88.0 even with strong viral & overall
        res_drive = competitor_agent.compare_quality(self._strong_our(overall=93.0, drive=87.9, viral=92.0), comp)
        self.assertFalse(res_drive["driveBenchmarkPassed"])
        self.assertTrue(res_drive["viralBenchmarkPassed"])
        self.assertFalse(res_drive["passedTarget"])

        # Independent Live Viral benchmark 87.9 fails >= 88.0 even with strong drive & overall
        res_viral = competitor_agent.compare_quality(self._strong_our(overall=93.0, drive=92.0, viral=87.9), comp)
        self.assertTrue(res_viral["driveBenchmarkPassed"])
        self.assertFalse(res_viral["viralBenchmarkPassed"])
        self.assertFalse(res_viral["passedTarget"])

        # Missing Drive or Viral benchmark fails when dual benchmarks are required
        res_missing = competitor_agent.compare_quality(self._strong_our(overall=95.0, drive=None, viral=92.0), comp)
        self.assertFalse(res_missing["driveBenchmarkPassed"])
        self.assertFalse(res_missing["passedTarget"])

        # 429 dense-keyframe fallback cap (<=89.0) cannot clear >= 90.0 overall
        res_fb = competitor_agent.compare_quality(self._strong_our(overall=89.0, drive=89.0, viral=89.0), comp)
        self.assertFalse(res_fb["passedTarget"])

        # Clearing every gate independently passes
        res_pass = competitor_agent.compare_quality(self._strong_our(overall=90.0, min_dim_override=("visualPacing", 82.0), drive=88.0, viral=88.0), comp)
        self.assertTrue(res_pass["driveBenchmarkPassed"])
        self.assertTrue(res_pass["viralBenchmarkPassed"])
        self.assertTrue(res_pass["passedTarget"])

    def test_self_coder_enforces_independent_dual_benchmarks_and_clamps_floors(self) -> None:
        import shutil
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import self_coder

        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            qr_path = p / "qr.json"
            er_path = p / "er.json"
            sr_path = p / "rules.json"
            ps_path = p / "state.json"
            shutil.copy2(ROOT / "config" / "optimization_rules.json", sr_path)
            ps_path.write_text(json.dumps({
                "version": 2, "finalized": False, "mode": "bootcamp", "iteration": 0,
                "consecutivePasses": 0, "requiredConsecutivePasses": 1,
                "targetQualityScore": 70, "minDimensionScore": 60,
                "minDriveScore": 60, "minViralScore": 60,
                "best_score": None, "best_config": {}, "history": [],
            }), encoding="utf-8")
            er_path.write_text(json.dumps({"overallScore": 9.5, "journalismPassed": True, "hardFails": []}), encoding="utf-8")

            def write_qr(drive_s, viral_s, overall=92.0, min_dim=90.0):
                qr_path.write_text(json.dumps({
                    "dualBenchmarks": {
                        "driveReference": {} if drive_s is None else {"score": drive_s},
                        "liveViralCompetitor": {} if viral_s is None else {"score": viral_s},
                    },
                    "comparison": {
                        "ourQuality": {"hookClarity": 92, "visualPacing": min_dim, "captionReadability": 93, "audioMix": 91, "scriptTightness": 92, "overallScore": overall},
                        "competitorQuality": {"hookClarity": 88, "visualPacing": 88, "captionReadability": 88, "audioMix": 88, "scriptTightness": 88, "overallScore": 88.0},
                    },
                }), encoding="utf-8")

            # Strong overall (92) & journalism (9.5), but Drive 87.9 -> blocked & state floors clamped upward
            write_qr(87.9, 91.0)
            r1 = self_coder.apply_bootcamp_step(
                str(qr_path), str(sr_path), str(ps_path),
                editor_report_path=str(er_path), target_score=75.0, min_dim_score=65.0,
                min_drive_score=70.0, min_viral_score=70.0, min_journalism_score=8.0,
            )
            self.assertFalse(r1["driveBenchmarkPassed"])
            self.assertTrue(r1["viralBenchmarkPassed"])
            self.assertFalse(r1["visualPassed"])
            self.assertFalse(r1["finalized"])
            saved_state = json.loads(ps_path.read_text(encoding="utf-8"))
            self.assertEqual(saved_state["targetQualityScore"], 90.0)
            self.assertEqual(saved_state["minDimensionScore"], 82.0)
            self.assertEqual(saved_state["minDriveScore"], 88.0)
            self.assertEqual(saved_state["minViralScore"], 88.0)
            self.assertEqual(saved_state["minJournalismScore"], 9.2)

            # Viral 87.9 -> blocked
            write_qr(91.0, 87.9)
            r2 = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertTrue(r2["driveBenchmarkPassed"])
            self.assertFalse(r2["viralBenchmarkPassed"])
            self.assertFalse(r2["finalized"])

            # Missing dual benchmark -> blocked
            write_qr(None, 91.0)
            r3 = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertFalse(r3["driveBenchmarkPassed"])
            self.assertFalse(r3["finalized"])

            # Exact floor pass (90/82/88/88 + journalism 9.2) -> finalized!
            er_path.write_text(json.dumps({"overallScore": 9.2, "journalismPassed": True, "hardFails": []}), encoding="utf-8")
            write_qr(88.0, 88.0, overall=90.0, min_dim=82.0)
            r4 = self_coder.apply_bootcamp_step(str(qr_path), str(sr_path), str(ps_path), editor_report_path=str(er_path))
            self.assertTrue(r4["visualPassed"])
            self.assertTrue(r4["driveBenchmarkPassed"])
            self.assertTrue(r4["viralBenchmarkPassed"])
            self.assertTrue(r4["journalismPassed"])
            self.assertTrue(r4["finalized"])

    def test_editor_chief_floor_is_9_2_and_blocks_9_1(self) -> None:
        self.assertEqual(editor_chief.MIN_JOURNALISM_FLOOR, 9.2)
        with tempfile.TemporaryDirectory() as td:
            pb = Path(td) / "pb.json"
            pb.write_text(json.dumps({"minJournalismScore": 8.5, "requireVisualCriticPass": False}), encoding="utf-8")
            vc = Path(td) / "vc.json"
            vc.write_text(json.dumps({"comparison": {"passedTarget": True}}), encoding="utf-8")
            sb = {
                "fullScript": "A software team patched a flaw in their open plugin right after researchers disclosed how it leaked keys. Developers who install the latest update block the theft path immediately. Would you audit extensions now or rely on store checks?",
                "beats": [
                    {"module": "kinetic_headline", "narration": "A software team patched a flaw in their open plugin right after researchers disclosed how it leaked keys.", "data": {"headline": "Plugin flaw patched"}},
                    {"module": "closing_split", "narration": "Would you audit extensions now or rely on store checks?", "data": {"question": "Audit now or trust stores?", "sideALabel": "AUDIT", "sideBLabel": "TRUST"}},
                ],
                "wordTimings": [{"word": w, "end": round((i + 1) * 0.35, 2)} for i, w in enumerate(
                    "A software team patched a flaw in their open plugin right after researchers disclosed how it leaked keys. Developers who install the latest update block the theft path immediately. Would you audit extensions now or rely on store checks?".split()
                )],
                "captions": [{"text": "A software team patched a flaw in their open plugin right after researchers disclosed how it leaked keys. Developers who install the latest update block the theft path immediately. Would you audit extensions now or rely on store checks?"}],
            }
            news = {
                "lead": {
                    "headline": "Open plugin flaw patched",
                    "summary": (
                        "Security researchers disclosed a flaw where an open coding plugin leaked local signing keys "
                        "during workspace sync. The software team released version two today, rotated affected tokens, "
                        "published a full incident write-up with reproduction steps, and confirmed older versions "
                        "stop connecting to remote build servers immediately."
                    ),
                    "source": "Security Blog",
                }
            }
            # Gemini returns 8.75 -> blended with high deterministic rubric (~9.5) lands in [9.0, 9.2)
            with mock.patch.object(editor_chief, "_call_strongest_gemini", return_value=({
                "contextDepth": 8.75, "clarityForNonExperts": 8.75, "noRepetition": 8.75, "cleanMetadata": 8.75, "toneMatchedCta": 8.75,
            }, "mock-gemini", "")):
                rep = editor_chief.evaluate_script(sb, news, str(pb), str(vc), require_visual_critic=True)
            self.assertEqual(rep["hardFails"], [])
            self.assertEqual(rep["minJournalismScore"], 9.2)
            self.assertGreaterEqual(rep["overallScore"], 9.0)
            self.assertLess(rep["overallScore"], 9.2)
            self.assertFalse(rep["journalismPassed"])
            self.assertFalse(rep["publishApproved"])

    def test_workflows_parse_cleanly_and_use_node24_actions(self) -> None:
        import shutil
        import subprocess

        deprecated = (
            "actions/checkout@v4",
            "actions/setup-node@v4",
            "actions/setup-python@v5",
            "actions/upload-artifact@v4",
        )
        wf_files = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
        self.assertGreaterEqual(len(wf_files), 5)
        try:
            import yaml  # type: ignore
        except ModuleNotFoundError:
            yaml = None
        ruby_bin = shutil.which("ruby")
        for wf in wf_files:
            raw = wf.read_text(encoding="utf-8")
            if yaml is not None:
                parsed = yaml.safe_load(raw)
                self.assertIsInstance(parsed, dict, wf.name)
            elif ruby_bin:
                proc = subprocess.run(
                    [ruby_bin, "-ryaml", "-e", "d = YAML.load_file(ARGV[0]); raise 'not a map' unless d.is_a?(Hash)", str(wf)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"{wf.name}: {proc.stderr}")
            for old_ref in deprecated:
                self.assertNotIn(old_ref, raw, f"{wf.name} still references {old_ref}")
            self.assertIn("uses: actions/", raw, f"{wf.name} missing expected actions/")


if __name__ == "__main__":
    unittest.main()
