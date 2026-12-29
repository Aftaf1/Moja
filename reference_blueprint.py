#!/usr/bin/env python3
"""7-Aspect Reference Blueprint Extractor (`reference_blueprint.py`).

Extracts measurable structural, visual, depth/motion, typography, palette, and
audio-transient JSON blueprints from real MP4 videos using OpenCV, Pillow,
NumPy, and ffmpeg/ffprobe (zero paid APIs):

  1) `cut_timestamps`, `cuts_per_min`, `avg_shot_duration_sec`
  2) `visual_density` (edge density, subject/asset coverage & cluster counts)
  3) `depth_motion_profile` (center-vs-edge parallax, flow separation, camera mode)
  4) `transition_types` (`hard_cut`, `whip_slide`, `scale_punch`, `flash`) + `motion_energy_curve`
  5) `typography_zones` (top/mid/bottom safe zones & `text_zone_ratio`)
  6) `dominant_palette` (exact `#rrggbb` hex codes + luminance/contrast curve)
  7) `sfx_timestamps` & `audio_transients` (onset peak detection + band classification)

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
import re
import shutil
import subprocess
from typing import Any


SCHEMA_VERSION = 2
MIN_CUT_GAP_SEC = 0.35
DEFAULT_HARD_CUT_DIFF = 28.0
DEFAULT_HIST_CUT_DIST = 0.42
DEFAULT_HIST_PIXEL_FLOOR = 16.0
DEFAULT_AUDIO_SR = 16000
SCENE_BLOCK_TYPES = (
    "KineticHookSlam",
    "Perspective3DStage",
    "DataSplitScene",
    "SpotlightCropScene",
)
SFX_FILE_MAP = {
    "whoosh": "sfx/whoosh.wav",
    "riser": "sfx/riser.wav",
    "impact_hit": "sfx/impact_hit.wav",
    "ui_pop": "sfx/ui_pop.wav",
}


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


def _probe_video_meta(video_path: str) -> dict[str, Any]:
    dur = 0.0
    fps = 0.0
    width = 0
    height = 0
    has_audio = False
    ffprobe = shutil.which("ffprobe")
    if ffprobe and video_path and os.path.exists(video_path):
        try:
            out = subprocess.check_output(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "stream=codec_type,width,height,r_frame_rate,duration:format=duration",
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
            for s in data.get("streams") or []:
                ctype = str(s.get("codec_type") or "")
                if ctype == "audio":
                    has_audio = True
                elif ctype == "video":
                    if s.get("width"):
                        width = int(s["width"])
                    if s.get("height"):
                        height = int(s["height"])
                    if dur <= 0 and s.get("duration") not in (None, "N/A", ""):
                        dur = float(s["duration"])
                    fr = str(s.get("r_frame_rate") or "")
                    if "/" in fr:
                        num, den = fr.split("/", 1)
                        if float(den) > 0:
                            fps = float(num) / float(den)
                    elif fr:
                        fps = float(fr)
        except Exception:
            pass
    aspect = round(width / float(height), 3) if width > 0 and height > 0 else 0.0
    if aspect >= 1.2:
        orientation = "landscape_16x9"
    elif 0.0 < aspect <= 0.85:
        orientation = "portrait_9x16"
    elif aspect > 0.0:
        orientation = "square"
    else:
        orientation = "unknown"
    return {
        "duration_sec": max(0.0, dur),
        "fps": max(0.0, fps),
        "width": width,
        "height": height,
        "aspect_ratio": aspect,
        "orientation": orientation,
        "has_audio": has_audio,
    }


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


def _extract_audio_transients(video_path: str, *, max_sec: float | None = None, sr: int = DEFAULT_AUDIO_SR) -> tuple[list[float], dict[str, Any]]:
    """Decode audio track via ffmpeg PCM pipe and detect onset transient peaks with NumPy (no paid APIs)."""
    empty_meta = {
        "has_audio": False,
        "peak_count": 0,
        "peaks_per_min": 0.0,
        "peaks": [],
        "rms_mean_db": -90.0,
        "sample_rate": sr,
    }
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not video_path or not os.path.exists(video_path):
        return [], empty_meta
    try:
        import numpy as np

        cmd = [ffmpeg, "-v", "error", "-i", video_path]
        if max_sec and max_sec > 0:
            cmd.extend(["-t", f"{max_sec:.2f}"])
        cmd.extend(["-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"])
        proc = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
        if proc.returncode != 0 or not proc.stdout or len(proc.stdout) < 640:
            return [], empty_meta

        pcm = np.frombuffer(proc.stdout, dtype="<i2").astype(np.float64) / 32768.0
        if pcm.size < 400:
            return [], empty_meta
        dur = pcm.size / float(sr)
        rms_global = float(np.sqrt(np.mean(pcm ** 2)) + 1e-9)
        rms_db = round(max(-90.0, 20.0 * math.log10(rms_global)), 2)

        win_len = max(128, int(sr * 0.025))   # 25 ms
        hop_len = max(64, int(sr * 0.0125))   # 12.5 ms
        hann = np.hanning(win_len)
        freqs = np.fft.rfftfreq(win_len, d=1.0 / sr)
        low_mask = freqs < 240.0
        high_mask = freqs >= 2200.0

        energies = []
        low_ratios = []
        high_ratios = []
        times = []
        for start in range(0, pcm.size - win_len, hop_len):
            seg = pcm[start : start + win_len]
            rms = float(np.sqrt(np.mean(seg ** 2)))
            energies.append(rms)
            spec = np.abs(np.fft.rfft(seg * hann)) ** 2
            tot = float(np.sum(spec)) + 1e-12
            low_ratios.append(float(np.sum(spec[low_mask])) / tot)
            high_ratios.append(float(np.sum(spec[high_mask])) / tot)
            times.append(start / float(sr))

        if len(energies) < 6:
            empty_meta["has_audio"] = True
            empty_meta["rms_mean_db"] = rms_db
            return [], empty_meta

        e_arr = np.asarray(energies, dtype=np.float64)
        novelty = np.maximum(0.0, np.diff(e_arr, prepend=e_arr[0]))
        med = float(np.median(novelty))
        std = float(np.std(novelty))
        mx = float(np.max(novelty))
        if mx < 0.012:
            empty_meta["has_audio"] = True
            empty_meta["rms_mean_db"] = rms_db
            return [], empty_meta
        thresh = max(0.018, med + 1.45 * std, mx * 0.24)

        peaks: list[dict[str, Any]] = []
        sfx_ts: list[float] = []
        for i in range(1, len(novelty) - 1):
            val = float(novelty[i])
            if val < thresh or val < novelty[i - 1] or val < novelty[i + 1]:
                continue
            ts = round(float(times[i]), 3)
            if ts < 0.04:
                continue
            if sfx_ts and (ts - sfx_ts[-1]) < MIN_CUT_GAP_SEC:
                # Keep stronger peak within refractory window
                if val > peaks[-1]["_raw"]:
                    sfx_ts[-1] = ts
                    peaks[-1]["sec"] = ts
                    peaks[-1]["_raw"] = val
                    peaks[-1]["strength"] = round(min(1.0, val / max(mx, 1e-6)), 3)
                continue
            lr = float(low_ratios[i])
            hr = float(high_ratios[i])
            # Simple band/build classifier matching assets/sfx/ starter pack
            pre_slice = e_arr[max(0, i - 16) : i]
            rising_build = pre_slice.size >= 8 and float(np.mean(pre_slice[-4:])) > float(np.mean(pre_slice[:4])) * 1.45 and hr >= 0.12
            if lr >= 0.42:
                band, sfx_kind = "low", "impact_hit"
            elif rising_build:
                band, sfx_kind = "build", "riser"
            elif hr >= 0.40:
                band, sfx_kind = "high", "ui_pop"
            else:
                band, sfx_kind = "mid_wide", "whoosh"
            sfx_ts.append(ts)
            peaks.append(
                {
                    "sec": ts,
                    "strength": round(min(1.0, val / max(mx, 1e-6)), 3),
                    "band": band,
                    "suggested_sfx": sfx_kind,
                    "_raw": val,
                }
            )

        for pk in peaks:
            pk.pop("_raw", None)
        peaks_per_min = round((len(sfx_ts) / max(1.0, dur)) * 60.0, 2)
        return sfx_ts, {
            "has_audio": True,
            "peak_count": len(sfx_ts),
            "peaks_per_min": peaks_per_min,
            "peaks": peaks[:60],
            "rms_mean_db": rms_db,
            "sample_rate": sr,
        }
    except Exception:
        return [], empty_meta


def _extract_palette_and_roles(rgb_samples: list[Any], num_colors: int = 5) -> tuple[list[str], str, str, str]:
    """Quantize sampled RGB frames via Pillow into exact dominant hex codes + accent/bg picks."""
    if not rgb_samples:
        return ["#0f172a", "#38bdf8", "#facc15"], "#38bdf8", "#facc15", "#0f172a"
    try:
        import numpy as np
        from PIL import Image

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


def _measure_density_and_text_zones(gray: Any, cv2_mod: Any, np_mod: Any) -> dict[str, float]:
    """Measure edge/asset density, foreground coverage, subject clusters, and text-band ratios."""
    h, w = gray.shape[:2]
    edges = cv2_mod.Canny(gray, 70, 160)
    edge_density = float(np_mod.count_nonzero(edges)) / float(max(1, h * w))

    # Foreground coverage + cluster count via dilated edge contours
    kernel = np_mod.ones((5, 5), dtype=np_mod.uint8)
    dilated = cv2_mod.dilate(edges, kernel, iterations=1)
    contours, _ = cv2_mod.findContours(dilated, cv2_mod.RETR_EXTERNAL, cv2_mod.CHAIN_APPROX_SIMPLE)
    min_area = (h * w) * 0.012
    covered_area = 0.0
    clusters = 0
    for c in contours:
        x, y, cw, ch = cv2_mod.boundingRect(c)
        area = float(cw * ch)
        if area >= min_area:
            clusters += 1
            covered_area += area
    coverage_ratio = min(1.0, covered_area / float(max(1, h * w)))

    # Horizontal text-band energy (Sobel-X emphasizes vertical strokes of glyphs)
    sobel_x = np_mod.abs(cv2_mod.Sobel(gray, cv2_mod.CV_32F, 1, 0, ksize=3))
    thr = max(35.0, float(np_mod.mean(sobel_x) + 1.5 * np_mod.std(sobel_x)))
    text_mask = (sobel_x >= thr).astype(np_mod.uint8)
    # Dilate horizontally to capture word/line bars rather than isolated noise dots
    txt_kernel = np_mod.ones((2, 9), dtype=np_mod.uint8)
    text_bars = cv2_mod.dilate(text_mask, txt_kernel, iterations=1)

    t1 = max(1, h // 3)
    t2 = max(t1 + 1, (2 * h) // 3)
    top_r = float(np_mod.mean(text_bars[:t1, :]))
    mid_r = float(np_mod.mean(text_bars[t1:t2, :]))
    bot_r = float(np_mod.mean(text_bars[t2:, :]))
    overall_txt = float(np_mod.mean(text_bars))

    return {
        "edge_density": round(edge_density, 4),
        "coverage_ratio": round(coverage_ratio, 4),
        "clusters": float(clusters),
        "top_text": round(top_r, 4),
        "mid_text": round(mid_r, 4),
        "bot_text": round(bot_r, 4),
        "text_ratio": round(overall_txt, 4),
    }


def _classify_transition(
    abs_diff: float,
    luma_delta: float,
    center_diff: float,
    edge_diff: float,
    flow_stats: dict[str, float] | None,
) -> str:
    if abs(luma_delta) >= 36.0:
        return "flash"
    if flow_stats:
        h_ratio = float(flow_stats.get("directional_ratio") or 0.0)
        mag = float(flow_stats.get("avg_mag") or 0.0)
        radial = float(flow_stats.get("radial_score") or 0.0)
        if mag >= 3.2 and h_ratio >= 0.56:
            return "whip_slide"
        if mag >= 2.0 and (radial >= 0.42 or center_diff > edge_diff * 1.38):
            return "scale_punch"
    if center_diff > edge_diff * 1.48 and abs_diff >= 22.0:
        return "scale_punch"
    return "hard_cut"


def _compute_flow_stats(prev_gray: Any, gray: Any, cv2_mod: Any, np_mod: Any) -> dict[str, float]:
    """Compute compact Farneback optical flow stats for parallax/depth & transition classification."""
    flow = cv2_mod.calcOpticalFlowFarneback(
        prev_gray, gray, None, 0.5, 2, 11, 2, 5, 1.1, 0
    )
    fx = flow[..., 0]
    fy = flow[..., 1]
    mag = np_mod.sqrt(fx * fx + fy * fy)
    h, w = mag.shape[:2]
    y0, y1 = int(h * 0.25), int(h * 0.75)
    x0, x1 = int(w * 0.25), int(w * 0.75)
    center_mask = np_mod.zeros((h, w), dtype=bool)
    center_mask[y0:y1, x0:x1] = True

    center_flow = float(np_mod.mean(mag[center_mask])) if np_mod.any(center_mask) else 0.0
    edge_flow = float(np_mod.mean(mag[~center_mask])) if np_mod.any(~center_mask) else 0.0
    avg_mag = float(np_mod.mean(mag))
    parallax_ratio = center_flow / max(0.15, edge_flow)

    mean_fx = float(np_mod.mean(fx))
    mean_fy = float(np_mod.mean(fy))
    directional_ratio = math.hypot(mean_fx, mean_fy) / max(0.15, avg_mag)

    # Radial divergence proxy for zoom/scale punch
    yy, xx = np_mod.mgrid[0:h, 0:w]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    rx = xx - cx
    ry = yy - cy
    rnorm = np_mod.sqrt(rx * rx + ry * ry) + 1e-6
    radial_proj = (fx * (rx / rnorm) + fy * (ry / rnorm))
    radial_score = abs(float(np_mod.mean(radial_proj))) / max(0.15, avg_mag)

    return {
        "avg_mag": round(avg_mag, 3),
        "center_flow": round(center_flow, 3),
        "edge_flow": round(edge_flow, 3),
        "parallax_ratio": round(min(6.0, parallax_ratio), 3),
        "directional_ratio": round(min(1.0, directional_ratio), 3),
        "radial_score": round(min(1.0, radial_score), 3),
    }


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
        "visual_density": {
            "avg_edge_density": 0.0,
            "avg_frame_coverage_ratio": 0.0,
            "avg_subject_clusters": 0.0,
            "density_curve": [],
        },
        "depth_motion_profile": {
            "parallax_score": 0.0,
            "layer_separation_ratio": 1.0,
            "avg_flow_magnitude": 0.0,
            "dominant_camera_mode": "static",
            "per_sec": [],
        },
        "transition_types": {
            "events": [],
            "counts": {"hard_cut": 0, "whip_slide": 0, "scale_punch": 0, "flash": 0},
            "dominant": "hard_cut",
        },
        "typography_zones": {
            "text_zone_ratio": 0.0,
            "top_band_ratio": 0.0,
            "mid_band_ratio": 0.0,
            "bottom_band_ratio": 0.0,
            "primary_text_zone": "mid",
            "safe_zones": {
                "top": [0.06, 0.30],
                "mid": [0.38, 0.64],
                "bottom": [0.68, 0.94],
            },
        },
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
        "sfx_timestamps": [],
        "audio_transients": {
            "has_audio": False,
            "peak_count": 0,
            "peaks_per_min": 0.0,
            "peaks": [],
            "rms_mean_db": -90.0,
            "sample_rate": DEFAULT_AUDIO_SR,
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
    """Extract all 7 measurable aspects from an MP4 video."""
    if not video_path or not os.path.exists(video_path):
        bp = _empty_blueprint(video_path, role, "missing_video_file")
        if output_path:
            save_blueprint(bp, output_path)
        return bp

    probe = _probe_video_meta(video_path)
    cut_timestamps: list[float] = []
    transition_events: list[dict[str, Any]] = []
    motion_buckets: dict[int, list[float]] = {}
    contrast_buckets: dict[int, list[tuple[float, float, float]]] = {}
    density_buckets: dict[int, list[dict[str, float]]] = {}
    depth_buckets: dict[int, list[dict[str, float]]] = {}
    palette_samples: list[Any] = []
    last_palette_sec = -1
    last_density_sec = -1
    last_flow_idx = -999
    duration_sec = probe["duration_sec"]
    fps = probe["fps"]
    extraction_method = "opencv_7aspect_v2"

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
        prev_luma = 0.0
        frame_idx = 0
        sample_idx = 0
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

            if sec_bin != last_density_sec:
                dm = _measure_density_and_text_zones(gray, cv2, np)
                density_buckets.setdefault(sec_bin, []).append(dm)
                last_density_sec = sec_bin

            if prev_gray is not None and prev_hist is not None:
                diff_map = cv2.absdiff(gray, prev_gray)
                abs_diff = float(np.mean(diff_map))
                hist_dist = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA))
                energy = min(100.0, round(abs_diff * 1.56, 2))
                motion_buckets.setdefault(sec_bin, []).append(energy)

                cy0, cy1 = int(th * 0.25), int(th * 0.75)
                cx0, cx1 = int(tw * 0.25), int(tw * 0.75)
                c_mask = np.zeros((th, tw), dtype=bool)
                c_mask[cy0:cy1, cx0:cx1] = True
                center_diff = float(np.mean(diff_map[c_mask]))
                edge_diff = float(np.mean(diff_map[~c_mask]))
                luma_delta = mean_luma - prev_luma

                is_cut = (abs_diff >= DEFAULT_HARD_CUT_DIFF) or (
                    hist_dist >= DEFAULT_HIST_CUT_DIST and abs_diff >= DEFAULT_HIST_PIXEL_FLOOR
                )
                flow_stats = None
                if is_cut or (sample_idx - last_flow_idx) >= 3:
                    try:
                        # Compute flow on compact 80px wide buffer for fast reliable CI extraction
                        fw = 80
                        fh = max(40, int(round((th / float(tw)) * fw)))
                        flow_stats = _compute_flow_stats(
                            cv2.resize(prev_gray, (fw, fh), interpolation=cv2.INTER_AREA),
                            cv2.resize(gray, (fw, fh), interpolation=cv2.INTER_AREA),
                            cv2,
                            np,
                        )
                        depth_buckets.setdefault(sec_bin, []).append(flow_stats)
                        last_flow_idx = sample_idx
                    except Exception:
                        flow_stats = None

                if is_cut and ts >= 0.12 and (not cut_timestamps or (ts - cut_timestamps[-1]) >= MIN_CUT_GAP_SEC):
                    t_round = round(ts, 3)
                    cut_timestamps.append(t_round)
                    t_type = _classify_transition(abs_diff, luma_delta, center_diff, edge_diff, flow_stats)
                    transition_events.append(
                        {
                            "sec": t_round,
                            "type": t_type,
                            "diff_score": round(abs_diff, 2),
                            "luma_delta": round(luma_delta, 2),
                        }
                    )
            else:
                motion_buckets.setdefault(sec_bin, [])

            prev_gray = gray
            prev_hist = hist
            prev_luma = mean_luma
            frame_idx += 1
            sample_idx += 1

        cap.release()
        if duration_sec <= 0 and last_sec_seen > 0:
            duration_sec = last_sec_seen + (1.0 / eff_fps)
        if max_sec and max_sec > 0:
            duration_sec = min(duration_sec, float(max_sec))
        if frame_idx == 0:
            raise RuntimeError("cv2_zero_frames")
    except Exception:
        extraction_method = "ffmpeg_scene"
        cut_timestamps = _ffmpeg_scene_cuts(video_path, max_sec=max_sec)
        transition_events = [{"sec": ts, "type": "hard_cut", "diff_score": 0.0, "luma_delta": 0.0} for ts in cut_timestamps]
        if max_sec and max_sec > 0 and duration_sec > 0:
            duration_sec = min(duration_sec, float(max_sec))

    duration_sec = round(max(0.0, duration_sec), 3)
    cut_count = len(cut_timestamps)
    cuts_per_min = round((cut_count / max(1.0, duration_sec)) * 60.0, 2) if duration_sec > 0 else 0.0
    shot_durs = _shot_durations_from_cuts(cut_timestamps, duration_sec)
    avg_shot_sec = round(sum(shot_durs) / len(shot_durs), 3) if shot_durs else round(duration_sec, 3)

    # Aspect 6: Dominant palette + contrast curve
    hex_codes, primary_hex, secondary_hex, bg_hex = _extract_palette_and_roles(palette_samples, num_colors=5)
    contrast_curve = []
    for sec in sorted(contrast_buckets):
        rows = contrast_buckets[sec]
        if rows:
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

    # Aspect 2 & 5: Visual density & typography safe zones
    density_curve = []
    top_vals, mid_vals, bot_vals, txt_vals = [], [], [], []
    edge_vals, cov_vals, clus_vals = [], [], []
    for sec in sorted(density_buckets):
        rows = density_buckets[sec]
        if not rows:
            continue
        ed = sum(r["edge_density"] for r in rows) / len(rows)
        cv = sum(r["coverage_ratio"] for r in rows) / len(rows)
        cl = sum(r["clusters"] for r in rows) / len(rows)
        edge_vals.append(ed)
        cov_vals.append(cv)
        clus_vals.append(cl)
        top_vals.append(sum(r["top_text"] for r in rows) / len(rows))
        mid_vals.append(sum(r["mid_text"] for r in rows) / len(rows))
        bot_vals.append(sum(r["bot_text"] for r in rows) / len(rows))
        txt_vals.append(sum(r["text_ratio"] for r in rows) / len(rows))
        density_curve.append(
            {
                "sec": int(sec),
                "edge_density": round(ed, 4),
                "coverage_ratio": round(cv, 4),
                "clusters": round(cl, 2),
            }
        )
    visual_density = {
        "avg_edge_density": round(sum(edge_vals) / len(edge_vals), 4) if edge_vals else 0.0,
        "avg_frame_coverage_ratio": round(sum(cov_vals) / len(cov_vals), 4) if cov_vals else 0.0,
        "avg_subject_clusters": round(sum(clus_vals) / len(clus_vals), 2) if clus_vals else 0.0,
        "density_curve": density_curve,
    }
    avg_top_t = round(sum(top_vals) / len(top_vals), 4) if top_vals else 0.0
    avg_mid_t = round(sum(mid_vals) / len(mid_vals), 4) if mid_vals else 0.0
    avg_bot_t = round(sum(bot_vals) / len(bot_vals), 4) if bot_vals else 0.0
    avg_txt_r = round(sum(txt_vals) / len(txt_vals), 4) if txt_vals else 0.0
    band_map = {"top": avg_top_t, "mid": avg_mid_t, "bottom": avg_bot_t}
    primary_text_zone = max(band_map, key=band_map.get) if avg_txt_r > 0.005 else "mid"
    typography_zones = {
        "text_zone_ratio": avg_txt_r,
        "top_band_ratio": avg_top_t,
        "mid_band_ratio": avg_mid_t,
        "bottom_band_ratio": avg_bot_t,
        "primary_text_zone": primary_text_zone,
        "safe_zones": {
            "top": [0.06, 0.30],
            "mid": [0.38, 0.64],
            "bottom": [0.68, 0.94],
        },
    }

    # Aspect 3: Depth & parallax motion profile
    depth_per_sec = []
    all_cflow, all_eflow, all_prat, all_mag, all_dir, all_rad = [], [], [], [], [], []
    for sec in sorted(depth_buckets):
        rows = depth_buckets[sec]
        if not rows:
            continue
        cf = sum(r["center_flow"] for r in rows) / len(rows)
        ef = sum(r["edge_flow"] for r in rows) / len(rows)
        pr = sum(r["parallax_ratio"] for r in rows) / len(rows)
        mg = sum(r["avg_mag"] for r in rows) / len(rows)
        dr = sum(r["directional_ratio"] for r in rows) / len(rows)
        rd = sum(r["radial_score"] for r in rows) / len(rows)
        all_cflow.append(cf)
        all_eflow.append(ef)
        all_prat.append(pr)
        all_mag.append(mg)
        all_dir.append(dr)
        all_rad.append(rd)
        depth_per_sec.append(
            {
                "sec": int(sec),
                "center_flow": round(cf, 3),
                "edge_flow": round(ef, 3),
                "parallax_ratio": round(pr, 3),
            }
        )
    avg_mag_v = sum(all_mag) / len(all_mag) if all_mag else 0.0
    avg_pr_v = sum(all_prat) / len(all_prat) if all_prat else 1.0
    avg_dir_v = sum(all_dir) / len(all_dir) if all_dir else 0.0
    avg_rad_v = sum(all_rad) / len(all_rad) if all_rad else 0.0
    parallax_score = round(min(100.0, abs(avg_pr_v - 1.0) * 60.0 + avg_mag_v * 14.0), 1) if all_mag else 0.0
    if avg_mag_v < 0.22:
        cam_mode = "static"
    elif avg_dir_v >= 0.55:
        cam_mode = "pan"
    elif avg_rad_v >= 0.42:
        cam_mode = "zoom_in"
    else:
        cam_mode = "parallax"
    depth_motion_profile = {
        "parallax_score": parallax_score,
        "layer_separation_ratio": round(avg_pr_v, 3),
        "avg_flow_magnitude": round(avg_mag_v, 3),
        "dominant_camera_mode": cam_mode,
        "per_sec": depth_per_sec,
    }

    # Aspect 4: Transition types + motion energy curve
    t_counts = {"hard_cut": 0, "whip_slide": 0, "scale_punch": 0, "flash": 0}
    for ev in transition_events:
        k = ev["type"] if ev["type"] in t_counts else "hard_cut"
        t_counts[k] += 1
    dominant_trans = max(t_counts, key=t_counts.get) if transition_events else "hard_cut"
    transition_types = {
        "events": transition_events,
        "counts": t_counts,
        "dominant": dominant_trans,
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

    # Aspect 7: SFX timestamps & audio transient peaks
    sfx_timestamps, audio_transients = _extract_audio_transients(video_path, max_sec=max_sec)

    hook_vals = [m["motion_energy"] for m in motion_energy_curve if m["sec"] < 2]
    hook_energy = round(sum(hook_vals) / len(hook_vals), 2) if hook_vals else motion_summary["avg_energy"]
    is_long_role = role == "viral_long"
    if is_long_role:
        target_cpm = max(6.0, min(20.0, cuts_per_min if cuts_per_min >= 4.0 else 10.0))
    else:
        target_cpm = max(18.0, min(48.0, cuts_per_min if cuts_per_min >= 10.0 else 24.0))
    target_shot = round(60.0 / target_cpm, 2)

    blueprint = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "role": role,
        "source_path": os.path.basename(video_path),
        "available": True,
        "error": "",
        "width": int(probe.get("width") or 0),
        "height": int(probe.get("height") or 0),
        "aspect_ratio": float(probe.get("aspect_ratio") or 0.0),
        "orientation": str(probe.get("orientation") or "unknown"),
        "duration_sec": duration_sec,
        "fps": round(fps, 3),
        "cut_timestamps": cut_timestamps,
        "cut_count": cut_count,
        "cuts_per_min": cuts_per_min,
        "avg_shot_duration_sec": avg_shot_sec,
        "visual_density": visual_density,
        "depth_motion_profile": depth_motion_profile,
        "transition_types": transition_types,
        "typography_zones": typography_zones,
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
        "sfx_timestamps": sfx_timestamps,
        "audio_transients": audio_transients,
        "recommended_pacing": {
            "target_cuts_per_min": round(target_cpm, 1),
            "target_shot_duration_sec": target_shot,
            "hard_cut_ratio": (1.0 if cuts_per_min >= 14.0 else 0.75) if not is_long_role else (0.7 if cuts_per_min >= 10.0 else 0.5),
            "hook_energy_0_2s": hook_energy,
        },
        "extraction_method": extraction_method,
    }
    if role == "drive" or blueprint["orientation"] == "portrait_9x16":
        blueprint["landscape_16x9_projection"] = build_landscape_16x9_projection(blueprint)
    if output_path:
        save_blueprint(blueprint, output_path)
    return blueprint


def build_landscape_16x9_projection(bp: dict[str, Any]) -> dict[str, Any]:
    """Project a 9:16 portrait blueprint onto 16:9 (1920x1080) layout margins & parallax travel
    WITHOUT altering raw vertical metrics used by MainShort.tsx."""
    src_tz = bp.get("typography_zones") or {}
    src_depth = bp.get("depth_motion_profile") or {}
    src_density = bp.get("visual_density") or {}
    src_pal = bp.get("dominant_palette") or {}
    src_trans = bp.get("transition_types") or {}

    raw_tz = float(src_tz.get("text_zone_ratio") or 0.14)
    primary_zone = str(src_tz.get("primary_text_zone") or "mid")
    raw_px = float(src_depth.get("parallax_score") or 0.0)
    layer_sep = float(src_depth.get("layer_separation_ratio") or 1.0)
    clusters = float(src_density.get("avg_subject_clusters") or 2.0)

    # Wider 16:9 canvas gives text horizontal room -> lower vertical fraction & side-by-side host lane.
    text_ratio_16x9 = round(max(0.06, min(0.32, raw_tz * 0.68)), 4)
    parallax_scale = round(min(1.65, max(1.15, 1.0 + abs(layer_sep - 1.0) * 0.45 + 0.28)), 3)
    scaled_parallax = round(min(100.0, raw_px * parallax_scale), 1)

    if primary_zone == "top":
        title_band = [0.06, 0.20]
        caption_bottom = [0.80, 0.94]
    elif primary_zone == "bottom":
        title_band = [0.07, 0.19]
        caption_bottom = [0.76, 0.93]
    else:
        title_band = [0.06, 0.21]
        caption_bottom = [0.78, 0.94]

    if clusters >= 4.0:
        layout_hint = "wide_bento_with_corner_host"
        stage_cols = 3
    elif primary_zone == "bottom":
        layout_hint = "hero_stage_with_lower_third"
        stage_cols = 2
    else:
        layout_hint = "split_content_left_host_right"
        stage_cols = 2

    return {
        "source_orientation": str(bp.get("orientation") or "portrait_9x16"),
        "target_aspect": "16:9",
        "target_resolution": [1920, 1080],
        "aspect_scale_factor": round((16.0 / 9.0) / (9.0 / 16.0), 3),
        "text_zone_ratio_16x9": text_ratio_16x9,
        "safe_zones_16x9": {
            "title_band": title_band,
            "content_left": [0.05, 0.64],
            "host_right": [0.67, 0.96],
            "caption_bottom": caption_bottom,
        },
        "layout_hint": layout_hint,
        "framing_hints": {
            "cardMaxWidthPx": 1120,
            "stageColumns": stage_cols,
            "hostSlot": "right_lower_clear",
            "captionMarginX": 140,
            "captionMaxWidthPx": 1100,
        },
        "parallax_travel_scale": parallax_scale,
        "scaled_parallax_score": scaled_parallax,
        "style_tokens": {
            "hex_codes": list(src_pal.get("hex_codes") or []),
            "primary_hex": src_pal.get("primary_hex") or "",
            "secondary_hex": src_pal.get("secondary_hex") or "",
            "background_hex": src_pal.get("background_hex") or "",
            "contrast_summary": dict(src_pal.get("contrast_summary") or {}),
            "dominant_transition": src_trans.get("dominant") or "hard_cut",
        },
    }


def merge_hybrid_longform_blueprint(
    drive_bp: dict[str, Any] | None,
    viral_long_bp: dict[str, Any] | None,
    *,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Build hybrid 16:9 long-form blueprint combining:
      - Drive short-form `drive_blueprint.json`: visual style, palette, SFX tone, transitions, `landscape_16x9_projection`
      - Live 16:9 `viral_long_blueprint.json`: long-form pacing, cuts_per_min, avg_shot_duration_sec, motion energy curve
    NEVER forces short-form cut rates onto long-form!
    """
    d_bp = drive_bp if isinstance(drive_bp, dict) and drive_bp.get("available") else {}
    v_bp = viral_long_bp if isinstance(viral_long_bp, dict) and viral_long_bp.get("available") else {}

    proj = (
        d_bp.get("landscape_16x9_projection")
        if isinstance(d_bp.get("landscape_16x9_projection"), dict)
        else (build_landscape_16x9_projection(d_bp) if d_bp else build_landscape_16x9_projection({}))
    )

    # Strictly use long-form pacing from viral_long_bp (or long-form-native fallback 10 cpm / 6.0s).
    # NEVER copy drive_bp's short-form cuts_per_min (25-45 cpm) into long-form!
    v_cpm = float(v_bp.get("cuts_per_min") or 0.0) if v_bp else 0.0
    if v_bp and v_cpm >= 3.0:
        lf_cpm = round(max(6.0, min(20.0, v_cpm)), 2)
        lf_shot = round(max(3.0, min(10.0, float(v_bp.get("avg_shot_duration_sec") or (60.0 / lf_cpm)))), 3)
        pacing_source = "viral_long_blueprint"
    else:
        lf_cpm = 10.0
        lf_shot = 6.0
        pacing_source = "longform_native_default"

    # Style, palette, transitions, SFX tone come from Drive ref (projected to 16:9)
    d_pal = d_bp.get("dominant_palette") or {}
    v_pal = v_bp.get("dominant_palette") or {}
    merged_palette = dict(d_pal if d_pal.get("hex_codes") else v_pal)

    d_trans = d_bp.get("transition_types") or {}
    v_trans = v_bp.get("transition_types") or {}
    merged_trans = {
        "dominant": d_trans.get("dominant") or v_trans.get("dominant") or "whip_slide",
        "counts": dict(d_trans.get("counts") or v_trans.get("counts") or {}),
        "events": list(v_trans.get("events") or d_trans.get("events") or []),
    }

    d_audio = d_bp.get("audio_transients") or {}
    v_audio = v_bp.get("audio_transients") or {}
    merged_audio = {
        "has_audio": bool(d_audio.get("has_audio") or v_audio.get("has_audio")),
        "peak_count": int(v_audio.get("peak_count") or d_audio.get("peak_count") or 0),
        "peaks_per_min": float(v_audio.get("peaks_per_min") or min(18.0, float(d_audio.get("peaks_per_min") or 0.0))),
        "peaks": list(v_audio.get("peaks") or d_audio.get("peaks") or []),
        "rms_mean_db": float(d_audio.get("rms_mean_db") or v_audio.get("rms_mean_db") or -18.0),
        "sfx_tone_source": "drive_blueprint" if d_bp else ("viral_long_blueprint" if v_bp else "default"),
    }

    hybrid = {
        "schema_version": SCHEMA_VERSION,
        "format": "long",
        "orientation": "landscape_16x9",
        "width": 1920,
        "height": 1080,
        "available": bool(d_bp or v_bp),
        "sources": {
            "style_palette_sfx": "drive_blueprint" if d_bp else "default",
            "pacing_motion_framing": pacing_source,
            "short_form_cut_rate_blocked": True,
        },
        "cuts_per_min": lf_cpm,
        "avg_shot_duration_sec": lf_shot,
        "cut_timestamps": list(v_bp.get("cut_timestamps") or []),
        "visual_density": dict(v_bp.get("visual_density") or d_bp.get("visual_density") or {}),
        "depth_motion_profile": {
            **dict(v_bp.get("depth_motion_profile") or d_bp.get("depth_motion_profile") or {}),
            "parallax_travel_scale": proj["parallax_travel_scale"],
            "scaled_parallax_score": proj["scaled_parallax_score"],
        },
        "transition_types": merged_trans,
        "typography_zones": {
            **dict(proj.get("safe_zones_16x9") or {}),
            "text_zone_ratio": proj["text_zone_ratio_16x9"],
            "layout_hint": proj["layout_hint"],
            "framing_hints": dict(proj["framing_hints"]),
        },
        "dominant_palette": merged_palette,
        "motion_energy_curve": list(v_bp.get("motion_energy_curve") or d_bp.get("motion_energy_curve") or []),
        "motion_summary": dict(v_bp.get("motion_summary") or d_bp.get("motion_summary") or {}),
        "sfx_timestamps": list(v_bp.get("sfx_timestamps") or d_bp.get("sfx_timestamps") or []),
        "audio_transients": merged_audio,
        "landscape_16x9_projection": proj,
        "recommended_pacing": {
            "target_cuts_per_min": lf_cpm,
            "target_shot_duration_sec": lf_shot,
            "hard_cut_ratio": 0.65,
            "hook_energy_0_2s": float((v_bp.get("recommended_pacing") or {}).get("hook_energy_0_2s") or 0.0),
        },
    }
    if output_path:
        save_blueprint(hybrid, output_path)
    return hybrid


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
    format_mode: str = "short",
) -> dict[str, Any]:
    """Compare rendered MP4 blueprint across all 7 aspects against a single reference blueprint."""
    ren = rendered_bp if isinstance(rendered_bp, dict) else {}
    ref = ref_bp if isinstance(ref_bp, dict) else {}
    if not ren.get("available") or not ref.get("available"):
        return {
            "label": label,
            "format_mode": format_mode,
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
            "edge_density_rendered": float((ren.get("visual_density") or {}).get("avg_edge_density") or 0.0),
            "edge_density_ref": float((ref.get("visual_density") or {}).get("avg_edge_density") or 0.0),
            "parallax_rendered": float((ren.get("depth_motion_profile") or {}).get("parallax_score") or 0.0),
            "parallax_ref": float((ref.get("depth_motion_profile") or {}).get("parallax_score") or 0.0),
            "text_zone_ratio_rendered": float((ren.get("typography_zones") or {}).get("text_zone_ratio") or 0.0),
            "text_zone_ratio_ref": float((ref.get("typography_zones") or {}).get("text_zone_ratio") or 0.0),
            "contrast_std_rendered": float(((ren.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0),
            "contrast_std_ref": float(((ref.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0),
            "sfx_peaks_per_min_rendered": float((ren.get("audio_transients") or {}).get("peaks_per_min") or 0.0),
            "sfx_peaks_per_min_ref": float((ref.get("audio_transients") or {}).get("peaks_per_min") or 0.0),
            "transition_types_rendered": dict((ren.get("transition_types") or {}).get("counts") or {}),
            "transition_types_ref": dict((ref.get("transition_types") or {}).get("counts") or {}),
            "palette_overlap_score": 0.0,
        }

    ren_cpm = float(ren.get("cuts_per_min") or 0.0)
    ref_cpm = float(ref.get("cuts_per_min") or 0.0)
    ren_shot = float(ren.get("avg_shot_duration_sec") or 0.0)
    ref_shot = float(ref.get("avg_shot_duration_sec") or 0.0)
    ren_mot = float((ren.get("motion_summary") or {}).get("avg_energy") or 0.0)
    ref_mot = float((ref.get("motion_summary") or {}).get("avg_energy") or 0.0)
    ren_ed = float((ren.get("visual_density") or {}).get("avg_edge_density") or 0.0)
    ref_ed = float((ref.get("visual_density") or {}).get("avg_edge_density") or 0.0)
    ren_px = float((ren.get("depth_motion_profile") or {}).get("parallax_score") or 0.0)
    ref_px = float((ref.get("depth_motion_profile") or {}).get("parallax_score") or 0.0)
    ren_tz = float((ren.get("typography_zones") or {}).get("text_zone_ratio") or 0.0)
    ref_tz = float((ref.get("typography_zones") or {}).get("text_zone_ratio") or 0.0)
    ren_cstd = float(((ren.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0)
    ref_cstd = float(((ref.get("dominant_palette") or {}).get("contrast_summary") or {}).get("avg_contrast_std") or 0.0)
    ren_sfx = float((ren.get("audio_transients") or {}).get("peaks_per_min") or 0.0)
    ref_sfx = float((ref.get("audio_transients") or {}).get("peaks_per_min") or 0.0)
    ren_hex = list((ren.get("dominant_palette") or {}).get("hex_codes") or [])
    ref_hex = list((ref.get("dominant_palette") or {}).get("hex_codes") or [])

    cpm_ratio = round(ren_cpm / ref_cpm, 3) if ref_cpm > 0 else None
    mot_ratio = round(ren_mot / ref_mot, 3) if ref_mot > 0 else None
    shot_delta = round(ren_shot - ref_shot, 3) if ref_shot > 0 else None
    pal_overlap = _palette_overlap_score(ren_hex, ref_hex)

    reasons: list[str] = []
    if format_mode == "long":
        if ren_cpm < 4.0 and ref_cpm >= 6.0:
            reasons.append(f"{label}_long_cuts_per_min_low:{ren_cpm:.1f}<4.0_vs_ref_{ref_cpm:.1f}")
        if ref_shot > 0 and ren_shot > max(12.0, ref_shot * 2.5):
            reasons.append(f"{label}_long_avg_shot_too_long:{ren_shot:.2f}s_vs_ref_{ref_shot:.2f}s")
    else:
        if ren_cpm < 10.0 and ref_cpm >= 10.0:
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
        "edge_density_rendered": round(ren_ed, 4),
        "edge_density_ref": round(ref_ed, 4),
        "parallax_rendered": round(ren_px, 1),
        "parallax_ref": round(ref_px, 1),
        "text_zone_ratio_rendered": round(ren_tz, 4),
        "text_zone_ratio_ref": round(ref_tz, 4),
        "contrast_std_rendered": round(ren_cstd, 2),
        "contrast_std_ref": round(ref_cstd, 2),
        "sfx_peaks_per_min_rendered": round(ren_sfx, 2),
        "sfx_peaks_per_min_ref": round(ref_sfx, 2),
        "transition_types_rendered": dict((ren.get("transition_types") or {}).get("counts") or {}),
        "transition_types_ref": dict((ref.get("transition_types") or {}).get("counts") or {}),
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

    merged: list[float] = []
    for ts in sorted(raw_cuts):
        if ts < 0.35 or ts >= dur - 0.35:
            continue
        if not merged or (ts - merged[-1]) >= min_gap_sec * 0.85:
            merged.append(round(ts, 3))
    return merged


def build_scene_blocks_and_sfx_plan(
    duration_sec: float,
    cut_timestamps: list[float],
    drive_bp: dict[str, Any] | None = None,
    viral_bp: dict[str, Any] | None = None,
    *,
    has_blender_asset: bool = False,
    format_mode: str = "short",
) -> dict[str, Any]:
    """Map Drive & viral blueprints directly onto the 4 switchable Remotion scene blocks and onset-synced SFX cues."""
    dur = max(1.0, float(duration_sec or 0.0))
    d_bp = drive_bp if isinstance(drive_bp, dict) and drive_bp.get("available") else {}
    v_bp = viral_bp if isinstance(viral_bp, dict) and viral_bp.get("available") else {}

    v_trans_events = list(((v_bp.get("transition_types") or {}).get("events")) or [])
    d_palette = d_bp.get("dominant_palette") or {}
    d_hex = [h for h in (d_palette.get("hex_codes") or []) if isinstance(h, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", h)]
    parallax_score = float((d_bp.get("depth_motion_profile") or {}).get("parallax_score") or 0.0)
    text_ratio = float((d_bp.get("typography_zones") or {}).get("text_zone_ratio") or 0.0)

    is_long = format_mode == "long"
    bounds = [0.0] + [round(float(t), 3) for t in sorted(cut_timestamps) if 0.2 < float(t) < dur - 0.2] + [round(dur, 3)]
    # Pick rotation order weighted by blueprint cues (ensures all 4 scene block types appear cleanly!)
    rotation: list[str] = ["KineticHookSlam"]
    if has_blender_asset or parallax_score >= 12.0:
        rotation.extend(["Perspective3DStage", "DataSplitScene", "SpotlightCropScene"])
    elif text_ratio >= 0.08:
        rotation.extend(["DataSplitScene", "Perspective3DStage", "SpotlightCropScene"])
    else:
        rotation.extend(["SpotlightCropScene", "Perspective3DStage", "DataSplitScene"])

    scene_blocks: list[dict[str, Any]] = []
    for idx in range(len(bounds) - 1):
        t0, t1 = bounds[idx], bounds[idx + 1]
        if idx == 0:
            block_type = "KineticHookSlam"
            trans = "hard_cut"
        else:
            # Never repeat the same scene block back-to-back
            cand = rotation[idx % len(rotation)]
            if cand == scene_blocks[-1]["blockType"]:
                cand = rotation[(idx + 1) % len(rotation)]
            block_type = cand
            if v_trans_events:
                trans = str(v_trans_events[(idx - 1) % len(v_trans_events)].get("type") or ("whip_slide" if is_long else "hard_cut"))
            else:
                trans = ("hard_cut", "whip_slide", "scale_punch", "flash")[(idx - 1) % 4]
        accent_hex = d_hex[idx % len(d_hex)] if d_hex else ""
        scene_blocks.append(
            {
                "index": idx,
                "blockType": block_type,
                "startSec": round(t0, 3),
                "endSec": round(t1, 3),
                "transition": trans,
                "accentHex": accent_hex,
                "format": "long" if is_long else "short",
                "cameraMode": "parallax" if block_type == "Perspective3DStage" else ("zoom_in" if block_type == "SpotlightCropScene" else "snap"),
            }
        )

    # Onset-synced SFX cues mapped directly from viral sfx_timestamps + hard cuts (0.28-0.35 clean ducking range)
    sfx_cues: list[dict[str, Any]] = [
        {"type": "impact_hit", "file": SFX_FILE_MAP["impact_hit"], "timeSec": 0.0, "volume": 0.34, "reason": "hook_slam_start"}
    ]
    used_ts = [0.0]

    def _add_cue(kind: str, ts: float, vol: float, reason: str) -> None:
        t = round(float(ts), 3)
        if t < 0.05 or t > dur - 0.15:
            return
        min_gap = 0.85 if is_long else 0.32
        if any(abs(t - prev) < min_gap for prev in used_ts):
            return
        k = kind if kind in SFX_FILE_MAP else "ui_pop"
        sfx_cues.append({"type": k, "file": SFX_FILE_MAP[k], "timeSec": t, "volume": round(max(0.28, min(0.35, vol)), 3), "reason": reason})
        used_ts.append(t)

    # 1) Map extracted viral audio onset peaks tiled within duration
    v_peaks = list(((v_bp.get("audio_transients") or {}).get("peaks")) or [])
    for pk in v_peaks:
        pt = float(pk.get("sec") or 0.0)
        if 0.25 <= pt < dur - 0.2:
            _add_cue(str(pk.get("suggested_sfx") or "ui_pop"), pt, 0.29, "viral_sfx_onset")

    # 2) Guarantee crisp SFX accent aligned to cut boundaries
    for blk in scene_blocks[1:]:
        ct = float(blk["startSec"])
        tr = blk["transition"]
        if tr == "whip_slide":
            _add_cue("whoosh", max(0.05, ct - 0.08), 0.32, "cut_whip_slide")
        elif tr == "flash":
            _add_cue("impact_hit", ct, 0.33, "cut_flash")
        elif tr == "scale_punch":
            _add_cue("ui_pop", ct, 0.30, "cut_scale_punch")
        else:
            _add_cue("whoosh" if blk["index"] % 2 == 1 else "ui_pop", max(0.05, ct - 0.05), 0.31, "hard_cut")

    # 3) Subtle riser leading into final beat payoff
    if dur >= 4.0:
        _add_cue("riser", max(0.5, dur - 2.3), 0.28, "ending_riser")

    sfx_cues.sort(key=lambda c: c["timeSec"])
    return {"sceneBlocks": scene_blocks, "sfxCues": sfx_cues}


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract 7-aspect measurable JSON blueprint from an MP4.")
    parser.add_argument("--input", required=True, help="Path to MP4 video")
    parser.add_argument("--output", required=True, help="Path to output JSON blueprint")
    parser.add_argument("--role", choices=["drive", "viral", "viral_long", "rendered", "reference"], default="reference")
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
                "schema_version": bp["schema_version"],
                "role": bp["role"],
                "available": bp["available"],
                "duration_sec": bp["duration_sec"],
                "cut_count": bp["cut_count"],
                "cuts_per_min": bp["cuts_per_min"],
                "avg_shot_duration_sec": bp["avg_shot_duration_sec"],
                "edge_density": bp["visual_density"]["avg_edge_density"],
                "parallax_score": bp["depth_motion_profile"]["parallax_score"],
                "transition_counts": bp["transition_types"]["counts"],
                "text_zone_ratio": bp["typography_zones"]["text_zone_ratio"],
                "hex_codes": bp["dominant_palette"]["hex_codes"],
                "sfx_peak_count": bp["audio_transients"]["peak_count"],
                "output": os.path.abspath(args.output),
            },
            indent=2,
        )
    )
    return 0 if bp["available"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
