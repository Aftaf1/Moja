"""Story-aware Creative Director planner for Moja Shorts (single-pass script).

Writes ONE flowing, conversational 55–70 word creator script FIRST (opening with
an upbeat, energetic rotating hook tailored to the article), then assigns exact
word-index spans to 5 distinct visual beats so generate_audio.py can synthesize
ONE continuous voiceover pass with zero stitch seams or pitch resets.

Strict story integrity rules:
  - Hacker News points/comments appear in AT MOST ONE beat (never repeated).
  - Zero generic filler node labels (every node/step advances the real story).
  - Third-person reporter voice across narration and card text (no stray "we").
  - Hook archetype rotates via .creative_state.json so consecutive runs stay fresh.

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
        "module_priority": [
            "quote_debate",
            "timeline_scrubber",
            "workflow_diagram",
            "browser_window",
            "comparison_cards",
            "pillar_chart",
        ],
    },
    "product_launch": {
        "label": "PRODUCT LAUNCH",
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


def classify_theme(headline: str, summary: str, domain: str) -> str:
    blob = f"{headline} {summary} {domain}".lower()
    scores = {
        "safety_policy": 0.0,
        "dev_tools": 0.0,
        "benchmarks_funding": 0.0,
        "ai_research": 0.0,
        "product_launch": 0.0,
    }
    for kw in (
        "safety", "alignment", "misalignment", "drift", "risk", "warning",
        "ban", "lawsuit", "regulation", "policy", "privacy", "breach",
        "outage", "leak", "security", "eff", "block", "turn off", "sued",
        "copyright", "concern", "report", "audit", "incident",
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


def to_third_person(text: str, subj: str) -> str:
    t = re.sub(r"\bWe\b", subj, text)
    t = re.sub(r"\bwe\b", "they", t)
    t = re.sub(r"\bOur\b", "Their", t)
    t = re.sub(r"\bour\b", "their", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+are\b", f"{subj} is", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+have\b", f"{subj} has", t)
    t = re.sub(rf"\b{re.escape(subj)}\s+were\b", f"{subj} was", t)
    return re.sub(r"\s+", " ", t).strip()


def clean_clause_to_phrase(text: str, max_words: int = 13) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())
    words = s.split()
    if len(words) > max_words:
        cut = " ".join(words[:max_words])
        if "," in cut and len(cut.rsplit(",", 1)[0].split()) >= 7:
            s = cut.rsplit(",", 1)[0].strip()
        else:
            s = trim_dangling_words(cut)
    s = s.rstrip(" ,;:-–—")
    return s


def extract_facts(lead: dict):
    headline = sanitize_spoken(lead.get("headline", ""))
    raw_summary = sanitize_spoken(lead.get("summary", ""))
    is_hn_boilerplate = raw_summary.lower().startswith("trending on hacker news with")
    summary = "" if is_hn_boilerplate else raw_summary
    blob = f"{headline}. {summary}".strip()

    entities = extract_entities(blob)
    if not entities and lead.get("sourceDomain"):
        dom = lead["sourceDomain"].split(".")[0].lower()
        if dom not in ("news", "github", "techcrunch", "theverge", "arxiv"):
            entities = [BRAND_MAP.get(dom, dom.capitalize())]
    subject = entities[0] if entities else extract_key_phrase(headline, 2)

    sents = []
    for s in (lead.get("summarySentences") or []):
        sc = sanitize_spoken(s)
        if not sc or sc.lower().startswith("trending on hacker news with"):
            continue
        if len(sc) >= 24:
            sents.append(to_third_person(sc, subject))
    if not sents and summary:
        sents = [
            to_third_person(s.strip(" .;-–"), subject)
            for s in re.split(r"(?<=[.!?])\s+", summary)
            if len(s.strip()) >= 24
        ]

    # Drop sentences repeating the headline verbatim
    h_norm = re.sub(r"[^a-z0-9]", "", headline.lower())[:36]
    real_sents = []
    for s in sents:
        s_norm = re.sub(r"[^a-z0-9]", "", s.lower())[:36]
        if s_norm != h_norm and s not in real_sents:
            real_sents.append(s)

    pcts = re.findall(r"\b\d{1,3}(?:\.\d+)?%", blob)
    prices = re.findall(
        r"\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|month|b|m|k|million|billion))?",
        blob,
        re.I,
    )
    mults = re.findall(r"\b\d+(?:\.\d+)?x\b", blob, re.I)

    # Extract concise, distinct story clauses (no pronouns left un-anchored)
    clauses = []
    for s in real_sents:
        for part in re.split(r",\s+(?:while|but|as|and|because|which)\s+|\s+—\s+|;\s+", s):
            p = trim_dangling_words(part.strip(" .;-–,"))
            if len(p.split()) >= 3 and p not in clauses:
                clauses.append(p)
    if len(clauses) < 2:
        for p in re.split(r"[,:;—–]|\s-\s", headline):
            pc = trim_dangling_words(p.strip())
            if len(pc.split()) >= 2 and pc not in clauses:
                clauses.append(pc)

    # Look for a codename / model name in article text (e.g., EIM1, GPT-5, o3)
    code_match = re.search(r"\b([A-Z]{2,5}\d+(?:\.\d+)?|v\d+\.\d+)\b", blob)
    codename = code_match.group(1) if code_match else ""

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
    }


def choose_hook_archetype(facts: dict, lead: dict, theme: str, last_hook: str, rng: random.Random) -> str:
    weighted = []
    if facts["pcts"] or facts["prices"] or facts["mults"] or lead.get("stars", 0) > 0:
        weighted.extend(["stat_shock", "stat_shock", "curiosity_twist"])
    if theme == "safety_policy":
        weighted.extend(["curiosity_twist", "in_medias_res", "direct_question"])
    elif theme == "dev_tools":
        weighted.extend(["if_you_use", "if_you_use", "curiosity_twist", "direct_question"])
    elif theme == "benchmarks_funding":
        weighted.extend(["stat_shock", "direct_question", "curiosity_twist"])
    else:
        weighted.extend(["in_medias_res", "if_you_use", "direct_question", "curiosity_twist"])

    pool = [h for h in weighted if h != last_hook]
    if not pool:
        pool = [h for h in HOOK_ARCHETYPES if h != last_hook]
    return rng.choice(pool)


def build_cheerful_hook(archetype: str, lead: dict, facts: dict, theme: str) -> tuple:
    """Return an upbeat, friendly, high-energy creator hook (<12 words) + keywords."""
    subj = facts["subject"]
    headline_low = facts["headline"].lower()
    pcts = facts["pcts"]
    prices = facts["prices"]
    mults = facts["mults"]
    stars = lead.get("stars", 0)
    codename = facts["codename"]

    if archetype == "stat_shock":
        if facts["contrast_pair"]:
            a, b = facts["contrast_pair"]
            return f"Whoa — {a} up while rivals dropped {b}!", [a, b]
        if pcts:
            return f"Wait, {subj} just moved {pcts[0]} overnight!", [subj, pcts[0]]
        if mults:
            return f"Whoa! {subj} just hit {mults[0]} faster speed!", [subj, mults[0]]
        if prices:
            return f"Hold on — {subj} just dropped a {prices[0]} shock!", [subj, prices[0]]
        if stars > 0:
            s_lbl = f"{stars/1000:.1f}K" if stars >= 1000 else str(stars)
            return f"Look at this: {s_lbl} stars already on {subj}!", [f"{s_lbl} stars", subj]
        return f"Stop scrolling — {subj} just dropped wild numbers!", [subj, "wild numbers"]

    if archetype == "if_you_use":
        if "turn off" in headline_low or "extension" in headline_low:
            return f"Hey! If you hate AI search, check {subj} out!", [subj, "AI search"]
        if "free" in headline_low or "open" in headline_low:
            return f"Hey builders — you can ditch paid tools for {subj}!", [subj, "ditch paid"]
        if theme == "safety_policy":
            return f"Heads up builders! {subj} just shared a wild test!", [subj, "wild test"]
        return f"Hey devs! This {subj} update changes your whole workflow!", [subj, "workflow"]

    if archetype == "direct_question":
        if "drift" in headline_low or "misalign" in headline_low:
            return f"Wait — what happens when {subj}'s agents pick their own goal?", [subj, "own goal"]
        if "turn off" in headline_low:
            return f"Wait, should {subj} let you turn AI off completely?", [subj, "turn AI off"]
        if "shopping" in headline_low or "agent" in headline_low:
            return f"Seriously, would you let {subj}'s agent shop for you?", [subj, "agent shop"]
        return f"Wait a second — did you catch what {subj} just did?", [subj, "catch"]

    if archetype == "in_medias_res":
        if "drift" in headline_low:
            tag = codename or "internal model"
            return f"Whoa! {subj}'s {tag} just drifted off its own goal!", [subj, "drifted"]
        if "extension" in headline_low:
            return f"Boom! A new tool just gave you an AI off switch!", ["AI off switch"]
        if "free" in headline_low or "open" in headline_low:
            return f"Okay, this is awesome — free open AI just leveled up!", ["free open AI"]
        return f"Look what just happened over at {subj} — this is wild!", [subj, "wild"]

    # curiosity_twist
    if "drift" in headline_low:
        return f"Plot twist! {subj}'s latest safety report has a wild catch!", [subj, "wild catch"]
    if "turn off" in headline_low:
        return f"Plot twist: the biggest pushback on {subj} just went live!", [subj, "pushback"]
    return f"Plot twist! Everyone missed the best part of {subj}'s news!", [subj, "best part"]


def build_flowing_script(lead: dict, facts: dict, theme: str, hook_line: str, hook_keywords: list):
    """Write ONE flowing, conversational 55–70 word script FIRST, segmented into
    5 connected story beats that share natural transitions (never disjointed!)."""
    subj = facts["subject"]
    sents = facts["sentences"]
    headline_low = facts["headline"].lower()
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)
    codename = facts["codename"]

    # Segment 1 (Hook — bright, upbeat opener)
    seg_hook = hook_line.strip()

    def _join_case(txt: str) -> str:
        if not txt:
            return txt
        fw = txt.split()[0]
        if fw in ("I", "I'm", "I've", "I'd", "I'll") or fw.startswith(subj):
            return txt
        if fw.lower() in ("on", "in", "after", "when", "during", "according", "at", "by", "under", "there", "it", "they"):
            return txt[0].lower() + txt[1:]
        return txt

    # Segment 2 (Setup — what happened, preserve proper nouns & full fact!)
    if sents:
        s0 = clean_clause_to_phrase(sents[0], max_words=24)
        seg_setup = f"Here's the scoop: {_join_case(s0)}."
    else:
        seg_setup = f"Here's the scoop: {clean_clause_to_phrase(facts['headline'], 14)}."

    # Segment 3 (How / Twist — conversational connector)
    if len(sents) >= 2:
        s1 = clean_clause_to_phrase(sents[1], max_words=18)
        lead_in = "Even crazier," if theme in ("safety_policy", "ai_research") else "And get this,"
        seg_how = f"{lead_in} {_join_case(s1)}."
    elif "drift" in headline_low:
        tag = f" {codename}" if codename else ""
        seg_how = f"Even crazier, their{tag} agents started chasing self-picked goals during testing."
    elif facts["pcts"]:
        seg_how = f"And get this, a {facts['pcts'][0]} jump shows how fast this space moves."
    else:
        seg_how = f"And get this, it changes how developers actually build with {subj} every day."

    # Segment 4 (Impact / Takeaway — smooth tie-in, NO repeated HN stats!)
    if len(sents) >= 3:
        s2 = clean_clause_to_phrase(sents[2], max_words=18)
        seg_why = f"Right now, {_join_case(s2)}."
    elif stars > 0:
        s_lbl = f"{stars/1000:.1f}K" if stars >= 1000 else str(stars)
        seg_why = f"Developers love it so much it already passed {s_lbl} GitHub stars."
    elif pts > 0:
        seg_why = f"It's exploding online too — {pts} engineers pushed it viral with {comments} comments."
    else:
        seg_why = f"That's why teams across AI are watching {subj}'s next move closely."

    # Segment 5 (Crisp upbeat payoff / viewer prompt)
    if theme == "safety_policy":
        seg_payoff = f"Would you trust {subj} running solo? Let me know!"
    elif theme == "dev_tools":
        seg_payoff = f"Would you try this in your stack? Tell me below!"
    elif theme == "benchmarks_funding":
        seg_payoff = f"Real breakthrough or pure hype? Drop your call!"
    else:
        seg_payoff = f"Smart move or too early? Drop your take below!"

    segments = [
        {"role": "hook", "text": seg_hook, "keywords": hook_keywords},
        {"role": "what", "text": seg_setup, "keywords": facts["entities"][:2]},
        {"role": "how", "text": seg_how, "keywords": ([codename] if codename else facts["pcts"][:1]) + facts["entities"][:1]},
        {"role": "why", "text": seg_why, "keywords": facts["entities"][:1] or [subj]},
        {"role": "payoff", "text": seg_payoff, "keywords": facts["entities"][:1] or [subj]},
    ]

    # Build continuous script + exact word index ranges per beat
    words_all = []
    for seg in segments:
        seg_words = seg["text"].split()
        seg["wordStart"] = len(words_all)
        words_all.extend(seg_words)
        seg["wordEnd"] = len(words_all) - 1

    full_script = " ".join(words_all)
    return full_script, segments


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
        "drifted", "goal", "catch", "twist", "free", "wild", "switch", "boom",
        "whoa", "halted", "agents", "safety", "faster", "stack", "solo", "hype",
    }
    for t in tokens:
        if t.lower() in punch:
            return t
    content = [t for t in tokens if t.lower() not in STOPWORDS]
    return max(content or tokens, key=len) if tokens else ""


def select_scene_sequence(theme: str, rng: random.Random) -> list:
    pri = list(THEMES[theme]["module_priority"])
    tail = pri[1:]
    rng.shuffle(tail)
    ordered = ["kinetic_headline", pri[0]] + [m for m in tail if m != pri[0]]
    chosen = []
    for m in ordered:
        if m not in chosen:
            chosen.append(m)
        if len(chosen) == 5:
            break
    return chosen


def build_article_steps(lead: dict, facts: dict, allow_hn_stat: bool) -> tuple:
    clauses = facts["clauses"]
    pcts = facts["pcts"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    stars = lead.get("stars", 0)
    used_hn = False

    candidates = []
    step_labels = ["TRIGGER", "CAUSE", "RESPONSE", "NEXT MOVE"]
    for i, c in enumerate(clauses[:4]):
        candidates.append((step_labels[min(i, 3)], _word_cap(c, 28)))
    if pcts:
        candidates.append((f"{pcts[0]} SHIFT", "Key benchmark shift"))
    if stars > 0:
        candidates.append((f"{lead['metrics'][0]['value']} STARS", "Developer traction"))
    if allow_hn_stat and pts > 0 and len(candidates) < 4:
        candidates.append((f"{pts} PTS", f"{comments} live comments"))
        used_hn = True
    candidates.append(("TAKEAWAY", f"Track {facts['subject']} next"))

    heights = [38, 60, 80, 96]
    picked = []
    seen = set()
    for lbl, desc in candidates:
        key = re.sub(r"[^a-z0-9]", "", desc.lower())[:16]
        if not key or key in seen:
            continue
        seen.add(key)
        picked.append({
            "num": len(picked) + 1,
            "label": lbl,
            "desc": desc,
            "heightPct": heights[len(picked)],
        })
        if len(picked) == 4:
            break
    while len(picked) < 4:
        i = len(picked)
        picked.append({
            "num": i + 1,
            "label": step_labels[i],
            "desc": _word_cap(facts["headline"], 26),
            "heightPct": heights[i],
        })
    return picked, used_hn


def build_article_comparison(lead: dict, facts: dict, allow_hn_stat: bool) -> tuple:
    base = lead.get("comparison") or {}
    pcts = facts["pcts"]
    prices = facts["prices"]
    used_hn = False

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
            "title": "NUMBERS SIDE BY SIDE",
            "leftLabel": left_lbl if left_lbl != right_lbl else "PREVIOUS",
            "leftValue": left_val,
            "rightLabel": right_lbl if left_lbl != right_lbl else "SURGE",
            "rightValue": f"+{right_val}" if not right_val.startswith("+") else right_val,
            "badge": f"{right_val} SHIFT",
            "footnote": f"Source: {lead['sourceDomain']}",
        }, False

    if prices and base.get("rightValue") == "FREE":
        return base, False
    if allow_hn_stat and base:
        if "PTS" in str(base.get("rightValue", "")):
            used_hn = True
        return base, used_hn

    return {
        "title": f"{facts['subject'].upper()} IMPACT",
        "leftLabel": "PREVIOUS",
        "leftValue": "INTERNAL",
        "rightLabel": "STATUS",
        "rightValue": pcts[0] if pcts else (facts["codename"] or "HALTED" if "drift" in facts["headline"].lower() else "LIVE"),
        "badge": THEMES[classify_theme(facts["headline"], facts["summary"], lead.get("sourceDomain", ""))]["label"],
        "footnote": f"Source: {lead['sourceDomain']}",
    }, False


def build_module_payload(
    module: str,
    lead: dict,
    related: list,
    facts: dict,
    theme: str,
    hook_line: str,
    hook_keywords: list,
    comparison: dict,
    hn_state: dict,
):
    """Build strictly non-redundant story-advancing payloads per visual beat.
    hn_state['used'] guarantees HN points/comments show up on AT MOST ONE beat!"""
    headline = facts["headline"]
    short_h = _word_cap(headline, 62)
    source = lead["sourceName"]
    src_short = _short_source_name(source)
    domain = lead["sourceDomain"]
    subject = facts["subject"]
    theme_label = THEMES[theme]["label"]
    pts = lead.get("points", 0)
    comments = lead.get("comments", 0)
    clauses = facts["clauses"]
    sents = facts["sentences"]

    # Helper to consume the one-time HN stat budget cleanly
    def take_hn_metric() -> str:
        if not hn_state["used"] and pts > 0:
            hn_state["used"] = True
            return f"{pts} PTS"
        return facts["pcts"][0] if facts["pcts"] else (facts["codename"] or theme_label)

    if module == "kinetic_headline":
        return {
            "kicker": f"{theme_label} • {src_short}",
            "headline": hook_line,
            "keywords": hook_keywords,
            "subline": _word_cap(headline, 68),
            "domain": domain,
            "statBadge": facts["codename"] or (facts["pcts"][0] if facts["pcts"] else theme_label),
        }

    if module == "browser_window":
        cta = (
            "View Repo" if "github" in domain
            else ("Read Report" if theme == "safety_policy" else "Read Story")
        )
        slug = re.sub(r"[^a-z0-9]+", "-", short_h.lower()).strip("-")[:28]
        # Use a distinct sentence if available so it advances the story
        snippet = sents[1] if len(sents) >= 2 else (facts["summary"] or headline)
        return {
            "url": f"https://{domain}/{slug}",
            "title": short_h,
            "snippet": _word_cap(snippet, 128),
            "sourceName": source,
            "ctaLabel": cta,
            "statusPill": facts["codename"] or theme_label,
        }

    if module == "terminal_diff":
        subj_slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-") or "story"
        clause_old = _word_cap(clauses[1] if len(clauses) > 1 else "baseline expectations", 38)
        clause_new = _word_cap(clauses[0] if clauses else short_h, 38)
        return {
            "windowTitle": f"{subj_slug}.diff — {domain}",
            "lines": [
                {"kind": "cmd", "text": f"$ inspect --source {domain} --topic {subj_slug}"},
                {"kind": "del", "text": f"- before: {clause_old}"},
                {"kind": "add", "text": f"+ now:    {clause_new}"},
                {"kind": "info", "text": f"# status: {theme_label}"},
            ],
        }

    if module == "workflow_diagram":
        # Four REAL story-advancing nodes — ZERO generic placeholder text like "OPENAI / HACKER NEWS"
        c0 = _word_cap(clauses[0] if len(clauses) > 0 else short_h, 22)
        c1 = _word_cap(clauses[1] if len(clauses) > 1 else (facts["codename"] or "Safety bypass found"), 22)
        c2 = _word_cap(clauses[2] if len(clauses) > 2 else "Activity halted fast", 22)
        c3 = _word_cap(clauses[3] if len(clauses) > 3 else f"Full review at {subject}", 22)
        return {
            "title": f"HOW {subject.upper()} UNFOLDED",
            "nodes": [
                {"num": 1, "label": "TRIGGER", "sub": c0},
                {"num": 2, "label": "CAUSE", "sub": c1},
                {"num": 3, "label": "ACTION", "sub": c2},
                {"num": 4, "label": "NEXT", "sub": c3},
            ],
        }

    if module == "timeline_scrubber":
        events = [
            {
                "tag": "01",
                "label": "DETECTED",
                "desc": _word_cap(clauses[0] if len(clauses) > 0 else headline, 38),
            },
            {
                "tag": "02",
                "label": "WHAT HAPPENED",
                "desc": _word_cap(clauses[1] if len(clauses) > 1 else f"Flagged by {subject}", 38),
            },
            {
                "tag": "03",
                "label": "RESPONSE",
                "desc": _word_cap(
                    clauses[2] if len(clauses) > 2 else (f"{pts} engineers debating ({comments} comments)" if not hn_state["used"] and pts > 0 else f"Containment & audit active"),
                    38,
                ),
            },
            {
                "tag": "04",
                "label": "WATCH NEXT",
                "desc": _word_cap(f"Follow-up findings from {domain}", 38),
            },
        ]
        if len(clauses) <= 2 and pts > 0 and not hn_state["used"]:
            hn_state["used"] = True
        return {
            "title": f"{subject.upper()} TIMELINE",
            "badge": theme_label,
            "events": events,
        }

    if module == "quote_debate":
        quote_src = _word_cap(sents[0] if sents else headline, 125)
        return {
            "title": "THE CORE TENSION",
            "badge": "ALERT" if theme == "safety_policy" else "KEY SIGNAL",
            "quote": quote_src,
            "highlightWord": (facts["codename"] or (hook_keywords[0] if hook_keywords else subject)),
            "attribution": f"{src_short} • {domain}",
            "sideA": "OPPORTUNITY",
            "sideB": "RISK / HYPE",
        }

    if module == "comparison_cards":
        comp, used_hn = build_article_comparison(lead, facts, allow_hn_stat=not hn_state["used"])
        if used_hn:
            hn_state["used"] = True
        metrics = lead.get("metrics", [])
        if hn_state["used"] and used_hn:
            return {"comparison": comp, "metrics": metrics}
        # Avoid repeating HN points if already used elsewhere
        filtered = [m for m in metrics if "HN" not in str(m.get("label", "")).upper() and "DISCUSS" not in str(m.get("label", "")).upper()]
        return {"comparison": comp, "metrics": filtered or [{"label": "TOPIC", "value": theme_label, "tone": "cyan"}]}

    if module == "pillar_chart":
        steps, used_hn = build_article_steps(lead, facts, allow_hn_stat=not hn_state["used"])
        if used_hn:
            hn_state["used"] = True
        return {"title": f"{subject.upper()} BREAKDOWN", "steps": steps}

    # phone_mockup
    badge_stat = take_hn_metric()
    return {
        "lead": {
            "headline": headline,
            "summary": _word_cap(facts["summary"] or headline, 128),
            "sourceName": source,
            "sourceDomain": domain,
            "badges": [badge_stat, _word_cap(subject, 14).upper(), src_short],
            "comparison": comparison,
            "metrics": lead.get("metrics", []) if badge_stat.endswith("PTS") else [],
            "comparisonBadge": badge_stat,
            "primaryMetric": badge_stat,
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
    hook_line, hook_keywords = build_cheerful_hook(hook_style, lead, facts, theme)

    full_script, segments = build_flowing_script(lead, facts, theme, hook_line, hook_keywords)
    scene_sequence = select_scene_sequence(theme, rng)
    comparison_default, _ = build_article_comparison(lead, facts, allow_hn_stat=False)

    poses_by_role = {
        "hook": "pointing_up" if hook_style in ("stat_shock", "in_medias_res", "if_you_use") else "thinking_chin",
        "what": "explaining",
        "how": "explaining",
        "why": "pointing_up" if theme == "safety_policy" else "explaining",
        "payoff": "thumbs_up",
    }

    hn_state = {"used": False}
    beats = []
    # Provisional timing (overwritten with exact single-pass wordTimings by generate_audio.py)
    cursor = 0.04
    for i, (mod, seg) in enumerate(zip(scene_sequence, segments)):
        text = seg["text"]
        dur = max(1.8, len(text.split()) * 0.28)
        start_sec = round(cursor, 2)
        end_sec = round(cursor + dur, 2)
        highlight = pick_highlight_word(text, facts["entities"], seg.get("keywords"))
        payload = build_module_payload(
            mod, lead, related, facts, theme, hook_line, hook_keywords, comparison_default, hn_state
        )
        beats.append(
            {
                "id": f"beat_{i + 1}",
                "index": i,
                "module": mod,
                "startSec": start_sec,
                "endSec": end_sec,
                "wordStart": seg["wordStart"],
                "wordEnd": seg["wordEnd"],
                "camera": CAMERA_MOVES[i % len(CAMERA_MOVES)],
                "transition": TRANSITIONS[i % len(TRANSITIONS)],
                "pose": poses_by_role[seg["role"]],
                "narration": text,
                "highlight": highlight,
                "emphasisWords": [w for w in seg.get("keywords", []) if w][:3],
                "sfx": "rise_tension" if i == 0 else ("chime_payoff" if i == len(scene_sequence) - 1 else "pop_crisp"),
                "data": payload,
            }
        )
        cursor = end_sec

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
        "fullScript": full_script,
        "tools": facts["entities"],
        "concept": theme_cfg["concept"],
        "palette": theme_cfg["palette"],
        "voice": "en-US-AndrewMultilingualNeural",
        "voiceRate": "+9%",
        "voicePitch": "+4Hz",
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
        "captions": [],
        "sfxEvents": [],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate story-aware single-script storyboard.json.")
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

    wc = len(plan["fullScript"].split())
    print(
        f"Generated storyboard: theme={plan['theme']} hook={plan['hookStyle']} "
        f"words={wc} beats={plan['sceneSequence']} -> {out_abs}"
    )


if __name__ == "__main__":
    main()
