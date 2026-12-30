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
  6. STRICT FACTUAL GROUNDING: Narration, on-screen stat cards, terminal snippets,
     and the A/B ending prompt MUST stick strictly to the exact facts, product names,
     and numbers present in the fetched article headline and summary. Never invent
     or substitute terms (e.g. never turn a vibe-codable $99 phone OS article into
     "Linux unveiled a new AI brain").
"""

import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
import math
import os
import random
import re

LOCKED_VOICE_ID = "en-US-AndrewMultilingualNeural"
LOCKED_VOICE_RATE = "+10%"
LOCKED_VOICE_PITCH = "+4Hz"

GROUNDING_PROMPT_RULE = (
    "STRICT GROUNDING RULE: The narration, on-screen stat cards, terminal snippets, "
    "and A/B ending prompt MUST stick strictly to the exact facts, product names, and "
    "numbers present in the fetched article headline and summary. Never invent or "
    "substitute terms (e.g., never turn a vibe-codable $99 phone OS article into "
    "'Linux unveiled a new AI brain')."
)

CARD_DEDUP_PROMPT_RULE = (
    "DISTINCT CARD RULE: On-screen cards (comp_left, comp_right, terminal, metric_* "
    "including metric_KEY POINT, workflow, timeline) MUST show short, distinct, punchy "
    "3-6 word stats, labels, or takeaways that complement voiceover pillars instead of "
    "copying pillar#1/pillar#3 text or mirroring another card. Never include raw "
    "engagement counts ('187 replies', '267 comments') or bare domains."
)

CONSUMER_IMPACT_PROMPT_RULE = (
    "CONSUMER-IMPACT & COMPLETE-SENTENCE RULE: Prioritize concrete consumer impact — "
    "state clearly what user data is collected or changed (e.g., voice chats, gameplay "
    "recordings, error screenshots, account telemetry) and whether opt-out controls are "
    "missing or mandatory — instead of listing dry corporate bureaucracy, regional legal "
    "boilerplate, or web page version numbers. Every spoken line MUST end on a complete, "
    "grammatically sound sentence — never truncate mid-sentence (e.g., 'under a separate.', "
    "'covered developing and optimizing.'), and never show broken card fragments like "
    "'UNTIL NOW NONE'."
)

PLAIN_ENGLISH_JARGON_RULE = (
    "PLAIN-ENGLISH JARGON RULE: Never drop technical jargon without translating it right "
    "away in everyday words a non-coder understands on the first listen (for example: "
    "'vulnerability' -> 'security flaw, a weak spot attackers can abuse'; "
    "'exploit' -> 'trick that abuses a flaw'; 'backdoor' -> 'secret hidden entry'; "
    "'zero-day' -> 'brand-new flaw with no fix yet'; 'trojan' -> 'harmful app disguised as normal'; "
    "'malware' -> 'harmful software'; 'inference' -> 'running the AI to answer'; "
    "'latency' -> 'wait time before it replies'; 'open-weight' -> 'free to download and run yourself')."
)

JARGON_PLAIN_MAP = {
    "vulnerability": "a weak spot in software attackers can abuse",
    "trojan": "hidden harmful software disguised as a normal app",
    "malware": "harmful software meant to steal data or break in",
    "backdoor": "a secret hidden entry that skips security checks",
    "zero-day": "a brand-new security flaw with no fix ready yet",
    "exploit": "a trick that abuses a software flaw",
    "rate limit": "a cap that blocks you after too many requests",
    "open-weight": "free to download and run yourself",
    "inference": "running the AI to get an answer",
    "latency": "the wait time before an app responds",
    "hallucination": "an AI making up a wrong answer confidently",
    "benchmark": "a standardized speed or accuracy test",
}


def explain_unexplained_jargon(text: str, script_context: str = "") -> str:
    """Append or substitute concise plain-English phrasing when jargon appears unexplained."""
    if not text:
        return text
    ctx_low = (script_context or text).lower()
    explainer_cues = (
        "meaning ", "which means", "basically ", "in other words", "weak spot",
        "harmful software", "hidden entry", "security flaw", "wait time",
        "free to download", "standardized speed", "making up a wrong",
        "trick that abuses", "cap that blocks", "no fix ready",
    )
    out = text
    for term, plain in JARGON_PLAIN_MAP.items():
        pat = re.compile(rf"\b({re.escape(term)})\b", re.I)
        if not pat.search(out):
            continue
        gloss_words = [w for w in re.findall(r"[a-z]{4,}", plain.lower()) if w not in ("that", "with", "into", "from", "your", "this")]
        already_explained = any(c in ctx_low for c in explainer_cues) or sum(1 for w in gloss_words if w in ctx_low) >= 2
        if already_explained:
            continue
        # Only explain once per call so copy stays tight and natural
        out = pat.sub(lambda m: f"{m.group(1)} ({plain})", out, count=1)
        ctx_low += f" {plain}"
    return out


RUBRIC_SELF_CHECK_RULE = (
    "RUBRIC SELF-CHECK (>= 9.2/10 TARGET): Verify all 5 axes before finalizing — "
    "(1) contextDepth: cite concrete facts from the full article body (never headline/comments only); "
    "(2) clarityForNonExperts: short sentences (<=18 words) and translate every jargon term immediately; "
    "(3) noRepetition: zero echoed headlines across beats or duplicated card labels; "
    "(4) cleanMetadata: zero raw counts ('187 replies', '267 comments'), bare domains, markdown filenames "
    "(CONTRIBUTING.md, SECURITY.md), or repo paths (eval_results/); "
    "(5) toneMatchedCta: end with a story-matched question (never 'TRY IT vs WAIT' on security/outage stories)."
)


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
    "Sony", "PlayStation", "PS5", "PS4", "Nintendo", "Xbox", "Steam",
    "Discord", "TikTok", "Reddit", "Samsung", "Uber", "Spotify",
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
    "without", "beyond", "within", "above", "below", "toward", "towards",
    "is", "are", "was", "were", "its", "their", "your", "my", "our", "his", "her",
    "be", "been", "being", "than", "then", "where", "who", "whom", "whose",
    "which", "when", "they", "we", "he", "she", "i", "it", "now", "can", "could",
    "will", "would", "should", "may", "might", "must", "just", "also", "even",
    "still", "already", "almost", "nearly", "about", "around", "before",
    "after", "until", "since", "because", "unless", "very", "really", "actually",
    "quite", "either", "neither", "both", "each", "every", "any", "some", "such",
    "no", "not", "never", "always", "only", "none", "more", "less", "many", "most",
    "merge", "assign", "unveiled", "reached", "launched", "valued", "cutting",
    "separate", "additional", "specific", "different", "following", "existing",
    "previous", "current", "updated", "revised", "certain", "various", "multiple",
    "several", "special", "dedicated", "broader", "wider", "newer", "older",
    "developing", "optimizing", "improving", "including", "involving", "concerning",
    "regarding", "covering", "allowing", "requiring", "providing", "using", "making",
    "building", "creating", "managing", "training", "collecting", "sharing",
    "storing", "processing",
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


def strip_raw_metadata(text: str) -> str:
    """Strip raw HN comment/reply/point counts, URLs, and bare domains from voiceover, timelines, and card copy."""
    s = (text or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"^(?:tell|show|ask|launch)\s+hn\s*:\s*", "", s.strip(), flags=re.I)
    s = re.sub(r"\b(?:Article URL|Comments URL)\s*:.*", " ", s, flags=re.I)
    s = RAW_COUNT_LABEL_RE.sub(" ", s)
    s = re.sub(r"\bTrending on Hacker News with \d+ points[^.!?]*[.!?]?", " ", s, flags=re.I)
    s = re.sub(
        r"\b(?:over|with|has|got|reached|drew|sparked|garnered|received)\s+" + RAW_COUNT_RE.pattern,
        " ",
        s,
        flags=re.I,
    )
    s = RAW_COUNT_RE.sub(" ", s)
    s = re.sub(r"\b(?:on|at|via|from|source:)\s+" + BARE_DOMAIN_RE.pattern, " ", s, flags=re.I)
    s = BARE_DOMAIN_RE.sub(" ", s)
    s = re.sub(r"\(\s*[,.;:–-]*\s*\)", " ", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"\b(?:on|at|via|from|with|and|or)\s*([,.;:!?]|$)", r"\1", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .;-–|:,")
    return s


def clean_source_display_name(source_name: str, domain: str = "") -> str:
    """Return a clean human-readable source label without bare domains (e.g. never 'twitter.com')."""
    raw = (source_name or "").strip()
    low = raw.lower()
    if not raw or BARE_DOMAIN_RE.search(raw):
        dlow = (domain or raw).lower()
        if "ycombinator" in dlow or "hacker news" in low:
            return "Hacker News"
        if "techcrunch" in dlow:
            return "TechCrunch AI"
        if "theverge" in dlow:
            return "The Verge"
        if any(tok in dlow for tok in ("twitter", "x.com", "threads.net", "bsky.app")):
            return "online reports"
        if "github" in dlow:
            return "GitHub"
        base = re.sub(r"\.[a-z0-9.-]+$", "", dlow).replace("www.", "").strip(" .-")
        return base.title() if base else "tech reports"
    return raw


def strip_raw_hn_and_rss(text: str) -> str:
    return strip_raw_metadata(text)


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
    s = strip_raw_metadata(text)
    s = normalize_stat_text(s)
    for pat, repl in JARGON_SWAPS:
        s = re.sub(pat, repl, s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def trim_dangling_words(text: str) -> str:
    words = text.strip(" ,;:-–—").split()
    while words and words[-1].lower().strip(".,;:!?\"'()") in DANGLING:
        words.pop()
    return " ".join(words)


_BUREAUCRATIC_RE = re.compile(
    r"\b(?:"
    r"(?:web\s+)?page\s+version\b|"
    r"(?:version|ver\.?)\s*\d+(?:\.\d+)*\b|"
    r"\bv\d+\.\d+(?:\.\d+)*\b|"
    r"section\s+\d+(?:\.\d+)*\b|"
    r"subsection\s+\d+(?:\.\d+)*\b|"
    r"appendix\s+[a-z0-9]+\b|"
    r"effective\s+(?:date|as\s+of|starting|from)\b|"
    r"last\s+updated\s+(?:on\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d)|"
    r"governing\s+law\b|"
    r"binding\s+arbitration\b|"
    r"registered\s+(?:office|address)\b|"
    r"jurisdiction(?:s)?\s+(?:list|table|matrix|page)\b|"
    r"terms\s+numbering\b|"
    r"localized\s+(?:page|version)\b|"
    r"revision\s+history\b|"
    r"archived\s+copy\b|"
    r"document\s+id\b|"
    r"cookie\s+banner\b|"
    r"legal\s+entity\s+name\b"
    r")",
    re.IGNORECASE,
)

_FRAGMENT_LABEL_RE = re.compile(
    r"(?:"
    r"\b(?:until now|up to now|so far|right now|as of now)\s+none\b|"
    r"^(?:until now|up to now|so far|as of|under a|in a|for a|covered)\b$|"
    r"\b(?:under|in|on|at|for|with|from|to|by)\s+(?:a|an|the)(?:\s+separate|\s+new|\s+other)?$|"
    r"\b(?:and|or)\s+[a-z]{4,}ing$"
    r")",
    re.IGNORECASE,
)

_CONSUMER_DATA_TERMS = (
    "voice chat", "voice chats", "voice message", "voice messages", "voice data",
    "gameplay", "recording", "recordings", "screenshot", "screenshots",
    "microphone", "camera", "location", "biometric", "chat log", "chat logs",
    "personal data", "user data", "messages", "photos", "audio", "history",
    "telemetry", "serial number", "hardware", "passwords", "contacts",
    "browsing", "private data", "train ai", "ai training", "machine learning",
    "train its", "train models", "training data", "scraped", "scraping",
)

_CONSUMER_CONTROL_TERMS = (
    "opt out", "opt-out", "no opt-out", "no opt out", "zero opt-out",
    "cannot opt out", "can't opt out", "opt in", "opt-in", "consent",
    "permission", "automatically accept", "auto-opt", "cannot turn off",
    "can't turn off", "no switch", "mandatory", "forced", "keep using",
    "delete", "privacy setting", "without asking", "without permission",
    "by default", "tracking", "disable",
)

_CONSUMER_STAKE_TERMS = (
    "your account", "your data", "your voice", "your console", "your phone",
    "players", "users", "customers", "consumers", "gamers", "developers",
    "builders", "locked out", "price", "cost", "free", "ban", "outage",
    "security", "risk", "flaw", "breach", "leak", "warning", "privacy",
)

_INCOMPLETE_TAIL_RE = re.compile(
    r"(?:"
    r"[,;:—–-]\s*$|"
    r"\b(?:a|an|the|this|that|their|your|our|its|under\s+a|in\s+a|for\s+a)\s+"
    r"(?:separate|different|new|single|specific|broader|major|wider|newer|older|"
    r"larger|smaller|legal|global|updated|revised|certain|special|dedicated|full|"
    r"partial|similar|combined|main|primary|secondary|internal|external|public|"
    r"private|paid|free|local|remote)$|"
    r"\b(?:and|or)\s+[a-z]{4,}ing$|"
    r"\b(?:covered|including|involving|requires|allows|uses|trains|collects|means|"
    r"lets|adds|sets|gives|keeps|makes|takes|brings|faces|holds|reads|writes|runs|"
    r"checks|tests|stores|shares|sends|pulls|pushes|starts|stops|ends|builds|"
    r"creates|changes|updates)\s+[a-z]{4,}ing$|"
    r"\b(?:until now|up to now|so far)\s+none$|"
    r"\b(?:according to|based on|such as|known as|part of|due to|instead of|out of|up to|next to)$"
    r")",
    re.IGNORECASE,
)

_ORPHAN_PREFIX_RE = re.compile(
    r"^(?:until now|up to now|previously|meanwhile|however|additionally|furthermore|"
    r"as of today|as noted|according to [^,]+,\s*|under a separate [^,]+,\s*)\s*",
    re.IGNORECASE,
)


def _is_bureaucratic_metadata_sentence(text: str) -> bool:
    """Return True for dry legal/version/page-history sentences that bury consumer impact."""
    s = (text or "").strip()
    if not s:
        return True
    low = s.lower()
    if _BUREAUCRATIC_RE.search(s):
        # Keep only if it ALSO names strong concrete consumer data/opt-out impact
        has_data = any(t in low for t in _CONSUMER_DATA_TERMS)
        has_ctrl = any(t in low for t in _CONSUMER_CONTROL_TERMS)
        if not (has_data and has_ctrl):
            return True
    # Pure region/version catalog sentences like "Updated privacy page in Kazakhstan, Armenia, and Georgia."
    if re.search(r"\b(?:privacy\s+(?:page|notice|document)|terms\s+(?:page|document))\b", low) and not any(
        t in low for t in _CONSUMER_DATA_TERMS + _CONSUMER_CONTROL_TERMS
    ):
        return True
    return False


def _is_fragment_label(text: str) -> bool:
    """Detect truncated/broken short card labels like 'UNTIL NOW NONE' or 'UNDER A SEPARATE'."""
    s = re.sub(r"\s+", " ", (text or "").strip()).strip(" .,:;!?—–-")
    if not s:
        return True
    low = s.lower()
    if _FRAGMENT_LABEL_RE.search(s):
        return True
    if low in DANGLING or low in {"none", "null", "n/a", "untitled"}:
        return True
    words = s.split()
    last = words[-1].lower().strip(".,;:!?\"'()")
    if len(words) >= 2 and last in DANGLING:
        return True
    if re.search(r"\b(?:until\s+now|so\s+far)\s+none\b", low):
        return True
    return False


def _is_incomplete_sentence(text: str) -> bool:
    """Return True if a spoken line is truncated mid-sentence or ends on a dangling fragment."""
    raw = (text or "").strip()
    if not raw:
        return True
    body = raw.rstrip(".!?").strip()
    if not body:
        return True
    if body.count("(") > body.count(")") or body.count("[") > body.count("]"):
        return True
    words = body.split()
    if len(words) < 3:
        return True
    if len(words) <= 4 and re.match(r"^(?:[A-Z][a-z]+,\s*)+[A-Z][a-z]+$", body):
        return True
    if _INCOMPLETE_TAIL_RE.search(body):
        return True
    last_tok = words[-1].lower().strip(".,;:!?\"'()")
    if not last_tok or last_tok in DANGLING:
        return True
    if re.match(r"^[^\w$%]+$", words[-1]):
        return True
    return False


def _split_complete_clause(body: str, max_words: int = 24) -> str:
    """Return a clean, grammatically complete prefix clause up to `max_words` if one exists."""
    # Prefer hard clause separators first (semicolon, em-dash, colon), then commas.
    for sep_re in (r"\s*[;—–:]\s+", r",\s+(?=(?:and|but|so|yet|while|which|meaning|allowing|giving|letting)\b|[^,]{18,}$)", r",\s+"):
        best = ""
        for m in re.finditer(sep_re, body, re.IGNORECASE):
            left = body[: m.start()].strip(" ,;:-–—")
            lw = len(left.split())
            if 6 <= lw <= max_words and not _is_incomplete_sentence(left):
                best = left
        if best:
            return best
    return ""


def ensure_complete_sentence(text: str, fallback: str = "", max_words: int = 24) -> str:
    """Ensure a spoken line ends on a complete, grammatically sound sentence — NEVER slicing mid-thought."""
    raw = (text or "").strip()
    end_punct = "?" if raw.endswith("?") else ("!" if raw.endswith("!") else ".")
    cleaned = strip_raw_metadata(raw)
    if not cleaned:
        fb = strip_raw_metadata(fallback).strip()
        if not fb:
            return ""
        fb_p = "?" if fb.endswith("?") else ("!" if fb.endswith("!") else ".")
        return fb.rstrip(".!?") + fb_p

    body = cleaned.rstrip(".!?").strip()
    # If already complete and concise, keep verbatim.
    if not _is_incomplete_sentence(body):
        if len(body.split()) <= max_words:
            return body + end_punct
        clause = _split_complete_clause(body, max_words=max_words)
        if clause:
            return clause + end_punct
        # Prefer keeping the full complete sentence over mutilating it mid-thought.
        if len(body.split()) <= 34:
            return body + end_punct
        longer_clause = _split_complete_clause(body, max_words=34)
        if longer_clause:
            return longer_clause + end_punct

    # Sentence was already truncated or incomplete: recover last complete clause, never guess words.
    clause = _split_complete_clause(body, max_words=max(max_words, 30))
    if clause and not _is_incomplete_sentence(clause):
        return clause + end_punct

    # Try stripping trailing broken prepositional/adjective tail only if remaining prefix is complete.
    stripped = re.sub(
        r"\s+(?:under|in|on|at|for|with|from|to|by|about|regarding|covering|including|"
        r"such\s+as|based\s+on|according\s+to)\s+(?:a|an|the)?\s*[a-z-]*$",
        "",
        body,
        flags=re.IGNORECASE,
    ).strip(" ,;:-–—")
    if stripped != body and len(stripped.split()) >= 6 and not _is_incomplete_sentence(stripped):
        return stripped + end_punct

    fb = strip_raw_metadata(fallback).strip()
    if fb:
        fb_p = "?" if fb.endswith("?") else ("!" if fb.endswith("!") else ".")
        fb_body = fb.rstrip(".!?").strip()
        if fb_body and not _is_incomplete_sentence(fb_body):
            return fb_body + fb_p
    return ""


def _consumer_impact_score(sent: str, headline: str = "") -> float:
    """Rank sentences favoring concrete consumer impact over dry corporate bureaucracy."""
    s = (sent or "").strip()
    if not s or _is_incomplete_sentence(s):
        return -20.0
    low = s.lower()
    score = 0.0
    data_hits = sum(1 for t in _CONSUMER_DATA_TERMS if t in low)
    ctrl_hits = sum(1 for t in _CONSUMER_CONTROL_TERMS if t in low)
    stake_hits = sum(1 for t in _CONSUMER_STAKE_TERMS if t in low)
    score += min(3, data_hits) * 3.5
    score += min(3, ctrl_hits) * 3.5
    score += min(3, stake_hits) * 1.4
    if _BUREAUCRATIC_RE.search(s):
        score -= 5.5
    if _is_bureaucratic_metadata_sentence(s):
        score -= 4.5
    # Slight preference for crisp spoken length (8-22 words)
    wc = len(s.split())
    if 8 <= wc <= 22:
        score += 1.5
    elif wc > 30:
        score -= 2.0
    # Avoid repeating headline verbatim
    if headline and _card_similarity(s, headline) >= 0.72:
        score -= 4.0
    return score


def _pick_ranked_sentences(facts: dict, max_n: int = 6) -> list[str]:
    """Return complete, non-bureaucratic source sentences ordered by consumer-impact relevance."""
    headline = facts.get("headline", "")
    candidates = []
    for idx, raw_s in enumerate(facts.get("sents") or []):
        clean = ensure_complete_sentence(raw_s, fallback="", max_words=24)
        if not clean or _is_incomplete_sentence(clean):
            continue
        sc = _consumer_impact_score(clean, headline=headline)
        # Small tie-breaker preserving article order for equally strong sentences
        candidates.append((sc, -idx, idx, clean))
    candidates.sort(reverse=True)
    out = []
    seen = set()
    for sc, _, _, clean in candidates:
        if sc <= -10.0:
            continue
        key = _norm_card_text(clean)[:48]
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= max_n:
            break
    return out


def crisp_label(text: str, min_w: int = 2, max_w: int = 5, fallback: str = "Key update") -> str:
    raw = (text or "").strip()
    if re.match(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$", raw, re.I):
        return raw.lower()
    s = eli10_simplify_text(raw)
    s = _ORPHAN_PREFIX_RE.sub("", s).strip(" ,;:-–—")
    # Avoid slicing mid-fragment inside raw legal/version text
    if _is_fragment_label(s):
        return fallback
    words = [w.strip(".,;:()\"'") for w in s.split() if w.strip(".,;:()\"'")]
    if len(words) > max_w:
        words = words[:max_w]
    out = trim_dangling_words(" ".join(words))
    # Strip any trailing incomplete fragment pattern left after word trimming
    if out and _is_fragment_label(out):
        trimmed_words = out.split()
        while trimmed_words and _is_fragment_label(" ".join(trimmed_words)):
            trimmed_words.pop()
        out = trim_dangling_words(" ".join(trimmed_words))
    if len(out.split()) < min_w or _is_fragment_label(out):
        # Try scanning remaining non-dangling content words instead of returning broken stubs
        fb_clean = strip_raw_metadata(fallback) or "Key update"
        return fb_clean[:1].upper() + fb_clean[1:]
    return out[:1].upper() + out[1:] if out else fallback


def compact_stars(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n) if n > 0 else ""


def extract_facts(lead: dict) -> dict:
    headline = strip_raw_metadata(lead.get("headline", ""))
    article_body = strip_raw_metadata(lead.get("articleBody", ""))
    raw_summary = strip_raw_metadata(lead.get("summary", ""))
    summary = article_body if len(article_body.split()) > len(raw_summary.split()) else raw_summary
    comments_text = strip_raw_metadata(lead.get("commentsText", "") or " | ".join(lead.get("topComments") or []))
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

    # Prefer a leading product/model name (e.g. 'Marlin-4B, ... beating Mistral 24B')
    # over competitor/baseline names that appear only after comparison cues.
    m_lead_model = re.match(
        r"^\s*([A-Z][A-Za-z0-9._-]*(?:-\d[A-Za-z0-9._-]*|\d[A-Za-z0-9._-]*))(?:\s*[,:;]|\s+(?:is|beats?|beating|vs\.?|versus|hits?|cuts?|runs?))",
        headline,
    )
    if m_lead_model:
        lead_tok = m_lead_model.group(1).strip(".,;:")
        if lead_tok.lower() not in STOPWORDS and lead_tok.lower() not in {e.lower() for e in entities}:
            first_ent_pos = found_h[0][0] if found_h else len(headline)
            prefix_before_first = headline[:first_ent_pos].lower()
            if not found_h or re.search(r"\b(?:beat|beats|beating|vs\.?|versus|against|outperforms?|replaces?|faster than|better than)\b", prefix_before_first):
                entities.insert(0, lead_tok)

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

    repo_meta_noise = (
        "contributing.md", "security.md", "code of conduct", "license.md",
        "changelog.md", "readme.md", "vulnerability disclosure", "eval_results/",
        ".github/workflows", "pull request", "issue template", "dockerfile",
    )
    raw_sent_list = [s for s in (lead.get("summarySentences") or []) if isinstance(s, str) and len(s.strip()) >= 22]
    if summary and len(re.split(r"(?<=[.!?])\s+", summary)) > len(raw_sent_list):
        raw_sent_list = [s.strip() for s in re.split(r"(?<=[.!?])\s+", summary) if len(s.strip()) >= 22]
    raw_sent_list = [
        s for s in raw_sent_list
        if not any(rm in s.lower() for rm in repo_meta_noise)
    ]
    sents = [eli10_simplify_text(s) for s in raw_sent_list]
    sents = [s for s in sents if len(s.split()) >= 5]

    comment_sents = [
        eli10_simplify_text(c)
        for c in re.split(r"\s*\|\s*|(?<=[.!?])\s+", comments_text)
        if len(c.strip().split()) >= 7
    ]

    dom = clean_root_domain(lead.get("sourceDomain") or lead.get("url", ""))
    src_name = clean_source_display_name(lead.get("sourceName", ""), dom)

    return {
        "headline": headline,
        "summary": summary,
        "raw_summary": raw_summary or summary,
        "article_word_count": int(lead.get("articleWordCount") or len(summary.split())),
        "comments_text": comments_text,
        "comment_sents": comment_sents,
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
        "domain": dom,
        "source_name": src_name,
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
    """Write a crystal-clear, 10-year-old-simple 5-beat story strictly grounded in the
    fetched article headline and summary. Zero raw RSS pasting, zero fabricated claims,
    zero substituted terms (never turn a $99 phone OS into 'Linux unveiled a new AI brain')."""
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
    plain_h = eli10_simplify_text(facts["headline"])
    src_name = facts["source_name"] or dom

    ranked_sents = _pick_ranked_sentences(facts, max_n=8)

    def _grounded_sent(idx: int, max_words: int = 24) -> str:
        # Prefer consumer-impact ranked complete sentences; fall back to raw order only if complete.
        if idx < len(ranked_sents):
            return ensure_complete_sentence(ranked_sents[idx], fallback="", max_words=max_words)
        if idx < len(facts["sents"]):
            return ensure_complete_sentence(facts["sents"][idx], fallback="", max_words=max_words)
        return ""

    def _comment_sent(idx: int = 0, max_words: int = 22) -> str:
        c_list = facts.get("comment_sents") or []
        scored = []
        for c_i, raw_c in enumerate(c_list):
            clean = ensure_complete_sentence(raw_c, fallback="", max_words=max_words)
            if clean and not _is_incomplete_sentence(clean):
                scored.append((_consumer_impact_score(clean, headline=facts["headline"]), -c_i, clean))
        scored.sort(reverse=True)
        if idx < len(scored):
            return scored[idx][2]
        return ""

    def _detail_b4(fallback_text: str) -> str:
        return _grounded_sent(2) or _comment_sent(0) or ensure_complete_sentence(fallback_text, fallback=f"Observers are tracking how {subj} responds next.")

    has_lockout = any(k in h_low for k in ("locked out", "lockout", "rate limit", "usage limit", "suspended", "blocked", "ban ", "banned"))
    has_outage = any(k in h_low for k in ("outage", "went down", "is down", "crash", "crashed", "offline"))
    has_privacy_data = any(k in blob for k in ("privacy policy", "privacy", "terms of service", "updated terms", "opt out", "opt-out", "ai training", "train ai", "machine learning")) and any(
        k in blob for k in _CONSUMER_DATA_TERMS + _CONSUMER_CONTROL_TERMS
    )
    has_ethics_drama = any(k in blob for k in ("trojan", "malware", "hacked", "breach", "scam", "stolen", "stole", "without credit", "plagiar", "lawsuit", "sued", "allegation", "accused", "banned"))
    has_chip_news = theme == "hardware_infra" and any(k in h_low for k in ("chip", "chips", "gpu", "gpus", "nvidia", "silicon", "semiconductor", "amd", "intel", "tsmc", "data center", "datacenter", "server", "rack", "blackwell", "rubin", "tpu"))
    has_funding_news = bool(val) and any(k in blob for k in ("valuation", "valued", "raises", "raised", "funding", "series ", "ipo", "worth"))
    has_named_mobile_agent = ("iphone" in blob or "ipad" in blob or "app store" in blob) and (
        "devin" in blob or ("coding" in blob and "agent" in blob)
    )
    has_benchmark_claim = bool(pct and mult) and any(k in blob for k in ("math", "benchmark", "score", "test", "cost", "cheap", "less"))

    # 1. OUTAGE / LOCKOUT (only when headline explicitly reports lockout or outage)
    if has_lockout or has_outage:
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        if has_lockout:
            hook = f"{subj} just locked users out mid-project." if "lock" in h_low else f"{crisp_label(plain_h, 3, 8).rstrip('.')}."
            b2 = s0 or f"{plain_h.rstrip('.')}."
            b3 = s1 or f"This directly affects people relying on {subj} access."
            b4 = _detail_b4(f"Builders are reviewing alternatives while watching {src_name} for updates on {subj}.")
            b5 = f"Would you stay with {subj}, or switch to another option?"
            side_a, side_a_sub = f"STAY: {subj.upper()[:8]}", "Keep current setup"
            side_b, side_b_sub = "SWITCH", "Move off platform"
            status_lbl = "ACCESS ISSUE"
        else:
            hook = f"{subj} just went down in a reported outage." if "outage" in h_low or "down" in h_low else f"{crisp_label(plain_h, 3, 8).rstrip('.')}."
            b2 = s0 or f"{plain_h.rstrip('.')}."
            b3 = s1 or f"Service disruptions on {subj} affect anyone depending on it."
            b4 = _detail_b4(f"Teams are watching {src_name} closely for recovery details on {subj}.")
            b5 = f"Would you keep relying on {subj}, or keep a backup ready?"
            side_a, side_a_sub = "TRUST IT", "Stay on main setup"
            side_b, side_b_sub = "KEEP BACKUP", "Prepare a fallback"
            status_lbl = "OUTAGE REPORT"
        cards = [
            ("STATUS", status_lbl),
            ("WHAT HAPPENED", crisp_label(b2, 2, 4)),
            ("WHO IS HIT", crisp_label(b3, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        kw = [subj, "locked" if has_lockout else "outage"]

    # 2. HARDWARE / CHIPS / INFRASTRUCTURE (only when headline is about chips/GPUs/servers)
    elif has_chip_news:
        chip_name = sec if sec and sec != subj else "chips"
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = f"{crisp_label(plain_h, 3, 8).rstrip('.')}."
        if len(hook.split()) >= 10:
            hook = f"{subj} shared new {chip_name} news."
        b2 = s0 or f"{plain_h.rstrip('.')}."
        b3 = s1 or f"The report focuses on {subj}'s {chip_name} update."
        b4 = _detail_b4(f"Engineers are tracking what this means for next-wave hardware via {src_name}.")
        b5 = f"Does this {subj} update stand out, or are you waiting on rivals?"
        cards = [
            ("HARDWARE", f"{subj} {chip_name}" if sec else subj),
            ("UPDATE", crisp_label(b2, 2, 4)),
            ("KEY POINT", crisp_label(b3, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = f"{subj.upper()[:10]}", "Follow the update"
        side_b, side_b_sub = "WAIT FOR MORE", "Compare alternatives"
        kw = [subj, chip_name]

    # 3. NAMED MOBILE CODING AGENT (strictly grounded — never hardcode 'Devin' or 'from bed')
    elif has_named_mobile_agent:
        agent = "Devin" if "devin" in blob else (sec or subj)
        device = "iPhone" if "iphone" in blob else ("iPad" if "ipad" in blob else "mobile")
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = f"{agent} is now on {device}." if agent != subj else f"{subj} brought coding to {device}."
        b2 = s0 or f"{plain_h.rstrip('.')}."
        b3 = s1 or f"This brings {agent} directly to {device} users."
        b4 = _detail_b4(f"Developers are debating how practical mobile coding feels in {src_name}'s coverage.")
        b5 = f"Would you use {agent} on {device}, or stick to a laptop?"
        cards = [
            ("LISTED VALUE" if val else "DEVICE", val or device),
            ("AGENT", agent),
            ("UPDATE", crisp_label(b2, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = f"USE {device.upper()}", f"Try {agent} mobile"
        side_b, side_b_sub = "LAPTOP ONLY", "Stay on desktop"
        kw = [agent, device]

    # 4. GROUNDED BENCHMARK / GITHUB STARS (NEVER invent 'AI brain' when absent!)
    elif has_benchmark_claim:
        test_kind = "math tests" if "math" in blob else "reported tests"
        s1 = _grounded_sent(1)
        hook = f"{subj} reported {pct} while costing {mult} less."
        b2 = _grounded_sent(0) or f"{plain_h.rstrip('.')}."
        b3 = s1 or f"The report cites {pct} on {test_kind} and {mult} lower cost."
        b4 = _detail_b4(f"Readers are checking whether those numbers hold up outside {src_name}'s summary.")
        b5 = f"Would you test {subj} for the {mult} savings, or stay with your current tool?"
        cards = [
            ("SCORE", f"{pct} {test_kind}"),
            ("COST", f"{mult} less"),
            ("CONTEXT", crisp_label(b3, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = f"TEST {subj.upper()[:8]}", f"Check {mult} savings"
        side_b, side_b_sub = "STAY PUT", "Wait for more proof"
        kw = [subj, pct]

    elif stars_c:
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = f"{subj} passed {stars_c} GitHub stars."
        b2 = s0 or f"{plain_h.rstrip('.')}."
        b3 = s1 or f"The repo is live on GitHub with {stars_c} stars."
        b4 = _detail_b4(f"Developers are inspecting the public repository and testing it locally.")
        b5 = f"Would you check out {subj} right now, or wait for more updates?"
        cards = [
            ("GITHUB STARS", f"{stars_c} ★"),
            ("DETAIL", crisp_label(b2, 2, 4)),
            ("WHY IT MATTERS", crisp_label(b3, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = f"EXPLORE {subj.upper()[:8]}", "Review the repo"
        side_b, side_b_sub = "WAIT & SEE", "Track more updates"
        kw = [subj, stars_c]

    # 5. FUNDING / VALUATIONS (only when headline/summary explicitly mention funding/valuation)
    elif has_funding_news:
        val_total = facts["prices"][-1] if len(facts["prices"]) > 1 else val
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = f"{subj} hit {val} in funding news." if val_total == val else f"{subj} hit {val_total} after {val}."
        b2 = s0 or f"{plain_h.rstrip('.')}."
        b3 = s1 or f"The headline highlights {subj} and {val_total}."
        b4 = _detail_b4(f"Investors are watching how fast {subj} turns funding into products, per {src_name}.")
        b5 = f"Does {subj} justify {val_total}, or is that price too steep?"
        cards = [
            ("AMOUNT" if val_total != val else "VALUATION", val),
            ("TOTAL" if val_total != val else "SUBJECT", val_total if val_total != val else subj),
            ("DETAIL", crisp_label(b2, 2, 4)),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = "WORTH IT", f"Back {val_total}"
        side_b, side_b_sub = "TOO HIGH", "Stay cautious"
        kw = [val_total, subj]

    # 6a. PRIVACY POLICY / DATA COLLECTION / OPT-OUT (strictly grounded consumer impact over bureaucracy)
    elif has_privacy_data:
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        mentions_ai_train = any(k in blob for k in ("train ai", "ai training", "machine learning", "train its", "train models"))
        mentions_no_optout = any(k in blob for k in ("no opt-out", "no opt out", "zero opt-out", "cannot opt out", "can't opt out", "without opt-out", "automatically accept", "auto-opt"))
        if mentions_ai_train and mentions_no_optout:
            hook = f"{subj} updated its terms for AI training, with no opt-out."
        elif mentions_ai_train:
            hook = f"{subj} updated its rules to cover AI training on user data."
        elif mentions_no_optout:
            hook = f"{subj} changed its privacy terms with no opt-out switch."
        else:
            hook = ensure_complete_sentence(plain_h, fallback=f"{subj} updated its privacy terms for users.", max_words=10)
        if len(hook.split()) > 12:
            hook = f"{subj} changed how it handles user data."
        b2 = s0 or ensure_complete_sentence(plain_h, fallback=f"{subj} expanded its user data terms.")
        b3 = s1 or (
            f"Keep using {subj}, and you accept the updated terms automatically."
            if mentions_no_optout
            else f"This directly affects what personal data {subj} can access and use."
        )
        b4 = _detail_b4(f"Users are weighing what this change means for privacy on {subj}.")
        if mentions_ai_train or mentions_no_optout:
            b5 = f"Should {subj} make opting out mandatory, or are these terms fair?"
            side_a, side_a_sub = "REQUIRE OPT-OUT", "Give users control"
            side_b, side_b_sub = "TERMS ARE FAIR", "Accept as written"
        else:
            b5 = f"Should {subj} give users stricter privacy controls here?"
            side_a, side_a_sub = "STRICTER RULES", "Protect user data"
            side_b, side_b_sub = "CURRENT TERMS", "Keep as written"
        data_card = "AI TRAINING" if mentions_ai_train else "USER DATA"
        ctrl_card = "NO OPT-OUT" if mentions_no_optout else "TERMS UPDATE"
        cards = [
            ("PRIVACY", data_card),
            ("CONTROL", ctrl_card),
            ("IMPACT", crisp_label(b3, 2, 4, fallback="User data stakes")),
            ("REPORTED BY", src_name),
        ]
        kw = [subj, "opt-out" if mentions_no_optout else "privacy"]

    # 6b. SAFETY / POLICY / LAWSUIT / ETHICS (strictly anchored in article sentences)
    elif has_ethics_drama or (theme in ("safety_policy", "debate_opinion") and any(
        k in blob for k in ("lawsuit", "sued", "copyright", "policy", "regulation", "safety", "alignment", "drift", "security", "breach", "leak", "ethics", "debate", "privacy")
    )):
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = f"{crisp_label(plain_h, 3, 8, fallback=f'{subj} faces scrutiny').rstrip('.')}."
        b2 = s0 or ensure_complete_sentence(plain_h, fallback=f"{subj} faces new scrutiny over its actions.")
        b3 = s1 or f"The core issue raises accountability questions around {subj}."
        b4 = _detail_b4(f"Builders and researchers are demanding clearer answers from {subj}.")
        b5 = f"Should {subj} face tighter oversight here, or wait for more proof?"
        cards = [
            ("ISSUE", crisp_label(plain_h, 2, 4, fallback=f"{subj} issue")),
            ("CLAIM", crisp_label(b2, 2, 4, fallback="Reported policy shift")),
            ("STAKES", crisp_label(b3, 2, 4, fallback="Accountability stakes")),
            ("REPORTED BY", src_name),
        ]
        side_a, side_a_sub = "TIGHTER RULES", "Hold teams accountable"
        side_b, side_b_sub = "WAIT FOR PROOF", "Hear full response"
        kw = [subj, crisp_label(plain_h, 1, 1, fallback=subj)]

    # 7. STRICTLY GROUNDED DEFAULT (all product, OS, phone, open-source-without-stars, and general stories)
    else:
        s0 = _grounded_sent(0)
        s1 = _grounded_sent(1)
        hook = plain_h.rstrip(".") + "." if 3 <= len(plain_h.split()) <= 9 else crisp_label(plain_h, 3, 8, fallback=f"{subj} shared an update").rstrip(".") + "."
        b2 = s0 or ensure_complete_sentence(plain_h, fallback=f"{subj} announced a new update.")
        b3 = s1 or f"The shift affects how builders and everyday users interact with {subj}."
        b4 = _detail_b4(f"Follow-up details from {src_name} will show how quickly {subj} rolls this out.")

        is_retail_price = bool(val) and not re.search(r"[BMK]\b", val, re.I)
        if is_retail_price:
            b5 = f"Would you buy this at {val}, or skip it?"
            side_a, side_a_sub = f"BUY AT {val}", "Try what's listed"
            side_b, side_b_sub = "SKIP IT", "Wait for reviews"
            first_card = ("LISTED PRICE", val)
        elif val:
            b5 = f"What stands out more here: {subj}, or the {val} number?"
            side_a, side_a_sub = subj.upper()[:12], "Focus on the product"
            side_b, side_b_sub = val.upper(), "Focus on the price"
            first_card = ("NUMBER", val)
        elif pct:
            b5 = f"Is the {pct} change enough to try {subj}, or would you wait?"
            side_a, side_a_sub = f"TRY {pct}", "Act on the stat"
            side_b, side_b_sub = "WAIT", "Need more details"
            first_card = ("STAT", pct)
        else:
            b5 = f"Would you try {subj} based on this update, or wait for more details?"
            side_a, side_a_sub = "TRY IT", crisp_label(subj, 1, 2, fallback=subj)
            side_b, side_b_sub = "WAIT & SEE", "Need more details"
            first_card = ("HEADLINE", crisp_label(plain_h, 2, 5, fallback=f"{subj} update"))

        cards = [
            first_card,
            ("DETAIL", crisp_label(b2, 2, 5, fallback="Core change")),
            ("KEY POINT", crisp_label(b3, 2, 5, fallback="User impact")),
            ("REPORTED BY", src_name),
        ]
        kw = [k for k in [val or pct or stars_c, subj, crisp_label(plain_h, 1, 1, fallback=subj)] if k][:2]

    # Final safety scrub on every spoken line & card value (enforce complete sentences + clean labels)
    hook = ensure_complete_sentence(hook, fallback=f"{subj} made headlines over a major user change.", max_words=14)
    b2 = ensure_complete_sentence(b2, fallback=f"{subj} shared updates affecting how people use its platform.", max_words=24)
    b3 = ensure_complete_sentence(b3, fallback=f"The change matters for anyone relying on {subj} day to day.", max_words=24)
    b4 = ensure_complete_sentence(b4, fallback=f"Observers are tracking how {subj} handles user feedback next.", max_words=24)
    b5 = ensure_complete_sentence(b5, fallback=f"How should {subj} handle this change for users?", max_words=22)
    clean_cards = []
    for lbl, val_txt in cards:
        cv = strip_raw_metadata(str(val_txt))
        if not cv or _is_fragment_label(cv):
            cv = f"{subj} update" if lbl != "REPORTED BY" else src_name
        clean_cards.append((lbl, cv))

    return {
        "hook": hook,
        "b2": b2,
        "b3": b3,
        "b4": b4,
        "b5": b5,
        "keywords": [k for k in kw if k][:2],
        "cards": clean_cards,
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
    is_ending: bool | None = None,
) -> list:
    max_hold = max(1.2, min(3.0, float(opt_rules.get("maxMicroFrameHoldSec", 2.2))))
    hook_intensity = opt_rules.get("hookIntensity", "high")
    ending_style = opt_rules.get("endingStyle", "comment_bait_split")
    ending_flag = (beat_idx == 4) if is_ending is None else bool(is_ending)

    words = seg["text"].split()
    ws_base = seg["wordStart"]
    n_sub = 2 if (beat_idx == 0 or ending_flag or len(words) < 11) else min(3, max(2, int(math.ceil(dur / max(1.1, max_hold * 0.8)))))
    spans = _split_words_into_chunks(words, n_sub)
    total_w = max(1, len(words))
    subj = facts["subject"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    mult = facts["mults"][0] if facts["mults"] else ""
    stars_c = facts["stars_compact"]
    cmts = facts["comments"]

    # Pick clean story-grounded hero callout for zoom sub-frames (never invent labels)
    is_val_story = any(k in facts["low"] for k in ("valuation", "valued", "raises", "raised", "funding", "series ", "worth"))
    val_total = facts["prices"][-1] if len(facts["prices"]) > 1 else val
    def hero_for_slice(slice_txt: str, idx: int) -> tuple:
        sl = slice_txt.lower()
        if val and ("$" in slice_txt or "worth" in sl or "price" in sl or beat_idx == 0):
            if is_val_story and val_total != val and val_total.lower() in sl:
                return val_total.upper(), f"{subj.upper()} VALUE", "KEY NUMBER"
            if is_val_story and val_total != val:
                return val.upper(), f"{subj.upper()} RAISED", "FUNDING"
            lbl = f"{subj.upper()} VALUE" if is_val_story else "LISTED PRICE"
            eye = "KEY NUMBER" if is_val_story else "EXACT PRICE"
            return val.upper(), lbl, eye
        if pct and ("%" in slice_txt or "score" in sl or ("math" in sl and "math" in facts["low"])):
            return pct, f"{subj.upper()} STAT", "REPORTED STAT"
        if mult and (mult in sl or "cheap" in sl or "less" in sl):
            return mult.upper(), "REPORTED DIFF", "EXACT FIGURE"
        if stars_c and ("star" in sl or "github" in sl):
            return f"{stars_c} ★", "GITHUB STARS", "LIVE REPO"
        if "lock" in sl and "lock" in facts["low"]:
            return "LOCKED OUT", f"{subj.upper()} ALERT", "WARNING"
        if ("outage" in sl or "down" in sl) and any(k in facts["low"] for k in ("outage", "went down", "is down", "offline")):
            return "OFFLINE", f"{subj.upper()} ALERT", "WARNING"
        if "iphone" in sl and "iphone" in facts["low"]:
            return "iPHONE", f"{subj.upper()} UPDATE", theme_label
        lbl, desc = story["cards"][min(idx, len(story["cards"]) - 1)]
        return strip_raw_metadata(desc).upper(), lbl, theme_label

    hook_zoom = 1.12 if hook_intensity == "ultra" else (1.08 if hook_intensity == "high" else 1.04)
    out = []
    t_cur = cursor
    for idx, (ls, le) in enumerate(spans):
        frac = (le - ls + 1) / float(total_w)
        sf_dur = max(0.9, dur * frac)
        slice_txt = strip_raw_metadata(" ".join(words[ls : le + 1]).strip()) or " ".join(words[ls : le + 1]).strip()
        h_val, h_lbl, h_eye = hero_for_slice(slice_txt, idx)

        if beat_idx == 0:
            mode = "hook_flash" if idx == 0 else "zoom_callout"
            pose = "pointing_up" if idx == 1 else "thinking_chin"
            sfx = hook_sfx if idx == 0 else "tick_soft"
            zoom = hook_zoom if idx == 0 else 1.04
        elif ending_flag:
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
                "statValue": strip_raw_metadata(normalize_stat_text(h_val)),
                "statLabel": h_lbl,
                "detail": strip_raw_metadata(normalize_stat_text(detail_txt)),
                "focusItemIdx": idx if idx < 2 else 3,
                "cameraZoom": zoom,
                "poseCue": pose,
                "sfx": sfx,
            }
        )
        t_cur += sf_dur
    return out


def _norm_card_text(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())).strip()


_CARD_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "as", "is", "are", "was", "were", "be", "this", "that",
    "it", "its", "over", "about", "after", "before", "short", "just",
}


def _card_tokens(s: str) -> set:
    return {t for t in _norm_card_text(s).split() if len(t) > 2 and t not in _CARD_STOPWORDS}


def _card_similarity(a: str, b: str) -> float:
    """Same similarity metric as agents/editor_chief._pair_similarity."""
    na, nb = _norm_card_text(a), _norm_card_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    ta, tb = _card_tokens(a), _card_tokens(b)
    if ta and tb:
        jac = len(ta & tb) / float(len(ta | tb))
        contain = len(ta & tb) / float(min(len(ta), len(tb)))
        return max(ratio, jac, 0.9 * contain if min(len(ta), len(tb)) >= 4 else 0.0)
    return ratio


def _sanitize_terminal_line(text: str) -> str:
    raw = str(text or "").strip()
    if not raw or raw.startswith("$ inspect "):
        return raw
    m_pref = re.match(r"^([-+#>]\s*)(.*)$", raw)
    if m_pref:
        pref, body = m_pref.group(1), m_pref.group(2)
        cleaned = strip_raw_metadata(body)
        return f"{pref}{cleaned}".rstrip() if cleaned else ""
    return strip_raw_metadata(raw)


def sanitize_storyboard_metadata(storyboard: dict) -> dict:
    """Scrub raw engagement counts (incl. '187 replies', '267 comments') and bare domains across the entire storyboard."""
    if not isinstance(storyboard, dict):
        return storyboard
    if storyboard.get("fullScript"):
        cleaned_full = strip_raw_metadata(str(storyboard["fullScript"]))
        storyboard["fullScript"] = (cleaned_full.rstrip(".") + ".") if cleaned_full else ""

    lead = storyboard.get("lead")
    if isinstance(lead, dict):
        for k in ("headline", "summary", "commentsText"):
            if lead.get(k):
                lead[k] = strip_raw_metadata(str(lead[k]))
        if isinstance(lead.get("summarySentences"), list):
            lead["summarySentences"] = [
                strip_raw_metadata(str(s)) for s in lead["summarySentences"] if strip_raw_metadata(str(s))
            ]

    for beat in storyboard.get("beats") or []:
        if not isinstance(beat, dict):
            continue
        if beat.get("narration"):
            narr = strip_raw_metadata(str(beat["narration"]))
            end_q = str(beat["narration"]).strip().endswith("?")
            beat["narration"] = (narr.rstrip(".?") + ("?" if end_q else ".")) if narr else ""
        for sf in beat.get("subFrames") or []:
            if not isinstance(sf, dict):
                continue
            for fld in ("headline", "statValue", "detail", "eyebrow", "statLabel"):
                if sf.get(fld):
                    sf[fld] = strip_raw_metadata(str(sf[fld]))

        mod = beat.get("module") or ""
        data = beat.get("data")
        if not isinstance(data, dict):
            continue
        if mod == "kinetic_headline":
            for fld in ("kicker", "headline", "subline", "statBadge"):
                if data.get(fld):
                    data[fld] = strip_raw_metadata(str(data[fld]))
        elif mod == "browser_window":
            for fld in ("title", "snippet", "sourceName", "ctaLabel", "statusPill"):
                if data.get(fld):
                    data[fld] = strip_raw_metadata(str(data[fld]))
        elif mod == "terminal_diff":
            if data.get("windowTitle"):
                data["windowTitle"] = strip_raw_metadata(str(data["windowTitle"]))
            for ln in data.get("lines") or []:
                if isinstance(ln, dict) and ln.get("text"):
                    ln["text"] = _sanitize_terminal_line(ln["text"])
        elif mod == "workflow_diagram":
            if data.get("title"):
                data["title"] = strip_raw_metadata(str(data["title"]))
            for n in data.get("nodes") or []:
                if isinstance(n, dict):
                    for fld in ("label", "sub"):
                        if n.get(fld):
                            n[fld] = strip_raw_metadata(str(n[fld]))
        elif mod == "timeline_scrubber":
            for fld in ("title", "badge"):
                if data.get(fld):
                    data[fld] = strip_raw_metadata(str(data[fld]))
            for ev in data.get("events") or []:
                if isinstance(ev, dict):
                    for fld in ("label", "desc"):
                        if ev.get(fld):
                            ev[fld] = strip_raw_metadata(str(ev[fld]))
        elif mod == "pillar_chart":
            if data.get("title"):
                data["title"] = strip_raw_metadata(str(data["title"]))
            for st in data.get("steps") or []:
                if isinstance(st, dict):
                    for fld in ("label", "desc"):
                        if st.get(fld):
                            st[fld] = strip_raw_metadata(str(st[fld]))
        elif mod == "quote_debate":
            for fld in ("title", "badge", "quote", "attribution", "sideA", "sideB"):
                if data.get(fld):
                    data[fld] = strip_raw_metadata(str(data[fld]))
        elif mod == "comparison_cards":
            comp = data.get("comparison")
            if isinstance(comp, dict):
                for fld in ("title", "leftLabel", "leftValue", "rightLabel", "rightValue", "badge", "footnote"):
                    if comp.get(fld):
                        comp[fld] = strip_raw_metadata(str(comp[fld]))
            for m in data.get("metrics") or []:
                if isinstance(m, dict):
                    for fld in ("label", "value"):
                        if m.get(fld):
                            m[fld] = strip_raw_metadata(str(m[fld]))
        elif mod == "closing_split":
            for fld in ("badge", "themeLabel", "question", "sideALabel", "sideASub", "sideBLabel", "sideBSub", "prompt"):
                if data.get(fld):
                    data[fld] = strip_raw_metadata(str(data[fld]))
    return storyboard


def _build_complementary_card_pool(facts: dict, storyboard: dict) -> list[str]:
    """Generate short, distinct 3-6 word complementary stats/labels/takeaways grounded strictly in facts."""
    subj = strip_raw_metadata(str(facts.get("subject") or "Update")) or "Update"
    sec = strip_raw_metadata(str(facts.get("secondary") or ""))
    src = strip_raw_metadata(str(facts.get("source_name") or ""))
    theme_lbl = strip_raw_metadata(str(storyboard.get("themeLabel") or "tech brief")).title()
    pool: list[str] = []

    def _add(txt: str):
        c = strip_raw_metadata(normalize_stat_text(txt))
        if not c or _is_fragment_label(c):
            return
        words = c.split()
        if len(words) > 6:
            c = trim_dangling_words(" ".join(words[:6])) or ""
        if not c or _is_fragment_label(c):
            return
        if c.lower() not in {p.lower() for p in pool}:
            pool.append(c)

    # 1. Exact numeric/stat facts first (super punchy & complementary to spoken pillars)
    for pr in facts.get("prices") or []:
        _add(f"{pr.upper()} listed figure")
    for pct in facts.get("pcts") or []:
        _add(f"{pct} reported shift")
    for mlt in facts.get("mults") or []:
        _add(f"{mlt.upper()} cost gap")
    if facts.get("stars_compact"):
        _add(f"{facts['stars_compact']} GitHub stars")
    if sec and sec.lower() != subj.lower():
        _add(f"{subj} vs {sec} angle")

    # 2. Short grounded clauses from consumer-impact-ranked complete sentences & comments
    for sent in _pick_ranked_sentences(facts, max_n=8) + list(facts.get("comment_sents") or []):
        if _is_bureaucratic_metadata_sentence(str(sent)):
            continue
        parts = [p.strip() for p in re.split(r"[,;:—–]", str(sent)) if len(p.strip().split()) >= 3]
        for seg in parts:
            _add(crisp_label(seg, 3, 5, fallback=""))
        _add(crisp_label(str(sent), 3, 5, fallback=""))

    # 3. Distinct compact analytical labels strictly scoped to subject/theme (never echoing pillar prose)
    concise_angles = [
        f"{subj} core trade-off",
        "Product vs niche focus",
        "Speed versus reliability risk",
        "Real adoption signal pending",
        "Team execution decides outcome",
        "Clearer workflow path ahead",
        "Direct user impact watch",
        f"{theme_lbl} shift underway",
        "Practical build takeaway",
        "Follow-up proof needed",
        "Cost and effort balance",
        "Platform control question",
    ]
    if src:
        concise_angles.append(f"Reported via {src}")
    for ang in concise_angles:
        _add(ang)
    return pool


def deduplicate_storyboard_cards(
    storyboard: dict,
    facts: dict | None = None,
    similarity_threshold: float = 0.72,
) -> dict:
    """Deterministically ensure no on-screen card (comp_left, comp_right, terminal, metric_*, workflow, timeline)
    duplicates any pillar#1..#4 or another card. Rewrites colliding items to punchy 3-6 word complementary copy.
    Threshold (0.72) is strictly tighter than editor_chief's 0.85 hard fail.
    """
    if not isinstance(storyboard, dict):
        return storyboard
    if facts is None:
        facts = extract_facts(storyboard.get("lead") or {})

    pool = _build_complementary_card_pool(facts, storyboard)
    pool_idx = 0
    accepted: list[tuple[str, str]] = []
    rewrites: list[dict] = []

    def _overlaps(cand: str, extra_checks: list[str] | None = None) -> bool:
        nc = _norm_card_text(cand)
        if not nc:
            return True
        targets = [txt for _, txt in accepted]
        for t in targets:
            nt = _norm_card_text(t)
            if not nt:
                continue
            if nc == nt and len(nc) >= 6:
                return True
            if _card_similarity(cand, t) >= similarity_threshold:
                return True
            for ex in extra_checks or []:
                nex = _norm_card_text(ex)
                if nex and ((nex == nt and len(nex) >= 6) or _card_similarity(ex, t) >= similarity_threshold):
                    return True
        return False

    def _pick_distinct(label: str = "", prefix: str = "", fallback_tag: str = "card") -> str:
        nonlocal pool_idx
        subj = strip_raw_metadata(str(facts.get("subject") or "Update")) or "Update"
        # First scan circularly through the grounded complementary pool
        for offset in range(len(pool)):
            cand = pool[(pool_idx + offset) % len(pool)]
            full = f"{prefix}{label}: {cand}" if label else f"{prefix}{cand}"
            check_extras = [cand] + ([f"{label}: {cand}"] if prefix and label else [])
            if not _overlaps(full, check_extras):
                pool_idx = (pool_idx + offset + 1) % max(1, len(pool))
                return cand
        # Guaranteed unique fallback if pool exhausted on tiny synthetic input
        uniq_cands = [
            f"Angle {len(accepted) + 1} for {subj}",
            f"Signal #{len(accepted) + 1}: {subj}",
            f"Brief note {len(accepted) + 1}",
            f"Distinct stat {len(accepted) + 1}",
        ]
        for u in uniq_cands:
            clean_u = strip_raw_metadata(u)
            full = f"{prefix}{label}: {clean_u}" if label else f"{prefix}{clean_u}"
            if not _overlaps(full, [clean_u]):
                return clean_u
        return f"Fact {len(accepted) + 1}"

    beats = storyboard.get("beats") or []

    # Priority 1: Register (and internally deduplicate) pillar_chart steps FIRST so cards adapt around pillars.
    for beat in beats:
        if (beat or {}).get("module") != "pillar_chart":
            continue
        for st in ((beat.get("data") or {}).get("steps") or []):
            if not isinstance(st, dict):
                continue
            lbl = strip_raw_metadata(str(st.get("label") or "")).strip()
            if lbl.upper() == "SOURCE":
                continue
            desc = strip_raw_metadata(str(st.get("desc") or "")).strip()
            full = f"{lbl}: {desc}".strip(": ")
            if not desc or _overlaps(full, [desc]):
                new_desc = _pick_distinct(label=lbl, fallback_tag=f"pillar#{st.get('num')}")
                st["desc"] = new_desc
                rewrites.append({"card": f"pillar#{st.get('num')}", "before": full, "after": f"{lbl}: {new_desc}"})
                full = f"{lbl}: {new_desc}".strip(": ")
            accepted.append((f"pillar#{st.get('num')}", full))

    # Priority 2: workflow_diagram and timeline_scrubber
    for beat in beats:
        mod = (beat or {}).get("module") or ""
        data = (beat or {}).get("data") or {}
        if mod == "workflow_diagram":
            for n in data.get("nodes") or []:
                if not isinstance(n, dict):
                    continue
                lbl = strip_raw_metadata(str(n.get("label") or "")).strip()
                sub = strip_raw_metadata(str(n.get("sub") or "")).strip()
                full = f"{lbl} {sub}".strip()
                if not sub or _overlaps(full, [sub]):
                    new_sub = _pick_distinct(label=lbl, fallback_tag=f"workflow#{n.get('num')}")
                    n["sub"] = new_sub
                    rewrites.append({"card": f"workflow#{n.get('num')}", "before": full, "after": f"{lbl} {new_sub}".strip()})
                    full = f"{lbl} {new_sub}".strip()
                accepted.append((f"workflow#{n.get('num')}", full))
        elif mod == "timeline_scrubber":
            for ev in data.get("events") or []:
                if not isinstance(ev, dict):
                    continue
                lbl = strip_raw_metadata(str(ev.get("label") or "")).strip()
                if lbl.upper() == "SOURCE":
                    continue
                desc = strip_raw_metadata(str(ev.get("desc") or "")).strip()
                full = f"{lbl}: {desc}".strip(": ")
                if not desc or _overlaps(full, [desc]):
                    new_desc = _pick_distinct(label=lbl, fallback_tag=f"timeline#{ev.get('tag')}")
                    ev["desc"] = new_desc
                    rewrites.append({"card": f"timeline#{ev.get('tag')}", "before": full, "after": f"{lbl}: {new_desc}"})
                    full = f"{lbl}: {new_desc}".strip(": ")
                accepted.append((f"timeline#{ev.get('tag')}", full))

    # Priority 3: comparison_cards (comp_left, comp_right, metrics incl. metric_KEY POINT) and terminal_diff
    alt_metric_labels = ("TAKEAWAY", "SIGNAL", "CONTEXT", "ANGLE", "FACTOR", "OUTLOOK")
    for beat in beats:
        mod = (beat or {}).get("module") or ""
        data = (beat or {}).get("data") or {}
        if mod == "comparison_cards":
            comp = data.get("comparison")
            if isinstance(comp, dict):
                for side in ("left", "right"):
                    lbl = strip_raw_metadata(str(comp.get(f"{side}Label") or "")).strip()
                    if lbl.upper() == "SOURCE":
                        continue
                    val = strip_raw_metadata(str(comp.get(f"{side}Value") or "")).strip()
                    full = f"{lbl}: {val}".strip(": ")
                    if not val or _overlaps(full, [val]):
                        new_lbl = lbl if lbl and lbl.upper() not in {"PILLAR", "STEP"} else ("KEY ANGLE" if side == "left" else "NEXT MOVE")
                        new_val = _pick_distinct(label=new_lbl, fallback_tag=f"comp_{side}")
                        if _overlaps(f"{new_lbl}: {new_val}".strip(": "), [new_val]):
                            new_lbl = "KEY STAT" if side == "left" else "TRADE-OFF"
                            new_val = _pick_distinct(label=new_lbl, fallback_tag=f"comp_{side}")
                        comp[f"{side}Label"] = new_lbl
                        comp[f"{side}Value"] = new_val
                        rewrites.append({"card": f"comp_{side}", "before": full, "after": f"{new_lbl}: {new_val}"})
                        full = f"{new_lbl}: {new_val}".strip(": ")
                    accepted.append((f"comp_{side}", full))
            for m_idx, m in enumerate(data.get("metrics") or []):
                if not isinstance(m, dict):
                    continue
                lbl = strip_raw_metadata(str(m.get("label") or "")).strip()
                if lbl.upper() == "SOURCE":
                    continue
                val = strip_raw_metadata(str(m.get("value") or "")).strip()
                full = f"{lbl}: {val}".strip(": ")
                if not val or _overlaps(full, [val]):
                    new_lbl = alt_metric_labels[m_idx % len(alt_metric_labels)] if lbl.upper() == "KEY POINT" else lbl
                    new_val = _pick_distinct(label=new_lbl, fallback_tag=f"metric_{lbl}")
                    if _overlaps(f"{new_lbl}: {new_val}".strip(": "), [new_val]):
                        new_lbl = alt_metric_labels[(m_idx + 1) % len(alt_metric_labels)]
                        new_val = _pick_distinct(label=new_lbl, fallback_tag=f"metric_{new_lbl}")
                    m["label"] = new_lbl
                    m["value"] = new_val
                    rewrites.append({"card": f"metric_{lbl}", "before": full, "after": f"{new_lbl}: {new_val}"})
                    full = f"{new_lbl}: {new_val}".strip(": ")
                accepted.append((f"metric_{m.get('label')}", full))
        elif mod == "terminal_diff":
            role_labels = {"del": "before", "add": "shift", "info": "watch"}
            for l_idx, ln in enumerate(data.get("lines") or []):
                if not isinstance(ln, dict):
                    continue
                raw_txt = str(ln.get("text") or "").strip()
                if raw_txt.startswith("$ inspect "):
                    continue
                cleaned_txt = _sanitize_terminal_line(raw_txt)
                kind = str(ln.get("kind") or "info").lower()
                marker = "- " if kind == "del" else ("+ " if kind == "add" else "# ")
                body = re.sub(r"^[-+#>]\s*", "", cleaned_txt).strip()
                m_kv = re.match(r"^([^:]{1,22}):\s*(.+)$", body)
                body_val = m_kv.group(2).strip() if m_kv else body
                if not cleaned_txt or not body_val or _overlaps(cleaned_txt, [body, body_val]):
                    t_lbl = role_labels.get(kind, f"note{l_idx}")
                    new_val = _pick_distinct(label=t_lbl, prefix=marker, fallback_tag="terminal")
                    cleaned_txt = f"{marker}{t_lbl}: {new_val}"
                    rewrites.append({"card": "terminal", "before": raw_txt, "after": cleaned_txt})
                ln["text"] = cleaned_txt
                accepted.append(("terminal", cleaned_txt))

    # Priority 4: kinetic_headline.subline (prevents check_audio_script_alignment duplicatedCards!)
    for beat in beats:
        if (beat or {}).get("module") != "kinetic_headline":
            continue
        data = beat.get("data") or {}
        sub = strip_raw_metadata(str(data.get("subline") or "")).strip()
        if sub and _overlaps(sub, [sub]):
            new_sub = _pick_distinct(fallback_tag="beat1.subline")
            rewrites.append({"card": "beat1.subline", "before": sub, "after": new_sub})
            data["subline"] = new_sub

    if rewrites:
        storyboard["cardDedupRewrites"] = rewrites
    return storyboard


def build_module_payload(
    mod: str,
    story: dict,
    facts: dict,
    theme: str,
    beat_text: str,
    ending_style: str,
    used_sent_indices: set | None = None,
) -> dict:
    subj = facts["subject"]
    dom = facts["domain"]
    src_name = facts["source_name"]
    theme_label = THEMES[theme]["label"]
    val = facts["prices"][0] if facts["prices"] else ""
    pct = facts["pcts"][0] if facts["pcts"] else ""
    mult = facts["mults"][0] if facts["mults"] else ""
    stars_c = facts["stars_compact"]
    pts = facts["points"]
    sec = facts.get("secondary") or ""
    used_idx = used_sent_indices if used_sent_indices is not None else set()

    if mod == "kinetic_headline":
        top_badge = val or pct or (f"{stars_c} ★" if stars_c else theme_label)
        distinct_sub = strip_raw_metadata(f"{subj} • {theme_label.title()} brief via {src_name}")
        return {
            "kicker": f"{theme_label} • {src_name.upper()[:18]}",
            "headline": story["hook"],
            "keywords": story["keywords"],
            "subline": distinct_sub,
            "domain": dom,
            "statBadge": top_badge,
        }

    if mod == "browser_window":
        return {
            "url": dom,
            "title": crisp_label(facts["headline"], 3, 9),
            "snippet": strip_raw_metadata(beat_text),
            "sourceName": src_name,
            "ctaLabel": "Open Source" if stars_c else "Read Story",
            "statusPill": f"{stars_c} ★" if stars_c else (val or theme_label),
        }

    def _claim_unused_sent(preferred_idx: int, fallback: str, min_w: int = 3, max_w: int = 5) -> str:
        s_list = facts.get("sents") or []
        c_list = facts.get("comment_sents") or []
        if 0 <= preferred_idx < len(s_list) and preferred_idx not in used_idx:
            raw_s = s_list[preferred_idx]
            if not _is_bureaucratic_metadata_sentence(raw_s) and not _is_incomplete_sentence(raw_s):
                cand = strip_raw_metadata(crisp_label(raw_s, min_w, max_w, fallback=""))
                if cand and not _is_fragment_label(cand):
                    used_idx.add(preferred_idx)
                    return cand
        for i, s in enumerate(s_list):
            if i in used_idx or _is_bureaucratic_metadata_sentence(s) or _is_incomplete_sentence(s):
                continue
            cand = strip_raw_metadata(crisp_label(s, min_w, max_w, fallback=""))
            if cand and not _is_fragment_label(cand):
                used_idx.add(i)
                return cand
        for j, c in enumerate(c_list):
            ck = 1000 + j
            if ck in used_idx or _is_bureaucratic_metadata_sentence(c) or _is_incomplete_sentence(c):
                continue
            cand = strip_raw_metadata(crisp_label(c, min_w, max_w, fallback=""))
            if cand and not _is_fragment_label(cand):
                used_idx.add(ck)
                return cand
        return strip_raw_metadata(crisp_label(fallback, min_w, max_w, fallback=f"{subj} update"))

    if mod == "terminal_diff":
        # Punchy 3-5 word structured deltas distinct from pillars/workflow/timeline (never echo cards[0..2]!)
        slug = re.sub(r"[^a-z0-9]+", "-", subj.lower()).strip("-") or "story"
        stat_txt = val.upper() if val else (pct if pct else (mult.upper() if mult else (f"{stars_c} stars" if stars_c else f"{theme_label.title()} shift")))
        actor_txt = f"{subj} vs {sec}" if sec and sec.lower() != subj.lower() else f"{subj} update track"
        watch_txt = _claim_unused_sent(9, f"Follow-up via {src_name}", 3, 5)
        return {
            "windowTitle": f"{slug}.txt — {src_name}",
            "lines": [
                {"kind": "cmd", "text": f"$ inspect {dom} --topic {slug}"},
                {"kind": "del", "text": f"- figure: {strip_raw_metadata(crisp_label(stat_txt, 1, 5))}"},
                {"kind": "add", "text": f"+ scope: {strip_raw_metadata(crisp_label(actor_txt, 2, 5))}"},
                {"kind": "info", "text": f"# watch: {strip_raw_metadata(watch_txt)}"},
            ],
        }

    if mod == "workflow_diagram":
        return {
            "title": f"{subj.upper()} BREAKDOWN",
            "nodes": [
                {"num": 1, "label": "", "sub": _claim_unused_sent(0, f"Trigger hits {subj}", 3, 5)},
                {"num": 2, "label": "", "sub": _claim_unused_sent(1, f"Core {theme_label.lower()} shift", 3, 5)},
                {"num": 3, "label": "", "sub": _claim_unused_sent(2, "Users weigh real trade-offs", 3, 5)},
                {"num": 4, "label": "", "sub": _claim_unused_sent(3, f"Next response to watch", 3, 5)},
            ],
        }

    if mod == "timeline_scrubber":
        ev_tags = [
            ("01", "TRIGGER", _claim_unused_sent(4, f"Initial {subj} change", 3, 5)),
            ("02", "EXPLANATION", _claim_unused_sent(5, "How the change works", 3, 5)),
            ("03", "DEVELOPMENTS", _claim_unused_sent(6, "Teams adjust plans now", 3, 5)),
            ("04", "TAKEAWAY", _claim_unused_sent(7, "Open question moving forward", 3, 5)),
        ]
        used_ev = set()
        events = []
        for tag, lbl, desc in ev_tags:
            clean_desc = desc
            if clean_desc.lower() in used_ev:
                clean_desc = strip_raw_metadata(f"{lbl.title()} for {subj}")
            used_ev.add(clean_desc.lower())
            events.append({"tag": tag, "label": lbl, "desc": clean_desc})
        return {
            "title": f"WHAT HAPPENED TO {subj.upper()}",
            "badge": theme_label,
            "events": events,
        }

    if mod == "pillar_chart":
        heights = [42, 66, 84, 100]
        p_items = [
            ("SCOPE", _claim_unused_sent(0, f"{subj} shift takes shape", 3, 5)),
            ("IMPACT", _claim_unused_sent(1, "Daily user workflow hit", 3, 5)),
            ("RESPONSE", _claim_unused_sent(2, "Builders evaluate next steps", 3, 5)),
            ("OUTLOOK", _claim_unused_sent(3, "Long-term adoption watch", 3, 5)),
        ]
        return {
            "title": f"{subj.upper()} AT A GLANCE",
            "steps": [
                {"num": i + 1, "label": lbl, "desc": desc, "heightPct": heights[i]}
                for i, (lbl, desc) in enumerate(p_items)
            ],
        }

    if mod == "quote_debate":
        return {
            "title": "KEY TAKEAWAY",
            "badge": theme_label,
            "quote": strip_raw_metadata(beat_text),
            "highlightWord": pick_highlight_word(beat_text, facts["entities"]),
            "attribution": src_name,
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
                    "leftLabel": "LICENSE",
                    "leftValue": "OPEN CODE",
                    "rightLabel": "GITHUB STARS",
                    "rightValue": f"{facts['stars']:,}",
                    "badge": "OPEN CODE",
                    "footnote": src_name,
                },
                "metrics": [
                    {"label": "REPORTED BY", "value": src_name, "tone": "yellow"},
                    {"label": "ACCESS", "value": "FREE REPO", "tone": "emerald"},
                ],
            }
        key_num = val or pct or mult or ""
        left_val = key_num.upper() if key_num else strip_raw_metadata(story["sideALabel"]).upper()
        right_val = strip_raw_metadata(story["sideBLabel"]).upper()
        if left_val == right_val:
            right_val = "NEXT STEP"
        return {
            "centerLabel": "VS",
            "comparison": {
                "title": f"{subj.upper()} SNAPSHOT",
                "leftLabel": "KEY FIGURE" if key_num else "OPTION A",
                "leftValue": left_val,
                "rightLabel": "NEXT QUESTION" if key_num else "OPTION B",
                "rightValue": right_val,
                "badge": theme_label,
                "footnote": src_name,
            },
            "metrics": [
                {"label": "FOCUS", "value": crisp_label(subj, 1, 2), "tone": "cyan"},
                {"label": "SOURCE", "value": src_name, "tone": "yellow"},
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


def choose_target_duration(facts: dict, theme: str, opt_rules: dict | None = None) -> dict:
    """Dynamically pick optimal trending Shorts duration strictly from story content depth
    and retention targets (typically 25-45s; up to 60s ONLY when content depth genuinely needs it).
    Never copies total length from competitor/reference videos."""
    rules = opt_rules or {}
    sents = list(facts.get("sents") or [])
    sent_count = len(sents)
    summary_words = len(" ".join(sents).split())
    numeric_signals = (
        len(facts.get("prices") or [])
        + len(facts.get("pcts") or [])
        + len(facts.get("mults") or [])
        + (1 if facts.get("stars_compact") else 0)
    )
    entity_count = len(facts.get("entities") or [])
    high_stakes_theme = theme in ("safety_policy", "benchmarks_funding", "debate_opinion", "ai_research")

    depth_score = min(35, sent_count * 7)
    depth_score += min(25, summary_words / 8.0)
    depth_score += min(20, numeric_signals * 6)
    depth_score += min(10, max(0, entity_count - 1) * 4)
    if high_stakes_theme:
        depth_score += 10
    depth_score = round(min(100.0, depth_score), 1)

    if depth_score < 38:
        base_sec = 25 + round((depth_score / 38.0) * 5)
        tier = "tight_news_brief"
        rationale = "Sparse/single-angle story — keep tight (25-30s) to protect completion rate."
    elif depth_score < 68:
        base_sec = 31 + round(((depth_score - 38.0) / 30.0) * 9)
        tier = "standard_explainer"
        rationale = "Moderate context depth — target 31-40s to explain what happened and why it matters."
    elif depth_score < 85:
        base_sec = 41 + round(((depth_score - 68.0) / 17.0) * 4)
        tier = "detailed_explainer"
        rationale = "Multi-fact story with rich context — target 41-45s for clear breakdown without fluff."
    elif sent_count >= 5 and summary_words >= 120:
        base_sec = min(60, 46 + round(((depth_score - 85.0) / 15.0) * 12))
        tier = "deep_story_extended"
        rationale = "High-depth multi-point story (>=5 sentences, >=120 words) — extend to 46-60s only because depth justifies it."
    else:
        base_sec = 45
        tier = "detailed_explainer"
        rationale = "High signal density but compact source text — cap at 45s to avoid filler."

    # Retention-tempo adjustment: rapid rhythm nudges 2s tighter (respecting 25s typical floor)
    cut_rhythm = str(rules.get("cutRhythm") or "punchy").lower()
    if cut_rhythm == "rapid" and tier != "tight_news_brief":
        base_sec = max(25, base_sec - 2)

    target_sec = int(max(25, min(60, base_sec)))
    # Conversational cadence ~2.55 words/sec after Edge TTS silence trimming + 0.48s tail hold
    ideal_words = max(58, int(round((target_sec - 0.5) * 2.55)))
    word_min = max(50, ideal_words - 10)
    word_max = min(158, ideal_words + 10)

    extra_beats = 0
    if tier == "deep_story_extended" and sent_count >= 5:
        extra_beats = 2 if target_sec >= 52 and sent_count >= 6 else 1
    elif target_sec >= 34 and sent_count >= 4:
        extra_beats = 1

    return {
        "policy": "dynamic_per_story_25_45s_max_60s",
        "ignoreReferenceDuration": True,
        "targetDurationSec": target_sec,
        "typicalRangeSec": [25, 45],
        "hardMaxSec": 60,
        "tier": tier,
        "depthScore": depth_score,
        "targetWordRange": [word_min, word_max],
        "extraGroundedBeats": extra_beats,
        "signals": {
            "summarySentences": sent_count,
            "summaryWords": summary_words,
            "numericSignals": numeric_signals,
            "entityCount": entity_count,
            "highStakesTheme": high_stakes_theme,
            "cutRhythm": cut_rhythm,
        },
        "rationale": rationale,
    }


def _select_extra_grounded_sentences(facts: dict, existing_texts: list[str], count: int) -> list[str]:
    """Pick up to `count` unused, distinct, COMPLETE consumer-impact-ranked article sentences."""
    if count <= 0:
        return []
    existing_norm = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in existing_texts]
    chosen = []
    ranked = _pick_ranked_sentences(facts, max_n=10)
    for sent in ranked + list(facts.get("sents") or []):
        clean = ensure_complete_sentence(sent, fallback="", max_words=24)
        if not clean or _is_incomplete_sentence(clean):
            continue
        if _is_bureaucratic_metadata_sentence(clean):
            continue
        if len(clean.split()) < 7:
            continue
        norm = re.sub(r"[^a-z0-9]", "", clean.lower())
        if len(norm) < 20:
            continue
        if any(norm[:28] in ex or ex[:28] in norm for ex in existing_norm if len(ex) >= 20):
            continue
        chosen.append(clean)
        existing_norm.append(norm)
        if len(chosen) >= count:
            break
    return chosen


def ensure_complete_storyboard_sentences(storyboard: dict, facts: dict | None = None) -> dict:
    """Post-generation guard ensuring EVERY spoken line ends on a complete sentence
    and no card/sub-frame displays truncated raw fragments (like 'UNTIL NOW NONE'),
    then re-syncs `fullScript` verbatim with beat narrations before TTS / editor_chief."""
    if not isinstance(storyboard, dict):
        return storyboard
    if facts is None:
        facts = extract_facts(storyboard.get("lead") or {})
    subj = strip_raw_metadata(str(facts.get("subject") or "Update")) or "Update"
    src_name = strip_raw_metadata(str(facts.get("source_name") or "tech reports")) or "tech reports"
    ranked_pool = _pick_ranked_sentences(facts, max_n=10)
    used_norms = set()

    def _next_complete_fallback(role_idx: int, total_beats: int) -> str:
        if role_idx == 0:
            return f"{subj} updated its terms in a move affecting users."
        if role_idx == total_beats - 1:
            return f"Should {subj} change course here for users?"
        for cand in ranked_pool:
            nk = _norm_card_text(cand)[:48]
            if nk not in used_norms and not _is_incomplete_sentence(cand) and not _is_bureaucratic_metadata_sentence(cand):
                used_norms.add(nk)
                return cand
        return f"This change matters for anyone using {subj} regularly."

    beats = storyboard.get("beats") or []
    repaired = []
    for idx, beat in enumerate(beats):
        if not isinstance(beat, dict):
            continue
        raw_narr = str(beat.get("narration") or "").strip()
        if raw_narr:
            cleaned = ensure_complete_sentence(raw_narr, fallback="", max_words=28)
            if not cleaned or _is_incomplete_sentence(cleaned):
                cleaned = ensure_complete_sentence(
                    _next_complete_fallback(idx, len(beats)),
                    fallback=f"This update affects how people use {subj}.",
                    max_words=28,
                )
                repaired.append({"beat": idx + 1, "before": raw_narr, "after": cleaned})
            elif cleaned != raw_narr:
                repaired.append({"beat": idx + 1, "before": raw_narr, "after": cleaned})
            beat["narration"] = cleaned
            used_norms.add(_norm_card_text(cleaned)[:48])

        # Clean card text & sub-frame stat fragments like 'UNTIL NOW NONE'
        for sf in beat.get("subFrames") or []:
            if not isinstance(sf, dict):
                continue
            for fld in ("statValue", "detail"):
                val = str(sf.get(fld) or "").strip()
                if val and _is_fragment_label(val):
                    sf[fld] = f"{subj.upper()} UPDATE" if fld == "statValue" else f"{subj} user impact"
                    repaired.append({"beat": idx + 1, "subFrame": fld, "before": val, "after": sf[fld]})

        data = beat.get("data")
        if not isinstance(data, dict):
            continue
        mod = beat.get("module") or ""
        if mod == "kinetic_headline" and data.get("headline") and beat.get("narration"):
            if _is_incomplete_sentence(str(data["headline"])):
                data["headline"] = beat["narration"]
        elif mod == "quote_debate" and data.get("quote") and beat.get("narration"):
            if _is_incomplete_sentence(str(data["quote"])):
                data["quote"] = beat["narration"]
        elif mod == "browser_window" and data.get("snippet") and beat.get("narration"):
            if _is_incomplete_sentence(str(data["snippet"])):
                data["snippet"] = beat["narration"]
        elif mod == "closing_split" and data.get("question") and beat.get("narration"):
            if _is_incomplete_sentence(str(data["question"])):
                data["question"] = beat["narration"]
        elif mod == "comparison_cards":
            comp = data.get("comparison")
            if isinstance(comp, dict):
                for side in ("left", "right"):
                    v = str(comp.get(f"{side}Value") or "").strip()
                    if v and _is_fragment_label(v):
                        comp[f"{side}Value"] = f"{subj.upper()} SHIFT" if side == "left" else "USER IMPACT"
            for m in data.get("metrics") or []:
                if isinstance(m, dict):
                    mv = str(m.get("value") or "").strip()
                    if mv and _is_fragment_label(mv):
                        m["value"] = src_name if str(m.get("label") or "").upper() == "SOURCE" else f"{subj} update"
        elif mod == "pillar_chart":
            for st in data.get("steps") or []:
                if isinstance(st, dict) and _is_fragment_label(str(st.get("desc") or "")):
                    st["desc"] = f"{subj} user takeaway"
        elif mod == "workflow_diagram":
            for n in data.get("nodes") or []:
                if isinstance(n, dict) and _is_fragment_label(str(n.get("sub") or "")):
                    n["sub"] = f"{subj} impact step"
        elif mod == "timeline_scrubber":
            for ev in data.get("events") or []:
                if isinstance(ev, dict) and str(ev.get("label") or "").upper() != "SOURCE" and _is_fragment_label(str(ev.get("desc") or "")):
                    ev["desc"] = f"{subj} policy shift"

    # Re-sync fullScript & word index metadata verbatim with final beat narrations
    narrs = [str(b.get("narration") or "").strip() for b in beats if isinstance(b, dict) and str(b.get("narration") or "").strip()]
    if narrs:
        storyboard["fullScript"] = " ".join(narrs)
        wc = 0
        for b in beats:
            if not isinstance(b, dict) or not b.get("narration"):
                continue
            bw = str(b["narration"]).split()
            b["wordStart"] = wc
            wc += len(bw)
            b["wordEnd"] = max(wc - 1, b["wordStart"])
    if repaired:
        storyboard["sentenceCompletenessFixes"] = repaired
    return storyboard


def build_storyboard(
    news: dict,
    state_path: str = STATE_PATH,
    last_bg_override: str = "",
    rules_path: str = "config/optimization_rules.json",
    persist_state: bool = True,
    drive_blueprint_path: str = "drive_blueprint.json",
    viral_blueprint_path: str = "viral_blueprint.json",
) -> dict:
    lead = news["lead"]
    generated_at = news.get("generatedAt", datetime.now(timezone.utc).isoformat())
    opt_rules = load_optimization_rules(rules_path)
    drive_bp = {}
    viral_bp = {}
    try:
        from reference_blueprint import load_blueprint as _load_bp
        drive_bp = _load_bp(drive_blueprint_path)
        viral_bp = _load_bp(viral_blueprint_path)
    except Exception:
        pass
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
    duration_plan = choose_target_duration(facts, theme, opt_rules)

    # Bias Beat 2-4 module selection using agent-controlled layoutTemplate (still distinct silhouettes)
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
    extra_sents = _select_extra_grounded_sentences(
        facts,
        [story["hook"], story["b2"], story["b3"], story["b4"], story["b5"]],
        int(duration_plan.get("extraGroundedBeats") or 0),
    )
    middle_needed = 3 + len(extra_sents)
    fallback_mods = ["timeline_scrubber", "quote_debate", "comparison_cards", "pillar_chart", "browser_window", "workflow_diagram"]
    middle = []
    for mod in pool + fallback_mods:
        if mod not in middle:
            middle.append(mod)
        if len(middle) == middle_needed:
            break
    scene_sequence = ["kinetic_headline"] + middle + ["closing_split"]

    segments = [
        {"role": "hook", "text": story["hook"], "keywords": story["keywords"]},
        {"role": "what", "text": story["b2"], "keywords": [facts["subject"]]},
        {"role": "why", "text": story["b3"], "keywords": facts["prices"][:1] + facts["pcts"][:1] + [facts["subject"]]},
    ]
    for ex_idx, ex_text in enumerate(extra_sents):
        segments.append({"role": f"detail_{ex_idx + 1}", "text": ex_text, "keywords": [facts["subject"]]})
    segments.extend(
        [
            {"role": "now", "text": story["b4"], "keywords": [facts["subject"]]},
            {"role": "ending", "text": story["b5"], "keywords": [facts["subject"]]},
        ]
    )
    all_words = []
    for seg in segments:
        ws = seg["text"].split()
        seg["wordStart"] = len(all_words)
        all_words.extend(ws)
        seg["wordEnd"] = len(all_words) - 1

    hook_sfx = "rise_tension" if theme in ("outage_drama", "safety_policy") else ("bass_hit" if facts["prices"] or facts["pcts"] or facts["stars"] else "pop_crisp")
    poses = {"hook": "pointing_up", "what": "explaining", "why": "explaining", "now": "pointing_up", "ending": "thumbs_up"}

    beats = []
    used_sent_indices = set()
    cursor = 0.04
    last_beat_idx = len(scene_sequence) - 1
    for i, (mod, seg) in enumerate(zip(scene_sequence, segments)):
        text = seg["text"]
        dur = max(2.0, len(text.split()) * 0.37)
        payload = build_module_payload(
            mod,
            story,
            facts,
            theme,
            text,
            opt_rules["endingStyle"],
            used_sent_indices=used_sent_indices,
        )
        sub_frames = build_subframes(i, seg, story, facts, theme_cfg["label"], cursor, dur, hook_sfx, opt_rules, is_ending=(i == last_beat_idx))
        beat_pose = poses.get(seg["role"], "explaining" if i % 2 == 1 else "pointing_up")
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
                "pose": beat_pose,
                "narration": text,
                "highlight": pick_highlight_word(text, facts["entities"]),
                "emphasisWords": [k for k in seg["keywords"] if k][:3],
                "sfx": hook_sfx if i == 0 else ("chime_payoff" if i == last_beat_idx else "pop_crisp"),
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
            orig_hook = ensure_complete_sentence(beats[0]["narration"], fallback="", max_words=14)
            if orig_hook and not _is_incomplete_sentence(orig_hook) and len(orig_hook.split()) <= 12:
                alt_hook = orig_hook if orig_hook.lower().startswith("wait") else f"Wait — {orig_hook}"
            else:
                grounded_h = ensure_complete_sentence(
                    eli10_simplify_text(facts["headline"]),
                    fallback=f"{facts['subject']} made a major change for users.",
                    max_words=12,
                )
                alt_hook = grounded_h if grounded_h.lower().startswith("wait") else f"Wait — {grounded_h}"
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

    duration_sec = round(min(60.0, cursor + 0.45), 2)
    cut_timestamps = []
    try:
        from reference_blueprint import build_cut_timestamps_from_blueprints as _build_cuts
        cut_timestamps = _build_cuts(
            duration_sec,
            beat_starts=[float(b["startSec"]) for b in beats[1:]],
            viral_bp=viral_bp,
            drive_bp=drive_bp,
        )
    except Exception:
        cut_timestamps = [round(float(b["startSec"]), 3) for b in beats[1:]]

    # When driven by a blueprint cutting >= 10/min (or by default for hard-cut rhythm), mark beat transitions as hard_cut.
    v_cpm = float(viral_bp.get("cuts_per_min") or 0.0) if isinstance(viral_bp, dict) else 0.0
    d_cpm = float(drive_bp.get("cuts_per_min") or 0.0) if isinstance(drive_bp, dict) else 0.0
    if cut_timestamps and (v_cpm >= 10.0 or d_cpm >= 10.0 or not (viral_bp or drive_bp)):
        for i, b in enumerate(beats):
            if i > 0:
                b["transition"] = "hard_cut"

    # Keep Drive palette hex codes visible to Remotion without breaking dark contrast legibility.
    drive_palette = (drive_bp.get("dominant_palette") or {}) if isinstance(drive_bp, dict) else {}
    if isinstance(drive_palette.get("primary_hex"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", drive_palette["primary_hex"]):
        palette["driveAccent"] = drive_palette["primary_hex"]

    # Discover optional Blender 3D stage assets (.glb, looping .mp4/.webm) under assets/blender_3d/
    blender_assets = []
    blender_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "blender_3d")
    if os.path.isdir(blender_dir):
        public_bdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "remotion", "public", "blender_3d")
        for fname in sorted(os.listdir(blender_dir)):
            ext = os.path.splitext(fname)[1].lower().lstrip(".")
            if ext not in ("glb", "mp4", "webm"):
                continue
            src_fp = os.path.join(blender_dir, fname)
            if not os.path.isfile(src_fp) or os.path.getsize(src_fp) <= 0:
                continue
            if persist_state:
                try:
                    import shutil as _shutil
                    os.makedirs(public_bdir, exist_ok=True)
                    _shutil.copy2(src_fp, os.path.join(public_bdir, fname))
                except Exception:
                    pass
            blender_assets.append(
                {
                    "kind": ext,
                    "filename": fname,
                    "publicPath": f"blender_3d/{fname}",
                    "sourcePath": f"assets/blender_3d/{fname}",
                }
            )

    # Map blueprints onto the 4 switchable Remotion scene blocks + onset-synced SFX cues
    scene_blocks = []
    sfx_cues = []
    try:
        from reference_blueprint import build_scene_blocks_and_sfx_plan as _build_plan
        bp_plan = _build_plan(
            duration_sec,
            cut_timestamps,
            drive_bp=drive_bp,
            viral_bp=viral_bp,
            has_blender_asset=bool(blender_assets),
        )
        scene_blocks = bp_plan["sceneBlocks"]
        sfx_cues = bp_plan["sfxCues"]
    except Exception:
        pass

    # Deterministic plain-English jargon check (explains terms like 'vulnerability' once so clarity never drops)
    full_ctx = " ".join(str(b.get("narration") or "") for b in beats)
    for b_idx, b in enumerate(beats):
        raw_n = str(b.get("narration") or "")
        fixed_n = explain_unexplained_jargon(raw_n, script_context=full_ctx)
        if fixed_n != raw_n:
            b["narration"] = fixed_n
            if b_idx < len(segments):
                segments[b_idx]["text"] = fixed_n
            full_ctx += f" {fixed_n}"
    all_words = " ".join(s["text"] for s in segments).split()

    plan = {
        "format": "short",
        "generatedAt": generated_at,
        "seed": seed,
        "category": theme,
        "theme": theme,
        "themeLabel": theme_cfg["label"],
        "groundingRule": GROUNDING_PROMPT_RULE,
        "cardDedupRule": CARD_DEDUP_PROMPT_RULE,
        "consumerImpactRule": CONSUMER_IMPACT_PROMPT_RULE,
        "plainEnglishJargonRule": PLAIN_ENGLISH_JARGON_RULE,
        "rubricSelfCheckRule": RUBRIC_SELF_CHECK_RULE,
        "hookStyle": hook_style,
        "hookScore": hook_audit,
        "hookKeywords": story["keywords"],
        "sceneSequence": scene_sequence,
        "fullScript": strip_raw_metadata(" ".join(all_words)),
        "tools": facts["entities"],
        "concept": bg_id,
        "backgroundId": bg_id,
        "palette": palette,
        "optimizationRules": opt_rules,
        "driveBlueprint": drive_bp if drive_bp else None,
        "viralBlueprint": viral_bp if viral_bp else None,
        "cutTimestamps": cut_timestamps,
        "sceneBlocks": scene_blocks,
        "sfxCues": sfx_cues,
        "blenderAssets": blender_assets,
        "voice": LOCKED_VOICE_ID,
        "voiceLocked": True,
        "voiceRate": LOCKED_VOICE_RATE,
        "voicePitch": LOCKED_VOICE_PITCH,
        "identityLocks": (__import__("identity_guard").get_identity_lock_manifest()),
        "targetDurationSec": duration_plan["targetDurationSec"],
        "durationPolicy": duration_plan["policy"],
        "durationPlan": duration_plan,
        "durationSeconds": duration_sec,
        "audioFile": "audio_mix.mp3",
        "ttsEnabled": False,
        "lead": {
            "headline": facts["headline"],
            "sourceName": facts["source_name"],
            "sourceDomain": facts["domain"],
            "url": lead.get("url", ""),
            "summary": (
                " ".join(s for s in facts["sents"][:8] if s)[:1600]
                if len(facts["raw_summary"].split()) > len(story["b2"].split()) and facts["sents"]
                else (facts["raw_summary"] if len(facts["raw_summary"].split()) > len(story["b2"].split()) else story["b2"])
            ),
            "summarySentences": facts["sents"][:10],
            "articleWordCount": facts["article_word_count"],
            "commentsText": facts["comments_text"][:1600],
        },
        "beats": beats,
        "wordTimings": [],
        "captions": [],
        "sfxEvents": sfx_cues,
    }
    sanitize_storyboard_metadata(plan)
    deduplicate_storyboard_cards(plan, facts)
    ensure_complete_storyboard_sentences(plan, facts)
    return plan


def main():
    parser = argparse.ArgumentParser(description="Generate ELI10 storyboard.json with hard anti-repeat backgrounds.")
    parser.add_argument("--input", default="news_data.json", help="Input news JSON")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard JSON")
    parser.add_argument("--state", default=STATE_PATH, help="Persistent render state JSON (tracks last_background_id)")
    parser.add_argument("--rules", default="config/optimization_rules.json", help="Optimization rules JSON")
    parser.add_argument("--drive-blueprint", default="drive_blueprint.json", help="Optional Drive reference blueprint JSON")
    parser.add_argument("--viral-blueprint", default="viral_blueprint.json", help="Optional viral/competitor blueprint JSON")
    parser.add_argument("--last-bg", default="", help="Optional previous background ID to block")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news = json.load(f)

    plan = build_storyboard(
        news,
        state_path=args.state,
        last_bg_override=args.last_bg,
        rules_path=args.rules,
        drive_blueprint_path=args.drive_blueprint,
        viral_blueprint_path=args.viral_blueprint,
    )
    out_abs = os.path.abspath(args.output)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    print(
        f"Generated storyboard: bg={plan['backgroundId']} theme={plan['theme']} "
        f"targetDur={plan['targetDurationSec']}s ({plan['durationPlan']['tier']}) "
        f"voice={plan['voice']} (locked={plan['voiceLocked']}) "
        f"hook='{plan['beats'][0]['narration']}' words={len(plan['fullScript'].split())} "
        f"beats={plan['sceneSequence']} -> {out_abs}"
    )


if __name__ == "__main__":
    main()
