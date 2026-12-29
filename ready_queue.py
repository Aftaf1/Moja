#!/usr/bin/env python3
"""Quality-Gated `ready_queue/` Buffer for MojaWire (`ready_queue.py`).

Protects daily Shorts and Long-Form posting regularity WITHOUT ever lowering
quality thresholds:
  - Keeps up to 5 approved videos per format (`short` | `long`) in `ready_queue/<format>/`.
  - Admits an item ONLY when ALL quality & identity gates pass:
      * visual overall >= 90.0
      * min dimension >= 82.0 (`hookClarity`, `visualPacing`, `captionReadability`, `audioMix`, `scriptTightness`)
      * drive benchmark >= 88.0 (when required/present)
      * viral benchmark >= 88.0
      * editor_chief >= 9.2/10 with 0 hard fails & `journalismPassed == true`
      * ZERO hard identity/audio/sentence failures (`characterAltered`, `characterObscured`,
        `characterCropped`, `voiceAltered`, `identityLockFailed`, broken/missing audio,
        or truncated/incomplete narration sentences)
  - FIFO upload: scheduled slots peek the oldest valid approved item, upload it,
    and consume (remove) it ONLY after upload succeeds.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
import re
import shutil
import sys
from typing import Any

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from identity_guard import check_identity_locks

DEFAULT_QUEUE_DIR = "ready_queue"
TARGET_MIN_PER_FORMAT = 3
DEFAULT_MAX_PER_FORMAT = 5
GIT_MAX_FILE_BYTES = 45 * 1024 * 1024  # Keep git commits safely below GitHub's 50 MB warning / 100 MB limit

LOCKED_TARGET_SCORE = 90.0
LOCKED_MIN_DIM_SCORE = 82.0
LOCKED_MIN_DRIVE_SCORE = 88.0
LOCKED_MIN_VIRAL_SCORE = 88.0
LOCKED_MIN_JOURNALISM_SCORE = 9.2
QUALITY_DIMS = ("hookClarity", "visualPacing", "captionReadability", "audioMix", "scriptTightness")
IDENTITY_FAIL_FLAGS = ("characterAltered", "characterObscured", "characterCropped", "voiceAltered", "identityLockFailed")


def _normalize_format(fmt: str) -> str:
    low = str(fmt or "short").strip().lower()
    if low in ("long", "longform", "long_form"):
        return "long"
    return "short"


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


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "video").lower()).strip("-")
    return (s[:36] or "video").strip("-")


def find_truncated_sentences(storyboard: dict[str, Any] | None) -> list[str]:
    """Return any truncated/incomplete narration lines inside beats or chapters."""
    sb = storyboard if isinstance(storyboard, dict) else {}
    lines: list[tuple[str, str]] = []
    for i, b in enumerate(sb.get("beats") or []):
        if isinstance(b, dict) and str(b.get("narration") or "").strip():
            lines.append((f"beat_{i + 1}", str(b["narration"]).strip()))
    for i, c in enumerate(sb.get("chapters") or []):
        if isinstance(c, dict) and str(c.get("narration") or "").strip():
            lines.append((f"chapter_{i + 1}", str(c["narration"]).strip()))
    if not lines:
        return []
    try:
        from generate_scene_plan import _is_incomplete_sentence
    except Exception:
        return []
    bad = []
    for tag, txt in lines:
        if _is_incomplete_sentence(txt):
            bad.append(f"{tag}: '{txt[:80]}'")
    return bad


def _story_key(metadata: dict[str, Any], storyboard: dict[str, Any]) -> str:
    lead = storyboard.get("lead") if isinstance(storyboard.get("lead"), dict) else {}
    raw = (
        str(metadata.get("sourceUrl") or lead.get("url") or "").strip()
        or str(metadata.get("title") or lead.get("headline") or storyboard.get("title") or "").strip()
    )
    return re.sub(r"[^a-z0-9]", "", raw.lower())[:64]


def validate_queue_admission(
    *,
    fmt: str,
    video_path: str,
    storyboard: dict[str, Any] | None = None,
    quality_report: dict[str, Any] | None = None,
    editor_report: dict[str, Any] | None = None,
    require_drive_score: bool | None = None,
) -> dict[str, Any]:
    """Strictly verify ALL quality gates, identity locks, audio health, and sentence completeness."""
    norm_fmt = _normalize_format(fmt)
    sb = storyboard if isinstance(storyboard, dict) else {}
    qr = quality_report if isinstance(quality_report, dict) else {}
    er = editor_report if isinstance(editor_report, dict) else {}
    reasons: list[str] = []

    # 1. Video file existence & non-empty
    if not video_path or not os.path.exists(video_path) or os.path.getsize(video_path) <= 0:
        reasons.append("missing_or_empty_video_file")

    # 2. Visual quality gates (90.0 overall, 82.0 min dim, 88.0 drive, 88.0 viral)
    comp = qr.get("comparison") if isinstance(qr.get("comparison"), dict) else {}
    our_q = comp.get("ourQuality") if isinstance(comp.get("ourQuality"), dict) else {}
    our_det = qr.get("ourDetails") if isinstance(qr.get("ourDetails"), dict) else {}
    if not our_q:
        reasons.append("missing_quality_report")
    else:
        overall = float(our_q.get("overallScore") or 0.0)
        if overall < LOCKED_TARGET_SCORE:
            reasons.append(f"visual_overall_below_90:{overall:.1f}")
        for d in QUALITY_DIMS:
            dv = float(our_q.get(d) or 0.0)
            if dv < LOCKED_MIN_DIM_SCORE:
                reasons.append(f"min_dim_below_82:{d}={dv:.1f}")

        dual = qr.get("dualBenchmarks") or our_det.get("dualBenchmarks") or {}
        d_score = (dual.get("driveReference") or {}).get("score")
        v_score = (dual.get("liveViralCompetitor") or {}).get("score")
        if v_score is None:
            v_score = (dual.get("viralLongBenchmark") or {}).get("score")

        must_check_drive = (norm_fmt == "short") if require_drive_score is None else bool(require_drive_score)
        if must_check_drive or d_score is not None:
            if not isinstance(d_score, (int, float)) or float(d_score) < LOCKED_MIN_DRIVE_SCORE:
                reasons.append(f"drive_benchmark_below_88:{d_score}")
        if not isinstance(v_score, (int, float)) or float(v_score) < LOCKED_MIN_VIRAL_SCORE:
            reasons.append(f"viral_benchmark_below_88:{v_score}")

    # 3. Audio integrity hard check (broken or missing audio never enters queue)
    audio_probe = our_det.get("audioProbe") if isinstance(our_det.get("audioProbe"), dict) else {}
    if audio_probe and audio_probe.get("hasAudio") is False:
        reasons.append("broken_or_missing_audio")
    if our_det.get("audioDesyncDetected") is True:
        reasons.append("audio_desync_detected")
    if our_det.get("blueprintParityFailed") is True:
        reasons.append("blueprint_parity_failed")

    # 4. Editor-in-Chief Journalism Critic gate (>= 9.2/10, 0 hard fails)
    if not er:
        reasons.append("missing_editor_chief_report")
    else:
        j_score = float(er.get("overallScore") or 0.0)
        j_fails = list(er.get("hardFails") or [])
        if er.get("journalismPassed") is not True or j_score < LOCKED_MIN_JOURNALISM_SCORE or len(j_fails) > 0:
            reasons.append(f"editor_chief_failed:score={j_score:.2f},hardFails={len(j_fails)}")
        align = er.get("audioScriptAlignment") if isinstance(er.get("audioScriptAlignment"), dict) else {}
        if align and align.get("passed") is False:
            reasons.append("audio_script_alignment_failed")

    # 5. Locked Identity Anchors hard failures (characterAltered, Obscured, Cropped, voiceAltered)
    for flag in IDENTITY_FAIL_FLAGS:
        if our_det.get(flag) is True or er.get(flag) is True or sb.get(flag) is True:
            reasons.append(f"identity_hard_fail:{flag}")
    id_res = check_identity_locks(
        sb,
        vision_flags={
            "characterAltered": bool(our_det.get("characterAltered") or er.get("characterAltered")),
            "characterObscured": bool(our_det.get("characterObscured") or er.get("characterObscured")),
            "characterCropped": bool(our_det.get("characterCropped") or er.get("characterCropped")),
            "voiceAltered": bool(our_det.get("voiceAltered") or er.get("voiceAltered")),
        },
    )
    if not id_res["passed"]:
        for v in id_res["violations"]:
            tag = f"identity_lock:{v}"
            if tag not in reasons:
                reasons.append(tag)

    # 6. Truncated / incomplete sentences hard fail
    trunc = find_truncated_sentences(sb)
    if trunc:
        reasons.append(f"truncated_sentences:{'; '.join(trunc[:3])}")

    return {
        "approved": len(reasons) == 0,
        "format": norm_fmt,
        "reasons": reasons,
        "scores": {
            "visualOverall": float(our_q.get("overallScore") or 0.0) if our_q else None,
            "driveScore": ((qr.get("dualBenchmarks") or our_det.get("dualBenchmarks") or {}).get("driveReference") or {}).get("score"),
            "viralScore": (
                ((qr.get("dualBenchmarks") or our_det.get("dualBenchmarks") or {}).get("liveViralCompetitor") or {}).get("score")
                or ((qr.get("dualBenchmarks") or our_det.get("dualBenchmarks") or {}).get("viralLongBenchmark") or {}).get("score")
            ),
            "journalismScore": float(er.get("overallScore") or 0.0) if er else None,
        },
    }


def _list_raw_entries(queue_dir: str, fmt: str) -> list[dict[str, Any]]:
    norm_fmt = _normalize_format(fmt)
    base = os.path.join(queue_dir, norm_fmt)
    if not os.path.isdir(base):
        return []
    items = []
    for name in sorted(os.listdir(base)):
        entry_dir = os.path.join(base, name)
        entry_json = os.path.join(entry_dir, "entry.json")
        if not os.path.isdir(entry_dir) or not os.path.exists(entry_json):
            continue
        meta = _load_json(entry_json, {})
        if not isinstance(meta, dict):
            continue
        meta["entryDir"] = entry_dir
        meta["id"] = meta.get("id") or name
        items.append(meta)
    items.sort(key=lambda x: (str(x.get("enqueuedAt") or ""), str(x.get("id") or "")))
    return items


def enqueue_approved_video(
    *,
    queue_dir: str = DEFAULT_QUEUE_DIR,
    fmt: str,
    video_path: str,
    metadata_path: str,
    storyboard_path: str,
    quality_report_path: str,
    editor_report_path: str,
    thumbnail_path: str = "",
    max_per_format: int = DEFAULT_MAX_PER_FORMAT,
    artifact_name: str = "",
    require_drive_score: bool | None = None,
) -> dict[str, Any]:
    """Validate ALL gates and, if approved, enqueue a copy into `ready_queue/<format>/`."""
    norm_fmt = _normalize_format(fmt)
    sb = _load_json(storyboard_path, {})
    meta = _load_json(metadata_path, {})
    qr = _load_json(quality_report_path, {})
    er = _load_json(editor_report_path, {})

    verdict = validate_queue_admission(
        fmt=norm_fmt,
        video_path=video_path,
        storyboard=sb,
        quality_report=qr,
        editor_report=er,
        require_drive_score=require_drive_score,
    )
    if not verdict["approved"]:
        return {
            "enqueued": False,
            "format": norm_fmt,
            "reasons": verdict["reasons"],
            "queueCount": len(_list_raw_entries(queue_dir, norm_fmt)),
        }

    existing = _list_raw_entries(queue_dir, norm_fmt)
    key = _story_key(meta, sb)
    if key and any(item.get("storyKey") == key for item in existing):
        return {
            "enqueued": False,
            "format": norm_fmt,
            "reasons": ["duplicate_story_already_queued"],
            "queueCount": len(existing),
        }

    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    item_id = f"{now.strftime('%Y%m%dT%H%M%SZ')}_{_slugify(meta.get('title') or sb.get('title') or norm_fmt)}"
    target_dir = os.path.join(queue_dir, norm_fmt, item_id)
    os.makedirs(target_dir, exist_ok=True)

    video_size = os.path.getsize(video_path)
    git_safe_video = video_size <= GIT_MAX_FILE_BYTES
    dst_video = os.path.join(target_dir, "video.mp4")
    shutil.copy2(video_path, dst_video)
    shutil.copy2(metadata_path, os.path.join(target_dir, "metadata.json"))
    shutil.copy2(storyboard_path, os.path.join(target_dir, "storyboard.json"))
    _save_json(os.path.join(target_dir, "quality_report.json"), qr)
    _save_json(os.path.join(target_dir, "editor_report.json"), er)

    has_thumb = bool(thumbnail_path and os.path.exists(thumbnail_path))
    if has_thumb:
        shutil.copy2(thumbnail_path, os.path.join(target_dir, "thumbnail.jpg"))

    entry = {
        "id": item_id,
        "format": norm_fmt,
        "enqueuedAt": now_iso,
        "title": str(meta.get("title") or sb.get("title") or "MojaWire Update"),
        "sourceUrl": str(meta.get("sourceUrl") or (sb.get("lead") or {}).get("url") or ""),
        "storyKey": key,
        "scores": verdict["scores"],
        "videoBytes": video_size,
        "gitSafeVideo": git_safe_video,
        "hasThumbnail": has_thumb,
        "artifactName": artifact_name,
        "approved": True,
    }
    _save_json(os.path.join(target_dir, "entry.json"), entry)

    # Cap buffer cleanly at max_per_format (default 5)
    cap = max(1, int(max_per_format))
    after = _list_raw_entries(queue_dir, norm_fmt)
    pruned = []
    while len(after) > cap:
        oldest = after.pop(0)
        shutil.rmtree(oldest["entryDir"], ignore_errors=True)
        pruned.append(oldest["id"])

    return {
        "enqueued": True,
        "format": norm_fmt,
        "id": item_id,
        "entryDir": target_dir,
        "gitSafeVideo": git_safe_video,
        "scores": verdict["scores"],
        "queueCount": len(after),
        "pruned": pruned,
    }


def peek_oldest_approved(queue_dir: str = DEFAULT_QUEUE_DIR, fmt: str = "short") -> dict[str, Any]:
    """Return the oldest approved entry that STILL passes all hard checks (never auto-deletes on peek)."""
    norm_fmt = _normalize_format(fmt)
    entries = _list_raw_entries(queue_dir, norm_fmt)
    for item in entries:
        ed = item["entryDir"]
        vp = os.path.join(ed, "video.mp4")
        mp = os.path.join(ed, "metadata.json")
        sp = os.path.join(ed, "storyboard.json")
        tp = os.path.join(ed, "thumbnail.jpg")
        qr = _load_json(os.path.join(ed, "quality_report.json"), {})
        er = _load_json(os.path.join(ed, "editor_report.json"), {})
        sb = _load_json(sp, {})
        verdict = validate_queue_admission(fmt=norm_fmt, video_path=vp, storyboard=sb, quality_report=qr, editor_report=er)
        if verdict["approved"] and os.path.exists(mp) and os.path.exists(sp):
            return {
                "found": True,
                "format": norm_fmt,
                "id": item["id"],
                "entryDir": ed,
                "videoPath": vp,
                "metadataPath": mp,
                "storyboardPath": sp,
                "thumbnailPath": tp if os.path.exists(tp) else "",
                "title": item.get("title", ""),
                "enqueuedAt": item.get("enqueuedAt", ""),
                "scores": item.get("scores") or verdict["scores"],
                "queueCount": len(entries),
            }
    return {"found": False, "format": norm_fmt, "queueCount": len(entries)}


def consume_entry(entry_dir: str) -> bool:
    """Remove an entry directory ONLY after successful upload."""
    if not entry_dir or not os.path.isdir(entry_dir):
        return False
    shutil.rmtree(entry_dir, ignore_errors=False)
    return True


def queue_status(queue_dir: str = DEFAULT_QUEUE_DIR) -> dict[str, Any]:
    s_items = _list_raw_entries(queue_dir, "short")
    l_items = _list_raw_entries(queue_dir, "long")
    return {
        "targetRange": [TARGET_MIN_PER_FORMAT, DEFAULT_MAX_PER_FORMAT],
        "short": {"count": len(s_items), "ids": [x["id"] for x in s_items]},
        "long": {"count": len(l_items), "ids": [x["id"] for x in l_items]},
    }


def _write_gh_output(kv: dict[str, Any]) -> None:
    out = os.environ.get("GITHUB_OUTPUT")
    if not out:
        return
    with open(out, "a", encoding="utf-8") as f:
        for k, v in kv.items():
            f.write(f"{k}={v}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Quality-gated ready_queue/ buffer manager.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_enq = sub.add_parser("enqueue")
    p_enq.add_argument("--queue-dir", default=DEFAULT_QUEUE_DIR)
    p_enq.add_argument("--format", dest="fmt", choices=["short", "long", "longform"], required=True)
    p_enq.add_argument("--video", required=True)
    p_enq.add_argument("--metadata", required=True)
    p_enq.add_argument("--storyboard", required=True)
    p_enq.add_argument("--quality-report", required=True)
    p_enq.add_argument("--editor-report", required=True)
    p_enq.add_argument("--thumbnail", default="")
    p_enq.add_argument("--artifact-name", default="")
    p_enq.add_argument("--max-per-format", type=int, default=DEFAULT_MAX_PER_FORMAT)

    p_peek = sub.add_parser("peek")
    p_peek.add_argument("--queue-dir", default=DEFAULT_QUEUE_DIR)
    p_peek.add_argument("--format", dest="fmt", choices=["short", "long", "longform"], required=True)

    p_con = sub.add_parser("consume")
    p_con.add_argument("--entry-dir", required=True)

    p_st = sub.add_parser("status")
    p_st.add_argument("--queue-dir", default=DEFAULT_QUEUE_DIR)

    args = parser.parse_args()
    if args.cmd == "enqueue":
        res = enqueue_approved_video(
            queue_dir=args.queue_dir,
            fmt=args.fmt,
            video_path=args.video,
            metadata_path=args.metadata,
            storyboard_path=args.storyboard,
            quality_report_path=args.quality_report,
            editor_report_path=args.editor_report,
            thumbnail_path=args.thumbnail,
            max_per_format=args.max_per_format,
            artifact_name=args.artifact_name,
        )
        _write_gh_output({"enqueued": str(res["enqueued"]).lower(), "queue_count": res["queueCount"]})
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "peek":
        res = peek_oldest_approved(args.queue_dir, args.fmt)
        _write_gh_output(
            {
                "has_item": str(res["found"]).lower(),
                "entry_dir": res.get("entryDir", ""),
                "video_path": res.get("videoPath", ""),
                "metadata_path": res.get("metadataPath", ""),
                "storyboard_path": res.get("storyboardPath", ""),
                "thumbnail_path": res.get("thumbnailPath", ""),
                "title": res.get("title", "").replace("\n", " "),
                "queue_count": res["queueCount"],
            }
        )
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "consume":
        ok = consume_entry(args.entry_dir)
        print(json.dumps({"consumed": ok, "entryDir": args.entry_dir}))
        return 0
    st = queue_status(args.queue_dir)
    print(json.dumps(st, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
