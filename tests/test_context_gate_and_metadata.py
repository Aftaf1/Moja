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


class TestRepliesSanitizerAndCardDedup(unittest.TestCase):
    def test_replies_and_engagement_counts_stripped_and_flagged(self) -> None:
        samples = [
            "OpenAI sparked 187 replies after releasing new developer controls on twitter.com.",
            "Thread drew 1 reply and 1,234 comments (Replies: 187, Likes: 3.2K, 45 retweets, 88 reposts, 12 shares).",
            "187 replies on this post and 250+ comments plus 497 pts.",
        ]
        for raw in samples:
            self.assertTrue(editor_chief.RAW_COUNT_RE.search(raw) or editor_chief.RAW_COUNT_LABEL_RE.search(raw), raw)
            for fn in (fetch_news.strip_raw_metadata, generate_scene_plan.strip_raw_metadata):
                cleaned = fn(raw)
                self.assertIsNone(editor_chief.RAW_COUNT_RE.search(cleaned), cleaned)
                self.assertIsNone(editor_chief.RAW_COUNT_LABEL_RE.search(cleaned), cleaned)
                self.assertIsNone(editor_chief.BARE_DOMAIN_RE.search(cleaned), cleaned)
                self.assertNotIn("187", cleaned, cleaned)
                self.assertNotIn("repl", cleaned.lower(), cleaned)

    def test_deduplicates_comp_terminal_and_metric_key_point_against_pillars_and_cleans_replies(self) -> None:
        rich_body = fetch_news.extract_article_body(
            f"<html><body><article>{_make_rich_article_paragraphs(320)}</article></body></html>",
            url="https://techcrunch.com/2026/12/28/openai-startup-lessons/",
        )
        sb = {
            "theme": "dev_tools",
            "themeLabel": "DEV TOOLS",
            "fullScript": (
                "OpenAI added new workspace controls for developers today. "
                "Founders building small apps face tighter competition from big labs. "
                "Teams focus on niche workflows and fast customer support to stand out. "
                "Developers want clearer API pricing before committing big budgets. "
                "Would you double down on a niche workflow, or pivot your product today?"
            ),
            "lead": {
                "headline": "OpenAI adds workspace controls for startup builders",
                "summary": rich_body["summary"] + " The post drew 187 replies on twitter.com.",
                "summarySentences": rich_body["summarySentences"],
                "commentsText": "Founders debated pricing stability across 187 replies.",
                "sourceName": "TechCrunch AI",
                "sourceDomain": "techcrunch.com",
            },
            "beats": [
                {
                    "id": "beat_1",
                    "module": "kinetic_headline",
                    "narration": "OpenAI added new workspace controls for developers today.",
                    "data": {"headline": "OpenAI workspace controls", "subline": "Workspace controls launch for builders"},
                },
                {
                    "id": "beat_2",
                    "module": "pillar_chart",
                    "narration": "Founders building small apps face tighter competition from big labs.",
                    "data": {
                        "title": "OPENAI AT A GLANCE",
                        "steps": [
                            {"num": 1, "label": "SCOPE", "desc": "Workspace controls launch for builders", "heightPct": 42},
                            {"num": 2, "label": "IMPACT", "desc": "Smaller apps face lab overlap", "heightPct": 66},
                            {"num": 3, "label": "RESPONSE", "desc": "Teams double down on niche workflows", "heightPct": 84},
                            {"num": 4, "label": "OUTLOOK", "desc": "Support quality drives retention", "heightPct": 100},
                        ],
                    },
                },
                {
                    "id": "beat_3",
                    "module": "comparison_cards",
                    "narration": "Teams focus on niche workflows and fast customer support to stand out.",
                    "data": {
                        "comparison": {
                            "title": "OPENAI SNAPSHOT",
                            "leftLabel": "SCOPE",
                            "leftValue": "Workspace controls launch for builders",
                            "rightLabel": "STATUS",
                            "rightValue": "Smaller apps face lab overlap (187 replies)",
                        },
                        "metrics": [
                            {"label": "KEY POINT", "value": "Teams double down on niche workflows", "tone": "cyan"},
                            {"label": "SOURCE", "value": "TechCrunch AI", "tone": "yellow"},
                        ],
                    },
                },
                {
                    "id": "beat_4",
                    "module": "terminal_diff",
                    "narration": "Developers want clearer API pricing before committing big budgets with 187 replies.",
                    "data": {
                        "windowTitle": "openai.txt — TechCrunch AI",
                        "lines": [
                            {"kind": "cmd", "text": "$ inspect techcrunch.com --topic openai"},
                            {"kind": "del", "text": "- 187 replies"},
                            {"kind": "add", "text": "+ response: Teams double down on niche workflows"},
                            {"kind": "info", "text": "# scope: Workspace controls launch for builders"},
                        ],
                    },
                },
                {
                    "id": "beat_5",
                    "module": "closing_split",
                    "narration": "Would you double down on a niche workflow, or pivot your product today?",
                    "data": {
                        "question": "Niche workflow or pivot?",
                        "sideALabel": "NICHE FOCUS",
                        "sideASub": "Keep deep users",
                        "sideBLabel": "PIVOT",
                        "sideBSub": "Build new layer",
                    },
                },
            ],
        }

        generate_scene_plan.sanitize_storyboard_metadata(sb)
        generate_scene_plan.deduplicate_storyboard_cards(sb)

        self.assertTrue(sb.get("cardDedupRewrites"), "Expected colliding cards to be rewritten")
        rewritten_tags = {r["card"] for r in sb["cardDedupRewrites"]}
        self.assertIn("comp_left", rewritten_tags)
        self.assertIn("comp_right", rewritten_tags)
        self.assertIn("metric_KEY POINT", rewritten_tags)
        self.assertIn("terminal", rewritten_tags)
        self.assertIn("beat1.subline", rewritten_tags)

        # Ensure rewritten card values stay short and punchy (<= 6 words)
        comp = sb["beats"][2]["data"]["comparison"]
        self.assertLessEqual(len(comp["leftValue"].split()), 6)
        self.assertLessEqual(len(comp["rightValue"].split()), 6)
        metric0 = sb["beats"][2]["data"]["metrics"][0]
        self.assertLessEqual(len(metric0["value"].split()), 6)
        term_lines = [ln["text"] for ln in sb["beats"][3]["data"]["lines"] if not ln["text"].startswith("$ inspect ")]
        self.assertEqual(len(term_lines), 3)
        for tl in term_lines:
            self.assertNotIn("187 replies", tl.lower())
            self.assertIsNone(editor_chief.RAW_COUNT_RE.search(tl), tl)

        # Editor-in-Chief must report zero no_repetition and zero clean_metadata hard fails
        det = editor_chief.deterministic_grade(sb, {"lead": sb["lead"]}, editor_chief.DEFAULT_PLAYBOOK)
        self.assertFalse(any("no_repetition" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertFalse(any("clean_metadata" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertGreaterEqual(det["scores"]["noRepetition"], 9.2, det)
        self.assertGreaterEqual(det["scores"]["cleanMetadata"], 9.2, det)
        align = editor_chief.check_audio_script_alignment(sb)
        self.assertEqual(align["duplicatedCards"], [], align)

    def test_build_storyboard_with_all_card_modules_and_replies_has_zero_rep_or_metadata_fails(self) -> None:
        raw_html = (
            "<html><body><article>"
            "<p>OpenAI published new enterprise workspace guides today for small startup teams building production assistants. "
            "Engineers described how clear approval gates prevent accidental credential leaks across shared workspaces.</p>"
            "<p>Founders noted that niche vertical integrations remain harder for big labs to copy than basic chat wrappers. "
            "Teams investing in domain evaluations and direct customer migrations reported stronger renewal rates across accounts.</p>"
            "<p>Independent developers asked for predictable billing caps before moving core pipelines onto hosted agent endpoints. "
            "Smaller rivals responded by bundling local fallback models alongside faster deployment templates for lean engineering crews.</p>"
            "<p>This announcement drew 187 replies and 338 comments on twitter.com while builders compared trade-offs carefully.</p>"
            "<p>Meanwhile operations teams documented rollback checklists, audit logs, monitoring alerts, and staged canary rollouts "
            "so updates never interrupt active customer workflows during peak business hours or weekend support rotations. "
            "Additional interviews covered procurement reviews, security questionnaires, vendor lock-in concerns, data residency rules, "
            "and practical onboarding timelines required by mid-sized healthcare, finance, logistics, and manufacturing organizations "
            "testing automated software assistants across internal support desks and daily developer documentation systems. "
            "Executives stressed that measurable time savings, transparent failure handling, and reliable human escalation paths "
            "matter far more than flashy demo clips when deciding whether to keep paying for new automation software over the next year.</p>"
            "</article></body></html>"
        )
        extracted = fetch_news.extract_article_body(raw_html, url="https://techcrunch.com/2026/12/28/workspace-controls/")
        news = {
            "generatedAt": "2026-12-28T22:00:00Z",
            "lead": {
                "headline": "OpenAI adds workspace controls (187 replies)",
                "summary": extracted["summary"],
                "articleBody": extracted["articleBody"],
                "articleWordCount": extracted["wordCount"],
                "summarySentences": extracted["summarySentences"],
                "commentsText": "Founders highlighted predictable billing caps across 187 replies on twitter.com.",
                "sourceName": "TechCrunch AI",
                "sourceDomain": "techcrunch.com",
                "url": "https://techcrunch.com/2026/12/28/workspace-controls/",
                "points": 310,
                "comments": 187,
                "stars": 0,
            },
        }
        with tempfile.TemporaryDirectory() as td:
            sb = generate_scene_plan.build_storyboard(news, state_path=str(Path(td) / "last.json"), persist_state=False)

        self.assertIn("cardDedupRule", sb)
        self.assertIn("187 replies", sb["cardDedupRule"])
        self.assertIsNone(editor_chief.RAW_COUNT_RE.search(sb["fullScript"]), sb["fullScript"])
        self.assertNotIn("187 replies", json.dumps(sb["beats"]).lower())

        # Force-inject all 5 visual card modules together and re-run post-processor
        facts = generate_scene_plan.extract_facts(news["lead"])
        story = generate_scene_plan.build_eli10_story(facts, sb["theme"], sb["hookStyle"])
        used = set()
        sb["beats"] = [
            sb["beats"][0],
            {"module": "pillar_chart", "narration": story["b2"], "data": generate_scene_plan.build_module_payload("pillar_chart", story, facts, sb["theme"], story["b2"], "comment_bait_split", used)},
            {"module": "workflow_diagram", "narration": story["b3"], "data": generate_scene_plan.build_module_payload("workflow_diagram", story, facts, sb["theme"], story["b3"], "comment_bait_split", used)},
            {"module": "timeline_scrubber", "narration": story["b4"], "data": generate_scene_plan.build_module_payload("timeline_scrubber", story, facts, sb["theme"], story["b4"], "comment_bait_split", used)},
            {"module": "comparison_cards", "narration": "Founders weigh pricing stability against speed.", "data": generate_scene_plan.build_module_payload("comparison_cards", story, facts, sb["theme"], story["b4"], "comment_bait_split", used)},
            {"module": "terminal_diff", "narration": "Teams test local fallback templates now.", "data": generate_scene_plan.build_module_payload("terminal_diff", story, facts, sb["theme"], story["b4"], "comment_bait_split", used)},
            sb["beats"][-1],
        ]
        generate_scene_plan.sanitize_storyboard_metadata(sb)
        generate_scene_plan.deduplicate_storyboard_cards(sb, facts)
        det = editor_chief.deterministic_grade(sb, news, editor_chief.DEFAULT_PLAYBOOK)
        self.assertFalse(any("no_repetition" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertFalse(any("clean_metadata" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertFalse(any("context_depth" in hf for hf in det["hardFails"]), det["hardFails"])
        self.assertEqual(editor_chief.check_audio_script_alignment(sb)["duplicatedCards"], [])


class TestSentenceCompletenessAndConsumerImpact(unittest.TestCase):
    def test_ensure_complete_sentence_never_truncates_mid_thought(self) -> None:
        # Known broken fragments from run 52566162852 must be flagged and repaired (never kept).
        self.assertTrue(generate_scene_plan._is_incomplete_sentence("Sony updated its terms under a separate."))
        self.assertTrue(generate_scene_plan._is_incomplete_sentence("Previous rules covered developing and optimizing."))
        self.assertTrue(generate_scene_plan._is_incomplete_sentence("Free, Pro."))
        self.assertTrue(generate_scene_plan._is_fragment_label("UNTIL NOW NONE"))

        # Complete long sentence (26 words) stays intact or splits at a complete clause, NEVER at word 20.
        long_sent = (
            "Sony expanded its global privacy policy to allow machine learning on voice chats, "
            "gameplay clips, and error screenshots, and players cannot opt out if they keep using the console."
        )
        res = generate_scene_plan.ensure_complete_sentence(long_sent, max_words=20)
        self.assertTrue(res.endswith((".", "?", "!")), res)
        self.assertFalse(generate_scene_plan._is_incomplete_sentence(res), res)
        self.assertNotIn("under a separate", res.lower())

        # Broken source fragments fall back cleanly to a complete sentence.
        fixed = generate_scene_plan.ensure_complete_sentence(
            "Previous rules covered developing and optimizing.",
            fallback="Sony now reserves rights to train AI on user gameplay data.",
        )
        self.assertEqual(fixed, "Sony now reserves rights to train AI on user gameplay data.")
        self.assertFalse(generate_scene_plan._is_incomplete_sentence(fixed))

        # crisp_label never emits 'UNTIL NOW NONE'
        self.assertNotEqual(
            generate_scene_plan.crisp_label("until now none", 2, 4, fallback="User data stakes").upper(),
            "UNTIL NOW NONE",
        )

    def test_consumer_impact_beats_corporate_bureaucracy_and_passes_editor_det(self) -> None:
        sony_news = {
            "generatedAt": "2026-12-29T16:45:00Z",
            "lead": {
                "headline": "PlayStation updates privacy policy to cover AI training with no opt-out",
                "summary": (
                    "Sony posted revised web page version 4.2 of its regional privacy notice in Kazakhstan effective January 15. "
                    "Section 3.1 updates the localized page numbering and legal entity name across regional appendices. "
                    "Sony expanded its terms to cover AI training and machine learning using personal data such as voice chats, gameplay recordings, and error screenshots. "
                    "Players have no opt-out switch, meaning anyone who keeps using a PS5 automatically accepts the new terms. "
                    "Previously, policies focused on fixing bugs and improving games rather than general AI model training. "
                    "Privacy advocates urged Sony to add clear opt-out controls before expanding console data collection further."
                ),
                "articleWordCount": 320,
                "commentsText": "Console owners said voice chats and gameplay clips should never enter AI training without an explicit opt-out switch.",
                "sourceName": "The Verge",
                "sourceDomain": "theverge.com",
                "url": "https://theverge.com/2026/12/29/playstation-privacy-ai/",
            },
        }
        with tempfile.TemporaryDirectory() as td:
            sb = generate_scene_plan.build_storyboard(sony_news, state_path=str(Path(td) / "last.json"), persist_state=False)

        self.assertIn("consumerImpactRule", sb)
        self.assertIn("voice chats", sb["consumerImpactRule"].lower())
        self.assertIn("PlayStation", sb["tools"])
        full_low = sb["fullScript"].lower()
        # Consumer impact prioritized over Kazakhstan version bureaucracy
        self.assertNotIn("web page version", full_low, sb["fullScript"])
        self.assertNotIn("version 4.2", full_low, sb["fullScript"])
        self.assertTrue(
            any(tok in full_low for tok in ("voice chat", "gameplay", "opt-out", "opt out", "ai training")),
            sb["fullScript"],
        )
        # Every single spoken beat ends on a complete sentence
        for b in sb["beats"]:
            narr = b["narration"]
            self.assertTrue(narr.endswith((".", "?", "!")), narr)
            self.assertFalse(generate_scene_plan._is_incomplete_sentence(narr), narr)
            self.assertNotIn("under a separate", narr.lower())
            self.assertNotIn("covered developing and optimizing", narr.lower())
        self.assertEqual(sb["fullScript"], " ".join(b["narration"] for b in sb["beats"]))

        # Inject broken fragments and confirm post-generation guard repairs them & clears UNTIL NOW NONE
        sb["beats"][1]["narration"] = "Sony updated terms under a separate."
        sb["beats"][2]["narration"] = "Previous rules covered developing and optimizing."
        sb["beats"][1]["subFrames"][0]["statValue"] = "UNTIL NOW NONE"
        generate_scene_plan.ensure_complete_storyboard_sentences(sb)
        for b in sb["beats"]:
            self.assertFalse(generate_scene_plan._is_incomplete_sentence(b["narration"]), b["narration"])
        self.assertNotIn("UNTIL NOW NONE", json.dumps(sb["beats"]).upper())
        self.assertEqual(sb["fullScript"], " ".join(b["narration"] for b in sb["beats"]))

        det = editor_chief.deterministic_grade(sb, sony_news, editor_chief.DEFAULT_PLAYBOOK)
        self.assertEqual(det["hardFails"], [], det)
        self.assertGreaterEqual(det["overallScore"], 9.2, det)


    def test_extract_article_body_preserves_complete_summary_sentences(self) -> None:
        paras = [
            f"<p>Engineers reviewed update {i} covering voice chats, gameplay recordings, error screenshots, and opt-out controls for console owners worldwide.</p>"
            for i in range(1, 22)
        ]
        html = f"<html><body><article>{''.join(paras)}</article></body></html>"
        out = fetch_news.extract_article_body(html, url="https://theverge.com/2026/12/29/privacy/")
        self.assertTrue(out["summary"], out)
        self.assertTrue(out["summary"].endswith("."), out["summary"][-40:])
        self.assertLessEqual(len(out["summary"]), 1600)


if __name__ == "__main__":
    unittest.main()
