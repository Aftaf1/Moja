"""Story-driven Creative Director for Moja daily AI/tech Shorts.

Analyzes the fetched RSS article in news_data.json (headline, summary,
sentences, real numbers/prices, source, category, and detected entities/tools)
and generates a unique storyboard.json with a tight retention arc:
  - 0–3s Hook:       Punchy, story-specific curiosity question or bold claim
                     rotating across 6 distinct hook styles (no canned lines)
  - 3–18s Breakdown: Real facts, numbers, and names extracted strictly from the
                     article (zero boilerplate filler like "AI Stack" or
                     "With one quick config change...")
  - 18–24s Payoff:   Crisp one-line takeaway or viewer question tied to the story

Usage:
    python generate_scene_plan.py --input news_data.json --output storyboard.json
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import random
import re


CONCEPTS = [
    "spotlight_studio",
    "isometric_grid",
    "glossy_reflection",
    "blueprint_terminal",
    "gradient_mesh",
]

PALETTES = {
    "lime": {
        "name": "lime",
        "primary": "#a3e635",
        "soft": "rgba(163, 230, 53, 0.22)",
        "border": "rgba(190, 242, 100, 0.85)",
        "secondary": "#38bdf8",
        "secondarySoft": "rgba(56, 189, 248, 0.18)",
        "positive": "#22c55e",
        "glow": "rgba(163, 230, 53, 0.45)",
    },
    "blue": {
        "name": "blue",
        "primary": "#3b82f6",
        "soft": "rgba(59, 130, 246, 0.24)",
        "border": "rgba(96, 165, 250, 0.88)",
        "secondary": "#facc15",
        "secondarySoft": "rgba(250, 204, 21, 0.16)",
        "positive": "#22c55e",
        "glow": "rgba(59, 130, 246, 0.48)",
    },
    "emerald": {
        "name": "emerald",
        "primary": "#22c55e",
        "soft": "rgba(34, 197, 94, 0.22)",
        "border": "rgba(74, 222, 128, 0.85)",
        "secondary": "#38bdf8",
        "secondarySoft": "rgba(56, 189, 248, 0.18)",
        "positive": "#a3e635",
        "glow": "rgba(34, 197, 94, 0.46)",
    },
    "amber": {
        "name": "amber",
        "primary": "#facc15",
        "soft": "rgba(250, 204, 21, 0.20)",
        "border": "rgba(253, 224, 71, 0.85)",
        "secondary": "#3b82f6",
        "secondarySoft": "rgba(59, 130, 246, 0.20)",
        "positive": "#22c55e",
        "glow": "rgba(250, 204, 21, 0.42)",
    },
    "coral": {
        "name": "coral",
        "primary": "#fb7185",
        "soft": "rgba(251, 113, 133, 0.22)",
        "border": "rgba(253, 164, 175, 0.85)",
        "secondary": "#facc15",
        "secondarySoft": "rgba(250, 204, 21, 0.18)",
        "positive": "#22c55e",
        "glow": "rgba(251, 113, 133, 0.45)",
    },
}

CAMERA_MOVES = ["zoom_in", "iso_pan", "tilt_parallax", "pull_back"]

HOOK_STYLES = [
    "question",
    "numbers_shock",
    "bold_claim",
    "contrast",
    "curiosity_gap",
    "direct_callout",
]

ENTITY_PATTERNS = [
    "OpenAI", "Anthropic", "Claude", "ChatGPT", "GPT-5", "GPT-4", "GPT",
    "Gemini", "Google", "Meta", "Llama", "Mistral", "DeepSeek", "Nvidia",
    "Apple", "Microsoft", "Amazon", "GitHub", "Hugging Face", "Cursor",
    "Blender", "Linux", "Python", "Docker", "Chrome", "Firefox",
    "Cloudflare", "Vercel", "Ollama", "India", "Tesla", "xAI", "Grok",
    "Perplexity", "Sora", "Midjourney", "Adobe", "Figma", "Notion",
]

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
    "that", "this", "it", "its", "have", "has", "had", "will", "would",
    "could", "should", "can", "may", "just", "now", "more", "than", "into",
    "over", "about", "after", "before", "while", "when", "where", "how",
    "why", "what", "who", "your", "their", "our", "they", "them", "been",
    "during", "through", "across", "against", "under", "between",
}


def seed_for_story(headline: str, generated_at: str) -> int:
    day = (generated_at or datetime.now(timezone.utc).isoformat())[:10]
    digest = hashlib.sha256(f"{day}|{headline}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def detect_category(blob: str) -> str:
    low = blob.lower()
    if any(k in low for k in ("block", "ban", "warn", "risk", "lawsuit", "leak", "breach", "misalignment", "halt", "stop", "drop", "fell", "cut")):
        return "alert_debate"
    if any(k in low for k in ("free", "open source", "open-source", "mit license", "apache", "zero cost")):
        return "free_opensource"
    if any(k in low for k in ("github", "cli", "code", "api", "script", "dev", "sdk", "terminal", "repo", "rust", "python")):
        return "developer_tool"
    if any(k in low for k in ("$", "price", "billion", "million", "funding", "valuation", "revenue", "%", "benchmark", "faster", "overtaken", "grew")):
        return "big_numbers"
    return "ai_brief"


def extract_entities(blob: str):
    found = []
    for name in ENTITY_PATTERNS:
        if re.search(rf"\b{re.escape(name)}\b", blob, re.I):
            found.append(name)
    return found[:4]


def extract_key_phrase(headline: str, max_words: int = 5) -> str:
    words = [w.strip(".,!?:;\"'()") for w in headline.split()]
    content = [w for w in words if w.lower() not in STOPWORDS and len(w) > 2]
    if not content:
        content = words
    return " ".join(content[:max_words])


def extract_facts(lead: dict):
    """Pull genuine sentences, numbers, percentages, and prices from the story."""
    headline = lead.get("headline", "")
    summary = lead.get("summary", "")
    blob = f"{headline}. {summary}"

    sents = list(lead.get("summarySentences") or [])
    if not sents and summary:
        sents = [
            s.strip(" .;-–")
            for s in re.split(r"(?<=[.!?])\s+|;\s+", summary)
            if len(s.strip()) >= 18
        ]

    # Pull concrete quantitative hooks
    pcts = re.findall(r"\b\d{1,3}(?:\.\d+)?%", blob)
    prices = re.findall(r"\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|month|b|m|k|million|billion))?", blob, re.I)
    mults = re.findall(r"\b\d+(?:\.\d+)?x\b", blob, re.I)

    # Pair contrast percentages if article gives both growth & drop (e.g. +100% vs -15%)
    contrast_pair = None
    if len(pcts) >= 2:
        contrast_pair = (pcts[0], pcts[1])

    # Extract concise clause fragments for visual labels/pillars (no canned text!)
    clauses = []
    for s in sents:
        for part in re.split(r",\s+(?:while|but|as|and|because|which)\s+|\s+—\s+|;\s+", s):
            p = part.strip(" .;-–,")
            if len(p.split()) >= 3:
                clauses.append(p)
    # Fallback clauses from headline words if summary is terse
    if len(clauses) < 2:
        h_parts = [p.strip() for p in re.split(r"[,:;—–-]", headline) if len(p.strip().split()) >= 2]
        clauses.extend(h_parts)

    entities = extract_entities(blob)
    subject = entities[0] if entities else extract_key_phrase(headline, 2)

    return {
        "sentences": sents,
        "clauses": clauses,
        "pcts": pcts,
        "prices": [p.replace(" ", "") for p in prices],
        "mults": mults,
        "contrast_pair": contrast_pair,
        "entities": entities,
        "subject": subject,
    }


def sanitize_spoken(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[`*_#\[\]{}<>|]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def trim_dangling_words(text: str) -> str:
    dangling = {
        "with", "and", "or", "to", "for", "of", "in", "on", "at", "by", "from",
        "the", "a", "an", "as", "that", "while", "during", "through", "across",
        "against", "under", "between", "into",
    }
    words = text.strip(" ,;:-–—").split()
    while words and words[-1].lower().strip(".,;:") in dangling:
        words.pop()
    return " ".join(words).rstrip(".,;:-–—")


def compact_words(text: str, max_words: int = 16) -> str:
    words = sanitize_spoken(text).split()
    if len(words) <= max_words:
        return " ".join(words)
    return trim_dangling_words(" ".join(words[:max_words]))


def choose_palette(category: str, rng: random.Random) -> dict:
    preferred = {
        "free_opensource": ["emerald", "lime"],
        "developer_tool": ["lime", "blue"],
        "alert_debate": ["coral", "amber"],
        "big_numbers": ["amber", "emerald", "blue"],
        "ai_brief": ["blue", "lime", "coral"],
    }.get(category, list(PALETTES.keys()))
    return PALETTES[rng.choice(preferred)]


def choose_concept(category: str, seed: int) -> str:
    if category == "developer_tool" and seed % 2 == 0:
        return "blueprint_terminal"
    if category == "free_opensource" and seed % 2 == 0:
        return "glossy_reflection"
    if category == "big_numbers" and seed % 3 == 0:
        return "isometric_grid"
    return CONCEPTS[seed % len(CONCEPTS)]


def pick_beat_modules(category: str, lead: dict, facts: dict, rng: random.Random):
    has_code_angle = category == "developer_tool" or "github.com" in lead.get("url", "").lower()
    has_comparison = bool(
        facts["contrast_pair"] or facts["prices"] or re.search(r"free|overtaken|versus|vs\b", lead["headline"], re.I)
    )

    hook_pool = ["browser_window", "phone_mockup"]
    hook = rng.choice(hook_pool)

    candidates = []
    if has_comparison:
        candidates.append("comparison_cards")
    if has_code_angle:
        candidates.append("terminal_diff")
    candidates.extend(["workflow_diagram", "pillar_chart", "comparison_cards", "terminal_diff"])

    # Deduplicate while preserving story-appropriate priority
    ordered_unique = []
    for c in candidates:
        if c != hook and c not in ordered_unique:
            ordered_unique.append(c)

    mid1, mid2, closer = ordered_unique[0], ordered_unique[1], ordered_unique[2]
    return [hook, mid1, mid2, closer]


def pick_highlight_word(text: str, entities: list) -> str:
    tokens = [w.strip(".,!?:;\"'()—–") for w in text.split() if w.strip(".,!?:;\"'()—–")]
    for t in tokens:
        if any(ch.isdigit() for ch in t) or "$" in t or "%" in t:
            return t
    ent_low = {e.lower() for e in entities}
    for t in tokens:
        if t.lower() in ent_low:
            return t
    punch = {
        "free", "stopped", "block", "blocked", "beat", "overtook", "overtaken",
        "dropped", "fell", "jumped", "grew", "shock", "caught", "twist",
        "secret", "real", "why", "who", "switch", "paying", "worth", "shift",
    }
    for t in tokens:
        if t.lower() in punch:
            return t
    return max(tokens, key=len) if tokens else ""


def _short_source_name(source: str) -> str:
    low = (source or "").lower()
    if "hacker" in low:
        return "HACKER NEWS"
    if "verge" in low:
        return "THE VERGE"
    if "techcrunch" in low:
        return "TECHCRUNCH"
    return (source or "AI NEWS").upper()[:14]


def _word_cap(text: str, max_chars: int) -> str:
    """Truncate strictly at word boundaries and drop trailing stop words."""
    cleaned = trim_dangling_words(re.sub(r"\s+", " ", (text or "").strip()))
    if len(cleaned) <= max_chars:
        return cleaned
    out = []
    for w in cleaned.split():
        cand = (" ".join(out + [w])).strip()
        if len(cand) > max_chars and out:
            break
        out.append(w)
    return trim_dangling_words(" ".join(out))[:max_chars].strip()


def build_article_steps(lead: dict, facts: dict):
    """Build 4 pillar steps derived directly from real article clauses & metrics."""
    clauses = facts["clauses"]
    source = lead["sourceName"]
    src_short = _short_source_name(source)
    pcts = facts["pcts"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)

    candidates = []
    for c in clauses:
        lbl = _word_cap(" ".join(c.split()[:3]), 14).upper()
        desc = _word_cap(c, 28)
        candidates.append((lbl, desc))

    if pcts:
        candidates.append((f"{pcts[0]} SHIFT", "Primary metric reported"))
    if len(pcts) >= 2:
        candidates.append((f"{pcts[1]} CHANGE", "Comparison move reported"))
    if stars > 0:
        candidates.append((f"{lead['metrics'][0]['value']} STARS", "GitHub traction"))
    if pts > 0:
        candidates.append((f"{pts} HN PTS", f"{comments} live comments"))
    candidates.append((src_short, lead["sourceDomain"][:28]))
    candidates.append((_word_cap(facts["subject"], 14).upper(), "Key focus today"))

    # Deduplicate labels and take 4 distinct steps
    used = set()
    picked = []
    heights = [36, 58, 76, 94]
    for lbl, desc in candidates:
        key = re.sub(r"[^A-Z0-9]", "", lbl)
        if not key or key in used:
            continue
        used.add(key)
        picked.append(
            {
                "num": len(picked) + 1,
                "label": lbl,
                "desc": desc,
                "heightPct": heights[len(picked)],
            }
        )
        if len(picked) == 4:
            break

    while len(picked) < 4:
        i = len(picked)
        picked.append(
            {
                "num": i + 1,
                "label": f"FACT #{i + 1}",
                "desc": _word_cap(lead["headline"], 26),
                "heightPct": heights[i],
            }
        )
    return picked


def build_article_comparison(lead: dict, facts: dict):
    """Derive a truthful, article-specific comparison card (never generic filler)."""
    base = lead.get("comparison") or {}
    pcts = facts["pcts"]
    prices = facts["prices"]

    if facts["contrast_pair"]:
        c1, c2 = facts["contrast_pair"]
        # Match actual direction labels from clauses if present
        clauses = facts["clauses"]
        left_lbl = _word_cap(clauses[1] if len(clauses) > 1 else "OTHER", 14).upper()
        right_lbl = _word_cap(clauses[0] if clauses else "LEADER", 14).upper()
        # Decide which number belongs on right (hero green)
        v1 = float(re.sub(r"[^\d.]", "", c1) or 0)
        v2 = float(re.sub(r"[^\d.]", "", c2) or 0)
        if v1 >= v2:
            left_val, right_val = c2, c1
        else:
            left_val, right_val = c1, c2
        # Add minus sign if summary explicitly mentions "fell" / "dropped"
        if re.search(r"\b(fell|dropped|down|decline[sd]?)\b", lead.get("summary", ""), re.I):
            if not left_val.startswith("-") and left_val in (c2, c1):
                left_val = f"-{left_val}"
        return {
            "title": "THE NUMBERS SIDE BY SIDE",
            "leftLabel": left_lbl if left_lbl != right_lbl else "PREVIOUS",
            "leftValue": left_val,
            "rightLabel": right_lbl if left_lbl != right_lbl else "SURGE",
            "rightValue": f"+{right_val}" if not right_val.startswith("+") else right_val,
            "badge": f"{right_val} JUMP",
            "footnote": f"Source: {lead['sourceName']} ({lead['sourceDomain']})",
        }

    if prices and base.get("rightValue") == "FREE":
        return base

    if base:
        return base

    return {
        "title": f"{facts['subject'].upper()} SNAPSHOT",
        "leftLabel": _short_source_name(lead["sourceName"]),
        "leftValue": lead["sourceDomain"].split(".")[0].upper()[:8],
        "rightLabel": "SIGNAL",
        "rightValue": pcts[0] if pcts else (f"{lead['points']} PTS" if lead.get("points") else "VIRAL"),
        "badge": lead["sourceName"].upper(),
        "footnote": f"Reported by {lead['sourceName']}",
    }


def build_module_payload(module: str, lead: dict, related: list, facts: dict, category: str, comparison: dict, steps: list):
    headline = lead["headline"]
    short_h = trim_dangling_words(" ".join(headline.split()[:10]))
    source = lead["sourceName"]
    src_short = _short_source_name(source)
    domain = lead["sourceDomain"]
    subject = facts["subject"]
    metric0 = lead["metrics"][0]["value"] if lead.get("metrics") else "LIVE"

    if module == "browser_window":
        cta = (
            "View Repo" if "github" in domain
            else ("Read Data" if facts["pcts"] else ("See Report" if category == "alert_debate" else "Read Story"))
        )
        slug = re.sub(r"[^a-z0-9]+", "-", short_h.lower()).strip("-")[:28]
        return {
            "url": f"https://{domain}/{slug}",
            "title": short_h,
            "snippet": compact_words(lead["summary"], 22),
            "sourceName": source,
            "ctaLabel": cta,
            "statusPill": comparison.get("badge") or "BREAKING",
        }

    if module == "terminal_diff":
        subj_slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-") or "story"
        clause_old = compact_words(facts["clauses"][1] if len(facts["clauses"]) > 1 else "baseline expectations", 6)
        clause_new = compact_words(facts["clauses"][0] if facts["clauses"] else short_h, 6)
        lines = [
            {"kind": "cmd", "text": f"$ fetch --source {domain} --topic {subj_slug}"},
            {"kind": "del", "text": f"- before: {clause_old}"},
            {"kind": "add", "text": f"+ now:    {clause_new}"},
            {"kind": "info", "text": f"# signal: {comparison.get('rightValue', metric0)} • {source}"},
        ]
        return {
            "windowTitle": f"{subj_slug}.diff — {domain}",
            "lines": lines,
        }

    if module == "workflow_diagram":
        c0 = facts["clauses"][0] if facts["clauses"] else short_h
        c1 = facts["clauses"][1] if len(facts["clauses"]) > 1 else f"via {domain}"
        nodes = [
            {"num": 1, "label": "TRIGGER", "sub": _word_cap(c0, 18).upper()},
            {"num": 2, "label": _word_cap(subject, 12).upper(), "sub": src_short},
            {"num": 3, "label": "METRIC", "sub": str(comparison.get("rightValue", metric0))[:14]},
            {"num": 4, "label": "CONTEXT", "sub": _word_cap(c1, 18).upper()},
        ]
        return {
            "title": f"WHY {subject.upper()} MATTERS",
            "nodes": nodes,
        }

    if module == "comparison_cards":
        return {
            "comparison": comparison,
            "metrics": lead.get("metrics", []),
        }

    if module == "pillar_chart":
        return {
            "title": f"{subject.upper()} BREAKDOWN",
            "steps": steps,
        }

    # phone_mockup
    return {
        "lead": {
            "headline": headline,
            "summary": compact_words(lead["summary"], 22),
            "sourceName": source,
            "sourceDomain": domain,
            "badges": [comparison.get("badge", "LIVE"), facts["subject"].upper()[:14], source.upper()],
            "comparison": comparison,
            "metrics": lead.get("metrics", []),
            "comparisonBadge": comparison.get("badge", "LIVE"),
            "primaryMetric": metric0,
        },
        "relatedStories": related[:2],
    }


def build_story_script(lead: dict, facts: dict, category: str, comparison: dict, hook_style: str):
    """Generate tight, article-specific 4-beat retention script:
    Beat 0 (0-3s):   Hook (curiosity question / bold claim / number shock)
    Beat 1 (3-10s):  What actually happened (from real article sentences)
    Beat 2 (10-18s): Why it's surprising + real numbers/contrast/names
    Beat 3 (18-24s): Crisp payoff / viewer question tied strictly to this story
    """
    short_title = trim_dangling_words(" ".join(lead["headline"].split()[:11]))
    subject = facts["subject"]
    source = lead["sourceName"]
    pcts = facts["pcts"]
    prices = facts["prices"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)
    sents = facts["sentences"]

    # --- 0-3s Hook (never canned, rotated across 6 styles) ---
    if facts["contrast_pair"]:
        c1, c2 = facts["contrast_pair"]
        hook_map = {
            "question": f"How did this jump {c1} while rivals fell {c2}?",
            "numbers_shock": f"Up {c1} — while the old favorite dropped {c2}.",
            "bold_claim": f"{subject} just flipped a massive market upside down.",
            "contrast": f"One category exploded {c1}, and another slid {c2}.",
            "curiosity_gap": f"Nobody expected this {c1} surge in {subject}.",
            "direct_callout": f"Look at that {c1} jump — {subject} is moving fast.",
        }
    elif prices and comparison.get("rightValue") == "FREE":
        hook_map = {
            "question": f"Why pay {prices[0]} when {subject} just went free?",
            "numbers_shock": f"From {prices[0]} down to zero — look at {subject}.",
            "bold_claim": f"{subject} just blew up the paid pricing model.",
            "contrast": f"{prices[0]} versus free — and {subject} is trending fast.",
            "curiosity_gap": f"Builders are ditching {prices[0]} tools after this {subject} drop.",
            "direct_callout": f"Before renewing your subscription, check out {subject}.",
        }
    elif pts > 0:
        hook_map = {
            "question": f"Why did {pts} developers just upvote {subject} on Hacker News?",
            "numbers_shock": f"{pts} points and {comments} debates over one {subject} move.",
            "bold_claim": f"{subject} just sparked a massive debate across tech.",
            "contrast": f"One headline about {subject} pulled {comments} heated comments.",
            "curiosity_gap": f"Something huge just hit the front page about {subject}.",
            "direct_callout": f"If you follow {subject}, this story just blew up.",
        }
    else:
        hook_map = {
            "question": f"Wait — is {subject} actually happening right now?",
            "numbers_shock": f"Look at what {source} just caught about {subject}.",
            "bold_claim": f"Everything just shifted for {subject}.",
            "contrast": f"Everyone focused on hype — then {subject} did this.",
            "curiosity_gap": f"Here is the {subject} twist nobody saw coming.",
            "direct_callout": f"Pay attention to what {subject} just pulled off.",
        }
    hook = hook_map.get(hook_style, hook_map["question"])

    # --- 3-10s Beat 1: What actually happened ---
    if sents and len(sents[0].split()) >= 7 and not sents[0].lower().startswith("trending on hacker news"):
        beat1 = compact_words(sents[0], 20)
    else:
        beat1 = f"{short_title}."

    # --- 10-18s Beat 2: Why it's surprising + real numbers/names ---
    if len(sents) >= 2 and len(sents[1].split()) >= 6:
        beat2 = compact_words(sents[1], 18)
    elif stars > 0:
        beat2 = f"It already hit {lead['metrics'][0]['value']} GitHub stars, pulling {comments or 'tons of'} live debates."
    elif facts["contrast_pair"]:
        beat2 = f"That gap — {facts['contrast_pair'][0]} up versus {facts['contrast_pair'][1]} down — shows where attention is shifting."
    elif pts > 0:
        beat2 = f"On {source}, {pts} people pushed it to the front page with {comments} sharp comments."
    elif pcts:
        beat2 = f"A {pcts[0]} swing is hard to ignore when {source} puts it front and center."
    else:
        beat2 = f"That is why {source} highlighted {extract_key_phrase(lead['headline'], 4)} today."

    # --- 18-24s Beat 3: Crisp payoff / question for the viewer ---
    payoff_options = {
        "alert_debate": f"Would you block or allow {subject} on your own project?",
        "free_opensource": f"Does free {subject} replace your paid tool, or stay a backup?",
        "big_numbers": f"Is this {pcts[0] if pcts else 'massive'} wave here to stay — what do you think?",
        "developer_tool": f"Would you ship {subject} in production this week?",
        "ai_brief": f"Real breakthrough or short-term hype for {subject}? Drop your take.",
    }
    beat3 = payoff_options.get(category, payoff_options["ai_brief"])

    return [sanitize_spoken(x) for x in (hook, beat1, beat2, beat3)]


def pose_for_beat(idx: int, module: str, hook_style: str) -> str:
    if idx == 0:
        return "thinking_chin" if hook_style in ("question", "curiosity_gap") else "pointing_up"
    if idx == 3:
        return "thumbs_up"
    if module in ("browser_window", "phone_mockup", "comparison_cards"):
        return "pointing_up"
    return "explaining"


def generate_plan(news_data: dict, force_concept: str = "", force_palette: str = "", force_hook: str = "") -> dict:
    lead = news_data["lead"]
    related = news_data.get("relatedStories", [])
    blob = f"{lead['headline']} {lead['summary']}"
    category = detect_category(blob)
    facts = extract_facts(lead)

    seed = seed_for_story(lead["headline"], news_data.get("generatedAt", ""))
    rng = random.Random(seed)

    concept = force_concept if force_concept in CONCEPTS else choose_concept(category, seed)
    palette = PALETTES[force_palette] if force_palette in PALETTES else choose_palette(category, rng)
    hook_style = force_hook if force_hook in HOOK_STYLES else HOOK_STYLES[seed % len(HOOK_STYLES)]
    modules = pick_beat_modules(category, lead, facts, rng)
    comparison = build_article_comparison(lead, facts)
    steps = build_article_steps(lead, facts)
    narrations = build_story_script(lead, facts, category, comparison, hook_style)

    cam_order = list(CAMERA_MOVES)
    rng.shuffle(cam_order)

    beats = []
    cursor = 0.20
    for idx, mod in enumerate(modules):
        text = narrations[idx]
        est_dur = max(3.2, min(6.2, len(text.split()) * 0.36 + 0.55))
        start_sec = round(cursor, 2)
        end_sec = round(cursor + est_dur, 2)
        cursor = end_sec + 0.28

        beats.append(
            {
                "id": f"beat_{idx + 1}",
                "index": idx,
                "module": mod,
                "startSec": start_sec,
                "endSec": end_sec,
                "camera": cam_order[idx % len(cam_order)],
                "pose": pose_for_beat(idx, mod, hook_style),
                "narration": text,
                "highlight": pick_highlight_word(text, facts["entities"]),
                "sfx": "click" if mod == "browser_window" else ("pop" if idx > 0 else "whoosh"),
                "data": build_module_payload(mod, lead, related, facts, category, comparison, steps),
            }
        )

    total_duration = round(cursor + 0.35, 2)

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "category": category,
        "hookStyle": hook_style,
        "tools": facts["entities"] or [facts["subject"]],
        "concept": concept,
        "palette": palette,
        "voice": "en-US-AndrewMultilingualNeural",
        "voiceRate": "-4%",
        "durationSeconds": total_duration,
        "audioFile": "audio_mix.mp3",
        "lead": {
            "headline": lead["headline"],
            "sourceName": lead["sourceName"],
            "sourceDomain": lead["sourceDomain"],
            "url": lead["url"],
            "summary": lead["summary"],
        },
        "beats": beats,
        "wordTimings": [],
        "captions": [
            {
                "start": b["startSec"],
                "end": b["endSec"],
                "text": b["narration"],
                "highlight": b["highlight"],
                "beatIndex": b["index"],
            }
            for b in beats
        ],
        "sfxEvents": [
            {"type": "whoosh", "timeSec": max(0.0, b["startSec"] - 0.10)}
            for b in beats
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate story-driven storyboard JSON.")
    parser.add_argument("--input", default="news_data.json", help="Input news_data.json path")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard.json path")
    parser.add_argument("--concept", default="", help="Optional backdrop override")
    parser.add_argument("--palette", default="", help="Optional palette override")
    parser.add_argument("--hook-style", default="", help="Optional hook style override")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news_data = json.load(f)

    plan = generate_plan(
        news_data,
        force_concept=args.concept,
        force_palette=args.palette,
        force_hook=args.hook_style,
    )

    out_abs = os.path.abspath(args.output)
    out_dir = os.path.dirname(out_abs)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    print(
        f"Generated storyboard: hook={plan['hookStyle']} concept={plan['concept']} "
        f"palette={plan['palette']['name']} beats={[b['module'] for b in plan['beats']]} "
        f"poses={[b['pose'] for b in plan['beats']]} duration={plan['durationSeconds']}s -> {out_abs}"
    )


if __name__ == "__main__":
    main()
