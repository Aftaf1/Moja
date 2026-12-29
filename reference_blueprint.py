#!/usr/bin/env python3
"""Reference Blueprint Extractor (`reference_blueprint.py`).

Extracts measurable structural, visual, and pacing JSON blueprints from real MP4
videos using OpenCV, Pillow, NumPy, and ffmpeg/ffprobe:
  - `cut_timestamps` & `cuts_per_min` (scene-change detection)
  - `avg_shot_duration_sec`
  - `dominant_palette` (exact `#rrggbb` hex codes + per-second `contrast_curve`)
  - `motion_energy_curve` (frame-to-frame motion intensity per second)

Used for:
  - Selected Drive reference MP4 -> `drive_blueprint.json`
  - Selected live viral/competitor MP4 -> `viral_blueprint.json`
  - Rendered MojaWire Short MP4 -> programmatic side-by-side diff gate
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any


SCHEMA_VERSION = 1
MIN_CUT_GAP_SEC = 0.35
DEFAULT_HARD_CUT_DIFF = 28.0
DEFAULT_HIST_CUT_DIST = 0.42
DEFAULT_HIST_PIXEL_FLOOR = 16.0


def _to_hex(rgb: tuple[int, int, int] | list[int]) -> str:
    r = max(0, min(255, int(rgb[0])))
    g = max(0, min(255, int(rgb[1])))
    b = max(0, min(255, int(rgb[2])))
    return f"#{r:02x}{g:02x}{b:02x}"


def _hex_to_rgb(hx: str) -> tuple[int, int, int] | None:
    s = str(hx or "").strip().lstrip("#")
    if len(s) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return None
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _rgb_luminance(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _rgb_saturation(rgb: tuple[int, int, int]) -> float:
    mx = max(rgb)
    mn = min(rgb)
    if mx <= 0:
        return 0.0
    return (mx - mn) / float(mx)


def _probe_video_meta(video_path: str) -> dict[str, float]:
    dur = 0.0
    fps = 0.0
    ffprobe = shutil.which("ffprobe")
    if ffprobe and video_path and os.path.exists(video_path):
        try:
            out = subprocess.check_output(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=r_frame_rate,duration:format=duration",
                    "-of",
                    "json",
                    video_path,
                ],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
            data = json.loads(out or "{}")
            fmt_dur = (data.get("format") or {}).get("duration")
            if fmt_dur not in (None, "N/A", ""):
                dur = float(fmt_dur)
            streams = data.get("streams") or []
            if streams:
                s0 = streams[0]
                if dur <= 0 and s0.get("duration") not in (None, "N/A", ""):
                    dur = float(s0["duration"])
                fr = str(s0.get("r_frame_rate") or "")
                if "/" in fr:
                    num, den = fr.split("/", 1)
                    if float(den) > 0:
                        fps = float(num) / float(den)
                elif fr:
                    fps = float(fr)
        except Exception:
            pass
    return {"duration_sec": max(0.0, dur), "fps": max(0.0, fps)}


def _ffmpeg_scene_cuts(video_path: str, threshold: float = 0.30, max_sec: float | None = None) -> list[float]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not video_path or not os.path.exists(video_path):
        return []
    cmd = [ffmpeg, "-i", video_path]
    if max_sec and max_sec > 0:
        cmd.extend(["-t", f"{max_sec:.2f}"])
    cmd.extend(["-vf", f"select='gt(scene,{threshold:.2f})',showinfo", "-f", "null", "-"])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        raw_ts = [float(m) for m in re.findall(r"pts_time:([0-9]+(?:\.[0-9]+)?)", proc.stderr or "")]
        dedup: list[float] = []
        for ts in sorted(raw_ts):
            if ts < 0.1:
                continue
            if not dedup or (ts - dedup[-1]) >= MIN_CUT_GAP_SEC:
                dedup.append(round(ts, 3))
        return dedup
    except Exception:
        return []


def _extract_palette_and_roles(rgb_samples: list[Any], num_colors: int = 5) -> tuple[list[str], str, str, str]:
    """Quantize sampled RGB frames via Pillow into exact dominant hex codes + accent/bg picks."""
    if not rgb_samples:
        return ["#0f172a", "#38bdf8", "#facc15"], "#38bdf8", "#facc15", "#0f172a"
    try:
        import numpy as np
        from PIL import Image

        # Stack sampled frames vertically into one mosaic strip for global quantization
        strip = np.vstack(rgb_samples)
        img = Image.fromarray(strip.astype("uint8"), mode="RGB")
        quant = img.quantize(colors=max(3, min(8, num_colors)), method=2).convert("RGB")
        color_counts = quant.getcolors(max(1000, strip.shape[0] * strip.shape[1])) or []
        color_counts.sort(key=lambda pair: -pair[0])
        rgbs = [rgb for _, rgb in color_counts[:num_colors]]
    except Exception:
        rgbs = [(15, 23, 42), (56, 189, 248), (250, 204, 21)]

    hex_codes: list[str] = []
    for rgb in rgbs:
        hx = _to_hex(rgb)
        if hx not in hex_codes:
            hex_codes.append(hx)
    if not hex_codes:
        hex_codes = ["#0f172a", "#38bdf8", "#facc15"]

    # Background = darkest color; primary/secondary = most vibrant distinct accents
    sorted_by_lum = sorted(rgbs, key=_rgb_luminance)
    bg_hex = _to_hex(sorted_by_lum[0]) if sorted_by_lum else hex_codes[0]

    accent_ranked = sorted(
        rgbs,
        key=lambda rgb: (
            _rgb_saturation(rgb) * (0.5 + 0.5 * min(1.0, _rgb_luminance(rgb) / 180.0)),
            _rgb_luminance(rgb),
        ),
        reverse=True,
    )
    primary_hex = _to_hex(accent_ranked[0]) if accent_ranked else hex_codes[0]
    secondary_hex = primary_hex
    for rgb in accent_ranked[1:]:
        cand = _to_hex(rgb)
        if cand != primary_hex and cand != bg_hex:
            secondary_hex = cand
            break
    if secondary_hex == primary_hex:
        for hx in hex_codes:
            if hx != primary_hex:
                secondary_hex = hx
                break
    return hex_codes, primary_hex, secondary_hex, bg_hex


def _shot_durations_from_cuts(cut_timestamps: list[float], duration_sec: float) -> list[float]:
    if duration_sec <= 0:
        return []
    bounds = [0.0] + [t for t in sorted(cut_timestamps) if 0.05 < t < duration_sec - 0.05] + [duration_sec]
    return [round(bounds[i + 1] - bounds[i], 3) for i in range(len(bounds) - 1) if bounds[i + 1] > bounds[i]]


def _empty_blueprint(video_path: str, role: str, reason: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": role,
        "source_path": os.path.basename(video_path) if video_path else "",
        "available": False,
        "error": reason,
        "duration_sec": 0.0,
        "fps": 0.0,
        "cut_timestamps": [],
        "cut_count": 0,
        "cuts_per_min": 0.0,
        "avg_shot_duration_sec": 0.0,
        "dominant_palette": {
            "hex_codes": [],
            "primary_hex": "",
            "secondary_hex": "",
            "background_hex": "",
            "contrast_curve": [],
            "contrast_summary": {
                "avg_luma": 0.0,
                "avg_contrast_std": 0.0,
                "peak_contrast_std": 0.0,
                "min_contrast_std": 0.0,
            },
        },
        "motion_energy_curve": [],
        "motion_summary": {
            "avg_energy": 0.0,
            "peak_energy": 0.0,
            "min_energy": 0.0,
            "energy_std": 0.0,
        },
        "recommended_pacing": {
            "target_cuts_per_min": 0.0,
            "target_shot_duration_sec": 0.0,
            "hard_cut_ratio": 0.0,
            "hook_energy_0_2s": 0.0,
        },
        "extraction_method": "unavailable",
    }


def extract_reference_blueprint(
    video_path: str,
    *,
    role: str = "reference",
    output_path: str | None = None,
    max_sec: float | None = None,
    sample_fps: float = 12.0,
) -> dict[str, Any]:
    """Extract measurable scene cuts, shot duration, dominant palette/contrast curve, and motion energy curve."""
    if not video_path or not os.path.exists(video_path):
        bp = _empty_blueprint(video_path, role, "missing_video_file")
        if output_path:
            save_blueprint(bp, output_path)
        return bp

    probe = _probe_video_meta(video_path)
    cut_timestamps: list[float] = []
    motion_buckets: dict[int, list[float]] = {}
    contrast_buckets: dict[int, list[tuple[float, float, float]]] = {}
    palette_samples: list[Any] = []
    last_palette_sec = -1
    duration_sec = probe["duration_sec"]
    fps = probe["fps"]
    extraction_method = "opencv_hsv_scene"

    try:
        import cv2
        import numpy as np

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError("cv2_open_failed")
        cap_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0 and cap_fps > 0:
            fps = cap_fps
        eff_fps = fps if fps > 0 else 30.0
        total_frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        if duration_sec <= 0 and total_frames > 0:
            duration_sec = total_frames / eff_fps
        frame_step = max(1, int(round(eff_fps / max(1.0, sample_fps))))

        prev_gray = None
        prev_hist = None
        frame_idx = 0
        last_sec_seen = 0.0
        while True:
            ok, bgr = cap.read()
            if not ok or bgr is None:
                break
            ts = frame_idx / eff_fps
            if max_sec and max_sec > 0 and ts > max_sec:
                break
            last_sec_seen = ts
            if frame_idx % frame_step != 0:
                frame_idx += 1
                continue

            h, w = bgr.shape[:2]
            tw = 160
            th = max(60, int(round((h / max(1.0, w)) * tw)))
            small_bgr = cv2.resize(bgr, (tw, th), interpolation=cv2.INTER_AREA)
            small_rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)
            gray = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

            sec_bin = int(math.floor(ts))
            mean_luma = float(np.mean(gray))
            contrast_std = float(np.std(gray))
            dyn_range = float(np.percentile(gray, 95) - np.percentile(gray, 5))
            contrast_buckets.setdefault(sec_bin, []).append((mean_luma, contrast_std, dyn_range))

            if sec_bin != last_palette_sec and len(palette_samples) < 16:
                palette_samples.append(cv2.resize(small_rgb, (96, 54), interpolation=cv2.INTER_AREA))
                last_palette_sec = sec_bin

            if prev_gray is not None and prev_hist is not None:
                abs_diff = float(np.mean(cv2.absdiff(gray, prev_gray)))
                hist_dist = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA))
                # Normalize motion energy smoothly onto 0..100 scale (frame diff of ~64 ~= 100)
                energy = min(100.0, round(abs_diff * 1.56, 2))
                motion_buckets.setdefault(sec_bin, []).append(energy)

                is_cut = (abs_diff >= DEFAULT_HARD_CUT_DIFF) or (
                    hist_dist >= DEFAULT_HIST_CUT_DIST and abs_diff >= DEFAULT_HIST_PIXEL_FLOOR
                )
                if is_cut and ts >= 0.12 and (not cut_timestamps or (ts - cut_timestamps[-1]) >= MIN_CUT_GAP_SEC):
                    cut_timestamps.append(round(ts, 3))
            else:
                motion_buckets.setdefault(sec_bin, [])

            prev_gray = gray
            prev_hist = hist
            frame_idx += 1

        cap.release()
        if duration_sec <= 0 and last_sec_seen > 0:
            duration_sec = last_sec_seen + (1.0 / eff_fps)
        if max_sec and max_sec > 0:
            duration_sec = min(duration_sec, float(max_sec))
        if frame_idx == 0:
            raise RuntimeError("cv2_zero_frames")
    except Exception:
        # Fallback cleanly to ffmpeg scene detection if OpenCV fails to decode
        extraction_method = "ffmpeg_scene"
        cut_timestamps = _ffmpeg_scene_cuts(video_path, max_sec=max_sec)
        if max_sec and max_sec > 0 and duration_sec > 0:
            duration_sec = min(duration_sec, float(max_sec))

    # Optionally union ffmpeg cuts when OpenCV found 0 on high-contrast compressed clips?
    # Keep OpenCV primary so synthetic/rendered hard cuts match real pixel diffs accurately.
    duration_sec = round(max(0.0, duration_sec), 3)
    cut_count = len(cut_timestamps)
    cuts_per_min = round((cut_count / max(1.0, duration_sec)) * 60.0, 2) if duration_sec > 0 else 0.0
    shot_durs = _shot_durations_from_cuts(cut_timestamps, duration_sec)
    avg_shot_sec = round(sum(shot_durs) / len(shot_durs), 3) if shot_durs else round(duration_sec, 3)

    hex_codes, primary_hex, secondary_hex, bg_hex = _extract_palette_and_roles(palette_samples, num_colors=5)

    contrast_curve = []
    for sec in sorted(contrast_buckets):
        rows = contrast_buckets[sec]
        if not rows:
            continue
        contrast_curve.append(
            {
                "sec": int(sec),
                "mean_luma": round(sum(r[0] for r in rows) / len(rows), 2),
                "contrast_std": round(sum(r[1] for r in rows) / len(rows), 2),
                "dynamic_range": round(sum(r[2] for r in rows) / len(rows), 2),
            }
        )
    c_stds = [c["contrast_std"] for c in contrast_curve]
    c_lumas = [c["mean_luma"] for c in contrast_curve]
    contrast_summary = {
        "avg_luma": round(sum(c_lumas) / len(c_lumas), 2) if c_lumas else 0.0,
        "avg_contrast_std": round(sum(c_stds) / len(c_stds), 2) if c_stds else 0.0,
        "peak_contrast_std": round(max(c_stds), 2) if c_stds else 0.0,
        "min_contrast_std": round(min(c_stds), 2) if c_stds else 0.0,
    }

    motion_energy_curve = []
    for sec in sorted(motion_buckets):
        vals = motion_buckets[sec]
        avg_e = (sum(vals) / len(vals)) if vals else 0.0
        peak_e = max(vals) if vals else 0.0
        motion_energy_curve.append(
            {
                "sec": int(sec),
                "motion_energy": round(avg_e, 2),
                "peak_delta": round(peak_e, 2),
            }
        )
    m_vals = [m["motion_energy"] for m in motion_energy_curve]
    if m_vals:
        m_mean = sum(m_vals) / len(m_vals)
        m_var = sum((v - m_mean) ** 2 for v in m_vals) / len(m_vals)
        motion_summary = {
            "avg_energy": round(m_mean, 2),
            "peak_energy": round(max(m_vals), 2),
            "min_energy": round(min(m_vals), 2),
            "energy_std": round(math.sqrt(m_var), 2),
        }
    else:
        motion_summary = {"avg_energy": 0.0, "peak_energy": 0.0, "min_energy": 0.0, "energy_std": 0.0}

    hook_vals = [m["motion_energy"] for m in motion_energy_curve if m["sec"] < 2]
    hook_energy = round(sum(hook_vals) / len(hook_vals), 2) if hook_vals else motion_summary["avg_energy"]
    target_cpm = max(18.0, min(48.0, cuts_per_min if cuts_per_min >= 10.0 else 24.0))
    target_shot = round(60.0 / target_cpm, 2)

    blueprint = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": role,
        "source_path": os.path.basename(video_path),
        "available": True,
        "error": "",
        "duration_sec": duration_sec,
        "fps": round(fps, 3),
        "cut_timestamps": cut_timestamps,
        "cut_count": cut_count,
        "cuts_per_min": cuts_per_min,
        "avg_shot_duration_sec": avg_shot_sec,
        "dominant_palette": {
            "hex_codes": hex_codes,
            "primary_hex": primary_hex,
            "secondary_hex": secondary_hex,
            "background_hex": bg_hex,
            "contrast_curve": contrast_curve,
            "contrast_summary": contrast_summary,
        },
        "motion_energy_curve": motion_energy_curve,
        "motion_summary": motion_summary,
        "recommended_pacing": {
            "target_cuts_per_min": round(target_cpm, 1),
            "target_shot_duration_sec": target_shot,
            "hard_cut_ratio": 1.0 if cuts_per_min >= 14.0 else 0.75,
            "hook_energy_0_2s": hook_energy,
        },
        "extraction_method": extraction_method,
    }
    if output_path:
        save_blueprint(blueprint, output_path)
    return blueprint


def save_blueprint(blueprint: dict[str, Any], output_path: str) -> str:
    parent = os.path.dirname(os.path.abspath(output_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(blueprint, f, indent=2)
        f.write("\n")
    return os.path.abspath(output_path)


def load_blueprint(path: str) -> dict[str, Any]:
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _palette_overlap_score(hex_a: list[str], hex_b: list[str]) -> float:
    rgbs_a = [c for c in (_hex_to_rgb(x) for x in hex_a) if c is not None]
    rgbs_b = [c for c in (_hex_to_rgb(x) for x in hex_b) if c is not None]
    if not rgbs_a or not rgbs_b:
        return 0.0
    max_dist = math.sqrt(3 * (255 ** 2))
    sims = []
    for ra in rgbs_a:
        best_d = min(
            math.sqrt((ra[0] - rb[0]) ** 2 + (ra[1] - rb[1]) ** 2 + (ra[2] - rb[2]) ** 2)
            for rb in rgbs_b
        )
        sims.append(max(0.0, 1.0 - best_d / max_dist) * 100.0)
    return round(sum(sims) / len(sims), 1)


def compare_blueprint_parity(
    rendered_bp: dict[str, Any] | None,
    ref_bp: dict[str, Any] | None,
    *,
    label: str = "drive",
) -> dict[str, Any]:
    """Compare rendered MP4 blueprint against a single reference blueprint (Drive OR viral)."""
    ren = rendered_bp if isinstance(rendered_bp, dict) else {}
    ref = ref_bp if isinstance(ref_bp, dict) else {}
    if not ren.get("available") or not ref.get("available"):
        return {
            "label": label,
            "status": "unavailable",
            "parity_passed": True,
            "hard_cap_triggered": False,
            "reasons": [],
            "cuts_per_min_rendered": float(ren.get("cuts_per_min") or 0.0),
            "cuts_per_min_ref": float(ref.get("cuts_per_min") or 0.0),
            "cuts_per_min_ratio": None,
            "avg_shot_duration_rendered": float(ren.get("avg_shot_duration_sec") or 0.0),
            "avg_shot_duration_ref": float(ref.get("avg_shot_duration_sec") or 0.0),
            "shot_duration_delta_sec": None,
            "motion_energy_rendered": float((ren.get("motion_summary") or {}).get("avg_energy") or 0.0),
            "motion_energy_ref": float((ref.get("motion_summary") or {}).get("avg_energy") or 0.0),
            "motion_energy_ratio": None,
            "contrast_std_rendered": float(((ren.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0),
            "contrast_std_ref": float(((ref.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0),
            "palette_overlap_score": 0.0,
        }

    ren_cpm = float(ren.get("cuts_per_min") or 0.0)
    ref_cpm = float(ref.get("cuts_per_min") or 0.0)
    ren_shot = float(ren.get("avg_shot_duration_sec") or 0.0)
    ref_shot = float(ref.get("avg_shot_duration_sec") or 0.0)
    ren_mot = float((ren.get("motion_summary") or {}).get("avg_energy") or 0.0)
    ref_mot = float((ref.get("motion_summary") or {}).get("avg_energy") or 0.0)
    ren_cstd = float(((ren.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0)
    ref_cstd = float(((ref.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0)
    ren_hex = list((ren.get("dominant_palette") or {}).get("hex_codes") or [])
    ref_hex = list((ref.get("dominant_palette") or {}).get("hex_codes") or [])

    cpm_ratio = round(ren_cpm / ref_cpm, 3) if ref_cpm > 0 else None
    mot_ratio = round(ren_mot / ref_mot, 3) if ref_mot > 0 else None
    shot_delta = round(ren_shot - ref_shot, 3) if ref_shot > 0 else None
    pal_overlap = _palette_overlap_score(ren_hex, ref_hex)

    reasons: list[str] = []
    if ref_cpm >= 10.0 and ren_cpm < 10.0:
        reasons.append(f"{label}_cuts_per_min_mismatch:{ren_cpm:.1f}<10.0_vs_ref_{ref_cpm:.1f}")
    elif ref_cpm >= 18.0 and ren_cpm < ref_cpm * 0.45:
        reasons.append(f"{label}_cuts_density_below_45pct:{ren_cpm:.1f}_vs_ref_{ref_cpm:.1f}")

    if ref_shot > 0 and ren_shot > max(6.0, ref_shot * 2.5):
        reasons.append(f"{label}_avg_shot_too_long:{ren_shot:.2f}s_vs_ref_{ref_shot:.2f}s")

    if ref_mot >= 8.0 and ren_mot < max(2.5, ref_mot * 0.30):
        reasons.append(f"{label}_low_motion_energy:{ren_mot:.1f}_vs_ref_{ref_mot:.1f}")

    hard_cap = bool(reasons)
    return {
        "label": label,
        "status": "compared",
        "parity_passed": not hard_cap,
        "hard_cap_triggered": hard_cap,
        "reasons": reasons,
        "cuts_per_min_rendered": round(ren_cpm, 2),
        "cuts_per_min_ref": round(ref_cpm, 2),
        "cuts_per_min_ratio": cpm_ratio,
        "avg_shot_duration_rendered": round(ren_shot, 3),
        "avg_shot_duration_ref": round(ref_shot, 3),
        "shot_duration_delta_sec": shot_delta,
        "motion_energy_rendered": round(ren_mot, 2),
        "motion_energy_ref": round(ref_mot, 2),
        "motion_energy_ratio": mot_ratio,
        "contrast_std_rendered": round(ren_cstd, 2),
        "contrast_std_ref": round(ref_cstd, 2),
        "palette_overlap_score": pal_overlap,
    }


def compare_dual_blueprints(
    rendered_bp: dict[str, Any] | None,
    drive_bp: dict[str, Any] | None,
    viral_bp: dict[str, Any] | None,
) -> dict[str, Any]:
    drive_diff = compare_blueprint_parity(rendered_bp, drive_bp, label="drive")
    viral_diff = compare_blueprint_parity(rendered_bp, viral_bp, label="viral")
    reasons = list(drive_diff["reasons"]) + list(viral_diff["reasons"])
    return {
        "drive": drive_diff,
        "viral": viral_diff,
        "driveHardCapTriggered": bool(drive_diff["hard_cap_triggered"]),
        "viralHardCapTriggered": bool(viral_diff["hard_cap_triggered"]),
        "anyHardCapTriggered": bool(drive_diff["hard_cap_triggered"] or viral_diff["hard_cap_triggered"]),
        "parityPassed": bool(drive_diff["parity_passed"] and viral_diff["parity_passed"]),
        "reasons": reasons,
    }


def build_cut_timestamps_from_blueprints(
    duration_sec: float,
    beat_starts: list[float] | None = None,
    viral_bp: dict[str, Any] | None = None,
    drive_bp: dict[str, Any] | None = None,
    *,
    min_gap_sec: float = 1.15,
    max_gap_sec: float = 2.8,
) -> list[float]:
    """Generate real hard-cut timestamps spanning `duration_sec` following `viral_blueprint.json` rhythm."""
    dur = max(1.0, float(duration_sec or 0.0))
    anchors: list[float] = []
    for bt in beat_starts or []:
        t = float(bt)
        if 0.25 < t < dur - 0.35:
            anchors.append(round(t, 3))

    v_bp = viral_bp if isinstance(viral_bp, dict) and viral_bp.get("available") else {}
    d_bp = drive_bp if isinstance(drive_bp, dict) and drive_bp.get("available") else {}
    target_shot = float(
        v_bp.get("avg_shot_duration_sec")
        or (v_bp.get("recommended_pacing") or {}).get("target_shot_duration_sec")
        or d_bp.get("avg_shot_duration_sec")
        or (d_bp.get("recommended_pacing") or {}).get("target_shot_duration_sec")
        or 2.1
    )
    step = max(min_gap_sec, min(max_gap_sec, target_shot))

    raw_cuts: list[float] = list(anchors)
    # Use measured viral cut intervals directly when available (tiled cleanly across our story duration)
    measured = [float(t) for t in (v_bp.get("cut_timestamps") or []) if float(t) >= 0.4]
    if len(measured) >= 2:
        intervals = []
        prev = 0.0
        for t in measured:
            gap = max(min_gap_sec, min(max_gap_sec, t - prev))
            intervals.append(gap)
            prev = t
        cur = 0.0
        idx = 0
        while cur + intervals[idx % len(intervals)] < dur - 0.45:
            cur += intervals[idx % len(intervals)]
            raw_cuts.append(round(cur, 3))
            idx += 1
    else:
        cur = step
        while cur < dur - 0.45:
            raw_cuts.append(round(cur, 3))
            cur += step

    # Merge & enforce minimum spacing so cuts stay punchy without strobing
    merged: list[float] = []
    for ts in sorted(raw_cuts):
        if ts < 0.35 or ts >= dur - 0.35:
            continue
        if not merged or (ts - merged[-1]) >= min_gap_sec * 0.85:
            merged.append(round(ts, 3))
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract measurable JSON blueprint from a reference or rendered MP4.")
    parser.add_argument("--input", required=True, help="Path to MP4 video")
    parser.add_argument("--output", required=True, help="Path to output JSON blueprint")
    parser.add_argument("--role", choices=["drive", "viral", "rendered", "reference"], default="reference")
    parser.add_argument("--max-sec", type=float, default=None, help="Optional cap in seconds (e.g., 20)")
    parser.add_argument("--sample-fps", type=float, default=12.0, help="Frame sampling rate for motion/cuts")
    args = parser.parse_args()

    bp = extract_reference_blueprint(
        args.input,
        role=args.role,
        output_path=args.output,
        max_sec=args.max_sec,
        sample_fps=args.sample_fps,
    )
    print(
        json.dumps(
            {
                "role": bp["role"],
                "available": bp["available"],
                "duration_sec": bp["duration_sec"],
                "cut_count": bp["cut_count"],
                "cuts_per_min": bp["cuts_per_min"],
                "avg_shot_duration_sec": bp["avg_shot_duration_sec"],
                "hex_codes": (bp.get("dominant_palette") or {}).get("hex_codes"),
                "avg_motion_energy": (bp.get("motion_summary") or {}).get("avg_energy"),
                "output": os.path.abspath(args.output),
            },
            indent=2,
        )
    )
    return 0 if bp["available"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
