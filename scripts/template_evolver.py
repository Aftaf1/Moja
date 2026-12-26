#!/usr/bin/env python3
"""Safe Template Evolver — drafts brand-new Remotion animation components into a PR.

Reads Gemini Craft Notes from `reports/latest_audit.md`, asks `gemini-3.5-flash-lite`
to draft a standalone, self-contained Remotion TSX component (layout or background
animation preset) inside `remotion/src/components/evolved/`, verifies it with both
`esbuild` and the real Remotion bundler, and — ONLY if verification passes and
`--open-pr` is set — commits it on a new branch and opens a GitHub Pull Request.

Safety guarantees:
  - NEVER pushes directly to `main`.
  - NEVER modifies `Presenter.tsx`, `generate_audio.py`, `generate_longform_audio.py`,
    `config/`, or `state/`.
  - Rejects drafts importing anything outside `react`/`remotion` or referencing
    forbidden Node/DOM APIs (`fs`, `child_process`, `eval`, `fetch`,
    `dangerouslySetInnerHTML`, `Presenter`, `OriginalTTSVoice`).
  - Deletes failed drafts and all temporary bundle artifacts in `finally:`.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

GEMINI_MODEL = "gemini-3.5-flash-lite"

LOCKED_TOKENS = (
    "Presenter2D",
    "Presenter.tsx",
    "OriginalTTSVoice",
    "en-US-AndrewMultilingualNeural",
)

FORBIDDEN_PATTERNS = [
    r"\bdangerouslySetInnerHTML\b",
    r"\beval\s*\(",
    r"\bnew\s+Function\b",
    r"\bchild_process\b",
    r"\brequire\s*\(",
    r"\bprocess\.env\b",
    r"\bfetch\s*\(",
    r"from\s+['\"](?:fs|path|os|http|https|net|child_process|crypto)['\"]",
    r"\bPresenter\.tsx\b",
    r"\bPresenter2D\b",
    r"\bOriginalTTSVoice\b",
]

ALLOWED_IMPORTS = {"react", "remotion"}

_CRAFT_LINE_RE = re.compile(r"^-\s*Craft Notes:\s*`(\{.*?\})`\s*$", re.MULTILINE)
_WINNER_LINE_RE = re.compile(r"^-\s*Winner:\s*(.+)$", re.MULTILINE)
_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
_IMPORT_RE = re.compile(r"""(?:import|export)\s+[^'"]*?\sfrom\s+['"]([^'"]+)['"]""")
_SIDE_EFFECT_IMPORT_RE = re.compile(r"""import\s+['"]([^'"]+)['"]""")


def extract_craft_notes(audit_text: str) -> list[dict]:
    """Extract Shorts and Long-Form Craft Notes JSON objects from latest_audit.md."""
    entries: list[dict] = []
    headings = list(_SECTION_RE.finditer(audit_text))
    for idx, match in enumerate(headings):
        section_title = match.group(1).strip()
        start = match.end()
        end = headings[idx + 1].start() if idx + 1 < len(headings) else len(audit_text)
        body = audit_text[start:end]
        craft_match = _CRAFT_LINE_RE.search(body)
        if not craft_match:
            continue
        try:
            craft = json.loads(craft_match.group(1))
        except json.JSONDecodeError:
            continue
        if not isinstance(craft, dict):
            continue
        winner_match = _WINNER_LINE_RE.search(body)
        track = "longform" if "long-form" in section_title.lower() or "longform" in section_title.lower() else "shorts"
        entries.append(
            {
                "track": track,
                "section": section_title,
                "winner": winner_match.group(1).strip() if winner_match else "",
                "craftNotes": craft,
            }
        )
    return entries


def _slugify(value: str, max_len: int = 28) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    if not slug:
        slug = "evolved-visual"
    return slug[:max_len].strip("-") or "evolved-visual"


def _pascal_case(value: str) -> str:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", value or "") if p]
    name = "".join(p[:1].upper() + p[1:] for p in parts)
    name = re.sub(r"[^A-Za-z0-9]", "", name)
    if not name or not name[0].isalpha():
        name = f"Evolved{name}"
    if not name.startswith("Evolved"):
        name = f"Evolved{name}"
    return name[:48]


def _strip_code_fences(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[A-Za-z0-9_-]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return cleaned.strip()


def validate_generated_tsx(code: str, component_name: str) -> tuple[bool, list[str]]:
    """Static safety & contract checks before invoking esbuild / Remotion bundler."""
    issues: list[str] = []
    if not code or len(code.strip()) < 120:
        issues.append("Generated TSX is too short or empty.")
        return False, issues

    for pat in FORBIDDEN_PATTERNS:
        if re.search(pat, code):
            issues.append(f"Forbidden pattern matched: {pat}")

    for mod in _IMPORT_RE.findall(code) + _SIDE_EFFECT_IMPORT_RE.findall(code):
        if mod not in ALLOWED_IMPORTS:
            issues.append(f"Disallowed import '{mod}' (only react/remotion allowed).")

    if f"export const {component_name}" not in code and f"export function {component_name}" not in code:
        issues.append(f"Missing named export '{component_name}'.")
    if "export default" not in code:
        issues.append("Missing default export.")
    if "useCurrentFrame" not in code:
        issues.append("Component should animate using Remotion's useCurrentFrame().")
    if "react" not in code or "remotion" not in code:
        issues.append("Missing react/remotion imports.")

    return len(issues) == 0, issues


def _build_prompt(kind: str, craft_entries: list[dict], date_tag: str) -> str:
    target_desc = (
        "a reusable animated background overlay component (subtle low-contrast motion behind cards, full-bleed AbsoluteFill, pointerEvents: 'none')"
        if kind == "background"
        else "a reusable animated editorial layout card component (e.g., stacked comparison, orbiting icons hero, bento stat grid, or timeline card)"
    )
    craft_json = json.dumps(craft_entries, indent=2)
    return f"""You are a senior Remotion motion engineer for MojaWire.
Draft ONE brand-new, standalone TypeScript React (TSX) component for {target_desc}.

Inspired by today's viral AI/tech explainer Craft Notes:
{craft_json}

Strict output contract (return ONLY valid JSON, no markdown fences):
{{
  "componentName": "Evolved<DescriptivePascalCaseName>",
  "slug": "short-kebab-slug",
  "kind": "{kind}",
  "summary": "One concise sentence describing the visual technique and why it boosts retention.",
  "inspirationTrack": "shorts|longform|both",
  "code": "<complete self-contained TSX source code>"
}}

Hard constraints on `code`:
1. Import ONLY from `"react"` and `"remotion"` (e.g. `AbsoluteFill`, `interpolate`, `spring`, `useCurrentFrame`, `useVideoConfig`). NO other packages or relative imports.
2. Export both named `export const <componentName>: React.FC<EvolvedTemplateProps>` and `export default <componentName>;`.
3. Define `export interface EvolvedTemplateProps` with optional props (`accentPrimary?: string`, `accentSecondary?: string`, `title?: string`, `items?: string[]`, `metrics?: Array<{{ label: string; value: string }}>`, `glowIntensity?: number`).
4. Animate smoothly with `useCurrentFrame()`, `useVideoConfig()`, `spring()`, and `interpolate()` (always pass `extrapolateLeft: "clamp", extrapolateRight: "clamp"`). Zero CSS `@keyframes` or `setTimeout`.
5. Never reference `Presenter`, `Presenter2D`, `OriginalTTSVoice`, `fetch`, `fs`, `process.env`, `eval`, or `dangerouslySetInnerHTML`.
6. Keep code clean, strongly typed, and under 220 lines. Use safe defaults so rendering with empty props works.
7. Date tag: {date_tag}.
"""


def _extract_json_obj(raw: str) -> dict:
    cleaned = _strip_code_fences(raw)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not m:
            return {}
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            return {}


def draft_with_gemini(api_key: str, kind: str, craft_entries: list[dict], date_tag: str) -> tuple[dict, str]:
    """Call gemini-3.5-flash-lite to propose one standalone Remotion component."""
    try:
        from google import genai
    except ImportError as exc:
        return {}, f"google-genai not installed: {exc}"

    prompt = _build_prompt(kind, craft_entries, date_tag)
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        text = getattr(resp, "text", "") or ""
        payload = _extract_json_obj(text)
        if not payload or not payload.get("code"):
            return {}, "Gemini returned empty or unparseable JSON payload."
        payload["code"] = _strip_code_fences(str(payload["code"]))
        payload["componentName"] = _pascal_case(str(payload.get("componentName", "")))
        payload["slug"] = _slugify(str(payload.get("slug") or payload["componentName"]))
        payload["kind"] = "background" if str(payload.get("kind", kind)).lower() == "background" else "layout"
        return payload, ""
    except Exception as exc:
        return {}, f"{type(exc).__name__}: {exc}"


def verify_tsx_component(repo_root: Path, tsx_path: Path, component_name: str, run_remotion_bundle: bool = True) -> tuple[bool, str]:
    """Verify drafted TSX with esbuild and (optionally) the real Remotion Webpack bundler."""
    esbuild_bin = repo_root / "remotion" / "node_modules" / ".bin" / "esbuild"
    if not esbuild_bin.exists():
        return False, f"esbuild binary not found at {esbuild_bin}"

    with tempfile.TemporaryDirectory(prefix="moja_evolve_") as tmp_dir:
        tmp_out = Path(tmp_dir) / "check.mjs"
        cmd = [
            str(esbuild_bin),
            str(tsx_path),
            "--bundle",
            "--format=esm",
            "--jsx=automatic",
            "--external:react",
            "--external:react/jsx-runtime",
            "--external:remotion",
            f"--outfile={tmp_out}",
        ]
        res = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            return False, f"esbuild failed:\n{res.stderr.strip() or res.stdout.strip()}"

        if not run_remotion_bundle:
            return True, "esbuild syntax & JSX check passed"

        rel_import = os.path.relpath(tsx_path.with_suffix(""), repo_root / "remotion").replace(os.sep, "/")
        if not rel_import.startswith("."):
            rel_import = f"./{rel_import}"
        verify_entry = repo_root / "remotion" / ".evolve_verify_entry.tsx"
        bundle_dir = Path(tmp_dir) / "bundle"
        try:
            verify_entry.write_text(
                "\n".join(
                    [
                        'import React from "react";',
                        'import { Composition, registerRoot } from "remotion";',
                        f'import {component_name} from "{rel_import}";',
                        "const VerifyRoot: React.FC = () => (",
                        '  <Composition id="EvolveCheck" component={EvolveWrapper} durationInFrames={60} fps={30} width={1080} height={1920} />',
                        ");",
                        f"const EvolveWrapper: React.FC = () => <{component_name} />;",
                        "registerRoot(VerifyRoot);",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            bcmd = [
                "npx",
                "--prefix",
                str(repo_root / "remotion"),
                "remotion",
                "bundle",
                str(verify_entry),
                f"--out-dir={bundle_dir}",
            ]
            bres = subprocess.run(bcmd, cwd=str(repo_root), capture_output=True, text=True, timeout=180)
            if bres.returncode != 0:
                return False, f"remotion bundle failed:\n{(bres.stderr or bres.stdout).strip()[-1200:]}"
        finally:
            if verify_entry.exists():
                verify_entry.unlink()
            cache_dir = repo_root / ".cache"
            if cache_dir.exists():
                shutil.rmtree(cache_dir, ignore_errors=True)

    return True, "esbuild + remotion bundle passed"


def _run_git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True, timeout=60)


def open_pr_for_files(
    repo_root: Path,
    branch_name: str,
    rel_files: list[str],
    title: str,
    body: str,
) -> tuple[bool, str]:
    """Commit ONLY newly drafted files on a feature branch, push, and open a PR (never main)."""
    if branch_name in ("main", "master", "HEAD") or not branch_name.strip():
        return False, "Refusing to push directly to main/master."

    orig_branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_root).stdout.strip() or "main"
    co = _run_git(["checkout", "-B", branch_name], repo_root)
    if co.returncode != 0:
        return False, f"git checkout failed: {co.stderr.strip()}"

    try:
        add = _run_git(["add", "--"] + rel_files, repo_root)
        if add.returncode != 0:
            return False, f"git add failed: {add.stderr.strip()}"
        commit = _run_git(["commit", "-m", title], repo_root)
        if commit.returncode != 0:
            return False, f"git commit failed: {commit.stderr.strip() or commit.stdout.strip()}"
        push = _run_git(["push", "-u", "origin", branch_name, "--force-with-lease"], repo_root)
        if push.returncode != 0:
            return False, f"git push failed: {push.stderr.strip()}"

        pr_cmd = [
            "gh",
            "pr",
            "create",
            "--base",
            "main",
            "--head",
            branch_name,
            "--title",
            title,
            "--body",
            body,
        ]
        pr = subprocess.run(pr_cmd, cwd=str(repo_root), capture_output=True, text=True, timeout=60)
        if pr.returncode != 0:
            return False, f"gh pr create failed: {pr.stderr.strip() or pr.stdout.strip()}"
        return True, pr.stdout.strip()
    finally:
        if orig_branch and orig_branch != "HEAD":
            _run_git(["checkout", orig_branch], repo_root)


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft & verify brand-new Remotion templates and open a safe PR.")
    parser.add_argument("--audit", default="reports/latest_audit.md", help="Path to audit markdown containing Craft Notes.")
    parser.add_argument("--out-dir", default="remotion/src/components/evolved", help="Target directory for evolved components.")
    parser.add_argument("--kind", choices=["auto", "layout", "background"], default="auto")
    parser.add_argument("--branch-prefix", default="evolve/template-")
    parser.add_argument("--skip-bundle", action="store_true", help="Run esbuild syntax check only (skip full remotion bundle).")
    parser.add_argument("--dry-run", action="store_true", help="Do not create branches, push, or open PRs.")
    parser.add_argument("--open-pr", action="store_true", help="Push branch and open GitHub PR when verification passes.")
    args = parser.parse_args()

    repo_root = Path.cwd()
    audit_path = repo_root / args.audit
    if not audit_path.exists():
        print(f"[template_evolver] Audit report not found: {audit_path}")
        return 1

    audit_text = audit_path.read_text(encoding="utf-8")
    craft_entries = extract_craft_notes(audit_text)
    if not craft_entries:
        print("[template_evolver] No Craft Notes JSON blocks found in audit report. Nothing to evolve.")
        return 0

    now = datetime.now(timezone.utc)
    date_tag = now.strftime("%Y%m%d")
    kind = args.kind
    if kind == "auto":
        kind = "background" if now.isocalendar().week % 2 == 0 else "layout"

    print(f"[template_evolver] Extracted {len(craft_entries)} Craft Notes block(s) from {args.audit} (target kind={kind}).")
    for entry in craft_entries:
        print(f"  - track={entry['track']} winner={entry['winner'][:90]}")

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if not api_key:
        print("[template_evolver] GEMINI_API_KEY/GOOGLE_API_KEY not set — skipping Gemini drafting.")
        if args.dry_run:
            print("[template_evolver] Dry-run complete (audit parsing verified, zero files modified).")
        return 0

    draft, err = draft_with_gemini(api_key, kind, craft_entries, date_tag)
    if err or not draft:
        print(f"[template_evolver] Drafting skipped/failed: {err}")
        return 0

    comp_name = draft["componentName"]
    code = draft["code"]
    ok_static, issues = validate_generated_tsx(code, comp_name)
    if not ok_static:
        print(f"[template_evolver] Static safety validation rejected {comp_name}:")
        for issue in issues:
            print(f"  - {issue}")
        return 0

    out_dir = repo_root / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    tsx_path = out_dir / f"{comp_name}.tsx"
    meta_path = out_dir / f"{comp_name}.meta.json"

    tsx_path.write_text(code + "\n", encoding="utf-8")
    meta = {
        "componentName": comp_name,
        "slug": draft["slug"],
        "kind": draft["kind"],
        "summary": draft.get("summary", ""),
        "inspirationTrack": draft.get("inspirationTrack", "both"),
        "model": GEMINI_MODEL,
        "generatedAt": now.isoformat(),
        "sourceAudit": args.audit,
        "winners": [e["winner"] for e in craft_entries if e.get("winner")],
        "lockedUntouched": list(LOCKED_TOKENS),
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    ok_build, build_msg = verify_tsx_component(
        repo_root, tsx_path, comp_name, run_remotion_bundle=not args.skip_bundle
    )
    if not ok_build:
        print(f"[template_evolver] Build verification FAILED for {comp_name} — rolling back:\n{build_msg}")
        if tsx_path.exists():
            tsx_path.unlink()
        if meta_path.exists():
            meta_path.unlink()
        return 0

    print(f"[template_evolver] Verified {comp_name} ({build_msg}).")

    if args.dry_run or not args.open_pr:
        print(f"[template_evolver] Draft kept at {tsx_path.relative_to(repo_root)} (PR creation skipped).")
        return 0

    branch_name = f"{args.branch_prefix}{draft['slug']}-{date_tag}"
    rel_files = [
        str(tsx_path.relative_to(repo_root)),
        str(meta_path.relative_to(repo_root)),
    ]
    pr_title = f"feat(template): add {comp_name} ({draft['kind']})"
    winners_md = "\n".join(f"- {w}" for w in meta["winners"]) or "- (see audit)"
    pr_body = "\n".join(
        [
            f"Automated template proposal generated by `{GEMINI_MODEL}` from `{args.audit}`.",
            "",
            f"**Component:** `{rel_files[0]}` (`{draft['kind']}`)",
            f"**Summary:** {meta['summary']}",
            "",
            "### Inspired By",
            winners_md,
            "",
            "### Safety & Verification",
            f"- Verification: `{build_msg}`",
            "- Hard-locked untouched: `Presenter2D` (`Presenter.tsx`), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`)",
            "- Opened on a feature branch — never pushed straight to `main`.",
            "",
            "> Wire this component into `MainShort.tsx` / `MainLongform.tsx` / `BackdropStage.tsx` after visual review.",
        ]
    )
    pr_ok, pr_msg = open_pr_for_files(repo_root, branch_name, rel_files, pr_title, pr_body)
    if not pr_ok:
        print(f"[template_evolver] PR creation failed: {pr_msg}")
        return 1

    print(f"[template_evolver] Opened PR: {pr_msg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
