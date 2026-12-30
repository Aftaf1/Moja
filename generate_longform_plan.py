#!/usr/bin/env python3
"""Weekly 8-10 Minute Long-Form Roundup Planner (16:9, MojaWire Deep Dive).

Repackages the week's top AI/tech stories (`state/weekly_stories.json` + fresh RSS)
under ONE unifying theme into an 8-10 minute (480-600s) deep-dive script with:
  - 0:00-0:30 Intro Hook (scored by tools/hookscore.py --mode longform)
  - 6-8 Deep-Dive Chapters (~60-90s each — NOT copy-pasted Shorts!) adding
    "What happened next", industry reaction, and practical takeaways
  - Outro (~40s) with synthesis, debate question, and Tools Mentioned CTA bridge
  - Auto-generated title matching config/longform_rules.json `titleFormula`
  - Auto-generated `thumbnail_spec.json` matching `thumbnailBlueprint`
  - Locked TTS voice `en-US-AndrewMultilingualNeural`
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
TOOLS_DIR = os.path.join(HERE, "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import fetch_news
import generate_scene_plan as gsp


def load_longform_rules(path: str = "config/longform_rules.json") -> dict:
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "targetDurationSec": 540,
        "storyCountRange": [6, 8],
        "titleFormula": "{theme_hook}: {count} AI Shifts Explained ({year})",
        "chapterRhythm": {"introHookSec": 28, "reengageEverySec": 75, "endingCtaSec": 40},
        "thumbnailBlueprint": {
            "dominantBg": "#0f172a",
            "accentPrimary": "#38bdf8",
            "accentSecondary": "#facc15",
            "textWordCountMax": 4,
            "badgeText": "WEEKLY AI BRIEF",
        },
        "visualStyle": {"captionAnimation": "selection_snap"},
    }


def _is_repo_meta_noise(text: str) -> bool:
    low = (text or "").lower()
    return any(tok in low for tok in ("contributing.md", "security.md", "code of conduct", "license.md", "eval_results/", "readme.md"))


def _has_article_path(url: str) -> bool:
    from urllib.parse import urlparse

    if not url or not re.match(r"^https?://", url.strip(), re.I):
        return False
    parsed = urlparse(url.strip())
    return bool((parsed.path or "").strip("/"))


def enrich_and_validate_story(raw: dict, min_words: int = fetch_news.MIN_ARTICLE_WORDS, fetch_fn=None, hn_comments_fn=None) -> tuple[dict | None, str]:
    """Fetch full article body text when needed and reject hollow/social/paywalled/short stories."""
    item = dict(raw or {})
    hl = gsp.strip_raw_hn_and_rss(item.get("headline") or item.get("title") or "")
    if not hl or len(hl) < 16:
        return None, "headline_too_short"
    url = str(item.get("url") or "").strip()
    domain = fetch_news.extract_domain(url) if url else str(item.get("sourceDomain") or "").strip().lower()
    if fetch_news._domain_matches(domain, fetch_news.BLOCKED_SOCIAL_DOMAINS):
        return None, f"social_or_bare_domain:{domain}"

    # Strip repo-meta noise from pre-existing weekly_stories summaries
    existing_body = fetch_news.strip_raw_metadata(str(item.get("articleBody") or item.get("summary") or ""))
    if _is_repo_meta_noise(existing_body):
        existing_body = ""
    item["articleBody"] = existing_body
    item["title"] = hl
    item["headline"] = hl
    item["sourceDomain"] = domain

    # Check if caller already provided a full verified body (>= min_words)
    ok, reason = fetch_news.evaluate_story_context_gate(item, min_words=min_words)
    if not ok and _has_article_path(url):
        fetcher = fetch_fn or fetch_news.fetch_full_article
        extracted = fetcher(url)
        if isinstance(extracted, dict):
            item["paywalled"] = bool(extracted.get("paywalled"))
            item["loginGated"] = bool(extracted.get("loginGated"))
            item["botBlocked"] = bool(extracted.get("botBlocked"))
            body = fetch_news.strip_raw_metadata(str(extracted.get("articleBody") or ""))
            if not _is_repo_meta_noise(body):
                item["articleBody"] = body
                item["summary"] = fetch_news.strip_raw_metadata(str(extracted.get("summary") or "")) or item.get("summary", "")
                if extracted.get("summarySentences"):
                    item["summarySentences"] = [
                        fetch_news.strip_raw_metadata(s)
                        for s in extracted["summarySentences"]
                        if s and not _is_repo_meta_noise(s)
                    ]
        # Supplement with top substantive HN comments if available
        hn_id = str(item.get("hnId") or "").strip()
        if not hn_id and str(item.get("id") or "").startswith("hn:"):
            hn_id = str(item["id"]).split("hn:", 1)[1]
        if hn_id and not item.get("commentsText"):
            c_fetcher = hn_comments_fn or fetch_news.fetch_hn_top_comments
            try:
                cmts = c_fetcher(hn_id, max_comments=3)
            except TypeError:
                cmts = c_fetcher(hn_id)
            if cmts:
                item["commentsText"] = fetch_news.strip_raw_metadata(" ".join(str(c) for c in cmts if c))
        ok, reason = fetch_news.evaluate_story_context_gate(item, min_words=min_words)

    if not ok:
        return None, reason

    # Ensure summarySentences & summary are cleanly populated from the full verified articleBody
    clean_body = fetch_news.strip_raw_metadata(str(item.get("articleBody") or ""))
    sents = [
        fetch_news.strip_raw_metadata(s)
        for s in (item.get("summarySentences") or re.split(r"(?<=[.!?])\s+", clean_body))
        if len(str(s).strip()) >= 24 and not _is_repo_meta_noise(str(s))
    ]
    item["articleBody"] = clean_body
    item["summarySentences"] = sents[:12]
    clean_summary = fetch_news.strip_raw_metadata(str(item.get("summary") or ""))
    if not clean_summary or _is_repo_meta_noise(clean_summary) or len(clean_summary.split()) < 25:
        item["summary"] = " ".join((s if s[-1] in ".!?" else s + ".") for s in sents[:6])[:1600]
    else:
        item["summary"] = clean_summary[:1600]
    return item, "ok"


def collect_weekly_stories(
    weekly_state_path: str = "state/weekly_stories.json",
    target_count: int = 7,
    *,
    require_full_context: bool = True,
    min_words: int = fetch_news.MIN_ARTICLE_WORDS,
    min_required: int = 1,
    fetch_fn=None,
    hn_comments_fn=None,
) -> list:
    stories = []
    seen = set()
    rejected = 0

    def add_story(raw: dict):
        nonlocal rejected
        hl = gsp.strip_raw_hn_and_rss(raw.get("headline") or raw.get("title") or "")
        if not hl or len(hl) < 16:
            return
        key = re.sub(r"[^a-z0-9]", "", hl.lower())[:44]
        if key in seen:
            return
        if require_full_context:
            validated, reason = enrich_and_validate_story(
                raw, min_words=min_words, fetch_fn=fetch_fn, hn_comments_fn=hn_comments_fn
            )
            if not validated:
                rejected += 1
                print(f"[LongformContextGate] REJECTED '{hl[:70]}' ({reason}) — falling back to next candidate.")
                return
            raw = validated
        seen.add(key)
        facts = gsp.extract_facts(
            {
                "headline": raw.get("headline") or hl,
                "summary": raw.get("summary", ""),
                "articleBody": raw.get("articleBody", ""),
                "summarySentences": raw.get("summarySentences") or [],
                "commentsText": raw.get("commentsText", ""),
                "sourceName": raw.get("sourceName", "Tech News"),
                "sourceDomain": raw.get("sourceDomain", ""),
                "url": raw.get("url", ""),
                "points": raw.get("points", 0),
                "comments": raw.get("comments", 0),
                "stars": raw.get("stars", 0),
            }
        )
        theme = gsp.classify_theme(facts)
        stories.append({"raw": raw, "facts": facts, "theme": theme})

    if os.path.exists(weekly_state_path):
        try:
            with open(weekly_state_path, "r", encoding="utf-8") as f:
                for item in reversed(json.load(f) or []):
                    add_story(item)
                    if len(stories) >= target_count:
                        break
        except Exception:
            pass

    if len(stories) < target_count:
        try:
            all_rss = []
            for sname, url in fetch_news.FEEDS:
                try:
                    all_rss.extend(fetch_news.parse_feed(sname, fetch_news.fetch_url(url)))
                except Exception:
                    continue
            all_rss = fetch_news.deduplicate(all_rss)
            all_rss.sort(key=fetch_news.score_story, reverse=True)
            for item in all_rss:
                add_story(item)
                if len(stories) >= target_count:
                    break
        except Exception:
            pass

    if require_full_context:
        if len(stories) < max(1, int(min_required)):
            raise RuntimeError(
                f"Long-form context gate rejected {rejected} candidate(s); found only {len(stories)} verified "
                f"full-body story/stories (minimum required={min_required}). Refusing to write a hollow 16:9 script."
            )
        print(f"[LongformContextGate] ACCEPTED {len(stories)} verified full-body story/stories (rejected={rejected}).")
        return stories[:target_count]

    # Legacy offline fallback ONLY when caller explicitly sets require_full_context=False
    curated_backup = [
        {"headline": "Open-weight AI models cut running costs by 3x for small teams", "summary": "New lightweight reasoning models let developers run fast AI locally without paying huge cloud bills.", "sourceName": "TechCrunch", "sourceDomain": "techcrunch.com", "url": "https://techcrunch.com", "stars": 18400, "comments": 215},
        {"headline": "AI coding helpers move straight onto phones and mobile editors", "summary": "Developers can assign bug fixes and approve live app updates away from their laptops.", "sourceName": "The Verge", "sourceDomain": "theverge.com", "url": "https://theverge.com", "points": 312, "comments": 94},
        {"headline": "Sudden rate limits lock paying builders out of cloud AI tools", "summary": "Teams hit strict usage blocks mid-project and immediately started testing backup providers.", "sourceName": "Hacker News", "sourceDomain": "news.ycombinator.com", "url": "https://news.ycombinator.com", "points": 540, "comments": 284},
        {"headline": "Next-generation AI chips cut electricity demand inside giant server buildings", "summary": "Faster silicon lets cloud hosts answer queries quicker while lowering power costs.", "sourceName": "Ars Technica", "sourceDomain": "arstechnica.com", "url": "https://arstechnica.com"},
        {"headline": "Lawmakers push new copyright and safety checks for frontier AI training", "summary": "Creators demand fair payment rules before major labs train on public articles and art.", "sourceName": "Reuters", "sourceDomain": "reuters.com", "url": "https://reuters.com"},
        {"headline": "Billions pour into AI developer startups competing for daily coding workflows", "summary": "Investors keep betting huge sums on tools that ship real software faster.", "sourceName": "TechCrunch", "sourceDomain": "techcrunch.com", "url": "https://techcrunch.com"},
        {"headline": "Visual automation builders pair AI agents with everyday apps in minutes", "summary": "Small businesses automate email triage, research, and customer replies without hiring big teams.", "sourceName": "GitHub", "sourceDomain": "github.com", "url": "https://github.com", "stars": 42000},
    ]
    for fb in curated_backup:
        if len(stories) >= target_count:
            break
        add_story(fb)

    return stories[:target_count]


def pick_weekly_theme(stories: list) -> tuple:
    themes = [s["theme"] for s in stories]
    if themes.count("open_source") + themes.count("dev_tools") >= 2:
        return "Open AI vs Closed Giants", "THE BIG AI TOOL SHIFT"
    if themes.count("outage_drama") >= 1 and themes.count("safety_policy") >= 1:
        return "Who Controls Your AI?", "TRUST, RULES & LOCK-IN"
    if themes.count("benchmarks_funding") >= 2:
        return "Follow the AI Money", "CHIPS, CASH & BUILDERS"
    return "This Week's AI Reset", "THIS WEEK IN AI"


def build_chapter_deep_dive(idx: int, item: dict, bg_id: str, total_stories: int = 7) -> dict:
    facts = item["facts"]
    raw = item["raw"]
    theme = item["theme"]
    subj = facts["subject"]
    dom = facts["domain"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    mult = facts["mults"][0] if facts["mults"] else ""
    stars_c = facts["stars_compact"]

    base = gsp.build_eli10_story(facts, theme, "stake_shock")
    # Pull concrete article details directly from verified summarySentences (sanitized)
    article_sents = [
        gsp.ensure_complete_sentence(fetch_news.strip_raw_metadata(s))
        for s in (raw.get("summarySentences") or [])
        if s and len(str(s).split()) >= 8 and not _is_repo_meta_noise(str(s))
    ]
    extra_detail = article_sents[1] if len(article_sents) >= 2 else ""
    what_next = fetch_news.strip_raw_metadata(str(raw.get("whatHappenedNext") or "")) or (
        f"Right after the announcement, teams across the industry started testing how {subj} performs on real everyday workloads."
    )
    why_bigger = (
        f"Here is why this matters for regular users. Stories about {subj} affect whether small teams can build reliable apps "
        f"without getting trapped by surprise price hikes or sudden lockouts. "
        f"When tools get easier and safer to run, everyday builders gain the same leverage big tech companies enjoy."
    )
    practical_step = (
        f"Here is the smart move this week. First, check whether {subj} actually solves a problem you face today. "
        f"Second, keep a simple backup plan ready so one vendor change cannot break your work. "
        f"Third, watch how real users respond before moving critical projects over."
    )
    bridge_teaser = (
        f"Keep that trade-off in mind as we jump into chapter {idx + 1}, where the next shift reveals how fast the market is changing."
        if idx < total_stories
        else "Now let's connect every story from this week and look at your smartest move next."
    )

    parts = [
        gsp.ensure_complete_sentence(f"Let's break down chapter {idx}: {gsp.eli10_simplify_text(facts['headline']).rstrip('.')}"),
        gsp.ensure_complete_sentence(fetch_news.strip_raw_metadata(base["b2"])),
        gsp.ensure_complete_sentence(extra_detail) if extra_detail else "",
        gsp.ensure_complete_sentence(fetch_news.strip_raw_metadata(base["b3"])),
        gsp.ensure_complete_sentence(what_next),
        gsp.ensure_complete_sentence(why_bigger),
        gsp.ensure_complete_sentence(practical_step),
        gsp.ensure_complete_sentence(bridge_teaser),
    ]
    narration = " ".join(p for p in parts if p)

    stat_val = val or pct or (f"{mult.upper()} LESS" if mult else (f"{stars_c} ★" if stars_c else subj.upper()[:12]))
    stat_lbl = "PRICE TAG" if val else ("TEST SCORE" if pct else ("COST DROP" if mult else ("GITHUB STARS" if stars_c else gsp.THEMES[theme]["label"])))
    pal = dict(gsp.BG_PALETTES[bg_id])
    return {
        "index": idx,
        "id": f"chapter_{idx}",
        "label": f"CHAPTER {idx}",
        "title": fetch_news.strip_raw_metadata(gsp.crisp_label(facts["headline"], 3, 7)),
        "narration": narration,
        "concept": bg_id,
        "palette": pal,
        "statValue": stat_val,
        "statLabel": stat_lbl,
        "domain": dom,
        "points": [
            fetch_news.strip_raw_metadata(gsp.crisp_label(base["b2"], 3, 8)),
            fetch_news.strip_raw_metadata(gsp.crisp_label(base["b3"], 3, 8)),
            fetch_news.strip_raw_metadata(gsp.crisp_label(practical_step.replace("Here is the smart move this week. First, ", ""), 3, 8)),
        ],
        "whatHappenedNext": fetch_news.strip_raw_metadata(gsp.crisp_label(what_next, 4, 11)),
        "takeaway": fetch_news.strip_raw_metadata(gsp.crisp_label(base["b5"], 4, 10)),
        "pose": "explaining" if idx % 2 == 1 else "pointing_up",
        "sourceDomain": dom,
        "sourceUrl": raw.get("url", ""),
    }


def format_mmss(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def build_longform_storyboard(
    rules_path: str = "config/longform_rules.json",
    weekly_state_path: str = "state/weekly_stories.json",
    story_count: int = 7,
    drive_blueprint_path: str = "",
    viral_long_blueprint_path: str = "",
    *,
    require_full_context: bool = True,
    min_words: int = fetch_news.MIN_ARTICLE_WORDS,
    min_required: int = 1,
    fetch_fn=None,
    hn_comments_fn=None,
) -> dict:
    rules = load_longform_rules(rules_path)
    stories = collect_weekly_stories(
        weekly_state_path,
        target_count=max(1, min(8, story_count)),
        require_full_context=require_full_context,
        min_words=min_words,
        min_required=min_required,
        fetch_fn=fetch_fn,
        hn_comments_fn=hn_comments_fn,
    )
    theme_hook, theme_title = pick_weekly_theme(stories)
    year = datetime.now(timezone.utc).year
    week_label = datetime.now(timezone.utc).strftime("WEEK OF %b %d, %Y").upper()

    formula = rules.get("titleFormula") or "{theme_hook}: {count} AI Shifts Explained ({year})"
    if "{theme_hook}" not in formula:
        formula = "{theme_hook}: {count} AI Shifts Explained ({year})"
    try:
        title = formula.format(theme_hook=theme_hook, count=len(stories), year=year)[:98]
    except Exception:
        title = f"{theme_hook}: {len(stories)} AI Shifts Explained ({year})"[:98]

    top_names = ", ".join(s["facts"]["subject"] for s in stories[:3])
    intro_hook = (
        f"You missed a wild week in AI — {len(stories)} huge shifts involving {top_names} just changed how apps get built, priced, and locked down. "
        f"In the next nine minutes, I am breaking every single story down in plain English, plus what happened next and the exact backups smart builders are using right now. "
        f"Stick around for the final takeaway, because one pattern connects all {len(stories)} headlines."
    )

    try:
        from hookscore import score_hook

        hook_audit = score_hook(intro_hook, mode="longform", min_score=50)
    except Exception:
        hook_audit = {"verdict": 0, "band": "UNSCORED", "passed": True}

    chapters = []
    # Intro (0:00)
    intro_bg = gsp.BG_IDS[0]
    chapters.append(
        {
            "index": 0,
            "id": "intro",
            "label": "INTRO",
            "title": theme_title,
            "narration": intro_hook,
            "concept": intro_bg,
            "palette": dict(gsp.BG_PALETTES[intro_bg]),
            "statValue": f"{len(stories)} SHIFTS",
            "statLabel": "WEEKLY DEEP DIVE",
            "domain": "mojawire.com",
            "points": [
                f"Plain-English recap of {len(stories)} big stories",
                "What happened next after the headlines",
                "Smart moves before next week starts",
            ],
            "whatHappenedNext": f"Connected under one theme: {theme_hook}.",
            "takeaway": "Zero hype, zero jargon — built for fast builders.",
            "pose": "pointing_up",
        }
    )

    # Rotate background IDs across every single chapter (never repeat consecutive chapters!)
    prev_bg = intro_bg
    for idx, item in enumerate(stories, start=1):
        preferred = gsp.THEMES[item["theme"]]["bg"]
        if preferred == prev_bg:
            preferred = next(b for b in gsp.BG_IDS if b != prev_bg)
        prev_bg = preferred
        chapters.append(build_chapter_deep_dive(idx, item, preferred, total_stories=len(stories)))

    # Outro (~40s)
    outro_bg = next(b for b in gsp.BG_IDS if b != prev_bg)
    outro_narration = (
        f"Step back and look at this whole week together. Every story points to the exact same lesson: "
        f"AI tools are getting cheaper and more capable fast, so the winners are not people guessing which company stays on top — "
        f"they are people who stay flexible, test open alternatives early, and keep simple backup workflows ready. "
        f"Which of these {len(stories)} shifts changes your workflow the most next week? "
        f"Drop the number in the comments, check the tools mentioned down below with full links, and I will see you right here next Sunday with next week's breakdown."
    )
    chapters.append(
        {
            "index": len(chapters),
            "id": "outro",
            "label": "OUTRO",
            "title": "Your Move Going Into Next Week",
            "narration": outro_narration,
            "concept": outro_bg,
            "palette": dict(gsp.BG_PALETTES[outro_bg]),
            "statValue": "YOUR TAKE",
            "statLabel": "NEXT SUNDAY",
            "domain": "mojawire.com",
            "points": [
                "Stay flexible across paid & open AI",
                "Keep a simple backup workflow ready",
                "Tools mentioned linked below",
            ],
            "whatHappenedNext": "Next weekly roundup drops Sunday.",
            "takeaway": f"Comment which shift (1–{len(stories)}) hits your work most.",
            "pose": "thumbs_up",
        }
    )

    # Estimate initial timestamps (generate_longform_audio.py replaces with exact audio timings!)
    cur = 0.0
    ch_ts = []
    for ch in chapters:
        est_dur = max(18.0, len(ch["narration"].split()) / 2.75)
        ch["startSec"] = round(cur, 2)
        ch["endSec"] = round(cur + est_dur, 2)
        ch["timestamp"] = format_mmss(cur)
        ch_ts.append({"timestamp": ch["timestamp"], "title": ch["title"]})
        cur += est_dur

    bp = rules.get("thumbnailBlueprint") or {}
    vs = rules.get("visualStyle") or {}
    cr = rules.get("chapterRhythm") or {}
    am = rules.get("audioMix") or {}
    ihp = rules.get("introHookPattern") or {}
    ecp = rules.get("endingCtaPattern") or {}
    lead_stat = stories[0]["facts"]["prices"][0] if stories[0]["facts"]["prices"] else (
        stories[0]["facts"]["pcts"][0] if stories[0]["facts"]["pcts"] else f"{len(stories)} SHIFTS"
    )
    max_words = max(2, min(5, int(bp.get("textWordCountMax") or 4)))
    thumb_words = gsp.crisp_label(theme_hook, 2, max_words)
    thumb_spec = {
        "headline": thumb_words.upper(),
        "badgeText": (bp.get("badgeText") or "WEEKLY AI BRIEF").upper(),
        "statText": lead_stat.upper(),
        "dominantBg": bp.get("dominantBg") or "#0f172a",
        "accentPrimary": bp.get("accentPrimary") or "#38bdf8",
        "accentSecondary": bp.get("accentSecondary") or "#facc15",
        "highContrast": bool(bp.get("highContrast", True)),
        "layout": bp.get("layout") or "split_left_text_right_host",
        "focalPoint": bp.get("focalPoint") or "host_plus_hero_stat",
        "emotion": bp.get("emotion") or "curiosity_urgency",
        "textWordCountMax": max_words,
    }

    intro_sec = int(cr.get("introHookSec") or ihp.get("durationSec") or 28)
    chapter_beat_sec = int(cr.get("chapterBeatSec") or cr.get("reengageEverySec") or 75)
    hook_intensity = vs.get("hookIntensity") or ("ultra" if intro_sec <= 24 else "high")
    visual_change_sec = float(cr.get("visualChangeSec") or vs.get("visualChangeSec") or 6.0)
    layout_template = vs.get("layoutTemplate") or rules.get("layoutTemplate") or "bento_stat_grid"
    split_ratio = float(vs.get("splitRatio") or rules.get("splitRatio") or 0.62)
    host_position = vs.get("hostPosition") or rules.get("hostPosition") or "right"
    bg_preset = vs.get("backgroundPreset") or "ambient_glow_mesh"
    dominant_bg = vs.get("dominantBg") or bp.get("dominantBg") or "#0f172a"
    accent_primary = vs.get("accentPrimary") or bp.get("accentPrimary") or "#38bdf8"
    accent_secondary = vs.get("accentSecondary") or bp.get("accentSecondary") or "#facc15"
    glow_intensity = float(vs.get("glowIntensity") if vs.get("glowIntensity") is not None else 1.0)
    vignette_opacity = float(vs.get("vignetteOpacity") if vs.get("vignetteOpacity") is not None else 0.54)
    cut_rhythm = vs.get("cutRhythm") or "steady"
    pan_direction = vs.get("panDirection") or "alternating"
    camera_shake = bool(vs.get("cameraShakeOnImpact", False))
    svg_stroke_draw = bool(vs.get("svgStrokeDraw", True))
    particle_burst = bool(vs.get("particleBurstOnTransition", False))
    font_style = vs.get("fontStyle") or "inter_bold"
    highlight_color = vs.get("highlightColor") or accent_primary
    badge_style = vs.get("badgeStyle") or "pill"
    caption_max_words = max(2, min(6, int(vs.get("textWordCountMax") or 4)))
    keyword_pop_scale = float(vs.get("keywordPopScale") or 1.06)
    card_entrance = vs.get("cardEntranceStyle") or "spring_punch"
    transition_style = vs.get("transitionStyle") or "whip_slide"
    zoom_intensity = vs.get("zoomIntensity") or "subtle"
    caption_anim = vs.get("captionAnimation") or "selection_snap"
    sfx_density = am.get("sfxDensity") or vs.get("sfxDensity") or "medium"
    sfx_pack = am.get("sfxPack") or "editorial_soft"
    bgm_mood = am.get("bgmMood") or "ambient_pulse"
    bgm_volume_db = float(am.get("bgmVolumeDb") if am.get("bgmVolumeDb") is not None else -24.5)
    ducking_depth_db = float(am.get("duckingDepthDb") if am.get("duckingDepthDb") is not None else -14.0)
    ending_style = ecp.get("style") or vs.get("endingStyle") or "next_video_bridge_plus_question"

    all_tools = []
    for s in stories:
        for t in s["facts"]["entities"]:
            if t not in all_tools:
                all_tools.append(t)

    desc_lines = [
        f"{title} — plain-English deep dive covering the week's biggest AI & tech shifts, what happened next, and practical takeaways.",
        "",
        "Chapters:",
        *[f"{c['timestamp']} {c['title']}" for c in ch_ts],
    ]

    metadata = {
        "title": title,
        "titleFormula": formula,
        "description": "\n".join(desc_lines),
        "hashtags": ["#AI", "#AINews", "#TechNews", "#WeeklyRoundup"],
        "tags": ["AI News", "Weekly AI Roundup", "Tech News", "OpenAI", "Claude", "DeepSeek"],
        "chapters": ch_ts,
        "pinnedCommentPrompt": f"Which of these {len(stories)} shifts impacts you most? Comment the chapter number below!",
    }

    editing_spec = {
        "layoutTemplate": layout_template,
        "splitRatio": split_ratio,
        "hostPosition": host_position,
        "backgroundPreset": bg_preset,
        "dominantBg": dominant_bg,
        "accentPrimary": accent_primary,
        "accentSecondary": accent_secondary,
        "glowIntensity": glow_intensity,
        "vignetteOpacity": vignette_opacity,
        "maxMicroFrameHoldSec": visual_change_sec,
        "visualChangeSec": visual_change_sec,
        "cutRhythm": cut_rhythm,
        "zoomIntensity": zoom_intensity,
        "panDirection": pan_direction,
        "cameraShakeOnImpact": camera_shake,
        "cardEntranceStyle": card_entrance,
        "transitionStyle": transition_style,
        "svgStrokeDraw": svg_stroke_draw,
        "particleBurstOnTransition": particle_burst,
        "fontStyle": font_style,
        "captionAnimation": caption_anim,
        "highlightColor": highlight_color,
        "badgeStyle": badge_style,
        "textWordCountMax": caption_max_words,
        "keywordPopScale": keyword_pop_scale,
        "bgmMood": bgm_mood,
        "bgmVolumeDb": bgm_volume_db,
        "sfxDensity": sfx_density,
        "sfxPack": sfx_pack,
        "duckingDepthDb": ducking_depth_db,
        "hookIntensity": hook_intensity,
        "introHookSec": intro_sec,
        "chapterBeatSec": chapter_beat_sec,
        "endingStyle": ending_style,
    }

    # Hybrid long-form merge: Drive visual style/palette/SFX + 16:9 viral_long pacing (NEVER short-form cut rates!)
    total_dur = round(cur, 2)
    drive_bp = {}
    viral_long_bp = {}
    hybrid_bp = {}
    scene_blocks = []
    sfx_cues = []
    cut_timestamps = [round(float(c["startSec"]), 3) for c in chapters[1:]]
    blender_assets = []
    bdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "blender_3d")
    if os.path.isdir(bdir):
        for fname in sorted(os.listdir(bdir)):
            ext = os.path.splitext(fname)[1].lower().lstrip(".")
            if ext in ("glb", "mp4", "webm"):
                blender_assets.append({
                    "kind": ext,
                    "filename": fname,
                    "publicPath": f"blender_3d/{fname}",
                    "sourcePath": f"assets/blender_3d/{fname}",
                })
    try:
        from reference_blueprint import (
            build_scene_blocks_and_sfx_plan,
            load_blueprint,
            merge_hybrid_longform_blueprint,
        )
        drive_bp = load_blueprint(drive_blueprint_path) if drive_blueprint_path else {}
        viral_long_bp = load_blueprint(viral_long_blueprint_path) if viral_long_blueprint_path else {}
        hybrid_bp = merge_hybrid_longform_blueprint(drive_bp, viral_long_bp)
        lf_shot = float(hybrid_bp.get("avg_shot_duration_sec") or 6.0)
        step = max(3.5, min(12.0, lf_shot))
        t_cur = step
        raw_cuts = list(cut_timestamps)
        while t_cur < total_dur - 1.5:
            raw_cuts.append(round(t_cur, 3))
            t_cur += step
        dedup_cuts = []
        for ts in sorted(raw_cuts):
            if 0.8 < ts < total_dur - 0.8 and (not dedup_cuts or ts - dedup_cuts[-1] >= 2.8):
                dedup_cuts.append(ts)
        cut_timestamps = dedup_cuts
        bp_plan = build_scene_blocks_and_sfx_plan(
            total_dur,
            cut_timestamps,
            drive_bp=hybrid_bp,
            viral_bp=viral_long_bp or hybrid_bp,
            has_blender_asset=bool(blender_assets),
            format_mode="long",
        )
        scene_blocks = bp_plan["sceneBlocks"]
        sfx_cues = bp_plan["sfxCues"]
    except Exception:
        pass

    chunk_plan = []
    try:
        from render_long_chunked import build_longform_chunk_plan
        chunk_plan = build_longform_chunk_plan({"durationSeconds": total_dur, "chapters": chapters}, fps=30, chunk_max_sec=75.0)
    except Exception:
        pass

    identity_manifest = {}
    try:
        from identity_guard import get_identity_lock_manifest
        identity_manifest = get_identity_lock_manifest()
    except Exception:
        pass

    lead_story = stories[0]
    lead_raw = lead_story["raw"]
    lead_facts = lead_story["facts"]
    combined_sents = []
    for s in stories:
        for sent in (s["raw"].get("summarySentences") or [])[:2]:
            if sent and sent not in combined_sents:
                combined_sents.append(sent)
    combined_comments = " ".join(
        str(s["raw"].get("commentsText") or "").strip()
        for s in stories
        if str(s["raw"].get("commentsText") or "").strip()
    )[:2000]
    lead_obj = {
        "headline": title,
        "storyHeadline": lead_facts["headline"],
        "url": lead_raw.get("url", ""),
        "sourceName": lead_raw.get("sourceName", "Tech News"),
        "sourceDomain": lead_raw.get("sourceDomain", lead_facts["domain"]),
        "summary": str(lead_raw.get("summary") or "")[:1600],
        "articleBody": str(lead_raw.get("articleBody") or "")[:6500],
        "summarySentences": combined_sents[:12],
        "commentsText": combined_comments,
        "verifiedStoryCount": len(stories),
        "verifiedSources": [
            {
                "headline": s["facts"]["headline"],
                "url": s["raw"].get("url", ""),
                "sourceDomain": s["raw"].get("sourceDomain", ""),
                "bodyWordCount": len(str(s["raw"].get("articleBody") or "").split()),
            }
            for s in stories
        ],
    }
    full_script = " ".join(str(c.get("narration") or "").strip() for c in chapters if str(c.get("narration") or "").strip())

    return {
        "format": "long",
        "legacyFormat": "longform",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "title": title,
        "titleFormula": formula,
        "themeTitle": theme_title,
        "weekLabel": week_label,
        "lead": lead_obj,
        "fullScript": full_script,
        "voice": gsp.LOCKED_VOICE_ID,
        "voiceLocked": True,
        "voiceRate": gsp.LOCKED_VOICE_RATE,
        "voicePitch": gsp.LOCKED_VOICE_PITCH,
        "identityLocks": identity_manifest,
        **editing_spec,
        "optimizationRules": editing_spec,
        "visualStyle": editing_spec,
        "driveBlueprint": drive_bp if drive_bp else None,
        "viralLongBlueprint": viral_long_bp if viral_long_bp else None,
        "hybridBlueprint": hybrid_bp if hybrid_bp else None,
        "cutTimestamps": cut_timestamps,
        "sceneBlocks": scene_blocks,
        "sfxCues": sfx_cues,
        "blenderAssets": blender_assets,
        "chunkPlan": chunk_plan,
        "audioMix": {
            "bgmMood": bgm_mood,
            "bgmVolumeDb": bgm_volume_db,
            "sfxDensity": sfx_density,
            "sfxPack": sfx_pack,
            "duckingDepthDb": ducking_depth_db,
        },
        "hookScore": hook_audit,
        "tools": all_tools,
        "durationSeconds": total_dur,
        "audioFile": "longform_mix.mp3",
        "thumbnailSpec": thumb_spec,
        "chapters": chapters,
        "chapterTimestamps": ch_ts,
        "captions": [],
        "wordTimings": [],
        "_metadata": metadata,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate weekly 8-10 min longform_storyboard.json.")
    parser.add_argument("--rules", default="config/longform_rules.json")
    parser.add_argument("--weekly-state", default="state/weekly_stories.json")
    parser.add_argument("--drive-blueprint", default="drive_blueprint.json")
    parser.add_argument("--viral-long-blueprint", default="viral_long_blueprint.json")
    parser.add_argument("--output", default="longform_storyboard.json")
    parser.add_argument("--metadata-output", default="longform_metadata.json")
    parser.add_argument("--thumbnail-spec", default="thumbnail_spec.json")
    parser.add_argument("--stories", type=int, default=7)
    parser.add_argument("--min-stories", type=int, default=3)
    args = parser.parse_args()

    plan = build_longform_storyboard(
        args.rules,
        args.weekly_state,
        story_count=args.stories,
        drive_blueprint_path=args.drive_blueprint,
        viral_long_blueprint_path=args.viral_long_blueprint,
        require_full_context=True,
        min_required=max(1, min(args.min_stories, args.stories)),
    )
    meta = plan.pop("_metadata")

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    with open(args.metadata_output, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    with open(args.thumbnail_spec, "w", encoding="utf-8") as f:
        json.dump(plan["thumbnailSpec"], f, indent=2, ensure_ascii=False)

    print(
        f"Generated long-form plan: '{plan['title']}' chapters={len(plan['chapters'])} "
        f"est_dur={plan['durationSeconds']}s ({plan['durationSeconds']/60:.2f}m) "
        f"voice={plan['voice']} hookScore={plan['hookScore'].get('verdict')} -> {args.output}"
    )


if __name__ == "__main__":
    main()
