#!/usr/bin/env python3
"""Targeted Rubric-Aware Rewrite Pass for Near-Miss Drafts (`8.5 <= score < 9.2`).

Keeps the `editor_chief` >= 9.2/10 threshold and 0 hard-fail gate strictly intact.
When a first-pass draft lands just below the bar (8.5–9.19, with no hollow-source
`context_depth` hard fail), performs ONE targeted rewrite pass guided by the exact
weakest rubric dimension(s), verdict, and issues — keeping the rewrite ONLY if it
strictly improves the `editor_chief` score.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents import editor_chief
from fetch_news import strip_raw_metadata
import generate_scene_plan as gsp

MIN_REWRITE_BAND = 8.5
TARGET_PASS_SCORE = editor_chief.MIN_JOURNALISM_FLOOR  # 9.2 (never lowered!)
REWRITE_MODELS = ("gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash")


def _load_json(path: str, default: Any = None) -> Any:
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {} if default is None else default


def _save_json(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _clean_line(text: str) -> str:
    s = strip_raw_metadata(str(text or ""))
    s = re.sub(r"\b(?:CONTRIBUTING|SECURITY|README|CHANGELOG|LICENSE)\.md\b", "", s, flags=re.I)
    s = re.sub(r"\beval_results/\S*", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .;-–|,")
    return gsp.ensure_complete_sentence(s) if s else ""


def _call_rewrite_llm(prompt: str) -> tuple[list[str], str]:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key:
        return [], "no_api_key"
    try:
        from google import genai
    except ImportError as exc:
        return [], f"import_error:{exc}"
    client = genai.Client(api_key=api_key)
    last_err = ""
    for model_name in REWRITE_MODELS:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt)
            raw = (getattr(resp, "text", "") or "").strip()
            if raw.startswith("```"):
                raw = re.sub(r"^```[A-Za-z0-9_-]*\n?", "", raw)
                raw = re.sub(r"\n?```\s*$", "", raw)
            obj = json.loads(raw)
            beats = obj.get("beats") if isinstance(obj, dict) else None
            if isinstance(beats, list) and all(isinstance(x, str) and x.strip() for x in beats):
                return [x.strip() for x in beats], model_name
        except Exception as exc:
            last_err = f"{model_name}:{type(exc).__name__}"
    return [], last_err


def run_targeted_rewrite(
    *,
    storyboard_path: str,
    news_path: str,
    editor_report_path: str,
    playbook_path: str = editor_chief.DEFAULT_PLAYBOOK_PATH,
    visual_critic_path: str = editor_chief.DEFAULT_VISUAL_CRITIC_PATH,
    skip_visual_check: bool = True,
    rewrite_llm_fn=None,
    evaluate_fn=None,
) -> dict[str, Any]:
    sb = _load_json(storyboard_path, {})
    news = _load_json(news_path, {})
    report = _load_json(editor_report_path, {})
    if not sb or not report:
        return {"attempted": False, "rewritten": False, "reason": "missing_inputs"}

    old_score = float(report.get("overallScore") or 0.0)
    old_fails = list(report.get("hardFails") or [])
    if report.get("journalismPassed") is True and old_score >= TARGET_PASS_SCORE and not old_fails:
        return {"attempted": False, "rewritten": False, "reason": "already_passed", "scoreAfter": old_score, "journalismPassed": True, "publishApproved": bool(report.get("publishApproved"))}
    if any("context_depth" in str(hf) for hf in old_fails):
        return {"attempted": False, "rewritten": False, "reason": "hollow_source_not_rewritable", "scoreAfter": old_score, "journalismPassed": False, "publishApproved": False}
    if old_score < MIN_REWRITE_BAND:
        return {"attempted": False, "rewritten": False, "reason": f"below_rewrite_band:{old_score:.2f}<{MIN_REWRITE_BAND}", "scoreAfter": old_score, "journalismPassed": False, "publishApproved": False}

    beats = sb.get("beats") or []
    if not beats:
        return {"attempted": False, "rewritten": False, "reason": "no_beats_to_rewrite", "scoreAfter": old_score, "journalismPassed": False, "publishApproved": False}

    sc = report.get("rubricScores") or {}
    weakest = sorted(sc.items(), key=lambda kv: float(kv[1]))[:2] if sc else []
    lead = (news or {}).get("lead") or sb.get("lead") or {}
    prompt = (
        f"{gsp.GROUNDING_PROMPT_RULE}\n"
        f"{gsp.CARD_DEDUP_PROMPT_RULE}\n"
        f"{gsp.CONSUMER_IMPACT_PROMPT_RULE}\n"
        f"{gsp.PLAIN_ENGLISH_JARGON_RULE}\n"
        f"{gsp.RUBRIC_SELF_CHECK_RULE}\n\n"
        f"You are doing ONE targeted rewrite pass to lift this Short script from {old_score}/10 to >= {TARGET_PASS_SCORE}/10.\n"
        f"Weakest rubric axes: {json.dumps(weakest)}\n"
        f"Editor issues: {json.dumps(report.get('issues') or [])}\n"
        f"Editor verdict: {json.dumps(report.get('verdictNote') or '')}\n"
        f"Editor suggestedRewrite hint: {json.dumps(report.get('suggestedRewrite') or '')}\n"
        f"Story lead (headline + full article body): {json.dumps({'headline': lead.get('headline'), 'summary': lead.get('summary'), 'articleBody': str(lead.get('articleBody') or '')[:3500]})}\n"
        f"Current {len(beats)} beat narrations: {json.dumps([b.get('narration', '') for b in beats])}\n"
        f'Return ONLY JSON with exactly {len(beats)} complete spoken sentences/beats: {{"beats": [string, ...]}}'
    )

    llm_fn = rewrite_llm_fn or _call_rewrite_llm
    new_lines, model_used = llm_fn(prompt)

    cand = copy.deepcopy(sb)
    ctx_parts = []
    if new_lines and len(new_lines) == len(beats):
        for i, line in enumerate(new_lines):
            cleaned = _clean_line(line)
            if cleaned:
                cand["beats"][i]["narration"] = cleaned
                ctx_parts.append(cleaned)
    else:
        # Deterministic rubric polish fallback when no LLM key/response is available
        for b in cand["beats"]:
            cleaned = _clean_line(b.get("narration", ""))
            if cleaned:
                b["narration"] = cleaned
                ctx_parts.append(cleaned)

    full_ctx = " ".join(ctx_parts)
    for b in cand["beats"]:
        fixed = gsp.explain_unexplained_jargon(str(b.get("narration") or ""), script_context=full_ctx)
        b["narration"] = gsp.ensure_complete_sentence(fixed)
        full_ctx += f" {b['narration']}"
    cand["fullScript"] = " ".join(str(b.get("narration") or "").strip() for b in cand["beats"] if str(b.get("narration") or "").strip())

    eval_fn = evaluate_fn or editor_chief.evaluate_script
    new_report = eval_fn(
        storyboard=cand,
        news=news,
        playbook_path=playbook_path,
        visual_critic_path=visual_critic_path,
        require_visual_critic=not skip_visual_check,
        update_playbook=False,
    )
    new_score = float(new_report.get("overallScore") or 0.0)
    improved = new_score > old_score

    if improved:
        _save_json(storyboard_path, cand)
        _save_json(editor_report_path, new_report)
        final_report = new_report
    else:
        final_report = report

    final_score = float(final_report.get("overallScore") or old_score)
    j_passed = bool(final_report.get("journalismPassed"))
    pub_ok = bool(final_report.get("publishApproved"))
    result = {
        "attempted": True,
        "rewritten": improved,
        "modelUsed": model_used,
        "scoreBefore": round(old_score, 2),
        "scoreAfter": round(final_score, 2),
        "candidateScore": round(new_score, 2),
        "rubricBefore": sc,
        "rubricAfter": final_report.get("rubricScores") or {},
        "journalismPassed": j_passed,
        "publishApproved": pub_ok,
    }
    print(
        f"[targeted_rewrite] {old_score:.2f} -> {new_score:.2f} "
        f"(kept={improved}, model={model_used}, journalismPassed={j_passed})"
    )
    sp = os.environ.get("GITHUB_STEP_SUMMARY")
    if sp:
        try:
            with open(sp, "a", encoding="utf-8") as f:
                f.write(
                    "### Targeted Rubric-Aware Rewrite Pass (8.5–9.19 Band)\n"
                    f"- **Score:** `{old_score:.2f}/10` -> `{new_score:.2f}/10` (kept=`{improved}`, model=`{model_used}`, threshold=`>= {TARGET_PASS_SCORE}/10`)\n"
                    f"- **Journalism Passed:** `{j_passed}`\n\n"
                )
        except Exception:
            pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="One targeted rubric-aware rewrite pass for 8.5-9.19 drafts.")
    parser.add_argument("--storyboard", default="storyboard.json")
    parser.add_argument("--news", default="news_data.json")
    parser.add_argument("--editor-report", default="state/editor_chief_report.json")
    parser.add_argument("--playbook", default=editor_chief.DEFAULT_PLAYBOOK_PATH)
    parser.add_argument("--visual-critic-report", default=editor_chief.DEFAULT_VISUAL_CRITIC_PATH)
    parser.add_argument("--skip-visual-check", action="store_true")
    args = parser.parse_args()

    res = run_targeted_rewrite(
        storyboard_path=args.storyboard,
        news_path=args.news,
        editor_report_path=args.editor_report,
        playbook_path=args.playbook,
        visual_critic_path=args.visual_critic_report,
        skip_visual_check=args.skip_visual_check,
    )
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        try:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"rewritten={str(bool(res.get('rewritten'))).lower()}\n")
                f.write(f"journalism_passed={str(bool(res.get('journalismPassed'))).lower()}\n")
                f.write(f"publish_approved={str(bool(res.get('publishApproved'))).lower()}\n")
                if res.get("scoreAfter") is not None:
                    f.write(f"journalism_score={res['scoreAfter']}\n")
        except Exception:
            pass
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
