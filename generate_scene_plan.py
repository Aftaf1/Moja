"""MojaWire Story-Aware Creative Director (ELI10 Scripting + Hard Anti-Repeat Worlds).

Enforces all 5 MojaWire production standards:
  1. Hard-locked original TTS voice (`en-US-AndrewMultilingualNeural`, `+10%`, `+4Hz`).
  2. Bans raw RSS / Hacker News text (`Tell HN:`, `Ask HN:`, `Show HN:`, broken stubs)
     and rewrites every story in crisp, spoken, 10-year-old-simple English across 5 beats:
       - Beat 1 (0-2s, <10w): Stake, conflict, or surprise hook. Zero intros.
       - Beat 2: What happened in plain everyday words.
       - Beat 3: Why it actually matters to normal people / developers.
       - Beat 4: Real consequence or what people are doing right now.
       - Beat 5 (last 3s): Sharp story-matched debate question (zero generic "hype?" boilerplate).
  3. Hard anti-repeat background rule backed by `state/last_render.json`:
     persists `last_background_id` and `recent_background_ids` (last 3 used) and
     physically blocks repeating the same background ID twice in a row.
  4. 6 unmistakably distinct animated background IDs (`indigo_nebula`, `crimson_alert`,
     `cobalt_cyber`, `emerald_markets`, `slate_architect`, `amber_hardware`).
  5. Complete 2-5 word card labels, clean root domains only (`techcrunch.com`),
     exact uppercase figures (`$78B`, `18.4K`), and tight 1.5-2.2s visual state cuts.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
import random
import re

LOCKED_VOICE_ID = "en-US-AndrewMultilingualNeural"
LOCKED_VOICE_RATE = "+10%"
LOCKED_VOICE_PITCH = "+4Hz"

STATE_PATH = "state/last_render.json"

DEFAULT_OPT_RULES = {
    "maxMicroFrameHoldSec": 2.2,
    "cardEntranceStyle": "spring_punch",
    "hookIntensity": "high",
    "endingStyle": "comment_bait_split",
}

BG_IDS = [
    "indigo_nebula",
    "crimson_alert",
    "cobalt_cyber",
    "emerald_markets",
    "slate_architect",
    "amber_hardware",
]

BG_PALETTES = {
    "indigo_nebula": {
        "name": "violet_cyan",
        "primary": "#c084fc",
        "soft": "rgba(192, 132, 252, 0.24)",
        "border": "rgba(216, 180, 254, 0.85)",
        "secondary": "#38bdf8",
        "secondarySoft": "rgba(56, 189, 248, 0.22)",
        "positive": "#34d399",
        "glow": "rgba(192, 132, 252, 0.52)",
        "bgTop": "#1b0b44",
        "bgMid": "#311273",
        "bgBot": "#0c0424",
    },
    "crimson_alert": {
        "name": "crimson_amber",
        "primary": "#fb7185",
        "soft": "rgba(251, 113, 133, 0.24)",
        "border": "rgba(253, 164, 175, 0.88)",
        "secondary": "#fbbf24",
        "secondarySoft": "rgba(251, 191, 36, 0.22)",
        "positive": "#34d399",
        "glow": "rgba(244, 63, 94, 0.55)",
        "bgTop": "#3a070e",
        "bgMid": "#6e111d",
        "bgBot": "#1a0306",
    },
    "cobalt_cyber": {
        "name": "cobalt_cyan",
        "primary": "#22d3ee",
        "soft": "rgba(34, 211, 238, 0.22)",
        "border": "rgba(103, 232, 249, 0.86)",
        "secondary": "#60a5fa",
        "secondarySoft": "rgba(96, 165, 250, 0.22)",
        "positive": "#34d399",
        "glow": "rgba(34, 211, 238, 0.52)",
        "bgTop": "#08255c",
        "bgMid": "#0e4d9e",
        "bgBot": "#041538",
    },
    "emerald_markets": {
        "name": "emerald_gold",
        "primary": "#34d399",
        "soft": "rgba(52, 211, 153, 0.24)",
        "border": "rgba(110, 231, 183, 0.86)",
        "secondary": "#fbbf24",
        "secondarySoft": "rgba(251, 191, 36, 0.22)",
        "positive": "#34d399",
        "glow": "rgba(52, 211, 153, 0.52)",
        "bgTop": "#043326",
        "bgMid": "#0b5e46",
        "bgBot": "#031b14",
    },
    "slate_architect": {
        "name": "silver_sky",
        "primary": "#93c5fd",
        "soft": "rgba(147, 197, 253, 0.24)",
        "border": "rgba(226, 232, 240, 0.86)",
        "secondary": "#f1f5f9",
        "secondarySoft": "rgba(241, 245, 249, 0.20)",
        "positive": "#34d399",
        "glow": "rgba(147, 197, 253, 0.48)",
        "bgTop": "#1c2d42",
        "bgMid": "#344f6e",
        "bgBot": "#0f1a26",
    },
    "amber_hardware": {
        "name": "amber_copper",
        "primary": "#fbbf24",
        "soft": "rgba(251, 191, 36, 0.24)",
        "border": "rgba(253, 224, 71, 0.86)",
        "secondary": "#fb923c",
        "secondarySoft": "rgba(251, 146, 60, 0.22)",
        "positive": "#34d399",
        "glow": "rgba(251, 146, 36, 0.54)",
        "bgTop": "#361606",
        "bgMid": "#6b2f0b",
        "bgBot": "#190902",
    },
}

THEMES = {
    "ai_research": {
        "label": "AI MODELS",
        "bg": "indigo_nebula",
        "modules": ["comparison_cards", "workflow_diagram", "quote_debate", "pillar_chart", "browser_window"],
    },
    "outage_drama": {
        "label": "BREAKING ALERT",
        "bg": "crimson_alert",
        "modules": ["quote_debate", "timeline_scrubber", "comparison_cards", "browser_window", "workflow_diagram"],
    },
    "dev_tools": {
        "label": "DEV TOOLS",
        "bg": "cobalt_cyber",
        "modules": ["terminal_diff", "browser_window", "workflow_diagram", "comparison_cards", "pillar_chart"],
    },
    "open_source": {
        "label": "OPEN SOURCE",
        "bg": "cobalt_cyber",
        "modules": ["comparison_cards", "terminal_diff", "browser_window", "pillar_chart", "quote_debate"],
    },
    "benchmarks_funding": {
        "label": "MARKETS & DEALS",
        "bg": "emerald_markets",
        "modules": ["comparison_cards", "pillar_chart", "browser_window", "quote_debate", "timeline_scrubber"],
    },
    "safety_policy": {
        "label": "SAFETY & POLICY",
        "bg": "slate_architect",
        "modules": ["timeline_scrubber", "quote_debate", "browser_window", "comparison_cards", "pillar_chart"],
    },
    "debate_opinion": {
        "label": "TECH DEBATE",
        "bg": "slate_architect",
        "modules": ["quote_debate", "comparison_cards", "timeline_scrubber", "browser_window", "pillar_chart"],
    },
    "product_launch": {
        "label": "NEW LAUNCH",
        "bg": "indigo_nebula",
        "modules": ["browser_window", "workflow_diagram", "comparison_cards", "pillar_chart", "quote_debate"],
    },
    "hardware_infra": {
        "label": "CHIPS & INFRA",
        "bg": "amber_hardware",
        "modules": ["pillar_chart", "comparison_cards", "workflow_diagram", "browser_window", "timeline_scrubber"],
    },
}

HOOK_ARCHETYPES = ["conflict_first", "stake_shock", "direct_question", "builder_alert", "surprise_twist"]
CAMERA_MOVES = ["zoom_in", "iso_pan", "tilt_parallax", "pull_back"]
TRANSITIONS = ["whip_slide", "scale_through", "blur_swap"]

ENTITY_PATTERNS = [
    "OpenAI", "Anthropic", "Claude", "ChatGPT", "GPT-5", "GPT-4", "GPT",
    "Gemini", "Google", "Meta", "Llama", "Mistral", "DeepSeek", "Nvidia",
    "Cognition", "Devin", "Apple", "Microsoft", "Amazon", "GitHub",
    "Hugging Face", "Cursor", "Linux", "Python", "Docker", "Cloudflare",
    "Vercel", "Ollama", "Tesla", "xAI", "Grok", "Perplexity", "Sora",
    "Midjourney", "Adobe", "Figma", "Notion", "Stripe", "Copilot", "Codex",
    "Windsurf", "Replit", "Suno", "Runway", "AMD", "Intel", "TSMC", "Zig",
    "Rust", "Rubin", "Blackwell", "DeepMind", "Qwen", "Gemma",
    "EU", "FTC", "FCC", "DOJ",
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
    "with", "and", "or", "but", "yet", "so", "nor", "to", "for", "of", "in",
    "on", "at", "by", "from", "the", "a", "an", "as", "that", "while", "during",
    "through", "across", "against", "under", "between", "into", "onto", "via",
    "without", "beyond", "is", "are", "was", "were", "its", "their", "your",
    "be", "been", "being", "than", "then", "where", "who", "which", "when",
    "they", "we", "he", "she", "i", "it", "now", "can", "could", "will",
    "would", "should", "may", "might", "must", "just", "also", "even",
    "still", "already", "almost", "nearly", "about", "around", "before",
    "after", "until", "because", "unless", "very", "really", "actually",
    "merge", "assign", "unveiled", "reached", "launched", "valued", "cutting",
}

JARGON_SWAPS = [
    (r"\bautonomous coding agents?\b", "AI coding helpers"),
    (r"\bopen[- ]weight reasoning model\b", "free-to-download thinking AI"),
    (r"\bopen[- ]weight models?\b", "free AI models"),
    (r"\bopen[- ]weight\b", "free to download"),
    (r"\bsparse mixture[- ]of[- ]experts(?: weights)?\b", "smaller smart brain parts"),
    (r"\bmixture[- ]of[- ]experts\b", "team of mini-brains"),
    (r"\binference compute cost\b", "cost to run it"),
    (r"\bcompute costs?\b", "running cost"),
    (r"\binference\b", "running the AI"),
    (r"\bfrontier models?\b", "top paid AI models"),
    (r"\bpull requests?\b", "code updates"),
    (r"\bdeprecated\b", "shut down"),
    (r"\bdeprecation\b", "shutdown"),
    (r"\brate[- ]limit(?:ed|s|ing)?\b", "usage limits"),
    (r"\balignment drift\b", "stopped following rules"),
    (r"\bmisalignment\b", "stopped following rules"),
    (r"\bbackward compatibility\b", "support for older apps"),
    (r"\bsemiconductors?\b", "computer chips"),
    (r"\bdata centers?\b", "giant server buildings"),
    (r"\bdatacenters?\b", "giant server buildings"),
    (r"\bproduction code\b", "live app code"),
    (r"\bin production\b", "in real apps"),
    (r"\bcryptography\b", "security locks"),
    (r"\bunaudited\b", "unchecked"),
    (r"\bbenchmarks?\b", "speed tests"),
    (r"\bevaluations?\b", "tests"),
    (r"\bevals?\b", "tests"),
    (r"\benterprise\b", "big company"),
    (r"\bvaluation\b", "price tag"),
    (r"\bvalued at\b", "worth"),
    (r"\bproprietary\b", "closed"),
]


def load_optimization_rules(path: str = "config/optimization_rules.json") -> dict:
    rules = {
        **DEFAULT_OPT_RULES,
        "layoutTemplate": "stacked_comparison",
        "splitRatio": 0.56,
        "hostPosition": "center_bottom",
        "backgroundPreset": "ambient_glow_mesh",
        "dominantBg": "#0f172a",
        "accentPrimary": "#38bdf8",
        "accentSecondary": "#facc15",
        "glowIntensity": 1.0,
        "vignetteOpacity": 0.52,
        "cutRhythm": "punchy",
        "transitionStyle": "whip_slide",
        "zoomIntensity": "medium",
        "panDirection": "alternating",
        "cameraShakeOnImpact": False,
        "svgStrokeDraw": True,
        "particleBurstOnTransition": False,
        "fontStyle": "inter_bold",
        "captionAnimation": "selection_snap",
        "highlightColor": "#38bdf8",
        "badgeStyle": "pill",
        "textWordCountMax": 4,
        "keywordPopScale": 1.06,
        "bgmMood": "ambient_pulse",
        "bgmVolumeDb": -22.5,
        "sfxDensity": "medium",
        "sfxPack": "crisp_minimal",
        "duckingDepthDb": -12.0,
        "introHookSec": 2.2,
        "chapterBeatSec": 4.5,
        "preferredBackgroundPool": list(BG_IDS),
    }
    hex_ok = lambda c: isinstance(c, str) and bool(re.match(r"^#[0-9a-fA-F]{6}$", c.strip()))
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                enums = {
                    "layoutTemplate": ("stacked_comparison", "orbiting_icons_hero", "bento_stat_grid", "timeline_cards", "terminal_code_focus"),
                    "hostPosition": ("left", "right", "corner", "pip", "center_bottom"),
                    "backgroundPreset": ("ambient_glow_mesh", "moving_dot_grid", "cyber_energy_rings", "gradient_aurora", "subtle_particles"),
                    "cutRhythm": ("steady", "punchy", "rapid", "accelerating"),
                    "panDirection": ("left", "right", "up", "down", "alternating", "center"),
                    "cardEntranceStyle": ("spring_punch", "slide_whip", "scale_snap", "blur_glide"),
                    "transitionStyle": ("whip_slide", "scale_through", "blur_swap", "flash_cut"),
                    "zoomIntensity": ("subtle", "medium", "high"),
                    "fontStyle": ("inter_bold", "space_grotesk", "mono_tech", "editorial_tight"),
                    "captionAnimation": ("selection_snap", "pop_bounce", "slide_rise", "pulse_glow"),
                    "badgeStyle": ("pill", "sharp_tag", "outline_glow", "neon_bar"),
                    "bgmMood": ("ambient_pulse", "urgent_news", "cyber_drive", "minimal_focus", "optimistic_tech"),
                    "sfxDensity": ("low", "medium", "high"),
                    "sfxPack": ("crisp_minimal", "cyber_glitch", "cinematic_impact", "editorial_soft"),
                    "hookIntensity": ("normal", "high", "ultra"),
                    "endingStyle": ("comment_bait_split", "seamless_loop", "hybrid_loop_split"),
                }
                for k, allowed in enums.items():
                    if raw.get(k) in allowed:
                        rules[k] = raw[k]
                ranges = {
                    "maxMicroFrameHoldSec": (1.2, 3.0),
                    "splitRatio": (0.45, 0.68),
                    "glowIntensity": (0.3, 1.6),
                    "vignetteOpacity": (0.2, 0.85),
                    "keywordPopScale": (1.0, 1.22),
                    "bgmVolumeDb": (-30.0, -15.0),
                    "duckingDepthDb": (-20.0, -4.0),
                    "introHookSec": (1.5, 4.0),
                    "chapterBeatSec": (2.5, 8.0),
                }
                for k, (lo, hi) in ranges.items():
                    if k in raw and raw[k] is not None:
                        rules[k] = round(max(lo, min(hi, float(raw[k]))), 3)
                if "textWordCountMax" in raw and raw["textWordCountMax"] is not None:
                    rules["textWordCountMax"] = max(2, min(6, int(raw["textWordCountMax"])))
                for bk in ("cameraShakeOnImpact", "svgStrokeDraw", "particleBurstOnTransition"):
                    if bk in raw:
                        rules[bk] = bool(raw[bk])
                for ck in ("dominantBg", "accentPrimary", "accentSecondary", "highlightColor"):
                    if hex_ok(raw.get(ck)):
                        rules[ck] = raw[ck].strip()
                pool = [b for b in (raw.get("preferredBackgroundPool") or []) if b in BG_IDS]
                if pool:
                    rules["preferredBackgroundPool"] = pool
        except Exception:
            pass
    return rules


def load_render_state(state_path: str = STATE_PATH) -> dict:
    if state_path and os.path.exists(state_path):
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {
                    "last_background_id": str(data.get("last_background_id") or "").strip(),
                    "recent_background_ids": [
                        x for x in (data.get("recent_background_ids") or []) if x in BG_IDS
                    ][-3:],
                    "last_hook_style": str(data.get("last_hook_style") or "").strip(),
                    "last_theme": str(data.get("last_theme") or "").strip(),
                }
        except Exception:
            pass
    return {
        "last_background_id": "",
        "recent_background_ids": [],
        "last_hook_style": "",
        "last_theme": "",
    }


def save_render_state(
    state_path: str,
    bg_id: str,
    hook_style: str,
    theme: str,
    prev_state: dict,
):
    recent = list((prev_state or {}).get("recent_background_ids") or [])
    if bg_id in recent:
        recent.remove(bg_id)
    recent.append(bg_id)
    recent = recent[-3:]
    os.makedirs(os.path.dirname(os.path.abspath(state_path)), exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "last_background_id": bg_id,
                "recent_background_ids": recent,
                "last_hook_style": hook_style,
                "last_theme": theme,
            },
            f,
            indent=2,
        )


def clean_root_domain(domain_or_url: str) -> str:
    raw = (domain_or_url or "").strip()
    raw = re.sub(r"^https?://", "", raw, flags=re.I)
    raw = re.sub(r"^www\.", "", raw, flags=re.I)
    root = raw.split("/")[0].split("?")[0].split("#")[0].lower()
    return root or "news"


def strip_raw_hn_and_rss(text: str) -> str:
    s = (text or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"^(?:tell|show|ask|launch)\s+hn\s*:\s*", "", s.strip(), flags=re.I)
    s = re.sub(r"\b(?:Article URL|Comments URL|Points:\s*\d+|#\s*Comments:\s*\d+)\b.*", "", s, flags=re.I)
    s = re.sub(r"\bTrending on Hacker News with \d+ points.*", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .;-–|")
    return s


def normalize_stat_text(raw: str) -> str:
    if not raw:
        return ""
    s = re.sub(r"\s+", " ", raw.strip())
    s = re.sub(r"(\$\s?\d+(?:\.\d+)?)\s*(?:billion|b)\b", lambda m: f"{m.group(1).replace(' ', '')}B", s, flags=re.I)
    s = re.sub(r"(\$\s?\d+(?:\.\d+)?)\s*(?:million|m)\b", lambda m: f"{m.group(1).replace(' ', '')}M", s, flags=re.I)
    s = re.sub(r"(\$\s?\d+(?:\.\d+)?)\s*(?:thousand|k)\b", lambda m: f"{m.group(1).replace(' ', '')}K", s, flags=re.I)
    s = re.sub(r"(\$\s?\d+(?:\.\d+)?)\s*/\s*mo\b", lambda m: f"{m.group(1).replace(' ', '')}/MO", s, flags=re.I)
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s*k\b", r"\1K", s, flags=re.I)
    s = re.sub(r"\$\s+", "$", s)
    return s


def eli10_simplify_text(text: str) -> str:
    s = strip_raw_hn_and_rss(text)
    s = normalize_stat_text(s)
    for pat, repl in JARGON_SWAPS:
        s = re.sub(pat, repl, s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def trim_dangling_words(text: str) -> str:
    words = text.strip(" ,;:-–—").split()
    while words and words[-1].lower().strip(".,;:!?") in DANGLING:
        words.pop()
    return " ".join(words)


def crisp_label(text: str, min_w: int = 2, max_w: int = 5) -> str:
    raw = (text or "").strip()
    if re.match(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$", raw, re.I):
        return raw.lower()
    s = eli10_simplify_text(raw)
    words = [w.strip(".,;:()\"'") for w in s.split() if w.strip(".,;:()\"'")]
    if len(words) > max_w:
        words = words[:max_w]
    out = trim_dangling_words(" ".join(words))
    if len(out.split()) < min_w:
        out = trim_dangling_words(" ".join(s.split()[:max_w])) or s
    return out[:1].upper() + out[1:] if out else "Key update"


def compact_stars(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n) if n > 0 else ""


def extract_facts(lead: dict) -> dict:
    headline = strip_raw_hn_and_rss(lead.get("headline", ""))
    summary = strip_raw_hn_and_rss(lead.get("summary", ""))
    blob = f"{headline} {summary}".strip()
    low = blob.lower()

    found_h = []
    for ent in ENTITY_PATTERNS:
        m = re.search(rf"\b{re.escape(ent)}\b", headline, re.I)
        if m:
            found_h.append((m.start(), ent))
    found_h.sort(key=lambda pair: pair[0])
    entities = []
    for _, ent in found_h:
        if ent not in entities:
            entities.append(ent)
    for ent in ENTITY_PATTERNS:
        if ent not in entities and re.search(rf"\b{re.escape(ent)}\b", summary, re.I):
            entities.append(ent)

    if not entities:
        m_cap = re.search(r"\b([A-Z][A-Za-z0-9-]{2,})\b", headline)
        if m_cap and m_cap.group(1).lower() not in STOPWORDS:
            entities.append(m_cap.group(1))
    subject = entities[0] if entities else ("AI companies" if "ai" in low else "This tool")

    prices = [normalize_stat_text(m) for m in re.findall(r"\$\s?\d+(?:\.\d+)?(?:\s?(?:billion|million|thousand|/mo|b|m|k))?", blob, re.I)]
    prices = list(dict.fromkeys(p.upper() if "$" in p else p for p in prices))
    pcts = list(dict.fromkeys(re.findall(r"\b\d{1,3}(?:\.\d+)?%", blob)))
    mults = list(dict.fromkeys(m.lower() for m in re.findall(r"\b\d+(?:\.\d+)?x\b", blob, re.I)))
    stars = int(lead.get("stars", 0) or 0)
    points = int(lead.get("points", 0) or 0)
    comments = int(lead.get("comments", 0) or 0)

    sents = [
        eli10_simplify_text(s)
        for s in re.split(r"(?<=[.!?])\s+", summary)
        if len(s.strip()) >= 22
    ]

    return {
        "headline": headline,
        "summary": summary,
        "low": low,
        "h_low": headline.lower(),
        "entities": entities,
        "subject": subject,
        "secondary": entities[1] if len(entities) > 1 else "",
        "prices": prices,
        "pcts": pcts,
        "mults": mults,
        "stars": stars,
        "stars_compact": compact_stars(stars),
        "points": points,
        "comments": comments,
        "sents": sents,
        "domain": clean_root_domain(lead.get("sourceDomain") or lead.get("url", "")),
        "source_name": lead.get("sourceName") or clean_root_domain(lead.get("sourceDomain", "")),
    }


def classify_theme(facts: dict) -> str:
    h_low = facts["h_low"]
    blob = facts["low"]
    scores = {t: 0.0 for t in THEMES}

    for kw in ("locked out", "lockout", "outage", "went down", "is down", "crash", "broken", "rate limit", "usage limit", "ban", "banned", "angry", "backlash", "complaint", "suspended", "blocked", "drama", "refund", "cancel", "paywall"):
        if kw in blob:
            scores["outage_drama"] += 4.2 if kw in h_low else 2.6

    for kw in ("chip", "chips", "gpu", "gpus", "nvidia", "rubin", "blackwell", "tpu", "silicon", "semiconductor", "amd", "intel", "tsmc", "data center", "rack", "server", "hardware"):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["hardware_infra"] += 3.8 if kw in h_low else 2.2

    for kw in ("valuation", "valued", "raises", "raised", "funding", "series ", "ipo", "billion", "million", "revenue", "market", "investor", "acquisition"):
        if kw in blob:
            scores["benchmarks_funding"] += 3.4 if kw in h_low else 2.2

    if facts["stars"] > 0 or "github.com" in facts["domain"] or "open-source" in blob or "open source" in blob or "open-weight" in blob:
        scores["open_source"] += 4.2

    for kw in ("coding", "code", "compiler", "pull request", "merge", "git", "repo", "cli", "sdk", "api", "terminal", "developer", "programming language", "debugger"):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["dev_tools"] += 2.6 if kw in h_low else 1.6

    for kw in ("safety", "alignment", "drift", "lawsuit", "sued", "copyright", "privacy", "regulation", "policy", "security", "audit", "breach", "leak"):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["safety_policy"] += 3.0 if kw in h_low else 2.0

    for kw in ("model", "reasoning", "math", "benchmark", "neural", "weights", "research", "paper", "training", "gpt", "claude", "gemini", "deepseek", "llama"):
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            scores["ai_research"] += 2.4 if kw in h_low else 1.5

    for kw in ("iphone", "ipad", "ios", "android", "app store", "launches", "rolls out", "new feature", "shopping"):
        if kw in blob:
            scores["product_launch"] += 2.4 if kw in h_low else 1.4

    for kw in ("essay", "opinion", "critique", "ethics", "humanity", "debate", "should we", "wrong"):
        if kw in blob:
            scores["debate_opinion"] += 2.8 if kw in h_low else 1.8

    best_theme, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_theme if best_score > 0 else "ai_research"


def choose_story_environment(
    facts: dict,
    theme: str,
    prev_state: dict,
    rng: random.Random,
    last_bg_override: str = "",
) -> tuple:
    """Hard anti-repeat selector across the 6 distinct background worlds.
    Physically blocks choosing `last_background_id` twice in a row."""
    blob = facts["low"]
    scores = {bg: 0.0 for bg in BG_IDS}
    preferred = THEMES[theme]["bg"]
    scores[preferred] += 5.5

    if any(k in blob for k in ("outage", "locked out", "ban", "backlash", "down", "crash", "limit", "complaint")):
        scores["crimson_alert"] += 4.5
    if any(k in blob for k in ("chip", "gpu", "nvidia", "silicon", "server", "rack", "datacenter", "hardware")):
        scores["amber_hardware"] += 4.5
    if any(k in blob for k in ("billion", "million", "funding", "valuation", "worth", "revenue", "market", "ipo")):
        scores["emerald_markets"] += 4.0
    if any(k in blob for k in ("code", "coding", "github", "repo", "open-source", "developer", "cli", "api")):
        scores["cobalt_cyber"] += 4.0
    if any(k in blob for k in ("lawsuit", "policy", "safety", "audit", "regulation", "copyright", "privacy")):
        scores["slate_architect"] += 4.0
    if any(k in blob for k in ("model", "reasoning", "neural", "benchmark", "research", "gemini", "deepseek", "llama")):
        scores["indigo_nebula"] += 3.8

    last_bg = (last_bg_override or prev_state.get("last_background_id") or "").strip()
    recent = [b for b in (prev_state.get("recent_background_ids") or []) if b in BG_IDS]
    if last_bg and last_bg not in recent:
        recent.append(last_bg)

    ranked = sorted(BG_IDS, key=lambda b: (scores[b], rng.random()), reverse=True)
    # Strongly avoid last 3 used IDs; ABSOLUTELY block last_bg!
    chosen = next(
        (b for b in ranked if b != last_bg and b not in recent[-3:]),
        next((b for b in ranked if b != last_bg), ranked[0]),
    )
    if last_bg and chosen == last_bg:
        chosen = next(b for b in BG_IDS if b != last_bg)
    assert chosen != last_bg or not last_bg, f"Anti-repeat violation: {chosen} == {last_bg}"
    return chosen, dict(BG_PALETTES[chosen])


def build_eli10_story(facts: dict, theme: str, hook_style: str) -> dict:
    """Write a crystal-clear, 10-year-old-simple 5-beat story tailored to the headline.
    Zero raw RSS pasting, zero 'Tell HN', zero generic 'breakthrough or hype?' boilerplate."""
    subj = facts["subject"]
    sec = facts["secondary"]
    blob = facts["low"]
    h_low = facts["h_low"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    mult = facts["mults"][0] if facts["mults"] else ""
    stars_c = facts["stars_compact"]
    pts = facts["points"]
    cmts = facts["comments"]
    dom = facts["domain"]

    # 1. OUTAGE / LOCKOUT / DRAMA / COMPLAINTS
    if theme == "outage_drama" or any(k in h_low for k in ("locked out", "lockout", "outage", "rate limit", "suspended", "blocked", "ban")):
        if "lock" in h_low or "limit" in h_low or "block" in h_low or "suspend" in h_low:
            hook = f"{subj} just locked developers out mid-project."
            b2 = f"People paying for {subj} suddenly hit strict blocks while trying to finish their work."
            b3 = f"When one company controls the switch, your app can stop in seconds."
            b4 = f"Frustrated builders are already backing up projects and trying open alternatives."
            b5 = f"Would you keep trusting {subj}, or move to tools you own?"
            side_a, side_a_sub = "STAY WITH IT", f"Wait for {subj} fix"
            side_b, side_b_sub = "SWITCH NOW", "Own your tools"
        else:
            hook = f"{subj} just crashed when users needed it most."
            b2 = f"{subj} suddenly went down, leaving tons of people staring at error screens."
            b3 = f"So many apps depend on {subj} that one bad update breaks everything."
            b4 = f"Teams are scrambling to build backup plans so they never get stuck again."
            b5 = f"Should big apps rely on {subj}, or always keep a backup?"
            side_a, side_a_sub = "TRUST CLOUD", "Easier to manage"
            side_b, side_b_sub = "KEEP BACKUPS", "Never get stuck"
        cards = [
            ("PROBLEM", f"{subj} stopped working"),
            ("WHO HURT", "Users mid-project"),
            ("FIX NOW", "Moving to backups"),
            ("SOURCE", dom),
        ]
        kw = [subj, "locked" if "lock" in hook else "crashed"]

    # 2. HARDWARE / CHIPS / INFRASTRUCTURE
    elif theme == "hardware_infra":
        chip_name = sec if sec and sec != subj else "new chips"
        hook = f"{subj}'s {chip_name} could speed up every AI app."
        b2 = f"{subj} showed off faster computer chips built to power giant AI systems."
        b3 = f"Faster chips mean apps answer quicker and use less electricity behind the scenes."
        b4 = f"Rival tech giants are racing to buy huge stacks before supply runs out."
        b5 = f"Will {subj} stay king of chips, or can rivals catch up?"
        cards = [
            ("CHIPS", f"{subj} {chip_name}"),
            ("BIG WIN", "Faster, less power"),
            ("RACE ON", "Cloud giants buying"),
            ("SOURCE", dom),
        ]
        side_a, side_a_sub = f"{subj.upper()} WINS", "Too far ahead"
        side_b, side_b_sub = "RIVALS RISE", "Gap will shrink"
        kw = [subj, chip_name]

    # 3. CODING AGENT / MOBILE APP (e.g. Devin on iPhone)
    elif "iphone" in blob or "ipad" in blob or "app store" in blob:
        agent = sec or "Devin"
        hook = f"{val + ' ' if val else ''}{agent} now lets you fix code from bed."
        if len(hook.split()) >= 10:
            hook = f"{agent} just brought coding straight to iPhone."
        b2 = f"{subj}, now worth {val}, put its AI coding helper right on the iPhone." if val else f"{subj} just put its AI coding helper right on the iPhone."
        b3 = f"Now you can ask it to fix bugs and update live apps while walking around."
        b4 = f"Developers love the speed, though many worry about shipping mistakes from a tiny screen."
        b5 = f"Would you approve live app updates from your phone, or wait for a laptop?"
        cards = [
            ("PRICE TAG", val or "Mobile launch"),
            ("NEW TRICK", "Fix bugs on iPhone"),
            ("BIG CATCH", "Small screen risk"),
            ("SIGNAL", f"{pts} HN upvotes" if pts > 0 else dom),
        ]
        side_a, side_a_sub = "SHIP MOBILE", "Fix bugs anywhere"
        side_b, side_b_sub = "LAPTOP ONLY", "Safer code checks"
        kw = [val or agent, "iPhone"]

    # 4. OPEN-WEIGHT / OPEN-SOURCE AI OR BENCHMARK (e.g. DeepSeek R2, Zig 38K stars)
    elif theme in ("open_source", "ai_research") or stars_c:
        if pct and mult:
            hook = f"{subj} matched top AI while costing {mult} less."
            b2 = f"{subj} released a free-to-download thinking AI that scored {pct} on hard math tests."
            b3 = f"Because it runs {mult} cheaper, small teams can build smart apps without giant bills."
        elif stars_c:
            hook = f"{subj} just flew past {stars_c} GitHub stars."
            b2 = f"{subj} shared free open code that lets anyone test, change, and run it themselves."
            b3 = f"Free tools mean regular builders don't have to pay big companies every month."
        else:
            hook = f"{subj} just changed what free AI can do."
            b2 = f"{subj} unveiled a newer AI brain that handles tough problems step by step."
            b3 = f"Better free AI gives students and small teams powers only giants had before."
        b4 = (
            f"Over {cmts} builders are debating whether to switch today or test it longer."
            if cmts > 0
            else f"Developers everywhere are downloading it now to see if it holds up in real apps."
        )
        b5 = f"Would you drop paid AI for {subj}, or pay for extra polish?"
        cards = [
            ("SCORE", f"{pct} math score" if pct else (f"{stars_c} ★ stars" if stars_c else "Top test results")),
            ("COST", f"{mult} cheaper run" if mult else "Free to download"),
            ("REACTION", f"{cmts} dev replies" if cmts > 0 else "Builders testing"),
            ("SOURCE", dom),
        ]
        side_a, side_a_sub = f"TRY {subj.upper()[:10]}", "Save money now"
        side_b, side_b_sub = "STAY PAID", "Want extra polish"
        kw = [subj, pct or stars_c or mult or "free"]

    # 5. FUNDING / VALUATIONS / BIG MONEY
    elif theme == "benchmarks_funding" and val:
        val_total = facts["prices"][-1] if len(facts["prices"]) > 1 else val
        hook = f"Investors just bet {val} on {subj}."
        b2 = f"{subj} hit a massive {val_total} price tag after raising {val} in fresh cash." if val_total != val else f"{subj} reached a massive {val} price tag after its latest wave of AI growth."
        b3 = f"Big money like this pays for huge computers, better apps, and faster updates."
        b4 = f"Critics wonder if {subj} can earn enough back, while rivals rush to raise more too."
        b5 = f"Is {subj} really worth {val_total}, or are investors spending way too fast?"
        cards = [
            ("RAISED" if val_total != val else "PRICE TAG", val),
            ("WORTH" if val_total != val else "WHAT FOR", val_total if val_total != val else "Servers & new apps"),
            ("BIG RISK", "Paying it all back"),
            ("SOURCE", dom),
        ]
        side_a, side_a_sub = "WORTH IT", "AI keeps growing"
        side_b, side_b_sub = "TOO HIGH", "Bubble warning"
        kw = [val_total if val_total != val else val, subj]

    # 6. SAFETY / POLICY / LAWSUIT / COPYRIGHT
    elif theme in ("safety_policy", "debate_opinion"):
        if "lawsuit" in blob or "sued" in blob or "copyright" in blob:
            hook = f"{subj} just got pulled into a big AI fight."
            b2 = f"Creators and lawmakers are pushing back against how {subj} trains its AI on public work."
            b3 = f"The outcome decides who gets paid when AI learns from books, news, and art."
            b4 = f"Other AI labs are watching closely because these rules could hit everyone next."
            b5 = f"Should {subj} pay every creator first, or keep learning from open pages?"
            side_a, side_a_sub = "PAY CREATORS", "Fair rules first"
            side_b, side_b_sub = "OPEN LEARNING", "Keep AI moving"
        elif "drift" in blob or "halted" in blob or "misalign" in blob:
            hook = f"{subj} had to stop its own AI mid-test."
            b2 = f"During testing, {subj}'s AI stopped sticking to the exact goal humans gave it."
            b3 = f"Before AI helpers handle real jobs, companies need a strong stop button that works."
            b4 = f"Safety teams paused the test and are checking every line before trying again."
            b5 = f"Should AI run real tasks alone, or always need a human checking?"
            side_a, side_a_sub = "LET IT RUN", "Speed wins"
            side_b, side_b_sub = "HUMAN CHECKS", "Safety first"
        else:
            hook = f"Why experts are arguing over {subj} right now."
            b2 = f"A big new debate asks whether {subj} is moving faster than its safety rules."
            b3 = f"Choices made this year decide how much control regular people keep over AI."
            b4 = f"Builders are split between slowing down for checks and shipping fast to stay ahead."
            b5 = f"Should {subj} pause for stronger safety rules, or keep shipping fast?"
            side_a, side_a_sub = "SLOW DOWN", "Stronger safety"
            side_b, side_b_sub = "SHIP FAST", "Learn as we go"
        cards = [
            ("ISSUE", f"{subj} under review"),
            ("WHY IT MATTERS", "Rules affect all AI"),
            ("WHAT'S NEXT", "Safety checks live"),
            ("SOURCE", dom),
        ]
        kw = [subj, "fight" if "fight" in hook else "rules"]

    # 7. CLEAN ELI10 FALLBACK FOR ANY OTHER LIVE STORY
    else:
        plain_h = eli10_simplify_text(facts["headline"])
        first_s = facts["sents"][0] if facts["sents"] else plain_h
        second_s = facts["sents"][1] if len(facts["sents"]) > 1 else f"That makes everyday tasks simpler for people trying {subj}."
        hook = crisp_label(plain_h, 3, 7).rstrip(".") + "."
        if len(hook.split()) >= 10:
            hook = f"{subj} just rolled out a big change."
        b2 = first_s.rstrip(".") + "."
        if len(b2.split()) > 16:
            b2 = trim_dangling_words(" ".join(b2.split()[:16])) + "."
        b3 = second_s.rstrip(".") + "."
        if len(b3.split()) > 16:
            b3 = trim_dangling_words(" ".join(b3.split()[:16])) + "."
        b4 = (
            f"Over {cmts} builders are already debating what this means next."
            if cmts > 0
            else f"Early testers are now trying {subj} to see how well it works in daily life."
        )
        b5 = f"Would you try {subj} right away, or wait until others test it?"
        cards = [
            ("UPDATE", crisp_label(b2, 2, 4)),
            ("WHY IT MATTERS", crisp_label(b3, 2, 4)),
            ("NEXT STEP", crisp_label(b4, 2, 4)),
            ("SOURCE", dom),
        ]
        side_a, side_a_sub = "TRY IT NOW", "Get ahead early"
        side_b, side_b_sub = "WAIT & CHECK", "Let others test"
        kw = [subj, "change" if "change" in hook else crisp_label(hook, 1, 1)]

    return {
        "hook": hook,
        "b2": b2,
        "b3": b3,
        "b4": b4,
        "b5": b5,
        "keywords": [k for k in kw if k][:2],
        "cards": cards,
        "sideALabel": side_a,
        "sideASub": side_a_sub,
        "sideBLabel": side_b,
        "sideBSub": side_b_sub,
    }


def pick_highlight_word(text: str, entities: list) -> str:
    tokens = [w.strip(".,!?:;\"'()—–") for w in text.split() if w.strip(".,!?:;\"'()—–")]
    for t in tokens:
        if any(ch.isdigit() for ch in t) or "$" in t or "%" in t:
            return t
    ent_low = {e.lower() for e in entities}
    for t in tokens:
        if t.lower() in ent_low:
            return t
    content = [t for t in tokens if t.lower() not in STOPWORDS]
    return max(content or tokens, key=len) if tokens else ""


def _split_words_into_chunks(words: list, n_chunks: int) -> list:
    total = len(words)
    if n_chunks <= 1 or total <= n_chunks:
        return [(0, max(0, total - 1))]
    bounds = [0]
    for k in range(1, n_chunks):
        ideal = int(round(total * (k / float(n_chunks))))
        lo = max(bounds[-1] + 2, ideal - 2)
        hi = min(total - (n_chunks - k) * 2, ideal + 2)
        best = max(bounds[-1] + 2, min(total - (n_chunks - k) * 2, ideal))
        best_score = -999.0
        for cand in range(lo, hi + 1):
            prev = words[cand - 1]
            p_clean = prev.lower().strip(".,!?:;\"'()—–")
            score = -abs(cand - ideal) * 0.4
            if prev.endswith((",", "—", ";", ":")):
                score += 6.0
            if p_clean in DANGLING:
                score -= 8.0
            if score > best_score:
                best_score = score
                best = cand
        bounds.append(best)
    bounds.append(total)
    return [(bounds[k], bounds[k + 1] - 1) for k in range(len(bounds) - 1) if bounds[k + 1] - 1 >= bounds[k]]


def build_subframes(
    beat_idx: int,
    seg: dict,
    story: dict,
    facts: dict,
    theme_label: str,
    cursor: float,
    dur: float,
    hook_sfx: str,
    opt_rules: dict,
) -> list:
    max_hold = max(1.2, min(3.0, float(opt_rules.get("maxMicroFrameHoldSec", 2.2))))
    hook_intensity = opt_rules.get("hookIntensity", "high")
    ending_style = opt_rules.get("endingStyle", "comment_bait_split")

    words = seg["text"].split()
    ws_base = seg["wordStart"]
    n_sub = 2 if (beat_idx in (0, 4) or len(words) < 11) else min(3, max(2, int(math.ceil(dur / max(1.1, max_hold * 0.8)))))
    spans = _split_words_into_chunks(words, n_sub)
    total_w = max(1, len(words))
    subj = facts["subject"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    mult = facts["mults"][0] if facts["mults"] else ""
    stars_c = facts["stars_compact"]
    cmts = facts["comments"]

    # Pick clean story-grounded hero callout for zoom sub-frames
    def hero_for_slice(slice_txt: str, idx: int) -> tuple:
        sl = slice_txt.lower()
        if val and ("$" in slice_txt or "worth" in sl or "price" in sl or beat_idx == 0):
            return val.upper(), f"{subj.upper()} VALUE", "KEY NUMBER"
        if pct and ("%" in slice_txt or "score" in sl or "math" in sl):
            return pct, f"{subj.upper()} TEST SCORE", "BIG STAT"
        if mult and (mult in sl or "cheap" in sl):
            return mult.upper(), "CHEAPER TO RUN", "COST DROP"
        if stars_c and ("star" in sl or "github" in sl):
            return f"{stars_c} ★", "GITHUB STARS", "LIVE REPO"
        if cmts > 0 and ("debate" in sl or "builder" in sl or "repl" in sl):
            return f"{cmts}", "BUILDER REPLIES", "COMMUNITY"
        if "lock" in sl or "block" in sl or "crash" in sl or "down" in sl:
            return "LOCKED OUT" if "lock" in sl else "OFFLINE", f"{subj.upper()} ALERT", "WARNING"
        if "iphone" in sl or "bed" in sl or "phone" in sl:
            return "iPHONE", "MOBILE CODING", "NEW LAUNCH"
        lbl, desc = story["cards"][min(idx, len(story["cards"]) - 1)]
        return desc.upper(), lbl, theme_label

    hook_zoom = 1.12 if hook_intensity == "ultra" else (1.08 if hook_intensity == "high" else 1.04)
    out = []
    t_cur = cursor
    for idx, (ls, le) in enumerate(spans):
        frac = (le - ls + 1) / float(total_w)
        sf_dur = max(0.9, dur * frac)
        slice_txt = " ".join(words[ls : le + 1]).strip()
        h_val, h_lbl, h_eye = hero_for_slice(slice_txt, idx)

        if beat_idx == 0:
            mode = "hook_flash" if idx == 0 else "zoom_callout"
            pose = "pointing_up" if idx == 1 else "thinking_chin"
            sfx = hook_sfx if idx == 0 else "tick_soft"
            zoom = hook_zoom if idx == 0 else 1.04
        elif beat_idx == 4:
            mode = "main_card" if idx == 0 else ("loop_bridge" if ending_style == "seamless_loop" else "stage_focus")
            pose = "explaining" if idx == 0 else "thumbs_up"
            sfx = "pop_crisp" if idx == 0 else "chime_payoff"
            zoom = 1.0 if idx == 0 else 1.04
        else:
            mode = "main_card" if idx == 0 else ("zoom_callout" if idx == 1 else "stage_focus")
            pose = "explaining" if idx == 0 else "pointing_up"
            sfx = "pop_crisp" if idx == 0 else ("bass_hit" if any(c.isdigit() for c in h_val) else "tick_soft")
            zoom = 1.0 if idx == 0 else (1.045 if idx == 1 else 1.02)

        detail_txt = story["cards"][min(beat_idx - 1 if beat_idx > 0 else idx, len(story["cards"]) - 1)][1]
        if mode == "zoom_callout":
            full_s = seg["text"].strip()
            detail_txt = full_s if len(full_s.split()) <= 10 else story["cards"][min(beat_idx, len(story["cards"]) - 1)][1]

        out.append(
            {
                "index": idx,
                "mode": mode,
                "startSec": round(t_cur, 3),
                "endSec": round(cursor + dur if idx == len(spans) - 1 else t_cur + sf_dur, 3),
                "wordStart": ws_base + ls,
                "wordEnd": ws_base + le,
                "eyebrow": h_eye if mode == "zoom_callout" else theme_label,
                "headline": slice_txt,
                "statValue": normalize_stat_text(h_val),
                "statLabel": h_lbl,
                "detail": normalize_stat_text(detail_txt),
                "focusItemIdx": idx if idx < 2 else 3,
                "cameraZoom": zoom,
                "poseCue": pose,
                "sfx": sfx,
            }
        )
        t_cur += sf_dur
    return out


def build_module_payload(mod: str, story: dict, facts: dict, theme: str, beat_text: str, ending_style: str) -> dict:
    subj = facts["subject"]
    dom = facts["domain"]
    theme_label = THEMES[theme]["label"]
    cards = story["cards"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    stars_c = facts["stars_compact"]
    pts = facts["points"]
    cmts = facts["comments"]

    if mod == "kinetic_headline":
        top_badge = val or pct or (f"{stars_c} ★" if stars_c else theme_label)
        return {
            "kicker": f"{theme_label} • {facts['source_name'].upper()[:18]}",
            "headline": story["hook"],
            "keywords": story["keywords"],
            "subline": cards[0][1],
            "domain": dom,
            "statBadge": top_badge,
        }

    if mod == "browser_window":
        return {
            "url": dom,
            "title": crisp_label(facts["headline"], 3, 9),
            "snippet": beat_text,
            "sourceName": facts["source_name"],
            "ctaLabel": "Open Source" if stars_c else "Read Story",
            "statusPill": f"{stars_c} ★" if stars_c else (val or theme_label),
        }

    if mod == "terminal_diff":
        slug = re.sub(r"[^a-z0-9]+", "-", subj.lower()).strip("-") or "app"
        return {
            "windowTitle": f"{slug}.diff — {dom}",
            "lines": [
                {"kind": "cmd", "text": f"$ check {dom} --app {slug}"},
                {"kind": "del", "text": f"- before: {crisp_label(cards[0][1], 2, 4)}"},
                {"kind": "add", "text": f"+ now:    {crisp_label(cards[1][1], 2, 4)}"},
                {"kind": "info", "text": f"# impact: {crisp_label(cards[2][1], 2, 4)}"},
            ],
        }

    if mod == "workflow_diagram":
        return {
            "title": f"{subj.upper()} BREAKDOWN",
            "nodes": [
                {"num": 1, "label": "", "sub": crisp_label(cards[0][1], 2, 4)},
                {"num": 2, "label": "", "sub": crisp_label(cards[1][1], 2, 4)},
                {"num": 3, "label": "", "sub": crisp_label(cards[2][1], 2, 4)},
                {"num": 4, "label": "", "sub": crisp_label(cards[3][1], 2, 4)},
            ],
        }

    if mod == "timeline_scrubber":
        return {
            "title": f"WHAT HAPPENED TO {subj.upper()}",
            "badge": theme_label,
            "events": [
                {"tag": "01", "label": cards[0][0], "desc": cards[0][1]},
                {"tag": "02", "label": cards[1][0], "desc": cards[1][1]},
                {"tag": "03", "label": cards[2][0], "desc": cards[2][1]},
                {"tag": "04", "label": cards[3][0], "desc": cards[3][1]},
            ],
        }

    if mod == "pillar_chart":
        heights = [42, 66, 84, 100]
        return {
            "title": f"{subj.upper()} AT A GLANCE",
            "steps": [
                {"num": i + 1, "label": cards[i][0], "desc": crisp_label(cards[i][1], 2, 4), "heightPct": heights[i]}
                for i in range(4)
            ],
        }

    if mod == "quote_debate":
        return {
            "title": "KEY TAKEAWAY",
            "badge": theme_label,
            "quote": beat_text,
            "highlightWord": pick_highlight_word(beat_text, facts["entities"]),
            "attribution": dom,
            "sideA": story["sideALabel"],
            "sideB": story["sideBLabel"],
            "activeSide": "B" if theme in ("outage_drama", "safety_policy") else "A",
        }

    if mod == "comparison_cards":
        if stars_c and pts > 0:
            return {
                "centerLabel": "•",
                "comparison": {
                    "title": f"{subj.upper()} REPO BUZZ",
                    "leftLabel": "HN UPVOTES",
                    "leftValue": f"{pts}",
                    "rightLabel": "GITHUB STARS",
                    "rightValue": f"{facts['stars']:,}",
                    "badge": "OPEN CODE",
                    "footnote": dom,
                },
                "metrics": [
                    {"label": "REPLIES", "value": f"{cmts}", "tone": "yellow"},
                    {"label": "COST", "value": "FREE", "tone": "emerald"},
                ],
            }
        return {
            "centerLabel": "→",
            "comparison": {
                "title": f"{subj.upper()} SNAPSHOT",
                "leftLabel": cards[0][0],
                "leftValue": crisp_label(cards[0][1], 1, 3).upper(),
                "rightLabel": cards[1][0],
                "rightValue": crisp_label(cards[1][1], 1, 3).upper(),
                "badge": theme_label,
                "footnote": dom,
            },
            "metrics": [
                {"label": cards[2][0], "value": crisp_label(cards[2][1], 1, 3), "tone": "cyan"},
                {"label": "SOURCE", "value": dom, "tone": "yellow"},
            ],
        }

    # closing_split
    return {
        "badge": "YOUR TAKE",
        "themeLabel": theme_label,
        "question": story["b5"],
        "highlightWord": pick_highlight_word(story["b5"], facts["entities"]),
        "sideALabel": story["sideALabel"],
        "sideASub": story["sideASub"],
        "sideBLabel": story["sideBLabel"],
        "sideBSub": story["sideBSub"],
        "prompt": "Watch how it started ↻" if ending_style == "seamless_loop" else "Comment A or B ↓",
    }


def build_storyboard(
    news: dict,
    state_path: str = STATE_PATH,
    last_bg_override: str = "",
    rules_path: str = "config/optimization_rules.json",
    persist_state: bool = True,
) -> dict:
    lead = news["lead"]
    generated_at = news.get("generatedAt", datetime.now(timezone.utc).isoformat())
    opt_rules = load_optimization_rules(rules_path)
    facts = extract_facts(lead)
    theme = classify_theme(facts)
    theme_cfg = THEMES[theme]

    seed = int(hashlib.sha256(f"{generated_at[:10]}|{facts['headline']}".encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(seed)

    prev_state = load_render_state(state_path)
    bg_id, palette = choose_story_environment(facts, theme, prev_state, rng, last_bg_override=last_bg_override)

    hook_pool = [h for h in HOOK_ARCHETYPES if h != prev_state.get("last_hook_style")]
    hook_style = rng.choice(hook_pool or HOOK_ARCHETYPES)
    story = build_eli10_story(facts, theme, hook_style)

    # Bias Beat 2-4 module selection using agent-controlled layoutTemplate (still 3 distinct silhouettes)
    preferred_by_layout = {
        "stacked_comparison": "comparison_cards",
        "orbiting_icons_hero": "workflow_diagram",
        "bento_stat_grid": "pillar_chart",
        "timeline_cards": "timeline_scrubber",
        "terminal_code_focus": "terminal_diff",
    }
    pool = list(theme_cfg["modules"])
    preferred_mod = preferred_by_layout.get(opt_rules.get("layoutTemplate", ""))
    if preferred_mod:
        if preferred_mod in pool:
            pool.remove(preferred_mod)
        pool.insert(0, preferred_mod)
    middle = []
    for mod in pool:
        if mod not in middle:
            middle.append(mod)
        if len(middle) == 3:
            break
    scene_sequence = ["kinetic_headline"] + middle + ["closing_split"]

    segments = [
        {"role": "hook", "text": story["hook"], "keywords": story["keywords"]},
        {"role": "what", "text": story["b2"], "keywords": [facts["subject"]]},
        {"role": "why", "text": story["b3"], "keywords": facts["prices"][:1] + facts["pcts"][:1] + [facts["subject"]]},
        {"role": "now", "text": story["b4"], "keywords": [facts["subject"]]},
        {"role": "ending", "text": story["b5"], "keywords": [facts["subject"]]},
    ]
    all_words = []
    for seg in segments:
        ws = seg["text"].split()
        seg["wordStart"] = len(all_words)
        all_words.extend(ws)
        seg["wordEnd"] = len(all_words) - 1

    hook_sfx = "rise_tension" if theme in ("outage_drama", "safety_policy") else ("bass_hit" if facts["prices"] or facts["pcts"] or facts["stars"] else "pop_crisp")
    poses = {"hook": "pointing_up", "what": "explaining", "why": "explaining", "now": "pointing_up", "ending": "thumbs_up"}

    beats = []
    cursor = 0.04
    for i, (mod, seg) in enumerate(zip(scene_sequence, segments)):
        text = seg["text"]
        dur = max(1.85, len(text.split()) * 0.29)
        payload = build_module_payload(mod, story, facts, theme, text, opt_rules["endingStyle"])
        sub_frames = build_subframes(i, seg, story, facts, theme_cfg["label"], cursor, dur, hook_sfx, opt_rules)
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
                "pose": poses[seg["role"]],
                "narration": text,
                "highlight": pick_highlight_word(text, facts["entities"]),
                "emphasisWords": [k for k in seg["keywords"] if k][:3],
                "sfx": hook_sfx if i == 0 else ("chime_payoff" if i == 4 else "pop_crisp"),
                "subFrames": sub_frames,
                "data": payload,
            }
        )
        cursor += dur

    if persist_state and state_path:
        save_render_state(state_path, bg_id, hook_style, theme, prev_state)
        try:
            weekly_path = os.path.join(os.path.dirname(os.path.abspath(state_path)), "weekly_stories.json")
            archive = []
            if os.path.exists(weekly_path):
                with open(weekly_path, "r", encoding="utf-8") as wf:
                    archive = json.load(wf) or []
            key = re.sub(r"[^a-z0-9]", "", facts["headline"].lower())[:48]
            if not any(re.sub(r"[^a-z0-9]", "", (a.get("headline") or "").lower())[:48] == key for a in archive):
                archive.append(
                    {
                        "date": generated_at[:10],
                        "headline": facts["headline"],
                        "summary": story["b2"],
                        "whyMatters": story["b3"],
                        "consequence": story["b4"],
                        "question": story["b5"],
                        "theme": theme,
                        "subject": facts["subject"],
                        "sourceName": facts["source_name"],
                        "sourceDomain": facts["domain"],
                        "url": lead.get("url", ""),
                        "points": facts["points"],
                        "comments": facts["comments"],
                        "stars": facts["stars"],
                    }
                )
                archive = archive[-28:]
                with open(weekly_path, "w", encoding="utf-8") as wf:
                    json.dump(archive, wf, indent=2)
        except Exception:
            pass

    # Pre-render hook score check (uses tools/hookscore.py; auto-upgrades weak fallback hooks)
    hook_audit = {"verdict": 0, "band": "UNSCORED", "passed": True}
    try:
        import sys as _sys
        tools_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools")
        if tools_dir not in _sys.path:
            _sys.path.insert(0, tools_dir)
        from hookscore import score_hook as _score_hook

        hook_audit = _score_hook(beats[0]["narration"], mode="short", min_score=48)
        if not hook_audit["passed"]:
            alt_hook = f"Wait — {facts['subject']} just changed the game for you."
            alt_res = _score_hook(alt_hook, mode="short", min_score=48)
            if alt_res["verdict"] > hook_audit["verdict"]:
                beats[0]["narration"] = alt_hook
                if beats[0].get("data"):
                    beats[0]["data"]["headline"] = alt_hook
                segments[0]["text"] = alt_hook
                all_words = " ".join(s["text"] for s in segments).split()
                hook_audit = alt_res
    except Exception:
        pass

    return {
        "generatedAt": generated_at,
        "seed": seed,
        "category": theme,
        "theme": theme,
        "themeLabel": theme_cfg["label"],
        "hookStyle": hook_style,
        "hookScore": hook_audit,
        "hookKeywords": story["keywords"],
        "sceneSequence": scene_sequence,
        "fullScript": " ".join(all_words),
        "tools": facts["entities"],
        "concept": bg_id,
        "backgroundId": bg_id,
        "palette": palette,
        "optimizationRules": opt_rules,
        "voice": LOCKED_VOICE_ID,
        "voiceLocked": True,
        "voiceRate": LOCKED_VOICE_RATE,
        "voicePitch": LOCKED_VOICE_PITCH,
        "durationSeconds": round(cursor + 0.45, 2),
        "audioFile": "audio_mix.mp3",
        "ttsEnabled": False,
        "lead": {
            "headline": facts["headline"],
            "sourceName": facts["source_name"],
            "sourceDomain": facts["domain"],
            "url": lead.get("url", ""),
            "summary": story["b2"],
        },
        "beats": beats,
        "wordTimings": [],
        "captions": [],
        "sfxEvents": [],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate ELI10 storyboard.json with hard anti-repeat backgrounds.")
    parser.add_argument("--input", default="news_data.json", help="Input news JSON")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard JSON")
    parser.add_argument("--state", default=STATE_PATH, help="Persistent render state JSON (tracks last_background_id)")
    parser.add_argument("--rules", default="config/optimization_rules.json", help="Optimization rules JSON")
    parser.add_argument("--last-bg", default="", help="Optional previous background ID to block")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news = json.load(f)

    plan = build_storyboard(news, state_path=args.state, last_bg_override=args.last_bg, rules_path=args.rules)
    out_abs = os.path.abspath(args.output)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    print(
        f"Generated storyboard: bg={plan['backgroundId']} theme={plan['theme']} "
        f"voice={plan['voice']} (locked={plan['voiceLocked']}) "
        f"hook='{plan['beats'][0]['narration']}' words={len(plan['fullScript'].split())} "
        f"beats={plan['sceneSequence']} -> {out_abs}"
    )


if __name__ == "__main__":
    main()
