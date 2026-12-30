#!/usr/bin/env python3
"""Cooldown, max-auto-fix cap, and hard-crash reporting guard for Daily Self-Optimization Agent."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import subprocess
from typing import Any

DEFAULT_STATE_PATH = "state/optimize_cooldown.json"
DEFAULT_COOLDOWN_HOURS = 6.0
DEFAULT_MAX_FIXES_24H = 2

HARD_CRASH_KEYWORDS = (
    "exit code",
    "crash",
    "out of memory",
    "oom",
    "traceback",
    "runtimeerror",
    "syntaxerror",
    "close code 1006",
    "ffmpeg",
    "commit",
    "ignored by",
    "permission denied",
    "module not found",
    "timeout",
    "synthesize",
    "render",
)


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
        json.dump(payload, f, indent=2)
        f.write("\n")


def _parse_iso(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def evaluate_trigger_guard(
    *,
    event_name: str,
    workflow_name: str = "",
    run_id: str = "",
    conclusion: str = "",
    state_path: str = DEFAULT_STATE_PATH,
    cooldown_hours: float = DEFAULT_COOLDOWN_HOURS,
    max_fixes_24h: int = DEFAULT_MAX_FIXES_24H,
    now_utc: datetime | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Return skip/reason decision enforcing dedup, cooldown, and 24h max-auto-fix cap."""
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    data = _load_json(state_path, {})
    if not isinstance(data, dict):
        data = {}

    # Prune rolling 24h auto-fix history
    cutoff_24h = now - timedelta(hours=24)
    recent_fixes: list[dict[str, str]] = []
    for entry in data.get("recentAutoFixes") or []:
        if not isinstance(entry, dict):
            continue
        ts = _parse_iso(str(entry.get("at") or ""))
        if ts and ts >= cutoff_24h:
            recent_fixes.append(entry)

    skip = False
    reason = "scheduled_or_manual"
    if event_name == "workflow_run":
        if conclusion and conclusion != "failure":
            skip = True
            reason = f"non_failure_conclusion:{conclusion}"
        else:
            last_run = str(data.get("lastFailedRunId") or "")
            last_dt = _parse_iso(str(data.get("lastFailureTriggerAt") or ""))
            if run_id and run_id == last_run:
                skip = True
                reason = f"duplicate_run_id:{run_id}"
            elif last_dt is not None and (now - last_dt).total_seconds() / 3600.0 < float(cooldown_hours):
                elapsed_h = (now - last_dt).total_seconds() / 3600.0
                skip = True
                reason = f"cooldown_active:{elapsed_h:.2f}h<{float(cooldown_hours):.1f}h"
            elif len(recent_fixes) >= max(1, int(max_fixes_24h)):
                skip = True
                reason = f"max_auto_fix_cap_reached:{len(recent_fixes)}/{int(max_fixes_24h)}_in_24h"
            else:
                reason = f"reacting_to_failure:{workflow_name or 'workflow'}:{run_id or 'unknown'}"
                recent_fixes.append({"at": now_iso, "runId": str(run_id), "workflow": str(workflow_name)})
                data["lastFailureTriggerAt"] = now_iso
                data["lastFailedRunId"] = str(run_id)
                data["lastFailedWorkflow"] = str(workflow_name)
                data["recentAutoFixes"] = recent_fixes[-20:]
                data["totalFailureTriggers"] = int(data.get("totalFailureTriggers") or 0) + 1
                if persist:
                    _save_json(state_path, data)
    else:
        data["lastNonFailureTriggerAt"] = now_iso
        data["recentAutoFixes"] = recent_fixes[-20:]
        if persist:
            _save_json(state_path, data)

    return {
        "skip": skip,
        "reason": reason,
        "eventName": event_name,
        "workflowName": workflow_name,
        "runId": run_id,
        "fixesInLast24h": len(recent_fixes),
        "maxFixes24h": int(max_fixes_24h),
        "cooldownHours": float(cooldown_hours),
    }


def classify_hard_crash(workflow_name: str, failed_steps: list[str]) -> tuple[bool, str]:
    """Classify whether failed job/step names indicate a hard crash needing an issue note."""
    if not failed_steps:
        return False, "No failed step details available."
    blob = " | ".join(failed_steps).lower()
    is_hard = any(kw in blob for kw in HARD_CRASH_KEYWORDS)
    summary = f"Failed step(s) in `{workflow_name}`: {', '.join(failed_steps[:5])}"
    return is_hard, summary


def fetch_failed_steps_gh(run_id: str) -> list[str]:
    if not run_id or not str(run_id).isdigit():
        return []
    try:
        out = subprocess.check_output(
            [
                "gh", "run", "view", str(run_id), "--json", "jobs",
                "--jq", '[.jobs[] | .name as $j | .steps[] | select(.conclusion == "failure") | "\\($j) :: \\(.name)"]',
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=15,
        )
        items = json.loads(out or "[]")
        return [str(x) for x in items if x]
    except Exception:
        return []


def maybe_post_crash_issue(workflow_name: str, run_id: str, run_url: str, failed_steps: list[str]) -> str:
    """Open or comment on a single deduplicated GitHub Issue for hard crashes (no spam)."""
    is_hard, summary_line = classify_hard_crash(workflow_name, failed_steps)
    if not is_hard:
        return "not_hard_crash"
    title = f"[Self-Optimizer] Hard crash in {workflow_name}"
    body = (
        f"The Self-Optimization Agent detected a hard crash and stayed strictly scoped to safe config/parameter tuning "
        f"(core code was **not** modified automatically).\n\n"
        f"- **Workflow:** `{workflow_name}`\n"
        f"- **Run ID:** `{run_id}`\n"
        f"- **Run URL:** {run_url or 'n/a'}\n"
        f"- **Details:** {summary_line}\n\n"
        f"Review the failed step logs and fix core code manually if needed."
    )
    try:
        existing_raw = subprocess.check_output(
            ["gh", "issue", "list", "--state", "open", "--search", f'"{title}" in:title', "--json", "number,title"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=15,
        )
        existing = json.loads(existing_raw or "[]")
        match = next((x for x in existing if x.get("title") == title), None)
        if match:
            subprocess.run(
                ["gh", "issue", "comment", str(match["number"]), "--body", body],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            )
            return f"commented_issue:#{match['number']}"
        subprocess.run(
            ["gh", "issue", "create", "--title", title, "--body", body],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
        )
        return "created_issue"
    except Exception as exc:
        return f"issue_skipped:{type(exc).__name__}"


def _write_outputs(kv: dict[str, Any]) -> None:
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if not gh_out:
        return
    with open(gh_out, "a", encoding="utf-8") as f:
        for k, v in kv.items():
            f.write(f"{k}={v}\n")


def _append_summary(lines: list[str]) -> None:
    sp = os.environ.get("GITHUB_STEP_SUMMARY")
    if not sp:
        return
    with open(sp, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Guard & hard-crash notifier for optimize_weekly.yml.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_g = sub.add_parser("check")
    p_g.add_argument("--event-name", default=os.environ.get("GITHUB_EVENT_NAME", ""))
    p_g.add_argument("--workflow-name", default=os.environ.get("FAILED_WORKFLOW_NAME", ""))
    p_g.add_argument("--run-id", default=os.environ.get("FAILED_RUN_ID", ""))
    p_g.add_argument("--conclusion", default=os.environ.get("FAILED_CONCLUSION", ""))
    p_g.add_argument("--state", default=DEFAULT_STATE_PATH)
    p_g.add_argument("--cooldown-hours", type=float, default=DEFAULT_COOLDOWN_HOURS)
    p_g.add_argument("--max-fixes-24h", type=int, default=DEFAULT_MAX_FIXES_24H)

    p_c = sub.add_parser("report-crash")
    p_c.add_argument("--workflow-name", default=os.environ.get("FAILED_WORKFLOW_NAME", ""))
    p_c.add_argument("--run-id", default=os.environ.get("FAILED_RUN_ID", ""))
    p_c.add_argument("--run-url", default=os.environ.get("FAILED_RUN_URL", ""))
    p_c.add_argument("--open-issue", action="store_true")

    args = parser.parse_args()
    if args.cmd == "check":
        res = evaluate_trigger_guard(
            event_name=args.event_name,
            workflow_name=args.workflow_name,
            run_id=args.run_id,
            conclusion=args.conclusion,
            state_path=args.state,
            cooldown_hours=args.cooldown_hours,
            max_fixes_24h=args.max_fixes_24h,
        )
        _write_outputs(
            {
                "skip": str(res["skip"]).lower(),
                "reason": res["reason"],
                "fixes_24h": res["fixesInLast24h"],
            }
        )
        _append_summary(
            [
                "### Self-Optimization Agent Trigger Guard",
                f"- **Event:** `{res['eventName']}` | **Workflow:** `{res['workflowName'] or 'n/a'}` | **Skip:** `{res['skip']}`",
                f"- **Reason:** `{res['reason']}` | **Auto-fixes (24h):** `{res['fixesInLast24h']}/{res['maxFixes24h']}` (cooldown `{res['cooldownHours']}h`)",
            ]
        )
        print(json.dumps(res, indent=2))
        return 0

    failed_steps = fetch_failed_steps_gh(args.run_id)
    is_hard, detail = classify_hard_crash(args.workflow_name or "workflow", failed_steps)
    issue_status = "disabled"
    if args.open_issue and is_hard:
        issue_status = maybe_post_crash_issue(args.workflow_name or "workflow", args.run_id, args.run_url, failed_steps)
    _append_summary(
        [
            "### Failed Workflow Crash Triage",
            f"- **Workflow:** `{args.workflow_name}` | **Run ID:** `{args.run_id}` | **Hard Crash:** `{is_hard}`",
            f"- **Details:** {detail}",
            f"- **Issue Note:** `{issue_status}` *(core code untouched; optimizer stays strictly config-scoped)*",
        ]
    )
    print(json.dumps({"hardCrash": is_hard, "failedSteps": failed_steps, "issueStatus": issue_status}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
