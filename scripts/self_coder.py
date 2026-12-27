#!/usr/bin/env python3
"""Safe Bootcamp Self-Coder / Config Patcher for MojaWire.

Reads the side-by-side quality comparison emitted by `scripts/competitor_agent.py`
(`state/quality_comparison.json`), tunes pipeline editing rules in
`config/optimization_rules.json` (and optional `config/longform_rules.json`) for any
dimension below the target quality bar, updates `data/pipeline_state.json`, and
writes a concise summary to `$GITHUB_STEP_SUMMARY`.

Hard safety guarantees:
  - NEVER modifies `Presenter2D` (`remotion/src/components/Presenter.tsx`).
  - NEVER modifies `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`).
  - NEVER modifies `data/posted_stories.json`.
  - Flips `"finalized": true` in `data/pipeline_state.json` ONLY when the video meets
    both `targetQualityScore` (overall) and `minDimensionScore` (every dimension).
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]
GEMINI_MODEL = "gemini-3.5-flash-lite"

ENUM_BOUNDS = {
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

FLOAT_BOUNDS = {
    "splitRatio": (0.45, 0.68),
    "glowIntensity": (0.3, 1.6),
    "vignetteOpacity": (0.2, 0.85),
    "maxMicroFrameHoldSec": (1.2, 3.0),
    "keywordPopScale": (1.0, 1.22),
    "bgmVolumeDb": (-30.0, -15.0),
    "duckingDepthDb": (-20.0, -4.0),
    "introHookSec": (1.5, 4.0),
    "chapterBeatSec": (2.5, 8.0),
}


def _load_json(path: str, default):
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def _save_json(path: str, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def _clamp(val: float, lo: float, hi: float) -> float:
    return round(max(lo, min(hi, float(val))), 2)


def _valid_hex(val) -> bool:
    return isinstance(val, str) and bool(re.match(r"^#[0-9a-fA-F]{6}$", val.strip()))


def _propose_gemini_patch(weak_dims: list, quality_report: dict, current_rules: dict) -> dict:
    """Optional Gemini-assisted JSON config tuning strictly clamped to safe bounds."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key or not weak_dims:
        return {}
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are MojaWire's automated quality tuner. Given these weak video-quality dimensions "
            "(scores 0-100, NOT views/analytics), return ONLY a JSON object with minimal config key updates "
            "for `config/optimization_rules.json` to close the gap against the competitor reference. "
            "NEVER suggest changing Presenter2D, en-US-AndrewMultilingualNeural, or data/posted_stories.json.\n"
            f"Weak dimensions: {json.dumps(weak_dims)}\n"
            f"Quality report: {json.dumps(quality_report.get('comparison') or {})}\n"
            f"Current rules subset: {json.dumps({k: current_rules.get(k) for k in list(ENUM_BOUNDS.keys()) + list(FLOAT_BOUNDS.keys()) + ['textWordCountMax', 'cameraShakeOnImpact', 'highlightColor']})}\n"
            f"Allowed enums: {json.dumps(ENUM_BOUNDS)}\n"
            f"Allowed ranges: {json.dumps(FLOAT_BOUNDS)}\n"
            "Return JSON only."
        )
        resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        raw = (getattr(resp, "text", "") or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[A-Za-z0-9_-]*\n?", "", raw)
            raw = re.sub(r"\n?```\s*$", "", raw)
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            return {}
        clean = {}
        for k, v in obj.items():
            if k in ENUM_BOUNDS and v in ENUM_BOUNDS[k]:
                clean[k] = v
            elif k in FLOAT_BOUNDS and isinstance(v, (int, float)):
                lo, hi = FLOAT_BOUNDS[k]
                clean[k] = _clamp(v, lo, hi)
            elif k == "textWordCountMax" and isinstance(v, (int, float)):
                clean[k] = max(2, min(6, int(round(v))))
            elif k == "cameraShakeOnImpact" and isinstance(v, bool):
                clean[k] = v
            elif k == "highlightColor" and _valid_hex(v):
                clean[k] = v.strip()
        return clean
    except Exception as exc:
        print(f"[self_coder] Gemini tuning skipped: {exc}")
        return {}


def compute_targeted_patch(
    rules: dict,
    our_q: dict,
    comp_q: dict,
    target_score: float,
    min_dim_score: float,
    quality_report: dict,
) -> tuple:
    """Compute safe, deterministic pipeline rule patches for weak quality dimensions."""
    dims = ("hookClarity", "visualPacing", "captionReadability", "audioMix", "scriptTightness")
    weak_dims = [
        d for d in dims
        if float(our_q.get(d, 0)) < min_dim_score
        or (float(our_q.get("overallScore", 0)) < target_score and float(our_q.get(d, 0)) < target_score)
        or float(our_q.get(d, 0)) < float(comp_q.get(d, 0)) - 5.0
    ]

    candidate = {}
    rationale = []

    if "hookClarity" in weak_dims:
        cur_hook = float(rules.get("introHookSec", 2.2))
        candidate["introHookSec"] = _clamp(min(cur_hook, 2.0) - 0.15 if cur_hook > 1.8 else 1.8, 1.5, 4.0)
        candidate["hookIntensity"] = "ultra"
        candidate["zoomIntensity"] = "high"
        candidate["cameraShakeOnImpact"] = True
        rationale.append("hookClarity: tightened introHookSec, set hookIntensity=ultra, zoomIntensity=high, cameraShakeOnImpact=true")

    if "visualPacing" in weak_dims:
        cur_hold = float(rules.get("maxMicroFrameHoldSec", 2.1))
        next_hold = _clamp(cur_hold - 0.2 if cur_hold > 1.5 else 1.4, 1.2, 3.0)
        candidate["maxMicroFrameHoldSec"] = next_hold
        candidate["cutRhythm"] = "rapid"
        candidate["cardEntranceStyle"] = "spring_punch"
        candidate["transitionStyle"] = "whip_slide"
        candidate["chapterBeatSec"] = _clamp(min(float(rules.get("chapterBeatSec", 4.5)), 3.8), 2.5, 8.0)
        rationale.append(f"visualPacing: tightened maxMicroFrameHoldSec={next_hold}s, cutRhythm=rapid, spring_punch/whip_slide")

    if "captionReadability" in weak_dims:
        candidate["textWordCountMax"] = min(int(rules.get("textWordCountMax", 4)), 3)
        candidate["fontStyle"] = "space_grotesk" if rules.get("fontStyle") == "inter_bold" else "inter_bold"
        candidate["captionAnimation"] = "pop_bounce"
        candidate["keywordPopScale"] = _clamp(max(float(rules.get("keywordPopScale", 1.08)), 1.14), 1.0, 1.22)
        candidate["badgeStyle"] = "pill"
        if rules.get("highlightColor", "").lower() not in ("#facc15", "#ffd700"):
            candidate["highlightColor"] = "#facc15"
        rationale.append("captionReadability: capped textWordCountMax<=3, boosted keywordPopScale, high-contrast #facc15 highlight")

    if "audioMix" in weak_dims:
        candidate["bgmVolumeDb"] = _clamp(-23.0, -30.0, -15.0)
        candidate["duckingDepthDb"] = _clamp(-13.5, -20.0, -4.0)
        candidate["sfxDensity"] = "high"
        candidate["sfxPack"] = "crisp_minimal" if rules.get("sfxPack") != "crisp_minimal" else "cinematic_impact"
        rationale.append("audioMix: set bgmVolumeDb=-23.0dB, duckingDepthDb=-13.5dB, sfxDensity=high")

    if "scriptTightness" in weak_dims:
        candidate["endingStyle"] = "comment_bait_split" if rules.get("endingStyle") != "comment_bait_split" else "hybrid_loop_split"
        candidate["layoutTemplate"] = "stacked_comparison"
        rationale.append("scriptTightness: aligned endingStyle & layoutTemplate=stacked_comparison for tighter beat flow")

    gemini_patch = _propose_gemini_patch(weak_dims, quality_report, rules)
    for k, v in gemini_patch.items():
        if k not in candidate:
            candidate[k] = v
            rationale.append(f"gemini({GEMINI_MODEL}): set {k}={v}")

    edits = []
    for k, new_val in candidate.items():
        old_val = rules.get(k)
        if old_val != new_val:
            edits.append({"key": k, "before": old_val, "after": new_val})
    return edits, weak_dims, rationale


def append_step_summary(lines: list):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n")
    except Exception as exc:
        print(f"[self_coder] Could not write GITHUB_STEP_SUMMARY: {exc}")


def apply_bootcamp_step(
    quality_report_path: str,
    shorts_rules_path: str,
    pipeline_state_path: str,
    target_score: float = None,
    min_dim_score: float = None,
    dry_run: bool = False,
) -> dict:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    qr = _load_json(quality_report_path, {})
    if not qr:
        raise RuntimeError(f"Quality report missing or empty: {quality_report_path}")

    state = _load_json(
        pipeline_state_path,
        {
            "version": 1,
            "finalized": False,
            "mode": "bootcamp",
            "iteration": 0,
            "consecutivePasses": 0,
            "requiredConsecutivePasses": 1,
            "targetQualityScore": 85,
            "minDimensionScore": 75,
            "lastOverallScore": None,
            "lastCompetitorScore": None,
            "lastQualityGap": None,
            "lastRunAt": None,
            "finalizedAt": None,
            "lastEdits": [],
            "history": [],
        },
    )
    rules = _load_json(shorts_rules_path, {})
    tgt = float(target_score if target_score is not None else state.get("targetQualityScore", 85))
    min_dim = float(min_dim_score if min_dim_score is not None else state.get("minDimensionScore", 75))
    req_passes = max(1, int(state.get("requiredConsecutivePasses", 1)))

    comp = qr.get("comparison") or {}
    our_q = comp.get("ourQuality") or {}
    comp_q = comp.get("competitorQuality") or {}
    our_score = float(our_q.get("overallScore", 0.0))
    comp_score = float(comp_q.get("overallScore", 0.0))
    dims = ("hookClarity", "visualPacing", "captionReadability", "audioMix", "scriptTightness")
    min_our_dim = min((float(our_q.get(d, 0.0)) for d in dims), default=0.0)
    passed = (our_score >= tgt) and (min_our_dim >= min_dim)

    edits = []
    weak_dims = []
    rationale = []

    if passed:
        state["consecutivePasses"] = int(state.get("consecutivePasses", 0)) + 1
    else:
        state["consecutivePasses"] = 0
        edits, weak_dims, rationale = compute_targeted_patch(rules, our_q, comp_q, tgt, min_dim, qr)
        if edits and not dry_run:
            for e in edits:
                rules[e["key"]] = e["after"]
            rules.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
            rules["updatedAt"] = now_iso
            _save_json(shorts_rules_path, rules)

    state["iteration"] = int(state.get("iteration", 0)) + 1
    state["targetQualityScore"] = tgt
    state["minDimensionScore"] = min_dim
    state["lastOverallScore"] = round(our_score, 1)
    state["lastCompetitorScore"] = round(comp_score, 1)
    state["lastQualityGap"] = round(our_score - comp_score, 1)
    state["lastRunAt"] = now_iso
    state["lastEdits"] = edits

    just_finalized = False
    if passed and state["consecutivePasses"] >= req_passes:
        state["finalized"] = True
        state["mode"] = "daily"
        state["finalizedAt"] = state.get("finalizedAt") or now_iso
        just_finalized = True
    elif not state.get("finalized"):
        state["mode"] = "bootcamp"

    hist = list(state.get("history") or [])
    hist.append(
        {
            "iteration": state["iteration"],
            "timestamp": now_iso,
            "ourScore": state["lastOverallScore"],
            "competitorScore": state["lastCompetitorScore"],
            "passed": passed,
            "finalized": bool(state.get("finalized")),
            "editCount": len(edits),
            "weakDimensions": weak_dims,
        }
    )
    state["history"] = hist[-25:]

    if not dry_run:
        _save_json(pipeline_state_path, state)

    summary_lines = [
        "### Self-Coder Bootcamp Action",
        f"- Iteration: `#{state['iteration']}` | Our score: `{our_score:.1f}` vs Target: `{tgt:.1f}` (min dim `{min_our_dim:.1f}` vs floor `{min_dim:.1f}`)",
        f"- Status: **{'FINALIZED -> switching to daily mode' if just_finalized else ('PASSED' if passed else 'NEEDS IMPROVEMENT — continuing 30m bootcamp')}**",
        f"- `data/pipeline_state.json`: `finalized={str(bool(state.get('finalized'))).lower()}`, `mode={state.get('mode')}`",
    ]
    if edits:
        summary_lines.append("- Pipeline config edits applied to `config/optimization_rules.json`:")
        for e in edits:
            summary_lines.append(f"  - `{e['key']}`: `{e['before']}` -> `{e['after']}`")
    elif passed:
        summary_lines.append("- No edits needed — quality bar met on all dimensions.")
    else:
        summary_lines.append("- Config rules already at tuned bounds for the flagged dimensions; manual/template-evolver code change recommended.")
    if rationale:
        summary_lines.append("- Notes: " + "; ".join(rationale))
    append_step_summary(summary_lines)

    return {
        "iteration": state["iteration"],
        "passed": passed,
        "finalized": bool(state.get("finalized")),
        "mode": state["mode"],
        "ourScore": state["lastOverallScore"],
        "competitorScore": state["lastCompetitorScore"],
        "edits": edits,
        "weakDimensions": weak_dims,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootcamp self-coder/config patcher based on video quality comparison.")
    parser.add_argument("--quality-report", default="state/quality_comparison.json")
    parser.add_argument("--shorts-rules", default="config/optimization_rules.json")
    parser.add_argument("--pipeline-state", default="data/pipeline_state.json")
    parser.add_argument("--target-score", type=float, default=None)
    parser.add_argument("--min-dimension-score", type=float, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    res = apply_bootcamp_step(
        quality_report_path=args.quality_report,
        shorts_rules_path=args.shorts_rules,
        pipeline_state_path=args.pipeline_state,
        target_score=args.target_score,
        min_dim_score=args.min_dimension_score,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
