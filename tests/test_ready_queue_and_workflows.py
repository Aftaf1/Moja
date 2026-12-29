"""Unit tests for sequential clean-runner bootcamp workflows and quality-gated ready_queue/ buffer."""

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

from identity_guard import LOCKED_VOICE_ID, get_identity_lock_manifest
import ready_queue
import upload


class _FakeResp:
    def __init__(self, status: int):
        self.status = status


class _FakeHttpError(Exception):
    def __init__(self, status: int, reason: str, message: str = "API error"):
        super().__init__(message)
        self.resp = _FakeResp(status)
        self.content = json.dumps(
            {
                "error": {
                    "code": status,
                    "message": message,
                    "errors": [{"reason": reason, "message": message}],
                }
            }
        ).encode("utf-8")


class _FakeReq:
    def __init__(self, outcome):
        self._outcome = outcome

    def execute(self):
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


class _FakeVideos:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = 0

    def insert(self, **kwargs):
        self.calls += 1
        return _FakeReq(self._outcomes.pop(0))


class _FakeYT:
    def __init__(self, outcomes):
        self._videos = _FakeVideos(outcomes)

    def videos(self):
        return self._videos

    def thumbnails(self):
        raise RuntimeError("unused")

    def commentThreads(self):
        raise RuntimeError("unused")


def _make_valid_bundle(base: Path, *, slug: str, fmt: str = "short", title: str = "Sony Updates Privacy Policy") -> dict[str, Path]:
    base.mkdir(parents=True, exist_ok=True)
    video = base / f"{slug}.mp4"
    video.write_bytes(b"\x00\x00\x00\x18ftypmp42fake-video")
    thumb = base / f"{slug}.jpg"
    thumb.write_bytes(b"\xff\xd8\xff\xe0fake-jpeg")
    url = f"https://example.com/{slug}"
    meta = base / f"{slug}_meta.json"
    meta.write_text(
        json.dumps({"title": title, "description": "Clear consumer summary.", "sourceUrl": url}),
        encoding="utf-8",
    )
    sb_payload = {
        "format": fmt,
        "title": title,
        "voiceId": LOCKED_VOICE_ID,
        "identityLocks": get_identity_lock_manifest(),
        "lead": {"headline": title, "url": url},
    }
    if fmt == "short":
        sb_payload["beats"] = [
            {"id": "b1", "narration": "Sony changed its privacy policy for millions of gamers."},
            {"id": "b2", "narration": "The update covers voice chats and gameplay data with no clear opt-out."},
        ]
    else:
        sb_payload["chapters"] = [
            {"id": "c1", "narration": "This week in tech, major platforms updated their data rules."},
            {"id": "c2", "narration": "Here is what actually changes for everyday users and developers."},
        ]
    sb = base / f"{slug}_sb.json"
    sb.write_text(json.dumps(sb_payload), encoding="utf-8")
    qr = base / f"{slug}_qr.json"
    qr.write_text(
        json.dumps(
            {
                "comparison": {
                    "ourQuality": {
                        "overallScore": 93.4,
                        "hookClarity": 91.0,
                        "visualPacing": 92.0,
                        "captionReadability": 94.0,
                        "audioMix": 95.0,
                        "scriptTightness": 95.0,
                    }
                },
                "dualBenchmarks": {
                    "driveReference": {"score": 89.5},
                    "liveViralCompetitor": {"score": 92.0},
                },
                "ourDetails": {
                    "audioProbe": {"hasAudio": True},
                    "characterAltered": False,
                    "characterObscured": False,
                    "characterCropped": False,
                    "voiceAltered": False,
                },
            }
        ),
        encoding="utf-8",
    )
    er = base / f"{slug}_er.json"
    er.write_text(
        json.dumps(
            {
                "overallScore": 9.4,
                "journalismPassed": True,
                "hardFails": [],
                "audioScriptAlignment": {"passed": True},
            }
        ),
        encoding="utf-8",
    )
    return {"video": video, "thumb": thumb, "meta": meta, "sb": sb, "qr": qr, "er": er}


def _load_yaml_via_ruby(path: Path) -> dict:
    script = (
        "require 'yaml'; require 'json'; "
        "obj = YAML.load_file(ARGV[0]); "
        "puts JSON.generate(obj)"
    )
    out = subprocess.check_output(["ruby", "-e", script, str(path)], text=True)
    return json.loads(out)


class TestReadyQueue(unittest.TestCase):
    def test_enqueue_fifo_peek_consume_and_max_cap(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            qdir = str(root / "ready_queue")
            ids = []
            for i in range(6):
                b = _make_valid_bundle(root / f"s{i}", slug=f"story-{i}", fmt="short", title=f"Story Number {i}")
                res = ready_queue.enqueue_approved_video(
                    queue_dir=qdir,
                    fmt="short",
                    video_path=str(b["video"]),
                    metadata_path=str(b["meta"]),
                    storyboard_path=str(b["sb"]),
                    quality_report_path=str(b["qr"]),
                    editor_report_path=str(b["er"]),
                    max_per_format=5,
                )
                self.assertTrue(res["enqueued"], res)
                ids.append(res["id"])
                # Rewrite enqueuedAt deterministically to test FIFO ordering + pruning of oldest
                ep = Path(res["entryDir"]) / "entry.json"
                if ep.exists():
                    meta = json.loads(ep.read_text(encoding="utf-8"))
                    meta["enqueuedAt"] = f"2026-12-29T10:0{i}:00Z"
                    ep.write_text(json.dumps(meta), encoding="utf-8")

            st = ready_queue.queue_status(qdir)
            self.assertEqual(st["short"]["count"], 5)
            # Duplicate storyKey must be rejected
            dup_b = _make_valid_bundle(root / "sdup", slug="story-5", fmt="short", title="Story Number 5")
            dup_res = ready_queue.enqueue_approved_video(
                queue_dir=qdir,
                fmt="short",
                video_path=str(dup_b["video"]),
                metadata_path=str(dup_b["meta"]),
                storyboard_path=str(dup_b["sb"]),
                quality_report_path=str(dup_b["qr"]),
                editor_report_path=str(dup_b["er"]),
            )
            self.assertFalse(dup_res["enqueued"])
            self.assertIn("duplicate_story_already_queued", dup_res["reasons"])

            # Peek returns oldest remaining (story-1) without deleting it
            peek1 = ready_queue.peek_oldest_approved(qdir, "short")
            self.assertTrue(peek1["found"])
            self.assertEqual(peek1["title"], "Story Number 1")
            self.assertTrue(Path(peek1["entryDir"]).is_dir())

            # Consume removes only the consumed entry; next peek moves to story-2
            self.assertTrue(ready_queue.consume_entry(peek1["entryDir"]))
            self.assertFalse(Path(peek1["entryDir"]).exists())
            peek2 = ready_queue.peek_oldest_approved(qdir, "short")
            self.assertEqual(peek2["title"], "Story Number 2")

    def test_rejects_every_quality_threshold_and_hard_fail(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = _make_valid_bundle(root / "base", slug="ok", fmt="short")
            sb_ok = json.loads(b["sb"].read_text(encoding="utf-8"))
            qr_ok = json.loads(b["qr"].read_text(encoding="utf-8"))
            er_ok = json.loads(b["er"].read_text(encoding="utf-8"))

            cases = []

            def clone():
                return (
                    json.loads(json.dumps(sb_ok)),
                    json.loads(json.dumps(qr_ok)),
                    json.loads(json.dumps(er_ok)),
                )

            # Threshold failures
            sb, qr, er = clone(); qr["comparison"]["ourQuality"]["overallScore"] = 89.9
            cases.append(("visual_overall_below_90", sb, qr, er))
            sb, qr, er = clone(); qr["comparison"]["ourQuality"]["visualPacing"] = 81.9
            cases.append(("min_dim_below_82", sb, qr, er))
            sb, qr, er = clone(); qr["dualBenchmarks"]["driveReference"]["score"] = 87.9
            cases.append(("drive_benchmark_below_88", sb, qr, er))
            sb, qr, er = clone(); qr["dualBenchmarks"]["liveViralCompetitor"]["score"] = 87.9
            cases.append(("viral_benchmark_below_88", sb, qr, er))
            sb, qr, er = clone(); er["overallScore"] = 9.19
            cases.append(("editor_chief_failed", sb, qr, er))
            sb, qr, er = clone(); er["hardFails"] = ["no_repetition"]
            cases.append(("editor_chief_failed", sb, qr, er))

            # Audio & sentence hard fails
            sb, qr, er = clone(); qr["ourDetails"]["audioProbe"]["hasAudio"] = False
            cases.append(("broken_or_missing_audio", sb, qr, er))
            sb, qr, er = clone(); er["audioScriptAlignment"]["passed"] = False
            cases.append(("audio_script_alignment_failed", sb, qr, er))
            sb, qr, er = clone(); sb["beats"][0]["narration"] = "Developers can now merge code without"
            cases.append(("truncated_sentences", sb, qr, er))

            # Identity hard fails
            for flag in ("characterAltered", "characterObscured", "characterCropped", "voiceAltered", "identityLockFailed"):
                sb, qr, er = clone()
                qr["ourDetails"][flag] = True
                cases.append((f"identity_hard_fail:{flag}", sb, qr, er))

            for expected_substr, sb, qr, er in cases:
                verdict = ready_queue.validate_queue_admission(
                    fmt="short",
                    video_path=str(b["video"]),
                    storyboard=sb,
                    quality_report=qr,
                    editor_report=er,
                )
                self.assertFalse(verdict["approved"], f"Expected rejection for {expected_substr}")
                self.assertTrue(
                    any(expected_substr in r for r in verdict["reasons"]),
                    f"Expected '{expected_substr}' in {verdict['reasons']}",
                )

    def test_peek_revalidates_and_skips_corrupted_oldest_entry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            qdir = str(root / "ready_queue")
            b1 = _make_valid_bundle(root / "s1", slug="first", fmt="short", title="First Poisoned")
            b2 = _make_valid_bundle(root / "s2", slug="second", fmt="short", title="Second Clean")
            r1 = ready_queue.enqueue_approved_video(
                queue_dir=qdir, fmt="short", video_path=str(b1["video"]),
                metadata_path=str(b1["meta"]), storyboard_path=str(b1["sb"]),
                quality_report_path=str(b1["qr"]), editor_report_path=str(b1["er"]),
            )
            r2 = ready_queue.enqueue_approved_video(
                queue_dir=qdir, fmt="short", video_path=str(b2["video"]),
                metadata_path=str(b2["meta"]), storyboard_path=str(b2["sb"]),
                quality_report_path=str(b2["qr"]), editor_report_path=str(b2["er"]),
            )
            # Ensure ordering r1 < r2
            for idx, r in enumerate((r1, r2)):
                ep = Path(r["entryDir"]) / "entry.json"
                m = json.loads(ep.read_text(encoding="utf-8"))
                m["enqueuedAt"] = f"2026-12-29T10:0{idx}:00Z"
                ep.write_text(json.dumps(m), encoding="utf-8")

            # Tamper with oldest entry's editor report after enqueue
            er_path = Path(r1["entryDir"]) / "editor_report.json"
            tampered = json.loads(er_path.read_text(encoding="utf-8"))
            tampered["characterObscured"] = True
            er_path.write_text(json.dumps(tampered), encoding="utf-8")

            peeked = ready_queue.peek_oldest_approved(qdir, "short")
            self.assertTrue(peeked["found"])
            self.assertEqual(peeked["title"], "Second Clean")

    def test_long_format_enqueue_and_upload_consumption(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            qdir = str(root / "ready_queue")
            b = _make_valid_bundle(root / "l1", slug="long-roundup", fmt="long", title="Weekly AI Roundup")
            res = ready_queue.enqueue_approved_video(
                queue_dir=qdir,
                fmt="long",
                video_path=str(b["video"]),
                metadata_path=str(b["meta"]),
                storyboard_path=str(b["sb"]),
                quality_report_path=str(b["qr"]),
                editor_report_path=str(b["er"]),
                thumbnail_path=str(b["thumb"]),
            )
            self.assertTrue(res["enqueued"], res)
            peeked = ready_queue.peek_oldest_approved(qdir, "long")
            self.assertTrue(peeked["found"])
            self.assertTrue(peeked["thumbnailPath"].endswith("thumbnail.jpg"))

            # Quota exceeded MUST NOT consume queue entry
            yt_quota = _FakeYT([_FakeHttpError(403, "quotaExceeded", "Daily quota exceeded")])
            q_out = upload.upload_video(
                video_path=peeked["videoPath"],
                metadata_path=peeked["metadataPath"],
                storyboard_path=peeked["storyboardPath"],
                thumbnail_path="",
                posted_history_path=str(root / "posted_history.json"),
                pending_upload_path=str(root / "pending.json"),
                upload_health_path=str(root / "health.json"),
                fmt="long",
                run_mode="daily",
                consume_entry_dir=peeked["entryDir"],
                youtube_client=yt_quota,
            )
            self.assertTrue(q_out["skipped"])
            self.assertEqual(q_out["reason"], "quota_exceeded")
            self.assertTrue(Path(peeked["entryDir"]).is_dir())

            # Successful upload consumes queue entry
            yt_ok = _FakeYT([{"id": "yt-long-123"}])
            ok_out = upload.upload_video(
                video_path=peeked["videoPath"],
                metadata_path=peeked["metadataPath"],
                storyboard_path=peeked["storyboardPath"],
                thumbnail_path="",
                posted_history_path=str(root / "posted_history.json"),
                pending_upload_path=str(root / "pending.json"),
                upload_health_path=str(root / "health.json"),
                fmt="long",
                run_mode="daily",
                consume_entry_dir=peeked["entryDir"],
                youtube_client=yt_ok,
            )
            self.assertEqual(ok_out["videoId"], "yt-long-123")
            self.assertTrue(ok_out["queueEntryConsumed"])
            self.assertFalse(Path(peeked["entryDir"]).exists())

    def test_upload_blocks_hard_fails_without_calling_youtube_or_consuming(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            b = _make_valid_bundle(root / "bad", slug="bad-short", fmt="short")
            entry_dir = root / "entry"
            entry_dir.mkdir()
            sb_data = json.loads(b["sb"].read_text(encoding="utf-8"))
            sb_data["characterAltered"] = True
            b["sb"].write_text(json.dumps(sb_data), encoding="utf-8")

            yt = _FakeYT([{"id": "should-never-run"}])
            out = upload.upload_video(
                video_path=str(b["video"]),
                metadata_path=str(b["meta"]),
                storyboard_path=str(b["sb"]),
                posted_history_path=str(root / "posted.json"),
                pending_upload_path=str(root / "pending.json"),
                upload_health_path=str(root / "health.json"),
                fmt="short",
                run_mode="daily",
                consume_entry_dir=str(entry_dir),
                youtube_client=yt,
            )
            self.assertTrue(out["skipped"])
            self.assertEqual(out["reason"], "hard_fail_blocked")
            self.assertEqual(yt._videos.calls, 0)
            self.assertTrue(entry_dir.is_dir())

            # Truncated sentence also hard-blocked
            sb_data["characterAltered"] = False
            sb_data["beats"][0]["narration"] = "Sony secretly updated the console rules to"
            b["sb"].write_text(json.dumps(sb_data), encoding="utf-8")
            out2 = upload.upload_video(
                video_path=str(b["video"]),
                metadata_path=str(b["meta"]),
                storyboard_path=str(b["sb"]),
                posted_history_path=str(root / "posted.json"),
                pending_upload_path=str(root / "pending.json"),
                upload_health_path=str(root / "health.json"),
                fmt="short",
                run_mode="daily",
                consume_entry_dir=str(entry_dir),
                youtube_client=yt,
            )
            self.assertTrue(out2["skipped"])
            self.assertEqual(out2["reason"], "hard_fail_blocked")
            self.assertEqual(yt._videos.calls, 0)
            self.assertTrue(entry_dir.is_dir())


class TestSequentialBootcampAndQueueWorkflows(unittest.TestCase):
    def test_all_workflows_parse_and_preserve_v7_actions(self):
        wf_dir = ROOT / ".github" / "workflows"
        files = sorted(wf_dir.glob("*.yml"))
        self.assertGreaterEqual(len(files), 3)
        for wf in files:
            _load_yaml_via_ruby(wf)
            raw = wf.read_text(encoding="utf-8")
            self.assertNotIn("actions/checkout@v4", raw, str(wf))
            self.assertNotIn("actions/setup-node@v4", raw, str(wf))
            self.assertNotIn("actions/setup-python@v5", raw, str(wf))
            self.assertNotIn("actions/upload-artifact@v4", raw, str(wf))

    def test_bootcamp_sequential_clean_runner_jobs_and_artifacts(self):
        bc_path = ROOT / ".github" / "workflows" / "bootcamp.yml"
        data = _load_yaml_via_ruby(bc_path)
        on_block = data.get("on") or data.get("true") or {}
        fmt_input = on_block["workflow_dispatch"]["inputs"]["format"]
        self.assertEqual(fmt_input["default"], "both")
        self.assertEqual(set(fmt_input["options"]), {"both", "short", "long"})

        jobs = data["jobs"]
        self.assertIn("bootcamp-short", jobs)
        self.assertIn("bootcamp-long", jobs)
        self.assertEqual(jobs["bootcamp-long"]["needs"], "bootcamp-short")
        self.assertIn("always()", jobs["bootcamp-long"]["if"])
        self.assertIn("inputs.format == 'long'", jobs["bootcamp-long"]["if"])

        raw = bc_path.read_text(encoding="utf-8")
        self.assertIn("mojawire-bootcamp-short", raw)
        self.assertIn("mojawire-bootcamp-long", raw)
        self.assertIn("render_long_chunked.py", raw)
        self.assertIn("ready_queue.py enqueue", raw)

    def test_daily_and_weekly_keep_separate_crons_and_queue_uploads(self):
        daily = _load_yaml_via_ruby(ROOT / ".github" / "workflows" / "daily_run.yml")
        weekly = _load_yaml_via_ruby(ROOT / ".github" / "workflows" / "weekly_longform.yml")
        d_cron = (daily.get("on") or daily.get("true"))["schedule"][0]["cron"]
        w_cron = (weekly.get("on") or weekly.get("true"))["schedule"][0]["cron"]
        self.assertEqual(d_cron, "0 6 * * *")
        self.assertEqual(w_cron, "0 4 * * 0")
        self.assertNotEqual(d_cron, w_cron)

        d_raw = (ROOT / ".github" / "workflows" / "daily_run.yml").read_text(encoding="utf-8")
        w_raw = (ROOT / ".github" / "workflows" / "weekly_longform.yml").read_text(encoding="utf-8")
        self.assertIn("ready_queue.py peek --format short", d_raw)
        self.assertIn("--consume-entry-dir", d_raw)
        self.assertIn("ready_queue.py peek --format long", w_raw)
        self.assertIn("--consume-entry-dir", w_raw)
        self.assertIn("render_long_chunked.py", w_raw)


if __name__ == "__main__":
    unittest.main()
