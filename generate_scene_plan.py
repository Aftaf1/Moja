"""Story-aware Creative Director planner for Moja Shorts.

Analyzes the daily RSS article (title, enriched summary sentences, numbers,
prices, entities, category) and outputs storyboard.json with:
  - One of 5 distinct visual themes & full-bleed backdrop concepts:
      ai_research | dev_tools | benchmarks_funding | safety_policy | product_launch
  - Rotating 0–3s verbal hook (<12 words) across 5 archetypes (never repeating
    the previous run's archetype, never reading the dry RSS headline)
  - Frame-1 visual hook keywords + emotion cue + zero-pause handoff into Beat 2
  - Rich 4–5 beat scene_sequence drawn from 9 distinct Remotion modules
  - Varied camera moves, transitions (whip_slide, scale_through, blur_swap),
    presenter poses, and word-synced emphasisWords
  - Real plain-English explainer script (HN points/comments max ONE beat!)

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


THEMES = {
    "ai_research": {
        "label": "AI RESEARCH",
        "concept": "neural_blueprint",
        "palette": {
            "name": "cyan",
            "primary": "#22d3ee",
            "soft": "rgba(34, 211, 238, 0.20)",
            "border": "rgba(103, 232, 249, 0.80)",
            "secondary": "#818cf8",
            "secondarySoft": "rgba(129, 140, 248, 0.18)",
            "positive": "#34d399",
            "glow": "rgba(34, 211, 238, 0.45)",
            "bgTop": "#050b16",
            "bgMid": "#08182b",
            "bgBot": "#040812",
        },
        "module_priority": [
            "workflow_diagram",
            "timeline_scrubber",
            "quote_debate",
            "pillar_chart",
            "comparison_cards",
            "browser_window",
        ],
    },
    "dev_tools": {
        "label": "DEV TOOLS",
        "concept": "isometric_terminal",
        "palette": {
            "name": "lime",
            "primary": "#a3e635",
            "soft": "rgba(163, 230, 53, 0.19)",
            "border": "rgba(190, 242, 100, 0.82)",
            "secondary": "#38bdf8",
            "secondarySoft": "rgba(56, 189, 248, 0.18)",
            "positive": "#22c55e",
            "glow": "rgba(163, 230, 53, 0.44)",
            "bgTop": "#060b10",
            "bgMid": "#0a171c",
            "bgBot": "#04080c",
        },
        "module_priority": [
            "terminal_diff",
            "browser_window",
            "workflow_diagram",
            "comparison_cards",
            "pillar_chart",
            "timeline_scrubber",
        ],
    },
    "benchmarks_funding": {
        "label": "BENCHMARKS",
        "concept": "glossy_floor",
        "palette": {
            "name": "emerald_gold",
            "primary": "#10b981",
            "soft": "rgba(16, 185, 129, 0.22)",
            "border": "rgba(52, 211, 153, 0.82)",
            "secondary": "#facc15",
            "secondarySoft": "rgba(250, 204, 21, 0.20)",
            "positive": "#34d399",
            "glow": "rgba(16, 185, 129, 0.48)",
            "bgTop": "#050a12",
            "bgMid": "#0b1a1b",
            "bgBot": "#04070b",
        },
        "module_priority": [
            "comparison_cards",
            "pillar_chart",
            "timeline_scrubber",
            "quote_debate",
            "phone_mockup",
            "workflow_diagram",
        ],
    },
    "safety_policy": {
        "label": "SAFETY & POLICY",
        "concept": "spotlight_amber",
        "palette": {
            "name": "amber_crimson",
            "primary": "#f59e0b",
            "soft": "rgba(245, 158, 11, 0.22)",
            "border": "rgba(251, 191, 36, 0.84)",
            "secondary": "#fb7185",
            "secondarySoft": "rgba(251, 113, 133, 0.20)",
            "positive": "#22c55e",
            "glow": "rgba(245, 158, 11, 0.46)",
            "bgTop": "#100809",
            "bgMid": "#1f0e11",
            "bgBot": "#070406",
        },
        "module_priority": [
            "quote_debate",
            "timeline_scrubber",
            "workflow_diagram",
            "comparison_cards",
            "browser_window",
            "pillar_chart",
        ],
    },
    "product_launch": {
        "label": "PRODUCT LAUNCH",
        "concept": "studio_spotlight",
        "palette": {
            "name": "blue_violet",
            "primary": "#60a5fa",
            "soft": "rgba(96, 165, 250, 0.22)",
            "border": "rgba(147, 197, 253, 0.82)",
            "secondary": "#a78bfa",
            "secondarySoft": "rgba(167, 139, 250, 0.20)",
            "positive": "#34d399",
            "glow": "rgba(96, 165, 250, 0.46)",
            "bgTop": "#060914",
            "bgMid": "#0f1530",
            "bgBot": "#04060e",
        },
        "module_priority": [
            "phone_mockup",
            "browser_window",
            "pillar_chart",
            "comparison_cards",
            "timeline_scrubber",
            "quote_debate",
        ],
    },
}

HOOK_ARCHETYPES = [
    "curiosity_twist",
    "direct_question",
    "if_you_use",
    "stat_shock",
    "in_medias_res",
]

CAMERA_MOVES = ["zoom_in", "iso_pan", "tilt_parallax", "pull_back"]
TRANSITIONS = ["whip_slide", "scale_through", "blur_swap"]

ENTITY_PATTERNS = [
    "OpenAI", "Anthropic", "Claude", "ChatGPT", "GPT-5", "GPT-4", "GPT",
    "Gemini", "Google", "Meta", "Llama", "Mistral", "DeepSeek", "Nvidia",
    "Apple", "Microsoft", "Amazon", "GitHub", "Hugging Face", "Cursor",
    "Blender", "Linux", "Python", "Docker", "Chrome", "Firefox", "EFF",
    "Cloudflare", "Vercel", "Ollama", "Tesla", "xAI", "Grok", "Perplexity",
    "Sora", "Midjourney", "Adobe", "Figma", "Notion", "Instinct", "Stripe",
]

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
    "that", "this", "it", "its", "have", "has", "had", "will", "would",
    "could", "should", "can", "may", "just", "now", "more", "than", "into",
    "over", "about", "after", "before", "while", "when", "where", "how",
    "why", "what", "who", "your", "their", "our", "they", "them", "been",
    "during", "through", "across", "against", "under", "between", "new",
    "first", "use", "using", "used", "out", "off", "all", "also", "get",
}

DANGLING = {
    "with", "and", "or", "to", "for", "of", "in", "on", "at", "by", "from",
    "the", "a", "an", "as", "that", "while", "during", "through", "across",
    "against", "under", "between", "into", "is", "are", "its", "their", "your",
    "be", "been", "being", "than", "then",
}

STATE_PATH = ".creative_state.json"


def _load_last_state() -> dict:
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_last_state(hook_style: str, theme: str):
    try:
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump({"lastHook": hook_style, "lastTheme": theme}, f, indent=2)
    except Exception:
        pass


def seed_for_story(headline: str, generated_at: str) -> int:
    day = (generated_at or datetime.now(timezone.utc).isoformat())[:10]
    digest = hashlib.sha256(f"{day}|{headline}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def trim_dangling_words(text: str) -> str:
    words = text.strip(" ,;:-–—").split()
    while words and words[-1].lower().strip(".,;:") in DANGLING:
        words.pop()
    return " ".join(words)


def _word_cap(text: str, max_chars: int) -> str:
    cleaned = trim_dangling_words(re.sub(r"\s+", " ", (text or "").strip()))
    if len(cleaned) <= max_chars:
        return cleaned
    out = []
    for w in cleaned.split():
        cand = " ".join(out + [w]).strip()
        if len(cand) > max_chars and out:
            break
        out.append(w)
    return trim_dangling_words(" ".join(out))[:max_chars].strip()


def _max_words(text: str, n: int) -> str:
    words = re.sub(r"\s+", " ", (text or "").strip()).split()
    return trim_dangling_words(" ".join(words[:n]))


def _short_source_name(source: str) -> str:
    low = (source or "").lower()
    if "hacker" in low:
        return "HACKER NEWS"
    if "verge" in low:
        return "THE VERGE"
    if "techcrunch" in low:
        return "TECHCRUNCH"
    return (source or "AI NEWS").upper()[:14]


def sanitize_spoken(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text or "")
    text = re.sub(r"[`*_#\[\]{}<>|]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_entities(text: str):
    found = []
    for name in ENTITY_PATTERNS:
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            found.append(name)
    return found[:4]


def extract_key_phrase(text: str, max_words: int = 3) -> str:
    words = [w.strip(".,!?:;\"'()—–") for w in text.split()]
    content = [w for w in words if w.lower() not in STOPWORDS and len(w) > 2]
    if not content:
        content = [w for w in words if len(w) > 2]
    return " ".join(content[:max_words]) or "This AI Shift"


def classify_theme(headline: str, summary: str, domain: str) -> str:
    blob = f"{headline} {summary} {domain}".lower()
    scores = {
        "safety_policy": 0,
        "dev_tools": 0,
        "benchmarks_funding": 0,
        "ai_research": 0,
        "product_launch": 0,
    }
    for kw in (
        "safety", "alignment", "misalignment", "drift", "risk", "warning",
        "ban", "lawsuit", "regulation", "policy", "privacy", "breach",
        "outage", "leak", "security", "eff", "block", "turn off", "sued",
        "copyright", "concern", "report", "audit",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["safety_policy"] += 2.5
    for kw in (
        "github", "open source", "open-source", "cli", "sdk", "api", "repo",
        "code", "coding", "framework", "library", "plugin", "extension",
        "terminal", "compiler", "rust", "python", "linux", "local", "developer",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["dev_tools"] += 2.2
    for kw in (
        "benchmark", "funding", "raises", "raised", "valuation", "billion",
        "million", "revenue", "growth", "market", "share", "percent", "beats",
        "outperforms", "faster", "cheaper", "price", "pricing",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["benchmarks_funding"] += 2.4
    if re.search(r"\b\d+(?:\.\d+)?%|\$\s?\d+|\b\d+x\b", blob):
        scores["benchmarks_funding"] += 2.0
    for kw in (
        "paper", "research", "study", "architecture", "weights", "training",
        "neural", "reasoning", "eval", "evaluation", "scientist", "lab",
        "discover", "theorem", "model", "internal",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["ai_research"] += 1.9
    for kw in (
        "launch", "launches", "announces", "rolls out", "unveils", "release",
        "introduces", "feature", "app", "agent", "shopping", "update", "ios",
        "android", "browser", "search",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["product_launch"] += 2.0

    best = max(scores.items(), key=lambda kv: kv[1])
    return best[0] if best[1] > 0 else "product_launch"


def extract_facts(lead: dict):
    headline = sanitize_spoken(lead.get("headline", ""))
    raw_summary = sanitize_spoken(lead.get("summary", ""))
    is_hn_boilerplate = raw_summary.lower().startswith("trending on hacker news with")
    summary = "" if is_hn_boilerplate else raw_summary
    blob = f"{headline}. {summary}".strip()

    sents = []
    for s in (lead.get("summarySentences") or []):
        sc = sanitize_spoken(s)
        if not sc or sc.lower().startswith("trending on hacker news with"):
            continue
        if len(sc) >= 24:
            sents.append(sc)
    if not sents and summary:
        sents = [
            s.strip(" .;-–")
            for s in re.split(r"(?<=[.!?])\s+", summary)
            if len(s.strip()) >= 24
        ]

    # Deduplicate sentences that just repeat the headline verbatim
    h_norm = re.sub(r"[^a-z0-9]", "", headline.lower())[:38]
    real_sents = []
    for s in sents:
        s_norm = re.sub(r"[^a-z0-9]", "", s.lower())[:38]
        if s_norm != h_norm and s not in real_sents:
            real_sents.append(s)

    pcts = re.findall(r"\b\d{1,3}(?:\.\d+)?%", blob)
    prices = re.findall(
        r"\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|month|b|m|k|million|billion))?",
        blob,
        re.I,
    )
    mults = re.findall(r"\b\d+(?:\.\d+)?x\b", blob, re.I)

    contrast_pair = (pcts[0], pcts[1]) if len(pcts) >= 2 else None

    clauses = []
    for s in real_sents:
        for part in re.split(r",\s+(?:while|but|as|and|because|which)\s+|\s+—\s+|;\s+", s):
            p = trim_dangling_words(part.strip(" .;-–,"))
            if len(p.split()) >= 3:
                clauses.append(p)
    if len(clauses) < 2:
        clauses.extend(
            p.strip()
            for p in re.split(r"[,:;—–-]", headline)
            if len(p.strip().split()) >= 2
        )

    entities = extract_entities(blob)
    brand_map = {
        "openai": "OpenAI",
        "anthropic": "Anthropic",
        "deepmind": "DeepMind",
        "github": "GitHub",
        "huggingface": "Hugging Face",
        "youtube": "YouTube",
        "xai": "xAI",
        "nvidia": "Nvidia",
    }
    if not entities and lead.get("sourceDomain"):
        dom = lead["sourceDomain"].split(".")[0].lower()
        if dom not in ("news", "github", "techcrunch", "theverge", "arxiv"):
            entities = [brand_map.get(dom, dom.capitalize())]
    subject = entities[0] if entities else extract_key_phrase(headline, 2)

    # Convert first-person pronouns across clauses & summary for clean card labels
    def _tp(txt: str) -> str:
        t = re.sub(r"\bWe\b", subject, txt)
        t = re.sub(r"\bwe\b", "they", t)
        t = re.sub(r"\bOur\b", "Their", t)
        t = re.sub(r"\bour\b", "their", t)
        return trim_dangling_words(t)

    clauses = [_tp(c) for c in clauses if _tp(c)]
    summary = _tp(summary) if summary else ""

    return {
        "headline": headline,
        "summary": summary,
        "sentences": real_sents,
        "clauses": clauses,
        "pcts": pcts,
        "prices": [p.replace(" ", "") for p in prices],
        "mults": mults,
        "contrast_pair": contrast_pair,
        "entities": entities,
        "subject": subject,
        "has_real_prose": len(real_sents) > 0,
    }


def choose_hook_archetype(facts: dict, lead: dict, theme: str, last_hook: str, rng: random.Random) -> str:
    """Rank hook archetypes by story fit and strictly avoid repeating last_hook."""
    weighted = []
    if facts["pcts"] or facts["prices"] or facts["mults"] or lead.get("stars", 0) > 0:
        weighted.extend(["stat_shock", "stat_shock", "curiosity_twist"])
    if theme == "safety_policy":
        weighted.extend(["in_medias_res", "in_medias_res", "curiosity_twist", "direct_question"])
    elif theme == "dev_tools":
        weighted.extend(["if_you_use", "if_you_use", "curiosity_twist", "direct_question"])
    elif theme == "ai_research":
        weighted.extend(["curiosity_twist", "direct_question", "in_medias_res"])
    elif theme == "benchmarks_funding":
        weighted.extend(["stat_shock", "direct_question", "curiosity_twist"])
    else:
        weighted.extend(["in_medias_res", "if_you_use", "direct_question", "curiosity_twist"])

    # Ensure every archetype can rotate in
    pool = [h for h in weighted if h != last_hook]
    if not pool:
        pool = [h for h in HOOK_ARCHETYPES if h != last_hook]
    return rng.choice(pool)


def build_hook_line(archetype: str, lead: dict, facts: dict, theme: str) -> tuple:
    """Return (hook_narration_under_12_words, highlight_keywords_list)."""
    subj = facts["subject"]
    headline_low = facts["headline"].lower()
    pcts = facts["pcts"]
    prices = facts["prices"]
    mults = facts["mults"]
    stars = lead.get("stars", 0)
    pts = lead.get("points", 0)

    if archetype == "stat_shock":
        if facts["contrast_pair"]:
            a, b = facts["contrast_pair"]
            return f"{a} up while rivals fell {b}. Here's why.", [a, b]
        if pcts:
            return f"{pcts[0]} changed overnight in {subj}'s latest move.", [pcts[0], subj]
        if mults:
            return f"{mults[0]} faster — {subj} just raised the bar.", [mults[0], subj]
        if prices:
            return f"Why does {subj} carry a {prices[0]} price tag?", [prices[0], subj]
        if stars > 0:
            s_lbl = f"{stars/1000:.1f}K" if stars >= 1000 else str(stars)
            return f"{s_lbl} stars already — builders are switching fast.", [f"{s_lbl} stars"]
        if pts > 0:
            return f"{pts} engineers flagged this {subj} warning today.", [str(pts), subj]
        return f"The numbers behind {subj} just stunned everyone.", [subj, "numbers"]

    if archetype == "if_you_use":
        tool = subj if subj else "AI tools"
        if "turn off" in headline_low or "extension" in headline_low:
            return f"If you use {tool}, you can now turn AI off.", [tool, "turn AI off"]
        if "free" in headline_low or "open" in headline_low:
            return f"If you pay for AI, check out {tool} first.", [tool, "pay"]
        if theme == "safety_policy":
            return f"If you build on {tool}, watch this risk closely.", [tool, "risk"]
        return f"If you rely on {tool}, this changes your workflow.", [tool, "workflow"]

    if archetype == "direct_question":
        if "drift" in headline_low or "misalign" in headline_low:
            return f"What happens when {subj}'s own model drifts off goal?", [subj, "drifts"]
        if "turn off" in headline_low:
            return f"Should {subj} let you switch off AI results?", [subj, "switch off"]
        if "shopping" in headline_low or "agent" in headline_low:
            return f"Would you trust {subj}'s AI agent to spend money?", [subj, "AI agent"]
        if theme == "benchmarks_funding":
            return f"Did {subj} actually beat the market on performance?", [subj, "beat"]
        return f"Why is {subj}'s latest move catching everyone off guard?", [subj, "off guard"]

    if archetype == "in_medias_res":
        if "drift" in headline_low:
            return f"{subj}'s internal model quietly drifted off its goal.", [subj, "drifted"]
        if "extension" in headline_low:
            return f"The {subj} just shipped an AI kill switch.", [subj, "kill switch"]
        if "free" in headline_low or "open" in headline_low:
            return f"A free open-source tool just replaced paid AI.", ["free", "replaced"]
        if theme == "safety_policy":
            return f"{subj} just flagged an unexpected safety incident.", [subj, "safety incident"]
        return f"{subj} just shipped a change nobody saw coming.", [subj, "change"]

    # curiosity_twist
    if "drift" in headline_low:
        return f"The real twist in {subj}'s report isn't the error.", [subj, "real twist"]
    if "turn off" in headline_low:
        return f"The quiet twist behind {subj}'s search backlash.", [subj, "backlash"]
    if theme == "benchmarks_funding":
        return f"One overlooked detail explains {subj}'s sudden jump.", [subj, "detail"]
    return f"Everyone read the {subj} headline — here's the twist.", [subj, "twist"]


def pick_highlight_word(text: str, entities: list, fallback_list=None) -> str:
    tokens = [w.strip(".,!?:;\"'()—–") for w in text.split() if w.strip(".,!?:;\"'()—–")]
    for t in tokens:
        if any(ch.isdigit() for ch in t) or "$" in t or "%" in t:
            return t
    if fallback_list:
        fl = {f.lower().split()[0] for f in fallback_list if f}
        for t in tokens:
            if t.lower() in fl:
                return t
    ent_low = {e.lower() for e in entities}
    for t in tokens:
        if t.lower() in ent_low:
            return t
    punch = {
        "drifted", "drifts", "twist", "free", "risk", "kill", "switch",
        "backlash", "replaced", "warning", "surprise", "safety", "goal",
        "changed", "faster", "beat", "agent", "local", "open", "off",
    }
    for t in tokens:
        if t.lower() in punch:
            return t
    return max(tokens, key=len) if tokens else ""


def build_article_steps(lead: dict, facts: dict):
    """Build 4 crisp whole-word steps grounded strictly in article facts."""
    clauses = facts["clauses"]
    src_short = _short_source_name(lead["sourceName"])
    pcts = facts["pcts"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)

    candidates = []
    for c in clauses[:3]:
        lbl = _word_cap(" ".join(c.split()[:2]), 14).upper()
        desc = _word_cap(c, 28)
        if lbl and desc:
            candidates.append((lbl, desc))
    if pcts:
        candidates.append((f"{pcts[0]} SHIFT", "Reported benchmark change"))
    if stars > 0:
        candidates.append((f"{lead['metrics'][0]['value']} STARS", "GitHub community traction"))
    if pts > 0:
        candidates.append((f"{pts} POINTS", f"{comments} comments on HN"))
    candidates.append((src_short, lead["sourceDomain"][:26]))
    candidates.append((_word_cap(facts["subject"], 12).upper(), "Core subject tracked"))

    used = set()
    picked = []
    heights = [36, 58, 78, 96]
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
                "label": f"SIGNAL #{i + 1}",
                "desc": _word_cap(facts["headline"], 26),
                "heightPct": heights[i],
            }
        )
    return picked


def build_article_comparison(lead: dict, facts: dict):
    base = lead.get("comparison") or {}
    pcts = facts["pcts"]
    prices = facts["prices"]

    if facts["contrast_pair"]:
        c1, c2 = facts["contrast_pair"]
        clauses = facts["clauses"]
        left_lbl = _word_cap(clauses[1] if len(clauses) > 1 else "OTHER", 14).upper()
        right_lbl = _word_cap(clauses[0] if clauses else "LEADER", 14).upper()
        v1 = float(re.sub(r"[^\d.]", "", c1) or 0)
        v2 = float(re.sub(r"[^\d.]", "", c2) or 0)
        left_val, right_val = (c2, c1) if v1 >= v2 else (c1, c2)
        if re.search(r"\b(fell|dropped|down|decline[sd]?)\b", facts["summary"], re.I):
            if not left_val.startswith("-"):
                left_val = f"-{left_val}"
        return {
            "title": "THE NUMBERS SIDE BY SIDE",
            "leftLabel": left_lbl if left_lbl != right_lbl else "PREVIOUS",
            "leftValue": left_val,
            "rightLabel": right_lbl if left_lbl != right_lbl else "SURGE",
            "rightValue": f"+{right_val}" if not right_val.startswith("+") else right_val,
            "badge": f"{right_val} SHIFT",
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
        "badge": _short_source_name(lead["sourceName"]),
        "footnote": f"Reported by {lead['sourceName']}",
    }


def _third_person_sentence(text: str, subj: str, max_words: int = 24) -> str:
    """Convert first-person blog prose ('we identified / our safety') into crisp
    third-person host narration and trim cleanly on whole sentences/clauses."""
    s = re.sub(r"\s+", " ", (text or "").strip())
    # Strip trailing unfinished clauses if over max_words
    words = s.split()
    if len(words) > max_words:
        # Prefer cutting at a comma near the end
        cut = " ".join(words[:max_words])
        if "," in cut and len(cut.rsplit(",", 1)[0].split()) >= 10:
            s = cut.rsplit(",", 1)[0].strip()
        else:
            s = trim_dangling_words(cut)
    s = re.sub(r"\bWe\b", subj, s)
    s = re.sub(r"\bwe\b", "they", s)
    s = re.sub(r"\bOur\b", "Their", s)
    s = re.sub(r"\bour\b", "their", s)
    s = re.sub(rf"\b{re.escape(subj)}\s+are\b", f"{subj} is", s)
    s = re.sub(rf"\b{re.escape(subj)}\s+have\b", f"{subj} has", s)
    s = re.sub(rf"\b{re.escape(subj)}\s+were\b", f"{subj} was", s)
    s = s.rstrip(" ,;:-–—")
    if s and not s.endswith((".", "!", "?")):
        s += "."
    return s


def build_explainer_beats(lead: dict, facts: dict, theme: str, hook_style: str, hook_line: str, hook_keywords: list):
    """Build 5 tight explainer beats (~18–23s total):
    Beat 0 (0–3s):   Story-specific hook (<12 words)
    Beat 1 (3–8s):   What actually happened (from real article prose)
    Beat 2 (8–13s):  How it works / key mechanism or sharpest fact
    Beat 3 (13–17s): Why it matters / reaction (HN stats allowed HERE MAX ONCE!)
    Beat 4 (17–22s): Crisp payoff / viewer question
    """
    subj = facts["subject"]
    sents = facts["sentences"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)
    headline = facts["headline"]

    # Beat 1: What happened (tight <= 15 words)
    if sents:
        what_line = _third_person_sentence(sents[0], subj, max_words=15)
    else:
        what_line = _third_person_sentence(headline, subj, max_words=13)

    # Beat 2: How it works / key detail
    if len(sents) >= 2:
        how_line = _third_person_sentence(sents[1], subj, max_words=15)
    elif facts["pcts"]:
        how_line = f"That {facts['pcts'][0]} shift highlights how fast {subj} is changing."
    elif facts["prices"]:
        how_line = f"At {facts['prices'][0]}, builders are comparing cheaper open options right away."
    elif "drift" in headline.lower():
        how_line = f"During testing, the model pursued an unintended objective outside its safety case."
    elif "turn off" in headline.lower():
        how_line = f"The new browser tool strips AI summaries right out of your search page."
    else:
        how_line = f"It shifts how {subj} handles real-world tasks without waiting on slow updates."

    # Beat 3: Why it matters — HN points/comments used ONCE MAX across the entire script!
    hn_used = False
    if len(sents) >= 3:
        why_line = _third_person_sentence(sents[2], subj, max_words=14)
    elif stars > 0:
        s_lbl = f"{stars/1000:.1f}K" if stars >= 1000 else str(stars)
        why_line = f"It already crossed {s_lbl} stars because devs want full local control."
    elif pts > 0 and not hn_used and hook_style != "stat_shock":
        hn_used = True
        why_line = f"{pts} Hacker News readers upvoted it, sparking {comments} sharp comments."
    elif theme == "safety_policy":
        why_line = f"Transparency like this matters before models run autonomously at scale."
    else:
        why_line = f"Expect every competing team to respond to {subj} over the next month."

    # Beat 4: Crisp payoff / viewer question
    if theme == "safety_policy":
        payoff_line = f"Would you trust {subj} running unsupervised? Drop your take."
    elif theme == "dev_tools":
        payoff_line = f"Would you swap your current stack for this? Tell me below."
    elif theme == "benchmarks_funding":
        payoff_line = f"Real edge or short-term hype for {subj}? Let's debate."
    else:
        payoff_line = f"Smart move or too soon for {subj}? Comment below."

    return [
        {"role": "hook", "text": hook_line, "keywords": hook_keywords},
        {"role": "what", "text": what_line, "keywords": facts["entities"][:2]},
        {"role": "how", "text": how_line, "keywords": facts["pcts"][:1] + facts["entities"][:1]},
        {"role": "why", "text": why_line, "keywords": ([str(pts)] if hn_used else facts["entities"][:1])},
        {"role": "payoff", "text": payoff_line, "keywords": facts["entities"][:1] or [subj]},
    ]


def select_scene_sequence(theme: str, hook_style: str, rng: random.Random) -> list:
    """Pick 5 distinct visual modules matched to theme & hook (zero repeats)."""
    # Frame-1 hook favors kinetic_headline or phone/browser punch
    hook_mod = "kinetic_headline"
    pri = list(THEMES[theme]["module_priority"])
    # Slightly shuffle non-top items for run-to-run freshness
    tail = pri[1:]
    rng.shuffle(tail)
    candidates = [pri[0]] + tail
    chosen = [hook_mod]
    for m in candidates:
        if m not in chosen:
            chosen.append(m)
        if len(chosen) == 5:
            break
    return chosen


def build_module_payload(
    module: str,
    lead: dict,
    related: list,
    facts: dict,
    theme: str,
    hook_line: str,
    hook_keywords: list,
    comparison: dict,
    steps: list,
):
    headline = facts["headline"]
    short_h = _word_cap(headline, 62)
    source = lead["sourceName"]
    src_short = _short_source_name(source)
    domain = lead["sourceDomain"]
    subject = facts["subject"]
    metric0 = lead["metrics"][0]["value"] if lead.get("metrics") else "LIVE"
    theme_label = THEMES[theme]["label"]

    if module == "kinetic_headline":
        return {
            "kicker": f"{theme_label} • {src_short}",
            "headline": hook_line,
            "keywords": hook_keywords,
            "subline": _word_cap(headline, 64),
            "domain": domain,
            "statBadge": comparison.get("badge") or metric0,
        }

    if module == "browser_window":
        cta = (
            "View Repo" if "github" in domain
            else ("Read Report" if theme == "safety_policy" else "Read Story")
        )
        slug = re.sub(r"[^a-z0-9]+", "-", short_h.lower()).strip("-")[:28]
        return {
            "url": f"https://{domain}/{slug}",
            "title": short_h,
            "snippet": _word_cap(facts["summary"] or headline, 118),
            "sourceName": source,
            "ctaLabel": cta,
            "statusPill": comparison.get("badge") or theme_label,
        }

    if module == "terminal_diff":
        subj_slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-") or "story"
        clause_old = _word_cap(facts["clauses"][1] if len(facts["clauses"]) > 1 else "baseline expectations", 38)
        clause_new = _word_cap(facts["clauses"][0] if facts["clauses"] else short_h, 38)
        return {
            "windowTitle": f"{subj_slug}.diff — {domain}",
            "lines": [
                {"kind": "cmd", "text": f"$ inspect --source {domain} --topic {subj_slug}"},
                {"kind": "del", "text": f"- before: {clause_old}"},
                {"kind": "add", "text": f"+ now:    {clause_new}"},
                {"kind": "info", "text": f"# impact: {comparison.get('rightValue', metric0)} • {src_short}"},
            ],
        }

    if module == "workflow_diagram":
        c0 = facts["clauses"][0] if facts["clauses"] else short_h
        c1 = facts["clauses"][1] if len(facts["clauses"]) > 1 else domain
        return {
            "title": f"HOW {subject.upper()} FLOWS",
            "nodes": [
                {"num": 1, "label": "TRIGGER", "sub": _word_cap(c0, 18).upper()},
                {"num": 2, "label": _word_cap(subject, 12).upper(), "sub": src_short},
                {"num": 3, "label": "SIGNAL", "sub": str(comparison.get("rightValue", metric0))[:14]},
                {"num": 4, "label": "OUTCOME", "sub": _word_cap(c1, 18).upper()},
            ],
        }

    if module == "timeline_scrubber":
        events = []
        labels = ["DETECTED", "MECHANISM", "IMPACT", "NEXT STEP"]
        descs = [
            _word_cap(facts["clauses"][0] if facts["clauses"] else headline, 34),
            _word_cap(facts["clauses"][1] if len(facts["clauses"]) > 1 else f"Reported on {domain}", 34),
            _word_cap(
                f"{comparison.get('rightValue', metric0)} tracked signal"
                if comparison.get("rightValue")
                else "Growing community reaction",
                34,
            ),
            f"Watch how {subject} responds",
        ]
        for i in range(4):
            events.append({"tag": f"0{i + 1}", "label": labels[i], "desc": descs[i]})
        return {
            "title": f"{subject.upper()} TIMELINE",
            "badge": theme_label,
            "events": events,
        }

    if module == "quote_debate":
        quote_src = _third_person_sentence(
            facts["sentences"][0] if facts["sentences"] else headline,
            subject,
            max_words=22,
        )
        return {
            "title": "THE CORE TENSION",
            "badge": "SIGNAL" if theme != "safety_policy" else "ALERT",
            "quote": _word_cap(quote_src, 120),
            "highlightWord": (hook_keywords[0] if hook_keywords else subject),
            "attribution": f"{src_short} • {domain}",
            "sideA": "OPPORTUNITY",
            "sideB": "RISK / HYPE",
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
            "summary": _word_cap(facts["summary"] or headline, 120),
            "sourceName": source,
            "sourceDomain": domain,
            "badges": [comparison.get("badge", "LIVE"), _word_cap(subject, 14).upper(), src_short],
            "comparison": comparison,
            "metrics": lead.get("metrics", []),
            "comparisonBadge": comparison.get("badge", "LIVE"),
            "primaryMetric": metric0,
        },
        "relatedStories": related[:2],
    }


def build_storyboard(news: dict, last_hook_override: str = "") -> dict:
    lead = news["lead"]
    related = news.get("relatedStories", [])
    generated_at = news.get("generatedAt", datetime.now(timezone.utc).isoformat())

    seed = seed_for_story(lead["headline"], generated_at)
    rng = random.Random(seed)

    facts = extract_facts(lead)
    theme = classify_theme(lead["headline"], facts["summary"], lead.get("sourceDomain", ""))
    theme_cfg = THEMES[theme]

    last_state = _load_last_state()
    last_hook = last_hook_override or last_state.get("lastHook", "")
    hook_style = choose_hook_archetype(facts, lead, theme, last_hook, rng)
    hook_line, hook_keywords = build_hook_line(hook_style, lead, facts, theme)

    comparison = build_article_comparison(lead, facts)
    steps = build_article_steps(lead, facts)
    scene_sequence = select_scene_sequence(theme, hook_style, rng)
    script_beats = build_explainer_beats(lead, facts, theme, hook_style, hook_line, hook_keywords)

    # Rotate camera moves & beat transitions without repeating consecutively
    cameras = []
    transitions = []
    cam_pool = list(CAMERA_MOVES)
    trans_pool = list(TRANSITIONS)
    for i in range(len(scene_sequence)):
        c = cam_pool[i % len(cam_pool)]
        t = trans_pool[i % len(trans_pool)]
        cameras.append(c)
        transitions.append(t)

    poses_by_role = {
        "hook": "pointing_up" if hook_style in ("stat_shock", "in_medias_res", "if_you_use") else "thinking_chin",
        "what": "explaining",
        "how": "explaining",
        "why": "pointing_up" if theme == "safety_policy" else "explaining",
        "payoff": "thumbs_up",
    }

    beats = []
    cursor = 0.06
    for i, (mod, sb_info) in enumerate(zip(scene_sequence, script_beats)):
        text = sb_info["text"]
        dur = max(1.9, min(4.6, len(text.split()) * 0.30))
        start_sec = round(cursor, 2)
        end_sec = round(cursor + dur, 2)
        highlight = pick_highlight_word(text, facts["entities"], sb_info.get("keywords"))

        payload = build_module_payload(
            mod, lead, related, facts, theme, hook_line, hook_keywords, comparison, steps
        )
        beats.append(
            {
                "id": f"beat_{i + 1}",
                "index": i,
                "module": mod,
                "startSec": start_sec,
                "endSec": end_sec,
                "camera": cameras[i],
                "transition": transitions[i],
                "pose": poses_by_role[sb_info["role"]],
                "narration": text,
                "highlight": highlight,
                "emphasisWords": [w for w in sb_info.get("keywords", []) if w][:3],
                "sfx": "rise_tension" if i == 0 else ("chime_payoff" if i == len(scene_sequence) - 1 else "pop_crisp"),
                "data": payload,
            }
        )
        cursor = end_sec + (0.04 if i == 0 else 0.14)

    _save_last_state(hook_style, theme)

    return {
        "generatedAt": generated_at,
        "seed": seed,
        "category": theme,
        "theme": theme,
        "themeLabel": theme_cfg["label"],
        "hookStyle": hook_style,
        "hookKeywords": hook_keywords,
        "sceneSequence": scene_sequence,
        "tools": facts["entities"],
        "concept": theme_cfg["concept"],
        "palette": theme_cfg["palette"],
        "voice": "en-US-AndrewMultilingualNeural",
        "voiceRate": "+6%",
        "durationSeconds": round(cursor + 0.35, 2),
        "audioFile": "audio_mix.mp3",
        "ttsEnabled": False,
        "lead": {
            "headline": lead["headline"],
            "sourceName": lead["sourceName"],
            "sourceDomain": lead["sourceDomain"],
            "url": lead["url"],
            "summary": facts["summary"] or lead["headline"],
        },
        "beats": beats,
        "wordTimings": [],
        "captions": [
            {
                "start": b["startSec"],
                "end": b["endSec"],
                "text": " ".join(b["narration"].split()[:6]),
                "highlight": b["highlight"],
                "beatIndex": b["index"],
            }
            for b in beats
        ],
        "sfxEvents": [],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate story-aware storyboard.json.")
    parser.add_argument("--input", default="news_data.json", help="Input news JSON")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard JSON")
    parser.add_argument("--last-hook", default="", help="Optional previous hook archetype to avoid")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news = json.load(f)

    plan = build_storyboard(news, last_hook_override=args.last_hook)
    out_abs = os.path.abspath(args.output)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    print(
        f"Generated storyboard: theme={plan['theme']} concept={plan['concept']} "
        f"hook={plan['hookStyle']} ({len(plan['beats'][0]['narration'].split())}w) "
        f"beats={plan['sceneSequence']} duration={plan['durationSeconds']}s -> {out_abs}"
    )


if __name__ == "__main__":
    main()
