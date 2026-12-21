"""Story-driven Creative Director for Moja daily AI/tech Shorts.

Analyzes the fetched RSS article in news_data.json (headline, summary, source,
category, numbers/prices, tool names) and generates a unique storyboard.json
so every daily Short gets a tailored combination of:
  - Visual concept / backdrop
  - Mood-matched accent palette
  - 4 unique top-55% scene modules (no duplicates within a Short)
  - Per-beat camera motion
  - Per-beat 2D presenter pose cues
  - Clean spoken narration beats for edge-tts voiceover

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
        "soft": "rgba(163, 230, 53, 0.20)",
        "border": "rgba(190, 242, 100, 0.85)",
        "secondary": "#38bdf8",
        "secondarySoft": "rgba(56, 189, 248, 0.18)",
        "positive": "#22c55e",
        "glow": "rgba(163, 230, 53, 0.45)",
    },
    "blue": {
        "name": "blue",
        "primary": "#3b82f6",
        "soft": "rgba(59, 130, 246, 0.22)",
        "border": "rgba(96, 165, 250, 0.88)",
        "secondary": "#facc15",
        "secondarySoft": "rgba(250, 204, 21, 0.16)",
        "positive": "#22c55e",
        "glow": "rgba(59, 130, 246, 0.48)",
    },
    "emerald": {
        "name": "emerald",
        "primary": "#22c55e",
        "soft": "rgba(34, 197, 94, 0.20)",
        "border": "rgba(74, 222, 128, 0.85)",
        "secondary": "#38bdf8",
        "secondarySoft": "rgba(56, 189, 248, 0.18)",
        "positive": "#a3e635",
        "glow": "rgba(34, 197, 94, 0.46)",
    },
    "amber": {
        "name": "amber",
        "primary": "#facc15",
        "soft": "rgba(250, 204, 21, 0.18)",
        "border": "rgba(253, 224, 71, 0.85)",
        "secondary": "#3b82f6",
        "secondarySoft": "rgba(59, 130, 246, 0.20)",
        "positive": "#22c55e",
        "glow": "rgba(250, 204, 21, 0.42)",
    },
    "coral": {
        "name": "coral",
        "primary": "#fb7185",
        "soft": "rgba(251, 113, 133, 0.20)",
        "border": "rgba(253, 164, 175, 0.85)",
        "secondary": "#facc15",
        "secondarySoft": "rgba(250, 204, 21, 0.18)",
        "positive": "#22c55e",
        "glow": "rgba(251, 113, 133, 0.45)",
    },
}

CAMERA_MOVES = ["zoom_in", "iso_pan", "tilt_parallax", "pull_back"]

TOOL_PATTERNS = [
    "OpenAI", "Anthropic", "Claude", "ChatGPT", "GPT", "Gemini", "Google",
    "Meta", "Llama", "Mistral", "DeepSeek", "Nvidia", "Apple", "Microsoft",
    "GitHub", "Hugging Face", "Cursor", "Blender", "Linux", "Python",
    "Docker", "Chrome", "Firefox", "Cloudflare", "Vercel", "Ollama",
]


def seed_for_story(headline: str, generated_at: str) -> int:
    day = (generated_at or datetime.now(timezone.utc).isoformat())[:10]
    digest = hashlib.sha256(f"{day}|{headline}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def detect_category(blob: str) -> str:
    low = blob.lower()
    if any(k in low for k in ("block", "ban", "warn", "risk", "lawsuit", "leak", "breach", "misalignment", "halt", "stop")):
        return "alert_debate"
    if any(k in low for k in ("free", "open source", "open-source", "mit license", "apache", "zero cost")):
        return "free_opensource"
    if any(k in low for k in ("github", "cli", "code", "api", "script", "dev", "sdk", "terminal", "repo", "rust", "python")):
        return "developer_tool"
    if any(k in low for k in ("$", "price", "billion", "million", "funding", "valuation", "revenue", "%", "benchmark", "faster")):
        return "big_numbers"
    return "ai_brief"


def extract_tool_names(blob: str):
    found = []
    for name in TOOL_PATTERNS:
        if re.search(rf"\b{re.escape(name)}\b", blob, re.I):
            found.append(name)
    return found[:3] or ["AI Stack"]


def sanitize_spoken(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[`*_#\[\]{}<>|]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def choose_palette(category: str, rng: random.Random) -> dict:
    preferred = {
        "free_opensource": ["emerald", "lime"],
        "developer_tool": ["lime", "blue"],
        "alert_debate": ["coral", "amber"],
        "big_numbers": ["amber", "emerald"],
        "ai_brief": ["blue", "lime", "amber"],
    }.get(category, list(PALETTES.keys()))
    return PALETTES[rng.choice(preferred)]


def choose_concept(category: str, rng: random.Random, seed: int) -> str:
    # Bias subtly by category while rotating across all 5 concepts over time
    if category == "developer_tool" and seed % 2 == 0:
        return "blueprint_terminal"
    if category == "free_opensource" and seed % 2 == 0:
        return "glossy_reflection"
    if category == "big_numbers" and seed % 3 == 0:
        return "isometric_grid"
    return CONCEPTS[seed % len(CONCEPTS)]


def pick_beat_modules(category: str, lead: dict, rng: random.Random):
    has_code_angle = category == "developer_tool" or "github.com" in lead.get("url", "").lower()
    has_price_or_free = bool(
        re.search(r"\$|free|open[- ]source", f"{lead['headline']} {lead['summary']}", re.I)
    )

    hook_pool = ["browser_window", "phone_mockup"]
    mid_pool = (
        ["terminal_diff", "comparison_cards", "workflow_diagram"]
        if has_code_angle
        else ["comparison_cards", "workflow_diagram", "terminal_diff"]
    )
    if has_price_or_free and "comparison_cards" in mid_pool:
        mid_pool.remove("comparison_cards")
        mid_pool.insert(0, "comparison_cards")

    hook = rng.choice(hook_pool)
    rng.shuffle(mid_pool)
    if has_price_or_free:
        mid1 = "comparison_cards"
        mid2 = next(m for m in mid_pool if m != mid1)
    elif has_code_angle:
        mid1 = "terminal_diff"
        mid2 = next(m for m in mid_pool if m != mid1)
    else:
        mid1 = mid_pool[0]
        mid2 = mid_pool[1]

    closer_pool = ["pillar_chart", "workflow_diagram"]
    closer = next((c for c in closer_pool if c not in (hook, mid1, mid2)), "pillar_chart")

    return [hook, mid1, mid2, closer]


def pick_highlight_word(text: str) -> str:
    tokens = [w.strip(".,!?:;\"'()") for w in text.split() if w.strip(".,!?:;\"'()")]
    for t in tokens:
        if any(ch.isdigit() for ch in t) or "$" in t or "%" in t:
            return t
    boost = {
        "free", "open", "new", "viral", "fast", "faster", "block", "blocked",
        "stop", "save", "github", "ai", "claude", "openai", "gemini", "google",
        "points", "stars", "steps", "build", "today", "now", "worth", "shift",
    }
    for t in tokens:
        if t.lower() in boost:
            return t
    return max(tokens, key=len) if tokens else ""


def build_module_payload(module: str, lead: dict, related: list, tools: list, category: str):
    headline = lead["headline"]
    short_h = " ".join(headline.split()[:8])
    source = lead["sourceName"]
    domain = lead["sourceDomain"]
    badge_primary = lead["comparison"]["badge"]

    if module == "browser_window":
        cta = "Open Source" if "github" in domain else ("Read Breakdown" if category != "alert_debate" else "See Rule")
        return {
            "url": f"https://{domain}/{re.sub(r'[^a-z0-9]+', '-', short_h.lower()).strip('-')[:26]}",
            "title": short_h,
            "snippet": lead["summary"][:135],
            "sourceName": source,
            "ctaLabel": cta,
            "statusPill": badge_primary,
        }

    if module == "terminal_diff":
        tool_slug = re.sub(r"[^a-z0-9]+", "-", tools[0].lower()).strip("-") or "stack"
        if category == "alert_debate":
            lines = [
                {"kind": "cmd", "text": f"$ inspect policy --target {tool_slug}"},
                {"kind": "del", "text": "- allow: *   # unrestricted crawler access"},
                {"kind": "add", "text": f"+ block: {tool_slug}-bot  # opt-out enabled"},
                {"kind": "info", "text": f"# trending: {lead['points'] or 'LIVE'} pts on {source}"},
            ]
        elif category == "free_opensource":
            lines = [
                {"kind": "cmd", "text": f"$ git clone {domain}/{tool_slug}"},
                {"kind": "del", "text": "- cost: $20/mo subscription required"},
                {"kind": "add", "text": "+ cost: $0/mo  # open-source release"},
                {"kind": "info", "text": f"# {lead['metrics'][0]['value']} {lead['metrics'][0]['label'].lower()}"},
            ]
        else:
            lines = [
                {"kind": "cmd", "text": f"$ track signal --source {domain}"},
                {"kind": "del", "text": "- workflow: manual checking & slow setup"},
                {"kind": "add", "text": f"+ workflow: automated {tools[0]} pipeline"},
                {"kind": "info", "text": f"# {lead['metrics'][0]['value']} {lead['metrics'][0]['label'].lower()}"},
            ]
        return {
            "windowTitle": f"moja — {domain}",
            "lines": lines,
        }

    if module == "workflow_diagram":
        nodes = [
            {"num": 1, "label": "SIGNAL", "sub": source.split()[0].upper()},
            {"num": 2, "label": tools[0].upper()[:10], "sub": "CORE TECH"},
            {"num": 3, "label": "IMPACT", "sub": lead["metrics"][0]["value"][:10]},
            {"num": 4, "label": "ACTION", "sub": "SHIP / TEST"},
        ]
        return {
            "title": "HOW THE SHIFT FLOWS",
            "nodes": nodes,
        }

    if module == "comparison_cards":
        return {
            "comparison": lead["comparison"],
            "metrics": lead["metrics"],
        }

    if module == "pillar_chart":
        return {
            "title": "4-STEP BREAKDOWN",
            "steps": lead["steps"],
        }

    # phone_mockup
    return {
        "lead": {
            "headline": headline,
            "summary": lead["summary"],
            "sourceName": source,
            "sourceDomain": domain,
            "badges": lead.get("badges", []),
            "comparison": lead.get("comparison", {"badge": badge_primary}),
            "metrics": lead.get("metrics", []),
            "comparisonBadge": badge_primary,
            "primaryMetric": lead["metrics"][0]["value"] if lead.get("metrics") else "LIVE",
        },
        "relatedStories": related[:2],
    }


def trim_dangling_words(text: str) -> str:
    dangling = {"with", "and", "or", "to", "for", "of", "in", "on", "at", "by", "from", "the", "a", "an", "as"}
    words = text.strip(" ,;:-–—").split()
    while words and words[-1].lower().strip(".,;:") in dangling:
        words.pop()
    return " ".join(words).rstrip(".,;:-–—")


def build_narrations(lead: dict, tools: list, category: str, modules: list):
    short_title = trim_dangling_words(" ".join(lead["headline"].split()[:10]))
    source = lead["sourceName"]
    pts = lead.get("points", 0)
    stars = lead.get("stars", 0)
    comp = lead["comparison"]
    tool_phrase = tools[0] if tools and tools[0] != "AI Stack" else "this AI shift"

    # Hook (beat 0)
    if category == "alert_debate":
        hook = f"Wait — why is everyone talking about this? {short_title}."
    elif category == "free_opensource":
        hook = f"Stop paying right now. {short_title}."
    else:
        hook = f"Big tech news today. {short_title}."

    # Beat 1 (reveal / proof)
    if stars > 0:
        b1 = f"It already crossed {lead['metrics'][0]['value']} GitHub stars, and it's trending on {source}."
    elif pts > 0:
        b1 = f"On {source}, it just hit {pts} points with {lead['comments']} comments."
    else:
        first_sent = re.split(r"(?<=[.!?])\s+", lead["summary"])[0]
        b1 = sanitize_spoken(first_sent) if len(first_sent.split()) <= 20 else f"Developers on {source} are watching {tool_phrase} closely today."

    # Beat 2 (contrast / mechanics)
    if comp["rightValue"] == "FREE":
        b2 = f"Instead of paying {comp['leftValue']}, this option switches the cost straight to free."
    elif modules[2] == "terminal_diff":
        b2 = f"With one quick config change, builders can control {tool_phrase} directly in code."
    elif modules[2] == "workflow_diagram":
        b2 = f"The flow is clean: spot the signal, explore {tool_phrase}, and test the impact fast."
    else:
        b2 = f"That turns a noisy headline into a clear edge for builders and creators."

    # Beat 3 (takeaway / closer)
    b3 = f"Here are the four quick steps to know — follow for tomorrow's AI breakdown."

    return [sanitize_spoken(x) for x in (hook, b1, b2, b3)]


def pose_for_beat(idx: int, module: str, category: str) -> str:
    if idx == 0:
        return "thinking_chin"
    if idx == 3:
        return "thumbs_up"
    if module in ("browser_window", "phone_mockup", "comparison_cards"):
        return "pointing_up"
    if module in ("terminal_diff", "pillar_chart", "workflow_diagram"):
        return "explaining"
    return "pointing_up" if category == "free_opensource" else "explaining"


def generate_plan(news_data: dict, force_concept: str = "", force_palette: str = "") -> dict:
    lead = news_data["lead"]
    related = news_data.get("relatedStories", [])
    blob = f"{lead['headline']} {lead['summary']}"
    category = detect_category(blob)
    tools = extract_tool_names(blob)

    seed = seed_for_story(lead["headline"], news_data.get("generatedAt", ""))
    rng = random.Random(seed)

    concept = force_concept if force_concept in CONCEPTS else choose_concept(category, rng, seed)
    palette = PALETTES[force_palette] if force_palette in PALETTES else choose_palette(category, rng)
    modules = pick_beat_modules(category, lead, rng)
    narrations = build_narrations(lead, tools, category, modules)

    # Rotate camera motions so no two consecutive beats repeat the exact move
    cam_order = list(CAMERA_MOVES)
    rng.shuffle(cam_order)

    beats = []
    cursor = 0.35
    for idx, mod in enumerate(modules):
        text = narrations[idx]
        est_dur = max(3.6, min(6.4, len(text.split()) * 0.42 + 0.9))
        start_sec = round(cursor, 2)
        end_sec = round(cursor + est_dur, 2)
        cursor = end_sec + 0.42  # comfortable breathing pause

        beats.append(
            {
                "id": f"beat_{idx + 1}",
                "index": idx,
                "module": mod,
                "startSec": start_sec,
                "endSec": end_sec,
                "camera": cam_order[idx % len(cam_order)],
                "pose": pose_for_beat(idx, mod, category),
                "narration": text,
                "highlight": pick_highlight_word(text),
                "sfx": "click" if mod == "browser_window" else ("pop" if idx > 0 else "whoosh"),
                "data": build_module_payload(mod, lead, related, tools, category),
            }
        )

    total_duration = round(cursor + 0.4, 2)

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "category": category,
        "tools": tools,
        "concept": concept,
        "palette": palette,
        "voice": "en-US-AndrewMultilingualNeural",
        "voiceRate": "-8%",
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
            {"type": "whoosh", "timeSec": max(0.0, b["startSec"] - 0.12)}
            for b in beats
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate story-driven storyboard JSON.")
    parser.add_argument("--input", default="news_data.json", help="Input news_data.json path")
    parser.add_argument("--output", default="storyboard.json", help="Output storyboard.json path")
    parser.add_argument("--concept", default="", help="Optional backdrop override")
    parser.add_argument("--palette", default="", help="Optional palette override")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        news_data = json.load(f)

    plan = generate_plan(news_data, force_concept=args.concept, force_palette=args.palette)

    out_abs = os.path.abspath(args.output)
    out_dir = os.path.dirname(out_abs)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    print(
        f"Generated storyboard: concept={plan['concept']} palette={plan['palette']['name']} "
        f"beats={[b['module'] for b in plan['beats']]} poses={[b['pose'] for b in plan['beats']]} "
        f"duration={plan['durationSeconds']}s -> {out_abs}"
    )


if __name__ == "__main__":
    main()
