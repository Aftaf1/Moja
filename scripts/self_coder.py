#!/usr/bin/env python3
"""Safe Bootcamp Self-Coder / Best-Config Selector for MojaWire.

Two modes:
  1. Default (bootcamp step): Reads `state/quality_comparison.json`, compares our
     rendered video's quality score against `best_score` and the final target bar:
       - Whenever `our_score > best_score`, snapshots winning parameters into
         `best_config` / `best_score` inside `data/pipeline_state.json`.
       - If not yet at target (`finalized: false`), patches weak quality dimensions
         in `config/optimization_rules.json` (never touching `best_config` so daily
         uploads always keep the highest-scoring version even during experiments!).
       - When both `targetQualityScore` and `minDimensionScore` are met, flips
         `"finalized": true` / `"mode": "daily"`.
       - Logs run type, `best_score`, Drive reference sync count, failed render
         artifact name, and exact `before -> after` edits to `$GITHUB_STEP_SUMMARY`.
  2. `--resolve-best` (daily publish): Merges `data/pipeline_state.json["best_config"]`
     onto `config/optimization_rules.json` into `--output` so `daily_run.yml` ALWAYS
     publishes using the highest-scoring config saved so far — even when
     `"finalized": false`.

Hard safety guarantees:
  - NEVER modifies `Presenter2D` (`remotion/src/components/Presenter.tsx`).
  - NEVER modifies `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`).
  - NEVER modifies `data/posted_stories.json`.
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

EXTRA_TUNABLE_KEYS = (
    "dominantBg",
    "accentPrimary",
    "accentSecondary",
    "highlightColor",
    "textWordCountMax",
    "cameraShakeOnImpact",
    "svgStrokeDraw",
    "particleBurstOnTransition",
    "preferredBackgroundPool",
)

WINNING_CONFIG_KEYS = tuple(list(ENUM_BOUNDS.keys()) + list(FLOAT_BOUNDS.keys()) + list(EXTRA_TUNABLE_KEYS))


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


def extract_winning_config(rules: dict) -> dict:
    """Snapshot all agent-controlled editing parameters (never locked items)."""
    return {k: rules[k] for k in WINNING_CONFIG_KEYS if k in rules}


def resolve_best_rules(
    shorts_rules_path: str,
    pipeline_state_path: str,
    output_path: str,
) -> dict:
    """Merge saved best_config onto current optimization_rules.json for daily publishing."""
    base = _load_json(shorts_rules_path, {})
    state = _load_json(pipeline_state_path, {})
    best_cfg = state.get("best_config") if isinstance(state.get("best_config"), dict) else {}
    best_score = state.get("best_score")

    merged = dict(base)
    if best_cfg:
        for k, v in best_cfg.items():
            if k in WINNING_CONFIG_KEYS:
                merged[k] = v
    merged.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
    _save_json(output_path, merged)
    info = {
        "output": output_path,
        "usedBestConfig": bool(best_cfg),
        "appliedKeys": len(best_cfg),
        "best_score": best_score,
        "finalized": bool(state.get("finalized", False)),
    }
    print(f"[resolve_best] {json.dumps(info)}")
    return info


def _propose_gemini_patch(weak_dims: list, quality_report: dict, current_rules: dict) -> dict:
    """Optional Gemini-assisted JSON config tuning strictly clamped to safe bounds."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key or not weak_dims:
        return {}
    try:
        from google import genai

        import sys as _sys
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from identity_guard import CREATIVE_FREEDOM_SCOPE, FORBIDDEN_MUTATION_KEYS, LOCKED_IDENTITY_RULE

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are MojaWire's automated quality tuner. Given these weak video-quality dimensions "
            "(scores 0-100, NOT views/analytics), return ONLY a JSON object with config key updates "
            "for `config/optimization_rules.json` to close the gap against reference videos and live viral benchmarks.\n"
            f"{LOCKED_IDENTITY_RULE}\n"
            f"Full creative freedom keys: {json.dumps(list(CREATIVE_FREEDOM_SCOPE))}\n"
            f"Weak dimensions: {json.dumps(weak_dims)}\n"
            f"Quality report: {json.dumps(quality_report.get('comparison') or {})}\n"
            f"Current rules subset: {json.dumps(extract_winning_config(current_rules))}\n"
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
            if k in FORBIDDEN_MUTATION_KEYS:
                continue
            if k in ENUM_BOUNDS and v in ENUM_BOUNDS[k]:
                clean[k] = v
            elif k in FLOAT_BOUNDS and isinstance(v, (int, float)):
                lo, hi = FLOAT_BOUNDS[k]
                clean[k] = _clamp(v, lo, hi)
            elif k == "textWordCountMax" and isinstance(v, (int, float)):
                clean[k] = max(2, min(6, int(round(v))))
            elif k in ("cameraShakeOnImpact", "svgStrokeDraw", "particleBurstOnTransition") and isinstance(v, bool):
                clean[k] = v
            elif k in ("highlightColor", "dominantBg", "accentPrimary", "accentSecondary") and _valid_hex(v):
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


def write_github_outputs(kv: dict):
    out_path = os.environ.get("GITHUB_OUTPUT")
    if not out_path:
        return
    try:
        with open(out_path, "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")
    except Exception as exc:
        print(f"[self_coder] Could not write GITHUB_OUTPUT: {exc}")


LOCKED_TARGET_SCORE = 90.0
LOCKED_MIN_DIM_SCORE = 82.0
LOCKED_MIN_DRIVE_SCORE = 88.0
LOCKED_MIN_VIRAL_SCORE = 88.0
LOCKED_MIN_JOURNALISM_SCORE = 9.2


def apply_bootcamp_step(
    quality_report_path: str,
    shorts_rules_path: str,
    pipeline_state_path: str,
    target_score: float = None,
    min_dim_score: float = None,
    drive_sync_status_path: str = "",
    artifact_name: str = "",
    editor_report_path: str = "",
    min_journalism_score: float = LOCKED_MIN_JOURNALISM_SCORE,
    min_drive_score: float = LOCKED_MIN_DRIVE_SCORE,
    min_viral_score: float = LOCKED_MIN_VIRAL_SCORE,
    require_dual_benchmarks: bool = True,
    dry_run: bool = False,
) -> dict:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    qr = _load_json(quality_report_path, {})
    if not qr:
        raise RuntimeError(f"Quality report missing or empty: {quality_report_path}")

    state = _load_json(
        pipeline_state_path,
        {
            "version": 2,
            "finalized": False,
            "mode": "bootcamp",
            "iteration": 0,
            "consecutivePasses": 0,
            "requiredConsecutivePasses": 1,
            "targetQualityScore": LOCKED_TARGET_SCORE,
            "minDimensionScore": LOCKED_MIN_DIM_SCORE,
            "minDriveScore": LOCKED_MIN_DRIVE_SCORE,
            "minViralScore": LOCKED_MIN_VIRAL_SCORE,
            "minJournalismScore": LOCKED_MIN_JOURNALISM_SCORE,
            "best_score": None,
            "best_score_at": None,
            "best_iteration": None,
            "best_config": {},
            "drive_refs_synced": 0,
            "last_run_type": None,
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
    drive_status = _load_json(drive_sync_status_path, {}) if drive_sync_status_path else {}

    # Respect finalized=true: never overwrite optimization_rules.json or regress passing state.
    if state.get("finalized") is True:
        write_github_outputs(
            {
                "passed": "true",
                "finalized": "true",
                "skipped_finalized": "true",
                "best_score": state.get("best_score", ""),
                "new_best": "false",
            }
        )
        append_step_summary(
            [
                "### Self-Coder Local Bootcamp Summary",
                "- **Status:** **FINALIZED (`finalized=true`)** — preserved winning `config/optimization_rules.json` and `best_config` without overwriting or regressing.",
                f"- **Best Score Preserved:** `{state.get('best_score')}` (iteration `#{state.get('best_iteration')}`)",
            ]
        )
        return {
            "iteration": int(state.get("iteration", 0)),
            "passed": True,
            "finalized": True,
            "skippedBecauseFinalized": True,
            "mode": state.get("mode", "daily"),
            "ourScore": state.get("lastOverallScore"),
            "best_score": state.get("best_score"),
            "newBest": False,
            "edits": [],
            "weakDimensions": [],
        }

    # Never allow callers or stale state files to lower locked quality floors.
    tgt = max(LOCKED_TARGET_SCORE, float(target_score if target_score is not None else state.get("targetQualityScore", LOCKED_TARGET_SCORE)))
    min_dim = max(LOCKED_MIN_DIM_SCORE, float(min_dim_score if min_dim_score is not None else state.get("minDimensionScore", LOCKED_MIN_DIM_SCORE)))
    min_drive = max(LOCKED_MIN_DRIVE_SCORE, float(min_drive_score if min_drive_score is not None else state.get("minDriveScore", LOCKED_MIN_DRIVE_SCORE)))
    min_viral = max(LOCKED_MIN_VIRAL_SCORE, float(min_viral_score if min_viral_score is not None else state.get("minViralScore", LOCKED_MIN_VIRAL_SCORE)))
    min_j = max(LOCKED_MIN_JOURNALISM_SCORE, float(min_journalism_score))
    req_passes = max(1, int(state.get("requiredConsecutivePasses", 1)))

    comp = qr.get("comparison") or {}
    our_q = comp.get("ourQuality") or {}
    comp_q = comp.get("competitorQuality") or {}
    our_score = round(float(our_q.get("overallScore", 0.0)), 1)
    comp_score = round(float(comp_q.get("overallScore", 0.0)), 1)
    dims = ("hookClarity", "visualPacing", "captionReadability", "audioMix", "scriptTightness")
    min_our_dim = min((float(our_q.get(d, 0.0)) for d in dims), default=0.0)

    # Independent Drive Reference and Live Viral/Competitor benchmark gates
    dual_bms = qr.get("dualBenchmarks") or ((qr.get("ourDetails") or {}).get("dualBenchmarks")) or {}
    drive_bm_score = (dual_bms.get("driveReference") or {}).get("score")
    viral_bm_score = (dual_bms.get("liveViralCompetitor") or {}).get("score")
    enforce_dual = bool(dual_bms) or bool(require_dual_benchmarks)
    if enforce_dual:
        drive_passed = isinstance(drive_bm_score, (int, float)) and float(drive_bm_score) >= min_drive
        viral_passed = isinstance(viral_bm_score, (int, float)) and float(viral_bm_score) >= min_viral
    else:
        drive_passed = True
        viral_passed = True

    visual_passed = (our_score >= tgt) and (min_our_dim >= min_dim) and drive_passed and viral_passed

    # Journalism gate (enforced whenever --editor-report is provided)
    journalism_score = None
    journalism_status = "not_checked"
    journalism_passed = True
    editor_hard_fails = []
    if editor_report_path:
        er = _load_json(editor_report_path, {})
        if not er:
            journalism_passed = False
            journalism_status = "missing_report"
        else:
            journalism_score = round(float(er.get("overallScore", 0.0)), 2)
            editor_hard_fails = list(er.get("hardFails") or [])
            journalism_passed = (
                (er.get("journalismPassed") is True)
                and (journalism_score >= min_j)
                and (len(editor_hard_fails) == 0)
            )
            journalism_status = "passed" if journalism_passed else "failed"

    # Locked Identity Anchors check (Presenter2D & OriginalTTSVoice)
    id_check = {"passed": True, "violations": []}
    try:
        import sys as _sys
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from identity_guard import CREATIVE_FREEDOM_SCOPE, check_identity_locks

        vc_det = qr.get("ourDetails") or {}
        id_check = check_identity_locks(
            editing_rules=rules,
            vision_flags={
                "characterAltered": bool(vc_det.get("characterAltered")),
                "characterObscured": bool(vc_det.get("characterObscured")),
                "characterCropped": bool(vc_det.get("characterCropped")),
                "voiceAltered": bool(vc_det.get("voiceAltered")),
            },
        )
    except Exception:
        CREATIVE_FREEDOM_SCOPE = ()

    passed = visual_passed and journalism_passed and bool(id_check["passed"])

    state["iteration"] = int(state.get("iteration", 0)) + 1
    state["version"] = 2
    state["last_run_type"] = "local_bootcamp"

    # Snapshot winning config whenever this render strictly beats previous best_score!
    prev_best = state.get("best_score")
    new_best = (prev_best is None) or (our_score > float(prev_best))
    if new_best and id_check["passed"]:
        state["best_score"] = our_score
        state["best_score_at"] = now_iso
        state["best_iteration"] = state["iteration"]
        state["best_config"] = extract_winning_config(rules)

    edits = []
    weak_dims = []
    rationale = []

    if not id_check["passed"]:
        rationale.append(f"IDENTITY LOCK VIOLATION blocked gate: {'; '.join(id_check['violations'])}")

    if passed:
        state["consecutivePasses"] = int(state.get("consecutivePasses", 0)) + 1
    else:
        state["consecutivePasses"] = 0
        if not visual_passed:
            edits, weak_dims, rationale = compute_targeted_patch(rules, our_q, comp_q, tgt, min_dim, qr)
            if edits and not dry_run:
                for e in edits:
                    rules[e["key"]] = e["after"]
                constraints = rules.setdefault("constraints", {})
                constraints["lockedComponents"] = LOCKED_COMPONENTS
                if CREATIVE_FREEDOM_SCOPE:
                    constraints["creativeFreedomScope"] = list(CREATIVE_FREEDOM_SCOPE)
                rules["updatedAt"] = now_iso
                _save_json(shorts_rules_path, rules)
            if not drive_passed:
                rationale.append(f"Drive Reference benchmark below floor (score={drive_bm_score}, min={min_drive:.1f})")
            if not viral_passed:
                rationale.append(f"Live Viral/Competitor benchmark below floor (score={viral_bm_score}, min={min_viral:.1f})")
        if not journalism_passed:
            rationale.append(
                f"editor_chief blocked finalization (status={journalism_status}, score={journalism_score}/10, min={min_j}, hardFails={len(editor_hard_fails)})"
            )

    state["targetQualityScore"] = tgt
    state["minDimensionScore"] = min_dim
    state["minDriveScore"] = min_drive
    state["minViralScore"] = min_viral
    state["minJournalismScore"] = min_j
    state["lastOverallScore"] = our_score
    state["lastCompetitorScore"] = comp_score
    state["lastQualityGap"] = round(our_score - comp_score, 1)
    state["lastDriveBenchmarkScore"] = drive_bm_score
    state["lastViralBenchmarkScore"] = viral_bm_score
    state["lastJournalismScore"] = journalism_score
    state["lastJournalismPassed"] = journalism_passed if editor_report_path else None
    state["lastRunAt"] = now_iso
    state["lastEdits"] = edits
    if drive_status:
        state["drive_refs_synced"] = int(drive_status.get("totalLocalCount") or 0)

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
            "runType": "local_bootcamp",
            "ourScore": our_score,
            "bestScore": state["best_score"],
            "newBest": new_best,
            "competitorScore": comp_score,
            "driveBenchmarkScore": drive_bm_score,
            "viralBenchmarkScore": viral_bm_score,
            "visualPassed": visual_passed,
            "journalismScore": journalism_score,
            "journalismPassed": journalism_passed if editor_report_path else None,
            "passed": passed,
            "finalized": bool(state.get("finalized")),
            "editCount": len(edits),
            "weakDimensions": weak_dims,
        }
    )
    state["history"] = hist[-25:]

    if not dry_run:
        _save_json(pipeline_state_path, state)

    write_github_outputs(
        {
            "passed": str(passed).lower(),
            "visual_passed": str(visual_passed).lower(),
            "drive_passed": str(drive_passed).lower(),
            "viral_passed": str(viral_passed).lower(),
            "journalism_passed": str(journalism_passed).lower(),
            "journalism_score": "" if journalism_score is None else journalism_score,
            "finalized": str(bool(state.get("finalized"))).lower(),
            "best_score": state["best_score"],
            "new_best": str(new_best).lower(),
        }
    )

    drive_line = "not checked"
    if drive_status:
        drive_line = (
            f"status=`{drive_status.get('status')}` | newly synced=`{drive_status.get('syncedCount', 0)}` "
            f"| total local=`{drive_status.get('totalLocalCount', 0)}`"
        )
    art_line = (
        f"`{artifact_name}` (`retention-days: 3`, no YouTube upload)"
        if (not passed and artifact_name)
        else ("none (passed target bar)" if passed else "none")
    )
    journalism_line = (
        f"`{journalism_status}` (`{journalism_score}/10`, min `{min_j}/10`, hardFails=`{len(editor_hard_fails)}`)"
        if editor_report_path
        else "`not_checked`"
    )

    summary_lines = [
        "### Self-Coder Local Bootcamp Summary",
        f"- **Run Type:** `local bootcamp` (no YouTube upload / no `posted_stories.json` update)",
        f"- **Iteration:** `#{state['iteration']}` | **This Run:** `{our_score:.1f}` | **Best Score:** `{state['best_score']}`{' *(NEW BEST saved to `best_config`)*' if new_best else ''}",
        f"- **Visual Gate:** `{'PASS' if visual_passed else 'FAIL'}` (overall `>= {tgt:.1f}` & min dim `>= {min_dim:.1f}` [this run `{min_our_dim:.1f}`] & drive `>= {min_drive:.1f}` [`{drive_bm_score}`] & viral `>= {min_viral:.1f}` [`{viral_bm_score}`])",
        f"- **Journalism Gate (`editor_chief.py`):** {journalism_line}",
        f"- **Drive References:** {drive_line}",
        f"- **Failed Render Artifact:** {art_line}",
        f"- **Status:** **{'FINALIZED -> switching to daily-only mode' if just_finalized else ('PASSED' if passed else 'BELOW TARGET — continuing 30m bootcamp')}** (`finalized={str(bool(state.get('finalized'))).lower()}`)",
    ]
    if edits:
        summary_lines.append("- **Pipeline Config Edits Applied (`config/optimization_rules.json`):**")
        for e in edits:
            summary_lines.append(f"  - `{e['key']}`: `{e['before']}` -> `{e['after']}`")
    elif passed:
        summary_lines.append("- No further edits needed — visual, dual-benchmark, and journalism bars met.")
    elif not journalism_passed and visual_passed:
        summary_lines.append(f"- Visual quality passed, but `finalized` stayed `false` because `editor_chief.py` did not clear `>= {min_j:.1f}/10`.")
    else:
        summary_lines.append("- Config rules already at tuned bounds for flagged dimensions; `best_config` preserved for daily publishing.")
    if rationale:
        summary_lines.append("- **Notes:** " + "; ".join(rationale))
    append_step_summary(summary_lines)

    return {
        "iteration": state["iteration"],
        "passed": passed,
        "visualPassed": visual_passed,
        "driveBenchmarkPassed": drive_passed,
        "viralBenchmarkPassed": viral_passed,
        "driveBenchmarkScore": drive_bm_score,
        "viralBenchmarkScore": viral_bm_score,
        "journalismPassed": journalism_passed,
        "journalismScore": journalism_score,
        "finalized": bool(state.get("finalized")),
        "mode": state["mode"],
        "ourScore": our_score,
        "best_score": state["best_score"],
        "newBest": new_best,
        "competitorScore": comp_score,
        "edits": edits,
        "weakDimensions": weak_dims,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootcamp self-coder & best-config resolver for daily publishing.")
    parser.add_argument("--resolve-best", action="store_true", help="Merge pipeline_state.json best_config onto optimization_rules.json.")
    parser.add_argument("--output", default="/tmp/best_daily_rules.json", help="Output path for --resolve-best.")
    parser.add_argument("--quality-report", default="state/quality_comparison.json")
    parser.add_argument("--editor-report", default="", help="Path to state/editor_chief_report.json to gate finalized=true on journalismPassed.")
    parser.add_argument("--shorts-rules", default="config/optimization_rules.json")
    parser.add_argument("--pipeline-state", default="data/pipeline_state.json")
    parser.add_argument("--drive-sync-status", default="")
    parser.add_argument("--artifact-name", default="")
    parser.add_argument("--target-score", type=float, default=None)
    parser.add_argument("--min-dimension-score", type=float, default=None)
    parser.add_argument("--min-drive-score", type=float, default=None)
    parser.add_argument("--min-viral-score", type=float, default=None)
    parser.add_argument("--min-journalism-score", type=float, default=LOCKED_MIN_JOURNALISM_SCORE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.resolve_best:
        resolve_best_rules(args.shorts_rules, args.pipeline_state, args.output)
        return 0

    res = apply_bootcamp_step(
        quality_report_path=args.quality_report,
        shorts_rules_path=args.shorts_rules,
        pipeline_state_path=args.pipeline_state,
        target_score=args.target_score,
        min_dim_score=args.min_dimension_score,
        drive_sync_status_path=args.drive_sync_status,
        artifact_name=args.artifact_name,
        editor_report_path=args.editor_report,
        min_journalism_score=args.min_journalism_score,
        min_drive_score=args.min_drive_score,
        min_viral_score=args.min_viral_score,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
