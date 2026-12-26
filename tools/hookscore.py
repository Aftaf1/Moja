#!/usr/bin/env python3
"""Pre-render hook scorer for MojaWire Shorts & Long-Form videos.

Scores hooks across 5 dimensions (Specificity, Address/Relevance, Stakes,
Curiosity, Brevity) with weakest-link weighting, PLUS hard MojaWire gates:
  - Rejects raw RSS/HN prefixes (`Tell HN:`, `Ask HN:`, `Show HN:`, `Launch HN:`)
  - Rejects URLs and boilerplate/canned intros (`Hey guys`, `Today in AI news`, `Welcome back`)
  - Rejects vague buzzword-only fluff (`insane`, `crazy`, `revolutionary` without concrete anchor)

Usage:
    python tools/hookscore.py --hook "Claude just locked developers out mid-project." --mode short
    python tools/hookscore.py --storyboard storyboard.json --mode short --fail-under 50
    python tools/hookscore.py --hook "..." --mode longform --json
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS_PATH = os.path.join(HERE, "hooks.json")
FORMULAS = json.load(open(HOOKS_PATH, "r", encoding="utf-8"))["hooks"] if os.path.exists(HOOKS_PATH) else []

BANNED_OPENERS = [
    r"\btell\s+hn\s*:",
    r"\bask\s+hn\s*:",
    r"\bshow\s+hn\s*:",
    r"\blaunch\s+hn\s*:",
    r"https?://\S+",
    r"^(hey guys|welcome back|hello everyone|what'?s up guys|today in ai news|in this video)",
    r"^did you know\b",
]

FILLER = {
    "basically", "actually", "literally", "really", "very", "kind", "sort",
    "guys", "hey", "welcome", "today", "video", "subscribe", "channel",
}
VAGUE = {
    "amazing", "incredible", "insane", "crazy", "huge", "massive", "game",
    "changer", "secret", "powerful", "ultimate", "revolutionary", "unbelievable",
}
CONCRETE = re.compile(
    r"(\$\s?\d[\d,.]*(?:\s?[kmb]|billion|million)?|\b\d[\d,.]*\s?(?:%|k|m|b|x|s|h)\b|\b\d+\s?(?:second|minute|hour|day|week|month|year|shift|stor|tool)s?\b)",
    re.I,
)
YOU = re.compile(r"\b(you|your|you're|youre|yourself|builders?|developers?|coders?|teams?)\b", re.I)
STAKE = re.compile(
    r"\b(lose|lost|wasting|waste|quit|fail|broke|broken|cost|costs|costing|risk|before|stop|never|locked|lockout|outage|crashed|ban|banned|down|cheaper|free|worth|bet|fight|pull|paused|pay|paid)\b",
    re.I,
)
CURIOSITY = re.compile(
    r"\b(why|how|what|which|until|before|but|while|nobody|almost|except|reason|twist|catch|wait|changed|just|matched|could|should|will|would)\b",
    re.I,
)


def _words(t: str):
    return re.findall(r"[a-z0-9'%$.]+", (t or "").lower())


def find_hard_violations(text: str, mode: str = "short"):
    t = (text or "").strip()
    issues = []
    if not t:
        return ["empty_hook"]
    for pat in BANNED_OPENERS:
        if re.search(pat, t, re.I):
            issues.append(f"banned_pattern:{pat}")
    wc = len(t.split())
    if mode == "short" and wc > 12:
        issues.append(f"short_too_long:{wc}w (max 12w)")
    if mode == "short" and wc < 4:
        issues.append(f"short_too_short:{wc}w (min 4w)")
    if mode == "longform" and wc > 85:
        issues.append(f"longform_too_long:{wc}w (max 85w)")
    return issues


def specificity(t: str) -> int:
    w = _words(t)
    if not w:
        return 0
    nums = len(CONCRETE.findall(t))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    named = sum(1 for x in t.split() if x[:1].isupper() and len(x) >= 2)
    s = 42 + nums * 22 + min(26, named * 9) - vague * 14 - filler * 8
    return max(0, min(100, s))


def address(t: str) -> int:
    n = len(YOU.findall(t))
    first = 24 if YOU.search(" ".join(t.split()[:8])) else 0
    return max(0, min(100, 44 + n * 18 + first))


def stakes(t: str) -> int:
    n = len(STAKE.findall(t))
    return max(0, min(100, 34 + n * 24 + (16 if CONCRETE.search(t) else 0)))


def curiosity(t: str) -> int:
    n = len(CURIOSITY.findall(t))
    q = 18 if t.strip().endswith("?") else 0
    closed = -16 if re.search(r"\b(because|so that)\b", t, re.I) else 0
    return max(0, min(100, 36 + n * 18 + q + closed))


def brevity(t: str, mode: str = "short") -> int:
    n = len(t.split())
    if n == 0:
        return 0
    if mode == "short":
        if 5 <= n <= 10:
            return 100
        if n < 5:
            return max(40, 100 - (5 - n) * 18)
        return max(10, 100 - (n - 10) * 12)
    # long-form 0-30s hook: ~28-72 words
    if 24 <= n <= 72:
        return 100
    if n < 24:
        return max(45, 100 - (24 - n) * 3)
    return max(20, 100 - (n - 72) * 4)


def classify_formula(t: str):
    best, hits = None, 0
    for f in FORMULAS:
        n = sum(1 for p in f.get("match", []) if re.search(p, t, re.I))
        if n > hits:
            best, hits = f, n
    return (best["name"] if best else "News Conflict"), hits


def score_hook(text: str, mode: str = "short", min_score: int = 50) -> dict:
    t = (text or "").strip()
    issues = find_hard_violations(t, mode=mode)
    parts = {
        "SPECIFICITY": specificity(t),
        "ADDRESS": address(t),
        "STAKES": stakes(t),
        "CURIOSITY": curiosity(t),
        "BREVITY": brevity(t, mode=mode),
    }
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    if any(i.startswith("banned_pattern:") for i in issues):
        verdict = min(verdict, 25)
    band = "STRONG" if verdict >= 72 else ("WORKABLE" if verdict >= 50 else "WEAK")
    formula, hits = classify_formula(t)
    passed = (verdict >= min_score) and (not issues)
    return {
        "hook": t,
        "mode": mode,
        "properties": parts,
        "verdict": verdict,
        "band": band,
        "formula": formula,
        "matched": hits,
        "issues": issues,
        "passed": passed,
    }


def main():
    parser = argparse.ArgumentParser(description="Pre-render hook scorer for MojaWire.")
    parser.add_argument("--hook", default="", help="Single hook line to score")
    parser.add_argument("--storyboard", default="", help="Storyboard JSON to score Beat 1 / intro hook")
    parser.add_argument("--mode", choices=["short", "longform"], default="short")
    parser.add_argument("--min-score", type=int, default=50)
    parser.add_argument("--fail-under", type=int, default=0, help="Exit non-zero if score < fail-under or hard violation")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    hook_text = args.hook
    if not hook_text and args.storyboard:
        with open(args.storyboard, "r", encoding="utf-8") as f:
            sb = json.load(f)
        if args.mode == "longform":
            hook_text = sb.get("introHook", "") or (sb.get("chapters") or [{}])[0].get("narration", "")
        else:
            hook_text = (sb.get("beats") or [{}])[0].get("narration", "")

    if not hook_text:
        print("Provide --hook or --storyboard.", file=sys.stderr)
        sys.exit(2)

    threshold = args.fail_under if args.fail_under > 0 else args.min_score
    res = score_hook(hook_text, mode=args.mode, min_score=threshold)

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"HOOK [{res['mode']}]: {res['hook']}")
        for k, v in res["properties"].items():
            print(f"  {k:<12} {v:3d}  {'#' * (v // 5)}")
        print(f"  VERDICT      {res['verdict']:3d}  {res['band']} ({res['formula']})")
        if res["issues"]:
            print(f"  ISSUES       {', '.join(res['issues'])}")
        print(f"  STATUS       {'PASS' if res['passed'] else 'REJECT'}")

    if args.fail_under > 0 and not res["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
