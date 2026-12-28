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


if __name__ == "__main__":
    unittest.main()
