#!/usr/bin/env python3
"""Editor-in-Chief Agent (`agents/editor_chief.py`) — Journalism & Comprehension Critic.

Grades every Short script BEFORE rendering on a strict 0-10 Journalism Rubric modeled
on top human tech/AI explainers (clear, conversational, plain-English, Vox/MKBHD/Verge):
  1. Context Depth        (0-10): real article body / HN comments / facts, not just headline+domain
  2. Clarity / Non-Expert (0-10): technical terms explained in plain everyday English
  3. No Repetition        (0-10): zero repeated headlines across voiceover beats or card steps
  4. Clean Metadata       (0-10): zero raw counts ("267 comments") or bare domains ("twitter.com") on cards
  5. Tone-Matched CTA     (0-10): never "TRY IT vs WAIT" on negative/security/trojan/outage stories

Uses the strongest available Gemini model (`GEMINI_API_KEY` / `GOOGLE_API_KEY`) paired
with deterministic hard-fail gates so a hollow script can NEVER slip through even if
Gemini is optimistic or unavailable. Maintains `data/editorial_playbook.json`.

Blocks rendering and publishing unless:
  - Journalism overall score >= 9.2/10 (and zero hard-fail violations), AND
  - Existing visual critic passes (`state/quality_comparison.json`, when checked).
"""

import argparse
from datetime import datetime, timezone
import difflib
import json
import os
import re
import sys

DEFAULT_PLAYBOOK_PATH = "data/editorial_playbook.json"
DEFAULT_OUT_PATH = "state/editor_chief_report.json"
DEFAULT_VISUAL_CRITIC_PATH = "state/quality_comparison.json"

MIN_JOURNALISM_FLOOR = 9.2

STRONGEST_GEMINI_MODELS = (
    "gemini-2.5-pro",
    "gemini-3.5-pro",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
)

RAW_COUNT_RE = re.compile(
    r"\b\d[\d,.]*[kKmM]?\+?\s*[-–]?\s*"
    r"(?:comments?|repl(?:y|ies)|points?|upvotes?|downvotes?|pts|"
    r"likes?|reposts?|retweets?|shares?|bookmarks?|reactions?|votes?|views?|"
    r"hearts?|fav(?:ou)?rites?|hn\s+points?|hn\s+upvotes?|hn\s+comments?|hn\s+replies)\b",
    re.IGNORECASE,
)
RAW_COUNT_LABEL_RE = re.compile(
    r"(?:#\s*)?(?:comments?|repl(?:y|ies)|points?|upvotes?|downvotes?|pts|"
    r"likes?|reposts?|retweets?|shares?|bookmarks?|reactions?|votes?|views?|"
    r"hearts?|fav(?:ou)?rites?)\s*:\s*\d[\d,.]*[kKmM]?\+?",
    re.IGNORECASE,
)
BARE_DOMAIN_RE = re.compile(
    r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|ai|dev|co|news|app|tv|me)\b",
    re.IGNORECASE,
)
EXPLAINER_CUES = (
    "meaning ",
    "which means",
    "in plain english",
    "basically",
    "think of it",
    "hides inside",
    "pretends to be",
    "disguised as",
    "secret entry",
    "secret way",
    "harmful",
    "steal",
    "malicious",
    "lets apps",
    "lets you",
    "runs on your",
    "wait time",
    "caps how",
    "free to download",
    "makes up",
    "weak spot",
    "fake message",
    "quietly in the background",
    "takes advantage of",
    "flaw that",
)

DEFAULT_PLAYBOOK = {
    "version": 1,
    "persona": "Senior tech/AI news editor modeled on clear, conversational human explainers (Vox / MKBHD / The Verge Shorts).",
    "minJournalismScore": 9.2,
    "requireVisualCriticPass": True,
    "rubricWeights": {
        "contextDepth": 0.25,
        "clarityForNonExperts": 0.20,
        "noRepetition": 0.20,
        "cleanMetadata": 0.15,
        "toneMatchedCta": 0.20,
    },
    "plainEnglishGlossary": {
        "trojan": "hidden harmful software disguised as a normal app",
        "malware": "harmful software meant to break in or steal data",
        "backdoor": "secret hidden entry that skips normal security checks",
        "zero-day": "brand-new security flaw with no fix ready yet",
        "exploit": "trick that takes advantage of a software flaw",
        "vulnerability": "weak spot in software that attackers can abuse",
        "rate limit": "cap that blocks you after too many requests",
        "open-weight": "free to download and run yourself",
        "inference": "running the AI to get an answer",
        "api": "connection that lets one app talk to another",
        "sdk": "ready-made toolkit for building apps",
        "cli": "text-command tool instead of buttons",
        "llm": "large AI text model",
        "latency": "wait time before an app responds",
        "benchmark": "standardized speed or accuracy test",
        "hallucination": "AI making up a wrong answer confidently",
    },
    "toneCtaRules": {
        "security_negative": {
            "triggers": [
                "trojan", "malware", "hack", "hacked", "breach", "exploit", "backdoor",
                "vulnerability", "zero-day", "phishing", "scam", "outage", "crashed",
                "went down", "offline", "locked out", "banned", "suspended", "lawsuit",
                "sued", "leak", "leaked", "security flaw",
            ],
            "forbiddenCtaPhrases": [
                "try it", "try now", "buy it", "buy at", "would you try",
                "get ahead early", "download now", "check it out", "worth buying",
            ],
        }
    },
    "learnedLessons": [],
}

RUBRIC_KEYS = ("contextDepth", "clarityForNonExperts", "noRepetition", "cleanMetadata", "toneMatchedCta")
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "as", "is", "are", "was", "were", "be", "this", "that",
    "it", "its", "over", "about", "after", "before", "in", "short", "just",
}


def _load_json(path: str, default):
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _save_json(path: str, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")


def load_playbook(path: str = DEFAULT_PLAYBOOK_PATH) -> dict:
    pb = _load_json(path, {})
    if not isinstance(pb, dict) or not pb.get("rubricWeights"):
        pb = json.loads(json.dumps(DEFAULT_PLAYBOOK))
    pb["minJournalismScore"] = max(MIN_JOURNALISM_FLOOR, float(pb.get("minJournalismScore", MIN_JOURNALISM_FLOOR)))
    return pb


def update_playbook_lessons(path: str, playbook: dict, new_issues: list) -> dict:
    """Persist new recurring editorial lessons without ever weakening minJournalismScore."""
    pb = dict(playbook)
    pb["minJournalismScore"] = max(MIN_JOURNALISM_FLOOR, float(pb.get("minJournalismScore", MIN_JOURNALISM_FLOOR)))
    lessons = list(pb.get("learnedLessons") or [])
    for issue in new_issues[:3]:
        txt = str(issue).strip()
        if txt and txt not in lessons:
            lessons.append(txt)
    pb["learnedLessons"] = lessons[-20:]
    pb["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _save_json(path, pb)
    return pb


def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())).strip()


def _content_tokens(s: str) -> set:
    return {t for t in _norm_text(s).split() if len(t) > 2 and t not in STOPWORDS}


def _pair_similarity(a: str, b: str) -> float:
    na, nb = _norm_text(a), _norm_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    ta, tb = _content_tokens(a), _content_tokens(b)
    if ta and tb:
        jac = len(ta & tb) / float(len(ta | tb))
        contain = len(ta & tb) / float(min(len(ta), len(tb)))
        return max(ratio, jac, 0.9 * contain if min(len(ta), len(tb)) >= 4 else 0.0)
    return ratio


def _call_strongest_gemini(prompt: str) -> tuple:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key:
        return {}, "", "no_api_key"
    try:
        from google import genai
    except ImportError as exc:
        return {}, "", f"import_error:{exc}"

    override = (os.environ.get("EDITOR_CHIEF_MODEL") or "").strip()
    candidates = ([override] if override else []) + [m for m in STRONGEST_GEMINI_MODELS if m != override]
    client = genai.Client(api_key=api_key)
    last_err = ""
    for model_name in candidates:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt)
            raw = (getattr(resp, "text", "") or "").strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```[A-Za-z0-9_-]*\n?", "", raw)
                raw = re.sub(r"\n?```\s*$", "", raw)
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj, model_name, ""
        except Exception as exc:
            last_err = f"{model_name}:{type(exc).__name__}:{exc}"
            continue
    return {}, "", last_err[:300]


def _extract_card_texts(storyboard: dict) -> list:
    """Collect visible breakdown card step text (excluding dedicated attribution chips labeled SOURCE)."""
    texts = []
    for beat in storyboard.get("beats") or []:
        mod = beat.get("module") or ""
        data = beat.get("data") or {}
        if mod == "workflow_diagram":
            for n in data.get("nodes") or []:
                texts.append((f"workflow#{n.get('num')}", f"{n.get('label', '')} {n.get('sub', '')}".strip()))
        elif mod == "timeline_scrubber":
            for ev in data.get("events") or []:
                lbl = str(ev.get("label") or "").strip()
                desc = str(ev.get("desc") or "").strip()
                if lbl.upper() != "SOURCE":
                    texts.append((f"timeline#{ev.get('tag')}", f"{lbl}: {desc}".strip(": ")))
        elif mod == "pillar_chart":
            for st in data.get("steps") or []:
                lbl = str(st.get("label") or "").strip()
                desc = str(st.get("desc") or "").strip()
                if lbl.upper() != "SOURCE":
                    texts.append((f"pillar#{st.get('num')}", f"{lbl}: {desc}".strip(": ")))
        elif mod == "comparison_cards":
            comp = data.get("comparison") or {}
            for side in ("left", "right"):
                lbl = str(comp.get(f"{side}Label") or "").strip()
                val = str(comp.get(f"{side}Value") or "").strip()
                if lbl.upper() != "SOURCE":
                    texts.append((f"comp_{side}", f"{lbl}: {val}".strip(": ")))
            for m in data.get("metrics") or []:
                lbl = str(m.get("label") or "").strip()
                val = str(m.get("value") or "").strip()
                if lbl.upper() != "SOURCE":
                    texts.append((f"metric_{lbl}", f"{lbl}: {val}".strip(": ")))
        elif mod == "terminal_diff":
            for ln in data.get("lines") or []:
                txt = str(ln.get("text") or "").strip()
                if txt and not txt.startswith("$ inspect "):
                    texts.append(("terminal", txt))
        elif mod == "closing_split":
            texts.append(("cta_sideA", f"{data.get('sideALabel', '')} {data.get('sideASub', '')}".strip()))
            texts.append(("cta_sideB", f"{data.get('sideBLabel', '')} {data.get('sideBSub', '')}".strip()))
    # Also support simplified storyboard payloads carrying top-level `steps` or `cards`
    for idx, st in enumerate(storyboard.get("steps") or []):
        if isinstance(st, dict):
            lbl = str(st.get("label") or "").strip()
            desc = str(st.get("desc") or "").strip()
            if lbl.upper() != "SOURCE":
                texts.append((f"step#{idx+1}", f"{lbl}: {desc}".strip(": ")))
        elif isinstance(st, str):
            texts.append((f"step#{idx+1}", st))
    return [(tag, t) for tag, t in texts if t]


def _classify_story_tone(blob: str, playbook: dict) -> str:
    low = (blob or "").lower()
    sec_triggers = ((playbook.get("toneCtaRules") or {}).get("security_negative") or {}).get("triggers") or []
    if any(re.search(rf"\b{re.escape(t.lower())}\b", low) for t in sec_triggers):
        return "security_negative"
    if any(k in low for k in ("valuation", "raised", "raises", "funding", "series ", "ipo")):
        return "funding_business"
    if any(k in low for k in ("lawsuit", "regulation", "policy", "ethics", "debate", "copyright")):
        return "debate_policy"
    return "positive_launch"


def _get_script_segments(storyboard: dict) -> list:
    """Return spoken beats for Shorts or chapters for Long-Form storyboards."""
    beats = storyboard.get("beats") or []
    if beats:
        return beats
    return storyboard.get("chapters") or []


def _probe_media_audio(video_path: str) -> dict | None:
    """Run ffprobe on a rendered video/audio file to measure real audio duration."""
    if not video_path or not os.path.exists(video_path):
        return None
    import shutil
    import subprocess

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        out = subprocess.check_output(
            [
                ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                "-of", "json", video_path,
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=20,
        )
        data = json.loads(out or "{}")
        streams = data.get("streams") or []
        has_audio = any(s.get("codec_type") == "audio" for s in streams if isinstance(s, dict))
        dur = float((data.get("format") or {}).get("duration") or 0.0)
        return {"videoPresent": True, "hasAudio": has_audio, "durationSec": round(dur, 2), "source": os.path.basename(video_path)}
    except Exception:
        return None


def deterministic_grade(storyboard: dict, news: dict, playbook: dict) -> dict:
    """Deterministic 0-10 journalism rubric & hard-fail gates (always enforced)."""
    lead = (news or {}).get("lead") or storyboard.get("lead") or {}
    headline = str(lead.get("headline") or "").strip()
    raw_summary = str(lead.get("summary") or lead.get("articleBody") or "").strip()
    comments_text = str(lead.get("commentsText") or lead.get("hnComments") or "").strip()
    sents = [s for s in (lead.get("summarySentences") or []) if isinstance(s, str) and len(s.strip()) >= 18]
    if not sents and raw_summary:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_summary) if len(s.strip()) >= 18]

    is_long = str(storyboard.get("format") or "").strip().lower() in ("long", "longform", "long_form")
    beats = _get_script_segments(storyboard)
    beat_narrations = [str(b.get("narration") or "").strip() for b in beats if str(b.get("narration") or "").strip()]
    full_script = str(storyboard.get("fullScript") or " ".join(beat_narrations)).strip()
    card_texts = _extract_card_texts(storyboard)

    issues = []
    hard_fails = []

    # 1. CONTEXT DEPTH (0-10)
    hl_tokens = _content_tokens(headline)
    ctx_blob = " ".join([raw_summary, comments_text] + sents)
    # Strip raw comment counts & URLs/domains before measuring real context depth
    ctx_clean = re.sub(r"https?://\S+", " ", ctx_blob)
    ctx_clean = RAW_COUNT_LABEL_RE.sub(" ", ctx_clean)
    ctx_clean = RAW_COUNT_RE.sub(" ", ctx_clean)
    ctx_clean = BARE_DOMAIN_RE.sub(" ", ctx_clean)
    ctx_tokens = _content_tokens(ctx_clean)
    novel_ctx_tokens = ctx_tokens - hl_tokens
    summary_mirrors_hl = _pair_similarity(headline, raw_summary) >= 0.78 if (headline and raw_summary) else True

    if (not raw_summary and not comments_text) or summary_mirrors_hl or len(novel_ctx_tokens) < 8:
        context_score = 2.0
        hard_fails.append("context_depth: hollow source — writer only had headline/comments/domain without real article body or thread context.")
        issues.append("Fetch full article text or substantive HN comment excerpts before scripting.")
    elif len(novel_ctx_tokens) < 18 or len(sents) < 2:
        context_score = 6.2
        issues.append(f"Context is thin ({len(novel_ctx_tokens)} new content words beyond headline, {len(sents)} sentence(s)).")
    elif len(novel_ctx_tokens) < 30:
        context_score = 8.4
    else:
        context_score = 9.5

    # 2. CLARITY FOR NON-EXPERTS (0-10)
    glossary = playbook.get("plainEnglishGlossary") or {}
    low_script = full_script.lower()
    unexplained_jargon = []
    for term in glossary:
        if re.search(rf"\b{re.escape(term.lower())}\b", low_script):
            # Look for glossary keywords or plain-English explainer cues in the script
            gloss_words = [w for w in _content_tokens(glossary[term]) if len(w) >= 4]
            explained = any(cue in low_script for cue in EXPLAINER_CUES) or sum(1 for w in gloss_words if w in low_script) >= 2
            if not explained:
                unexplained_jargon.append(term)
    script_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full_script) if s.strip()]
    avg_sw = (sum(len(s.split()) for s in script_sents) / len(script_sents)) if script_sents else 0.0
    clarity_score = 9.6
    if unexplained_jargon:
        clarity_score -= min(5.0, 2.6 * len(unexplained_jargon))
        issues.append(f"Unexplained technical jargon for non-coders: {', '.join(unexplained_jargon)}.")
        if len(unexplained_jargon) >= 1 and any(t in ("trojan", "malware", "backdoor", "zero-day", "exploit") for t in unexplained_jargon):
            clarity_score = min(clarity_score, 4.5)
    if avg_sw > (22 if is_long else 18):
        clarity_score -= 1.8
        issues.append(f"Sentences too dense for spoken delivery (avg {avg_sw:.1f} words/sentence).")
    if len(full_script.split()) < 35:
        clarity_score -= 2.0
        issues.append("Script is too sparse to explain what happened clearly.")
    clarity_score = max(0.0, min(10.0, round(clarity_score, 1)))

    # 3. NO REPETITION (0-10)
    rep_hits = []
    for i in range(len(beat_narrations)):
        for j in range(i + 1, len(beat_narrations)):
            sim = _pair_similarity(beat_narrations[i], beat_narrations[j])
            if sim >= 0.70:
                rep_hits.append(f"Beat {i+1} repeats Beat {j+1} (sim={sim:.2f})")
    if headline:
        hl_echo_beats = sum(1 for bn in beat_narrations if _pair_similarity(headline, bn) >= 0.76)
        if hl_echo_beats >= 2:
            rep_hits.append(f"Headline echoed verbatim across {hl_echo_beats} beats")
    if "in short," in low_script:
        rep_hits.append("Filler echo phrase 'In short,' repeats the headline")
    # Check duplicate breakdown card steps
    step_only = [(t, txt) for t, txt in card_texts if not t.startswith("cta_")]
    for i in range(len(step_only)):
        for j in range(i + 1, len(step_only)):
            sim = _pair_similarity(step_only[i][1], step_only[j][1])
            if sim >= 0.85 and len(_norm_text(step_only[i][1])) >= 10:
                rep_hits.append(f"Card {step_only[i][0]} duplicates {step_only[j][0]}")
    if rep_hits:
        repetition_score = max(1.0, round(9.6 - 2.8 * len(rep_hits), 1))
        hard_fails.append(f"no_repetition: {'; '.join(rep_hits[:3])}")
        issues.append("Eliminate repeated headlines across beats and breakdown cards.")
    else:
        repetition_score = 9.5

    # 4. CLEAN METADATA (0-10)
    meta_violations = []
    for tag, txt in card_texts:
        m_cnt = RAW_COUNT_RE.search(txt) or RAW_COUNT_LABEL_RE.search(txt)
        m_dom = BARE_DOMAIN_RE.search(txt)
        if m_cnt:
            meta_violations.append(f"{tag} contains raw count '{m_cnt.group(0)}'")
        if m_dom:
            meta_violations.append(f"{tag} contains bare domain '{m_dom.group(0)}'")
    # Also flag bare domain / comment-count filler inside voiceover beats (beats 1-4)
    for idx, bn in enumerate(beat_narrations):
        m_cnt = RAW_COUNT_RE.search(bn) or RAW_COUNT_LABEL_RE.search(bn)
        m_dom = BARE_DOMAIN_RE.search(bn)
        if m_cnt:
            meta_violations.append(f"beat{idx+1} voiceover cites raw count '{m_cnt.group(0)}'")
        if m_dom:
            meta_violations.append(f"beat{idx+1} voiceover cites bare domain '{m_dom.group(0)}'")

    if meta_violations:
        clean_score = max(1.0, round(4.0 - 1.0 * len(meta_violations), 1))
        hard_fails.append(f"clean_metadata: {'; '.join(meta_violations[:4])}")
        issues.append("Strip raw counts ('267 comments', '187 replies') and bare domains ('twitter.com') from cards and narration.")
    else:
        clean_score = 9.6

    # 5. TONE-MATCHED CTA (0-10)
    tone = _classify_story_tone(f"{headline} {raw_summary} {full_script}", playbook)
    cta_beat = beat_narrations[-1] if beat_narrations else ""
    cta_data = (beats[-1].get("data") or {}) if beats else {}
    cta_blob = " ".join([
        cta_beat,
        str(cta_data.get("question") or ""),
        str(cta_data.get("sideALabel") or ""),
        str(cta_data.get("sideASub") or ""),
        str(cta_data.get("sideBLabel") or ""),
        str(cta_data.get("sideBSub") or ""),
    ]).lower()

    cta_score = 9.5
    if tone == "security_negative":
        forbidden = ((playbook.get("toneCtaRules") or {}).get("security_negative") or {}).get("forbiddenCtaPhrases") or []
        bad_hits = [p for p in forbidden if p.lower() in cta_blob]
        if bad_hits:
            cta_score = 1.5
            hard_fails.append(f"tone_matched_cta: negative/security story uses inappropriate CTA ({', '.join(bad_hits)})")
            issues.append("Replace hype 'TRY IT vs WAIT' CTA with a security-appropriate question (e.g., 'KEEP vs UNINSTALL' or 'TRUST vs SWITCH').")
    elif not cta_beat.strip():
        cta_score = 5.0
        issues.append("Missing closing CTA question.")

    scores = {
        "contextDepth": round(context_score, 1),
        "clarityForNonExperts": round(clarity_score, 1),
        "noRepetition": round(repetition_score, 1),
        "cleanMetadata": round(clean_score, 1),
        "toneMatchedCta": round(cta_score, 1),
    }
    weights = playbook.get("rubricWeights") or DEFAULT_PLAYBOOK["rubricWeights"]
    overall = sum(scores[k] * float(weights.get(k, 0.2)) for k in RUBRIC_KEYS)
    if hard_fails:
        overall = min(overall, 6.4)
    return {
        "scores": scores,
        "overallScore": round(overall, 2),
        "tone": tone,
        "hardFails": hard_fails,
        "issues": issues,
        "diagnostics": {
            "novelContextWords": len(novel_ctx_tokens),
            "summaryMirrorsHeadline": summary_mirrors_hl,
            "unexplainedJargon": unexplained_jargon,
            "avgSentenceWords": round(avg_sw, 1),
            "cardStepsChecked": len(card_texts),
        },
    }


def check_audio_script_alignment(storyboard: dict, audio_probe: dict = None) -> dict:
    """Verify rendered voiceover/captions match the approved script without truncation or duplicated card text."""
    beats = _get_script_segments(storyboard)
    beat_narrations = [str(b.get("narration") or "").strip() for b in beats if str(b.get("narration") or "").strip()]
    approved_script = str(storyboard.get("fullScript") or " ".join(beat_narrations)).strip()
    expected_tokens = _norm_text(approved_script).split()

    word_timings = storyboard.get("wordTimings") or []
    captions = storyboard.get("captions") or []
    hard_fails = []
    issues = []

    def _coverage_and_tail(actual_text: str) -> tuple[float, bool]:
        actual_tokens = _norm_text(actual_text).split()
        if not expected_tokens:
            return 1.0, True
        if not actual_tokens:
            return 0.0, False
        matcher = difflib.SequenceMatcher(None, expected_tokens, actual_tokens)
        matched = sum(block.size for block in matcher.get_matching_blocks())
        cov = matched / float(len(expected_tokens))
        tail_expected = expected_tokens[-min(3, len(expected_tokens)):]
        tail_window = actual_tokens[-max(6, len(tail_expected) + 3):]
        tail_ok = all(t in tail_window for t in tail_expected)
        return round(cov, 3), tail_ok

    wt_cov = None
    wt_tail_ok = None
    if word_timings:
        wt_text = " ".join(str(w.get("word") or w.get("text") or "").strip() for w in word_timings if isinstance(w, dict))
        wt_cov, wt_tail_ok = _coverage_and_tail(wt_text)
        if wt_cov < 0.90 or not wt_tail_ok:
            hard_fails.append(
                f"audio_script_alignment: wordTimings truncated or drifted (coverage={wt_cov:.2f}, tail_ok={wt_tail_ok})."
            )
            issues.append("Re-run TTS sync so wordTimings cover the entire approved script through the closing line.")

    cap_cov = None
    cap_tail_ok = None
    if captions:
        cap_text = " ".join(str(c.get("text") or "").strip() for c in captions if isinstance(c, dict))
        cap_cov, cap_tail_ok = _coverage_and_tail(cap_text)
        if cap_cov < 0.90 or not cap_tail_ok:
            hard_fails.append(
                f"audio_script_alignment: captions truncated or mismatched (coverage={cap_cov:.2f}, tail_ok={cap_tail_ok})."
            )
            issues.append("Verify rendered captions include the full approved script without cutting off the ending.")

    audio_dur = None
    last_word_end = None
    probe = audio_probe if isinstance(audio_probe, dict) else {}
    if probe.get("videoPresent") and probe.get("hasAudio"):
        try:
            audio_dur = float(probe.get("durationSec") or 0.0)
        except (TypeError, ValueError):
            audio_dur = 0.0
        if len(expected_tokens) >= 40 and audio_dur < max(6.0, len(expected_tokens) * 0.20):
            hard_fails.append(
                f"audio_script_alignment: audio too short ({audio_dur:.1f}s for {len(expected_tokens)} words — possible truncation)."
            )
            issues.append("Audio duration is shorter than expected for script length; check TTS cutoff.")
        if word_timings and isinstance(word_timings[-1], dict):
            try:
                last_word_end = float(word_timings[-1].get("end") or word_timings[-1].get("endSec") or 0.0)
                if last_word_end > 0 and audio_dur + 1.5 < last_word_end:
                    hard_fails.append(
                        f"audio_script_alignment: audio ended early ({audio_dur:.1f}s < last word {last_word_end:.1f}s)."
                    )
                    issues.append("Rendered audio cuts off before the final spoken word timestamp.")
            except (TypeError, ValueError):
                pass

    # Check duplicated non-trivial card copy across distinct beats
    dup_cards = []
    seen_cards = []
    for bi, beat in enumerate(beats):
        data = beat.get("data") or {}
        mod = beat.get("module") or ""
        card_entries = []
        if mod == "workflow_diagram":
            for n in data.get("nodes") or []:
                card_entries.append((f"beat{bi+1}.node#{n.get('num')}", str(n.get("sub") or "")))
        elif mod == "timeline_scrubber":
            for ev in data.get("events") or []:
                if str(ev.get("label") or "").upper() != "SOURCE":
                    card_entries.append((f"beat{bi+1}.event#{ev.get('tag')}", str(ev.get("desc") or "")))
        elif mod == "pillar_chart":
            for st in data.get("steps") or []:
                if str(st.get("label") or "").upper() != "SOURCE":
                    card_entries.append((f"beat{bi+1}.pillar#{st.get('num')}", str(st.get("desc") or "")))
        elif mod == "quote_debate":
            card_entries.append((f"beat{bi+1}.quote", str(data.get("quote") or "")))
        elif mod == "kinetic_headline":
            card_entries.append((f"beat{bi+1}.subline", str(data.get("subline") or "")))
        for tag, raw in card_entries:
            norm = _norm_text(raw)
            if len(norm) < 18 or len(norm.split()) < 4:
                continue
            for prev_bi, prev_tag, prev_norm in seen_cards:
                if prev_bi == bi:
                    continue
                sim = difflib.SequenceMatcher(None, norm, prev_norm).ratio()
                if sim >= 0.88:
                    dup_cards.append(f"{prev_tag} ~ {tag} (sim={sim:.2f})")
            seen_cards.append((bi, tag, norm))

    if dup_cards:
        hard_fails.append(f"duplicated_card_text: {'; '.join(dup_cards[:3])}")
        issues.append("Replace duplicated card copy across beats with distinct facts or concise labels.")

    return {
        "passed": len(hard_fails) == 0,
        "expectedWords": len(expected_tokens),
        "wordTimingsCoverage": wt_cov,
        "wordTimingsTailOk": wt_tail_ok,
        "captionsCoverage": cap_cov,
        "captionsTailOk": cap_tail_ok,
        "audioDurationSec": round(audio_dur, 2) if audio_dur is not None else None,
        "lastWordEndSec": round(last_word_end, 2) if last_word_end is not None else None,
        "duplicatedCards": dup_cards[:6],
        "hardFails": hard_fails,
        "issues": issues,
    }


def evaluate_script(
    storyboard: dict,
    news: dict = None,
    playbook_path: str = DEFAULT_PLAYBOOK_PATH,
    visual_critic_path: str = DEFAULT_VISUAL_CRITIC_PATH,
    require_visual_critic: bool = True,
    update_playbook: bool = False,
    audio_probe: dict = None,
    video_path: str = "",
) -> dict:
    playbook = load_playbook(playbook_path)
    min_score = max(MIN_JOURNALISM_FLOOR, float(playbook.get("minJournalismScore", MIN_JOURNALISM_FLOOR)))
    det = deterministic_grade(storyboard, news or {}, playbook)

    is_long = str(storyboard.get("format") or "").strip().lower() in ("long", "longform", "long_form")
    vc = _load_json(visual_critic_path, {}) if (visual_critic_path and os.path.exists(visual_critic_path)) else {}
    live_probe = _probe_media_audio(video_path) if video_path else None
    sb_probe = storyboard.get("audioProbe") if isinstance(storyboard.get("audioProbe"), dict) else None
    vc_probe = ((vc.get("ourDetails") or {}).get("audioProbe") if isinstance(vc, dict) else None)
    # Never let a 9:16 Short's audioProbe (~35s) override a 16:9 Long-Form render (~508s)!
    if isinstance(audio_probe, dict):
        effective_probe = audio_probe
    elif isinstance(live_probe, dict):
        effective_probe = live_probe
    elif isinstance(sb_probe, dict):
        effective_probe = sb_probe
    elif not is_long:
        effective_probe = vc_probe
    else:
        effective_probe = None
    alignment = check_audio_script_alignment(storyboard, audio_probe=effective_probe)
    for hf in alignment["hardFails"]:
        if hf not in det["hardFails"]:
            det["hardFails"].append(hf)
    for iss in alignment["issues"]:
        if iss not in det["issues"]:
            det["issues"].append(iss)

    # Locked Identity Anchors check (Presenter2D unaltered/unobscured + OriginalTTSVoice intact)
    identity_check = {"passed": True, "violations": []}
    try:
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in sys.path:
            sys.path.insert(0, _root)
        from identity_guard import check_identity_locks

        vc_details = (vc.get("ourDetails") or {}) if isinstance(vc, dict) else {}
        vf = {
            "characterAltered": bool(vc_details.get("characterAltered")),
            "characterObscured": bool(vc_details.get("characterObscured")),
            "characterCropped": bool(vc_details.get("characterCropped")),
            "voiceAltered": bool(vc_details.get("voiceAltered")),
        }
        identity_check = check_identity_locks(storyboard, vision_flags=vf)
        if not identity_check["passed"]:
            for viol in identity_check["violations"]:
                hf_msg = f"identity_lock_violation: {viol}"
                if hf_msg not in det["hardFails"]:
                    det["hardFails"].append(hf_msg)
            det["issues"].append("Restore locked Presenter2D character (unaltered/unobscured) and en-US-AndrewMultilingualNeural voiceover.")
    except Exception:
        pass

    # Layer strongest Gemini model critique when API key is configured
    segments_for_prompt = _get_script_segments(storyboard)
    seg_label = "Storyboard Chapters" if (is_long and not (storyboard.get("beats") or [])) else "Storyboard Beats"
    fmt_label = "Long-Form 16:9 YouTube deep dive" if is_long else "YouTube Short"
    prompt = (
        f"Role: {playbook.get('persona', '')}\n"
        f"Grade this {fmt_label} tech/AI news script on a strict 0-10 Journalism Rubric.\n"
        "Penalize harshly if context is hollow (headline+comments only), jargon is unexplained, "
        "headlines repeat across beats/cards, cards show raw counts/domains, or CTA mismatches story tone.\n"
        f"Story Lead: {json.dumps((news or {}).get('lead') or storyboard.get('lead') or {})}\n"
        f"{seg_label}: {json.dumps(segments_for_prompt)}\n"
        f"Full Script: {json.dumps(storyboard.get('fullScript') or '')}\n"
        f"Deterministic Pre-Audit: {json.dumps(det)}\n"
        f"Audio/Script Alignment: {json.dumps(alignment)}\n"
        'Return ONLY JSON: {"contextDepth": float, "clarityForNonExperts": float, "noRepetition": float, '
        '"cleanMetadata": float, "toneMatchedCta": float, "verdictNote": string, "suggestedRewrite": string, "lessons": [string]}'
    )
    g_res, model_used, g_err = _call_strongest_gemini(prompt)

    final_scores = dict(det["scores"])
    issues = list(det["issues"])
    verdict_note = ""
    suggested_rewrite = ""
    if g_res:
        for k in RUBRIC_KEYS:
            gv = g_res.get(k)
            if isinstance(gv, (int, float)):
                # Never allow Gemini to inflate a score above a deterministic hard-fail cap!
                capped = min(det["scores"][k], float(gv)) if det["scores"][k] <= 5.0 else (0.55 * float(gv) + 0.45 * det["scores"][k])
                final_scores[k] = round(max(0.0, min(10.0, capped)), 1)
        verdict_note = str(g_res.get("verdictNote") or "")
        suggested_rewrite = str(g_res.get("suggestedRewrite") or "")
        for lesson in g_res.get("lessons") or []:
            if lesson and str(lesson) not in issues:
                issues.append(str(lesson))

    weights = playbook.get("rubricWeights") or DEFAULT_PLAYBOOK["rubricWeights"]
    overall = sum(final_scores[k] * float(weights.get(k, 0.2)) for k in RUBRIC_KEYS)
    if det["hardFails"]:
        overall = min(overall, 6.4)
    overall = round(overall, 2)

    journalism_passed = (overall >= min_score) and (len(det["hardFails"]) == 0)

    # Existing visual critic check
    visual_passed = True
    visual_status = "skipped"
    if require_visual_critic:
        if vc and isinstance(vc.get("comparison"), dict):
            visual_passed = bool(vc["comparison"].get("passedTarget", False))
            visual_status = "passed" if visual_passed else "failed"
        else:
            visual_passed = False
            visual_status = "missing_report"

    publish_approved = journalism_passed and alignment["passed"] and (visual_passed if require_visual_critic else True)

    if update_playbook and issues:
        update_playbook_lessons(playbook_path, playbook, issues)

    return {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "agent": "editor_chief",
        "modelUsed": model_used or "deterministic_rubric",
        "geminiError": g_err,
        "tone": det["tone"],
        "minJournalismScore": min_score,
        "overallScore": overall,
        "rubricScores": final_scores,
        "hardFails": det["hardFails"],
        "issues": issues,
        "diagnostics": det["diagnostics"],
        "audioScriptAlignment": alignment,
        "identityLockCheck": identity_check,
        "verdictNote": verdict_note or ("Approved for human-level journalism bar." if journalism_passed else "Blocked: script fails Journalism Rubric."),
        "suggestedRewrite": suggested_rewrite,
        "journalismPassed": journalism_passed,
        "requireVisualCritic": require_visual_critic,
        "visualCriticStatus": visual_status,
        "visualCriticPassed": visual_passed,
        "publishApproved": publish_approved,
    }


def _append_summary(report: dict):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    sc = report["rubricScores"]
    align = report.get("audioScriptAlignment") or {}
    weakest_k = min(sc, key=lambda k: float(sc.get(k, 10.0))) if sc else ""
    lines = [
        "### Editor-in-Chief Journalism Critic",
        f"- **Score:** `{report['overallScore']}/10` (min `{report['minJournalismScore']}/10`) | **Model:** `{report['modelUsed']}` | **Tone:** `{report['tone']}`",
        f"- **Journalism:** `{'PASS' if report['journalismPassed'] else 'BLOCKED'}` | **Audio/Script Alignment:** `{'PASS' if align.get('passed', True) else 'BLOCKED'}` | **Visual Critic:** `{report['visualCriticStatus']}` | **Publish:** **{'APPROVED' if report['publishApproved'] else 'BLOCKED'}**",
        f"- **Rubric Breakdown:** context `{sc['contextDepth']}` | clarity `{sc['clarityForNonExperts']}` | no-rep `{sc['noRepetition']}` | metadata `{sc['cleanMetadata']}` | CTA `{sc['toneMatchedCta']}` *(weakest: `{weakest_k}={sc.get(weakest_k)}`)*",
    ]
    if report.get("verdictNote"):
        lines.append(f"- **Verdict:** {report['verdictNote'][:320]}")
    for hf in report.get("hardFails") or []:
        lines.append(f"  - HARD FAIL: {hf}")
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n")
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Editor-in-Chief Journalism & Comprehension Critic (0-10 rubric).")
    parser.add_argument("--storyboard", default="storyboard.json")
    parser.add_argument("--news", default="news_data.json")
    parser.add_argument("--playbook", default=DEFAULT_PLAYBOOK_PATH)
    parser.add_argument("--visual-critic-report", default=DEFAULT_VISUAL_CRITIC_PATH)
    parser.add_argument("--video", default="", help="Optional rendered video path for live ffprobe audio duration check.")
    parser.add_argument("--skip-visual-check", action="store_true", help="Pre-render script-only check.")
    parser.add_argument("--update-playbook", action="store_true")
    parser.add_argument("--out", default=DEFAULT_OUT_PATH)
    parser.add_argument("--fail-on-reject", action="store_true", help="Exit code 2 if script/visual gate fails.")
    args = parser.parse_args()

    sb = _load_json(args.storyboard, {})
    news = _load_json(args.news, {})
    if not sb:
        print(f"[editor_chief] ERROR: storyboard missing or empty: {args.storyboard}")
        return 2 if args.fail_on_reject else 0

    report = evaluate_script(
        storyboard=sb,
        news=news,
        playbook_path=args.playbook,
        visual_critic_path=args.visual_critic_report,
        require_visual_critic=not args.skip_visual_check,
        update_playbook=args.update_playbook,
        video_path=args.video,
    )
    _save_json(args.out, report)
    _append_summary(report)

    sc = report.get("rubricScores") or {}
    weakest_k = min(sc, key=lambda k: float(sc.get(k, 10.0))) if sc else ""
    rubric_line = (
        f"context={sc.get('contextDepth')} clarity={sc.get('clarityForNonExperts')} "
        f"noRep={sc.get('noRepetition')} metadata={sc.get('cleanMetadata')} "
        f"cta={sc.get('toneMatchedCta')} weakest={weakest_k}"
    )
    print(f"[editor_chief] rubric ({report['overallScore']}/10): {rubric_line}")

    # Track consecutive journalism rejections and alert at 5+ in a row.
    ec_state_path = os.path.join(os.path.dirname(os.path.abspath(args.out)), "editor_chief_state.json")
    ec_state = _load_json(ec_state_path, {"consecutiveRejects": 0})
    if report["journalismPassed"]:
        ec_state["consecutiveRejects"] = 0
        ec_state["lastPassedAt"] = report["generatedAt"]
    else:
        ec_state["consecutiveRejects"] = int(ec_state.get("consecutiveRejects") or 0) + 1
        ec_state["lastRejectedAt"] = report["generatedAt"]
        ec_state["lastRejectedScore"] = report["overallScore"]
        ec_state["lastRubricScores"] = sc
        ec_state["lastWeakestDimension"] = weakest_k
        if ec_state["consecutiveRejects"] >= 5:
            try:
                import sys
                repo_root = str(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                if repo_root not in sys.path:
                    sys.path.insert(0, repo_root)
                from utils.alerts import send_alert

                send_alert(
                    f"editor_chief rejected {ec_state['consecutiveRejects']} stories in a row",
                    (
                        f"Latest score={report['overallScore']}/10 ({rubric_line}; "
                        f"hardFails={', '.join(report.get('hardFails') or [])[:180] or 'none'})."
                    ),
                    level="warning",
                    context="Check RSS summary richness or editorial playbook drift.",
                )
            except Exception as exc:
                print(f"[editor_chief] WARN: optional alert hook failed ({type(exc).__name__}).")
    _save_json(ec_state_path, ec_state)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        try:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"journalism_passed={str(report['journalismPassed']).lower()}\n")
                f.write(f"publish_approved={str(report['publishApproved']).lower()}\n")
                f.write(f"journalism_score={report['overallScore']}\n")
                f.write(f"weakest_dimension={weakest_k}\n")
                f.write(f"consecutive_rejects={ec_state['consecutiveRejects']}\n")
        except Exception:
            pass

    print(json.dumps({
        "overallScore": report["overallScore"],
        "rubricScores": sc,
        "weakestDimension": weakest_k,
        "journalismPassed": report["journalismPassed"],
        "visualCriticStatus": report["visualCriticStatus"],
        "publishApproved": report["publishApproved"],
        "hardFails": report["hardFails"],
        "verdictNote": report.get("verdictNote", ""),
        "consecutiveRejects": ec_state["consecutiveRejects"],
        "modelUsed": report["modelUsed"],
    }, indent=2))

    if args.fail_on_reject and not report["publishApproved"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
