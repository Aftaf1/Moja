"""Unit tests for full-article extraction, pre-flight context gate, HN comment enrichment, and raw metadata stripping."""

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

from agents import editor_chief
import fetch_news
import generate_scene_plan


def _make_rich_article_paragraphs(word_target: int = 310) -> str:
    sents = [
        "Anthropic researchers published a detailed engineering report examining unexpected behavior inside automated coding tools used by software teams worldwide.",
        "The investigation started after independent developers reported that their accounts were flagged during routine repository reviews and automated pull request tests.",
        "Company engineers clarified that safety filters mistakenly treated benign research scripts as policy violations because several shared helper patterns overlapped with known attack tooling.",
        "Over the past two weeks, the engineering team rebuilt the classifier pipeline using verified test repositories and clearer appeal workflows for active account holders.",
        "Developers affected by the temporary lockouts said faster communication and transparent logs matter just as much as accurate detection when teams depend on cloud assistants daily.",
        "According to the published postmortem, false positive flags dropped sharply after updating review thresholds and adding human escalation for disputed project suspensions.",
        "Independent security analysts praised the technical write-up for sharing concrete examples while urging major AI labs to publish independent audit metrics alongside product updates.",
        "Meanwhile, smaller teams are adding local fallback scripts and clearer version-control safeguards so a single account hold cannot stall active release schedules overnight.",
        "The company promised quarterly reliability summaries covering automated moderation errors, appeal resolution speeds, and policy changes affecting open-source research contributors globally.",
    ]
    out = []
    words = 0
    idx = 0
    while words < word_target:
        s = sents[idx % len(sents)]
        if idx >= len(sents):
            s = f"Follow-up note {idx}: {s}"
        out.append(f"<p>{s}</p>")
        words += len(s.split())
        idx += 1
    return "\n".join(out)


class TestArticleExtractionAndContextGate(unittest.TestCase):
    def test_extract_article_body_strips_chrome_and_extracts_full_prose(self) -> None:
        html_doc = f"""
        <html><head><title>Report</title><style>.x{{color:red}}</style></head>
        <body>
          <nav><p>Navigation links and menu items that should never appear inside extracted body text.</p></nav>
          <article>
            <h2>Automated Safety Filters Updated</h2>
            {_make_rich_article_paragraphs(310)}
          </article>
          <footer><p>Footer copyright notice and legal links that should be stripped out completely.</p></footer>
        </body></html>
        """
        res = fetch_news.extract_article_body(html_doc, url="https://example.com/report")
        self.assertFalse(res["paywalled"])
        self.assertFalse(res["loginGated"])
        self.assertFalse(res["botBlocked"])
        self.assertGreaterEqual(res["wordCount"], 250)
        self.assertNotIn("Navigation links", res["articleBody"])
        self.assertNotIn("Footer copyright", res["articleBody"])
        self.assertIn("Anthropic researchers", res["articleBody"])

    def test_extract_article_body_flags_paywall_and_login_gate_and_bot_block(self) -> None:
        paywall_html = (
            '<html><head><script type="application/ld+json">{"isAccessibleForFree": false}</script></head>'
            "<body><article><p>Subscribe to continue reading this exclusive article for paying subscribers only today.</p></article></body></html>"
        )
        res_pw = fetch_news.extract_article_body(paywall_html, url="https://wsj.com/story")
        self.assertTrue(res_pw["paywalled"])
        self.assertEqual(res_pw["blockedReason"], "paywalled")

        login_html = (
            "<html><body><main><p>Please log in to view this member discussion and sign in to continue reading the full update.</p></main></body></html>"
        )
        res_login = fetch_news.extract_article_body(login_html, url="https://example.org/post")
        self.assertTrue(res_login["loginGated"])
        self.assertEqual(res_login["blockedReason"], "login_gated")

        bot_html = "<html><head><title>Just a moment...</title></head><body>cf-browser-verification</body></html>"
        res_bot = fetch_news.extract_article_body(bot_html, url="https://example.org/blocked")
        self.assertTrue(res_bot["botBlocked"])

    def test_context_gate_rejects_social_short_paywall_and_falls_back_to_next_candidate(self) -> None:
        rich_html = f"<html><body><article>{_make_rich_article_paragraphs(320)}</article></body></html>"
        ranked = [
            {
                "id": "1",
                "hnId": "111",
                "title": "Anthropic controversy thread on social media",
                "summary": "338 comments on twitter.com",
                "url": "https://twitter.com/someuser/status/12345",
                "sourceName": "Hacker News",
                "sourceDomain": "twitter.com",
                "points": 500,
                "comments": 338,
                "stars": 0,
            },
            {
                "id": "2",
                "hnId": "222",
                "title": "Paywalled chip story behind subscriber wall",
                "summary": "Brief teaser sentence about chips.",
                "url": "https://wsj.com/articles/chip-story",
                "sourceName": "Hacker News",
                "sourceDomain": "wsj.com",
                "points": 420,
                "comments": 210,
                "stars": 0,
            },
            {
                "id": "3",
                "hnId": "333",
                "title": "Too short announcement blurb only",
                "summary": "Short teaser with barely twenty words about a product update announced briefly today without body depth.",
                "url": "https://blog.example.com/short",
                "sourceName": "Hacker News",
                "sourceDomain": "blog.example.com",
                "points": 380,
                "comments": 190,
                "stars": 0,
            },
            {
                "id": "4",
                "hnId": "444",
                "title": "Anthropic publishes full postmortem on automated developer account lockouts",
                "summary": "Brief RSS line",
                "url": "https://techcrunch.com/2026/12/28/anthropic-postmortem/",
                "sourceName": "TechCrunch AI",
                "sourceDomain": "techcrunch.com",
                "publishedAt": "2026-12-28T12:00:00+00:00",
                "points": 290,
                "comments": 120,
                "stars": 0,
            },
        ]

        def fake_fetch_full(url: str) -> dict:
            if "wsj.com" in url:
                return {"articleBody": "", "summary": "", "summarySentences": [], "wordCount": 0, "paywalled": True, "loginGated": False, "botBlocked": False, "blockedReason": "paywalled"}
            if "short" in url:
                return {"articleBody": "Only a tiny blurb about a launch with very few words present.", "summary": "Tiny blurb.", "summarySentences": [], "wordCount": 12, "paywalled": False, "loginGated": False, "botBlocked": False, "blockedReason": ""}
            return fetch_news.extract_article_body(rich_html, url=url)

        fake_comments = [
            "Developers noted that transparent appeal logs would prevent days of blocked builds when automated safety filters misfire on benign helper scripts.",
            "Several teams started keeping offline fallback scripts and local test runners ready so cloud assistant lockouts cannot stall urgent shipping deadlines.",
        ]

        with (
            mock.patch.object(fetch_news, "fetch_full_article", side_effect=fake_fetch_full),
            mock.patch.object(fetch_news, "fetch_hn_top_comments", return_value=fake_comments),
        ):
            payload = fetch_news.build_payload(ranked, min_words=250)

        self.assertEqual(payload["lead"]["url"], "https://techcrunch.com/2026/12/28/anthropic-postmortem/")
        self.assertTrue(payload["lead"]["contextGatePassed"])
        self.assertGreaterEqual(payload["lead"]["articleWordCount"], 250)
        self.assertEqual(len(payload["lead"]["topComments"]), 2)
        self.assertEqual(len(payload["contextRejectedCandidates"]), 3)
        reasons = [r["reason"] for r in payload["contextRejectedCandidates"]]
        self.assertTrue(any("social_or_bare_domain" in r for r in reasons))
        self.assertIn("paywalled", reasons)
        self.assertTrue(any("body_too_short" in r for r in reasons))

        # Verify captions emitted by fetch_news.py contain zero raw counts or bare domains
        for cap in payload["lead"]["captions"]:
            self.assertIsNone(fetch_news.RAW_COUNT_RE.search(cap["text"]), cap)
            self.assertIsNone(fetch_news.BARE_DOMAIN_RE.search(cap["text"]), cap)

    def test_context_gate_raises_when_all_candidates_are_hollow(self) -> None:
        ranked = [
            {"id": "1", "title": "Hollow tweet", "summary": "338 comments twitter.com", "url": "https://x.com/foo/status/1", "sourceName": "HN", "sourceDomain": "x.com", "points": 100, "comments": 338, "stars": 0},
            {"id": "2", "title": "Stub blog post", "summary": "Too short", "url": "https://small.example.org/stub", "sourceName": "HN", "sourceDomain": "small.example.org", "points": 80, "comments": 50, "stars": 0},
        ]
        with mock.patch.object(
            fetch_news,
            "fetch_full_article",
            return_value={"articleBody": "Barely ten words here.", "summary": "", "summarySentences": [], "wordCount": 4, "paywalled": False, "loginGated": False, "botBlocked": False, "blockedReason": ""},
        ):
            with self.assertRaises(RuntimeError):
                fetch_news.build_payload(ranked, min_words=250)

    def test_fetch_hn_top_comments_skips_deleted_short_and_strips_metadata(self) -> None:
        fake_items = {
            "99999": {"id": 99999, "kids": [1, 2, 3, 4]},
            "1": {"id": 1, "type": "comment", "deleted": True, "text": "deleted"},
            "2": {"id": 2, "type": "comment", "text": "Too short reply."},
            "3": {"id": 3, "type": "comment", "text": "Check twitter.com and 338 comments for context. Real engineering teams need clear appeal logs and predictable moderation rules when automated safety filters disable active projects."},
            "4": {"id": 4, "type": "comment", "text": "Our team added local fallback scripts and automated unit checks so temporary outages or account flags never pause critical production software releases unexpectedly."},
        }

        class FakeResp:
            def __init__(self, body: bytes):
                self._body = body
            def read(self):
                return self._body
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=5):
            for item_id, obj in fake_items.items():
                if f"/item/{item_id}.json" in req.full_url:
                    return FakeResp(json.dumps(obj).encode("utf-8"))
            return FakeResp(b"{}")

        with mock.patch.object(fetch_news.urllib.request, "urlopen", side_effect=fake_urlopen):
            comments = fetch_news.fetch_hn_top_comments("99999", max_comments=3)

        self.assertEqual(len(comments), 2)
        for c in comments:
            self.assertNotIn("twitter.com", c.lower())
            self.assertNotIn("338 comments", c.lower())


class TestMetadataStrippingAndCleanStoryboard(unittest.TestCase):
    def test_strip_raw_metadata_removes_counts_and_domains(self) -> None:
        raw = "Over 338 comments are discussing Anthropic bans on twitter.com and https://x.com/foo/bar (Points: 412 # Comments: 338)."
        cleaned = fetch_news.strip_raw_metadata(raw)
        self.assertIsNone(fetch_news.RAW_COUNT_RE.search(cleaned), cleaned)
        self.assertIsNone(fetch_news.BARE_DOMAIN_RE.search(cleaned), cleaned)
        self.assertNotIn("https://", cleaned)

        cleaned_sp = generate_scene_plan.strip_raw_metadata(raw)
        self.assertIsNone(editor_chief.RAW_COUNT_RE.search(cleaned_sp), cleaned_sp)
        self.assertIsNone(editor_chief.BARE_DOMAIN_RE.search(cleaned_sp), cleaned_sp)

    def test_storyboard_from_rich_story_has_no_raw_counts_bare_domains_or_duplicated_cards(self) -> None:
        rich_body = fetch_news.extract_article_body(
            f"<html><body><article>{_make_rich_article_paragraphs(310)}</article></body></html>",
            url="https://techcrunch.com/2026/12/28/anthropic-postmortem/",
        )
        news = {
            "generatedAt": "2026-12-28T18:00:00Z",
            "lead": {
                "headline": "Anthropic fixes automated filter lockouts after developer backlash",
                "summary": rich_body["summary"],
                "articleBody": rich_body["articleBody"],
                "articleWordCount": rich_body["wordCount"],
                "summarySentences": rich_body["summarySentences"],
                "commentsText": "Developers urged clearer appeal logs and transparent moderation reviews for research accounts on twitter.com with 338 comments.",
                "sourceName": "twitter.com",
                "sourceDomain": "twitter.com",
                "url": "https://techcrunch.com/2026/12/28/anthropic-postmortem/",
                "points": 490,
                "comments": 338,
                "stars": 0,
            },
        }
        with tempfile.TemporaryDirectory() as td:
            sb = generate_scene_plan.build_storyboard(
                news,
                state_path=str(Path(td) / "last_render.json"),
                persist_state=False,
            )

        # Ensure zero raw counts or bare domains in voiceover or extracted card copy
        for b in sb["beats"]:
            self.assertIsNone(editor_chief.RAW_COUNT_RE.search(b["narration"]), b["narration"])
            self.assertIsNone(editor_chief.BARE_DOMAIN_RE.search(b["narration"]), b["narration"])
            for sf in b.get("subFrames") or []:
                for fld in ("headline", "statValue", "detail"):
                    self.assertIsNone(editor_chief.RAW_COUNT_RE.search(str(sf.get(fld) or "")), sf)
                    self.assertIsNone(editor_chief.BARE_DOMAIN_RE.search(str(sf.get(fld) or "")), sf)

        det = editor_chief.deterministic_grade(sb, news, editor_chief.DEFAULT_PLAYBOOK)
        self.assertGreaterEqual(det["scores"]["contextDepth"], 9.0, det)
        self.assertFalse(any("context_depth" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertFalse(any("clean_metadata" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertFalse(any("no_repetition" in hf for hf in det["hardFails"]), det["hardFails"])

        # Audio/script card deduplication check (beat1.subline must NOT duplicate timeline/workflow card copy)
        align = editor_chief.check_audio_script_alignment(sb)
        self.assertEqual(align["duplicatedCards"], [], align)


if __name__ == "__main__":
    unittest.main()
