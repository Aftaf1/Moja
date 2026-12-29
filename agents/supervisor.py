#!/usr/bin/env python3
"""Meta-Supervisor / Founder Agent (`agents/supervisor.py`).

Runs at the end of each pipeline execution to review ALL agent reports like a human
founder:
  - Reads `viral_scout`, `fetcher`, `scriptwriter`, `editor_chief`, `renderer`,
    `vision_critic`, `retention_agent`, recent run history, and `data/pipeline_state.json`.
  - Diagnoses why a run stalled, scored low, or picked weak stories.
  - Safely tunes allowlisted config/playbook JSON files (`data/editorial_playbook.json`,
    `config/optimization_rules.json`) when it spots a recurring flaw.
  - Logs EVERY decision (with `backupBefore` snapshot & validation result) to
    `data/supervisor_decisions.json`.
  - Runs `py_compile` + unit tests before keeping any change; auto-reverts immediately
    on validation failure OR on score regression in the next run.
  - NEVER touches secrets, `.github/workflows/`, `Presenter.tsx`, `generate_audio.py`,
    `generate_longform_audio.py`, `data/posted_stories.json`, or safety guards
    (`ref_videos_synthesized >= 1`, `minJournalismScore >= 9.2`, `lockedComponents`).
  - Prepends a crisp 5-line **Executive Summary** at the very TOP of `$GITHUB_STEP_SUMMARY`.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DEFAULT_DECISIONS_PATH = "data/supervisor_decisions.json"
DEFAULT_PIPELINE_STATE_PATH = "data/pipeline_state.json"
DEFAULT_PLAYBOOK_PATH = "data/editorial_playbook.json"
DEFAULT_OPT_RULES_PATH = "config/optimization_rules.json"

STRONGEST_GEMINI_MODELS = (
    "gemini-2.5-pro",
    "gemini-3.5-pro",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
)

ALLOWED_TUNABLE_FILES = {
    "data/editorial_playbook.json",
    "config/optimization_rules.json",
}

FORBIDDEN_PATH_TOKENS = (
    ".github/workflows",
    ".env",
    "secret",
    "token",
    "credential",
    "presenter.tsx",
    "generate_audio.py",
    "generate_longform_audio.py",
    "posted_stories.json",
    "posted_history.json",
    "pipeline_state.json",
)

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]
MIN_JOURNALISM_FLOOR = 9.2
MIN_REF_VIDEOS_SYNTHESIZED = 1
MIN_REPEAT_FOR_TUNING = 2
MIN_RUNS_BETWEEN_EDITS = 3


def runs_since_last_applied_edit(decisions: list) -> int | None:
    """Return runs elapsed since the most recent edit that actually modified a file (1 = previous run)."""
    for offset, entry in enumerate(reversed(decisions or []), start=1):
        if isinstance(entry, dict) and (
            entry.get("status") in ("applied", "kept_verified", "reverted_regression")
            or bool(entry.get("appliedPatch"))
        ):
            return offset
    return None

SAFE_OPT_ENUMS = {
    "layoutTemplate": ("stacked_comparison", "orbiting_icons_hero", "bento_stat_grid", "timeline_cards", "terminal_code_focus"),
    "cutRhythm": ("steady", "punchy", "rapid", "accelerating"),
    "cardEntranceStyle": ("spring_punch", "slide_whip", "scale_snap", "blur_glide"),
    "transitionStyle": ("whip_slide", "scale_through", "blur_swap", "flash_cut"),
    "zoomIntensity": ("subtle", "medium", "high"),
    "captionAnimation": ("selection_snap", "pop_bounce", "slide_rise", "pulse_glow"),
    "sfxDensity": ("low", "medium", "high"),
    "hookIntensity": ("normal", "high", "ultra"),
    "endingStyle": ("comment_bait_split", "seamless_loop", "hybrid_loop_split"),
}
SAFE_OPT_RANGES = {
    "introHookSec": (1.5, 4.0),
    "maxMicroFrameHoldSec": (1.2, 3.0),
    "chapterBeatSec": (2.5, 8.0),
    "bgmVolumeDb": (-30.0, -15.0),
    "duckingDepthDb": (-20.0, -4.0),
    "keywordPopScale": (1.0, 1.22),
}


def _load_json(path: str, default):
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _save_json(path: str, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")


def _norm_rel(path: str) -> str:
    return path.replace("\\", "/").lstrip("./").strip()


def is_path_allowed(target_path: str) -> tuple:
    rel = _norm_rel(target_path)
    low = rel.lower()
    for tok in FORBIDDEN_PATH_TOKENS:
        if tok in low:
            return False, f"Forbidden protected path token '{tok}' in '{rel}'."
    if rel not in ALLOWED_TUNABLE_FILES:
        return False, f"Path '{rel}' is outside supervisor allowlist {sorted(ALLOWED_TUNABLE_FILES)}."
    return True, "ok"


def _sanitize_patch(rel_path: str, patch: dict) -> tuple:
    """Validate and clamp a proposed JSON patch, rejecting safety-guard violations."""
    if not isinstance(patch, dict) or not patch:
        return {}, ["Empty patch."]
    clean = {}
    rejected = []

    if rel_path == "data/editorial_playbook.json":
        for k, v in patch.items():
            if k == "minJournalismScore":
                if isinstance(v, (int, float)) and float(v) < MIN_JOURNALISM_FLOOR:
                    rejected.append(f"Blocked lowering minJournalismScore below {MIN_JOURNALISM_FLOOR}.")
                elif isinstance(v, (int, float)):
                    clean[k] = round(min(10.0, float(v)), 1)
            elif k == "requireVisualCriticPass":
                if v is not True:
                    rejected.append("Blocked disabling requireVisualCriticPass safety guard.")
                else:
                    clean[k] = True
            elif k == "appendLesson" and isinstance(v, str) and v.strip():
                clean[k] = v.strip()[:240]
            elif k == "ref_videos_synthesized":
                if not isinstance(v, (int, float)) or int(v) < MIN_REF_VIDEOS_SYNTHESIZED:
                    rejected.append(f"Blocked setting ref_videos_synthesized < {MIN_REF_VIDEOS_SYNTHESIZED}.")
            else:
                rejected.append(f"Ignored unsupported playbook key '{k}'.")

    elif rel_path == "config/optimization_rules.json":
        for k, v in patch.items():
            if k in ("constraints", "lockedComponents", "best_score", "best_config", "ref_videos_synthesized"):
                rejected.append(f"Blocked modifying protected key '{k}'.")
            elif k in SAFE_OPT_ENUMS:
                if v in SAFE_OPT_ENUMS[k]:
                    clean[k] = v
                else:
                    rejected.append(f"Invalid enum {k}={v!r}.")
            elif k in SAFE_OPT_RANGES and isinstance(v, (int, float)):
                lo, hi = SAFE_OPT_RANGES[k]
                clean[k] = round(max(lo, min(hi, float(v))), 2)
            elif k == "textWordCountMax" and isinstance(v, (int, float)):
                clean[k] = max(2, min(4, int(round(v))))
            elif k == "cameraShakeOnImpact" and isinstance(v, bool):
                clean[k] = v
            else:
                rejected.append(f"Ignored unsupported optimization key '{k}'.")

    return clean, rejected


def _call_strongest_gemini(prompt: str) -> tuple:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key:
        return {}, "", "no_api_key"
    try:
        from google import genai
    except ImportError as exc:
        return {}, "", f"import_error:{exc}"

    override = (os.environ.get("SUPERVISOR_MODEL") or "").strip()
    candidates = ([override] if override else []) + [m for m in STRONGEST_GEMINI_MODELS if m != override]
    client = genai.Client(api_key=api_key)
    last_err = ""
    for model_name in candidates:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt)
            raw = (getattr(resp, "text", "") or "").strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```[A-Za-z0-9_-]*\n?", "", raw)
                raw = re.sub(r"\n?```\s*$", "", raw)
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj, model_name, ""
        except Exception as exc:
            last_err = f"{model_name}:{type(exc).__name__}:{exc}"
            continue
    return {}, "", last_err[:300]


def collect_agent_reports(paths: dict) -> dict:
    """Gather all agent reports into a single founder-review snapshot."""
    refs = _load_json(paths.get("viral_scout", "data/competitor_refs.json"), {})
    news = _load_json(paths.get("fetcher", "news_data.json"), {})
    sb = _load_json(paths.get("scriptwriter", "storyboard.json"), {})
    ec = _load_json(paths.get("editor_chief", "state/editor_chief_report.json"), {})
    vc = _load_json(paths.get("vision_critic", "state/quality_comparison.json"), {})
    ret = _load_json(paths.get("retention", "state/retention_report.json"), {})
    rr = _load_json(paths.get("renderer", "state/render_report.json"), {})
    ps = _load_json(paths.get("pipeline_state", DEFAULT_PIPELINE_STATE_PATH), {})
    ds = _load_json(paths.get("decisions", DEFAULT_DECISIONS_PATH), {"version": 1, "decisions": []})
    drive = _load_json(paths.get("drive_sync", "state/drive_sync_status.json"), {})

    lead = (news or {}).get("lead") or (sb or {}).get("lead") or {}
    return {
        "viral_scout": {
            "shortsRefs": len((refs or {}).get("shorts") or []),
            "longformRefs": len((refs or {}).get("longform") or []),
            "fetchedAt": (refs or {}).get("fetchedAt", ""),
        },
        "fetcher": {
            "headline": lead.get("headline", ""),
            "summaryChars": len(str(lead.get("summary") or "")),
            "sourceDomain": lead.get("sourceDomain", ""),
            "driveRefsTotal": int((drive or {}).get("totalLocalCount") or (ps or {}).get("drive_refs_synced") or 0),
        },
        "scriptwriter": {
            "hook": ((sb.get("beats") or [{}])[0] or {}).get("narration", ""),
            "hookScore": (sb.get("hookScore") or {}).get("verdict"),
            "wordCount": len(str(sb.get("fullScript") or "").split()),
            "hasGroundingRule": bool(sb.get("groundingRule")),
        },
        "editor_chief": ec,
        "renderer": rr or {
            "videoPresent": bool((vc.get("ourDetails") or {}).get("audioProbe", {}).get("videoPresent")),
            "hasAudio": bool((vc.get("ourDetails") or {}).get("audioProbe", {}).get("hasAudio")),
        },
        "vision_critic": vc,
        "retention": {"status": ret.get("status", "unknown")},
        "pipeline_state": ps,
        "recentDecisions": (ds.get("decisions") or [])[-5:],
    }


def _compute_composite_score(reports: dict) -> float:
    """Combine journalism (0-10 scaled to 0-100) and visual quality (0-100) cleanly."""
    ec = reports.get("editor_chief") or {}
    vc = (reports.get("vision_critic") or {}).get("comparison") or {}
    ec_s = ec.get("overallScore")
    vc_s = (vc.get("ourQuality") or {}).get("overallScore")
    if ec_s is not None and vc_s is not None:
        return round(0.55 * (float(ec_s) * 10.0) + 0.45 * float(vc_s), 1)
    if ec_s is not None:
        return round(float(ec_s) * 10.0, 1)
    if vc_s is not None:
        return round(float(vc_s), 1)
    ps_s = (reports.get("pipeline_state") or {}).get("lastOverallScore")
    return round(float(ps_s), 1) if ps_s is not None else 0.0


def _diagnose_deterministic(reports: dict) -> dict:
    ec = reports.get("editor_chief") or {}
    vc = (reports.get("vision_critic") or {}).get("comparison") or {}
    ft = reports.get("fetcher") or {}
    sw = reports.get("scriptwriter") or {}
    vs = reports.get("viral_scout") or {}

    if ec and not ec.get("journalismPassed", True):
        hard = "; ".join((ec.get("hardFails") or ec.get("issues") or [])[:2])
        target_agent = "fetcher" if any("context_depth" in str(h) for h in (ec.get("hardFails") or [])) else "editor_chief/scriptwriter"
        lesson = (ec.get("issues") or ["Reject hollow scripts missing article context or clean metadata."])[0]
        return {
            "weakestAgent": target_agent,
            "diagnosis": f"editor_chief blocked script ({ec.get('overallScore')}/10): {hard or 'below 9.2 bar'}",
            "proposedFile": "data/editorial_playbook.json",
            "proposedPatch": {"appendLesson": lesson},
        }

    if vc and not vc.get("passedTarget", True):
        weak_dims = vc.get("weakDimensions") or []
        patch = {}
        if "hookClarity" in weak_dims:
            patch["introHookSec"] = 1.9
            patch["hookIntensity"] = "ultra"
        if "visualPacing" in weak_dims:
            patch["maxMicroFrameHoldSec"] = 1.8
            patch["cutRhythm"] = "rapid"
        if "captionReadability" in weak_dims:
            patch["textWordCountMax"] = 3
        if "audioMix" in weak_dims:
            patch["bgmVolumeDb"] = -23.0
            patch["duckingDepthDb"] = -13.5
        return {
            "weakestAgent": "vision_critic/renderer",
            "diagnosis": f"Visual quality below bar ({(vc.get('ourQuality') or {}).get('overallScore')}/{vc.get('targetScore', 90)}); weak={weak_dims}",
            "proposedFile": "config/optimization_rules.json" if patch else "",
            "proposedPatch": patch,
        }

    if ft.get("headline") and int(ft.get("summaryChars") or 0) < 80:
        return {
            "weakestAgent": "fetcher",
            "diagnosis": f"Thin article summary ({ft.get('summaryChars')} chars) for '{ft.get('headline')[:50]}'.",
            "proposedFile": "data/editorial_playbook.json",
            "proposedPatch": {"appendLesson": "Enrich sparse RSS/HN summaries with article body or top comment excerpts before scripting."},
        }

    if int(vs.get("shortsRefs") or 0) == 0:
        return {
            "weakestAgent": "viral_scout",
            "diagnosis": "Competitor Shorts reference cache is empty.",
            "proposedFile": "",
            "proposedPatch": {},
        }

    if sw.get("hookScore") is not None and float(sw["hookScore"]) < 48:
        return {
            "weakestAgent": "scriptwriter",
            "diagnosis": f"Opening hook scored {sw['hookScore']} (<48).",
            "proposedFile": "config/optimization_rules.json",
            "proposedPatch": {"hookIntensity": "ultra", "introHookSec": 1.9},
        }

    return {
        "weakestAgent": "none",
        "diagnosis": "All reporting agents cleared current quality and journalism checks.",
        "proposedFile": "",
        "proposedPatch": {},
    }


def _apply_json_patch(file_path: str, rel_path: str, clean_patch: dict) -> tuple:
    """Apply validated JSON patch and return (backup_before_dict, changed_bool)."""
    data = _load_json(file_path, {})
    backup = json.loads(json.dumps(data))
    changed = False
    rel = _norm_rel(rel_path)

    if rel == "data/editorial_playbook.json":
        for k, v in clean_patch.items():
            if k == "appendLesson":
                lessons = list(data.get("learnedLessons") or [])
                if v not in lessons:
                    lessons.append(v)
                    data["learnedLessons"] = lessons[-20:]
                    changed = True
            elif data.get(k) != v:
                data[k] = v
                changed = True
        data["minJournalismScore"] = max(MIN_JOURNALISM_FLOOR, float(data.get("minJournalismScore", MIN_JOURNALISM_FLOOR)))
        data["requireVisualCriticPass"] = True
        if changed:
            data["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif rel == "config/optimization_rules.json":
        for k, v in clean_patch.items():
            if data.get(k) != v:
                data[k] = v
                changed = True
        data.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        if changed:
            data["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if changed:
        _save_json(file_path, data)
    return backup, changed


def run_validation_checks(repo_root: str = ".", skip_tests: bool = False) -> tuple:
    """Run py_compile + unit tests before keeping any supervisor edit."""
    py_targets = [
        p for p in (
            "agents/editor_chief.py",
            "agents/supervisor.py",
            "generate_scene_plan.py",
            "scripts/self_coder.py",
            "scripts/competitor_agent.py",
        )
        if os.path.exists(os.path.join(repo_root, p))
    ]
    try:
        if py_targets:
            res = subprocess.run(
                [sys.executable, "-m", "py_compile"] + py_targets,
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if res.returncode != 0:
                return False, f"py_compile failed: {(res.stderr or res.stdout).strip()[:300]}"
        if not skip_tests and os.path.exists(os.path.join(repo_root, "tests", "test_editor_and_supervisor.py")):
            tres = subprocess.run(
                [sys.executable, "-m", "unittest", "tests/test_editor_and_supervisor.py"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                timeout=90,
            )
            if tres.returncode != 0:
                return False, f"unittest failed: {(tres.stderr or tres.stdout).strip()[-300:]}"
    except Exception as exc:
        return False, f"validation exception: {exc}"
    return True, "py_compile + unittest passed"


def prepend_executive_summary(lines: list):
    """Put the crisp 5-line Executive Summary at the very TOP of $GITHUB_STEP_SUMMARY."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    block = "\n".join(["## Executive Summary (Meta-Supervisor)"] + lines[:5]) + "\n\n---\n\n"
    try:
        existing = ""
        if os.path.exists(summary_path):
            with open(summary_path, "r", encoding="utf-8") as f:
                existing = f.read()
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(block + existing)
    except Exception as exc:
        print(f"[supervisor] WARN: could not prepend GITHUB_STEP_SUMMARY: {exc}")


def run_supervisor(
    report_paths: dict,
    decisions_path: str = DEFAULT_DECISIONS_PATH,
    repo_root: str = ".",
    skip_tests: bool = False,
    proposed_override: dict = None,
    dry_run: bool = False,
) -> dict:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reports = collect_agent_reports(report_paths)
    decisions_store = _load_json(decisions_path, {"version": 1, "decisions": [], "safetyGuards": {}})
    decisions = list(decisions_store.get("decisions") or [])

    current_score = _compute_composite_score(reports)
    prev_score = None
    for d in reversed(decisions):
        if isinstance(d.get("scoreAfter"), (int, float)):
            prev_score = float(d["scoreAfter"])
            break
        if isinstance(d.get("scoreBefore"), (int, float)):
            prev_score = float(d["scoreBefore"])
            break

    # 1. Auto-revert previous applied decision if score regressed!
    reverted_action = ""
    for d in reversed(decisions):
        if d.get("status") == "applied" and not d.get("evaluated"):
            before_s = float(d.get("scoreBefore") or 0.0)
            if current_score < before_s and d.get("backupBefore") and d.get("targetFile"):
                tgt = os.path.join(repo_root, _norm_rel(d["targetFile"]))
                ok_path, _ = is_path_allowed(d["targetFile"])
                if ok_path and not dry_run:
                    _save_json(tgt, d["backupBefore"])
                    ok_val, v_msg = run_validation_checks(repo_root, skip_tests=skip_tests)
                    d["evaluated"] = True
                    d["scoreAfter"] = current_score
                    d["status"] = "reverted_regression"
                    d["revertNote"] = f"Score dropped {before_s:.1f} -> {current_score:.1f}; auto-reverted ({v_msg})."
                    reverted_action = f"Auto-reverted {d['id']} on {d['targetFile']} (score {before_s:.1f}->{current_score:.1f})"
            else:
                d["evaluated"] = True
                d["scoreAfter"] = current_score
                d["status"] = "kept_verified"
            break

    # 2. Diagnose weakest agent (Gemini strongest model when available + deterministic baseline)
    det_diag = _diagnose_deterministic(reports)
    model_used = "deterministic_supervisor"
    gemini_err = ""
    runs_since_edit = runs_since_last_applied_edit(decisions)
    cooldown_active = runs_since_edit is not None and runs_since_edit < MIN_RUNS_BETWEEN_EDITS
    if proposed_override is not None:
        diag = dict(proposed_override)
        model_used = "override"
    else:
        prompt = (
            "You are the Meta-Supervisor / Founder Agent reviewing all MojaWire pipeline agent reports. "
            "Diagnose the single weakest agent and propose at most ONE safe JSON patch to either "
            "`data/editorial_playbook.json` or `config/optimization_rules.json`.\n"
            f"COOLDOWN RULE: only propose edits when the same bottleneck repeats across >= {MIN_REPEAT_FOR_TUNING} "
            f"consecutive runs AND at most 1 edit every {MIN_RUNS_BETWEEN_EDITS} runs "
            f"(runsSinceLastEdit={runs_since_edit}, cooldownActive={cooldown_active}).\n"
            "NEVER propose editing `.github/workflows/`, secrets, `Presenter.tsx`, `generate_audio.py`, "
            "`data/posted_stories.json`, `data/posted_history.json`, `data/pipeline_state.json`, or lowering `minJournalismScore` below 9.2.\n"
            f"Agent Reports: {json.dumps(reports)[:6000]}\n"
            f"Deterministic Baseline: {json.dumps(det_diag)}\n"
            'Return ONLY JSON: {"weakestAgent": string, "diagnosis": string, '
            '"proposedFile": "data/editorial_playbook.json"|"config/optimization_rules.json"|"", '
            '"proposedPatch": object}'
        )
        g_diag, g_model, gemini_err = _call_strongest_gemini(prompt)
        if g_diag and g_diag.get("weakestAgent"):
            diag = g_diag
            model_used = g_model
        else:
            diag = det_diag

    weakest_agent = str(diag.get("weakestAgent") or "none")
    diagnosis = str(diag.get("diagnosis") or "")
    target_rel = _norm_rel(str(diag.get("proposedFile") or ""))
    raw_patch = diag.get("proposedPatch") or {}

    bottleneck_key = str(diag.get("bottleneckKey") or f"{weakest_agent}:{target_rel or 'none'}").strip().lower()
    prev_bn_key = str(decisions_store.get("last_bottleneck_key") or "").strip().lower()
    prev_bn_streak = int(decisions_store.get("consecutive_bottleneck_count") or 0)
    if weakest_agent.lower() == "none":
        repeat_count = 0
    elif prev_bn_key == bottleneck_key:
        repeat_count = prev_bn_streak + 1
    else:
        repeat_count = 1

    action_taken = reverted_action or "No file changes needed."
    decision_status = "observe_only"
    validation_msg = "n/a"
    rejected_reasons = []
    backup_before = {}
    clean_patch = {}

    if not reverted_action and target_rel and raw_patch:
        allowed, path_reason = is_path_allowed(target_rel)
        if not allowed:
            decision_status = "blocked_safety_guard"
            rejected_reasons.append(path_reason)
            action_taken = f"Blocked unsafe edit to {target_rel}"
        else:
            clean_patch, rej = _sanitize_patch(target_rel, raw_patch)
            rejected_reasons.extend(rej)
            if not clean_patch:
                decision_status = "blocked_safety_guard"
                action_taken = f"Blocked unsafe patch on {target_rel}"
            elif repeat_count < MIN_REPEAT_FOR_TUNING:
                decision_status = "skipped_streak"
                action_taken = (
                    f"Deferred edit to {target_rel} — bottleneck streak {repeat_count}/{MIN_REPEAT_FOR_TUNING}"
                )
            elif cooldown_active:
                decision_status = "skipped_cooldown"
                action_taken = (
                    f"Deferred edit to {target_rel} — cooldown active "
                    f"({runs_since_edit}/{MIN_RUNS_BETWEEN_EDITS} runs since last edit)"
                )
            elif not dry_run:
                abs_tgt = os.path.join(repo_root, target_rel)
                backup_before, changed = _apply_json_patch(abs_tgt, target_rel, clean_patch)
                if changed:
                    ok_val, validation_msg = run_validation_checks(repo_root, skip_tests=skip_tests)
                    if ok_val:
                        decision_status = "applied"
                        action_taken = f"Patched {target_rel} ({', '.join(clean_patch.keys())})"
                    else:
                        _save_json(abs_tgt, backup_before)
                        decision_status = "rejected_validation_failed"
                        action_taken = f"Rolled back {target_rel} ({validation_msg})"
                else:
                    decision_status = "noop_already_set"
                    action_taken = f"No change needed on {target_rel} (already set)"

    ec = reports.get("editor_chief") or {}
    vc = (reports.get("vision_critic") or {}).get("comparison") or {}
    pub_ok = bool(ec.get("publishApproved")) if ec else bool(vc.get("passedTarget", False))
    health = "GREEN" if pub_ok else ("YELLOW" if current_score >= 70 else "RED")
    delta_str = f"{current_score - prev_score:+.1f}" if prev_score is not None else "N/A (baseline)"
    pub_reason = (
        "All journalism (>=9.2) & visual/dual-benchmark gates passed"
        if pub_ok
        else (
            f"editor_chief={ec.get('overallScore')}/10 (hardFails={len(ec.get('hardFails') or [])})"
            if ec and not ec.get("journalismPassed", False)
            else f"visual_critic={vc.get('passedTarget', 'missing')}"
        )
    )

    decision_id = f"sup-{now_iso.replace(':', '').replace('-', '')}-{len(decisions)+1}"
    record = {
        "id": decision_id,
        "timestamp": now_iso,
        "modelUsed": model_used,
        "geminiError": gemini_err,
        "health": health,
        "weakestAgent": weakest_agent,
        "bottleneckKey": bottleneck_key,
        "consecutiveBottleneckCount": repeat_count,
        "runsSinceLastEdit": runs_since_edit,
        "cooldownActive": cooldown_active,
        "diagnosis": diagnosis,
        "targetFile": target_rel,
        "proposedPatch": raw_patch,
        "appliedPatch": clean_patch if decision_status == "applied" else {},
        "backupBefore": backup_before if decision_status == "applied" else {},
        "rejectedReasons": rejected_reasons,
        "validation": validation_msg,
        "status": decision_status,
        "scoreBefore": current_score,
        "scoreAfter": None,
        "evaluated": decision_status != "applied",
        "publishDecision": "APPROVED" if pub_ok else "BLOCKED",
        "publishReason": pub_reason,
    }
    decisions.append(record)
    decisions_store["version"] = 1
    decisions_store["last_bottleneck_key"] = bottleneck_key if weakest_agent.lower() != "none" else None
    decisions_store["consecutive_bottleneck_count"] = repeat_count
    decisions_store["decisions"] = decisions[-30:]
    decisions_store["updatedAt"] = now_iso
    if not dry_run:
        _save_json(decisions_path, decisions_store)

    exec_lines = [
        f"1. **Health:** `{health}` (composite `{current_score:.1f}` | journalism `{ec.get('overallScore', 'n/a')}/10` | visual `{(vc.get('ourQuality') or {}).get('overallScore', 'n/a')}/100`)",
        f"2. **Weakest Agent:** `{weakest_agent}` (streak `{repeat_count}`) — {diagnosis}",
        f"3. **Action Taken:** {action_taken} (`status={decision_status}`)",
        f"4. **Score Delta:** `{delta_str}` vs previous run",
        f"5. **Publish Decision:** **{'APPROVED' if pub_ok else 'BLOCKED'}** — {pub_reason}",
    ]
    prepend_executive_summary(exec_lines)
    return {"decision": record, "executiveSummary": exec_lines}


def main() -> int:
    parser = argparse.ArgumentParser(description="Meta-Supervisor / Founder Agent reviewing all MojaWire agents.")
    parser.add_argument("--decisions", default=DEFAULT_DECISIONS_PATH)
    parser.add_argument("--pipeline-state", default=DEFAULT_PIPELINE_STATE_PATH)
    parser.add_argument("--editor-report", default="state/editor_chief_report.json")
    parser.add_argument("--vision-report", default="state/quality_comparison.json")
    parser.add_argument("--retention-report", default="state/retention_report.json")
    parser.add_argument("--refs-cache", default="data/competitor_refs.json")
    parser.add_argument("--news", default="news_data.json")
    parser.add_argument("--storyboard", default="storyboard.json")
    parser.add_argument("--drive-sync-status", default="state/drive_sync_status.json")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    res = run_supervisor(
        report_paths={
            "viral_scout": args.refs_cache,
            "fetcher": args.news,
            "scriptwriter": args.storyboard,
            "editor_chief": args.editor_report,
            "vision_critic": args.vision_report,
            "retention": args.retention_report,
            "pipeline_state": args.pipeline_state,
            "decisions": args.decisions,
            "drive_sync": args.drive_sync_status,
        },
        decisions_path=args.decisions,
        repo_root=".",
        skip_tests=args.skip_tests,
        dry_run=args.dry_run,
    )
    print("\n".join(res["executiveSummary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
