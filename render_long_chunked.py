#!/usr/bin/env python3
"""Chunked 16:9 Long-Form Remotion Renderer (`render_long_chunked.py`).

Splits `MainLong` (`1920x1080`) renders into chapter/scene chunks, invokes
`remotion/render.mjs --composition=MainLong --frames=START-END`, concatenates
chunks seamlessly via `ffmpeg -f concat`, and cleans up temporary `/tmp` chunk
artifacts in `finally:` so GitHub Actions never times out or hits Chrome OOM.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import tempfile
from typing import Any


def build_longform_chunk_plan(
    storyboard: dict[str, Any],
    *,
    fps: int = 30,
    chunk_max_sec: float = 75.0,
) -> list[dict[str, Any]]:
    """Return contiguous, non-overlapping frame chunks aligned to chapters/scenes."""
    fps = max(1, int(fps))
    max_sec = max(10.0, float(chunk_max_sec))
    total_sec = float(storyboard.get("durationSeconds") or 0.0)
    chapters = [c for c in (storyboard.get("chapters") or []) if isinstance(c, dict)]

    if total_sec <= 0 and chapters:
        total_sec = max(float(c.get("endSec") or 0.0) for c in chapters)
    total_sec = max(1.0, total_sec)
    total_frames = max(fps, int(round(total_sec * fps)))

    # Build base spans from chapters (or uniform slices if no chapters exist)
    spans: list[tuple[str, float, float]] = []
    if chapters:
        for idx, ch in enumerate(sorted(chapters, key=lambda x: float(x.get("startSec") or 0.0))):
            cid = str(ch.get("id") or f"ch_{idx + 1}")
            s = max(0.0, float(ch.get("startSec") or 0.0))
            e = min(total_sec, float(ch.get("endSec") or total_sec))
            if e <= s:
                continue
            spans.append((cid, s, e))
    if not spans:
        spans = [("scene", 0.0, total_sec)]

    # Subdivide any single span longer than `chunk_max_sec` evenly
    raw_chunks: list[tuple[str, float, float]] = []
    for cid, s, e in spans:
        dur = e - s
        n_parts = max(1, int(math.ceil(dur / max_sec)))
        part_dur = dur / float(n_parts)
        for p in range(n_parts):
            p_s = s + p * part_dur
            p_e = e if p == n_parts - 1 else (s + (p + 1) * part_dur)
            label = cid if n_parts == 1 else f"{cid}_part{p + 1}"
            raw_chunks.append((label, p_s, p_e))

    # Convert to contiguous, gap-free, non-overlapping integer frame ranges covering [0, total_frames - 1]
    chunks: list[dict[str, Any]] = []
    cursor_frame = 0
    for idx, (label, s, e) in enumerate(raw_chunks):
        end_frame = total_frames - 1 if idx == len(raw_chunks) - 1 else max(cursor_frame, min(total_frames - 1, int(round(e * fps)) - 1))
        if cursor_frame > total_frames - 1:
            break
        start_frame = cursor_frame
        end_frame = max(start_frame, end_frame)
        chunks.append(
            {
                "index": idx,
                "label": label,
                "startFrame": start_frame,
                "endFrame": end_frame,
                "frameCount": end_frame - start_frame + 1,
                "startSec": round(start_frame / float(fps), 3),
                "endSec": round((end_frame + 1) / float(fps), 3),
            }
        )
        cursor_frame = end_frame + 1
    return chunks


def concat_chunks_with_ffmpeg(
    chunk_paths: list[str],
    output_path: str,
    *,
    audio_path: str = "",
) -> str:
    """Concatenate MP4 chunks using ffmpeg concat demuxer without re-encoding video."""
    valid = [p for p in chunk_paths if p and os.path.exists(p)]
    if not valid:
        raise RuntimeError("No rendered chunk files available to concatenate.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH.")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    fd, list_path = tempfile.mkstemp(prefix="moja_concat_", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as lf:
            for cp in valid:
                safe = os.path.abspath(cp).replace("'", "'\\''")
                lf.write(f"file '{safe}'\n")
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_path]
        if audio_path and os.path.exists(audio_path):
            cmd.extend(["-i", audio_path, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-shortest"])
        else:
            cmd.extend(["-c", "copy"])
        cmd.append(output_path)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg concat failed ({proc.returncode}): {(proc.stderr or '')[-400:]}")
        return os.path.abspath(output_path)
    finally:
        if os.path.exists(list_path):
            try:
                os.remove(list_path)
            except OSError:
                pass


def render_longform_chunks(
    props_path: str,
    output_path: str,
    *,
    composition: str = "MainLong",
    fps: int = 30,
    chunk_max_sec: float = 75.0,
    gl: str = "angle",
    remotion_dir: str = "remotion",
    audio_path: str = "",
) -> dict[str, Any]:
    """Render each long-form chunk sequentially with `/tmp` cleanup between chunks and at exit."""
    with open(props_path, "r", encoding="utf-8") as f:
        sb = json.load(f)
    plan = build_longform_chunk_plan(sb, fps=fps, chunk_max_sec=chunk_max_sec)
    tmp_dir = tempfile.mkdtemp(prefix="moja_long_chunks_")
    chunk_files: list[str] = []
    try:
        for ch in plan:
            out_chunk = os.path.join(tmp_dir, f"chunk_{ch['index']:03d}_{ch['label']}.mp4")
            cmd = [
                "node",
                "render.mjs",
                f"--composition={composition}",
                f"--props={os.path.abspath(props_path)}",
                f"--output={out_chunk}",
                f"--frames={ch['startFrame']}-{ch['endFrame']}",
                f"--gl={gl}",
            ]
            subprocess.run(cmd, cwd=remotion_dir, check=True, timeout=600)
            chunk_files.append(out_chunk)
            # Best-effort cleanup of stale Chrome /tmp crash dumps between chunks
            for stale in os.listdir(tempfile.gettempdir()):
                if stale.startswith("remotion-v4-assets") or stale.startswith("puppeteer_dev_chrome_profile"):
                    stale_path = os.path.join(tempfile.gettempdir(), stale)
                    try:
                        if os.path.isdir(stale_path):
                            shutil.rmtree(stale_path, ignore_errors=True)
                    except OSError:
                        pass
        final_out = concat_chunks_with_ffmpeg(chunk_files, output_path, audio_path=audio_path)
        return {"output": final_out, "chunkCount": len(plan), "chunks": plan, "cleanedTmpDir": True}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Chunked 16:9 Remotion renderer + ffmpeg concat.")
    parser.add_argument("--props", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--composition", default="MainLong")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--chunk-max-sec", type=float, default=75.0)
    parser.add_argument("--gl", default="angle")
    parser.add_argument("--remotion-dir", default="remotion")
    parser.add_argument("--audio", default="")
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()

    if args.plan_only:
        with open(args.props, "r", encoding="utf-8") as f:
            sb = json.load(f)
        plan = build_longform_chunk_plan(sb, fps=args.fps, chunk_max_sec=args.chunk_max_sec)
        print(json.dumps({"chunkCount": len(plan), "chunks": plan}, indent=2))
        return 0

    res = render_longform_chunks(
        args.props,
        args.output,
        composition=args.composition,
        fps=args.fps,
        chunk_max_sec=args.chunk_max_sec,
        gl=args.gl,
        remotion_dir=args.remotion_dir,
        audio_path=args.audio,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
