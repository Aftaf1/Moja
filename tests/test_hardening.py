"""Unit tests for Moja operational hardening:
  - YouTube quotaExceeded / uploadLimitExceeded no-retry handling vs transient 429/5xx retries
  - Persistent data/posted_history.json dedup (canonical URL, HN item ID, fuzzy headline, youtube_video_id)
  - Failure alert hook (silent no-op when unset, redaction, editor_chief 5-reject streak, 0 Drive refs)
  - Supervisor cooldown (>= 2 consecutive same-bottleneck runs, max 1 edit every 3 runs)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents import editor_chief, supervisor
import fetch_news
from scripts import sync_drive_refs
import upload
from utils import alerts


class FakeResp:
    def __init__(self, status: int):
        self.status = status


class FakeHttpError(Exception):
    def __init__(self, status: int, reason: str, message: str = "API error"):
        super().__init__(message)
        self.resp = FakeResp(status)
        self.content = json.dumps(
            {
                "error": {
                    "code": status,
                    "message": message,
                    "errors": [{"reason": reason, "message": message}],
                }
            }
        ).encode("utf-8")


class FakeRequest:
    def __init__(self, outcomes):
        self._outcomes = outcomes

    def execute(self):
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class FakeVideosAPI:
    def __init__(self, outcomes):
        self._outcomes = outcomes
        self.calls = 0

    def insert(self, **kwargs):
        self.calls += 1
        return FakeRequest(self._outcomes)


class FakeYouTubeClient:
    def __init__(self, outcomes):
        self._videos = FakeVideosAPI(outcomes)

    def videos(self):
        return self._videos

    def thumbnails(self):
        raise RuntimeError("unused")

    def commentThreads(self):
        raise RuntimeError("unused")


class TestYouTubeQuotaAndErrorHandling(unittest.TestCase):
    def _prep_files(self, td: Path):
        vid = td / "video.mp4"
        vid.write_bytes(b"fake-mp4-bytes")
        meta = td / "metadata.json"
        meta.write_text(
            json.dumps(
                {
                    "title": "New Local Model Runs Fast",
                    "description": "Summary text.",
                    "sourceUrl": "https://example.com/model",
                    "hnId": "44556677",
                }
            ),
            encoding="utf-8",
        )
        sb = td / "storyboard.json"
        sb.write_text(
            json.dumps(
                {
                    "lead": {
                        "id": "hn:44556677",
                        "hnId": "44556677",
                        "headline": "New Local Model Runs Fast",
                        "url": "https://example.com/model",
                    }
                }
            ),
            encoding="utf-8",
        )
        return vid, meta, sb

    def test_quota_exceeded_never_retries_saves_pending_and_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            vid, meta, sb = self._prep_files(p)
            hist = p / "posted_history.json"
            pending = p / "pending_upload.json"
            health = p / "upload_health.json"
            yt = FakeYouTubeClient([FakeHttpError(403, "quotaExceeded", "The request cannot be completed because you have exceeded your quota.")])
            sleeps = []

            with mock.patch("utils.alerts.send_alert") as mock_alert:
                res = upload.upload_video(
                    video_path=str(vid),
                    metadata_path=str(meta),
                    storyboard_path=str(sb),
                    thumbnail_path="",
                    posted_history_path=str(hist),
                    pending_upload_path=str(pending),
                    upload_health_path=str(health),
                    fmt="short",
                    run_mode="daily",
                    youtube_client=yt,
                    retry_sleep_fn=sleeps.append,
                )

            self.assertEqual(yt._videos.calls, 1, "quotaExceeded must NEVER retry")
            self.assertEqual(sleeps, [])
            self.assertTrue(res["skipped"])
            self.assertEqual(res["reason"], "quota_exceeded")
            self.assertFalse(res["postedHistoryUpdated"])
            self.assertTrue(pending.exists())
            saved = json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["reason"], "quota_exceeded")
            self.assertEqual(saved["videoPath"], str(vid))
            self.assertTrue(mock_alert.called)

    def test_upload_limit_exceeded_also_no_retry(self):
        info = upload.classify_youtube_error(FakeHttpError(403, "uploadLimitExceeded", "The user has exceeded the number of videos they may upload."))
        self.assertEqual(info["kind"], "quota_exceeded")
        self.assertFalse(info["retryable"])

    def test_transient_503_and_429_retry_and_record_video_id(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            vid, meta, sb = self._prep_files(p)
            hist = p / "posted_history.json"
            pending = p / "pending_upload.json"
            health = p / "upload_health.json"
            yt = FakeYouTubeClient(
                [
                    FakeHttpError(429, "rateLimitExceeded", "Too many requests"),
                    FakeHttpError(503, "backendError", "Service unavailable"),
                    {"id": "yt_abc123"},
                ]
            )
            sleeps = []

            res = upload.upload_video(
                video_path=str(vid),
                metadata_path=str(meta),
                storyboard_path=str(sb),
                thumbnail_path="",
                posted_history_path=str(hist),
                pending_upload_path=str(pending),
                upload_health_path=str(health),
                fmt="short",
                run_mode="daily",
                youtube_client=yt,
                retry_sleep_fn=sleeps.append,
            )

            self.assertEqual(yt._videos.calls, 3)
            self.assertEqual(sleeps, [2, 4])
            self.assertEqual(res["videoId"], "yt_abc123")
            self.assertTrue(res["postedHistoryUpdated"])
            logged = json.loads(hist.read_text(encoding="utf-8"))
            self.assertEqual(len(logged), 1)
            self.assertEqual(logged[0]["hn_id"], "44556677")
            self.assertEqual(logged[0]["youtube_video_id"], "yt_abc123")

    def test_auth_error_alerts_immediately_without_retry(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            vid, meta, sb = self._prep_files(p)
            hist = p / "posted_history.json"
            pending = p / "pending_upload.json"
            health = p / "upload_health.json"
            yt = FakeYouTubeClient([FakeHttpError(401, "authError", "invalid_grant: Token has been expired or revoked.")])

            with mock.patch("utils.alerts.send_alert") as mock_alert:
                with self.assertRaises(FakeHttpError):
                    upload.upload_video(
                        video_path=str(vid),
                        metadata_path=str(meta),
                        storyboard_path=str(sb),
                        thumbnail_path="",
                        posted_history_path=str(hist),
                        pending_upload_path=str(pending),
                        upload_health_path=str(health),
                        fmt="short",
                        run_mode="daily",
                        youtube_client=yt,
                        retry_sleep_fn=lambda _: None,
                    )

            self.assertEqual(yt._videos.calls, 1)
            self.assertTrue(mock_alert.called)
            self.assertIn("OAuth", mock_alert.call_args[0][0])


class TestPostedHistoryDedup(unittest.TestCase):
    def test_seeded_posted_history_and_dedup_rules(self):
        seeded = fetch_news.load_posted_stories(str(ROOT / "data" / "posted_history.json"))
        self.assertGreaterEqual(len(seeded), 6)

        with tempfile.TemporaryDirectory() as td:
            hist_path = str(Path(td) / "posted_history.json")
            added = fetch_news.record_posted_story(
                hist_path,
                url="https://www.example.com/blog/ai-compiler/?utm_source=hn&ref=front",
                title="Open-Source AI Compiler Cuts Latency by 40%",
                hn_id="49887766",
                youtube_video_id="VID_999",
                posted_at="2026-12-28T12:00:00Z",
            )
            self.assertTrue(added)
            entries = fetch_news.load_posted_stories(hist_path)
            self.assertEqual(entries[0]["youtube_video_id"], "VID_999")
            self.assertEqual(entries[0]["hn_id"], "49887766")

            # Canonical URL match (strips www + utm_source + ref)
            dup_url, r_url = fetch_news.is_story_posted(
                {"url": "https://example.com/blog/ai-compiler", "title": "Completely Different Headline"},
                entries,
            )
            self.assertTrue(dup_url)
            self.assertIn("url match", r_url)

            # HN item ID match
            dup_hn, r_hn = fetch_news.is_story_posted(
                {"url": "https://other-mirror.dev/copy", "title": "Mirror Post", "hnId": "49887766"},
                entries,
            )
            self.assertTrue(dup_hn)
            self.assertIn("hn_id match", r_hn)

            # Fuzzy headline match
            dup_fuzzy, r_fuzzy = fetch_news.is_story_posted(
                {"url": "https://news.other/post", "title": "Open Source AI Compiler Cuts Latency 40%"},
                entries,
            )
            self.assertTrue(dup_fuzzy)
            self.assertTrue("fuzzy" in r_fuzzy or "normalized_key" in r_fuzzy or "token" in r_fuzzy)

            # Fresh unrelated story passes
            dup_fresh, _ = fetch_news.is_story_posted(
                {"url": "https://techcrunch.com/2026/12/28/robotics-battery", "title": "New Solid-State Battery Doubles Drone Flight Time", "hnId": "50001122"},
                entries,
            )
            self.assertFalse(dup_fresh)

    def test_parse_feed_extracts_hn_id(self):
        xml = b"""<rss version="2.0"><channel><item>
          <title>Show HN: Tiny Fast SQL Engine in Rust</title>
          <link>https://example.com/tiny-sql</link>
          <description><![CDATA[Article URL: https://example.com/tiny-sql Comments URL: https://news.ycombinator.com/item?id=48112233 Points: 210 # Comments: 48]]></description>
        </item></channel></rss>"""
        stories = fetch_news.parse_feed("Hacker News", xml)
        self.assertEqual(len(stories), 1)
        self.assertEqual(stories[0]["hnId"], "48112233")


class TestAlertsAndThresholds(unittest.TestCase):
    def test_alerts_noop_and_redaction(self):
        with mock.patch.dict("os.environ", {"DISCORD_WEBHOOK_URL": "", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            res = alerts.send_alert("Test", "Silent")
            self.assertTrue(res["skipped"])
            self.assertFalse(res["sent"])

        posted = []
        with (
            mock.patch.dict(
                "os.environ",
                {
                    "DISCORD_WEBHOOK_URL": "https://discord.example/hook",
                    "TELEGRAM_BOT_TOKEN": "",
                    "TELEGRAM_CHAT_ID": "",
                    "YOUTUBE_REFRESH_TOKEN": "1//0gSECRET_REFRESH_TOKEN",
                },
            ),
            mock.patch.object(alerts, "_post_json", side_effect=lambda u, p, timeout=10: posted.append(p) or 204),
        ):
            res = alerts.send_alert("Auth Error", "Token 1//0gSECRET_REFRESH_TOKEN expired", level="critical")
            self.assertTrue(res["sent"])
            blob = json.dumps(posted)
            self.assertNotIn("1//0gSECRET_REFRESH_TOKEN", blob)
            self.assertIn("[REDACTED]", blob)

    def test_editor_chief_alerts_after_five_consecutive_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            sb = p / "sb.json"
            news = p / "news.json"
            out = p / "editor_chief_report.json"
            sb.write_text(json.dumps({"beats": [], "fullScript": "short"}), encoding="utf-8")
            news.write_text(json.dumps({"lead": {"headline": "Stub"}}), encoding="utf-8")

            bad_report = {
                "generatedAt": "2026-12-28T12:00:00Z",
                "modelUsed": "det",
                "tone": "neutral",
                "minJournalismScore": 9.2,
                "overallScore": 5.0,
                "rubricScores": {"contextDepth": 4, "clarityForNonExperts": 5, "noRepetition": 5, "cleanMetadata": 5, "toneMatchedCta": 6},
                "hardFails": ["context_depth"],
                "journalismPassed": False,
                "visualCriticStatus": "skipped",
                "publishApproved": False,
            }

            with (
                mock.patch.object(editor_chief, "evaluate_script", return_value=bad_report),
                mock.patch("utils.alerts.send_alert") as mock_alert,
                mock.patch.object(sys, "argv", ["editor_chief.py", "--storyboard", str(sb), "--news", str(news), "--out", str(out), "--skip-visual-check"]),
            ):
                for _ in range(4):
                    editor_chief.main()
                self.assertEqual(mock_alert.call_count, 0)
                editor_chief.main()
                self.assertEqual(mock_alert.call_count, 1)
                self.assertIn("5 stories", mock_alert.call_args[0][0])

    def test_drive_sync_alerts_when_configured_and_returns_zero(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            fake_gdown = mock.MagicMock()
            fake_gdown.download_folder.return_value = []
            with (
                mock.patch.dict(sys.modules, {"gdown": fake_gdown}),
                mock.patch("utils.alerts.send_alert") as mock_alert,
            ):
                status = sync_drive_refs.sync_drive_folder(
                    "https://drive.google.com/drive/folders/fake",
                    out_dir=p / "refs",
                    status_out=p / "status.json",
                )
            self.assertEqual(status["totalLocalCount"], 0)
            self.assertTrue(mock_alert.called)


class TestSupervisorCooldown(unittest.TestCase):
    def test_requires_2_consecutive_runs_and_caps_1_edit_per_3_runs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir(parents=True)
            (root / "config").mkdir(parents=True)
            (root / "state").mkdir(parents=True)
            shutil.copy2(ROOT / "data" / "editorial_playbook.json", root / "data" / "editorial_playbook.json")
            shutil.copy2(ROOT / "config" / "optimization_rules.json", root / "config" / "optimization_rules.json")
            decisions_path = root / "data" / "supervisor_decisions.json"
            decisions_path.write_text(json.dumps({"version": 1, "last_bottleneck_key": None, "consecutive_bottleneck_count": 0, "decisions": []}))
            ec_path = root / "state" / "editor_chief_report.json"
            vc_path = root / "state" / "quality_comparison.json"
            ec_path.write_text(json.dumps({"overallScore": 7.0, "journalismPassed": False, "publishApproved": False, "hardFails": []}))
            vc_path.write_text(json.dumps({"comparison": {"passedTarget": True, "ourQuality": {"overallScore": 86.0}}}))

            def run_step(hook_val: float):
                return supervisor.run_supervisor(
                    report_paths={"editor_chief": str(ec_path), "vision_critic": str(vc_path)},
                    decisions_path=str(decisions_path),
                    repo_root=str(root),
                    skip_tests=True,
                    proposed_override={
                        "weakestAgent": "vision_critic",
                        "diagnosis": "Repeated pacing issue",
                        "proposedFile": "config/optimization_rules.json",
                        "proposedPatch": {"introHookSec": hook_val},
                    },
                )["decision"]

            # Run 1: streak=1 -> deferred
            d1 = run_step(1.9)
            self.assertEqual(d1["status"], "skipped_streak")
            self.assertEqual(d1["consecutiveBottleneckCount"], 1)

            # Run 2: streak=2, no prior edit -> applied
            d2 = run_step(1.9)
            self.assertEqual(d2["status"], "applied")
            self.assertEqual(d2["consecutiveBottleneckCount"], 2)

            # Run 3: streak=3, runsSinceLastEdit=1 -> cooldown
            d3 = run_step(1.8)
            self.assertEqual(d3["status"], "skipped_cooldown")
            self.assertEqual(d3["runsSinceLastEdit"], 1)

            # Run 4: streak=4, runsSinceLastEdit=2 -> cooldown
            d4 = run_step(1.8)
            self.assertEqual(d4["status"], "skipped_cooldown")
            self.assertEqual(d4["runsSinceLastEdit"], 2)

            # Run 5: streak=5, runsSinceLastEdit=3 -> applied again!
            d5 = run_step(1.8)
            self.assertEqual(d5["runsSinceLastEdit"], 3)
            self.assertFalse(d5["cooldownActive"])
            self.assertEqual(d5["status"], "applied")


if __name__ == "__main__":
    unittest.main()
