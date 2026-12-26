#!/usr/bin/env python3
"""Agent 2 — Daily Dual-Format Competitor Hunter (Shorts + Long-Form).

Scans rotating AI/tech search queries via `yt-dlp` for faceless & AI-avatar
channels (never locked to one channel), ranks candidates by views + engagement:
    score = view_count * (1 + 5 * ((like_count + 2 * comment_count) / max(view_count, 1)))

Shorts Track (<60s):
  - Downloads ONLY the #1 winner (<=480p) into /tmp (always deleted in finally:)
  - Measures cut density & shot lengths via scenedetect (ffmpeg fallback)
  - Analyzes editing craft with gemini-2.5-flash (when GEMINI_API_KEY is set)
  - Updates `config/optimization_rules.json` (never touching Presenter2D or OriginalTTSVoice)

Long-Form Track (8-20 min):
  - Downloads winner's thumbnail (maxresdefault.jpg -> hqdefault.jpg) to /tmp
  - Extracts color contrast, dominant colors, focal point, word count, emotion & layout
    via gemini-2.5-flash + deterministic Pillow luminance/contrast stats
  - Uses `yt-dlp --download-sections` to grab ONLY the opening hook (0:00-0:60)
    and ending CTA (last 45s) — never full 15-min files!
  - Always deletes ALL /tmp media inside finally:
  - Updates `config/longform_rules.json`

Also writes combined Shorts + Long-Form diagnostic audit to `reports/latest_audit.md`.
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]

SHORTS_QUERIES = [
    "AI news explained #shorts",
    "new AI tools 2026 #shorts",
    "OpenAI Claude news #shorts",
    "AI coding agent update #shorts",
    "tech news AI update #shorts",
]

LONGFORM_QUERIES = [
    "this week in AI news explained",
    "AI news roundup breakdown 2026",
    "OpenAI Claude DeepSeek news explained",
    "biggest AI breakthroughs this week",
    "AI tools and coding news deep dive",
]

FACELESS_HINTS = (
    "ai news", "explained", "roundup", "recap", "weekly", "daily", "breakdown",
    "deep dive", "tools", "tech news", "brief", "update", "openai", "claude",
    "deepseek", "coding", "agent", "llm", "news",
)
EXCLUDE_HINTS = ("podcast", "full interview", "livestream", "live stream", "joe rogan", "music video", "reaction")


def engagement_score(views: int, likes: int, comments: int) -> float:
    v = max(0, int(views or 0))
    l = max(0, int(likes or 0))
    c = max(0, int(comments or 0))
    return v * (1.0 + 5.0 * ((l + 2.0 * c) / max(v, 1)))


def _pick_rotating_query(queries: list, seed_offset: int = 0) -> str:
    doy = datetime.now(timezone.utc).timetuple().tm_yday
    return queries[(doy + seed_offset) % len(queries)]


def _is_faceless_candidate(entry: dict) -> bool:
    title = (entry.get("title") or "").lower()
    desc = (entry.get("description") or "").lower()
    blob = f"{title} {desc}"
    if any(ex in title for ex in EXCLUDE_HINTS):
        return False
    return any(h in blob for h in FACELESS_HINTS) or True  # soft boost in ranking below


def discover_top_videos(query: str, min_dur: int, max_dur: int, limit: int = 12, short_filter: bool = False) -> list:
    import urllib.parse
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "ignoreerrors": True,
    }
    raw_entries = []
    if short_filter:
        q_enc = urllib.parse.quote_plus(query)
        search_target = f"https://www.youtube.com/results?search_query={q_enc}&sp=EgIYAQ%3D%3D"
        ydl_opts["playlistend"] = max(limit, 30)
    else:
        search_target = f"ytsearch{limit}:{query}"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(search_target, download=False)
        raw_entries = [e for e in (info or {}).get("entries") or [] if e]

    filtered = []
    for e in raw_entries:
        dur = e.get("duration") or 0
        if short_filter and dur == 0:
            continue
        if dur and not (min_dur <= dur <= max_dur):
            continue
        title = (e.get("title") or "").lower()
        if any(ex in title for ex in EXCLUDE_HINTS):
            continue
        filtered.append(e)

    # Sort preliminarily by views, then fetch real like/comment counts for top 5
    filtered.sort(key=lambda x: -(x.get("view_count") or 0))
    detailed = []
    detail_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
    }
    with yt_dlp.YoutubeDL(detail_opts) as ydl:
        for e in filtered[:6]:
            vid = e.get("id")
            url = e.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else "")
            if not url:
                continue
            try:
                full = ydl.extract_info(url, download=False)
            except Exception:
                full = None
            if not full:
                continue
            dur = int(full.get("duration") or 0)
            if not (min_dur <= dur <= max_dur):
                continue
            views = int(full.get("view_count") or 0)
            likes = int(full.get("like_count") or 0)
            comments = int(full.get("comment_count") or 0)
            score = engagement_score(views, likes, comments)
            faceless_bonus = 1.12 if any(h in (full.get("title", "") + " " + full.get("uploader", "")).lower() for h in FACELESS_HINTS) else 1.0
            detailed.append(
                {
                    "id": full.get("id"),
                    "title": full.get("title", ""),
                    "channel": full.get("uploader") or full.get("channel") or "Unknown",
                    "channelId": full.get("channel_id") or "",
                    "url": full.get("webpage_url") or url,
                    "durationSec": dur,
                    "viewCount": views,
                    "likeCount": likes,
                    "commentCount": comments,
                    "score": round(score * faceless_bonus, 1),
                    "thumbnail": full.get("thumbnail") or "",
                    "description": (full.get("description") or "")[:400],
                }
            )
    detailed.sort(key=lambda x: -x["score"])
    return detailed


def measure_cuts(video_path: str) -> dict:
    """Measure cut density & average shot length via scenedetect (ffmpeg fallback)."""
    dur = 0.0
    ffprobe = shutil.which("ffprobe")
    if ffprobe and os.path.exists(video_path):
        try:
            out = subprocess.check_output(
                [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            dur = float(out)
        except Exception:
            dur = 0.0

    cuts = 0
    method = "none"
    try:
        from scenedetect import ContentDetector, detect

        scenes = detect(video_path, ContentDetector(threshold=26.0))
        cuts = max(0, len(scenes) - 1) if scenes else 0
        method = "scenedetect"
    except Exception:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg and os.path.exists(video_path):
            try:
                proc = subprocess.run(
                    [ffmpeg, "-i", video_path, "-vf", "select='gt(scene,0.3)',showinfo", "-f", "null", "-"],
                    capture_output=True,
                    text=True,
                    timeout=45,
                )
                cuts = len(re.findall(r"pts_time:", proc.stderr or ""))
                method = "ffmpeg_scene"
            except Exception:
                pass

    shots = cuts + 1
    avg_shot_len = round(dur / float(max(1, shots)), 2) if dur > 0 else 2.2
    cuts_per_min = round((cuts / max(1.0, dur)) * 60.0, 1) if dur > 0 else 0.0
    return {
        "durationSec": round(dur, 2),
        "cutCount": cuts,
        "shotCount": shots,
        "avgShotLengthSec": avg_shot_len,
        "cutsPerMin": cuts_per_min,
        "method": method,
    }


def analyze_thumbnail_local(thumb_path: str) -> dict:
    """Deterministic Pillow color, luminance, and contrast analysis of thumbnail."""
    from PIL import Image, ImageStat

    img = Image.open(thumb_path).convert("RGB")
    small = img.resize((160, 90))
    colors = small.quantize(colors=4, method=2).convert("RGB").getcolors(160 * 90) or []
    colors.sort(key=lambda x: -x[0])

    def to_hex(rgb):
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

    def lum(rgb):
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    palette_hex = [to_hex(rgb) for _, rgb in colors[:3]] or ["#0f172a", "#38bdf8", "#facc15"]
    stat = ImageStat.Stat(small.convert("L"))
    contrast_std = round(float(stat.stddev[0]), 1)
    bright_mean = round(float(stat.mean[0]), 1)
    lums = [lum(rgb) for _, rgb in colors[:3]]
    has_high_contrast = (max(lums) - min(lums) >= 85) if len(lums) >= 2 else (contrast_std >= 52)
    return {
        "dominantColors": palette_hex,
        "dominantBg": palette_hex[0],
        "accentPrimary": palette_hex[1] if len(palette_hex) > 1 else "#38bdf8",
        "accentSecondary": palette_hex[2] if len(palette_hex) > 2 else "#facc15",
        "luminanceMean": bright_mean,
        "contrastStd": contrast_std,
        "highContrast": bool(has_high_contrast),
    }


def _get_gemini_client():
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai

        return genai.Client(api_key=api_key)
    except Exception:
        return None


def analyze_media_with_gemini(prompt: str, file_path: str, mime_type: str = "") -> dict:
    """Analyze a small /tmp video clip or thumbnail via gemini-2.5-flash when API key exists."""
    client = _get_gemini_client()
    if not client or not file_path or not os.path.exists(file_path):
        return {}
    uploaded = None
    try:
        if mime_type.startswith("image/"):
            with open(file_path, "rb") as f:
                data = f.read()
            from google.genai import types

            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[types.Part.from_bytes(data=data, mime_type=mime_type), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resp.text or "{}")

        uploaded = client.files.upload(file=file_path)
        import time

        for _ in range(20):
            if getattr(uploaded.state, "name", "") != "PROCESSING":
                break
            time.sleep(2)
            uploaded = client.files.get(name=uploaded.name)
        from google.genai import types

        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[uploaded, prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(resp.text or "{}")
    except Exception as exc:
        print(f"WARN: gemini-2.5-flash analysis skipped ({exc})")
        return {}
    finally:
        if uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass


def download_thumbnail(video_id: str, fallback_url: str, out_path: str) -> str:
    candidates = [
        f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
        f"https://i.ytimg.com/vi/{video_id}/sddefault.jpg",
        f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    ]
    if fallback_url:
        candidates.append(fallback_url)
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read()
                if len(raw) >= 4000:
                    with open(out_path, "wb") as f:
                        f.write(raw)
                    return url
        except Exception:
            continue
    return ""


def _ytdlp_js_args() -> list:
    if shutil.which("node"):
        return ["--js-runtimes", "node", "--remote-components", "ejs:github"]
    return []


def download_short_video(url: str, out_path: str) -> bool:
    cmd = [
        "yt-dlp",
        *_ytdlp_js_args(),
        "-f", "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/b[height<=480]/worst",
        "--merge-output-format", "mp4",
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        "-o", out_path,
        url,
    ]
    proc = subprocess.run(cmd, timeout=90, capture_output=True, text=True)
    return proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 10_000


def download_video_section(url: str, start_sec: int, end_sec: int, out_path: str) -> bool:
    """Use yt-dlp --download-sections to fetch ONLY hook (0-60s) or ending CTA (last 45s)."""
    fmt_ts = lambda s: f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"
    section = f"*{fmt_ts(max(0, start_sec))}-{fmt_ts(max(start_sec + 1, end_sec))}"
    cmd = [
        "yt-dlp",
        *_ytdlp_js_args(),
        "--download-sections", section,
        "-f", "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/b[height<=480]/worst",
        "--force-keyframes-at-cuts",
        "--merge-output-format", "mp4",
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        "-o", out_path,
        url,
    ]
    proc = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
    return proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 5_000


def run_shorts_track(query: str) -> dict:
    print(f"[Shorts Track] Searching: {query}")
    candidates = discover_top_videos(query, min_dur=15, max_dur=62, limit=30, short_filter=True)
    if not candidates:
        return {"status": "no_candidates", "query": query}

    winner = candidates[0]
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_short_")
    cleaned = False
    try:
        clip_path = os.path.join(tmp_dir, "short_winner.mp4")
        downloaded = download_short_video(winner["url"], clip_path)
        cuts_info = measure_cuts(clip_path) if downloaded else {"durationSec": winner["durationSec"], "avgShotLengthSec": 2.1, "cutsPerMin": 26.0, "method": "fallback"}
        gemini_info = {}
        if downloaded:
            gemini_info = analyze_media_with_gemini(
                'Analyze this winning short-form AI/tech video editing craft. Return JSON with keys: '
                '{"hookStyle": string, "cardEntranceStyle": "spring_punch"|"slide_whip"|"scale_snap"|"blur_glide", '
                '"transitionStyle": "whip_slide"|"scale_through"|"blur_swap"|"flash_cut", '
                '"zoomIntensity": "subtle"|"medium"|"high", '
                '"captionAnimation": "selection_snap"|"pop_bounce"|"slide_rise"|"pulse_glow", '
                '"sfxDensity": "low"|"medium"|"high", '
                '"hookIntensity": "normal"|"high"|"ultra", '
                '"endingStyle": "comment_bait_split"|"seamless_loop"|"hybrid_loop_split", '
                '"keyTakeaway": string}',
                clip_path,
                mime_type="video/mp4",
            )
        # Derive safe pacing rule from measured shot lengths
        measured_hold = float(cuts_info.get("avgShotLengthSec") or 2.1)
        recommended_hold = round(max(1.3, min(2.6, measured_hold)), 2)

        return {
            "status": "ok",
            "query": query,
            "winner": winner,
            "candidatesChecked": len(candidates),
            "downloaded": downloaded,
            "cutMetrics": cuts_info,
            "geminiUsed": bool(gemini_info),
            "geminiInsights": gemini_info,
            "recommendedRules": {
                "maxMicroFrameHoldSec": recommended_hold,
                "cardEntranceStyle": gemini_info.get("cardEntranceStyle", "spring_punch"),
                "transitionStyle": gemini_info.get("transitionStyle", "whip_slide"),
                "zoomIntensity": gemini_info.get("zoomIntensity", "medium" if measured_hold < 2.2 else "subtle"),
                "captionAnimation": gemini_info.get("captionAnimation", "selection_snap"),
                "sfxDensity": gemini_info.get("sfxDensity", "high" if measured_hold < 1.8 else "medium"),
                "hookIntensity": gemini_info.get("hookIntensity", "high"),
                "endingStyle": gemini_info.get("endingStyle", "comment_bait_split"),
            },
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        cleaned = not os.path.exists(tmp_dir)
        print(f"[Shorts Track] /tmp cleanup verified={cleaned} ({tmp_dir})")


def run_longform_track(query: str) -> dict:
    print(f"[Long-Form Track] Searching: {query}")
    candidates = discover_top_videos(query, min_dur=480, max_dur=1200, limit=14)
    if not candidates:
        return {"status": "no_candidates", "query": query}

    winner = candidates[0]
    dur = int(winner["durationSec"])
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_long_")
    try:
        # 1. Thumbnail download + local color/contrast + Gemini blueprint
        thumb_path = os.path.join(tmp_dir, "thumb.jpg")
        thumb_url = download_thumbnail(winner["id"], winner.get("thumbnail", ""), thumb_path)
        thumb_local = analyze_thumbnail_local(thumb_path) if os.path.exists(thumb_path) else {}
        thumb_gemini = analyze_media_with_gemini(
            'Analyze this winning YouTube AI/tech thumbnail. Return JSON with keys: '
            '{"textWordCount": int, "emotion": string, "focalPoint": string, '
            '"layout": string, "colorContrast": string, "badgeSuggestion": string, "whyItClicks": string}',
            thumb_path,
            mime_type="image/jpeg",
        ) if os.path.exists(thumb_path) else {}

        # 2. Download ONLY opening hook (0:00-0:60) and ending CTA (last 45s)
        hook_path = os.path.join(tmp_dir, "hook_0_60.mp4")
        end_path = os.path.join(tmp_dir, "ending_45s.mp4")
        hook_ok = download_video_section(winner["url"], 0, min(60, dur), hook_path)
        end_ok = download_video_section(winner["url"], max(0, dur - 45), dur, end_path)

        hook_cuts = measure_cuts(hook_path) if hook_ok else {"durationSec": 60, "avgShotLengthSec": 4.5, "cutsPerMin": 12.0, "method": "fallback"}
        end_cuts = measure_cuts(end_path) if end_ok else {"durationSec": 45, "avgShotLengthSec": 6.0, "cutsPerMin": 9.0, "method": "fallback"}

        hook_gemini = analyze_media_with_gemini(
            'Analyze this 0-60s opening hook of a winning AI/tech YouTube video. Return JSON: '
            '{"introHookSec": int, "openLoop": bool, "style": string, "titleFormula": string, "takeaway": string}',
            hook_path,
            mime_type="video/mp4",
        ) if hook_ok else {}
        end_gemini = analyze_media_with_gemini(
            'Analyze this final 45s ending CTA of a winning AI/tech YouTube video. Return JSON: '
            '{"style": string, "ctaPattern": string, "takeaway": string}',
            end_path,
            mime_type="video/mp4",
        ) if end_ok else {}

        # Derive clean title formula from winner title structure without copying verbatim
        w_title = winner["title"]
        has_num = bool(re.search(r"\b\d+\b", w_title))
        inferred_formula = (
            "{theme_hook}: {count} AI Shifts Explained ({year})"
            if has_num
            else "{theme_hook} — Everything That Changed ({year})"
        )

        blueprint = {
            "dominantBg": thumb_local.get("dominantBg", "#0f172a"),
            "accentPrimary": thumb_local.get("accentPrimary", "#38bdf8"),
            "accentSecondary": thumb_local.get("accentSecondary", "#facc15"),
            "highContrast": thumb_local.get("highContrast", True),
            "contrastStd": thumb_local.get("contrastStd"),
            "textWordCountMax": max(2, min(5, int(thumb_gemini.get("textWordCount") or 4))),
            "emotion": thumb_gemini.get("emotion") or "curiosity_urgency",
            "focalPoint": thumb_gemini.get("focalPoint") or "host_plus_hero_stat",
            "layout": thumb_gemini.get("layout") or "split_left_text_right_host",
            "badgeText": (thumb_gemini.get("badgeSuggestion") or "WEEKLY AI BRIEF")[:20].upper(),
        }

        return {
            "status": "ok",
            "query": query,
            "winner": winner,
            "candidatesChecked": len(candidates),
            "thumbnailUrl": thumb_url,
            "thumbnailAnalysis": {"local": thumb_local, "gemini": thumb_gemini},
            "hookSectionDownloaded": hook_ok,
            "endingSectionDownloaded": end_ok,
            "hookCutMetrics": hook_cuts,
            "endingCutMetrics": end_cuts,
            "geminiUsed": bool(thumb_gemini or hook_gemini or end_gemini),
            "hookInsights": hook_gemini,
            "endingInsights": end_gemini,
            "recommendedLongform": {
                "titleFormula": hook_gemini.get("titleFormula") or inferred_formula,
                "thumbnailBlueprint": blueprint,
                "introHookSec": max(18, min(38, int(hook_gemini.get("introHookSec") or 28))),
                "visualChangeSec": round(max(3.0, min(9.0, float(hook_cuts.get("avgShotLengthSec") or 5.5))), 1),
                "endingStyle": end_gemini.get("style") or "next_video_bridge_plus_question",
            },
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        cleaned = not os.path.exists(tmp_dir)
        print(f"[Long-Form Track] /tmp cleanup verified={cleaned} ({tmp_dir})")


def update_rules_files(shorts_res: dict, long_res: dict, shorts_path: str, long_path: str, dry_run: bool = False):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if dry_run:
        return

    if shorts_res.get("status") == "ok" and os.path.exists(shorts_path):
        with open(shorts_path, "r", encoding="utf-8") as f:
            sr = json.load(f)
        for k, v in (shorts_res.get("recommendedRules") or {}).items():
            sr[k] = v
        sr.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        w = shorts_res["winner"]
        sr["lastCompetitorBenchmark"] = {
            "date": now_iso,
            "query": shorts_res["query"],
            "title": w["title"],
            "channel": w["channel"],
            "url": w["url"],
            "score": w["score"],
            "views": w["viewCount"],
            "likes": w["likeCount"],
            "comments": w["commentCount"],
            "avgShotLengthSec": shorts_res["cutMetrics"].get("avgShotLengthSec"),
            "cutsPerMin": shorts_res["cutMetrics"].get("cutsPerMin"),
            "geminiUsed": shorts_res["geminiUsed"],
        }
        sr["updatedAt"] = now_iso
        with open(shorts_path, "w", encoding="utf-8") as f:
            json.dump(sr, f, indent=2)

    if long_res.get("status") == "ok" and os.path.exists(long_path):
        with open(long_path, "r", encoding="utf-8") as f:
            lr = json.load(f)
        rec = long_res.get("recommendedLongform") or {}
        if rec.get("titleFormula"):
            lr["titleFormula"] = rec["titleFormula"]
        if rec.get("thumbnailBlueprint"):
            lr["thumbnailBlueprint"] = rec["thumbnailBlueprint"]
        lr.setdefault("chapterRhythm", {})["introHookSec"] = rec.get("introHookSec", 28)
        lr["chapterRhythm"]["visualChangeSec"] = rec.get("visualChangeSec", 6.0)
        lr.setdefault("introHookPattern", {})["durationSec"] = rec.get("introHookSec", 28)
        lr.setdefault("endingCtaPattern", {})["style"] = rec.get("endingStyle", "next_video_bridge_plus_question")
        lr.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        w = long_res["winner"]
        lr["lastCompetitorBenchmark"] = {
            "date": now_iso,
            "query": long_res["query"],
            "title": w["title"],
            "channel": w["channel"],
            "url": w["url"],
            "durationSec": w["durationSec"],
            "score": w["score"],
            "views": w["viewCount"],
            "likes": w["likeCount"],
            "comments": w["commentCount"],
            "hookCutsPerMin": long_res["hookCutMetrics"].get("cutsPerMin"),
            "endingCutsPerMin": long_res["endingCutMetrics"].get("cutsPerMin"),
            "geminiUsed": long_res["geminiUsed"],
        }
        lr["updatedAt"] = now_iso
        with open(long_path, "w", encoding="utf-8") as f:
            json.dump(lr, f, indent=2)


def write_audit_report(retention_path: str, shorts_res: dict, long_res: dict, audit_path: str = "reports/latest_audit.md"):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    retention = {}
    if retention_path and os.path.exists(retention_path):
        with open(retention_path, "r", encoding="utf-8") as f:
            retention = json.load(f)

    lines = [
        f"# MojaWire Daily Optimization Audit — {now_iso}",
        "",
        "**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else adapts daily.",
        "",
        "## Agent 1 — Channel Retention Analyst",
        f"- Status: `{retention.get('status', 'not_run')}`",
    ]
    for note in (retention.get("recommendations") or {}).get("notes") or ["No live retention notes yet."]:
        lines.append(f"- {note}")

    lines.extend(["", "## Agent 2 — Daily Competitor Hunter (Shorts `<60s`)"])
    if shorts_res.get("status") == "ok":
        w = shorts_res["winner"]
        cm = shorts_res["cutMetrics"]
        lines.extend(
            [
                f"- Query: `{shorts_res['query']}` ({shorts_res['candidatesChecked']} candidates ranked)",
                f"- Winner: **[{w['title']}]({w['url']})** — {w['channel']}",
                f"- Stats: `{w['viewCount']:,}` views | `{w['likeCount']:,}` likes | `{w['commentCount']:,}` comments | score `{w['score']:,.1f}`",
                f"- Cuts: `{cm['cutsPerMin']}` cuts/min (`avgShotLengthSec={cm['avgShotLengthSec']}s`, method=`{cm['method']}`)",
                f"- Gemini `gemini-2.5-flash` used: `{shorts_res['geminiUsed']}`",
                f"- Updated `config/optimization_rules.json`: `{json.dumps(shorts_res['recommendedRules'])}`",
            ]
        )
    else:
        lines.append(f"- Status: `{shorts_res.get('status')}` (query: `{shorts_res.get('query')}`)")

    lines.extend(["", "## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`)"])
    if long_res.get("status") == "ok":
        w = long_res["winner"]
        rec = long_res["recommendedLongform"]
        lines.extend(
            [
                f"- Query: `{long_res['query']}` ({long_res['candidatesChecked']} candidates ranked)",
                f"- Winner: **[{w['title']}]({w['url']})** — {w['channel']} (`{w['durationSec']}s`)",
                f"- Stats: `{w['viewCount']:,}` views | `{w['likeCount']:,}` likes | `{w['commentCount']:,}` comments | score `{w['score']:,.1f}`",
                f"- Sections downloaded: hook 0–60s=`{long_res['hookSectionDownloaded']}` ({long_res['hookCutMetrics']['cutsPerMin']} cuts/min), ending 45s=`{long_res['endingSectionDownloaded']}` ({long_res['endingCutMetrics']['cutsPerMin']} cuts/min)",
                f"- Thumbnail blueprint: `{json.dumps(rec['thumbnailBlueprint'])}`",
                f"- Title formula: `{rec['titleFormula']}`",
                f"- Gemini `gemini-2.5-flash` used: `{long_res['geminiUsed']}`",
            ]
        )
    else:
        lines.append(f"- Status: `{long_res.get('status')}` (query: `{long_res.get('query')}`)")

    os.makedirs(os.path.dirname(os.path.abspath(audit_path)), exist_ok=True)
    with open(audit_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote diagnostic audit -> {audit_path}")


def main():
    parser = argparse.ArgumentParser(description="Agent 2 — Dual-format AI/tech Competitor Hunter.")
    parser.add_argument("--shorts-query", default="")
    parser.add_argument("--longform-query", default="")
    parser.add_argument("--shorts-rules", default="config/optimization_rules.json")
    parser.add_argument("--longform-rules", default="config/longform_rules.json")
    parser.add_argument("--retention-report", default="state/retention_report.json")
    parser.add_argument("--audit-out", default="reports/latest_audit.md")
    parser.add_argument("--json-out", default="")
    parser.add_argument("--dry-run", action="store_true", help="Do not overwrite config/*.json rules")
    args = parser.parse_args()

    s_q = args.shorts_query or _pick_rotating_query(SHORTS_QUERIES, 0)
    l_q = args.longform_query or _pick_rotating_query(LONGFORM_QUERIES, 2)

    shorts_res = run_shorts_track(s_q)
    long_res = run_longform_track(l_q)

    update_rules_files(shorts_res, long_res, args.shorts_rules, args.longform_rules, dry_run=args.dry_run)
    write_audit_report(args.retention_report, shorts_res, long_res, audit_path=args.audit_out)

    payload = {"shorts": shorts_res, "longform": long_res}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    print(json.dumps({"shortsStatus": shorts_res.get("status"), "longformStatus": long_res.get("status")}, indent=2))


if __name__ == "__main__":
    main()
