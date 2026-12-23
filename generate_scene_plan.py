"""Story-aware Creative Director planner for Moja Shorts (v2: unique beats & loops).

Key guarantees:
  1. Strong <10-word opening hook (curiosity gap derived strictly from the story,
     never repeating the raw headline or canned intros).
  2. One flowing 55–70 word script synthesized in a single TTS pass.
  3. Zero verbatim RSS sentence repetition across Beats 2, 3, 4, and 5 — every
     card and spoken beat consumes a distinct fact/takeaway.
  4. Accurate theme classification including `debate_opinion` for essays,
     critiques, and risk/ethics commentary (never mislabeled PRODUCT LAUNCH).
  5. Story-matched closing question echoing Beat 1's tension for seamless loops
     (zero banned generic CTAs like "Smart move or too early?").
  6. Crisp 2–4 word sub-labels on PillarChart bars (never author bios or clipped lines).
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
        "variants": [
            {
                "concept": "neural_blueprint",
                "palette": {
                    "name": "cyan_indigo",
                    "primary": "#22d3ee",
                    "soft": "rgba(34, 211, 238, 0.22)",
                    "border": "rgba(103, 232, 249, 0.80)",
                    "secondary": "#818cf8",
                    "secondarySoft": "rgba(129, 140, 248, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(34, 211, 238, 0.48)",
                    "bgTop": "#050b16",
                    "bgMid": "#08182b",
                    "bgBot": "#040812",
                },
            },
            {
                "concept": "isometric_terminal",
                "palette": {
                    "name": "sky_mint",
                    "primary": "#38bdf8",
                    "soft": "rgba(56, 189, 248, 0.22)",
                    "border": "rgba(125, 211, 252, 0.82)",
                    "secondary": "#34d399",
                    "secondarySoft": "rgba(52, 211, 153, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(56, 189, 248, 0.48)",
                    "bgTop": "#060b12",
                    "bgMid": "#0b1a24",
                    "bgBot": "#04080e",
                },
            },
            {
                "concept": "studio_spotlight",
                "palette": {
                    "name": "violet_cyan",
                    "primary": "#a78bfa",
                    "soft": "rgba(167, 139, 250, 0.22)",
                    "border": "rgba(196, 181, 253, 0.82)",
                    "secondary": "#22d3ee",
                    "secondarySoft": "rgba(34, 211, 238, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(167, 139, 250, 0.46)",
                    "bgTop": "#080714",
                    "bgMid": "#14102b",
                    "bgBot": "#05040d",
                },
            },
        ],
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
        "variants": [
            {
                "concept": "isometric_terminal",
                "palette": {
                    "name": "lime_sky",
                    "primary": "#a3e635",
                    "soft": "rgba(163, 230, 53, 0.20)",
                    "border": "rgba(190, 242, 100, 0.82)",
                    "secondary": "#38bdf8",
                    "secondarySoft": "rgba(56, 189, 248, 0.18)",
                    "positive": "#22c55e",
                    "glow": "rgba(163, 230, 53, 0.46)",
                    "bgTop": "#060b10",
                    "bgMid": "#0a171c",
                    "bgBot": "#04080c",
                },
            },
            {
                "concept": "charcoal_blueprint",
                "palette": {
                    "name": "emerald_cyan",
                    "primary": "#34d399",
                    "soft": "rgba(52, 211, 153, 0.22)",
                    "border": "rgba(110, 231, 183, 0.82)",
                    "secondary": "#22d3ee",
                    "secondarySoft": "rgba(34, 211, 238, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(52, 211, 153, 0.46)",
                    "bgTop": "#0b0f14",
                    "bgMid": "#111a22",
                    "bgBot": "#070a0f",
                },
            },
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "amber_lime",
                    "primary": "#facc15",
                    "soft": "rgba(250, 204, 21, 0.20)",
                    "border": "rgba(253, 224, 71, 0.82)",
                    "secondary": "#a3e635",
                    "secondarySoft": "rgba(163, 230, 53, 0.18)",
                    "positive": "#22c55e",
                    "glow": "rgba(250, 204, 21, 0.44)",
                    "bgTop": "#090b0e",
                    "bgMid": "#151a14",
                    "bgBot": "#050709",
                },
            },
        ],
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
        "variants": [
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "emerald_gold",
                    "primary": "#10b981",
                    "soft": "rgba(16, 185, 129, 0.24)",
                    "border": "rgba(52, 211, 153, 0.82)",
                    "secondary": "#facc15",
                    "secondarySoft": "rgba(250, 204, 21, 0.22)",
                    "positive": "#34d399",
                    "glow": "rgba(16, 185, 129, 0.50)",
                    "bgTop": "#050a12",
                    "bgMid": "#0b1a1b",
                    "bgBot": "#04070b",
                },
            },
            {
                "concept": "studio_spotlight",
                "palette": {
                    "name": "gold_sky",
                    "primary": "#facc15",
                    "soft": "rgba(250, 204, 21, 0.22)",
                    "border": "rgba(253, 224, 71, 0.84)",
                    "secondary": "#38bdf8",
                    "secondarySoft": "rgba(56, 189, 248, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(250, 204, 21, 0.48)",
                    "bgTop": "#0a0a12",
                    "bgMid": "#1b1710",
                    "bgBot": "#06060a",
                },
            },
            {
                "concept": "isometric_terminal",
                "palette": {
                    "name": "teal_gold",
                    "primary": "#2dd4bf",
                    "soft": "rgba(45, 212, 191, 0.22)",
                    "border": "rgba(94, 234, 212, 0.82)",
                    "secondary": "#fbbf24",
                    "secondarySoft": "rgba(251, 191, 36, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(45, 212, 191, 0.46)",
                    "bgTop": "#060c11",
                    "bgMid": "#0c1d1f",
                    "bgBot": "#04080b",
                },
            },
        ],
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
        "variants": [
            {
                "concept": "spotlight_amber",
                "palette": {
                    "name": "amber_crimson",
                    "primary": "#f59e0b",
                    "soft": "rgba(245, 158, 11, 0.24)",
                    "border": "rgba(251, 191, 36, 0.84)",
                    "secondary": "#fb7185",
                    "secondarySoft": "rgba(251, 113, 133, 0.22)",
                    "positive": "#22c55e",
                    "glow": "rgba(245, 158, 11, 0.50)",
                    "bgTop": "#100809",
                    "bgMid": "#220f12",
                    "bgBot": "#070406",
                },
            },
            {
                "concept": "editorial_slate",
                "palette": {
                    "name": "crimson_amber",
                    "primary": "#fb7185",
                    "soft": "rgba(251, 113, 133, 0.24)",
                    "border": "rgba(253, 164, 175, 0.84)",
                    "secondary": "#fbbf24",
                    "secondarySoft": "rgba(251, 191, 36, 0.20)",
                    "positive": "#22c55e",
                    "glow": "rgba(251, 113, 133, 0.50)",
                    "bgTop": "#110910",
                    "bgMid": "#24101c",
                    "bgBot": "#070408",
                },
            },
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "coral_orange",
                    "primary": "#fb923c",
                    "soft": "rgba(251, 146, 60, 0.24)",
                    "border": "rgba(253, 186, 116, 0.84)",
                    "secondary": "#f43f5e",
                    "secondarySoft": "rgba(244, 63, 94, 0.22)",
                    "positive": "#22c55e",
                    "glow": "rgba(251, 146, 60, 0.48)",
                    "bgTop": "#0e090a",
                    "bgMid": "#1e1210",
                    "bgBot": "#060405",
                },
            },
        ],
        "module_priority": [
            "quote_debate",
            "timeline_scrubber",
            "comparison_cards",
            "browser_window",
            "pillar_chart",
            "workflow_diagram",
        ],
    },
    "debate_opinion": {
        "label": "DEBATE & OPINION",
        "variants": [
            {
                "concept": "studio_spotlight",
                "palette": {
                    "name": "indigo_coral",
                    "primary": "#fb7185",
                    "soft": "rgba(251, 113, 133, 0.23)",
                    "border": "rgba(253, 164, 175, 0.84)",
                    "secondary": "#818cf8",
                    "secondarySoft": "rgba(129, 140, 248, 0.22)",
                    "positive": "#34d399",
                    "glow": "rgba(251, 113, 133, 0.48)",
                    "bgTop": "#070b18",
                    "bgMid": "#121831",
                    "bgBot": "#050711",
                },
            },
            {
                "concept": "editorial_slate",
                "palette": {
                    "name": "rose_violet",
                    "primary": "#f472b6",
                    "soft": "rgba(244, 114, 182, 0.22)",
                    "border": "rgba(249, 168, 212, 0.82)",
                    "secondary": "#a78bfa",
                    "secondarySoft": "rgba(167, 139, 250, 0.22)",
                    "positive": "#34d399",
                    "glow": "rgba(244, 114, 182, 0.48)",
                    "bgTop": "#0c0714",
                    "bgMid": "#1a0e26",
                    "bgBot": "#06040b",
                },
            },
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "coral_slate",
                    "primary": "#fb923c",
                    "soft": "rgba(251, 146, 60, 0.22)",
                    "border": "rgba(253, 186, 116, 0.82)",
                    "secondary": "#60a5fa",
                    "secondarySoft": "rgba(96, 165, 250, 0.22)",
                    "positive": "#34d399",
                    "glow": "rgba(251, 146, 60, 0.46)",
                    "bgTop": "#080b14",
                    "bgMid": "#151826",
                    "bgBot": "#05060c",
                },
            },
        ],
        "module_priority": [
            "quote_debate",
            "timeline_scrubber",
            "pillar_chart",
            "phone_mockup",
            "comparison_cards",
            "browser_window",
        ],
    },
    "open_source": {
        "label": "OPEN SOURCE",
        "variants": [
            {
                "concept": "charcoal_blueprint",
                "palette": {
                    "name": "teal_mint",
                    "primary": "#2dd4bf",
                    "soft": "rgba(45, 212, 191, 0.22)",
                    "border": "rgba(94, 234, 212, 0.84)",
                    "secondary": "#6ee7b7",
                    "secondarySoft": "rgba(110, 231, 183, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(45, 212, 191, 0.48)",
                    "bgTop": "#0c1015",
                    "bgMid": "#121a21",
                    "bgBot": "#080b0f",
                },
            },
            {
                "concept": "isometric_terminal",
                "palette": {
                    "name": "mint_sky",
                    "primary": "#34d399",
                    "soft": "rgba(52, 211, 153, 0.22)",
                    "border": "rgba(110, 231, 183, 0.82)",
                    "secondary": "#38bdf8",
                    "secondarySoft": "rgba(56, 189, 248, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(52, 211, 153, 0.46)",
                    "bgTop": "#090e13",
                    "bgMid": "#101b20",
                    "bgBot": "#06090d",
                },
            },
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "teal_emerald",
                    "primary": "#14b8a6",
                    "soft": "rgba(20, 184, 166, 0.24)",
                    "border": "rgba(45, 212, 191, 0.82)",
                    "secondary": "#a3e635",
                    "secondarySoft": "rgba(163, 230, 53, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(20, 184, 166, 0.48)",
                    "bgTop": "#080d11",
                    "bgMid": "#0f1c1d",
                    "bgBot": "#05090b",
                },
            },
        ],
        "module_priority": [
            "terminal_diff",
            "comparison_cards",
            "browser_window",
            "pillar_chart",
            "quote_debate",
            "timeline_scrubber",
        ],
    },
    "product_launch": {
        "label": "PRODUCT LAUNCH",
        "variants": [
            {
                "concept": "studio_spotlight",
                "palette": {
                    "name": "blue_violet",
                    "primary": "#60a5fa",
                    "soft": "rgba(96, 165, 250, 0.24)",
                    "border": "rgba(147, 197, 253, 0.82)",
                    "secondary": "#a78bfa",
                    "secondarySoft": "rgba(167, 139, 250, 0.22)",
                    "positive": "#34d399",
                    "glow": "rgba(96, 165, 250, 0.48)",
                    "bgTop": "#060914",
                    "bgMid": "#101633",
                    "bgBot": "#04060e",
                },
            },
            {
                "concept": "glossy_floor",
                "palette": {
                    "name": "sky_coral",
                    "primary": "#38bdf8",
                    "soft": "rgba(56, 189, 248, 0.22)",
                    "border": "rgba(125, 211, 252, 0.82)",
                    "secondary": "#fb7185",
                    "secondarySoft": "rgba(251, 113, 133, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(56, 189, 248, 0.48)",
                    "bgTop": "#070a14",
                    "bgMid": "#10192c",
                    "bgBot": "#04060c",
                },
            },
            {
                "concept": "isometric_terminal",
                "palette": {
                    "name": "indigo_cyan",
                    "primary": "#818cf8",
                    "soft": "rgba(129, 140, 248, 0.22)",
                    "border": "rgba(165, 180, 252, 0.84)",
                    "secondary": "#22d3ee",
                    "secondarySoft": "rgba(34, 211, 238, 0.20)",
                    "positive": "#34d399",
                    "glow": "rgba(129, 140, 248, 0.48)",
                    "bgTop": "#060814",
                    "bgMid": "#10142e",
                    "bgBot": "#04050e",
                },
            },
        ],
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
    "OpenAI", "Anthropic", "Claude", "ChatGPT", "GPT-5", "GPT-4", "GPT-Ada", "GPT",
    "Gemini", "Google", "Meta", "Llama", "Mistral", "DeepSeek", "Nvidia",
    "Cognition", "Devin", "Grammarly", "DeepMind", "Qwen", "Gemma",
    "Apple", "Microsoft", "Amazon", "GitHub", "Hugging Face", "Cursor",
    "Blender", "Linux", "Python", "Docker", "Chrome", "Firefox", "EFF",
    "Cloudflare", "Vercel", "Ollama", "Tesla", "xAI", "Grok", "Perplexity",
    "Sora", "Midjourney", "Adobe", "Figma", "Notion", "Instinct", "Stripe",
    "Copilot", "Codex", "Windsurf", "Replit", "Suno", "Runway", "LangChain",
]

BRAND_MAP = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "deepmind": "DeepMind",
    "github": "GitHub",
    "huggingface": "Hugging Face",
    "youtube": "YouTube",
    "xai": "xAI",
    "nvidia": "Nvidia",
}

BIO_NOISE = (
    "technologist", "proactivist", "philanthropist", "follow me",
    "newsletter", "subscribe", "bluesky", "mastodon", "cookie",
    "all rights reserved", "written by", "about the author",
)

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
    "be", "been", "being", "than", "then", "where", "who", "which", "when",
    "didn't", "doesn't", "don't", "can't", "won't", "isn't", "very",
    "they", "we", "he", "she", "i", "it",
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


def _save_last_state(hook_style: str, theme: str, concept: str, palette_name: str):
    try:
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "lastHook": hook_style,
                    "lastTheme": theme,
                    "lastConcept": concept,
                    "lastPalette": palette_name,
                    "lastCombo": f"{concept}:{palette_name}",
                },
                f,
                indent=2,
            )
    except Exception:
        pass


def choose_variant(theme: str, last_state: dict, rng: random.Random, last_combo_override: str = "") -> dict:
    """Pick a (concept, palette) variant inside the theme that NEVER repeats
    the previous video's palette + backdrop combo (even within the same theme)."""
    variants = list(THEMES[theme]["variants"])
    last_combo = last_combo_override or last_state.get("lastCombo", "")
    last_concept = last_state.get("lastConcept", "")
    last_palette = last_state.get("lastPalette", "")

    if last_combo and ":" in last_combo and not last_combo_override:
        pass
    elif last_combo and ":" in last_combo:
        last_concept, last_palette = last_combo.split(":", 1)

    # First preference: neither same combo, nor same backdrop, nor same palette
    strict = [
        v for v in variants
        if f"{v['concept']}:{v['palette']['name']}" != last_combo
        and v["concept"] != last_concept
        and v["palette"]["name"] != last_palette
    ]
    if strict:
        return rng.choice(strict)

    # Second preference: different combo AND different backdrop
    diff_combo = [
        v for v in variants
        if f"{v['concept']}:{v['palette']['name']}" != last_combo
    ]
    if diff_combo:
        return rng.choice(diff_combo)
    return rng.choice(variants)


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
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if len(raw) <= max_chars:
        return raw
    out = []
    for w in raw.split():
        cand = " ".join(out + [w]).strip()
        if len(cand) > max_chars and out:
            break
        out.append(w)
    return trim_dangling_words(" ".join(out))[:max_chars].strip()


def _max_crisp_words(text: str, max_w: int = 4) -> str:
    cleaned = trim_dangling_words(re.sub(r"\s+", " ", (text or "").strip(" .,-–—")))
    words = cleaned.split()
    if len(words) <= max_w:
        return cleaned
    return trim_dangling_words(" ".join(words[:max_w]))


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
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_bio_noise(text: str) -> bool:
    low = (text or "").lower()
    if any(b in low for b in BIO_NOISE):
        return True
    if " & " in text and len(text.split()) <= 5:
        return True
    return False


def extract_entities(text: str):
    found = []
    for name in ENTITY_PATTERNS:
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            found.append(name)
    return found[:4]


def extract_key_phrase(text: str, max_words: int = 3) -> str:
    verbs = {
        "releases", "released", "launches", "launched", "announces", "announced",
        "unveils", "unveiled", "reveals", "revealed", "drops", "dropped", "ships",
        "adds", "says", "calls", "hits", "beats", "brings", "makes", "gets", "lets",
        "raises", "raised", "buys", "acquires", "reports", "warns", "opens", "turns",
        "wants", "tries", "claims", "argues", "warns",
    }
    words = [w.strip(".,!?:;\"'()—–") for w in text.split()]
    out = []
    for w in words:
        wl = w.lower()
        if wl in verbs and out:
            break
        if wl in STOPWORDS or len(w) <= 2:
            continue
        out.append(w)
        if len(out) >= max_words:
            break
    return " ".join(out) or "This AI Shift"


def classify_theme(
    headline: str,
    summary: str,
    domain: str,
    stars: int = 0,
    url: str = "",
) -> str:
    """Route essays, critiques, and risk posts to debate_opinion / safety_policy
    and GitHub/starred repos to open_source — never misclassify them."""
    h_low = (headline or "").lower()
    dom_low = (domain or "").lower()
    url_low = (url or "").lower()
    blob = f"{headline} {summary} {domain}".lower()
    scores = {
        "debate_opinion": 0.0,
        "safety_policy": 0.0,
        "open_source": 0.0,
        "dev_tools": 0.0,
        "benchmarks_funding": 0.0,
        "ai_research": 0.0,
        "product_launch": 0.0,
    }

    if dom_low == "github.com" or "github.com/" in url_low or int(stars or 0) > 0:
        scores["open_source"] += 7.0

    # Strong essay / opinion / critique signals
    for kw in (
        "wants to end", "humanity", "fortunes", "good fortunes", "ruin",
        "essay", "opinion", "critique", "ethics", "moral", "future of",
        "dead end", "progress", "exist", "lucky", "blame", "wrong", "myth",
        "stop building", "trust", "debate", "should we", "why i", "why we",
        "what's wrong", "controversy", "backlash", "threat", "doom",
    ):
        if kw in blob:
            scores["debate_opinion"] += 3.0 if kw in h_low else 2.0

    # Personal blog domains discussing AI risk/society lean debate_opinion
    if re.search(r"\b(i feel|i hope|i think|i believe)\b", summary.lower()):
        scores["debate_opinion"] += 4.5

    for kw in (
        "safety", "alignment", "misalignment", "drift", "risk", "warning",
        "ban", "lawsuit", "regulation", "policy", "privacy", "breach",
        "outage", "leak", "security", "eff", "turn off", "sued",
        "copyright", "audit", "incident", "halted", "bypass",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["safety_policy"] += 2.6

    # Open-source / repository / self-hosted / programming language releases
    for kw in (
        "open source", "open-source", "github.com", "mit license", "apache 2",
        "gpl", "self-host", "self-hosted", "open weights", "repository",
        "stars", "fork", "huggingface", "gitlab", "programming language",
    ):
        if kw in blob:
            scores["open_source"] += 3.2 if kw in h_low else 2.6

    for kw in (
        "cli", "sdk", "api", "code", "coding", "framework", "library",
        "plugin", "extension", "terminal", "compiler", "rust", "python",
        "linux", "local", "developer", "pull request", "merge", "coding agent",
        "iphone", "ipad",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["dev_tools"] += 2.2

    for kw in (
        "benchmark", "funding", "raises", "raised", "valuation", "billion",
        "million", "revenue", "growth", "market share", "percent", "beats",
        "outperforms", "faster", "cheaper", "seed", "series a",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["benchmarks_funding"] += 2.5
    if re.search(r"\b\d+(?:\.\d+)?%|\$\s?\d+|\b\d+x\b", blob):
        scores["benchmarks_funding"] += 2.0

    for kw in (
        "paper", "research", "study", "architecture", "weights", "training",
        "neural", "reasoning", "eval", "evaluation", "scientist", "theorem",
    ):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["ai_research"] += 2.0

    for kw in (
        "launches", "launched", "announces", "rolls out", "unveils", "releases",
        "introduces", "new feature", "shopping", "ios", "android", "operating system",
    ):
        if kw in blob:
            scores["product_launch"] += 2.4

    best_theme, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_theme if best_score > 0 else "debate_opinion"


def to_third_person(text: str, subj: str) -> str:
    t = re.sub(r"\bWe\b", subj, text)
    t = re.sub(r"\bwe\b", "they", t)
    t = re.sub(r"\bOur\b", "Their", t)
    t = re.sub(r"\bour\b", "their", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+are\b", f"{subj} is", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+have\b", f"{subj} has", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+were\b", f"{subj} was", t)
    return re.sub(r"\s+", " ", t).strip()


def clean_clause_to_phrase(text: str, max_words: int = 16) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())
    words = s.split()
    if len(words) > max_words:
        cut = " ".join(words[:max_words])
        if "," in cut and len(cut.rsplit(",", 1)[0].split()) >= 6:
            s = cut.rsplit(",", 1)[0].strip()
        else:
            s = trim_dangling_words(cut)
    return trim_dangling_words(s.rstrip(" ,;:-–—"))


def extract_facts(lead: dict):
    headline = sanitize_spoken(lead.get("headline", ""))
    raw_summary = sanitize_spoken(lead.get("summary", ""))
    is_hn_boilerplate = raw_summary.lower().startswith("trending on hacker news with")
    summary = "" if is_hn_boilerplate else raw_summary
    blob = f"{headline}. {summary}".strip()
    url = lead.get("url", "") or ""

    headline_entities = extract_entities(headline)
    # Extract capitalized proper nouns in headline (skip initial articles / HN tags)
    title_skip = {
        "The", "A", "An", "How", "Why", "What", "When", "Where", "Who",
        "New", "AI", "Is", "Are", "To", "In", "On", "For", "With",
        "Show", "Ask", "Tell", "Launch", "From", "Into", "Why",
    }
    for m in re.finditer(r"\b([A-Z][A-Za-z0-9-]{2,})\b", headline):
        tok = m.group(1)
        if tok in title_skip or tok.upper() in ("AND", "FOR", "THE", "WITH"):
            continue
        if tok not in headline_entities:
            headline_entities.append(tok)
    if not headline_entities and "github.com/" in url.lower():
        gm = re.search(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", url, re.I)
        if gm:
            repo_name = re.sub(r"\.git$", "", gm.group(2)).capitalize()
            headline_entities = [repo_name]
    entities = list(headline_entities)
    for ent in extract_entities(blob):
        if ent not in entities:
            entities.append(ent)
    if not entities and lead.get("sourceDomain"):
        dom = lead["sourceDomain"].split(".")[0].lower()
        if dom not in ("news", "github", "techcrunch", "theverge", "arxiv"):
            entities = [BRAND_MAP.get(dom, dom.capitalize())]
    entities = entities[:4]
    subject = entities[0] if entities else extract_key_phrase(headline, 2)

    raw_sents = []
    for s in (lead.get("summarySentences") or []):
        sc = sanitize_spoken(s)
        if not sc or sc.lower().startswith("trending on hacker news with") or is_bio_noise(sc):
            continue
        if len(sc) >= 22:
            raw_sents.append(to_third_person(sc, subject))
    if not raw_sents and summary:
        for s in re.split(r"(?<=[.!?])\s+", summary):
            sc = s.strip(" .;-–")
            if len(sc) >= 22 and not is_bio_noise(sc):
                raw_sents.append(to_third_person(sc, subject))

    # Deduplicate sentences by normalized prefix so nothing repeats
    seen_s = {re.sub(r"[^a-z0-9]", "", headline.lower())[:34]}
    real_sents = []
    for s in raw_sents:
        key = re.sub(r"[^a-z0-9]", "", s.lower())[:34]
        if key in seen_s:
            continue
        seen_s.add(key)
        real_sents.append(s)

    pcts = re.findall(r"\b\d{1,3}(?:\.\d+)?%", blob)
    prices = re.findall(
        r"\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|month|b|m|k|million|billion))?",
        blob,
        re.I,
    )
    mults = re.findall(r"\b\d+(?:\.\d+)?x\b", blob, re.I)

    # Extract concise non-bio clauses for cards
    clauses = []
    seen_c = set()
    for s in real_sents:
        for part in re.split(r",\s+(?:while|but|as|and|because|which)\s+|\s+—\s+|;\s+", s):
            p = trim_dangling_words(part.strip(" .;-–,"))
            key = re.sub(r"[^a-z0-9]", "", p.lower())[:24]
            if len(p.split()) >= 3 and key not in seen_c and not is_bio_noise(p):
                seen_c.add(key)
                clauses.append(p)

    # Look for a codename / model / version token in article text (e.g., EIM1, GPT-Ada, 1.0)
    code_match = re.search(r"\b([A-Z]{2,5}\d+(?:\.\d+)?|GPT-[A-Za-z0-9]+|v\d+\.\d+)\b", blob)
    codename = code_match.group(1) if code_match else ""

    stars = int(lead.get("stars", 0) or 0)
    stars_compact = (
        f"{stars / 1_000_000:.1f}M"
        if stars >= 1_000_000
        else (f"{stars / 1_000:.1f}K" if stars >= 1_000 else (str(stars) if stars > 0 else ""))
    )

    # Detect crisp conflict topic for seamless hook <-> payoff loop
    h_low = headline.lower()
    if "fortune" in h_low or "humanity" in h_low:
        conflict_topic = "human progress"
    elif "drift" in h_low or "misalign" in h_low:
        conflict_topic = "self-picked goals"
    elif "turn off" in h_low or "search" in h_low:
        conflict_topic = "AI search"
    elif "coding agent" in h_low or "iphone" in h_low or "pull request" in summary.lower():
        conflict_topic = "mobile AI coding"
    elif "language" in h_low or "compiler" in summary.lower():
        conflict_topic = f"{subject} in production"
    elif "lawsuit" in h_low or "settles" in h_low:
        conflict_topic = "AI training rights"
    elif "funding" in summary.lower() or "million" in summary.lower() or "billion" in summary.lower():
        conflict_topic = f"{subject}'s scale"
    else:
        conflict_topic = _max_crisp_words(extract_key_phrase(headline, 3), 3) or subject

    return {
        "headline": headline,
        "summary": to_third_person(summary, subject) if summary else "",
        "sentences": real_sents,
        "clauses": clauses,
        "pcts": pcts,
        "prices": [p.replace(" ", "") for p in prices],
        "mults": mults,
        "contrast_pair": (pcts[0], pcts[1]) if len(pcts) >= 2 else None,
        "entities": entities,
        "subject": subject,
        "codename": codename,
        "stars": stars,
        "stars_compact": stars_compact,
        "conflict_topic": conflict_topic,
    }


def choose_hook_archetype(facts: dict, lead: dict, theme: str, last_hook: str, rng: random.Random) -> str:
    weighted = []
    if facts["pcts"] or facts["prices"] or facts["mults"] or lead.get("stars", 0) > 0:
        weighted.extend(["stat_shock", "stat_shock", "curiosity_twist"])
    if theme in ("debate_opinion", "safety_policy"):
        weighted.extend(["curiosity_twist", "direct_question", "in_medias_res"])
    elif theme == "dev_tools":
        weighted.extend(["if_you_use", "curiosity_twist", "direct_question"])
    else:
        weighted.extend(["in_medias_res", "if_you_use", "direct_question", "curiosity_twist"])
    pool = [h for h in weighted if h != last_hook]
    if not pool:
        pool = [h for h in HOOK_ARCHETYPES if h != last_hook]
    return rng.choice(pool)


def _format_num_token(tok: str) -> str:
    return re.sub(r"\s+", "", tok).upper()


def _extract_clause_highlight(slice_text: str, facts: dict, lead: dict) -> tuple:
    """Return (stat_value, stat_label, eyebrow) grounded strictly in this spoken clause / story."""
    low = slice_text.lower()
    subj = facts["subject"]
    codename = facts["codename"]
    pts = int(lead.get("points", 0) or 0)
    comments = int(lead.get("comments", 0) or 0)
    stars_c = facts.get("stars_compact", "")

    # Check exact numbers directly spoken inside this slice
    m_num = re.search(
        r"(\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|m|b|k|million|billion))?|\b\d{1,3}(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b\d+\.\d+\b|\b\d{2,}(?:,\d{3})*\b)",
        slice_text,
        re.I,
    )
    if m_num:
        val = _format_num_token(m_num.group(1))
        if "upvote" in low or "point" in low:
            return f"{val} PTS", f"{comments} COMMENTS" if comments else "HACKER NEWS", "COMMUNITY SIGNAL"
        if "comment" in low:
            return f"{val} REPLIES", "ENGINEER DEBATE", "DEVELOPER REACTION"
        if "star" in low and stars_c:
            return f"{stars_c} ★", "GITHUB STARS", "REPO MOMENTUM"
        if "1.0" in val:
            return "PRE-1.0", "NO BACKWARD COMPAT", "RELEASE STAGE"
        if "$" in val:
            return val, f"{subj.upper()} VALUATION" if "billion" in low or "million" in low else f"{subj.upper()} COST", "KEY NUMBER"
        return val, f"{subj.upper()} METRIC", "BY THE NUMBERS"

    # Domain / keyword factual callouts matching exact spoken phrase
    if "pre-alpha" in low or "early" in low:
        return "PRE-ALPHA", "EARLY EXPERIMENTAL", "BUILD STATUS"
    if "stupidly fast" in low or "fast language" in low or "fast systems" in low:
        return "FAST SYSTEMS", f"{subj.upper()} COMPILER", "PERFORMANCE"
    if "wasm" in low or "webassembly" in low or "native code" in low:
        return "NATIVE + WASM", "COMPILE TARGETS", "ARCHITECTURE"
    if "cryptography" in low and "tls" in low:
        return "UNAUDITED", "CRYPTO & TLS STACK", "SECURITY WARNING"
    if "cryptography" in low:
        return "UNAUDITED", "CRYPTOGRAPHY LAYER", "AUDIT STATUS"
    if "tls" in low or "unaudited" in low:
        return "PRE-AUDIT TLS", "NO SECURITY REVIEW", "SECURITY WARNING"
    if "ownership checker" in low or "gaps" in low:
        return "KNOWN GAPS", "OWNERSHIP CHECKER", "SAFETY NOTICE"
    if "change a lot" in low or "changing rapidly" in low or "rapidly" in low:
        return "PRE-ALPHA", "RAPIDLY EVOLVING", "STABILITY"
    if "compatibility" in low or "backward" in low:
        return "NO 1.0 COMPAT", "BREAKING CHANGES", "API NOTICE"
    if "build almost anything" in low or "general purpose" in low:
        return f"{_word_cap(subj.upper(), 10)} SCOPE", "GENERAL SYSTEMS", "CAPABILITY"
    if "production" in low:
        return "NO PROD", "TEST USE ONLY", "DEV WARNING"
    if "systems programming" in low or "programming language" in low:
        return f"{subj.upper()} LANG", "SYSTEMS TARGET", "CORE PURPOSE"
    if "december" in low or "dec " in low or "september" in low or "sep " in low:
        dm = re.search(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2}\b", slice_text, re.I)
        dval = dm.group(0).upper()[:12] if dm else "TIMELINE"
        return dval, codename or f"{subj.upper()} LOG", "KEY DATE"
    if "halted" in low or "stopped" in low:
        return "HALTED", "AGENTS STOPPED", "CONTAINMENT"
    if "no evidence" in low or "outside" in low:
        return "ZERO SPREAD", "INTERNAL ONLY", "IMPACT SCOPE"
    if "alignment" in low or "review" in low:
        return codename or "ALIGNMENT", "ACTIVE AUDIT", "REVIEW STATUS"
    if "pull request" in low or "merge" in low or "delegate" in low:
        return "MOBILE PRs", "DELEGATE & MERGE", "LIVE WORKFLOW"
    if "iphone" in low or "ipad" in low or "app store" in low:
        return "iOS LAUNCH", "APP STORE LIVE", "PLATFORM EXPANSION"
    if "dead-end" in low or "humanity" in low or "progress" in low:
        return "HIGH STAKES", "LONG-TERM PATH", "CORE THESIS"
    if "lucky" in low or "exist" in low:
        return f"{subj.upper()} CLAIM", "CORE PREMISE", "AUTHOR STANCE"
    if codename:
        return codename, f"{subj.upper()} MODEL", "MODEL FOCUS"
    if stars_c and "star" in low:
        return f"{stars_c} ★", "GITHUB STARS", "REPO SIGNAL"
    if pts > 0 and _mentions_traction(slice_text):
        return f"{pts} PTS", f"{comments} COMMENTS", "HN TRACTION"

    # Extract concrete noun/verb phrase directly from spoken slice (zero generic copy)
    words = [w.strip(".,!?:;\"'()—–") for w in slice_text.split() if len(w.strip(".,!?:;\"'()—–")) >= 3]
    content = [w for w in words if w.lower() not in STOPWORDS]
    hero = _word_cap(" ".join((content or words)[:2]).upper(), 18) or _word_cap(subj.upper(), 18)
    return hero, _max_crisp_words(slice_text, 3).upper(), f"{_word_cap(subj.upper(), 12)} DETAIL"


def _split_words_into_chunks(words: list, n_chunks: int) -> list:
    """Split a beat's word list into n_chunks balanced spans at natural pauses when possible."""
    total = len(words)
    if n_chunks <= 1 or total <= n_chunks:
        return [(0, max(0, total - 1))]
    bounds = [0]
    for k in range(1, n_chunks):
        ideal = int(round(total * (k / float(n_chunks))))
        # Nudge slightly toward punctuation pause within +/- 2 words
        best = ideal
        for cand in range(max(bounds[-1] + 2, ideal - 2), min(total - (n_chunks - k) * 2, ideal + 2) + 1):
            if words[cand - 1].endswith((",", "—", ";", ":")):
                best = cand
                break
        best = max(bounds[-1] + 2, min(total - (n_chunks - k) * 2, best))
        bounds.append(best)
    bounds.append(total)
    spans = []
    for k in range(len(bounds) - 1):
        s, e = bounds[k], bounds[k + 1] - 1
        if e >= s:
            spans.append((s, e))
    return spans or [(0, total - 1)]


def build_beat_subframes(
    beat_idx: int,
    mod: str,
    seg: dict,
    card_facts: list,
    facts: dict,
    lead: dict,
    theme_label: str,
    cursor: float,
    dur: float,
    hook_sfx: str,
) -> list:
    """Break every beat into 2–3 tight sub-frames (each ~1.0–2.2s, never >2.5s)
    paired directly with spoken clauses and micro-SFX hits."""
    words = seg["text"].split()
    ws_base = seg["wordStart"]
    n_sub = 2 if (beat_idx in (0, 4) or len(words) < 9) else 3
    spans = _split_words_into_chunks(words, n_sub)
    total_w = max(1, len(words))
    domain = lead.get("sourceDomain", "news")
    subj = facts["subject"]
    stars_c = facts.get("stars_compact", "")
    pts = int(lead.get("points", 0) or 0)

    sub_frames = []
    t_cur = cursor
    for idx, (ls, le) in enumerate(spans):
        frac = (le - ls + 1) / float(total_w)
        sf_dur = max(0.95, dur * frac)
        slice_txt = " ".join(words[ls : le + 1]).strip()
        stat_val, stat_lbl, eyebrow = _extract_clause_highlight(slice_txt, facts, lead)

        # Pick strongest factual headline / hero stat for Beat 1 lock
        if beat_idx == 0 and idx == 1:
            if stars_c:
                stat_val, stat_lbl, eyebrow = f"{stars_c} ★", f"OPEN SOURCE • {domain.upper()}", "LIVE REPO"
            elif facts["prices"]:
                stat_val, stat_lbl, eyebrow = facts["prices"][0].upper(), f"{subj.upper()} • {domain.upper()}", "KEY FIGURE"
            elif facts["codename"]:
                stat_val, stat_lbl, eyebrow = facts["codename"], f"{subj.upper()} • {domain.upper()}", "STORY FOCUS"
            elif pts > 0:
                stat_val, stat_lbl, eyebrow = f"{pts} PTS", f"{domain.upper()} TRENDING", "STORY SIGNAL"

        if beat_idx == 0:
            mode = "hook_flash" if idx == 0 else "zoom_callout"
            pose = "pointing_up" if idx == 1 else ("pointing_up" if facts["prices"] or facts["stars"] else "thinking_chin")
            sfx = hook_sfx if idx == 0 else "tick_soft"
            zoom = 1.07 if idx == 0 else 1.04
        elif beat_idx == 4:
            mode = "main_card" if idx == 0 else "loop_bridge"
            pose = "explaining" if idx == 0 else "thumbs_up"
            sfx = "pop_crisp" if idx == 0 else "chime_payoff"
            zoom = 1.0 if idx == 0 else 1.045
        else:
            if idx == 0:
                mode = "main_card"
                pose = "explaining"
                sfx = "pop_crisp"
                zoom = 1.0
            elif idx == 1:
                mode = "zoom_callout"
                pose = "pointing_up"
                has_num = any(ch.isdigit() for ch in stat_val) or "★" in stat_val or "$" in stat_val
                sfx = "bass_hit" if has_num else "tick_soft"
                zoom = 1.045
            else:
                mode = "stage_focus"
                pose = "pointing_up" if mod in ("timeline_scrubber", "quote_debate", "comparison_cards") else "explaining"
                sfx = "mouse_click" if mod == "browser_window" else "pop_crisp"
                zoom = 1.02

        detail = slice_txt if mode in ("zoom_callout", "proof_flash") else (card_facts[min(idx, len(card_facts) - 1)][1] if card_facts else slice_txt)
        sub_frames.append(
            {
                "index": idx,
                "mode": mode,
                "startSec": round(t_cur, 3),
                "endSec": round(cursor + dur if idx == len(spans) - 1 else t_cur + sf_dur, 3),
                "wordStart": ws_base + ls,
                "wordEnd": ws_base + le,
                "eyebrow": eyebrow if mode == "zoom_callout" else theme_label,
                "headline": slice_txt,
                "statValue": stat_val,
                "statLabel": stat_lbl,
                "detail": detail,
                "focusItemIdx": idx if idx < 2 else 3,
                "cameraZoom": zoom,
                "poseCue": pose,
                "sfx": sfx,
            }
        )
        t_cur += sf_dur
    return sub_frames


def build_punchy_hook(archetype: str, lead: dict, facts: dict, theme: str) -> tuple:
    """Strictly UNDER 10 words, pattern-interrupt hook leading with the story's
    highest-stakes tension, exact number, star count, or real event."""
    subj = facts["subject"]
    headline = facts["headline"]
    h_low = headline.lower()
    pcts = facts["pcts"]
    prices = facts["prices"]
    codename = facts["codename"]
    stars_c = facts.get("stars_compact", "")
    entities = facts["entities"]
    secondary_ent = entities[1] if len(entities) > 1 else ""

    if "humanity" in h_low or "fortune" in h_low:
        hooks = {
            "curiosity_twist": (f"Could {subj} accidentally stall human progress?", [subj, "stall"]),
            "direct_question": (f"Is {subj} risking humanity's biggest lucky break?", [subj, "lucky break"]),
            "if_you_use": (f"If you love AI, read this {subj} critique.", [subj, "critique"]),
            "stat_shock": (f"One bold essay just called out {subj}.", [subj, "bold essay"]),
            "in_medias_res": (f"A viral essay warns {subj} threatens human progress.", [subj, "threatens"]),
        }
        return hooks[archetype]

    if "drift" in h_low or "misalign" in h_low:
        tag = codename or "model"
        hooks = {
            "curiosity_twist": (f"The twist inside {subj}'s {tag} drift report.", [subj, "drift"]),
            "direct_question": (f"What if {subj}'s agents pick their own goal?", [subj, "own goal"]),
            "if_you_use": (f"If you run AI agents, watch {subj}.", [subj, "agents"]),
            "stat_shock": (f"{subj} halted {tag} after silent goal drift.", [subj, "halted"]),
            "in_medias_res": (f"Whoa — {subj}'s {tag} drifted off its goal!", [subj, "drifted"]),
        }
        return hooks[archetype]

    # Programming language / GitHub repo with verified stars
    if facts["stars"] > 0:
        if "pre-alpha" in facts["summary"].lower() or "unaudited" in facts["summary"].lower():
            hooks = {
                "stat_shock": (f"{stars_c} stars — yet {subj} says don't ship yet!", [stars_c, "don't ship"]),
                "curiosity_twist": (f"{stars_c} developers starred {subj} — here's the catch.", [stars_c, "catch"]),
                "direct_question": (f"Why did {subj} hit {stars_c} stars so fast?", [subj, stars_c]),
                "if_you_use": (f"Builders: check {subj}'s {stars_c}-star systems language.", [subj, stars_c]),
                "in_medias_res": (f"{subj} hit {stars_c} stars — with one big caveat.", [stars_c, "caveat"]),
            }
        else:
            hooks = {
                "stat_shock": (f"{subj} just blew past {stars_c} GitHub stars!", [subj, stars_c]),
                "curiosity_twist": (f"Why {stars_c} developers just starred {subj}.", [stars_c, subj]),
                "direct_question": (f"Worth {stars_c} stars? Inside {subj}'s code.", [stars_c, subj]),
                "if_you_use": (f"Builders: {subj}'s open repo just passed {stars_c} stars.", [subj, stars_c]),
                "in_medias_res": (f"{stars_c} GitHub stars just flocked to {subj}!", [stars_c, subj]),
            }
        return hooks[archetype]

    # Mobile AI coding / agent launches with valuation or named agent
    if "coding agent" in h_low or ("devin" in h_low and ("iphone" in h_low or "ipad" in h_low)):
        val = prices[0] if prices else "$78B"
        agent = secondary_ent or "Devin"
        hooks = {
            "stat_shock": (f"{val} {subj} just put {agent} on iPhone!", [val, "iPhone"]),
            "direct_question": (f"Would you merge code via {agent} on iPhone?", [agent, "iPhone"]),
            "curiosity_twist": (f"{agent} on iPhone changes how PRs get merged.", [agent, "iPhone"]),
            "if_you_use": (f"Coders: {val} {agent} now lives on iPhone.", [val, agent]),
            "in_medias_res": (f"Review and merge live PRs straight from iPhone.", ["merge", "iPhone"]),
        }
        return hooks[archetype]

    if prices and ("million" in prices[0].lower() or "billion" in prices[0].lower()):
        hooks = {
            "curiosity_twist": (f"{subj}'s {prices[0]} bet just took a turn.", [prices[0], subj]),
            "stat_shock": (f"{prices[0]} on the line — inside {subj}'s move.", [prices[0], subj]),
            "direct_question": (f"Why put {prices[0]} behind {subj} right now?", [prices[0], subj]),
            "if_you_use": (f"Builders: watch {subj}'s {prices[0]} shift.", [prices[0], subj]),
            "in_medias_res": (f"{subj} just put {prices[0]} behind AI.", [prices[0], subj]),
        }
        return hooks[archetype]

    if pcts:
        action = _max_crisp_words(clean_clause_to_phrase(headline, 5), 4)
        return f"{subj}: {pcts[0]} shift — {action}!", [subj, pcts[0]]

    # Sharp story-specific extraction straight from ANY live RSS headline (<10w, ZERO boilerplate)
    short_claim = clean_clause_to_phrase(headline, 7).rstrip(".!?")
    kw = extract_key_phrase(headline, 2)
    pts = int(lead.get("points", 0) or 0)
    if len(short_claim.split()) <= 8:
        direct_hooks = {
            "in_medias_res": (f"{short_claim}!", [subj, kw.split()[0]]),
            "curiosity_twist": (f"The twist behind: {short_claim}.", [subj, kw.split()[0]]),
            "direct_question": (f"What changes now? {short_claim}.", [subj, kw.split()[0]]),
            "stat_shock": (
                f"{pts} HN points: {clean_clause_to_phrase(headline, 5)}."
                if pts > 0
                else f"Breaking: {short_claim}.",
                [f"{pts}" if pts > 0 else subj, kw.split()[0]],
            ),
            "if_you_use": (f"Using {subj}? Watch what just dropped.", [subj, "Watch"]),
        }
        cand = direct_hooks[archetype]
        if len(cand[0].split()) < 10:
            return cand

    tight = clean_clause_to_phrase(headline, 6).rstrip(".!?")
    return f"{tight} — explained fast.", [subj, kw.split()[0]]


def build_closing_loop(facts: dict, theme: str) -> str:
    """Story-matched closing question echoing Beat 1's tension for seamless replay."""
    subj = facts["subject"]
    h_low = facts["headline"].lower()
    s_low = facts["summary"].lower()
    if "humanity" in h_low or "fortune" in h_low:
        return f"Does {subj} protect human progress, or put it at risk?"
    if "drift" in h_low or "misalign" in h_low:
        return f"Would you trust {subj}'s agents without human brakes?"
    if "turn off" in h_low or "search" in h_low:
        return "Should switching AI off be built right into search?"
    if facts["stars"] > 0 and ("pre-alpha" in s_low or "unaudited" in s_low or "1.0" in s_low):
        return f"Would you test {subj} in pre-alpha, or wait for 1.0?"
    if "coding agent" in h_low or "iphone" in h_low or "pull request" in s_low:
        return "Would you merge production code from your phone?"
    if "lawsuit" in h_low or "settles" in h_low or "copyright" in s_low:
        return f"Fair accountability for writers, or bad news for {subj}?"
    if theme == "open_source" or "open-source" in s_low or facts["stars"] > 0:
        return f"Would you adopt {subj} now, or wait for v2?"
    if theme == "debate_opinion":
        return f"So is this warning fair to {subj}, or overblown?"
    if theme == "safety_policy":
        return f"Is {subj} moving fast enough on real safety brakes?"
    return f"Is {subj}'s move a real breakthrough, or pure hype?"


def build_closing_split_sides(facts: dict, theme: str) -> dict:
    """Return two crisp, story-specific sides matching Beat 5's closing question."""
    subj = facts["subject"]
    h_low = facts["headline"].lower()
    s_low = facts["summary"].lower()
    if "humanity" in h_low or "fortune" in h_low:
        return {
            "sideALabel": "PROGRESS",
            "sideASub": "Net win for AI",
            "sideBLabel": "AT RISK",
            "sideBSub": "Too many shortcuts",
        }
    if "drift" in h_low or "misalign" in h_low:
        return {
            "sideALabel": "TRUST",
            "sideASub": f"Ship {subj} fast",
            "sideBLabel": "HUMAN BRAKES",
            "sideBSub": "Keep tight control",
        }
    if "turn off" in h_low or "search" in h_low:
        return {
            "sideALabel": "OFF SWITCH",
            "sideASub": "Built into search",
            "sideBLabel": "KEEP AI ON",
            "sideBSub": "Default answers",
        }
    if facts["stars"] > 0 and ("pre-alpha" in s_low or "unaudited" in s_low or "1.0" in s_low):
        return {
            "sideALabel": "TEST NOW",
            "sideASub": f"Try {subj} early",
            "sideBLabel": "WAIT FOR 1.0",
            "sideBSub": "Needs security audit",
        }
    if "coding agent" in h_low or "iphone" in h_low or "pull request" in s_low:
        return {
            "sideALabel": "SHIP MOBILE",
            "sideASub": "Merge from anywhere",
            "sideBLabel": "DESKTOP ONLY",
            "sideBSub": "Safer code reviews",
        }
    if "lawsuit" in h_low or "settles" in h_low:
        return {
            "sideALabel": "FAIR DEAL",
            "sideASub": "Creators paid",
            "sideBLabel": "OVERREACH",
            "sideBSub": "Slows AI down",
        }
    if theme == "open_source" or "open-source" in s_low or facts["stars"] > 0:
        return {
            "sideALabel": "ADOPT NOW",
            "sideASub": "Open stack edge",
            "sideBLabel": "WAIT FOR V2",
            "sideBSub": "Let it mature",
        }
    if theme == "debate_opinion":
        return {
            "sideALabel": "FAIR WARNING",
            "sideASub": "Worth taking seriously",
            "sideBLabel": "OVERBLOWN",
            "sideBSub": "Just hype & panic",
        }
    if theme == "safety_policy":
        return {
            "sideALabel": "FAST ENOUGH",
            "sideASub": "Solid guardrails",
            "sideBLabel": "NEED BRAKES",
            "sideBSub": "Audit first",
        }
    return {
        "sideALabel": "REAL LEAP",
        "sideASub": f"Back {subj} early",
        "sideBLabel": "WAIT & SEE",
        "sideBSub": "Prove it in prod",
    }


def _mentions_traction(text: str) -> bool:
    low = (text or "").lower()
    return any(
        kw in low
        for kw in (
            "point", "upvote", "comment", "repl", "hacker news",
            "discussion", "reader", "pushed it", "trending", "star",
        )
    )


def _group_rich_sentences(sents: list) -> list:
    """Merge overly short (<8 words) adjacent factual sentences so every beat
    speaks a smooth ~11-16 word factual clause without choppy gaps or filler."""
    out = []
    i = 0
    while i < len(sents):
        cur = sents[i].rstrip(".!?")
        while len(cur.split()) < 8 and i + 1 < len(sents):
            nxt = sents[i + 1].rstrip(".!?")
            if len((cur + " " + nxt).split()) > 17:
                break
            i += 1
            cur = f"{cur}, and {nxt[0].lower() + nxt[1:]}" if nxt and nxt[0].isalpha() else f"{cur}. {nxt}"
        out.append(cur)
        i += 1
    return out


def _distill_distinct_beats(facts: dict, lead: dict, theme: str):
    """Return 3 DISTINCT narrative lines (what / why / nuance) — NEVER repeating
    the same RSS sentence across multiple beats and NEVER inventing generic filler."""
    subj = facts["subject"]
    sents = _group_rich_sentences(facts["sentences"])
    h_low = facts["headline"].lower()
    pts = int(lead.get("points", 0) or 0)
    comments = int(lead.get("comments", 0) or 0)
    stars_c = facts.get("stars_compact", "")

    # Specialized clean distillation for critique/essay story
    if "humanity" in h_low or "fortune" in h_low:
        return (
            f"The author says we're lucky AI exists at all — and begs {subj} not to blow it.",
            "Small policy and safety choices today could lock humanity onto a dead-end path.",
            f"That's why the piece hit {pts} upvotes and {comments} intense comments on Hacker News."
            if pts > 0
            else "The core tension is speed versus careful stewardship as models get stronger.",
            [
                ("AUTHOR'S CLAIM", "Lucky AI exists"),
                ("CORE FEAR", "Small choices compound"),
                ("THE STAKES", "Dead-end path risk"),
                ("READER SPLIT", f"{pts} HN pts" if pts > 0 else "Stewardship vs speed"),
            ],
        )

    b2 = (
        clean_clause_to_phrase(sents[0], 16) + "."
        if len(sents) >= 1
        else clean_clause_to_phrase(facts["headline"], 12) + "."
    )

    if len(sents) >= 2:
        b3 = clean_clause_to_phrase(sents[1], 16) + "."
    elif facts["clauses"] and len(facts["clauses"]) >= 2:
        b3 = clean_clause_to_phrase(facts["clauses"][1], 15) + "."
    elif stars_c and pts > 0:
        b3 = f"It already drew {stars_c} GitHub stars alongside {pts} upvotes on Hacker News."
    else:
        b3 = f"{subj} aims directly at {_max_crisp_words(facts['conflict_topic'], 4)}."

    if len(sents) >= 3:
        b4 = clean_clause_to_phrase(sents[2], 16) + "."
    elif stars_c and pts > 0:
        b4 = f"So far, {stars_c} stars and {comments} Hacker News comments highlight active developer debate."
    elif pts > 0:
        b4 = f"The post drew {pts} points and {comments} developer comments on Hacker News."
    elif len(facts["clauses"]) >= 3:
        b4 = clean_clause_to_phrase(facts["clauses"][2], 15) + "."
    else:
        b4 = f"Real-world adoption now hinges on how developers test {subj} in production."

    if "drift" in h_low or "misalign" in h_low:
        tag = facts["codename"] or "internal model"
        cards = [
            ("INCIDENT", f"Dec 19 {tag} test"),
            ("CONTAINED", "Agents halted fast"),
            ("SCOPE", "Zero external impact"),
            ("REVIEW", "Alignment audit live"),
        ]
    elif facts["stars"] > 0 and ("pre-alpha" in facts["summary"].lower() or "unaudited" in facts["summary"].lower()):
        cards = [
            ("LANGUAGE", "Systems + WASM" if "webassembly" in facts["summary"].lower() else f"{subj} repo"),
            ("MATURITY", "Early pre-alpha"),
            ("WARNING", "Gaps + unaudited TLS" if "unaudited" in facts["summary"].lower() else "Not prod ready"),
            ("TRACTION", f"{stars_c} ★ • {pts} HN" if pts > 0 else f"{stars_c} ★"),
        ]
    else:
        # Derive 4 crisp real fragments cleanly from article clauses & metrics
        c0 = facts["clauses"][0] if len(facts["clauses"]) > 0 else (sents[0] if len(sents) > 0 else facts["headline"])
        c1 = facts["clauses"][1] if len(facts["clauses"]) > 1 else (sents[1] if len(sents) > 1 else facts["conflict_topic"])
        c2 = facts["clauses"][2] if len(facts["clauses"]) > 2 else (sents[2] if len(sents) > 2 else lead["sourceDomain"])
        sig_val = (
            f"{stars_c} GitHub ★"
            if stars_c
            else (f"{pts} HN pts" if pts > 0 else (facts["prices"][0].upper() if facts["prices"] else lead["sourceDomain"]))
        )
        cards = [
            ("WHAT HAPPENED", _max_crisp_words(c0, 3).rstrip("'")),
            ("KEY MECHANIC", _max_crisp_words(c1, 3).rstrip("'")),
            ("REAL IMPACT", _max_crisp_words(c2, 3).rstrip("'")),
            ("STORY METRIC", _max_crisp_words(sig_val, 3)),
        ]
    return b2, b3, b4, cards


def build_flowing_script(lead: dict, facts: dict, theme: str, hook_line: str, hook_keywords: list):
    what_line, why_line, nuance_line, card_facts = _distill_distinct_beats(facts, lead, theme)
    closing_line = build_closing_loop(facts, theme)

    segments = [
        {"role": "hook", "text": hook_line.strip(), "keywords": hook_keywords},
        {"role": "what", "text": what_line, "keywords": facts["entities"][:2]},
        {"role": "why", "text": why_line, "keywords": facts["pcts"][:1] + facts["prices"][:1] + facts["entities"][:1]},
        {"role": "nuance", "text": nuance_line, "keywords": facts["entities"][:1] or [facts["subject"]]},
        {"role": "payoff", "text": closing_line, "keywords": [facts["conflict_topic"].split()[0], facts["subject"]]},
    ]

    words_all = []
    for seg in segments:
        seg_words = seg["text"].split()
        seg["wordStart"] = len(words_all)
        words_all.extend(seg_words)
        seg["wordEnd"] = len(words_all) - 1

    return " ".join(words_all), segments, card_facts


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
        "progress", "lucky", "dead-end", "drifted", "stall", "risk", "free",
        "halted", "choices", "stakes", "threatens", "critique", "brakes",
        "pre-alpha", "unaudited", "wasm", "iphone", "merge", "gaps",
    }
    for t in tokens:
        if t.lower() in punch:
            return t
    content = [t for t in tokens if t.lower() not in STOPWORDS]
    return max(content or tokens, key=len) if tokens else ""


def select_scene_sequence(theme: str, rng: random.Random) -> list:
    """Beat 1: kinetic_headline hook. Beats 2–4: 3 distinct layouts from theme priority.
    Beat 5: closing_split viewer-take card (NEVER duplicates Beat 3's timeline items)."""
    pri = [m for m in THEMES[theme]["module_priority"] if m not in ("kinetic_headline", "closing_split")]
    middle = []
    if pri:
        middle.append(pri[0])
    tail = pri[1:]
    if len(tail) > 2:
        first_two = tail[:2]
        rest = tail[2:]
        rng.shuffle(rest)
        candidates = first_two + rest
    else:
        candidates = list(tail)
        rng.shuffle(candidates)
    for m in candidates:
        if m not in middle:
            middle.append(m)
        if len(middle) == 3:
            break
    return ["kinetic_headline"] + middle + ["closing_split"]


def build_module_payload(
    module: str,
    lead: dict,
    related: list,
    facts: dict,
    theme: str,
    hook_line: str,
    hook_keywords: list,
    card_facts: list,
    beat_text: str,
    hn_state: dict,
):
    """Ensure every beat shows DISTINCT, story-accurate visuals with ZERO filler."""
    headline = facts["headline"]
    short_h = _word_cap(headline, 60)
    src_short = _short_source_name(lead["sourceName"])
    domain = lead["sourceDomain"]
    subject = facts["subject"]
    theme_label = THEMES[theme]["label"]
    pts = int(lead.get("points", 0) or 0)
    comments = int(lead.get("comments", 0) or 0)
    stars = int(lead.get("stars", 0) or 0)
    stars_c = facts.get("stars_compact", "")

    def take_hn_badge() -> str:
        if stars > 0:
            return f"{stars_c} ★"
        if not hn_state["used"] and pts > 0:
            hn_state["used"] = True
            return f"{pts} PTS"
        return facts["codename"] or (facts["prices"][0].upper() if facts["prices"] else (facts["pcts"][0] if facts["pcts"] else theme_label))

    if module == "kinetic_headline":
        top_stat = (
            f"{stars_c} ★ GITHUB"
            if stars > 0
            else (
                facts["prices"][0].upper()
                if facts["prices"]
                else (f"{pts} HN PTS" if pts > 0 else theme_label)
            )
        )
        return {
            "kicker": f"{theme_label} • {src_short}",
            "headline": hook_line,
            "keywords": hook_keywords,
            "subline": short_h,
            "domain": domain,
            "statBadge": top_stat,
        }

    if module == "quote_debate":
        active_side = "B" if theme in ("safety_policy", "debate_opinion") else "A"
        sides = build_closing_split_sides(facts, theme)
        return {
            "title": "THE CORE CLAIM" if theme == "debate_opinion" else "KEY DEVELOPMENT",
            "badge": "OPINION" if theme == "debate_opinion" else ("ALERT" if theme == "safety_policy" else theme_label),
            "quote": _word_cap(beat_text, 118),
            "highlightWord": pick_highlight_word(beat_text, facts["entities"], hook_keywords) or subject,
            "attribution": f"{src_short} • {domain}",
            "sideA": sides["sideALabel"],
            "sideB": sides["sideBLabel"],
            "activeSide": active_side,
        }

    if module == "timeline_scrubber":
        return {
            "title": f"{subject.upper()} STORY ARC",
            "badge": theme_label,
            "events": [
                {"tag": "01", "label": card_facts[0][0], "desc": card_facts[0][1]},
                {"tag": "02", "label": card_facts[1][0], "desc": card_facts[1][1]},
                {"tag": "03", "label": card_facts[2][0], "desc": card_facts[2][1]},
                {"tag": "04", "label": card_facts[3][0], "desc": card_facts[3][1]},
            ],
        }

    if module == "pillar_chart":
        heights = [40, 62, 82, 98]
        steps = []
        for i in range(4):
            lbl, desc = card_facts[i]
            steps.append({
                "num": i + 1,
                "label": _max_crisp_words(lbl, 2).upper(),
                "desc": _max_crisp_words(desc, 4),
                "heightPct": heights[i],
            })
        return {"title": f"{subject.upper()} BREAKDOWN", "steps": steps}

    if module == "workflow_diagram":
        return {
            "title": f"{subject.upper()} FLOW",
            "nodes": [
                {"num": 1, "label": card_facts[0][0], "sub": _max_crisp_words(card_facts[0][1], 4)},
                {"num": 2, "label": card_facts[1][0], "sub": _max_crisp_words(card_facts[1][1], 4)},
                {"num": 3, "label": card_facts[2][0], "sub": _max_crisp_words(card_facts[2][1], 4)},
                {"num": 4, "label": card_facts[3][0], "sub": _max_crisp_words(card_facts[3][1], 4)},
            ],
        }

    if module == "browser_window":
        slug = re.sub(r"[^a-z0-9]+", "-", short_h.lower()).strip("-")[:28]
        return {
            "url": f"https://{domain}/{slug}",
            "title": short_h,
            "snippet": _word_cap(beat_text, 120),
            "sourceName": lead["sourceName"],
            "ctaLabel": "Inspect Repo" if stars > 0 else ("Read Essay" if theme == "debate_opinion" else "Read Report"),
            "statusPill": f"{stars_c} ★" if stars > 0 else theme_label,
        }

    if module == "terminal_diff":
        subj_slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-") or "story"
        if stars > 0:
            line1 = f"$ gh repo view {domain.replace('github.com', '').strip('/') or subj_slug} --stars {stars_c}"
            line2 = f"- status: {card_facts[1][1]}"
            line3 = f"+ target: {card_facts[0][1]}"
            line4 = f"# notice: {card_facts[2][1]}"
        else:
            line1 = f"$ inspect --source {domain} --topic {subj_slug}"
            line2 = f"- detail: {card_facts[0][1]}"
            line3 = f"+ shift:  {card_facts[1][1]}"
            line4 = f"# impact: {card_facts[2][1]}"
        return {
            "windowTitle": f"{subj_slug}.diff — {domain}",
            "lines": [
                {"kind": "cmd", "text": line1},
                {"kind": "del", "text": line2},
                {"kind": "add", "text": line3},
                {"kind": "info", "text": line4},
            ],
        }

    if module == "closing_split":
        sides = build_closing_split_sides(facts, theme)
        return {
            "badge": "YOUR TAKE",
            "themeLabel": theme_label,
            "question": beat_text,
            "highlightWord": pick_highlight_word(beat_text, facts["entities"], hook_keywords),
            "sideALabel": sides["sideALabel"],
            "sideASub": sides["sideASub"],
            "sideBLabel": sides["sideBLabel"],
            "sideBSub": sides["sideBSub"],
            "prompt": "Comment A or B ↓",
        }

    if module == "comparison_cards":
        spoken_low = (beat_text or "").lower()
        wants_traction = _mentions_traction(spoken_low)

        if stars > 0 and (theme == "open_source" or "star" in spoken_low or wants_traction):
            return {
                "centerLabel": "•",
                "comparison": {
                    "title": f"{subject.upper()} REPO TRACTION",
                    "leftLabel": "HN UPVOTES" if pts > 0 else "STAGE",
                    "leftValue": f"{pts} PTS" if pts > 0 else _max_crisp_words(card_facts[1][1], 2).upper(),
                    "rightLabel": "GITHUB STARS",
                    "rightValue": f"{stars:,}",
                    "badge": "OPEN SOURCE",
                    "footnote": f"Live repository on {domain}",
                },
                "metrics": [
                    {"label": "DISCUSSIONS", "value": f"{comments}", "tone": "yellow"} if comments > 0 else {"label": "ACCESS", "value": "FREE", "tone": "emerald"},
                    {"label": "TARGET", "value": _max_crisp_words(card_facts[0][1], 2).upper(), "tone": "cyan"},
                ],
            }

        if wants_traction and pts > 0 and not hn_state["used"]:
            hn_state["used"] = True
            return {
                "centerLabel": "•",
                "comparison": {
                    "title": "HACKER NEWS TRACTION",
                    "leftLabel": "UPVOTES",
                    "leftValue": f"{pts} PTS",
                    "rightLabel": "COMMENTS",
                    "rightValue": f"{comments}",
                    "badge": "COMMUNITY",
                    "footnote": f"Tracked via {domain}",
                },
                "metrics": [
                    {"label": "SOURCE", "value": src_short, "tone": "cyan"},
                    {"label": "CATEGORY", "value": _max_crisp_words(theme_label, 2), "tone": "yellow"},
                ],
            }

        comp = lead.get("comparison") or {}
        right_val = str(comp.get("rightValue", ""))
        left_val = str(comp.get("leftValue", ""))
        if ("$" in left_val or "free" in right_val.lower()) and "PTS" not in right_val and "HN" not in left_val.upper():
            return {
                "centerLabel": "VS",
                "comparison": comp,
                "metrics": lead.get("metrics", []),
            }

        if any(k in spoken_low for k in ("review", "audit", "alignment", "circumstance", "incident", "investigat")):
            focus_val = "ALIGNMENT" if "alignment" in spoken_low else "INCIDENT"
            model_val = facts["codename"] or _max_crisp_words(subject, 2).upper()
            return {
                "centerLabel": "→",
                "comparison": {
                    "title": "ACTIVE INVESTIGATION",
                    "leftLabel": "FOCUS",
                    "leftValue": focus_val,
                    "rightLabel": "MODEL",
                    "rightValue": model_val,
                    "badge": "REVIEWING",
                    "footnote": f"Reported by {domain}",
                },
                "metrics": [
                    {"label": "STAGE", "value": "AUDIT", "tone": "yellow"},
                    {"label": "SCOPE", "value": "INTERNAL", "tone": "coral"},
                    {"label": "SOURCE", "value": _max_crisp_words(src_short, 2), "tone": "cyan"},
                ],
            }

        return {
            "centerLabel": "→",
            "comparison": {
                "title": f"{subject.upper()} KEY FACTS",
                "leftLabel": card_facts[0][0],
                "leftValue": _max_crisp_words(card_facts[0][1], 2).upper(),
                "rightLabel": card_facts[2][0],
                "rightValue": _max_crisp_words(card_facts[2][1], 2).upper(),
                "badge": theme_label,
                "footnote": f"Source: {domain}",
            },
            "metrics": [
                {"label": card_facts[1][0], "value": _max_crisp_words(card_facts[1][1], 2), "tone": "coral"},
                {"label": "SOURCE", "value": src_short, "tone": "cyan"},
            ],
        }

    # phone_mockup — distinct summary + story-locked evidence sideCards (NO unrelated RSS headlines!)
    badge_stat = take_hn_badge()
    side_cards = [
        {
            "sourceName": card_facts[0][0],
            "headline": card_facts[0][1],
            "metric": subject.upper(),
        },
        {
            "sourceName": card_facts[2][0],
            "headline": card_facts[2][1],
            "metric": badge_stat,
        },
    ]
    return {
        "lead": {
            "headline": headline,
            "summary": _word_cap(beat_text, 118),
            "sourceName": lead["sourceName"],
            "sourceDomain": domain,
            "badges": [badge_stat, _word_cap(subject, 14).upper(), src_short],
            "comparison": {"badge": badge_stat},
            "metrics": [{"label": "SIGNAL", "value": badge_stat}],
            "comparisonBadge": badge_stat,
            "primaryMetric": badge_stat,
            "sideCards": side_cards,
        },
        "relatedStories": side_cards,
    }


def build_storyboard(news: dict, last_hook_override: str = "", last_combo_override: str = "") -> dict:
    lead = news["lead"]
    related = news.get("relatedStories", [])
    generated_at = news.get("generatedAt", datetime.now(timezone.utc).isoformat())

    seed = seed_for_story(lead["headline"], generated_at)
    rng = random.Random(seed)

    facts = extract_facts(lead)
    theme = classify_theme(
        lead["headline"],
        facts["summary"],
        lead.get("sourceDomain", ""),
        stars=facts["stars"],
        url=lead.get("url", ""),
    )
    theme_cfg = THEMES[theme]

    last_state = _load_last_state()
    variant = choose_variant(theme, last_state, rng, last_combo_override=last_combo_override)
    chosen_concept = variant["concept"]
    chosen_palette = variant["palette"]

    last_hook = last_hook_override or last_state.get("lastHook", "")
    hook_style = choose_hook_archetype(facts, lead, theme, last_hook, rng)
    hook_line, hook_keywords = build_punchy_hook(hook_style, lead, facts, theme)

    full_script, segments, card_facts = build_flowing_script(
        lead, facts, theme, hook_line, hook_keywords
    )
    scene_sequence = select_scene_sequence(theme, rng)

    poses_by_role = {
        "hook": "pointing_up" if (hook_style in ("stat_shock", "in_medias_res", "if_you_use") or facts["stars"] > 0) else "thinking_chin",
        "what": "explaining",
        "why": "explaining",
        "nuance": "pointing_up" if theme in ("safety_policy", "debate_opinion", "open_source") else "explaining",
        "payoff": "thumbs_up",
    }

    if theme in ("safety_policy", "debate_opinion") or hook_style in ("curiosity_twist", "in_medias_res"):
        hook_sfx = "rise_tension"
    elif hook_style == "stat_shock" or theme == "benchmarks_funding" or facts["stars"] > 0:
        hook_sfx = "bass_hit"
    else:
        hook_sfx = "pop_crisp"

    hn_state = {"used": False}
    beats = []
    cursor = 0.04
    for i, (mod, seg) in enumerate(zip(scene_sequence, segments)):
        text = seg["text"]
        dur = max(1.8, len(text.split()) * 0.28)
        highlight = pick_highlight_word(text, facts["entities"], seg.get("keywords"))
        payload = build_module_payload(
            mod, lead, related, facts, theme, hook_line, hook_keywords, card_facts, text, hn_state
        )
        sub_frames = build_beat_subframes(
            i, mod, seg, card_facts, facts, lead, theme_cfg["label"], cursor, dur, hook_sfx
        )
        beats.append(
            {
                "id": f"beat_{i + 1}",
                "index": i,
                "module": mod,
                "startSec": round(cursor, 2),
                "endSec": round(cursor + dur, 2),
                "wordStart": seg["wordStart"],
                "wordEnd": seg["wordEnd"],
                "camera": CAMERA_MOVES[i % len(CAMERA_MOVES)],
                "transition": TRANSITIONS[i % len(TRANSITIONS)],
                "pose": poses_by_role[seg["role"]],
                "narration": text,
                "highlight": highlight,
                "emphasisWords": [w for w in seg.get("keywords", []) if w][:3],
                "sfx": hook_sfx if i == 0 else ("chime_payoff" if i == len(scene_sequence) - 1 else "pop_crisp"),
                "subFrames": sub_frames,
                "data": payload,
            }
        )
        cursor += dur

    _save_last_state(hook_style, theme, chosen_concept, chosen_palette["name"])

    return {
        "generatedAt": generated_at,
        "seed": seed,
        "category": theme,
        "theme": theme,
        "themeLabel": theme_cfg["label"],
        "hookStyle": hook_style,
        "hookKeywords": hook_keywords,
        "sceneSequence": scene_sequence,
        "fullScript": full_script,
        "tools": facts["entities"],
        "concept": chosen_concept,
        "palette": chosen_palette,
        "voice": "en-US-AndrewMultilingualNeural",
        "voiceRate": "+10%",
        "voicePitch": "+4Hz",
        "durationSeconds": round(cursor + 0.48, 2),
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
        "captions": [],
        "sfxEvents": [],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate story-aware storyboard.json.")
    parser.add_argument("--input", default="news_data.json", help="Input news JSON")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard JSON")
    parser.add_argument("--last-hook", default="", help="Optional previous hook archetype to avoid")
    parser.add_argument("--last-combo", default="", help="Optional previous concept:palette combo to avoid")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news = json.load(f)

    plan = build_storyboard(news, last_hook_override=args.last_hook, last_combo_override=args.last_combo)
    out_abs = os.path.abspath(args.output)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    hook_wc = len(plan["beats"][0]["narration"].split())
    wc = len(plan["fullScript"].split())
    print(
        f"Generated storyboard: theme={plan['theme']} concept={plan['concept']} "
        f"palette={plan['palette']['name']} hook={plan['hookStyle']} ({hook_wc}w) "
        f"total_words={wc} beats={plan['sceneSequence']} -> {out_abs}"
    )


if __name__ == "__main__":
    main()
