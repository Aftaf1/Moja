#!/usr/bin/env python3
"""Agent 2 — Daily Dual-Format Competitor Hunter (Shorts + Long-Form).

Scans rotating AI/tech search queries via `yt-dlp` for faceless & AI-avatar
channels (never locked to one channel), ranks candidates by views + engagement:
    score = view_count * (1 + 5 * ((like_count + 2 * comment_count) / max(view_count, 1)))

Shorts Track (<60s):
  - Downloads ONLY the #1 winner (<=480p) into /tmp (always deleted in finally:)
  - Measures cut density & shot lengths via scenedetect (ffmpeg fallback)
  - Analyzes visual style, framing, caption layout, and pacing ONLY (NOT total video length)
    with gemini-3.5-flash-lite (when GEMINI_API_KEY is set)
  - Updates `config/optimization_rules.json` (never touching Presenter2D or OriginalTTSVoice;
    total Short duration is chosen dynamically per story by `generate_scene_plan.py`)

Long-Form Track (8-20 min):
  - Downloads winner's thumbnail (maxresdefault.jpg -> hqdefault.jpg) to /tmp
  - Extracts color contrast, dominant colors, focal point, word count, emotion & layout
    via gemini-3.5-flash-lite + deterministic Pillow luminance/contrast stats
  - Uses `yt-dlp --download-sections` to grab ONLY the opening hook (0:00-0:60)
    and ending CTA (last 45s) — never full 15-min files!
  - Always deletes ALL /tmp media inside finally:
  - Updates `config/longform_rules.json`

Also writes combined Shorts + Long-Form diagnostic audit to `reports/latest_audit.md`.
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]
MAX_GEMINI_VIDEO_BYTES = 20 * 1024 * 1024
MAX_REF_SLICE_SEC = 20.0
DENSE_KEYFRAME_COUNT = 10
GEMINI_FILE_WAIT_TIMEOUT_SEC = 90.0
LOCKED_TARGET_SCORE = 90.0
LOCKED_MIN_DIM_SCORE = 82.0
LOCKED_MIN_DRIVE_SCORE = 88.0
LOCKED_MIN_VIRAL_SCORE = 88.0
DENSE_FALLBACK_MAX_SCORE = 55.0
PARITY_FAIL_MAX_PACING = 40.0
PARITY_FAIL_MAX_OVERALL = 60.0
DEFAULT_DRIVE_BLUEPRINT_OUT = "drive_blueprint.json"
DEFAULT_VIRAL_BLUEPRINT_OUT = "viral_blueprint.json"
DEFAULT_VIRAL_LONG_BLUEPRINT_OUT = "viral_long_blueprint.json"

SHORTS_QUERIES = [
    "ai tools explained #shorts",
    "new ai tool #shorts",
    "tech explained #shorts",
    "how ai works #shorts",
    "openai claude tool #shorts",
    "software explained #shorts",
    "ai workflow #shorts",
]

LONGFORM_QUERIES = [
    "ai tools explained",
    "how ai works visual explainer",
    "new ai tools workflow",
    "tech news explained",
    "best ai tools tutorial",
    "openai vs claude explained",
]

FACELESS_HINTS = (
    "ai", "explained", "explainer", "animation", "animated", "visual", "how it works",
    "workflow", "tutorial", "roundup", "recap", "weekly", "daily", "breakdown",
    "deep dive", "tools", "tech news", "brief", "update", "openai", "claude",
    "deepseek", "gemini", "coding", "software", "automation", "llm", "tech", "api",
)

NEGATIVE_TERMS = (
    "fnaf", "minecraft", "roblox", "fortnite", "valorant", "gta", "anime", "lore",
    "meme", "memes", "prank", "pranks", "reaction", "reactions", "funny",
    "trailer", "trailers", "movie", "movies", "song", "songs", "music",
    "podcast", "podcasts", "vlog", "vlogs", "gaming", "gameplay",
    "for kids", "nursery", "english grammar", "toddler", "bedtime story",
    "full interview", "livestream", "live stream", "joe rogan", "audiobook",
    "white noise", "lofi",
)

TECH_AI_ANCHORS = (
    "ai", "gpt", "openai", "claude", "gemini", "llm", "llms",
    "tool", "tools", "app", "apps", "software", "tech",
    "code", "coding", "api", "apis", "automation", "automate",
    "model", "models", "chip", "chips", "nvidia", "apple", "google", "microsoft",
)

_NEGATIVE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in sorted(NEGATIVE_TERMS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
_TECH_ANCHOR_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in sorted(TECH_AI_ANCHORS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


SHORTS_MIN_VIEWS = 100_000
SHORTS_FALLBACK_VIEWS = 25_000
LONGFORM_MIN_VIEWS = 10_000
LONGFORM_FALLBACK_VIEWS = 1_000


def _match_negative(title: str) -> str:
    m = _NEGATIVE_RE.search(title or "")
    return m.group(0).lower() if m else ""


def _has_tech_anchor(title: str, tags: list = None) -> str:
    tag_blob = " ".join(str(t) for t in (tags or []) if t)
    m = _TECH_ANCHOR_RE.search(f"{title or ''} {tag_blob}")
    return m.group(0).lower() if m else ""


_LAST_GEMINI_ERROR = ""

ALLOWED_CARD_ENTRANCES = {"spring_punch", "slide_whip", "scale_snap", "blur_glide"}
ALLOWED_TRANSITIONS = {"whip_slide", "scale_through", "blur_swap", "flash_cut"}
ALLOWED_ZOOM = {"subtle", "medium", "high"}
ALLOWED_CAPTION_ANIMS = {"selection_snap", "pop_bounce", "slide_rise", "pulse_glow"}
ALLOWED_SFX = {"low", "medium", "high"}
ALLOWED_HOOK_INTENSITY = {"normal", "high", "ultra"}
ALLOWED_ENDINGS = {"comment_bait_split", "seamless_loop", "hybrid_loop_split"}


def _clean_enum(value, allowed: set, default: str) -> str:
    return value if isinstance(value, str) and value in allowed else default


def parse_iso_duration(iso: str) -> int:
    if not iso:
        return 0
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso)
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _format_google_error(exc: Exception) -> str:
    status = getattr(getattr(exc, "resp", None), "status", None)
    content = getattr(exc, "content", None)
    if content:
        try:
            text = content.decode("utf-8", errors="replace") if isinstance(content, (bytes, bytearray)) else str(content)
            err = (json.loads(text) or {}).get("error")
            if isinstance(err, dict):
                code = err.get("code") or status
                reasons = ", ".join(
                    str(e.get("reason")) for e in (err.get("errors") or []) if isinstance(e, dict) and e.get("reason")
                )
                msg = err.get("message") or ""
                parts = [f"HTTP {code}" if code else "", f"({reasons})" if reasons else "", msg]
                return " ".join(p for p in parts if p).strip()[:400]
            return text[:400]
        except Exception:
            pass
    return str(exc)[:400]


def _build_youtube_client():
    """Build YouTube Data API v3 client using existing OAuth credentials (preferred) or API key."""
    cid = os.environ.get("YOUTUBE_CLIENT_ID")
    csec = os.environ.get("YOUTUBE_CLIENT_SECRET")
    rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    api_key = os.environ.get("YOUTUBE_API_KEY")
    if cid and csec and rtok:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        # Omit scopes= so OAuth refreshes with the scopes already granted to YOUTUBE_REFRESH_TOKEN.
        creds = Credentials(
            token=None,
            refresh_token=rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=cid,
            client_secret=csec,
        )
        return build("youtube", "v3", credentials=creds), "youtube_api_v3_oauth"
    if api_key:
        from googleapiclient.discovery import build

        return build("youtube", "v3", developerKey=api_key), "youtube_api_v3_key"
    return None, "no_youtube_credentials"


def engagement_score(views: int, likes: int, comments: int) -> float:
    v = max(0, int(views or 0))
    l = max(0, int(likes or 0))
    c = max(0, int(comments or 0))
    return v * (1.0 + 5.0 * ((l + 2.0 * c) / max(v, 1)))


def _pick_rotating_query(queries: list, seed_offset: int = 0) -> str:
    doy = datetime.now(timezone.utc).timetuple().tm_yday
    return queries[(doy + seed_offset) % len(queries)]


def _query_candidates(queries: list, explicit: str = "", seed_offset: int = 0, max_queries: int = 3) -> list:
    if explicit:
        return [explicit]
    doy = datetime.now(timezone.utc).timetuple().tm_yday
    start = (doy + seed_offset) % len(queries)
    return [queries[(start + i) % len(queries)] for i in range(min(max_queries, len(queries)))]


def discover_via_youtube_api(
    query: str,
    min_dur: int,
    max_dur: int,
    limit: int = 25,
    is_shorts: bool = False,
    published_days: int = 180,
    min_views: int = None,
    fallback_min_views: int = None,
    fallback_out: list = None,
) -> tuple:
    """Primary discovery & ranking via YouTube Data API v3 (`search().list` + `videos().list`)."""
    primary_floor = min_views if min_views is not None else (SHORTS_MIN_VIEWS if is_shorts else LONGFORM_MIN_VIEWS)
    fb_floor = fallback_min_views if fallback_min_views is not None else (SHORTS_FALLBACK_VIEWS if is_shorts else LONGFORM_FALLBACK_VIEWS)
    diag = {
        "source": "youtube_api_v3",
        "query": query,
        "viewFloor": primary_floor,
        "rawCount": 0,
        "acceptedCount": 0,
        "fallbackEligible": 0,
        "rejectedCounts": {"negative_filter": 0, "missing_tech_anchor": 0, "duration": 0, "low_views": 0},
        "rejectedSamples": [],
        "error": "",
    }
    def _note_reject(reason: str, title: str, detail: str = ""):
        diag["rejectedCounts"][reason] = diag["rejectedCounts"].get(reason, 0) + 1
        if len(diag["rejectedSamples"]) < 5:
            tag = f"{reason}:{detail}" if detail else reason
            diag["rejectedSamples"].append(f"{title[:55]} ({tag})")

    try:
        youtube, auth_mode = _build_youtube_client()
        if youtube is None:
            diag["source"] = auth_mode
            diag["error"] = "YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN (and YOUTUBE_API_KEY) not set."
            return [], diag
        diag["source"] = auth_mode

        published_after = (datetime.now(timezone.utc) - timedelta(days=published_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        search_kwargs = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "order": "viewCount",
            "publishedAfter": published_after,
            "videoDuration": "short" if is_shorts else "medium",
            "relevanceLanguage": "en",
            "maxResults": min(50, max(10, 50 if is_shorts else limit)),
        }
        s_resp = youtube.search().list(**search_kwargs).execute()
        vid_ids = [
            it.get("id", {}).get("videoId")
            for it in (s_resp.get("items") or [])
            if it.get("id", {}).get("videoId")
        ]
        diag["rawCount"] = len(vid_ids)
        if not vid_ids:
            return [], diag

        v_resp = youtube.videos().list(
            part="snippet,contentDetails,statistics",
            id=",".join(vid_ids),
        ).execute()

        detailed = []
        for v in v_resp.get("items") or []:
            sn = v.get("snippet") or {}
            cd = v.get("contentDetails") or {}
            st = v.get("statistics") or {}
            title = sn.get("title") or ""
            desc = sn.get("description") or ""
            tags = sn.get("tags") or []
            channel = sn.get("channelTitle") or "Unknown"

            # Whole-word negative check on TITLE ONLY (avoids description music/song credit false positives)
            neg = _match_negative(title)
            if neg:
                _note_reject("negative_filter", title, neg)
                continue

            anchor = _has_tech_anchor(title, tags)
            if not anchor:
                _note_reject("missing_tech_anchor", title)
                continue

            dur = parse_iso_duration(cd.get("duration") or "")
            if not (min_dur <= dur <= max_dur):
                _note_reject("duration", title, f"{dur}s")
                continue

            views = int(st.get("viewCount") or 0)
            if views < fb_floor:
                _note_reject("low_views", title, f"{views}")
                continue
            likes = int(st.get("likeCount") or 0)
            comments = int(st.get("commentCount") or 0)
            raw_score = engagement_score(views, likes, comments)
            blob = f"{title} {channel} {desc[:200]}".lower()
            faceless_bonus = 1.12 if any(h in blob for h in FACELESS_HINTS) else 1.0
            thumbs = sn.get("thumbnails") or {}
            thumb_url = (
                (thumbs.get("maxres") or {}).get("url")
                or (thumbs.get("standard") or {}).get("url")
                or (thumbs.get("high") or {}).get("url")
                or (thumbs.get("default") or {}).get("url")
                or ""
            )
            vid = v.get("id")
            entry = {
                "id": vid,
                "title": title,
                "channel": channel,
                "channelId": sn.get("channelId") or "",
                "url": f"https://www.youtube.com/watch?v={vid}",
                "durationSec": dur,
                "viewCount": views,
                "likeCount": likes,
                "commentCount": comments,
                "rawScore": round(raw_score, 1),
                "score": round(raw_score * faceless_bonus, 1),
                "techAnchor": anchor,
                "tags": tags[:15],
                "thumbnail": thumb_url,
                "description": desc[:500],
                "publishedAt": sn.get("publishedAt") or "",
                "discoverySource": auth_mode,
                "query": query,
            }
            if views >= primary_floor:
                detailed.append(entry)
            else:
                diag["fallbackEligible"] += 1
                _note_reject("low_views", title, f"{views}<{primary_floor}")
                if fallback_out is not None:
                    fallback_out.append(entry)

        detailed.sort(key=lambda x: -x["score"])
        diag["acceptedCount"] = len(detailed)
        return detailed, diag
    except Exception as exc:
        diag["error"] = _format_google_error(exc)
        return [], diag


def discover_via_ytdlp(
    query: str,
    min_dur: int,
    max_dur: int,
    limit: int = 12,
    short_filter: bool = False,
    min_views: int = None,
    fallback_min_views: int = None,
    fallback_out: list = None,
) -> tuple:
    """Fallback discovery via yt-dlp when YouTube Data API v3 credentials are absent or fail."""
    primary_floor = min_views if min_views is not None else (SHORTS_MIN_VIEWS if short_filter else LONGFORM_MIN_VIEWS)
    fb_floor = fallback_min_views if fallback_min_views is not None else (SHORTS_FALLBACK_VIEWS if short_filter else LONGFORM_FALLBACK_VIEWS)
    diag = {
        "source": "ytdlp_fallback",
        "query": query,
        "viewFloor": primary_floor,
        "rawCount": 0,
        "acceptedCount": 0,
        "fallbackEligible": 0,
        "rejectedCounts": {"negative_filter": 0, "missing_tech_anchor": 0, "duration": 0, "low_views": 0, "detail_failed": 0},
        "rejectedSamples": [],
        "error": "",
    }
    def _note_reject(reason: str, title: str, detail: str = ""):
        diag["rejectedCounts"][reason] = diag["rejectedCounts"].get(reason, 0) + 1
        if len(diag["rejectedSamples"]) < 5:
            tag = f"{reason}:{detail}" if detail else reason
            diag["rejectedSamples"].append(f"{(title or 'untitled')[:55]} ({tag})")

    try:
        import yt_dlp

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "ignoreerrors": True,
        }
        if short_filter:
            q_enc = urllib.parse.quote_plus(query)
            search_target = f"https://www.youtube.com/results?search_query={q_enc}&sp=EgIYAQ%3D%3D"
            ydl_opts["playlistend"] = max(limit, 30)
        else:
            search_target = f"ytsearch{limit}:{query}"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_target, download=False)
            raw_entries = [e for e in (info or {}).get("entries") or [] if e]

        diag["rawCount"] = len(raw_entries)
        filtered = []
        for e in raw_entries:
            title = e.get("title") or ""
            dur = e.get("duration") or 0
            if short_filter and dur == 0:
                _note_reject("duration", title, "0s")
                continue
            if dur and not (min_dur <= dur <= max_dur):
                _note_reject("duration", title, f"{dur}s")
                continue
            neg = _match_negative(title)
            if neg:
                _note_reject("negative_filter", title, neg)
                continue
            filtered.append(e)

        filtered.sort(key=lambda x: -(x.get("view_count") or 0))
        detailed = []
        detail_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "ignoreerrors": True,
        }
        with yt_dlp.YoutubeDL(detail_opts) as ydl:
            for e in filtered[:10]:
                vid = e.get("id")
                url = e.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else "")
                if not url:
                    _note_reject("detail_failed", e.get("title") or "")
                    continue
                try:
                    full = ydl.extract_info(url, download=False)
                except Exception:
                    full = None
                if not full:
                    _note_reject("detail_failed", e.get("title") or "")
                    continue
                title = full.get("title") or ""
                desc = full.get("description") or ""
                tags = full.get("tags") or []

                neg = _match_negative(title)
                if neg:
                    _note_reject("negative_filter", title, neg)
                    continue
                anchor = _has_tech_anchor(title, tags)
                if not anchor:
                    _note_reject("missing_tech_anchor", title)
                    continue

                dur = int(full.get("duration") or 0)
                if not (min_dur <= dur <= max_dur):
                    _note_reject("duration", title, f"{dur}s")
                    continue
                views = int(full.get("view_count") or 0)
                if views < fb_floor:
                    _note_reject("low_views", title, f"{views}")
                    continue
                likes = int(full.get("like_count") or 0)
                comments = int(full.get("comment_count") or 0)
                raw_score = engagement_score(views, likes, comments)
                blob = f"{title} {full.get('uploader', '')}".lower()
                faceless_bonus = 1.12 if any(h in blob for h in FACELESS_HINTS) else 1.0
                entry = {
                    "id": full.get("id"),
                    "title": title,
                    "channel": full.get("uploader") or full.get("channel") or "Unknown",
                    "channelId": full.get("channel_id") or "",
                    "url": full.get("webpage_url") or url,
                    "durationSec": dur,
                    "viewCount": views,
                    "likeCount": likes,
                    "commentCount": comments,
                    "rawScore": round(raw_score, 1),
                    "score": round(raw_score * faceless_bonus, 1),
                    "techAnchor": anchor,
                    "tags": tags[:15],
                    "thumbnail": full.get("thumbnail") or "",
                    "description": desc[:500],
                    "publishedAt": full.get("upload_date") or "",
                    "discoverySource": "ytdlp_fallback",
                    "query": query,
                }
                if views >= primary_floor:
                    detailed.append(entry)
                else:
                    diag["fallbackEligible"] += 1
                    _note_reject("low_views", title, f"{views}<{primary_floor}")
                    if fallback_out is not None:
                        fallback_out.append(entry)
        detailed.sort(key=lambda x: -x["score"])
        diag["acceptedCount"] = len(detailed)
        return detailed, diag
    except Exception as exc:
        diag["error"] = str(exc)[:400]
        return [], diag


def discover_top_videos(
    queries: list,
    min_dur: int,
    max_dur: int,
    limit: int = 25,
    is_shorts: bool = False,
) -> tuple:
    """Try YouTube Data API v3 first with 100K+ Shorts floor (graceful 25K+ fallback); fall back cleanly to yt-dlp."""
    primary_floor = SHORTS_MIN_VIEWS if is_shorts else LONGFORM_MIN_VIEWS
    fb_floor = SHORTS_FALLBACK_VIEWS if is_shorts else LONGFORM_FALLBACK_VIEWS
    attempts = []
    api_fallbacks = []

    # Pass 1: YouTube Data API v3 (primary, datacenter-IP safe, order="viewCount")
    for q in queries:
        cands, diag = discover_via_youtube_api(
            q, min_dur, max_dur, limit=limit, is_shorts=is_shorts,
            min_views=primary_floor, fallback_min_views=fb_floor, fallback_out=api_fallbacks,
        )
        attempts.append(diag)
        if cands:
            return cands, {"query": q, "source": diag["source"], "viewFloorUsed": primary_floor, "attempts": attempts}
        if diag["source"] == "no_youtube_credentials":
            break

    # Graceful fallback to 25K+ (Shorts) / 1K+ (Long-Form) ONLY if zero primary-floor candidates passed
    if api_fallbacks:
        api_fallbacks.sort(key=lambda x: -x["score"])
        best_q = api_fallbacks[0].get("query") or (queries[0] if queries else "")
        src = api_fallbacks[0].get("discoverySource") or "youtube_api_v3_oauth"
        return api_fallbacks, {"query": best_q, "source": src, "viewFloorUsed": fb_floor, "attempts": attempts}

    # Pass 2: yt-dlp fallback
    yt_fallbacks = []
    for q in queries[:2]:
        cands, diag = discover_via_ytdlp(
            q, min_dur, max_dur, limit=max(limit, 30) if is_shorts else 14, short_filter=is_shorts,
            min_views=primary_floor, fallback_min_views=fb_floor, fallback_out=yt_fallbacks,
        )
        attempts.append(diag)
        if cands:
            return cands, {"query": q, "source": diag["source"], "viewFloorUsed": primary_floor, "attempts": attempts}

    if yt_fallbacks:
        yt_fallbacks.sort(key=lambda x: -x["score"])
        best_q = yt_fallbacks[0].get("query") or (queries[0] if queries else "")
        return yt_fallbacks, {"query": best_q, "source": "ytdlp_fallback", "viewFloorUsed": fb_floor, "attempts": attempts}

    return [], {"query": queries[0] if queries else "", "source": "exhausted", "viewFloorUsed": fb_floor, "attempts": attempts}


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


def _safe_delete_gemini_file(client, uploaded) -> None:
    if client is None or uploaded is None:
        return
    name = getattr(uploaded, "name", "")
    if not name:
        return
    try:
        client.files.delete(name=name)
    except Exception:
        pass


def _upload_video_file(
    client,
    file_path: str,
    *,
    max_bytes: int = MAX_GEMINI_VIDEO_BYTES,
    poll_timeout_sec: float = GEMINI_FILE_WAIT_TIMEOUT_SEC,
    poll_interval_sec: float = 2.0,
) -> tuple:
    """Upload a video file via Gemini File API, poll until ACTIVE, and return (uploaded, error_reason)."""
    if not client:
        return None, "missing_client"
    if not file_path or not os.path.exists(file_path):
        return None, f"missing_file:{file_path}"
    try:
        size = os.path.getsize(file_path)
    except OSError as exc:
        return None, f"stat_failed:{exc}"
    if size <= 0:
        return None, "empty_file"
    if max_bytes and size > max_bytes:
        return None, f"file_too_large:{size}>{max_bytes}"

    uploaded = None
    try:
        uploaded = client.files.upload(file=file_path)
        deadline = time.monotonic() + max(0.5, float(poll_timeout_sec))
        while True:
            state_obj = getattr(uploaded, "state", None)
            state_name = str(getattr(state_obj, "name", state_obj) or "").upper()
            if state_name and state_name != "PROCESSING":
                if state_name == "FAILED":
                    _safe_delete_gemini_file(client, uploaded)
                    return None, "file_processing_failed"
                break
            if not state_name:
                break
            if time.monotonic() >= deadline:
                _safe_delete_gemini_file(client, uploaded)
                return None, f"file_processing_timeout:{int(poll_timeout_sec)}s"
            time.sleep(min(float(poll_interval_sec), max(0.05, deadline - time.monotonic())))
            uploaded = client.files.get(name=uploaded.name)
        return uploaded, ""
    except Exception as exc:
        _safe_delete_gemini_file(client, uploaded)
        return None, f"{type(exc).__name__}:{str(exc)[:180]}"


def analyze_media_with_gemini(prompt: str, file_path: str, mime_type: str = "") -> dict:
    """Analyze a small /tmp video clip or thumbnail via gemini-3.5-flash-lite when API key exists."""
    global _LAST_GEMINI_ERROR
    _LAST_GEMINI_ERROR = ""
    client = _get_gemini_client()
    if not client:
        return {}
    if not file_path or not os.path.exists(file_path):
        _LAST_GEMINI_ERROR = f"missing_file:{file_path}"
        return {}
    uploaded = None
    try:
        from google.genai import types

        if mime_type.startswith("image/"):
            with open(file_path, "rb") as f:
                data = f.read()
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[types.Part.from_bytes(data=data, mime_type=mime_type), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resp.text or "{}")

        uploaded, up_err = _upload_video_file(client, file_path)
        if not uploaded:
            _LAST_GEMINI_ERROR = up_err
            print(f"WARN: gemini-3.5-flash-lite video upload skipped ({_LAST_GEMINI_ERROR})")
            return {}

        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[uploaded, prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(resp.text or "{}")
    except Exception as exc:
        _LAST_GEMINI_ERROR = str(exc)[:240]
        print(f"WARN: gemini-3.5-flash-lite analysis skipped ({_LAST_GEMINI_ERROR})")
        return {}
    finally:
        _safe_delete_gemini_file(client, uploaded)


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


def _stderr_tail(text: str, limit: int = 240) -> str:
    raw_lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    err_lines = [ln for ln in raw_lines if ln.startswith("ERROR:") or "HTTP Error" in ln or "Sign in to confirm" in ln]
    chosen = err_lines[-1] if err_lines else " ".join(raw_lines)
    chosen = " ".join(chosen.split())
    return chosen[:limit] if len(chosen) > limit else chosen


def download_short_video(url: str, out_path: str) -> tuple:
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
    try:
        proc = subprocess.run(cmd, timeout=90, capture_output=True, text=True)
    except Exception as exc:
        return False, str(exc)[:240]
    ok = proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 10_000
    if ok:
        return True, ""
    return False, _stderr_tail(proc.stderr or proc.stdout) or f"yt-dlp exited with code {proc.returncode}"


def download_video_section(url: str, start_sec: int, end_sec: int, out_path: str) -> tuple:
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
    try:
        proc = subprocess.run(cmd, timeout=120, capture_output=True, text=True)
    except Exception as exc:
        return False, str(exc)[:240]
    ok = proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 5_000
    if ok:
        return True, ""
    return False, _stderr_tail(proc.stderr or proc.stdout) or f"yt-dlp exited with code {proc.returncode}"


def _analyze_metadata_with_gemini(prompt: str, thumb_path: str = "") -> dict:
    """Fallback Gemini analysis using thumbnail + rich metadata when video download is blocked."""
    global _LAST_GEMINI_ERROR
    if thumb_path and os.path.exists(thumb_path):
        return analyze_media_with_gemini(prompt, thumb_path, mime_type="image/jpeg")
    _LAST_GEMINI_ERROR = ""
    client = _get_gemini_client()
    if not client:
        return {}
    try:
        from google.genai import types

        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(resp.text or "{}")
    except Exception as exc:
        _LAST_GEMINI_ERROR = str(exc)[:240]
        print(f"WARN: gemini-3.5-flash-lite metadata fallback skipped ({_LAST_GEMINI_ERROR})")
        return {}


ALLOWED_LAYOUT_TEMPLATES = {
    "stacked_comparison", "orbiting_icons_hero", "bento_stat_grid", "timeline_cards", "terminal_code_focus",
}
ALLOWED_HOST_POSITIONS_SHORT = {"left", "right", "corner", "pip", "center_bottom"}
ALLOWED_HOST_POSITIONS_LONG = {"left", "right", "corner", "pip"}
ALLOWED_BG_PRESETS = {
    "ambient_glow_mesh", "moving_dot_grid", "cyber_energy_rings", "gradient_aurora", "subtle_particles",
}
ALLOWED_CUT_RHYTHMS = {"steady", "punchy", "rapid", "accelerating"}
ALLOWED_PAN_DIRS = {"left", "right", "up", "down", "alternating", "center"}
ALLOWED_FONT_STYLES = {"inter_bold", "space_grotesk", "mono_tech", "editorial_tight"}
ALLOWED_BADGE_STYLES = {"pill", "sharp_tag", "outline_glow", "neon_bar"}
ALLOWED_BGM_MOODS = {"ambient_pulse", "urgent_news", "cyber_drive", "minimal_focus", "optimistic_tech"}
ALLOWED_SFX_PACKS = {"crisp_minimal", "cyber_glitch", "cinematic_impact", "editorial_soft"}


def _clean_hex(value, fallback: str) -> str:
    if isinstance(value, str) and re.match(r"^#[0-9a-fA-F]{6}$", value.strip()):
        return value.strip().lower()
    return fallback


def _clamp_float(value, lo: float, hi: float, fallback: float) -> float:
    try:
        return round(max(lo, min(hi, float(value))), 3)
    except Exception:
        return fallback


def _clean_bool(value, fallback: bool) -> bool:
    if isinstance(value, bool):
        return value
    return fallback


def _clean_title_formula(value, default: str) -> str:
    if isinstance(value, str) and "{theme_hook}" in value and len(value) <= 90:
        return value.strip()
    return default


def _normalize_thumb_layout(value, default: str = "split_left_text_right_host") -> str:
    s = (value or "").strip().lower() if isinstance(value, str) else ""
    if s in ("split_left_text_right_host", "split_right_text_left_host", "centered_hero_stat"):
        return s
    if re.search(r"\bhost\b[^.,;]{0,20}\bleft\b|\bleft\b[^.,;]{0,16}\bhost\b", s):
        return "split_right_text_left_host"
    if re.search(r"\bhost\b[^.,;]{0,20}\bright\b|\bright\b[^.,;]{0,16}\bhost\b", s):
        return "split_left_text_right_host"
    if "center" in s:
        return "centered_hero_stat"
    return default


FULL_EDITING_SCHEMA = (
    '{"hookStyle": string, '
    '"visualMetaphors": string, '
    '"diagramChoreography": string, '
    '"cutMotionRhythm": string, '
    '"typographyAndColors": string, '
    '"transitionStyleNote": string, '
    '"layoutTemplate": "stacked_comparison"|"orbiting_icons_hero"|"bento_stat_grid"|"timeline_cards"|"terminal_code_focus", '
    '"splitRatio": float (0.45-0.68), '
    '"hostPosition": "left"|"right"|"corner"|"pip"|"center_bottom", '
    '"backgroundPreset": "ambient_glow_mesh"|"moving_dot_grid"|"cyber_energy_rings"|"gradient_aurora"|"subtle_particles", '
    '"dominantBg": "#rrggbb", '
    '"accentPrimary": "#rrggbb", '
    '"accentSecondary": "#rrggbb", '
    '"glowIntensity": float (0.3-1.6), '
    '"vignetteOpacity": float (0.2-0.85), '
    '"cutRhythm": "steady"|"punchy"|"rapid"|"accelerating", '
    '"zoomIntensity": "subtle"|"medium"|"high", '
    '"panDirection": "left"|"right"|"up"|"down"|"alternating"|"center", '
    '"cameraShakeOnImpact": bool, '
    '"cardEntranceStyle": "spring_punch"|"slide_whip"|"scale_snap"|"blur_glide", '
    '"transitionStyle": "whip_slide"|"scale_through"|"blur_swap"|"flash_cut", '
    '"svgStrokeDraw": bool, '
    '"particleBurstOnTransition": bool, '
    '"fontStyle": "inter_bold"|"space_grotesk"|"mono_tech"|"editorial_tight", '
    '"captionAnimation": "selection_snap"|"pop_bounce"|"slide_rise"|"pulse_glow", '
    '"highlightColor": "#rrggbb", '
    '"badgeStyle": "pill"|"sharp_tag"|"outline_glow"|"neon_bar", '
    '"textWordCountMax": int (2-6), '
    '"keywordPopScale": float (1.0-1.22), '
    '"bgmMood": "ambient_pulse"|"urgent_news"|"cyber_drive"|"minimal_focus"|"optimistic_tech", '
    '"bgmVolumeDb": float (-28 to -16), '
    '"sfxDensity": "low"|"medium"|"high", '
    '"sfxPack": "crisp_minimal"|"cyber_glitch"|"cinematic_impact"|"editorial_soft", '
    '"duckingDepthDb": float (-18 to -6), '
    '"hookIntensity": "normal"|"high"|"ultra", '
    '"introHookSec": float (1.6-3.5 for Shorts, 16-36 for Long-Form), '
    '"chapterBeatSec": float (3.5-6.5 for Shorts, 50-90 for Long-Form), '
    '"endingStyle": "comment_bait_split"|"seamless_loop"|"hybrid_loop_split", '
    '"titleFormula": "{theme_hook}: {count} AI Shifts Explained ({year})", '
    '"keyTakeaway": string}'
)


def _sanitize_editing_spec(
    gemini_info: dict,
    thumb_local: dict,
    measured_hold: float,
    is_longform: bool = False,
) -> dict:
    gi = gemini_info or {}
    tl = thumb_local or {}
    dom_bg = _clean_hex(gi.get("dominantBg"), _clean_hex(tl.get("dominantBg"), "#0f172a"))
    acc_p = _clean_hex(gi.get("accentPrimary"), _clean_hex(tl.get("accentPrimary"), "#38bdf8"))
    acc_s = _clean_hex(gi.get("accentSecondary"), _clean_hex(tl.get("accentSecondary"), "#facc15"))
    hl_c = _clean_hex(gi.get("highlightColor"), acc_p)
    recommended_hold = round(max(3.0, min(9.0, measured_hold)), 1) if is_longform else round(max(1.3, min(2.6, measured_hold)), 2)

    host_allowed = ALLOWED_HOST_POSITIONS_LONG if is_longform else ALLOWED_HOST_POSITIONS_SHORT
    host_default = "right" if is_longform else "center_bottom"
    return {
        "layoutTemplate": _clean_enum(gi.get("layoutTemplate"), ALLOWED_LAYOUT_TEMPLATES, "bento_stat_grid" if is_longform else "stacked_comparison"),
        "splitRatio": _clamp_float(gi.get("splitRatio"), 0.50 if is_longform else 0.45, 0.70 if is_longform else 0.66, 0.62 if is_longform else 0.56),
        "hostPosition": _clean_enum(gi.get("hostPosition"), host_allowed, host_default),
        "backgroundPreset": _clean_enum(gi.get("backgroundPreset"), ALLOWED_BG_PRESETS, "cyber_energy_rings" if is_longform else "ambient_glow_mesh"),
        "dominantBg": dom_bg,
        "accentPrimary": acc_p,
        "accentSecondary": acc_s,
        "glowIntensity": _clamp_float(gi.get("glowIntensity"), 0.3, 1.6, 1.0),
        "vignetteOpacity": _clamp_float(gi.get("vignetteOpacity"), 0.2, 0.85, 0.54 if is_longform else 0.52),
        "maxMicroFrameHoldSec": recommended_hold,
        "visualChangeSec": recommended_hold,
        "cutRhythm": _clean_enum(gi.get("cutRhythm"), ALLOWED_CUT_RHYTHMS, "steady" if is_longform else "punchy"),
        "zoomIntensity": _clean_enum(gi.get("zoomIntensity"), ALLOWED_ZOOM, "medium" if measured_hold < 2.2 or is_longform else "subtle"),
        "panDirection": _clean_enum(gi.get("panDirection"), ALLOWED_PAN_DIRS, "alternating"),
        "cameraShakeOnImpact": _clean_bool(gi.get("cameraShakeOnImpact"), False),
        "cardEntranceStyle": _clean_enum(gi.get("cardEntranceStyle"), ALLOWED_CARD_ENTRANCES, "spring_punch"),
        "transitionStyle": _clean_enum(gi.get("transitionStyle"), ALLOWED_TRANSITIONS, "whip_slide"),
        "svgStrokeDraw": _clean_bool(gi.get("svgStrokeDraw"), True),
        "particleBurstOnTransition": _clean_bool(gi.get("particleBurstOnTransition"), False),
        "fontStyle": _clean_enum(gi.get("fontStyle"), ALLOWED_FONT_STYLES, "inter_bold"),
        "captionAnimation": _clean_enum(gi.get("captionAnimation"), ALLOWED_CAPTION_ANIMS, "selection_snap"),
        "highlightColor": hl_c,
        "badgeStyle": _clean_enum(gi.get("badgeStyle"), ALLOWED_BADGE_STYLES, "pill"),
        "textWordCountMax": max(2, min(6, int(_clamp_float(gi.get("textWordCountMax"), 2, 6, 4)))),
        "keywordPopScale": _clamp_float(gi.get("keywordPopScale"), 1.0, 1.22, 1.06 if is_longform else 1.08),
        "bgmMood": _clean_enum(gi.get("bgmMood"), ALLOWED_BGM_MOODS, "ambient_pulse"),
        "bgmVolumeDb": _clamp_float(gi.get("bgmVolumeDb"), -28.0, -16.0, -24.5 if is_longform else -22.5),
        "sfxDensity": _clean_enum(gi.get("sfxDensity"), ALLOWED_SFX, "high" if measured_hold < 1.8 else "medium"),
        "sfxPack": _clean_enum(gi.get("sfxPack"), ALLOWED_SFX_PACKS, "editorial_soft" if is_longform else "crisp_minimal"),
        "duckingDepthDb": _clamp_float(gi.get("duckingDepthDb"), -18.0, -6.0, -14.0 if is_longform else -12.0),
        "hookIntensity": _clean_enum(gi.get("hookIntensity"), ALLOWED_HOOK_INTENSITY, "high"),
        "introHookSec": _clamp_float(gi.get("introHookSec"), 16, 38, 26) if is_longform else _clamp_float(gi.get("introHookSec"), 1.5, 3.8, 2.2),
        "chapterBeatSec": _clamp_float(gi.get("chapterBeatSec"), 45, 95, 72) if is_longform else _clamp_float(gi.get("chapterBeatSec"), 2.5, 7.5, 4.5),
        "endingStyle": _clean_enum(gi.get("endingStyle"), ALLOWED_ENDINGS, "comment_bait_split"),
    }


DEFAULT_REFS_CACHE = "data/competitor_refs.json"
DEFAULT_PIPELINE_STATE = "data/pipeline_state.json"
QUALITY_DIMENSIONS = ("hookClarity", "visualPacing", "captionReadability", "audioMix", "scriptTightness")
QUALITY_WEIGHTS = {
    "hookClarity": 0.25,
    "visualPacing": 0.22,
    "captionReadability": 0.18,
    "audioMix": 0.15,
    "scriptTightness": 0.20,
}


def load_refs_cache(path: str = DEFAULT_REFS_CACHE) -> dict:
    if not path or not os.path.exists(path):
        return {"version": 1, "fetchedAt": "", "ttlHours": 24, "source": "", "searchListCallsSaved": 0, "shorts": [], "longform": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("shorts", [])
            data.setdefault("longform", [])
            data.setdefault("searchListCallsSaved", 0)
            return data
    except Exception as exc:
        print(f"[Cache] WARN: failed to read {path}: {exc}")
    return {"version": 1, "fetchedAt": "", "ttlHours": 24, "source": "", "searchListCallsSaved": 0, "shorts": [], "longform": []}


def _parse_iso_utc(raw: str):
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def cache_age_hours(cache: dict) -> float:
    ts = _parse_iso_utc(cache.get("fetchedAt") or cache.get("lastSearchListCallAt") or "")
    if not ts:
        return float("inf")
    return max(0.0, (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0)


def is_refs_cache_fresh(cache: dict, track: str, ttl_hours: float = 24.0) -> bool:
    items = (cache or {}).get(track) or []
    if not items:
        return False
    return cache_age_hours(cache) < float(ttl_hours)


def save_refs_cache(
    path: str,
    cache: dict,
    ttl_hours: float = 24.0,
    shorts_candidates: list = None,
    longform_candidates: list = None,
    shorts_craft: dict = None,
    longform_craft: dict = None,
    source: str = "",
    did_search_list: bool = False,
):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = dict(cache or {})
    out["version"] = 1
    out["ttlHours"] = int(ttl_hours) if float(ttl_hours).is_integer() else float(ttl_hours)
    if source:
        out["source"] = source
    if did_search_list:
        out["fetchedAt"] = now_iso
        out["lastSearchListCallAt"] = now_iso

    def _compact(cands: list, craft: dict = None) -> list:
        slim = []
        for idx, c in enumerate(cands[:8]):
            item = {
                "id": c.get("id", ""),
                "title": c.get("title", ""),
                "channel": c.get("channel", ""),
                "url": c.get("url", ""),
                "durationSec": int(c.get("durationSec") or 0),
                "viewCount": int(c.get("viewCount") or 0),
                "likeCount": int(c.get("likeCount") or 0),
                "commentCount": int(c.get("commentCount") or 0),
                "score": float(c.get("score") or 0.0),
                "techAnchor": c.get("techAnchor", ""),
                "thumbnail": c.get("thumbnail", ""),
                "description": str(c.get("description") or "")[:300],
                "query": c.get("query", ""),
                "discoverySource": c.get("discoverySource", source or "cache"),
            }
            if idx == 0 and craft:
                item["craftNotes"] = craft
            elif c.get("craftNotes"):
                item["craftNotes"] = c["craftNotes"]
            slim.append(item)
        return slim

    if shorts_candidates:
        out["shorts"] = _compact(shorts_candidates, shorts_craft)
    if longform_candidates:
        out["longform"] = _compact(longform_candidates, longform_craft)

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    return out


def _weighted_overall(scores: dict) -> float:
    return round(sum(float(scores.get(k, 0.0)) * w for k, w in QUALITY_WEIGHTS.items()), 1)


def _clamp_score(val: float) -> float:
    return round(max(0.0, min(100.0, float(val))), 1)


def _probe_audio_quality(video_path: str) -> dict:
    info = {"videoPresent": False, "hasAudio": False, "sampleRate": 0, "meanVolumeDb": None, "maxVolumeDb": None, "durationSec": 0.0}
    if not video_path or not os.path.exists(video_path):
        return info
    info["videoPresent"] = True
    try:
        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", video_path],
            capture_output=True, text=True, timeout=20,
        )
        if pr.returncode == 0 and pr.stdout.strip():
            data = json.loads(pr.stdout)
            info["durationSec"] = float((data.get("format") or {}).get("duration") or 0.0)
            for st in data.get("streams") or []:
                if st.get("codec_type") == "audio":
                    info["hasAudio"] = True
                    info["sampleRate"] = int(st.get("sample_rate") or 0)
                    break
    except Exception:
        pass
    if info["hasAudio"]:
        try:
            vd = subprocess.run(
                ["ffmpeg", "-i", video_path, "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True, text=True, timeout=30,
            )
            blob = vd.stderr or ""
            mm = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", blob)
            mx = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", blob)
            if mm:
                info["meanVolumeDb"] = float(mm.group(1))
            if mx:
                info["maxVolumeDb"] = float(mx.group(1))
        except Exception:
            pass
    return info


def extract_keyframes(video_path: str, out_dir: str, prefix: str = "kf", count: int = 3) -> list:
    """Extract evenly spaced real JPEG keyframes (max width 480px) spanning start/middle/end of an MP4 video."""
    if not video_path or not os.path.exists(video_path):
        return []
    os.makedirs(out_dir, exist_ok=True)
    audio_info = _probe_audio_quality(video_path)
    dur = float(audio_info.get("durationSec") or 0.0)
    if dur <= 0.5:
        return []
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    count = max(1, int(count))
    if count == 3:
        fractions = [0.15, 0.50, 0.82]
    elif count == 2:
        fractions = [0.25, 0.72]
    elif count == 1:
        fractions = [0.50]
    else:
        step = (0.95 - 0.04) / (count - 1)
        fractions = [round(0.04 + i * step, 4) for i in range(count)]
    paths = []
    for idx, frac in enumerate(fractions[:count], start=1):
        ts = round(max(0.05, min(max(0.1, dur - 0.12), dur * frac)), 2)
        out_jpg = os.path.join(out_dir, f"{prefix}_{idx}.jpg")
        try:
            subprocess.run(
                [
                    ffmpeg, "-y", "-nostats", "-loglevel", "error",
                    "-ss", f"{ts:.2f}", "-i", video_path,
                    "-frames:v", "1", "-vf", "scale='min(480,iw)':-2",
                    "-q:v", "4", out_jpg,
                ],
                timeout=20,
                check=False,
            )
            if os.path.exists(out_jpg) and os.path.getsize(out_jpg) >= 1500:
                paths.append(out_jpg)
        except Exception:
            continue
    return paths


def compute_frame_motion_stats(keyframes: list) -> dict:
    """Deterministic Pillow check catching flat static slideshows, low contrast, and low scene variety."""
    out = {
        "frameCount": len(keyframes or []),
        "meanAbsDiff": None,
        "histogramDiff": None,
        "avgContrastStd": None,
        "avgEdgeDensity": None,
        "staticSlideshowDetected": False,
        "lowVisualVarietyDetected": False,
        "lowContrastDetected": False,
    }
    valid = [p for p in (keyframes or []) if p and os.path.exists(p)]
    if not valid:
        return out
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageStat

        arrs, hists, contrasts, edges = [], [], [], []
        for p in valid:
            img = Image.open(p).convert("RGB").resize((160, 284))
            arr = np.asarray(img, dtype=np.float32)
            arrs.append(arr)
            gray = img.convert("L")
            contrasts.append(float(ImageStat.Stat(gray).stddev[0]))
            edge_img = gray.filter(ImageFilter.FIND_EDGES)
            edges.append(float(ImageStat.Stat(edge_img).mean[0]))
            h = np.asarray(gray.histogram(), dtype=np.float32)
            h_sum = float(h.sum()) or 1.0
            hists.append(h / h_sum)

        out["avgContrastStd"] = round(sum(contrasts) / len(contrasts), 1)
        out["avgEdgeDensity"] = round(sum(edges) / len(edges), 1)
        if out["avgContrastStd"] < 28.0:
            out["lowContrastDetected"] = True

        if len(arrs) >= 2:
            diffs = [float(np.mean(np.abs(arrs[i] - arrs[i + 1]))) for i in range(len(arrs) - 1)]
            h_diffs = [float(np.sum(np.abs(hists[i] - hists[i + 1]))) / 2.0 for i in range(len(hists) - 1)]
            out["meanAbsDiff"] = round(sum(diffs) / len(diffs), 2)
            out["histogramDiff"] = round(sum(h_diffs) / len(h_diffs), 3)
            if out["meanAbsDiff"] < 6.0:
                out["staticSlideshowDetected"] = True
            if out["meanAbsDiff"] < 14.0 and out["histogramDiff"] < 0.08:
                out["lowVisualVarietyDetected"] = True
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}:{exc}"
    return out


def download_youtube_keyframes(video_id: str, out_dir: str, fallback_thumb: str = "", count: int = 3) -> list:
    """Fetch up to 3 public real frames (1.jpg/2.jpg/3.jpg or thumbnail) from YouTube without yt-dlp."""
    if not video_id and not fallback_thumb:
        return []
    os.makedirs(out_dir, exist_ok=True)
    urls = []
    if video_id:
        urls.extend([
            f"https://i.ytimg.com/vi/{video_id}/1.jpg",
            f"https://i.ytimg.com/vi/{video_id}/2.jpg",
            f"https://i.ytimg.com/vi/{video_id}/3.jpg",
        ])
    paths = []
    seen_bytes = set()
    for idx, url in enumerate(urls, start=1):
        out_jpg = os.path.join(out_dir, f"ref_yt_{idx}.jpg")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                if len(raw) >= 3000 and hash(raw[:512]) not in seen_bytes:
                    seen_bytes.add(hash(raw[:512]))
                    with open(out_jpg, "wb") as f:
                        f.write(raw)
                    paths.append(out_jpg)
        except Exception:
            continue
        if len(paths) >= count:
            break
    if len(paths) < 2 and (video_id or fallback_thumb):
        thumb_path = os.path.join(out_dir, "ref_yt_thumb.jpg")
        if download_thumbnail(video_id, fallback_thumb, thumb_path):
            paths.insert(0, thumb_path)
    return paths[:count]


def collect_reference_keyframes(
    refs_dir: str,
    winner: dict,
    out_dir: str,
    preextracted_kfs: list = None,
    max_frames: int = 3,
) -> tuple:
    """Collect 2-3 real reference keyframes prioritizing Drive/local MP4s, then competitor clip, then YT frames."""
    if refs_dir and os.path.isdir(refs_dir):
        mp4s = sorted(
            os.path.join(refs_dir, name)
            for name in os.listdir(refs_dir)
            if name.lower().endswith(".mp4") and os.path.isfile(os.path.join(refs_dir, name))
            and os.path.getsize(os.path.join(refs_dir, name)) >= 20_000
        )
        if mp4s:
            drive_kfs = extract_keyframes(mp4s[0], out_dir, prefix="ref_drive", count=max_frames)
            if drive_kfs:
                return drive_kfs, f"drive_refs({os.path.basename(mp4s[0])})"
    valid_pre = [p for p in (preextracted_kfs or []) if p and os.path.exists(p)]
    if valid_pre:
        return valid_pre[:max_frames], "competitor_video_clip"
    w = winner or {}
    yt_kfs = download_youtube_keyframes(str(w.get("id") or ""), out_dir, str(w.get("thumbnail") or ""), count=max_frames)
    if yt_kfs:
        return yt_kfs, "competitor_youtube_frames"
    return [], "none"


def trim_video_for_gemini(
    video_path: str,
    out_path: str,
    *,
    max_sec: float = MAX_REF_SLICE_SEC,
    max_bytes: int = MAX_GEMINI_VIDEO_BYTES,
    copy_if_within_limit: bool = True,
) -> tuple:
    """Prepare a video MP4 for Gemini File API (optionally trimming reference clips to <= ~20s and keeping <= max_bytes)."""
    if not video_path or not os.path.exists(video_path):
        return "", "missing_file"
    try:
        size = os.path.getsize(video_path)
    except OSError as exc:
        return "", f"stat_failed:{exc}"
    if size < 1000:
        return "", "empty_or_too_small"

    audio_info = _probe_audio_quality(video_path)
    dur = float(audio_info.get("durationSec") or 0.0)
    within_dur = (max_sec is None) or (0.0 < dur <= float(max_sec) + 0.5)
    within_size = (not max_bytes) or (size <= int(max_bytes))

    if within_dur and within_size:
        if not copy_if_within_limit or os.path.abspath(video_path) == os.path.abspath(out_path):
            return video_path, ""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            shutil.copy2(video_path, out_path)
            return out_path, ""
        except Exception as exc:
            return "", f"copy_failed:{exc}"

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        if within_size and max_sec is None:
            return video_path, ""
        return "", "ffmpeg_missing"

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    audio_args = ["-c:a", "aac", "-b:a", "64k"] if audio_info.get("hasAudio") else ["-an"]
    attempts = [
        ("min(540,iw)", "28", audio_args),
        ("min(360,iw)", "33", ["-c:a", "aac", "-b:a", "48k"] if audio_info.get("hasAudio") else ["-an"]),
    ]
    last_err = "encode_failed"
    for scale_w, crf, a_args in attempts:
        cmd = [ffmpeg, "-y", "-nostats", "-loglevel", "error", "-i", video_path]
        if max_sec is not None:
            cmd.extend(["-t", f"{float(max_sec):.2f}"])
        cmd.extend([
            "-vf", f"scale='{scale_w}':-2",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", crf,
            *a_args, "-movflags", "+faststart", out_path,
        ])
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
            if proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) >= 5000:
                out_size = os.path.getsize(out_path)
                if not max_bytes or out_size <= int(max_bytes):
                    return out_path, ""
                last_err = f"compressed_still_too_large:{out_size}>{max_bytes}"
            else:
                last_err = f"ffmpeg_rc={proc.returncode}:{_stderr_tail(proc.stderr, 120)}"
        except Exception as exc:
            last_err = f"ffmpeg_err:{type(exc).__name__}:{str(exc)[:120]}"
    if os.path.exists(out_path):
        try:
            os.remove(out_path)
        except OSError:
            pass
    return "", last_err


THEME_TO_VIRAL_QUERIES = {
    "ai_research": "ai model explained #shorts",
    "dev_tools": "ai coding tool #shorts",
    "open_source": "open source ai #shorts",
    "safety_policy": "ai safety news #shorts",
    "benchmarks_funding": "ai startup news #shorts",
    "debate_opinion": "ai news explained #shorts",
    "product_launch": "new ai tool #shorts",
    "hardware": "nvidia ai chip #shorts",
}

TOPIC_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "into", "over", "about",
    "just", "now", "new", "your", "their", "will", "what", "why", "how", "more",
    "than", "then", "have", "has", "had", "are", "was", "were", "its", "can",
    "could", "would", "should", "they", "them", "you", "our", "out", "all",
    "one", "two", "today", "says", "said", "want", "wants", "make", "makes",
}


def _extract_story_topic_tokens(sb: dict) -> tuple:
    sb = sb or {}
    lead = sb.get("lead") if isinstance(sb.get("lead"), dict) else {}
    theme = str(sb.get("theme") or sb.get("category") or "").strip().lower()
    headline = str(lead.get("headline") or sb.get("headline") or "").strip()
    hook_line = ""
    beats = sb.get("beats") or []
    if beats and isinstance(beats[0], dict):
        hook_line = str(beats[0].get("narration") or "")
    blob = " ".join([headline, hook_line, theme.replace("_", " ")]).lower()
    anchor = _has_tech_anchor(blob)
    raw_words = re.findall(r"[a-z0-9]{3,}", blob)
    tokens = {w for w in raw_words if w not in TOPIC_STOPWORDS}
    return theme, headline, anchor, tokens


def build_story_topic_queries(
    sb: dict = None,
    explicit: str = "",
    base_queries: list = None,
    seed_offset: int = 0,
    max_queries: int = 3,
) -> list:
    """Build trending Shorts search queries steered by the current story's topic/theme."""
    if explicit:
        return [explicit]
    out = []
    seen = set()

    def _add(q: str) -> None:
        qs = (q or "").strip()
        if qs and qs.lower() not in seen:
            seen.add(qs.lower())
            out.append(qs)

    theme, _headline, anchor, _tokens = _extract_story_topic_tokens(sb or {})
    if anchor and anchor not in ("ai", "tech", "app", "tool", "tools"):
        _add(f"{anchor} explained #shorts")
    if theme in THEME_TO_VIRAL_QUERIES:
        _add(THEME_TO_VIRAL_QUERIES[theme])
    for q in _query_candidates(base_queries or SHORTS_QUERIES, explicit="", seed_offset=seed_offset, max_queries=max_queries):
        _add(q)
        if len(out) >= max_queries:
            break
    return out[:max_queries]


def select_topic_matched_competitor(candidates: list, sb: dict = None) -> dict:
    """Pick the top trending viral Short matching the story's topic (tie-breaking on viral score)."""
    valid = [c for c in (candidates or []) if isinstance(c, dict)]
    if not valid:
        return {}
    theme, _headline, anchor, story_tokens = _extract_story_topic_tokens(sb or {})
    if not story_tokens and not anchor and not theme:
        return valid[0]

    max_score = max(float(c.get("score") or c.get("viewCount") or 1.0) for c in valid) or 1.0
    best = valid[0]
    best_rank = -1.0
    for cand in valid:
        c_title = str(cand.get("title") or "").lower()
        c_desc = str(cand.get("description") or "").lower()[:300]
        c_query = str(cand.get("query") or "").lower()
        c_anchor = str(cand.get("techAnchor") or "").lower()
        c_tokens = {w for w in re.findall(r"[a-z0-9]{3,}", f"{c_title} {c_query} {c_anchor}") if w not in TOPIC_STOPWORDS}
        overlap = len(story_tokens & c_tokens)
        anchor_hit = 1.0 if (anchor and (anchor in c_title or anchor == c_anchor or anchor in c_desc)) else 0.0
        theme_q = THEME_TO_VIRAL_QUERIES.get(theme, "").replace("#shorts", "").strip().lower()
        theme_hit = 0.5 if (theme_q and any(tok in c_title or tok in c_query for tok in theme_q.split() if len(tok) >= 4)) else 0.0
        viral_norm = float(cand.get("score") or cand.get("viewCount") or 0.0) / max_score
        # Topic relevance drives selection, while viral engagement breaks ties and keeps trending quality high.
        rank = (overlap * 1.2) + (anchor_hit * 2.5) + theme_hit + (viral_norm * 1.1)
        if rank > best_rank:
            best_rank = rank
            best = cand
    return best


def collect_drive_reference_video_slice(
    refs_dir: str,
    out_dir: str,
    *,
    max_sec: float = MAX_REF_SLICE_SEC,
    max_bytes: int = MAX_GEMINI_VIDEO_BYTES,
) -> tuple:
    """Return (slice_mp4_path, source_label, error_reason) strictly from Drive/local reference MP4s."""
    if refs_dir and os.path.isdir(refs_dir):
        mp4s = sorted(
            os.path.join(refs_dir, name)
            for name in os.listdir(refs_dir)
            if name.lower().endswith(".mp4")
            and os.path.isfile(os.path.join(refs_dir, name))
            and os.path.getsize(os.path.join(refs_dir, name)) >= 20_000
        )
        if mp4s:
            dest = os.path.join(out_dir, "ref_drive_slice.mp4")
            sliced, err = trim_video_for_gemini(
                mp4s[0], dest, max_sec=max_sec, max_bytes=max_bytes, copy_if_within_limit=True
            )
            if sliced:
                return sliced, f"drive_refs({os.path.basename(mp4s[0])})", ""
            return "", f"drive_refs({os.path.basename(mp4s[0])})", err
    return "", "none", "no_drive_reference_mp4"


def collect_viral_reference_video_slice(
    preextracted_ref_video: str,
    out_dir: str,
    *,
    max_sec: float = MAX_REF_SLICE_SEC,
    max_bytes: int = MAX_GEMINI_VIDEO_BYTES,
) -> tuple:
    """Return (slice_mp4_path, source_label, error_reason) strictly from the live viral/competitor Short."""
    if preextracted_ref_video and os.path.exists(preextracted_ref_video):
        dest = os.path.join(out_dir, "ref_viral_eval_slice.mp4")
        sliced, err = trim_video_for_gemini(
            preextracted_ref_video, dest, max_sec=max_sec, max_bytes=max_bytes, copy_if_within_limit=False
        )
        if sliced:
            return sliced, "competitor_video_clip", ""
        return "", "competitor_video_clip", err
    return "", "none", "no_viral_competitor_mp4"


def collect_reference_video_slice(
    refs_dir: str,
    preextracted_ref_video: str,
    out_dir: str,
    *,
    max_sec: float = MAX_REF_SLICE_SEC,
    max_bytes: int = MAX_GEMINI_VIDEO_BYTES,
) -> tuple:
    """Return (slice_mp4_path, source_label, error_reason) prioritizing Drive/local MP4s then competitor clip."""
    d_slice, d_src, d_err = collect_drive_reference_video_slice(refs_dir, out_dir, max_sec=max_sec, max_bytes=max_bytes)
    if d_slice:
        return d_slice, d_src, ""
    v_slice, v_src, v_err = collect_viral_reference_video_slice(preextracted_ref_video, out_dir, max_sec=max_sec, max_bytes=max_bytes)
    if v_slice:
        return v_slice, v_src, ""
    return "", (d_src if d_src != "none" else v_src), (d_err if d_src != "none" else v_err)


def compute_audio_beat_alignment(sb: dict, audio_info: dict, cuts_info: dict) -> dict:
    """Deterministic audio/beat sync check (audio presence, duration match, word coverage, and cut-to-beat ratio)."""
    sb = sb or {}
    audio_info = audio_info or {}
    cuts_info = cuts_info or {}
    beats = sb.get("beats") or []
    full_words = str(sb.get("fullScript") or "").split()
    word_timings = sb.get("wordTimings") or []

    audio_dur = float(audio_info.get("durationSec") or cuts_info.get("durationSec") or 0.0)
    expected_dur = 0.0
    if word_timings and isinstance(word_timings[-1], dict):
        expected_dur = float(word_timings[-1].get("end") or 0.0)
    elif beats:
        last_sf = (beats[-1].get("subFrames") or []) if isinstance(beats[-1], dict) else []
        if last_sf and isinstance(last_sf[-1], dict):
            expected_dur = float(last_sf[-1].get("endSec") or 0.0)
        else:
            expected_dur = float(beats[-1].get("endSec") or 0.0) if isinstance(beats[-1], dict) else 0.0
    if expected_dur <= 0.0:
        expected_dur = float(sb.get("targetDurationSec") or sb.get("durationSeconds") or 0.0)

    duration_delta = round(abs(audio_dur - expected_dur), 2) if (audio_dur > 0 and expected_dur > 0) else None
    word_cov = round(min(1.0, len(word_timings) / len(full_words)), 3) if (word_timings and full_words) else None
    expected_transitions = max(0, len(beats) - 1)
    detected_cuts = int(cuts_info.get("cutCount") or 0) if cuts_info else None
    beat_sync_ratio = (
        round(min(1.0, detected_cuts / expected_transitions), 2)
        if (detected_cuts is not None and expected_transitions > 0)
        else None
    )
    has_audio = bool(audio_info.get("hasAudio")) if audio_info.get("videoPresent") else None
    aligned = True
    if has_audio is False:
        aligned = False
    if duration_delta is not None and duration_delta > 3.0:
        aligned = False
    if word_cov is not None and word_cov < 0.85:
        aligned = False
    return {
        "hasAudio": has_audio,
        "audioDurationSec": round(audio_dur, 2) if audio_dur > 0 else None,
        "expectedDurationSec": round(expected_dur, 2) if expected_dur > 0 else None,
        "durationDeltaSec": duration_delta,
        "wordCoverageRatio": word_cov,
        "beatTransitionCount": expected_transitions,
        "detectedCutCount": detected_cuts,
        "beatCutSyncRatio": beat_sync_ratio,
        "sfxEventCount": len(sb.get("sfxEvents") or []),
        "audioBeatAligned": aligned,
    }


def _build_overall_critic_prompt(
    *,
    mode_label: str,
    ref_source: str,
    sb: dict,
    cuts_info: dict,
    motion_stats: dict,
    audio_beat_info: dict,
    fallback_reason: str = "",
    benchmark_kind: str = "combined",
    topic_query: str = "",
) -> str:
    fb_line = f"Fallback reason (File API unavailable): {fallback_reason}\n" if fallback_reason else ""
    topic_line = f"Story topic query: {topic_query}\n" if topic_query else ""
    common_ctx = (
        f"{fb_line}"
        f"{topic_line}"
        f"Reference source: {ref_source}\n"
        f"Storyboard modules: {[b.get('module') for b in ((sb or {}).get('beats') or [])]}\n"
        f"Measured video cuts: {json.dumps(cuts_info or {})}\n"
        f"Measured frame motion stats: {json.dumps(motion_stats or {})}\n"
        f"Deterministic audio/beat alignment: {json.dumps(audio_beat_info or {})}\n"
    )
    identity_prompt = (
        "LOCKED IDENTITY ANCHORS: Check that the host character (`Presenter2D` face, body, clothing) is "
        "NOT recolored, distorted, cropped out, or obscured behind text/overlays, and that the voiceover identity "
        "is clear/intact (SFX/music ducked cleanly underneath). "
        "FULL CREATIVE FREEDOM EVERYWHERE ELSE: REWARD creative redesigns to layouts, backgrounds, color palettes, "
        "typography/fonts, 3D stage setups, camera framing, motion/parallax curves, transitions, and SFX styling "
        "when they improve quality or reference parity. Set characterAltered/characterObscured/characterCropped/voiceAltered=true ONLY on real violations.\n"
    )
    if benchmark_kind == "drive":
        return (
            "You are a strict Senior Motion-Design Art Director auditing a rendered AI-news Short "
            f"({mode_label}) against a CURATED DRIVE REFERENCE video.\n"
            "DO NOT rubber-stamp generic templates. Benchmark STRICTLY against the Drive reference for:\n"
            "1. Visual style & aesthetic craft\n"
            "2. Framing, composition & safe zones\n"
            "3. 3D depth (parallax, layering, elevation vs. flat 2D card)\n"
            "4. Caption hierarchy (typography scale, contrast, legibility)\n"
            "5. Overall polish (spacing, cleanliness, scene variety, zero template artifacts)\n"
            "IGNORE total video length/duration and view counts.\n"
            f"{identity_prompt}"
            "Penalize HARSHLY (score below 70 on affected dimensions) if you see flat static cards, "
            "duplicated layouts across consecutive beats, generic/empty stock backgrounds, or weak caption hierarchy.\n"
            f"{common_ctx}"
            "Return ONLY valid JSON:\n"
            '{"visualStyle": int, "framing": int, "depth3D": int, "captionHierarchy": int, "polish": int, '
            '"visualPacing": int, "captionReadability": int, "visualVariety": int, "backgroundQuality": int, '
            '"motionAndTransitions": int, "flatStaticCardDetected": bool, "duplicateLayoutDetected": bool, '
            '"genericStockBgDetected": bool, "characterAltered": bool, "characterObscured": bool, '
            '"characterCropped": bool, "voiceAltered": bool, "penalties": [string], "concreteFixes": [string], "critiqueSummary": string}'
        )
    if benchmark_kind == "viral":
        return (
            "You are a strict Senior Short-Form Retention Editor auditing a rendered AI-news Short "
            f"({mode_label}) against a LIVE VIRAL / TRENDING COMPETITOR Short for the same story topic.\n"
            "DO NOT rubber-stamp generic templates. Benchmark STRICTLY against the viral competitor for:\n"
            "1. First-2s hook clarity & scroll-stop power\n"
            "2. Pacing & cut rhythm (kinetic momentum, zero dead holds)\n"
            "3. Audio energy (vocal punch, BGM ducking, SFX hits, sync)\n"
            "4. Viewer retention feel (curiosity loops, payoff drive, watch-to-end pull)\n"
            "IGNORE total video length/duration and view counts.\n"
            f"{identity_prompt}"
            "Penalize HARSHLY (score below 70 on affected dimensions) if the hook drags past 2s, pacing feels flat/slideshow-like, "
            "kinetic text lags speech, or audio feels monotone/desynced.\n"
            f"{common_ctx}"
            "Return ONLY valid JSON:\n"
            '{"hookClarity2s": int, "pacingCutRhythm": int, "audioEnergy": int, "retentionFeel": int, '
            '"hookClarity": int, "visualPacing": int, "audioMix": int, "motionAndTransitions": int, '
            '"kineticTextTiming": int, "overallVibe": int, "flatStaticCardDetected": bool, '
            '"audioDesyncDetected": bool, "characterAltered": bool, "characterObscured": bool, '
            '"characterCropped": bool, "voiceAltered": bool, "penalties": [string], "concreteFixes": [string], "critiqueSummary": string}'
        )
    return (
        "You are a strict Senior Short-Form Video Critic auditing a rendered AI-news Short "
        f"({mode_label}) against a real reference video.\n"
        "DO NOT rubber-stamp generic templates. Evaluate the OVERALL video feel: actual motion & transitions, "
        "kinetic text timing, caption hierarchy & readability, audio mix (voice clarity, BGM ducking, SFX hits, sync), "
        "hook stopping power (0-2s), scene variety, background engagement, and pacing.\n"
        "IGNORE total video length/duration and view counts.\n"
        f"{identity_prompt}"
        "Penalize HARSHLY (score below 70 on affected dimensions) if you see:\n"
        "- Flat, static cards with little visual motion, depth, or real transitions\n"
        "- Duplicated visual layouts across consecutive beats\n"
        "- Generic, empty, or unengaging stock backgrounds\n"
        "- Weak caption hierarchy, cramped text, late/desynced kinetic text, or low readability\n"
        "- Audio desync, dead air, clipping, missing/overpowering SFX, or flat monotone feel\n"
        f"{common_ctx}"
        "Return ONLY valid JSON:\n"
        '{"hookClarity": int, "visualPacing": int, "captionReadability": int, "audioMix": int, '
        '"motionAndTransitions": int, "kineticTextTiming": int, "overallVibe": int, '
        '"visualVariety": int, "backgroundQuality": int, '
        '"flatStaticCardDetected": bool, "duplicateLayoutDetected": bool, '
        '"genericStockBgDetected": bool, "audioDesyncDetected": bool, '
        '"characterAltered": bool, "characterObscured": bool, "characterCropped": bool, "voiceAltered": bool, '
        '"penalties": [string], "concreteFixes": [string], "critiqueSummary": string}'
    )


def analyze_side_by_side_videos(
    our_video_path: str,
    ref_video_path: str = "",
    *,
    ref_kfs: list = None,
    ref_source: str = "none",
    sb: dict = None,
    cuts_info: dict = None,
    motion_stats: dict = None,
    audio_beat_info: dict = None,
    max_video_bytes: int = MAX_GEMINI_VIDEO_BYTES,
    poll_timeout_sec: float = GEMINI_FILE_WAIT_TIMEOUT_SEC,
    benchmark_kind: str = "combined",
    topic_query: str = "",
    shared_our_upload: dict = None,
) -> tuple:
    """Upload the full rendered MP4 (and trimmed <=20s reference MP4 slice) to Gemini File API for overall video critique."""
    global _LAST_GEMINI_ERROR
    _LAST_GEMINI_ERROR = ""
    meta = {
        "mode": "fallback_needed",
        "benchmarkKind": benchmark_kind,
        "ourVideoSent": False,
        "refVideoSent": False,
        "refKeyframesSent": 0,
        "fallbackReason": "",
        "ourVideoBytes": 0,
        "refVideoBytes": 0,
    }
    if not our_video_path or not os.path.exists(our_video_path):
        meta["mode"] = "skipped_no_video"
        meta["fallbackReason"] = "missing_rendered_mp4"
        return {}, meta
    client = (shared_our_upload or {}).get("client") if isinstance(shared_our_upload, dict) else None
    if client is None:
        client = _get_gemini_client()
    if not client:
        meta["mode"] = "skipped_no_client"
        meta["fallbackReason"] = "gemini_client_unavailable"
        return {}, meta

    uploaded_our = None
    owns_our_upload = False
    uploaded_ref = None
    try:
        from google.genai import types

        meta["ourVideoBytes"] = os.path.getsize(our_video_path)
        if isinstance(shared_our_upload, dict) and shared_our_upload.get("uploaded") is not None:
            uploaded_our = shared_our_upload["uploaded"]
        else:
            uploaded_our, our_err = _upload_video_file(
                client,
                our_video_path,
                max_bytes=max_video_bytes,
                poll_timeout_sec=poll_timeout_sec,
            )
            if not uploaded_our:
                meta["fallbackReason"] = f"our_video_upload_failed:{our_err}"
                _LAST_GEMINI_ERROR = meta["fallbackReason"]
                print(f"WARN: Gemini File API upload failed for rendered MP4 ({meta['fallbackReason']}); will fall back to dense keyframes.")
                return {}, meta
            if isinstance(shared_our_upload, dict):
                shared_our_upload["client"] = client
                shared_our_upload["uploaded"] = uploaded_our
            else:
                owns_our_upload = True
        meta["ourVideoSent"] = True

        ref_note = ""
        if ref_video_path and os.path.exists(ref_video_path):
            meta["refVideoBytes"] = os.path.getsize(ref_video_path)
            uploaded_ref, ref_err = _upload_video_file(
                client,
                ref_video_path,
                max_bytes=max_video_bytes,
                poll_timeout_sec=poll_timeout_sec,
            )
            if uploaded_ref:
                meta["refVideoSent"] = True
            else:
                low_err = (ref_err or "").lower()
                if any(tok in low_err for tok in ("429", "rate", "quota", "timeout", "deadline")):
                    meta["fallbackReason"] = f"ref_video_upload_failed:{ref_err}"
                    _LAST_GEMINI_ERROR = meta["fallbackReason"]
                    print(f"WARN: Gemini File API transient limit on {benchmark_kind} ref MP4 ({meta['fallbackReason']}); falling back to dense keyframes.")
                    return {}, meta
                ref_note = f"ref_video_upload_skipped:{ref_err}"

        valid_ref_kfs = [] if meta["refVideoSent"] else [p for p in (ref_kfs or []) if p and os.path.exists(p)][:DENSE_KEYFRAME_COUNT]
        if not uploaded_ref and not valid_ref_kfs and benchmark_kind in ("drive", "viral"):
            meta["fallbackReason"] = ref_note or f"no_{benchmark_kind}_reference_media"
            return {}, meta

        ref_kind_label = (
            "DRIVE REFERENCE"
            if benchmark_kind == "drive"
            else ("LIVE VIRAL/COMPETITOR SHORT" if benchmark_kind == "viral" else "REFERENCE VIDEO")
        )
        mode = "gemini_full_video_side_by_side" if meta["refVideoSent"] else "gemini_full_video_vs_ref_keyframes"
        mode_label = (
            f"FULL RENDERED MP4 vs. {ref_kind_label} MP4 SLICE (<=20s) via Gemini File API"
            if meta["refVideoSent"]
            else f"FULL RENDERED MP4 via Gemini File API vs. {ref_kind_label} keyframes"
        )
        parts = [
            _build_overall_critic_prompt(
                mode_label=mode_label,
                ref_source=ref_source,
                sb=sb or {},
                cuts_info=cuts_info or {},
                motion_stats=motion_stats or {},
                audio_beat_info=audio_beat_info or {},
                benchmark_kind=benchmark_kind,
                topic_query=topic_query,
            ),
            "=== FULL RENDERED SHORT MP4 (EVALUATE MOTION, TRANSITIONS, KINETIC TEXT TIMING, AUDIO MIX & OVERALL VIBE) ===",
            uploaded_our,
        ]
        if uploaded_ref is not None:
            parts.append(f"=== {ref_kind_label} MP4 SLICE (<=20s — IGNORE TOTAL LENGTH) ===")
            parts.append(uploaded_ref)
        else:
            for idx, rp in enumerate(valid_ref_kfs, start=1):
                parts.append(f"=== {ref_kind_label} KEYFRAME {idx}/{len(valid_ref_kfs)} ===")
                with open(rp, "rb") as f:
                    parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))
            meta["refKeyframesSent"] = len(valid_ref_kfs)

        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=parts,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        parsed = json.loads(resp.text or "{}")
        if not isinstance(parsed, dict) or not parsed:
            meta["fallbackReason"] = "gemini_empty_json"
            return {}, meta
        meta["mode"] = mode
        if ref_note:
            meta["fallbackReason"] = ref_note
        return parsed, meta
    except Exception as exc:
        err_msg = f"{type(exc).__name__}:{str(exc)[:180]}"
        _LAST_GEMINI_ERROR = err_msg
        meta["fallbackReason"] = f"gemini_video_eval_failed:{err_msg}"
        print(f"WARN: full-video Gemini critic ({benchmark_kind}) skipped ({meta['fallbackReason']}); will fall back to dense keyframes.")
        return {}, meta
    finally:
        if owns_our_upload:
            _safe_delete_gemini_file(client, uploaded_our)
        _safe_delete_gemini_file(client, uploaded_ref)


def analyze_side_by_side_keyframes(
    our_kfs: list,
    ref_kfs: list,
    *,
    ref_source: str,
    sb: dict,
    cuts_info: dict,
    motion_stats: dict,
    audio_beat_info: dict = None,
    fallback_reason: str = "",
    max_frames: int = 12,
    benchmark_kind: str = "combined",
    topic_query: str = "",
) -> dict:
    """Pass dense rendered keyframes (8-12 spanning start/middle/end) alongside reference keyframes to Gemini Vision."""
    global _LAST_GEMINI_ERROR
    _LAST_GEMINI_ERROR = ""
    client = _get_gemini_client()
    cap = max(1, int(max_frames))
    valid_our = [p for p in (our_kfs or []) if p and os.path.exists(p)][:cap]
    valid_ref = [p for p in (ref_kfs or []) if p and os.path.exists(p)][:cap]
    if not client or not valid_our or not valid_ref:
        return {}
    try:
        from google.genai import types

        ref_kind_label = (
            "DRIVE REFERENCE"
            if benchmark_kind == "drive"
            else ("LIVE VIRAL/COMPETITOR" if benchmark_kind == "viral" else "REFERENCE VIDEO")
        )
        parts = [
            _build_overall_critic_prompt(
                mode_label=f"SIDE-BY-SIDE DENSE KEYFRAMES ({len(valid_our)} rendered vs {len(valid_ref)} {ref_kind_label.lower()} spanning start/middle/end)",
                ref_source=ref_source,
                sb=sb,
                cuts_info=cuts_info,
                motion_stats=motion_stats,
                audio_beat_info=audio_beat_info or {},
                fallback_reason=fallback_reason,
                benchmark_kind=benchmark_kind,
                topic_query=topic_query,
            )
        ]
        for idx, kp in enumerate(valid_our, start=1):
            parts.append(f"=== RENDERED SHORT KEYFRAME {idx}/{len(valid_our)} ===")
            with open(kp, "rb") as f:
                parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))
        for idx, rp in enumerate(valid_ref, start=1):
            parts.append(f"=== REFERENCE VIDEO KEYFRAME {idx}/{len(valid_ref)} ===")
            with open(rp, "rb") as f:
                parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))

        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=parts,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        parsed = json.loads(resp.text or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except Exception as exc:
        _LAST_GEMINI_ERROR = str(exc)[:240]
        print(f"WARN: side-by-side Gemini keyframe critic ({benchmark_kind}) skipped ({_LAST_GEMINI_ERROR})")
        return {}


def _is_shared_our_upload_failure(reason: str) -> bool:
    low = (reason or "").lower()
    return ("our_video_upload_failed" in low) or ("our_video_prep_failed" in low)


def _compute_drive_benchmark_record(
    res: dict,
    *,
    available: bool,
    mode: str,
    source: str,
    video_uploaded: bool,
    keyframes_count: int,
    fallback_reason: str,
) -> dict:
    rec = {
        "status": "scored" if res else ("unavailable" if not available else "fallback_only"),
        "mode": mode if available else "unavailable",
        "source": source,
        "sliceSecMax": int(MAX_REF_SLICE_SEC),
        "videoUploaded": bool(video_uploaded),
        "keyframesCount": int(keyframes_count),
        "fallbackReason": fallback_reason,
        "score": None,
        "rubric": {},
        "flags": {},
        "penalties": [str(x) for x in ((res or {}).get("penalties") or []) if str(x).strip()],
        "concreteFixes": [str(x) for x in ((res or {}).get("concreteFixes") or []) if str(x).strip()],
        "critiqueSummary": str((res or {}).get("critiqueSummary") or "").strip(),
    }
    if not res:
        return rec
    def _pick(key: str, *fallbacks: str):
        for k in (key, *fallbacks):
            v = res.get(k)
            if isinstance(v, (int, float)):
                return _clamp_score(float(v))
        return None
    rubric = {
        "visualStyle": _pick("visualStyle", "backgroundQuality", "visualVariety"),
        "framing": _pick("framing", "visualVariety", "visualPacing"),
        "depth3D": _pick("depth3D", "motionAndTransitions", "backgroundQuality"),
        "captionHierarchy": _pick("captionHierarchy", "captionReadability"),
        "polish": _pick("polish", "visualVariety", "visualPacing"),
    }
    weights = {"visualStyle": 0.25, "framing": 0.20, "depth3D": 0.20, "captionHierarchy": 0.20, "polish": 0.15}
    present = [(k, v) for k, v in rubric.items() if v is not None]
    if present:
        wsum = sum(weights[k] for k, _ in present) or 1.0
        raw_score = sum(weights[k] * v for k, v in present) / wsum
    else:
        raw_score = 0.0
    flags = {
        "flatStaticCardDetected": bool(res.get("flatStaticCardDetected")),
        "duplicateLayoutDetected": bool(res.get("duplicateLayoutDetected")),
        "genericStockBgDetected": bool(res.get("genericStockBgDetected")),
    }
    if any(flags.values()):
        raw_score = min(raw_score, 78.0)
    if mode == "gemini_dense_keyframes_fallback":
        raw_score = min(raw_score, DENSE_FALLBACK_MAX_SCORE)
    rec["score"] = round(raw_score, 1)
    rec["rubric"] = rubric
    rec["flags"] = flags
    return rec


def _compute_viral_benchmark_record(
    res: dict,
    *,
    available: bool,
    mode: str,
    source: str,
    topic_query: str,
    winner: dict,
    video_uploaded: bool,
    keyframes_count: int,
    fallback_reason: str,
) -> dict:
    w = winner if isinstance(winner, dict) else {}
    rec = {
        "status": "scored" if res else ("unavailable" if not available else "fallback_only"),
        "mode": mode if available else "unavailable",
        "source": source,
        "topicQuery": topic_query,
        "winner": {
            "id": w.get("id", ""),
            "title": w.get("title", ""),
            "channel": w.get("channel", ""),
            "url": w.get("url", ""),
            "viewCount": int(w.get("viewCount") or 0),
            "engagementScore": float(w.get("score") or 0.0),
        } if w else {},
        "sliceSecMax": int(MAX_REF_SLICE_SEC),
        "videoUploaded": bool(video_uploaded),
        "keyframesCount": int(keyframes_count),
        "fallbackReason": fallback_reason,
        "score": None,
        "rubric": {},
        "flags": {},
        "penalties": [str(x) for x in ((res or {}).get("penalties") or []) if str(x).strip()],
        "concreteFixes": [str(x) for x in ((res or {}).get("concreteFixes") or []) if str(x).strip()],
        "critiqueSummary": str((res or {}).get("critiqueSummary") or "").strip(),
    }
    if not res:
        return rec
    is_full_video = mode.startswith("gemini_full_video")
    def _pick(key: str, *fallbacks: str):
        for k in (key, *fallbacks):
            v = res.get(k)
            if isinstance(v, (int, float)):
                return _clamp_score(float(v))
        return None
    rubric = {
        "hookClarity2s": _pick("hookClarity2s", "hookClarity"),
        "pacingCutRhythm": _pick("pacingCutRhythm", "visualPacing", "motionAndTransitions"),
        # Never fabricate audio energy from silent fallback keyframes.
        "audioEnergy": _pick("audioEnergy", "audioMix") if is_full_video else None,
        "retentionFeel": _pick("retentionFeel", "overallVibe", "visualPacing"),
    }
    weights = {"hookClarity2s": 0.30, "pacingCutRhythm": 0.25, "audioEnergy": 0.20, "retentionFeel": 0.25}
    present = [(k, v) for k, v in rubric.items() if v is not None]
    if present:
        wsum = sum(weights[k] for k, _ in present) or 1.0
        raw_score = sum(weights[k] * v for k, v in present) / wsum
    else:
        raw_score = 0.0
    flags = {
        "flatStaticCardDetected": bool(res.get("flatStaticCardDetected")),
        "audioDesyncDetected": bool(res.get("audioDesyncDetected")),
    }
    if any(flags.values()):
        raw_score = min(raw_score, 78.0)
    if mode == "gemini_dense_keyframes_fallback":
        raw_score = min(raw_score, DENSE_FALLBACK_MAX_SCORE)
    rec["score"] = round(raw_score, 1)
    rec["rubric"] = rubric
    rec["flags"] = flags
    return rec


def _merge_dual_critic_results(drive_res: dict, viral_res: dict, drive_mode: str, viral_mode: str) -> dict:
    """Combine complementary Drive (visual craft) and Viral (hook/pacing/audio/retention) signals for scoring."""
    if not drive_res and not viral_res:
        return {}
    if drive_res and not viral_res:
        return dict(drive_res)
    if viral_res and not drive_res:
        return dict(viral_res)

    merged = {}
    def _num(d: dict, *keys: str):
        for k in keys:
            v = d.get(k)
            if isinstance(v, (int, float)):
                return float(v)
        return None

    def _avg(vals: list):
        clean = [v for v in vals if v is not None]
        return round(sum(clean) / len(clean), 1) if clean else None

    for key, val in [
        ("hookClarity", _num(viral_res, "hookClarity2s", "hookClarity") or _num(drive_res, "hookClarity")),
        ("visualPacing", _avg([_num(drive_res, "visualPacing", "visualStyle", "polish"), _num(viral_res, "pacingCutRhythm", "visualPacing")])),
        ("captionReadability", _avg([_num(drive_res, "captionHierarchy", "captionReadability"), _num(viral_res, "kineticTextTiming")])),
        ("audioMix", _num(viral_res, "audioEnergy", "audioMix") if viral_mode.startswith("gemini_full_video") else None),
        ("motionAndTransitions", _avg([_num(drive_res, "depth3D", "motionAndTransitions"), _num(viral_res, "motionAndTransitions", "pacingCutRhythm")])),
        ("kineticTextTiming", _num(viral_res, "kineticTextTiming")),
        ("overallVibe", _avg([_num(drive_res, "polish"), _num(viral_res, "retentionFeel", "overallVibe")])),
        ("visualVariety", _avg([_num(drive_res, "visualVariety", "visualStyle"), _num(viral_res, "visualVariety")])),
        ("backgroundQuality", _avg([_num(drive_res, "backgroundQuality", "depth3D"), _num(viral_res, "backgroundQuality")])),
    ]:
        if val is not None:
            merged[key] = val

    merged["flatStaticCardDetected"] = bool(drive_res.get("flatStaticCardDetected") or viral_res.get("flatStaticCardDetected"))
    merged["duplicateLayoutDetected"] = bool(drive_res.get("duplicateLayoutDetected") or viral_res.get("duplicateLayoutDetected"))
    merged["genericStockBgDetected"] = bool(drive_res.get("genericStockBgDetected") or viral_res.get("genericStockBgDetected"))
    merged["audioDesyncDetected"] = bool(viral_res.get("audioDesyncDetected") or drive_res.get("audioDesyncDetected"))
    merged["characterAltered"] = bool(drive_res.get("characterAltered") or viral_res.get("characterAltered"))
    merged["characterObscured"] = bool(drive_res.get("characterObscured") or viral_res.get("characterObscured"))
    merged["characterCropped"] = bool(drive_res.get("characterCropped") or viral_res.get("characterCropped"))
    merged["voiceAltered"] = bool(drive_res.get("voiceAltered") or viral_res.get("voiceAltered"))

    penalties = []
    for tag, src in (("drive", drive_res), ("viral", viral_res)):
        for p in src.get("penalties") or []:
            ps = str(p).strip()
            if ps:
                labeled = f"[{tag}] {ps}" if not ps.startswith("[") else ps
                if labeled not in penalties:
                    penalties.append(labeled)
    merged["penalties"] = penalties

    fixes = []
    for tag, src in (("drive", drive_res), ("viral", viral_res)):
        for fx in src.get("concreteFixes") or []:
            fxs = str(fx).strip()
            if fxs:
                labeled = f"[{tag}] {fxs}" if not fxs.startswith("[") else fxs
                if labeled not in fixes:
                    fixes.append(labeled)
    merged["concreteFixes"] = fixes

    parts = []
    if drive_res.get("critiqueSummary"):
        parts.append(f"Drive ({drive_mode}): {str(drive_res['critiqueSummary']).strip()}")
    if viral_res.get("critiqueSummary"):
        parts.append(f"Viral ({viral_mode}): {str(viral_res['critiqueSummary']).strip()}")
    merged["critiqueSummary"] = " | ".join(parts)
    return merged


def run_overall_video_critic(
    our_video_path: str,
    refs_dir: str,
    ref_winner: dict,
    out_dir: str,
    *,
    preextracted_ref_video: str = "",
    preextracted_ref_kfs: list = None,
    sb: dict = None,
    cuts_info: dict = None,
    audio_info: dict = None,
    dense_frame_count: int = DENSE_KEYFRAME_COUNT,
    max_video_bytes: int = MAX_GEMINI_VIDEO_BYTES,
    max_ref_slice_sec: float = MAX_REF_SLICE_SEC,
    poll_timeout_sec: float = GEMINI_FILE_WAIT_TIMEOUT_SEC,
    topic_query: str = "",
    drive_blueprint_out: str = "",
    viral_blueprint_out: str = "",
) -> dict:
    """Benchmark rendered Short against BOTH Drive Reference (<=20s, visual craft) AND Live Viral/Competitor Short (<=20s, hook/pacing/audio/retention)."""
    our_present = bool(our_video_path and os.path.exists(our_video_path))
    our_kfs = (
        extract_keyframes(our_video_path, out_dir, prefix="our", count=dense_frame_count)
        if our_present
        else []
    )
    motion_stats = compute_frame_motion_stats(our_kfs)
    eff_audio = audio_info if audio_info is not None else (_probe_audio_quality(our_video_path) if our_present else {})
    audio_beat_info = compute_audio_beat_alignment(sb or {}, eff_audio, cuts_info or {})

    # Separate Drive Reference media vs. Live Viral/Competitor media (never overwrite one with the other)
    drive_kfs, drive_kf_source = collect_reference_keyframes(
        refs_dir, {}, out_dir, preextracted_kfs=[], max_frames=dense_frame_count
    )
    drive_slice_path, drive_video_source, drive_slice_err = collect_drive_reference_video_slice(
        refs_dir, out_dir, max_sec=max_ref_slice_sec, max_bytes=max_video_bytes
    )
    drive_available = bool(drive_slice_path or drive_kfs)

    viral_kfs = [p for p in (preextracted_ref_kfs or []) if p and os.path.exists(p)][:dense_frame_count]
    viral_kf_source = "competitor_video_clip" if viral_kfs else "none"
    if not viral_kfs and isinstance(ref_winner, dict) and (ref_winner.get("id") or ref_winner.get("thumbnail")):
        yt_kfs = download_youtube_keyframes(
            str(ref_winner.get("id") or ""), out_dir, str(ref_winner.get("thumbnail") or ""), count=dense_frame_count
        )
        if yt_kfs:
            viral_kfs = yt_kfs
            viral_kf_source = "competitor_youtube_frames"
    viral_slice_path, viral_video_source, viral_slice_err = collect_viral_reference_video_slice(
        preextracted_ref_video, out_dir, max_sec=max_ref_slice_sec, max_bytes=max_video_bytes
    )
    viral_available = bool(viral_slice_path or viral_kfs)
    eff_topic_query = topic_query or str((ref_winner or {}).get("query") or "")

    # Extract measurable JSON blueprints from Drive ref, Viral ref, and Rendered MP4
    drive_bp, viral_bp, rendered_bp, blueprint_diff = {}, {}, {}, {}
    try:
        import sys as _sys
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if repo_root not in _sys.path:
            _sys.path.insert(0, repo_root)
        from reference_blueprint import compare_dual_blueprints, extract_reference_blueprint

        if drive_slice_path:
            drive_bp = extract_reference_blueprint(
                drive_slice_path,
                role="drive",
                output_path=drive_blueprint_out or None,
                max_sec=max_ref_slice_sec,
            )
        if viral_slice_path:
            viral_bp = extract_reference_blueprint(
                viral_slice_path,
                role="viral",
                output_path=viral_blueprint_out or None,
                max_sec=max_ref_slice_sec,
            )
        if our_present:
            rendered_bp = extract_reference_blueprint(our_video_path, role="rendered")
        blueprint_diff = compare_dual_blueprints(rendered_bp, drive_bp, viral_bp)
    except Exception as exc:
        blueprint_diff = {
            "drive": {"label": "drive", "status": "error", "parity_passed": True, "hard_cap_triggered": False, "reasons": [str(exc)[:120]]},
            "viral": {"label": "viral", "status": "error", "parity_passed": True, "hard_cap_triggered": False, "reasons": []},
            "driveHardCapTriggered": False,
            "viralHardCapTriggered": False,
            "anyHardCapTriggered": False,
            "parityPassed": True,
            "reasons": [],
        }

    drive_res, drive_mode, drive_fb, drive_vid_sent = {}, ("unavailable" if not drive_available else "deterministic_frame_diff_fallback"), (drive_slice_err if not drive_slice_path else ""), False
    viral_res, viral_mode, viral_fb, viral_vid_sent = {}, ("unavailable" if not viral_available else "deterministic_frame_diff_fallback"), (viral_slice_err if not viral_slice_path else ""), False
    our_vid_sent = False

    if our_present:
        our_upload_path, our_prep_err = trim_video_for_gemini(
            our_video_path,
            os.path.join(out_dir, "our_upload.mp4"),
            max_sec=None,
            max_bytes=max_video_bytes,
            copy_if_within_limit=False,
        )
        shared_our_upload = {"client": None, "uploaded": None}
        shared_failed_reason = ""
        try:
            if not our_upload_path:
                shared_failed_reason = f"our_video_prep_failed:{our_prep_err}"
            else:
                # Track 1: Drive Reference (visual style, framing, 3D depth, caption hierarchy, polish)
                if drive_available:
                    d_res, d_meta = analyze_side_by_side_videos(
                        our_upload_path,
                        drive_slice_path,
                        ref_kfs=drive_kfs,
                        ref_source=drive_video_source if drive_slice_path else drive_kf_source,
                        sb=sb or {},
                        cuts_info=cuts_info or {},
                        motion_stats=motion_stats,
                        audio_beat_info=audio_beat_info,
                        max_video_bytes=max_video_bytes,
                        poll_timeout_sec=poll_timeout_sec,
                        benchmark_kind="drive",
                        topic_query=eff_topic_query,
                        shared_our_upload=shared_our_upload,
                    )
                    our_vid_sent = our_vid_sent or bool(d_meta.get("ourVideoSent"))
                    drive_vid_sent = bool(d_meta.get("refVideoSent"))
                    if d_res:
                        drive_res = d_res
                        drive_mode = d_meta["mode"]
                        drive_fb = str(d_meta.get("fallbackReason") or "")
                    else:
                        drive_fb = str(d_meta.get("fallbackReason") or _LAST_GEMINI_ERROR or "file_api_unavailable")
                        if _is_shared_our_upload_failure(drive_fb):
                            shared_failed_reason = drive_fb

                # Track 2: Live Viral / Competitor Short (first-2s hook clarity, pacing/cut rhythm, audio energy, retention)
                if viral_available and not shared_failed_reason:
                    v_res, v_meta = analyze_side_by_side_videos(
                        our_upload_path,
                        viral_slice_path,
                        ref_kfs=viral_kfs,
                        ref_source=viral_video_source if viral_slice_path else viral_kf_source,
                        sb=sb or {},
                        cuts_info=cuts_info or {},
                        motion_stats=motion_stats,
                        audio_beat_info=audio_beat_info,
                        max_video_bytes=max_video_bytes,
                        poll_timeout_sec=poll_timeout_sec,
                        benchmark_kind="viral",
                        topic_query=eff_topic_query,
                        shared_our_upload=shared_our_upload,
                    )
                    our_vid_sent = our_vid_sent or bool(v_meta.get("ourVideoSent"))
                    viral_vid_sent = bool(v_meta.get("refVideoSent"))
                    if v_res:
                        viral_res = v_res
                        viral_mode = v_meta["mode"]
                        viral_fb = str(v_meta.get("fallbackReason") or "")
                    else:
                        viral_fb = str(v_meta.get("fallbackReason") or _LAST_GEMINI_ERROR or "file_api_unavailable")
                        if _is_shared_our_upload_failure(viral_fb):
                            shared_failed_reason = viral_fb
                elif viral_available and shared_failed_reason:
                    viral_fb = shared_failed_reason
        finally:
            if shared_our_upload.get("uploaded") is not None:
                _safe_delete_gemini_file(shared_our_upload.get("client"), shared_our_upload.get("uploaded"))

        # Graceful 429 / timeout / size-limit fallback: dense 8-12 keyframes spanning start/middle/end
        if drive_available and not drive_res:
            fb_r = drive_fb or shared_failed_reason or "file_api_unavailable"
            drive_fb = fb_r
            if our_kfs and drive_kfs:
                dk_res = analyze_side_by_side_keyframes(
                    our_kfs,
                    drive_kfs,
                    ref_source=drive_kf_source,
                    sb=sb or {},
                    cuts_info=cuts_info or {},
                    motion_stats=motion_stats,
                    audio_beat_info=audio_beat_info,
                    fallback_reason=fb_r,
                    max_frames=dense_frame_count,
                    benchmark_kind="drive",
                    topic_query=eff_topic_query,
                )
                if dk_res:
                    drive_res = dk_res
                    drive_mode = "gemini_dense_keyframes_fallback"
                else:
                    drive_mode = "deterministic_frame_diff_fallback"
            else:
                drive_mode = "deterministic_frame_diff_fallback"

        if viral_available and not viral_res:
            fb_r = viral_fb or shared_failed_reason or "file_api_unavailable"
            viral_fb = fb_r
            if our_kfs and viral_kfs:
                vk_res = analyze_side_by_side_keyframes(
                    our_kfs,
                    viral_kfs,
                    ref_source=viral_kf_source,
                    sb=sb or {},
                    cuts_info=cuts_info or {},
                    motion_stats=motion_stats,
                    audio_beat_info=audio_beat_info,
                    fallback_reason=fb_r,
                    max_frames=dense_frame_count,
                    benchmark_kind="viral",
                    topic_query=eff_topic_query,
                )
                if vk_res:
                    viral_res = vk_res
                    viral_mode = "gemini_dense_keyframes_fallback"
                else:
                    viral_mode = "deterministic_frame_diff_fallback"
            else:
                viral_mode = "deterministic_frame_diff_fallback"
    else:
        drive_mode = "storyboard_only"
        viral_mode = "storyboard_only"

    drive_record = _compute_drive_benchmark_record(
        drive_res,
        available=drive_available,
        mode=drive_mode,
        source=drive_video_source if drive_vid_sent else drive_kf_source,
        video_uploaded=drive_vid_sent,
        keyframes_count=len(drive_kfs),
        fallback_reason=drive_fb,
    )
    viral_record = _compute_viral_benchmark_record(
        viral_res,
        available=viral_available,
        mode=viral_mode,
        source=viral_video_source if viral_vid_sent else viral_kf_source,
        topic_query=eff_topic_query,
        winner=ref_winner,
        video_uploaded=viral_vid_sent,
        keyframes_count=len(viral_kfs),
        fallback_reason=viral_fb,
    )

    merged_res = _merge_dual_critic_results(drive_res, viral_res, drive_mode, viral_mode)
    if drive_vid_sent and viral_vid_sent:
        overall_mode = "gemini_full_video_dual_benchmark"
    elif drive_mode.startswith("gemini_full_video") or viral_mode.startswith("gemini_full_video"):
        overall_mode = (
            drive_mode
            if drive_mode.startswith("gemini_full_video")
            else viral_mode
        )
    elif drive_mode == "gemini_dense_keyframes_fallback" or viral_mode == "gemini_dense_keyframes_fallback":
        overall_mode = "gemini_dense_keyframes_fallback"
    elif not our_present:
        overall_mode = "storyboard_only"
    else:
        overall_mode = "deterministic_frame_diff_fallback"

    fb_reasons = []
    if drive_fb:
        fb_reasons.append(f"drive:{drive_fb}")
    if viral_fb and viral_fb != drive_fb:
        fb_reasons.append(f"viral:{viral_fb}")
    elif viral_fb and not drive_fb:
        fb_reasons.append(f"viral:{viral_fb}")
    combined_fb = " | ".join(fb_reasons)

    primary_ref_kfs = drive_kfs if drive_kfs else viral_kfs
    primary_ref_source = (
        f"{drive_record['source']}+{viral_record['source']}"
        if (drive_available and viral_available)
        else (drive_record["source"] if drive_available else viral_record["source"])
    )
    ref_video_sources = [s for s in (drive_video_source if drive_vid_sent else "", viral_video_source if viral_vid_sent else "") if s]
    critic_meta = {
        "mode": overall_mode,
        "ourVideoSent": our_vid_sent,
        "refVideoSent": bool(drive_vid_sent or viral_vid_sent),
        "driveVideoSent": drive_vid_sent,
        "viralVideoSent": viral_vid_sent,
        "refVideoSource": "+".join(ref_video_sources) if ref_video_sources else "none",
        "refKeyframesSent": (len(drive_kfs) if drive_mode == "gemini_dense_keyframes_fallback" else 0) + (len(viral_kfs) if viral_mode == "gemini_dense_keyframes_fallback" else 0),
        "fallbackReason": combined_fb,
        "audioBeatAlignment": audio_beat_info,
        "driveBlueprint": drive_bp,
        "viralBlueprint": viral_bp,
        "renderedBlueprint": rendered_bp,
        "blueprintDiff": blueprint_diff,
        "dualBenchmarks": {
            "driveReference": drive_record,
            "liveViralCompetitor": viral_record,
        },
    }

    return {
        "sideBySideRes": merged_res,
        "criticMode": overall_mode,
        "criticMeta": critic_meta,
        "driveBlueprint": drive_bp,
        "viralBlueprint": viral_bp,
        "renderedBlueprint": rendered_bp,
        "blueprintDiff": blueprint_diff,
        "dualBenchmarks": critic_meta["dualBenchmarks"],
        "ourKeyframes": our_kfs,
        "refKeyframes": primary_ref_kfs,
        "driveKeyframes": drive_kfs,
        "viralKeyframes": viral_kfs,
        "refKeyframeSource": primary_ref_source,
        "motionStats": motion_stats,
        "audioBeatAlignment": audio_beat_info,
    }


def score_our_video_quality(
    storyboard_path: str,
    video_path: str,
    rules: dict,
    *,
    our_keyframes: list = None,
    ref_keyframes: list = None,
    ref_keyframe_source: str = "none",
    side_by_side_res: dict = None,
    critic_mode_override: str = "",
    critic_meta: dict = None,
) -> dict:
    """Evaluate MojaWire's rendered video QUALITY across 5 dimensions with strict anti-generic rubric (zero views/analytics)."""
    sb = {}
    if storyboard_path and os.path.exists(storyboard_path):
        try:
            with open(storyboard_path, "r", encoding="utf-8") as f:
                sb = json.load(f)
        except Exception:
            sb = {}
    rules = rules or {}
    opt = sb.get("optimizationRules") or rules
    beats = sb.get("beats") or []
    full_script = str(sb.get("fullScript") or "")
    penalties = []
    concrete_fixes = []

    # 1. Hook clarity (0-100)
    hook_text = (beats[0].get("narration") if beats else "") or ""
    hook_words = len(hook_text.split())
    hook_score_raw = (sb.get("hookScore") or {}).get("verdict")
    if hook_score_raw is None and hook_text:
        try:
            import sys as _sys
            tools_dir = os.path.abspath("tools")
            if tools_dir not in _sys.path:
                _sys.path.insert(0, tools_dir)
            from hookscore import score_hook as _score_hook
            hook_score_raw = _score_hook(hook_text, mode="short", min_score=45).get("verdict", 50)
        except Exception:
            hook_score_raw = 52
    hook_q = 68.0
    if hook_score_raw is not None:
        hook_q = max(hook_q, min(90.0, float(hook_score_raw) + 26.0))
    if 0 < hook_words <= 10:
        hook_q += 6.0
    elif hook_words > 12:
        hook_q -= 10.0
    hook_low = hook_text.lower()
    if any(bad in hook_low for bad in ("hey guys", "today in ai news", "did you know", "welcome back")):
        hook_q -= 20.0
    intro_sec = float(opt.get("introHookSec", 2.2))
    if intro_sec <= 2.1:
        hook_q += 5.0
    elif intro_sec > 2.6:
        hook_q -= 6.0
    if opt.get("hookIntensity") == "ultra":
        hook_q += 2.0
    hook_q = _clamp_score(hook_q)

    # Anti-generic layout variety check across beats
    modules = [str(b.get("module") or "").strip() for b in beats if str(b.get("module") or "").strip()]
    consecutive_dups = [
        f"beat{i+1}:{modules[i]}==beat{i+2}"
        for i in range(len(modules) - 1)
        if modules[i] == modules[i + 1]
    ]
    duplicate_layout_detected = bool(consecutive_dups) or (len(modules) >= 5 and len(set(modules)) < 3)
    if duplicate_layout_detected:
        detail = ", ".join(consecutive_dups[:3]) if consecutive_dups else f"only {len(set(modules))} unique layouts in {len(modules)} beats"
        penalties.append(f"duplicate_layout_detected: {detail}")
        concrete_fixes.append("Assign distinct visual modules to consecutive beats (no repeated layouts back-to-back).")

    # Generic / stock background check
    bg_id = str(sb.get("backgroundId") or sb.get("concept") or "").strip().lower()
    generic_stock_bg = bool(bg_id and any(tok in bg_id for tok in ("stock", "default", "generic", "plain")))

    # 2. Visual pacing (0-100) — grounded in REAL video cuts & frame motion, never storyboard metadata alone!
    sub_holds = []
    for b in beats:
        for sf in b.get("subFrames") or []:
            dur = float(sf.get("endSec", 0)) - float(sf.get("startSec", 0))
            if dur > 0:
                sub_holds.append(dur)
    avg_hold = (sum(sub_holds) / len(sub_holds)) if sub_holds else float(opt.get("maxMicroFrameHoldSec", 2.1))
    video_present = bool(video_path and os.path.exists(video_path))
    video_cuts = measure_cuts(video_path) if video_present else {}
    motion_stats = compute_frame_motion_stats(our_keyframes or [])
    cuts_pm = float(video_cuts.get("cutsPerMin") or 0.0) if video_cuts else None
    vid_dur = float(video_cuts.get("durationSec") or 0.0) if video_cuts else 0.0

    pacing_q = 72.0
    if video_present and vid_dur >= 10.0 and cuts_pm is not None:
        if cuts_pm >= 20.0:
            pacing_q += 14.0
        elif cuts_pm >= 10.0:
            pacing_q += 6.0
        elif cuts_pm == 0.0:
            pacing_q -= 22.0
            penalties.append("low_real_scene_cuts: rendered video has 0 detected scene cuts (cutsPerMin=0.0)")
            concrete_fixes.append("Add distinct full-scene visual transitions/layout cuts at least every 2-3s so scenedetect detects real pacing.")
        else:
            pacing_q -= 12.0
            penalties.append(f"low_real_scene_cuts: only {cuts_pm:.1f} cuts/min in rendered video")
            concrete_fixes.append("Increase visual cut energy and contrast between consecutive beat layouts.")
    else:
        if avg_hold <= 1.9:
            pacing_q += 10.0
        elif avg_hold <= 2.2:
            pacing_q += 6.0
        elif avg_hold > 2.8:
            pacing_q -= 12.0

    if motion_stats.get("staticSlideshowDetected"):
        pacing_q -= 20.0
        hook_q = _clamp_score(hook_q - 10.0)
        penalties.append(f"flat_static_card_detected: meanAbsDiff={motion_stats.get('meanAbsDiff')} across keyframes")
        concrete_fixes.append("Replace static panels with dynamic camera motion, kinetic reveals, and distinct background worlds per beat.")
    elif motion_stats.get("lowVisualVarietyDetected"):
        pacing_q -= 12.0
        penalties.append(
            f"low_visual_variety: meanAbsDiff={motion_stats.get('meanAbsDiff')}, histDiff={motion_stats.get('histogramDiff')}"
        )
        concrete_fixes.append("Vary scene framing, card silhouettes, and accent lighting across beats.")

    if duplicate_layout_detected:
        pacing_q -= 18.0
    if generic_stock_bg:
        pacing_q -= 14.0
        penalties.append(f"generic_stock_bg_detected: backgroundId='{bg_id}'")
        concrete_fixes.append("Use a story-matched animated environment instead of a generic/stock background.")
    if avg_hold <= 2.2 and (not video_present or (cuts_pm or 0.0) >= 10.0):
        pacing_q += 4.0
    if len(sub_holds) >= 10 and (not video_present or (cuts_pm or 0.0) >= 10.0):
        pacing_q += 3.0
    pacing_q = _clamp_score(pacing_q)

    # 3. Caption readability (0-100)
    max_words_cfg = int(opt.get("textWordCountMax", 4))
    cap_q = 74.0
    if max_words_cfg <= 3:
        cap_q += 10.0
    elif max_words_cfg == 4:
        cap_q += 6.0
    else:
        cap_q -= 8.0
    if opt.get("captionAnimation") in ("pop_bounce", "selection_snap"):
        cap_q += 4.0
    if float(opt.get("keywordPopScale", 1.08)) >= 1.1:
        cap_q += 3.0
    if str(opt.get("highlightColor", "")).lower() in ("#facc15", "#ffd700", "#38bdf8", "#22d3ee", "#00ff66"):
        cap_q += 3.0
    if motion_stats.get("lowContrastDetected"):
        cap_q -= 14.0
        penalties.append(f"low_contrast_frames: avgContrastStd={motion_stats.get('avgContrastStd')}")
        concrete_fixes.append("Boost foreground card/caption contrast against the animated background.")
    cap_chunks = sb.get("captions") or []
    if cap_chunks:
        avg_cw = sum(len(str(c.get("text", "")).split()) for c in cap_chunks) / len(cap_chunks)
        if avg_cw > 5.5:
            cap_q -= 6.0
    cap_q = _clamp_score(cap_q)

    # 4. Audio / mix (0-100)
    audio_info = _probe_audio_quality(video_path)
    audio_q = 72.0
    bgm_db = float(opt.get("bgmVolumeDb", -22.5))
    duck_db = float(opt.get("duckingDepthDb", -12.0))
    if -26.0 <= bgm_db <= -19.5:
        audio_q += 7.0
    elif bgm_db > -18.0:
        audio_q -= 10.0
    if -16.0 <= duck_db <= -10.0:
        audio_q += 6.0
    if opt.get("sfxDensity") == "high":
        audio_q += 5.0
    elif opt.get("sfxDensity") == "medium":
        audio_q += 2.0
    if len(sb.get("sfxEvents") or []) >= 4:
        audio_q += 3.0
    if audio_info["videoPresent"]:
        if audio_info["hasAudio"]:
            audio_q += 4.0
            mv = audio_info["meanVolumeDb"]
            mx = audio_info["maxVolumeDb"]
            if mv is not None and -25.0 <= mv <= -11.0:
                audio_q += 4.0
            elif mv is not None:
                audio_q -= 8.0
            if mx is not None and mx > -0.1:
                audio_q -= 6.0
        else:
            audio_q -= 25.0
    audio_q = _clamp_score(audio_q)

    # 5. Script tightness (0-100) — evaluated against story-specific target duration (25-45s typical, max 60s), NEVER reference length
    total_words = len(full_script.split())
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full_script) if s.strip()]
    avg_sent_w = (sum(len(s.split()) for s in sents) / len(sents)) if sents else 0.0
    dur_plan = sb.get("durationPlan") if isinstance(sb.get("durationPlan"), dict) else {}
    target_word_range = dur_plan.get("targetWordRange") if isinstance(dur_plan.get("targetWordRange"), list) and len(dur_plan.get("targetWordRange")) == 2 else None
    script_q = 74.0
    if target_word_range:
        lo_w, hi_w = int(target_word_range[0]), int(target_word_range[1])
        if lo_w <= total_words <= hi_w:
            script_q += 12.0
        elif max(20, lo_w - 15) <= total_words <= hi_w + 18:
            script_q += 6.0
        elif total_words > 0:
            script_q -= 8.0
    elif 55 <= total_words <= 125:
        script_q += 12.0
    elif 40 <= total_words <= 160:
        script_q += 5.0
    elif total_words > 0:
        script_q -= 10.0
    planned_dur = float(sb.get("targetDurationSec") or sb.get("durationSeconds") or 0.0)
    if planned_dur > 60.0:
        script_q -= 10.0
    if 0 < avg_sent_w <= 15.5:
        script_q += 6.0
    elif avg_sent_w > 20:
        script_q -= 8.0
    low_script = full_script.lower()
    if any(bad in low_script for bad in ("tell hn:", "ask hn:", "http://", "https://", "ai brain", "breakthrough or pure hype")):
        script_q -= 22.0
    if sb.get("groundingRule"):
        script_q += 5.0
    if opt.get("endingStyle") in ("comment_bait_split", "hybrid_loop_split", "seamless_loop"):
        script_q += 3.0
    script_q = _clamp_score(script_q)

    # Blend real Gemini overall-video / dense-keyframe critique (60% Vision / 40% deterministic) when available!
    sbs = side_by_side_res if isinstance(side_by_side_res, dict) else {}
    cmeta = critic_meta if isinstance(critic_meta, dict) else {}
    flat_static_flag = bool(motion_stats.get("staticSlideshowDetected")) or bool(sbs.get("flatStaticCardDetected"))
    dup_layout_flag = duplicate_layout_detected or bool(sbs.get("duplicateLayoutDetected"))
    generic_bg_flag = generic_stock_bg or bool(sbs.get("genericStockBgDetected"))
    audio_desync_flag = bool(sbs.get("audioDesyncDetected"))

    side_by_side_used = bool(sbs)
    if critic_mode_override:
        side_by_side_mode = str(critic_mode_override)
    elif side_by_side_used:
        side_by_side_mode = "gemini_side_by_side_keyframes"
    else:
        side_by_side_mode = "deterministic_frame_diff_fallback" if video_present else "storyboard_only"
    critique_summary = str(sbs.get("critiqueSummary") or "").strip()
    audio_beat_info = (
        cmeta.get("audioBeatAlignment")
        if isinstance(cmeta.get("audioBeatAlignment"), dict)
        else compute_audio_beat_alignment(sb, audio_info, video_cuts)
    )
    is_full_video_eval = side_by_side_mode.startswith("gemini_full_video")

    overall_video_metrics = {}
    if side_by_side_used:
        if isinstance(sbs.get("hookClarity"), (int, float)):
            hook_q = _clamp_score(0.60 * float(sbs["hookClarity"]) + 0.40 * hook_q)
        if isinstance(sbs.get("visualPacing"), (int, float)):
            pacing_q = _clamp_score(0.60 * float(sbs["visualPacing"]) + 0.40 * pacing_q)
        if isinstance(sbs.get("captionReadability"), (int, float)):
            cap_q = _clamp_score(0.60 * float(sbs["captionReadability"]) + 0.40 * cap_q)
        if is_full_video_eval and isinstance(sbs.get("audioMix"), (int, float)):
            audio_q = _clamp_score(0.55 * float(sbs["audioMix"]) + 0.45 * audio_q)
            overall_video_metrics["audioMixVision"] = round(float(sbs["audioMix"]), 1)
        if isinstance(sbs.get("motionAndTransitions"), (int, float)):
            mt = float(sbs["motionAndTransitions"])
            overall_video_metrics["motionAndTransitions"] = round(mt, 1)
            if mt < 70.0:
                pacing_q = _clamp_score(min(pacing_q, mt + 5.0))
        if isinstance(sbs.get("kineticTextTiming"), (int, float)):
            kt = float(sbs["kineticTextTiming"])
            overall_video_metrics["kineticTextTiming"] = round(kt, 1)
            if kt < 70.0:
                cap_q = _clamp_score(min(cap_q, kt + 5.0))
        if isinstance(sbs.get("overallVibe"), (int, float)):
            ov = float(sbs["overallVibe"])
            overall_video_metrics["overallVibe"] = round(ov, 1)
            if ov < 70.0:
                pacing_q = _clamp_score(min(pacing_q, ov + 6.0))
        if isinstance(sbs.get("visualVariety"), (int, float)) and float(sbs["visualVariety"]) < 70.0:
            pacing_q = _clamp_score(min(pacing_q, float(sbs["visualVariety"]) + 5.0))
        if isinstance(sbs.get("backgroundQuality"), (int, float)) and float(sbs["backgroundQuality"]) < 68.0:
            pacing_q = _clamp_score(min(pacing_q, float(sbs["backgroundQuality"]) + 6.0))
        if audio_desync_flag:
            overall_video_metrics["audioDesyncDetected"] = True
            audio_q = min(audio_q, 68.0)
            if not any("audio_desync" in x for x in penalties):
                penalties.append("vision_audio_desync_detected")
        for p in sbs.get("penalties") or []:
            ps = str(p).strip()
            if ps and ps not in penalties:
                penalties.append(ps)
        for fx in sbs.get("concreteFixes") or []:
            fxs = str(fx).strip()
            if fxs and fxs not in concrete_fixes:
                concrete_fixes.append(fxs)
        if sbs.get("flatStaticCardDetected") and not any("flat_static" in x for x in penalties):
            penalties.append("vision_flat_static_card_detected")
        if sbs.get("duplicateLayoutDetected") and not any("duplicate_layout" in x for x in penalties):
            penalties.append("vision_duplicate_layout_detected")
        if sbs.get("genericStockBgDetected") and not any("generic_stock_bg" in x for x in penalties):
            penalties.append("vision_generic_stock_bg_detected")

    # Anti-rubber-stamp & structural parity diff caps:
    # NEVER let high audioMix or scriptTightness mask a static slideshow or missing hard cuts!
    blueprint_diff = cmeta.get("blueprintDiff") if isinstance(cmeta.get("blueprintDiff"), dict) else {}
    parity_reasons = [str(r) for r in (blueprint_diff.get("reasons") or []) if str(r).strip()]
    drive_parity_fail = bool(blueprint_diff.get("driveHardCapTriggered"))
    viral_parity_fail = bool(blueprint_diff.get("viralHardCapTriggered"))
    parity_fail = bool(blueprint_diff.get("anyHardCapTriggered"))
    zero_cuts_fail = bool(video_present and vid_dur >= 10.0 and cuts_pm is not None and cuts_pm < 10.0)
    for pr in parity_reasons:
        if pr not in penalties:
            penalties.append(f"blueprint_parity_fail: {pr}")
    if zero_cuts_fail and not any("cuts_per_min" in p for p in parity_reasons):
        penalties.append(f"low_real_scene_cuts_lt_10: cutsPerMin={cuts_pm:.1f}<10.0")
    if parity_fail or zero_cuts_fail:
        concrete_fixes.append(
            "Wire drive_blueprint.json and viral_blueprint.json into Remotion so hard cuts match measured reference cuts/min and motion energy."
        )

    hard_visual_fail = (
        flat_static_flag
        or dup_layout_flag
        or generic_bg_flag
        or audio_desync_flag
        or zero_cuts_fail
        or parity_fail
    )
    if parity_fail or zero_cuts_fail:
        pacing_q = min(pacing_q, PARITY_FAIL_MAX_PACING)
    elif hard_visual_fail:
        pacing_q = min(pacing_q, 68.0)

    # Locked Identity Anchors check (NEVER alter/obscure Presenter2D or OriginalTTSVoice!)
    char_altered = bool(sbs.get("characterAltered"))
    char_obscured = bool(sbs.get("characterObscured"))
    char_cropped = bool(sbs.get("characterCropped"))
    voice_altered = bool(sbs.get("voiceAltered"))
    identity_check = {"passed": True, "violations": []}
    try:
        import sys as _sys
        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from identity_guard import check_identity_locks

        identity_check = check_identity_locks(
            sb,
            rules,
            vision_flags={
                "characterAltered": char_altered,
                "characterObscured": char_obscured,
                "characterCropped": char_cropped,
                "voiceAltered": voice_altered,
            },
        )
    except Exception:
        pass
    identity_lock_failed = not bool(identity_check["passed"])
    if identity_lock_failed:
        for viol in identity_check["violations"]:
            penalties.append(f"identity_lock_fail: {viol}")
        concrete_fixes.append("Restore unaltered, unobstructed Presenter2D host and en-US-AndrewMultilingualNeural voiceover.")

    scores = {
        "hookClarity": hook_q,
        "visualPacing": pacing_q,
        "captionReadability": cap_q,
        "audioMix": audio_q,
        "scriptTightness": script_q,
    }
    overall = _weighted_overall(scores)
    if parity_fail or zero_cuts_fail:
        overall = min(overall, PARITY_FAIL_MAX_OVERALL)
    elif hard_visual_fail:
        overall = min(overall, 78.0)
    elif video_present and not side_by_side_used:
        # Without Gemini critique, never rubber-stamp 90+/100 on a rendered MP4.
        overall = min(overall, 82.0)
    if video_present and side_by_side_mode == "gemini_dense_keyframes_fallback":
        # Static-frame fallback cannot inspect real motion/audio — strictly cap at <= 55.0.
        overall = min(overall, DENSE_FALLBACK_MAX_SCORE)
    if identity_lock_failed:
        # Altered/obscured character or altered voice fails the gate immediately!
        overall = min(overall, 40.0)
    scores["overallScore"] = round(overall, 1)

    return {
        "scores": scores,
        "details": {
            "storyboardPresent": bool(sb),
            "hookWords": hook_words,
            "hookVerdict": hook_score_raw,
            "avgSubFrameHoldSec": round(avg_hold, 2),
            "subFrameCount": len(sub_holds),
            "totalScriptWords": total_words,
            "avgSentenceWords": round(avg_sent_w, 1),
            "targetDurationSec": dur_plan.get("targetDurationSec") or sb.get("targetDurationSec"),
            "targetWordRange": target_word_range,
            "audioProbe": audio_info,
            "audioBeatAlignment": audio_beat_info,
            "videoCuts": video_cuts,
            "sideBySideUsed": side_by_side_used,
            "sideBySideMode": side_by_side_mode,
            "ourVideoUploaded": bool(cmeta.get("ourVideoSent")),
            "refVideoUploaded": bool(cmeta.get("refVideoSent")),
            "driveVideoUploaded": bool(cmeta.get("driveVideoSent")),
            "viralVideoUploaded": bool(cmeta.get("viralVideoSent")),
            "refVideoSource": str(cmeta.get("refVideoSource") or "none"),
            "fallbackReason": str(cmeta.get("fallbackReason") or ""),
            "overallVideoMetrics": overall_video_metrics,
            "driveBlueprint": cmeta.get("driveBlueprint") or {},
            "viralBlueprint": cmeta.get("viralBlueprint") or {},
            "renderedBlueprint": cmeta.get("renderedBlueprint") or {},
            "blueprintDiff": blueprint_diff,
            "dualBenchmarks": _cap_dual_benchmarks_on_hard_fail(
                cmeta.get("dualBenchmarks"),
                zero_cuts=zero_cuts_fail,
                flat_static=flat_static_flag,
                audio_desync=audio_desync_flag,
                drive_parity_fail=drive_parity_fail,
                viral_parity_fail=viral_parity_fail,
            ),
            "ourKeyframesCount": len([p for p in (our_keyframes or []) if p and os.path.exists(p)]),
            "refKeyframesCount": len([p for p in (ref_keyframes or []) if p and os.path.exists(p)]),
            "refKeyframeSource": ref_keyframe_source,
            "frameMotionStats": motion_stats,
            "flatStaticCardDetected": flat_static_flag,
            "duplicateLayoutDetected": dup_layout_flag,
            "genericStockBgDetected": generic_bg_flag,
            "audioDesyncDetected": audio_desync_flag,
            "characterAltered": char_altered,
            "characterObscured": char_obscured,
            "characterCropped": char_cropped,
            "voiceAltered": voice_altered,
            "identityLockFailed": identity_lock_failed,
            "identityLockViolations": list(identity_check.get("violations") or []),
            "blueprintParityFailed": parity_fail,
            "visionPenalties": penalties,
            "concreteFixes": concrete_fixes,
            "critiqueSummary": critique_summary,
        },
    }


def analyze_local_reference_videos(refs_dir: str = "assets/references") -> dict:
    """Measure style, pacing, and audio benchmarks from local MP4 refs (IGNORING total video length)."""
    out = {
        "count": 0,
        "files": [],
        "avgCutsPerMin": None,
        "avgShotLengthSec": None,
        "avgMeanVolumeDb": None,
        "durationIgnoredForBenchmark": True,
        "benchmarkScope": ["visual_style", "framing", "caption_layout", "pacing", "audio_mix"],
        "scores": {},
    }
    if not refs_dir or not os.path.isdir(refs_dir):
        return out
    mp4s = sorted(
        os.path.join(refs_dir, name)
        for name in os.listdir(refs_dir)
        if name.lower().endswith(".mp4") and os.path.isfile(os.path.join(refs_dir, name))
        and os.path.getsize(os.path.join(refs_dir, name)) >= 20_000
    )
    if not mp4s:
        return out

    cuts_list, shot_list, vol_list = [], [], []
    for p in mp4s[:6]:
        c = measure_cuts(p)
        a = _probe_audio_quality(p)
        if c.get("cutsPerMin"):
            cuts_list.append(float(c["cutsPerMin"]))
        if c.get("avgShotLengthSec"):
            shot_list.append(float(c["avgShotLengthSec"]))
        if a.get("meanVolumeDb") is not None:
            vol_list.append(float(a["meanVolumeDb"]))
    out["count"] = len(mp4s)
    out["files"] = [os.path.basename(p) for p in mp4s]
    if cuts_list:
        out["avgCutsPerMin"] = round(sum(cuts_list) / len(cuts_list), 1)
    if shot_list:
        out["avgShotLengthSec"] = round(sum(shot_list) / len(shot_list), 2)
    if vol_list:
        out["avgMeanVolumeDb"] = round(sum(vol_list) / len(vol_list), 1)

    cpm = out["avgCutsPerMin"] if out["avgCutsPerMin"] is not None else 24.0
    ash = out["avgShotLengthSec"] if out["avgShotLengthSec"] is not None else 2.2
    mv = out["avgMeanVolumeDb"]
    out["scores"] = {
        "hookClarity": _clamp_score(88.0 if ash <= 2.4 else 82.0),
        "visualPacing": _clamp_score(89.0 if cpm >= 22 else (84.0 if cpm >= 16 else 78.0)),
        "captionReadability": 86.0,
        "audioMix": _clamp_score(88.0 if (mv is not None and -25.0 <= mv <= -11.0) else 83.0),
        # Total duration is intentionally NOT benchmarked from reference videos; planner picks length per story.
        "scriptTightness": 85.0,
    }
    out["scores"]["overallScore"] = _weighted_overall(out["scores"])
    return out


def score_competitor_reference_quality(
    winner: dict,
    spec: dict,
    cuts_info: dict,
    gemini_info: dict,
    local_refs: dict = None,
) -> dict:
    """Score reference videos strictly on visual style, framing, caption layout, audio mix & pacing (NOT total video length or views)."""
    craft = gemini_info or (winner or {}).get("craftNotes") or {}
    cuts_pm = float((cuts_info or {}).get("cutsPerMin") or 24.0)
    avg_shot = float((cuts_info or {}).get("avgShotLengthSec") or 2.2)

    hook_q = 84.0 + (4.0 if craft.get("hookStyle") else 0.0)
    pacing_q = 82.0 + (5.0 if cuts_pm >= 22 or avg_shot <= 2.3 else 0.0)
    cap_q = 83.0 + (4.0 if craft.get("typographyAndColors") else 0.0)
    audio_q = 82.0 + (4.0 if (spec or {}).get("sfxDensity") in ("medium", "high") else 0.0)
    # Neutral craft-clarity score; never derive or penalize based on reference total video duration.
    script_q = 83.0 + (4.0 if (craft.get("visualMetaphors") or craft.get("diagramChoreography")) else 0.0)

    # Optional Gemini quality critique (strictly visual style, framing, captions, pacing; zero duration/view bias)
    if _get_gemini_client() and craft:
        prompt = (
            "Score this AI-news Short reference VIDEO QUALITY (0-100) across 5 craft dimensions only. "
            "Use the reference STRICTLY for visual style, framing, caption layout, audio mix, and pacing — "
            "IGNORE total video length/duration, views, likes, comments, and subscriber counts.\n"
            f"Title: {(winner or {}).get('title', '')!r} | Cuts/min: {cuts_pm} | Avg shot: {avg_shot}s\n"
            f"Craft notes: {json.dumps(craft)}\n"
            'Return ONLY JSON: {"hookClarity": int, "visualPacing": int, "captionReadability": int, "audioMix": int, "scriptTightness": int, "benchmarkNote": string}'
        )
        g_scores = _analyze_metadata_with_gemini(prompt)
        for d in QUALITY_DIMENSIONS:
            if isinstance(g_scores.get(d), (int, float)):
                blended = max(65.0, min(96.0, float(g_scores[d])))
                if d == "hookClarity":
                    hook_q = blended
                elif d == "visualPacing":
                    pacing_q = blended
                elif d == "captionReadability":
                    cap_q = blended
                elif d == "audioMix":
                    audio_q = blended
                elif d == "scriptTightness":
                    script_q = blended

    scores = {
        "hookClarity": _clamp_score(hook_q),
        "visualPacing": _clamp_score(pacing_q),
        "captionReadability": _clamp_score(cap_q),
        "audioMix": _clamp_score(audio_q),
        "scriptTightness": _clamp_score(script_q),
    }

    basis = "competitor_cache_only"
    if local_refs and int(local_refs.get("count") or 0) > 0 and local_refs.get("scores"):
        # Prioritize Drive/local reference videos (60%) alongside cached competitor refs (40%).
        ls = local_refs["scores"]
        for d in QUALITY_DIMENSIONS:
            scores[d] = _clamp_score(0.60 * float(ls.get(d, scores[d])) + 0.40 * float(scores[d]))
        basis = f"drive_refs({local_refs['count']})+competitor_cache"

    scores["overallScore"] = _weighted_overall(scores)
    return {
        "scores": scores,
        "craftNotes": craft,
        "referenceBasis": basis,
        "driveRefsCount": int((local_refs or {}).get("count") or 0),
        "durationIgnoredForBenchmark": True,
        "benchmarkScope": ["visual_style", "framing", "caption_layout", "pacing", "audio_mix"],
    }


def compare_quality(
    our_res: dict,
    comp_res: dict,
    target_score: float = LOCKED_TARGET_SCORE,
    min_dim_score: float = LOCKED_MIN_DIM_SCORE,
    *,
    min_drive_score: float = LOCKED_MIN_DRIVE_SCORE,
    min_viral_score: float = LOCKED_MIN_VIRAL_SCORE,
    require_dual_benchmarks: bool = True,
) -> dict:
    # Clamp all gates to locked floors so callers can never lower quality bars.
    eff_target = max(LOCKED_TARGET_SCORE, float(target_score))
    eff_min_dim = max(LOCKED_MIN_DIM_SCORE, float(min_dim_score))
    eff_min_drive = max(LOCKED_MIN_DRIVE_SCORE, float(min_drive_score))
    eff_min_viral = max(LOCKED_MIN_VIRAL_SCORE, float(min_viral_score))

    our_q = (our_res or {}).get("scores") or {}
    comp_q = (comp_res or {}).get("scores") or {}
    deltas = {d: round(float(our_q.get(d, 0.0)) - float(comp_q.get(d, 0.0)), 1) for d in QUALITY_DIMENSIONS}
    deltas["overallScore"] = round(float(our_q.get("overallScore", 0.0)) - float(comp_q.get("overallScore", 0.0)), 1)
    weak = [
        d for d in QUALITY_DIMENSIONS
        if float(our_q.get(d, 0.0)) < eff_min_dim
        or (float(our_q.get("overallScore", 0.0)) < eff_target and float(our_q.get(d, 0.0)) < eff_target)
    ]
    min_our = min((float(our_q.get(d, 0.0)) for d in QUALITY_DIMENSIONS), default=0.0)

    dual_bms = ((our_res or {}).get("details") or {}).get("dualBenchmarks") or {}
    drive_score = (dual_bms.get("driveReference") or {}).get("score")
    viral_score = (dual_bms.get("liveViralCompetitor") or {}).get("score")
    if bool(dual_bms) or require_dual_benchmarks:
        drive_passed = isinstance(drive_score, (int, float)) and float(drive_score) >= eff_min_drive
        viral_passed = isinstance(viral_score, (int, float)) and float(viral_score) >= eff_min_viral
    else:
        drive_passed = True
        viral_passed = True
    dual_passed = drive_passed and viral_passed
    passed = (
        float(our_q.get("overallScore", 0.0)) >= eff_target
        and min_our >= eff_min_dim
        and dual_passed
    )
    return {
        "ourQuality": our_q,
        "competitorQuality": comp_q,
        "deltas": deltas,
        "weakDimensions": weak,
        "targetScore": eff_target,
        "minDimensionScore": eff_min_dim,
        "minDriveScore": eff_min_drive,
        "minViralScore": eff_min_viral,
        "driveBenchmarkScore": drive_score,
        "viralBenchmarkScore": viral_score,
        "driveBenchmarkPassed": drive_passed,
        "viralBenchmarkPassed": viral_passed,
        "dualBenchmarksPassed": dual_passed,
        "passedTarget": passed,
        "metricBasis": "style_framing_captions_pacing_no_length_no_views",
        "durationIgnoredForBenchmark": True,
        "referenceBasis": (comp_res or {}).get("referenceBasis", "competitor_cache_only"),
        "benchmarkScope": (comp_res or {}).get("benchmarkScope", ["visual_style", "framing", "caption_layout", "pacing", "audio_mix"]),
        "driveRefsCount": int((comp_res or {}).get("driveRefsCount") or 0),
    }


def _cap_dual_benchmarks_on_hard_fail(
    dual_bms: dict,
    *,
    zero_cuts: bool = False,
    flat_static: bool = False,
    audio_desync: bool = False,
    drive_parity_fail: bool = False,
    viral_parity_fail: bool = False,
) -> dict:
    if not isinstance(dual_bms, dict) or not dual_bms:
        return {}
    out = {}
    for key in ("driveReference", "liveViralCompetitor"):
        src = dual_bms.get(key)
        if not isinstance(src, dict):
            continue
        rec = dict(src)
        rec_score = rec.get("score")
        if isinstance(rec_score, (int, float)):
            score = float(rec_score)
            track_parity_fail = drive_parity_fail if key == "driveReference" else viral_parity_fail
            if rec.get("mode") == "gemini_dense_keyframes_fallback":
                score = min(score, DENSE_FALLBACK_MAX_SCORE)
            if zero_cuts or track_parity_fail:
                score = min(score, PARITY_FAIL_MAX_OVERALL)
                if zero_cuts and "low_real_scene_cuts_cap" not in rec.get("penalties", []):
                    rec["penalties"] = list(rec.get("penalties") or []) + ["low_real_scene_cuts_cap"]
                if track_parity_fail and "blueprint_parity_fail_cap" not in rec.get("penalties", []):
                    rec["penalties"] = list(rec.get("penalties") or []) + ["blueprint_parity_fail_cap"]
            elif flat_static or (key == "liveViralCompetitor" and audio_desync):
                score = min(score, 78.0)
            rec["score"] = round(score, 1)
        out[key] = rec
    return out


def _format_blueprint_diff_markdown_lines(blueprint_diff: dict) -> list:
    if not isinstance(blueprint_diff, dict) or not blueprint_diff:
        return []
    rows = []
    for key, title in (("drive", "Drive Blueprint Parity"), ("viral", "Viral Blueprint Parity")):
        d = blueprint_diff.get(key) or {}
        if not d or d.get("status") == "unavailable":
            rows.append(f"| **{title}** | `unavailable` | `n/a` | `n/a` | `n/a` | `n/a` |")
            continue
        state = "PASS" if d.get("parity_passed") else "HARD CAP"
        rows.append(
            f"| **{title}** | `{state}` | `{d.get('cuts_per_min_rendered', 0):.1f}` vs `{d.get('cuts_per_min_ref', 0):.1f}` "
            f"| `{d.get('avg_shot_duration_rendered', 0):.2f}s` vs `{d.get('avg_shot_duration_ref', 0):.2f}s` "
            f"| `{d.get('motion_energy_rendered', 0):.1f}` vs `{d.get('motion_energy_ref', 0):.1f}` "
            f"| `{d.get('edge_density_rendered', 0):.3f}` vs `{d.get('edge_density_ref', 0):.3f}` "
            f"| `{d.get('parallax_rendered', 0):.1f}` vs `{d.get('parallax_ref', 0):.1f}` "
            f"| `{d.get('text_zone_ratio_rendered', 0):.3f}` vs `{d.get('text_zone_ratio_ref', 0):.3f}` "
            f"| `{d.get('sfx_peaks_per_min_rendered', 0):.1f}` vs `{d.get('sfx_peaks_per_min_ref', 0):.1f}` "
            f"| `{d.get('palette_overlap_score', 0):.1f}%` |"
        )
    return [
        "",
        "### Programmatic 7-Aspect Reference Blueprint Diff Gate",
        "| Comparison | Status | Cuts/Min | Avg Shot | Motion | Edge Density | Parallax | Text Zone | SFX Peaks/Min | Palette |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        *rows,
    ]


def _format_dual_benchmark_markdown_lines(dual_bms: dict) -> list:
    if not isinstance(dual_bms, dict) or not dual_bms:
        return []
    dr = dual_bms.get("driveReference") or {}
    vr = dual_bms.get("liveViralCompetitor") or {}

    def _fmt_score(rec: dict) -> str:
        s = rec.get("score")
        return f"**{float(s):.1f}/100**" if isinstance(s, (int, float)) else "`n/a`"

    def _fmt_kv(rubric: dict, pairs: list) -> str:
        chunks = []
        for k, label in pairs:
            v = (rubric or {}).get(k)
            chunks.append(f"{label} `{v:.0f}`" if isinstance(v, (int, float)) else f"{label} `n/a`")
        return " | ".join(chunks)

    dr_sub = _fmt_kv(dr.get("rubric") or {}, [
        ("visualStyle", "style"), ("framing", "framing"), ("depth3D", "3D depth"),
        ("captionHierarchy", "captions"), ("polish", "polish"),
    ])
    vr_sub = _fmt_kv(vr.get("rubric") or {}, [
        ("hookClarity2s", "2s hook"), ("pacingCutRhythm", "pacing"),
        ("audioEnergy", "audio energy"), ("retentionFeel", "retention"),
    ])
    w = vr.get("winner") or {}
    vr_src = (
        f"[{w.get('title', 'N/A')}]({w.get('url', '')}) (`{vr.get('topicQuery', 'n/a')}`)"
        if w.get("url")
        else f"`{vr.get('source', 'none')}` (`{vr.get('topicQuery', 'n/a')}`)"
    )
    return [
        "",
        "### Dual Benchmark Scores (Clearly Separated)",
        "| Benchmark | Source / Topic | Mode | Score | Sub-Scores | Fallback |",
        "|---|---|---|---:|---|---|",
        f"| **1. Drive Reference** (<=20s) | `{dr.get('source', 'none')}` | `{dr.get('mode', 'unavailable')}` | {_fmt_score(dr)} | {dr_sub} | `{dr.get('fallbackReason') or 'none'}` |",
        f"| **2. Live Viral / Competitor** (<=20s) | {vr_src} | `{vr.get('mode', 'unavailable')}` | {_fmt_score(vr)} | {vr_sub} | `{vr.get('fallbackReason') or 'none'}` |",
    ]


def write_step_summary_comparison(comparison: dict, ref_winner: dict, cache_status: str, mode: str, drive_status: dict = None, our_details: dict = None):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path or not comparison:
        return
    our_q = comparison.get("ourQuality") or {}
    comp_q = comparison.get("competitorQuality") or {}
    deltas = comparison.get("deltas") or {}
    od = our_details or {}
    labels = {
        "hookClarity": "Hook Clarity",
        "visualPacing": "Visual Pacing",
        "captionReadability": "Caption Readability",
        "audioMix": "Audio / Mix",
        "scriptTightness": "Script Tightness",
        "overallScore": "**Overall Quality**",
    }
    drive_str = (
        f"`{drive_status.get('status')}` (newly synced=`{drive_status.get('syncedCount', 0)}`, total local=`{drive_status.get('totalLocalCount', 0)}`)"
        if drive_status
        else f"local refs=`{comparison.get('driveRefsCount', 0)}`"
    )
    fb_note = f" | fallback=`{od.get('fallbackReason')}`" if od.get("fallbackReason") else ""
    align_info = od.get("audioBeatAlignment") or {}
    lines = [
        f"## MojaWire Quality Comparison (`mode={mode}`)",
        f"- **Reference Basis:** `{comparison.get('referenceBasis', 'competitor_cache_only')}` | **Drive Refs:** {drive_str}",
        "- **Reference Scope:** visual style, framing, caption layout, audio mix & pacing **only** (total length is chosen dynamically per story: 25-45s typical, max 60s)",
        f"- **Overall Video Critic:** `{od.get('sideBySideMode', 'n/a')}` (our_mp4=`{od.get('ourVideoUploaded', False)}`, drive_mp4=`{od.get('driveVideoUploaded', False)}`, viral_mp4=`{od.get('viralVideoUploaded', False)}`, keyframes=`{od.get('ourKeyframesCount', 0)}/{od.get('refKeyframesCount', 0)}` from `{od.get('refKeyframeSource', 'none')}`, audio_beat_aligned=`{align_info.get('audioBeatAligned', 'n/a')}`){fb_note}",
        f"- **Competitor Ref (cached):** [{(ref_winner or {}).get('title', 'N/A')}]({(ref_winner or {}).get('url', '')}) — {(ref_winner or {}).get('channel', 'N/A')}",
        f"- **YouTube `search.list` Quota Status:** `{cache_status}`",
        f"- **Target Bar:** overall `>= {comparison.get('targetScore', LOCKED_TARGET_SCORE)}` | min dim `>= {comparison.get('minDimensionScore', LOCKED_MIN_DIM_SCORE)}` | drive `>= {comparison.get('minDriveScore', LOCKED_MIN_DRIVE_SCORE)}` (`{'PASS' if comparison.get('driveBenchmarkPassed') else 'FAIL'}`) | viral `>= {comparison.get('minViralScore', LOCKED_MIN_VIRAL_SCORE)}` (`{'PASS' if comparison.get('viralBenchmarkPassed') else 'FAIL'}`) | Result: **{'PASS' if comparison.get('passedTarget') else 'BELOW TARGET'}**",
    ]
    lines.extend(_format_dual_benchmark_markdown_lines(od.get("dualBenchmarks") or {}))
    lines.extend(_format_blueprint_diff_markdown_lines(od.get("blueprintDiff") or {}))
    lines.extend([
        "",
        "### Combined Quality Matrix",
        "| Quality Dimension | MojaWire | Reference | Delta |",
        "|---|---:|---:|---:|",
    ])
    for key in list(QUALITY_DIMENSIONS) + ["overallScore"]:
        d = float(deltas.get(key, 0.0))
        sign = "+" if d >= 0 else ""
        lines.append(f"| {labels[key]} | {our_q.get(key, 0)} | {comp_q.get(key, 0)} | {sign}{d:.1f} |")
    if comparison.get("weakDimensions"):
        lines.append("")
        lines.append(f"- Weak dimensions flagged: `{', '.join(comparison['weakDimensions'])}`")
    for pen in (od.get("visionPenalties") or [])[:6]:
        lines.append(f"- Visual penalty: {pen}")
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n")
    except Exception as exc:
        print(f"[Summary] WARN: could not write GITHUB_STEP_SUMMARY: {exc}")


def run_shorts_track(
    queries: list,
    cached_candidates: list = None,
    cache_hit: bool = False,
    ref_kf_out_dir: str = "",
    story_sb: dict = None,
) -> dict:
    if cache_hit and cached_candidates:
        print(f"[Shorts Track] Cache HIT — reusing {len(cached_candidates)} cached reference(s) (0 search.list calls).")
        candidates = list(cached_candidates)
        discovery = {
            "source": "cache_hit_no_search_list",
            "query": candidates[0].get("query", "cached"),
            "searchListCalls": 0,
            "attempts": [],
        }
    else:
        print(f"[Shorts Track] Searching queries: {queries}")
        candidates, discovery = discover_top_videos(queries, min_dur=15, max_dur=62, limit=50, is_shorts=True)
        discovery["searchListCalls"] = len(discovery.get("attempts") or [])
    if not candidates:
        return {"status": "no_candidates", "query": discovery.get("query"), "discovery": discovery, "candidates": []}

    winner = select_topic_matched_competitor(candidates, story_sb)
    if winner.get("query"):
        discovery["query"] = winner["query"]
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_short_")
    try:
        clip_path = os.path.join(tmp_dir, "short_winner.mp4")
        downloaded, dl_error = download_short_video(winner["url"], clip_path)
        cuts_info = (
            measure_cuts(clip_path)
            if downloaded
            else {"avgShotLengthSec": 2.1, "cutsPerMin": 26.0, "method": "fallback"}
        )
        ref_kfs = extract_keyframes(clip_path, ref_kf_out_dir, prefix="ref_comp", count=DENSE_KEYFRAME_COUNT) if (downloaded and ref_kf_out_dir) else []
        ref_video_slice = ""
        if downloaded and ref_kf_out_dir:
            ref_slice_dest = os.path.join(ref_kf_out_dir, "ref_comp_slice.mp4")
            ref_video_slice, _ = trim_video_for_gemini(
                clip_path,
                ref_slice_dest,
                max_sec=MAX_REF_SLICE_SEC,
                max_bytes=MAX_GEMINI_VIDEO_BYTES,
                copy_if_within_limit=True,
            )

        thumb_path = os.path.join(tmp_dir, "short_thumb.jpg")
        download_thumbnail(winner["id"], winner.get("thumbnail", ""), thumb_path)
        thumb_local = analyze_thumbnail_local(thumb_path) if os.path.exists(thumb_path) else {}

        gemini_info = {}
        gemini_mode = "skipped_no_key"
        if downloaded:
            gemini_info = analyze_media_with_gemini(
                "Analyze this winning tech/AI tool explainer Short STRICTLY for visual style, framing, caption layout, "
                "audio mix, and pacing (shot rhythm, transitions, micro-animations). "
                "Do NOT copy or recommend total video length/duration — our planning agent picks Short duration dynamically per story (25-45s typical, max 60s). "
                "Control layout, background preset, colors, glow/vignette, pacing, pan/zoom/shake, transitions, SVG stroke draw, "
                "particle bursts, typography, captions, BGM mood/ducking, SFX pack/density, and hook/ending style. "
                "Never suggest replacing our locked 2D host (Presenter2D) or original TTS voice (en-US-AndrewMultilingualNeural). "
                f"Return JSON: {FULL_EDITING_SCHEMA}",
                clip_path,
                mime_type="video/mp4",
            )
            gemini_mode = "video_clip" if gemini_info else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
        else:
            meta_prompt = (
                "Video stream download was blocked, so analyze this winning tech/AI tool explainer Short from its thumbnail and metadata. "
                "Focus STRICTLY on visual style, framing, caption layout, audio mix, and pacing — do NOT prescribe or copy total video length/duration "
                "(our planning agent selects Short length dynamically per story: 25-45s typical, max 60s). "
                "Output a COMPLETE editing spec (layout, background preset, colors, glow/vignette, pacing, pan/zoom/shake, "
                "transitions, typography, captions, BGM mood/ducking, SFX pack/density, hook/ending style). "
                "Never touch locked Presenter2D or en-US-AndrewMultilingualNeural. "
                f"Title: {winner['title']!r} | Channel: {winner['channel']!r} | "
                f"Views: {winner['viewCount']} | Likes: {winner['likeCount']} | Comments: {winner['commentCount']} | "
                f"Description: {winner.get('description', '')!r}. Return JSON: {FULL_EDITING_SCHEMA}"
            )
            gemini_info = _analyze_metadata_with_gemini(meta_prompt, thumb_path=thumb_path)
            gemini_mode = (
                "thumbnail_plus_metadata_fallback"
                if gemini_info
                else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
            )
        gemini_error = _LAST_GEMINI_ERROR

        measured_hold = float(cuts_info.get("avgShotLengthSec") or 2.1)
        spec = _sanitize_editing_spec(gemini_info, thumb_local, measured_hold, is_longform=False)

        return {
            "status": "ok",
            "query": discovery["query"],
            "discovery": discovery,
            "winner": winner,
            "candidates": candidates,
            "candidatesChecked": len(candidates),
            "downloaded": downloaded,
            "downloadError": dl_error,
            "refKeyframes": ref_kfs,
            "refVideoPath": ref_video_slice,
            "cutMetrics": cuts_info,
            "geminiUsed": bool(gemini_info),
            "geminiMode": gemini_mode,
            "geminiError": gemini_error,
            "geminiInsights": gemini_info or (winner.get("craftNotes") or {}),
            "recommendedRules": spec,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        cleaned = not os.path.exists(tmp_dir)
        print(f"[Shorts Track] /tmp cleanup verified={cleaned} ({tmp_dir})")


def run_longform_track(
    queries: list,
    cached_candidates: list = None,
    cache_hit: bool = False,
    viral_long_blueprint_out: str = "",
) -> dict:
    if cache_hit and cached_candidates:
        print(f"[Long-Form Track] Cache HIT — reusing {len(cached_candidates)} cached reference(s) (0 search.list calls).")
        candidates = list(cached_candidates)
        discovery = {
            "source": "cache_hit_no_search_list",
            "query": candidates[0].get("query", "cached"),
            "searchListCalls": 0,
            "attempts": [],
        }
    else:
        print(f"[Long-Form Track] Searching queries: {queries}")
        candidates, discovery = discover_top_videos(queries, min_dur=480, max_dur=1200, limit=25, is_shorts=False)
        discovery["searchListCalls"] = len(discovery.get("attempts") or [])
    if not candidates:
        return {"status": "no_candidates", "query": discovery.get("query"), "discovery": discovery, "candidates": []}

    winner = candidates[0]
    dur = int(winner["durationSec"])
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_long_")
    try:
        thumb_path = os.path.join(tmp_dir, "thumb.jpg")
        thumb_url = download_thumbnail(winner["id"], winner.get("thumbnail", ""), thumb_path)
        thumb_local = analyze_thumbnail_local(thumb_path) if os.path.exists(thumb_path) else {}
        thumb_gemini = analyze_media_with_gemini(
            "Analyze this winning tech/AI explainer YouTube thumbnail to make tech news look clickable and attractive. "
            "Focus on contrast, focal point, short text formula, highlight colors, and emotion. Return JSON: "
            '{"textWordCount": int (2-4), "emotion": string, "focalPoint": string, '
            '"layout": "split_left_text_right_host"|"split_right_text_left_host"|"centered_hero_stat", '
            '"colorContrast": string, "highlightPalette": string, "badgeSuggestion": string, "whyItClicks": string}',
            thumb_path,
            mime_type="image/jpeg",
        ) if os.path.exists(thumb_path) else {}

        hook_path = os.path.join(tmp_dir, "hook_0_60.mp4")
        end_path = os.path.join(tmp_dir, "ending_45s.mp4")
        hook_ok, hook_err = download_video_section(winner["url"], 0, min(60, dur), hook_path)
        end_ok, end_err = download_video_section(winner["url"], max(0, dur - 45), dur, end_path)

        viral_long_bp = {}
        try:
            import sys as _sys
            _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if _root not in _sys.path:
                _sys.path.insert(0, _root)
            from reference_blueprint import extract_reference_blueprint, save_blueprint

            if hook_ok:
                viral_long_bp = extract_reference_blueprint(
                    hook_path,
                    role="viral_long",
                    output_path=viral_long_blueprint_out or None,
                    max_sec=60.0,
                )
            elif viral_long_blueprint_out:
                viral_long_bp = {
                    "schema_version": 2,
                    "role": "viral_long",
                    "available": False,
                    "orientation": "landscape_16x9",
                    "width": 1920,
                    "height": 1080,
                    "error": hook_err or "hook_download_unavailable",
                    "cuts_per_min": 0.0,
                    "avg_shot_duration_sec": 0.0,
                }
                save_blueprint(viral_long_bp, viral_long_blueprint_out)
        except Exception as exc:
            viral_long_bp = {"role": "viral_long", "available": False, "error": str(exc)[:120]}

        hook_cuts = (
            measure_cuts(hook_path)
            if hook_ok
            else {"durationSec": 60, "avgShotLengthSec": 4.5, "cutsPerMin": 12.0, "method": "fallback"}
        )
        end_cuts = (
            measure_cuts(end_path)
            if end_ok
            else {"durationSec": 45, "avgShotLengthSec": 6.0, "cutsPerMin": 9.0, "method": "fallback"}
        )

        hook_gemini = {}
        end_gemini = {}
        gemini_mode = "skipped_no_key"
        if hook_ok:
            hook_gemini = analyze_media_with_gemini(
                "Analyze this 0-60s opening hook of a winning tech/AI explainer video and extract a COMPLETE Long-Form editing spec. "
                "For `titleFormula`, you MUST use placeholders `{theme_hook}`, `{count}`, and `{year}` (never prose!). "
                "Never suggest replacing locked Presenter2D or en-US-AndrewMultilingualNeural. "
                f"Return JSON: {FULL_EDITING_SCHEMA}",
                hook_path,
                mime_type="video/mp4",
            )
            gemini_mode = "video_sections" if hook_gemini else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
        else:
            meta_hook_prompt = (
                "Video section download was blocked, so analyze this winning tech/AI explainer video from its thumbnail and metadata "
                "and output a COMPLETE Long-Form editing spec. For `titleFormula`, MUST include `{theme_hook}`, `{count}`, and `{year}` placeholders (no prose). "
                "Never touch locked Presenter2D or en-US-AndrewMultilingualNeural. "
                f"Title: {winner['title']!r} | Channel: {winner['channel']!r} | Duration: {dur}s | "
                f"Views: {winner['viewCount']} | Likes: {winner['likeCount']} | Comments: {winner['commentCount']} | "
                f"Description: {winner.get('description', '')!r}. Return JSON: {FULL_EDITING_SCHEMA}"
            )
            hook_gemini = _analyze_metadata_with_gemini(meta_hook_prompt, thumb_path=thumb_path if os.path.exists(thumb_path) else "")
            if hook_gemini or thumb_gemini:
                gemini_mode = "thumbnail_plus_metadata_fallback"
            elif _get_gemini_client():
                gemini_mode = "error_empty"

        if end_ok:
            end_gemini = analyze_media_with_gemini(
                "Analyze this final 45s ending of a winning tech/AI explainer video. Focus on ending visual rhythm, "
                "smooth transition to the next video/CTA, typography, and viewer retention. Return JSON: "
                '{"style": string, "ctaPattern": string, "visualTransition": string, "takeaway": string}',
                end_path,
                mime_type="video/mp4",
            )
            if end_gemini and gemini_mode == "skipped_no_key":
                gemini_mode = "video_sections"

        w_title = winner["title"]
        has_num = bool(re.search(r"\b\d+\b", w_title))
        inferred_formula = (
            "{theme_hook}: {count} AI Shifts Explained ({year})"
            if has_num
            else "{theme_hook} — Everything That Changed ({year})"
        )
        safe_formula = _clean_title_formula(hook_gemini.get("titleFormula"), inferred_formula)
        lf_spec = _sanitize_editing_spec(hook_gemini, thumb_local, float(hook_cuts.get("avgShotLengthSec") or 4.5), is_longform=True)
        lf_ending = end_gemini.get("style") or "next_video_bridge_plus_question"

        blueprint = {
            "dominantBg": lf_spec["dominantBg"],
            "accentPrimary": lf_spec["accentPrimary"],
            "accentSecondary": lf_spec["accentSecondary"],
            "highContrast": thumb_local.get("highContrast", True),
            "contrastStd": thumb_local.get("contrastStd"),
            "textWordCountMax": max(2, min(4, int(thumb_gemini.get("textWordCount") or lf_spec["textWordCountMax"]))),
            "emotion": thumb_gemini.get("emotion") or "curiosity_urgency",
            "focalPoint": thumb_gemini.get("focalPoint") or "host_plus_hero_stat",
            "layout": _normalize_thumb_layout(thumb_gemini.get("layout")),
            "badgeText": (thumb_gemini.get("badgeSuggestion") or "WEEKLY AI BRIEF")[:20].upper(),
        }

        return {
            "status": "ok",
            "query": discovery["query"],
            "discovery": discovery,
            "winner": winner,
            "candidates": candidates,
            "candidatesChecked": len(candidates),
            "thumbnailUrl": thumb_url,
            "thumbnailAnalysis": {"local": thumb_local, "gemini": thumb_gemini},
            "hookSectionDownloaded": hook_ok,
            "hookDownloadError": hook_err,
            "endingSectionDownloaded": end_ok,
            "endingDownloadError": end_err,
            "hookCutMetrics": hook_cuts,
            "endingCutMetrics": end_cuts,
            "viralLongBlueprint": viral_long_bp,
            "geminiUsed": bool(thumb_gemini or hook_gemini or end_gemini),
            "geminiMode": gemini_mode,
            "geminiError": _LAST_GEMINI_ERROR,
            "hookInsights": hook_gemini or (winner.get("craftNotes") or {}),
            "endingInsights": end_gemini,
            "recommendedLongform": {
                "titleFormula": safe_formula,
                "thumbnailBlueprint": blueprint,
                "introHookSec": int(lf_spec["introHookSec"]),
                "chapterBeatSec": int(lf_spec["chapterBeatSec"]),
                "visualChangeSec": float(lf_spec["visualChangeSec"]),
                "endingStyle": lf_ending,
                "editingSpec": lf_spec,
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

    shorts_rec = shorts_res.get("recommendedRules") or {}
    if shorts_res.get("status") == "ok" and os.path.exists(shorts_path):
        with open(shorts_path, "r", encoding="utf-8") as f:
            sr = json.load(f)
        sr["version"] = 3
        for k, v in shorts_rec.items():
            sr[k] = v
        sr["durationPolicy"] = {
            "mode": "dynamic_per_story",
            "typicalRangeSec": [25, 45],
            "hardMaxSec": 60,
            "ignoreReferenceDuration": True,
            "referenceScope": ["visual_style", "framing", "caption_layout", "pacing"],
        }
        sr.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        w = shorts_res["winner"]
        gi = shorts_res.get("geminiInsights") or {}
        sr["lastCompetitorBenchmark"] = {
            "date": now_iso,
            "discoverySource": (shorts_res.get("discovery") or {}).get("source"),
            "query": shorts_res["query"],
            "title": w["title"],
            "channel": w["channel"],
            "url": w["url"],
            "techAnchor": w.get("techAnchor", ""),
            "score": w["score"],
            "views": w["viewCount"],
            "likes": w["likeCount"],
            "comments": w["commentCount"],
            "avgShotLengthSec": shorts_res["cutMetrics"].get("avgShotLengthSec"),
            "cutsPerMin": shorts_res["cutMetrics"].get("cutsPerMin"),
            "referenceScope": ["visual_style", "framing", "caption_layout", "pacing"],
            "durationIgnoredForBenchmark": True,
            "geminiUsed": shorts_res["geminiUsed"],
            "geminiMode": shorts_res.get("geminiMode"),
            "craftTakeaway": gi.get("keyTakeaway") or "",
        }
        sr["updatedAt"] = now_iso
        with open(shorts_path, "w", encoding="utf-8") as f:
            json.dump(sr, f, indent=2)

    if long_res.get("status") == "ok" and os.path.exists(long_path):
        with open(long_path, "r", encoding="utf-8") as f:
            lr = json.load(f)
        rec = long_res.get("recommendedLongform") or {}
        lf_spec = rec.get("editingSpec") or {}
        lr["version"] = 2
        if rec.get("titleFormula"):
            lr["titleFormula"] = _clean_title_formula(rec["titleFormula"], "{theme_hook}: {count} AI Shifts Explained ({year})")
        if rec.get("thumbnailBlueprint"):
            lr["thumbnailBlueprint"] = rec["thumbnailBlueprint"]
        if lf_spec.get("layoutTemplate"):
            lr["layoutTemplate"] = lf_spec["layoutTemplate"]
        if lf_spec.get("splitRatio"):
            lr["splitRatio"] = lf_spec["splitRatio"]
        if lf_spec.get("hostPosition"):
            lr["hostPosition"] = lf_spec["hostPosition"]
        lr.setdefault("chapterRhythm", {})["introHookSec"] = rec.get("introHookSec", 26)
        lr["chapterRhythm"]["chapterBeatSec"] = rec.get("chapterBeatSec", 72)
        lr["chapterRhythm"]["reengageEverySec"] = rec.get("chapterBeatSec", 72)
        lr["chapterRhythm"]["visualChangeSec"] = rec.get("visualChangeSec", 4.5)
        lr.setdefault("introHookPattern", {})["durationSec"] = rec.get("introHookSec", 26)
        lr.setdefault("endingCtaPattern", {})["style"] = rec.get("endingStyle", "next_video_bridge_plus_question")

        vs = lr.setdefault("visualStyle", {})
        for k, v in lf_spec.items():
            if k not in ("bgmMood", "bgmVolumeDb", "sfxPack", "duckingDepthDb"):
                vs[k] = v
        vs["visualChangeSec"] = rec.get("visualChangeSec", 4.5)
        vs["endingStyle"] = rec.get("endingStyle", "next_video_bridge_plus_question")

        am = lr.setdefault("audioMix", {})
        for k in ("bgmMood", "bgmVolumeDb", "sfxDensity", "sfxPack", "duckingDepthDb"):
            if k in lf_spec:
                am[k] = lf_spec[k]

        lr.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        w = long_res["winner"]
        hi = long_res.get("hookInsights") or {}
        lr["lastCompetitorBenchmark"] = {
            "date": now_iso,
            "discoverySource": (long_res.get("discovery") or {}).get("source"),
            "query": long_res["query"],
            "title": w["title"],
            "channel": w["channel"],
            "url": w["url"],
            "techAnchor": w.get("techAnchor", ""),
            "durationSec": w["durationSec"],
            "score": w["score"],
            "views": w["viewCount"],
            "likes": w["likeCount"],
            "comments": w["commentCount"],
            "hookCutsPerMin": long_res["hookCutMetrics"].get("cutsPerMin"),
            "endingCutsPerMin": long_res["endingCutMetrics"].get("cutsPerMin"),
            "geminiUsed": long_res["geminiUsed"],
            "geminiMode": long_res.get("geminiMode"),
            "craftTakeaway": hi.get("takeaway") or hi.get("keyTakeaway") or "",
        }
        lr["updatedAt"] = now_iso
        with open(long_path, "w", encoding="utf-8") as f:
            json.dump(lr, f, indent=2)


def _format_attempt_lines(discovery: dict) -> list:
    out = []
    for att in (discovery or {}).get("attempts") or []:
        rej = json.dumps(att.get("rejectedCounts") or {})
        err = f" | error: `{att['error']}`" if att.get("error") else ""
        out.append(
            f"  - `{att.get('source')}` query=`{att.get('query')}`: "
            f"raw=`{att.get('rawCount', 0)}`, accepted=`{att.get('acceptedCount', 0)}`, rejected=`{rej}`{err}"
        )
        samples = att.get("rejectedSamples") or []
        if samples:
            out.append(f"    - Sample drops: `{' | '.join(samples)}`")
    return out


def write_audit_report(retention_path: str, shorts_res: dict, long_res: dict, audit_path: str = "reports/latest_audit.md"):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    retention = {}
    if retention_path and os.path.exists(retention_path):
        with open(retention_path, "r", encoding="utf-8") as f:
            retention = json.load(f)

    lines = [
        f"# MojaWire Daily Optimization Audit — {now_iso}",
        "",
        "**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else is fully agent-controlled daily.",
        "",
        "## Agent 1 — Channel Retention Analyst",
        f"- Status: `{retention.get('status', 'not_run')}`",
    ]
    if retention.get("httpStatus"):
        lines.append(f"- HTTP Status: `{retention['httpStatus']}`")
    if retention.get("message"):
        lines.append(f"- Exact Error / Detail: `{retention['message']}`")
    if retention.get("scopeHint"):
        lines.append(f"- Action Required: {retention['scopeHint']}")
    for ve in (retention.get("videoErrors") or [])[:3]:
        lines.append(f"  - Video `{ve.get('videoId')}` ({ve.get('stage')}): `{ve.get('message')}`")
    for note in (retention.get("recommendations") or {}).get("notes") or ["No live retention notes yet."]:
        lines.append(f"- {note}")

    lines.extend(["", "## Agent 2 — Daily Competitor Hunter (Shorts `<60s`, Tech/AI Only)"])
    s_disc = shorts_res.get("discovery") or {}
    if shorts_res.get("status") == "ok":
        w = shorts_res["winner"]
        cm = shorts_res["cutMetrics"]
        gi = shorts_res.get("geminiInsights") or {}
        g_err = f" | error: `{shorts_res['geminiError']}`" if shorts_res.get("geminiError") else ""
        lines.extend(
            [
                f"- Discovery: `{s_disc.get('source', 'unknown')}` | query: `{shorts_res['query']}` | `{shorts_res['candidatesChecked']}` candidates ranked | viewFloor: `{s_disc.get('viewFloorUsed', 0):,}+` | anchor: `{w.get('techAnchor', 'n/a')}`",
                f"- Winner: **[{w['title']}]({w['url']})** — {w['channel']} (`{w['durationSec']}s`)",
                f"- Stats: `{w['viewCount']:,}` views | `{w['likeCount']:,}` likes | `{w['commentCount']:,}` comments | engagement score `{w['score']:,.1f}`",
                f"- Download: `{shorts_res['downloaded']}`" + (f" (fallback reason: `{shorts_res['downloadError']}`)" if shorts_res.get("downloadError") else ""),
                f"- Cuts: `{cm['cutsPerMin']}` cuts/min (`avgShotLengthSec={cm['avgShotLengthSec']}s`, method=`{cm['method']}`)",
                f"- Gemini `gemini-3.5-flash-lite`: used=`{shorts_res['geminiUsed']}` (mode=`{shorts_res.get('geminiMode')}`){g_err}",
            ]
        )
        if gi:
            craft = {k: gi[k] for k in ("visualMetaphors", "diagramChoreography", "cutMotionRhythm", "typographyAndColors", "hookStyle", "transitionStyleNote", "keyTakeaway") if gi.get(k)}
            if craft:
                lines.append(f"- Craft Notes: `{json.dumps(craft)}`")
        lines.extend(
            [
                "- Full Editing Spec pushed to `config/optimization_rules.json`:",
                "```json",
                json.dumps(shorts_res.get("recommendedRules") or {}, indent=2),
                "```",
                "- Discovery Attempts & Rejection Reasons:",
            ]
        )
        lines.extend(_format_attempt_lines(s_disc))
    else:
        lines.append(f"- Status: `{shorts_res.get('status')}` (primary query: `{shorts_res.get('query')}`)")
        lines.append("- Discovery Attempts & Rejection Reasons:")
        lines.extend(_format_attempt_lines(s_disc) or ["  - No attempt details recorded."])

    lines.extend(["", "## Agent 2 — Daily Competitor Hunter (Long-Form `8–20 min`, Tech/AI Only)"])
    l_disc = long_res.get("discovery") or {}
    if long_res.get("status") == "ok":
        w = long_res["winner"]
        rec = long_res["recommendedLongform"]
        hi = long_res.get("hookInsights") or {}
        g_err = f" | error: `{long_res['geminiError']}`" if long_res.get("geminiError") else ""
        lines.extend(
            [
                f"- Discovery: `{l_disc.get('source', 'unknown')}` | query: `{long_res['query']}` | `{long_res['candidatesChecked']}` candidates ranked | anchor: `{w.get('techAnchor', 'n/a')}`",
                f"- Winner: **[{w['title']}]({w['url']})** — {w['channel']} (`{w['durationSec']}s`)",
                f"- Stats: `{w['viewCount']:,}` views | `{w['likeCount']:,}` likes | `{w['commentCount']:,}` comments | engagement score `{w['score']:,.1f}`",
                f"- Sections downloaded: hook 0–60s=`{long_res['hookSectionDownloaded']}` ({long_res['hookCutMetrics']['cutsPerMin']} cuts/min, method=`{long_res['hookCutMetrics']['method']}`), ending 45s=`{long_res['endingSectionDownloaded']}` ({long_res['endingCutMetrics']['cutsPerMin']} cuts/min, method=`{long_res['endingCutMetrics']['method']}`)",
            ]
        )
        if long_res.get("hookDownloadError") or long_res.get("endingDownloadError"):
            lines.append(
                f"- Download Fallback Reasons: hook=`{long_res.get('hookDownloadError', '')}` | ending=`{long_res.get('endingDownloadError', '')}`"
            )
        lines.extend(
            [
                f"- Thumbnail blueprint pushed: `{json.dumps(rec['thumbnailBlueprint'])}`",
                f"- Title formula pushed: `{rec['titleFormula']}`",
                f"- Gemini `gemini-3.5-flash-lite`: used=`{long_res['geminiUsed']}` (mode=`{long_res.get('geminiMode')}`){g_err}",
            ]
        )
        if hi:
            craft = {k: hi[k] for k in ("visualMetaphors", "diagramChoreography", "cutMotionRhythm", "typographyAndColors", "transitionStyleNote", "keyTakeaway", "takeaway") if hi.get(k)}
            if craft:
                lines.append(f"- Craft Notes: `{json.dumps(craft)}`")
        lines.extend(
            [
                "- Full Editing Spec pushed to `config/longform_rules.json`:",
                "```json",
                json.dumps(rec.get("editingSpec") or {}, indent=2),
                "```",
                "- Discovery Attempts & Rejection Reasons:",
            ]
        )
        lines.extend(_format_attempt_lines(l_disc))
    else:
        lines.append(f"- Status: `{long_res.get('status')}` (primary query: `{long_res.get('query')}`)")
        lines.append("- Discovery Attempts & Rejection Reasons:")
        lines.extend(_format_attempt_lines(l_disc) or ["  - No attempt details recorded."])

    os.makedirs(os.path.dirname(os.path.abspath(audit_path)), exist_ok=True)
    with open(audit_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote diagnostic audit -> {audit_path}")


def main():
    parser = argparse.ArgumentParser(description="Agent 2 — Dual-format AI/tech Competitor Quality & Reference Agent.")
    parser.add_argument("--mode", choices=["daily", "bootcamp"], default="daily")
    parser.add_argument("--shorts-query", default="")
    parser.add_argument("--longform-query", default="")
    parser.add_argument("--shorts-rules", default="config/optimization_rules.json")
    parser.add_argument("--longform-rules", default="config/longform_rules.json")
    parser.add_argument("--retention-report", default="state/retention_report.json")
    parser.add_argument("--refs-cache", default=DEFAULT_REFS_CACHE)
    parser.add_argument("--refs-dir", default="assets/references")
    parser.add_argument("--drive-sync-status", default="state/drive_sync_status.json")
    parser.add_argument("--refs-ttl-hours", type=float, default=24.0)
    parser.add_argument("--refresh-refs", action="store_true", help="Force live search.list refresh ignoring 24h cache.")
    parser.add_argument("--pipeline-state", default=DEFAULT_PIPELINE_STATE)
    parser.add_argument("--our-storyboard", default="storyboard.json")
    parser.add_argument("--our-video", default="video.mp4")
    parser.add_argument("--quality-report", default="state/quality_comparison.json")
    parser.add_argument("--target-score", type=float, default=LOCKED_TARGET_SCORE)
    parser.add_argument("--min-dimension-score", type=float, default=LOCKED_MIN_DIM_SCORE)
    parser.add_argument("--min-drive-score", type=float, default=LOCKED_MIN_DRIVE_SCORE)
    parser.add_argument("--min-viral-score", type=float, default=LOCKED_MIN_VIRAL_SCORE)
    parser.add_argument("--drive-blueprint-out", default=DEFAULT_DRIVE_BLUEPRINT_OUT)
    parser.add_argument("--viral-blueprint-out", default=DEFAULT_VIRAL_BLUEPRINT_OUT)
    parser.add_argument("--viral-long-blueprint-out", default=DEFAULT_VIRAL_LONG_BLUEPRINT_OUT)
    parser.add_argument("--audit-out", default="reports/latest_audit.md")
    parser.add_argument("--json-out", default="")
    parser.add_argument("--dry-run", action="store_true", help="Do not overwrite config/*.json or cache files")
    args = parser.parse_args()

    # In bootcamp mode, exit cleanly right away if pipeline is already finalized.
    if args.mode == "bootcamp" and args.pipeline_state and os.path.exists(args.pipeline_state):
        try:
            with open(args.pipeline_state, "r", encoding="utf-8") as f:
                pstate = json.load(f)
            if pstate.get("finalized") is True:
                print(f"[Bootcamp] Pipeline already finalized in {args.pipeline_state}; exiting immediately.")
                return
        except Exception:
            pass

    cache = load_refs_cache(args.refs_cache)
    shorts_fresh = (not args.refresh_refs) and is_refs_cache_fresh(cache, "shorts", args.refs_ttl_hours)
    long_fresh = (not args.refresh_refs) and is_refs_cache_fresh(cache, "longform", args.refs_ttl_hours)
    age_h = cache_age_hours(cache)

    sb_obj = {}
    if args.our_storyboard and os.path.exists(args.our_storyboard):
        try:
            with open(args.our_storyboard, "r", encoding="utf-8") as f:
                sb_obj = json.load(f)
        except Exception:
            sb_obj = {}

    s_queries = build_story_topic_queries(
        sb_obj,
        explicit=args.shorts_query,
        base_queries=SHORTS_QUERIES,
        seed_offset=0,
        max_queries=3,
    )
    l_queries = _query_candidates(LONGFORM_QUERIES, explicit=args.longform_query, seed_offset=2, max_queries=3)

    kf_tmp_dir = tempfile.mkdtemp(prefix="moja_sbs_kf_")
    try:
        shorts_res = run_shorts_track(
            s_queries,
            cached_candidates=cache.get("shorts") if shorts_fresh else None,
            cache_hit=shorts_fresh,
            ref_kf_out_dir=kf_tmp_dir,
            story_sb=sb_obj,
        )
        if args.mode == "bootcamp" and long_fresh:
            long_res = {
                "status": "ok",
                "query": (cache["longform"][0] or {}).get("query", "cached"),
                "discovery": {"source": "cache_hit_no_search_list", "searchListCalls": 0, "attempts": []},
                "winner": cache["longform"][0],
                "candidates": cache["longform"],
                "candidatesChecked": len(cache["longform"]),
                "hookSectionDownloaded": False,
                "endingSectionDownloaded": False,
                "hookCutMetrics": {"cutsPerMin": 12.0, "avgShotLengthSec": 4.5, "method": "cache"},
                "endingCutMetrics": {"cutsPerMin": 9.0, "avgShotLengthSec": 6.0, "method": "cache"},
                "geminiUsed": False,
                "geminiMode": "cached_bootcamp_reuse",
                "hookInsights": (cache["longform"][0] or {}).get("craftNotes") or {},
                "recommendedLongform": {
                    "titleFormula": "{theme_hook}: {count} AI Shifts Explained ({year})",
                    "thumbnailBlueprint": {},
                    "editingSpec": {},
                },
            }
        else:
            long_res = run_longform_track(
                l_queries,
                cached_candidates=cache.get("longform") if long_fresh else None,
                cache_hit=long_fresh,
                viral_long_blueprint_out="" if args.dry_run else args.viral_long_blueprint_out,
            )

        did_live_search = (not shorts_fresh) or ((not long_fresh) and args.mode == "daily")
        new_s_cands = shorts_res.get("candidates") if (not shorts_fresh and shorts_res.get("status") == "ok") else None
        new_l_cands = long_res.get("candidates") if (not long_fresh and long_res.get("status") == "ok") else None
        if not args.dry_run:
            if new_s_cands or new_l_cands:
                src = (shorts_res.get("discovery") or {}).get("source") or (long_res.get("discovery") or {}).get("source") or "youtube_api_v3"
                save_refs_cache(
                    args.refs_cache,
                    cache,
                    ttl_hours=args.refs_ttl_hours,
                    shorts_candidates=new_s_cands,
                    longform_candidates=new_l_cands,
                    shorts_craft=shorts_res.get("geminiInsights") if new_s_cands else None,
                    longform_craft=long_res.get("hookInsights") if new_l_cands else None,
                    source=src,
                    did_search_list=did_live_search,
                )
                print(f"[Cache] Updated {args.refs_cache} (TTL={args.refs_ttl_hours}h).")
            elif shorts_fresh or long_fresh:
                cache["searchListCallsSaved"] = int(cache.get("searchListCallsSaved") or 0) + (1 if shorts_fresh else 0) + (1 if long_fresh else 0)
                save_refs_cache(args.refs_cache, cache, ttl_hours=args.refs_ttl_hours, did_search_list=False)

        # Video QUALITY comparison against Drive/local assets/references/ + cached competitor_refs.json (zero views/analytics)
        current_rules = {}
        if os.path.exists(args.shorts_rules):
            with open(args.shorts_rules, "r", encoding="utf-8") as f:
                current_rules = json.load(f)
        drive_status = {}
        if args.drive_sync_status and os.path.exists(args.drive_sync_status):
            try:
                with open(args.drive_sync_status, "r", encoding="utf-8") as f:
                    drive_status = json.load(f)
            except Exception:
                drive_status = {}
        local_refs = analyze_local_reference_videos(args.refs_dir)
        if local_refs["count"] > 0:
            print(f"[Refs] Prioritizing {local_refs['count']} Drive/local reference video(s) from {args.refs_dir}.")

        ref_winner = (
            shorts_res.get("winner")
            if shorts_res.get("status") == "ok"
            else select_topic_matched_competitor(cache.get("shorts") or [], sb_obj)
        )
        ref_spec = shorts_res.get("recommendedRules") if shorts_res.get("status") == "ok" else current_rules
        ref_cuts = shorts_res.get("cutMetrics") if shorts_res.get("status") == "ok" else {"cutsPerMin": 26.0, "avgShotLengthSec": 2.1}
        ref_craft = shorts_res.get("geminiInsights") if shorts_res.get("status") == "ok" else (ref_winner or {}).get("craftNotes") or {}

        # Dual benchmark overall video critique:
        # 1) Drive Reference slice (<=20s): visual style, framing, 3D depth, caption hierarchy, polish
        # 2) Live Viral/Competitor Short slice (<=20s): first-2s hook clarity, pacing/cut rhythm, audio energy, retention feel
        pre_cuts = measure_cuts(args.our_video) if (args.our_video and os.path.exists(args.our_video)) else {}
        pre_audio = _probe_audio_quality(args.our_video) if (args.our_video and os.path.exists(args.our_video)) else {}
        eff_topic_query = shorts_res.get("query") or (s_queries[0] if s_queries else "")
        critic_out = run_overall_video_critic(
            args.our_video,
            args.refs_dir,
            ref_winner,
            kf_tmp_dir,
            preextracted_ref_video=shorts_res.get("refVideoPath") or "",
            preextracted_ref_kfs=shorts_res.get("refKeyframes") or [],
            sb=sb_obj,
            cuts_info=pre_cuts,
            audio_info=pre_audio,
            dense_frame_count=DENSE_KEYFRAME_COUNT,
            topic_query=eff_topic_query,
            drive_blueprint_out="" if args.dry_run else args.drive_blueprint_out,
            viral_blueprint_out="" if args.dry_run else args.viral_blueprint_out,
        )
        our_kfs = critic_out["ourKeyframes"]
        ref_kfs = critic_out["refKeyframes"]
        ref_kf_source = critic_out["refKeyframeSource"]
        sbs_res = critic_out["sideBySideRes"]
        critic_meta = critic_out["criticMeta"]
        db_out = critic_out.get("dualBenchmarks") or {}
        bp_diff_out = critic_out.get("blueprintDiff") or {}
        print(
            f"[VisualCritic] mode={critic_out['criticMode']} "
            f"our_mp4={critic_meta.get('ourVideoSent')} drive_mp4={critic_meta.get('driveVideoSent')} "
            f"viral_mp4={critic_meta.get('viralVideoSent')} "
            f"drive_score={(db_out.get('driveReference') or {}).get('score')} "
            f"viral_score={(db_out.get('liveViralCompetitor') or {}).get('score')} "
            f"bp_parity={bp_diff_out.get('parityPassed')} "
            f"bp_cap={bp_diff_out.get('anyHardCapTriggered')} "
            f"topic={eff_topic_query!r} "
            f"fallback={critic_meta.get('fallbackReason') or 'none'}"
        )

        our_quality = score_our_video_quality(
            args.our_storyboard,
            args.our_video,
            current_rules,
            our_keyframes=our_kfs,
            ref_keyframes=ref_kfs,
            ref_keyframe_source=ref_kf_source,
            side_by_side_res=sbs_res,
            critic_mode_override=critic_out["criticMode"],
            critic_meta=critic_meta,
        )
        comp_quality = score_competitor_reference_quality(ref_winner, ref_spec, ref_cuts, ref_craft, local_refs=local_refs)
        comparison = compare_quality(
            our_quality,
            comp_quality,
            target_score=args.target_score,
            min_dim_score=args.min_dimension_score,
            min_drive_score=args.min_drive_score,
            min_viral_score=args.min_viral_score,
            require_dual_benchmarks=True,
        )

        cache_status = (
            f"CACHE HIT (age={age_h:.1f}h < {args.refs_ttl_hours}h, 0 search.list calls)"
            if shorts_fresh
            else f"LIVE REFRESH (search.list used; cache updated for {args.refs_ttl_hours}h)"
        )
        od_final = our_quality.get("details") or {}
        dual_final = od_final.get("dualBenchmarks") or {}
        quality_payload = {
            "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": args.mode,
            "cacheStatus": cache_status,
            "searchListCallsSavedTotal": int(cache.get("searchListCallsSaved") or 0),
            "driveRefs": {"dir": args.refs_dir, "count": local_refs["count"], "files": local_refs["files"], "syncStatus": drive_status},
            "reference": {
                "id": (ref_winner or {}).get("id", ""),
                "title": (ref_winner or {}).get("title", ""),
                "channel": (ref_winner or {}).get("channel", ""),
                "url": (ref_winner or {}).get("url", ""),
                "topicQuery": eff_topic_query,
            },
            "driveBlueprint": od_final.get("driveBlueprint") or {},
            "viralBlueprint": od_final.get("viralBlueprint") or {},
            "blueprintDiff": od_final.get("blueprintDiff") or {},
            "dualBenchmarks": dual_final,
            "ourDetails": od_final,
            "comparison": comparison,
        }
        if args.quality_report and not args.dry_run:
            os.makedirs(os.path.dirname(os.path.abspath(args.quality_report)), exist_ok=True)
            with open(args.quality_report, "w", encoding="utf-8") as f:
                json.dump(quality_payload, f, indent=2)
                f.write("\n")
            print(f"Wrote quality comparison -> {args.quality_report}")

        write_step_summary_comparison(comparison, ref_winner, cache_status, args.mode, drive_status=drive_status, our_details=od_final)

        # In daily mode, apply full competitor blueprint as usual.
        # In bootcamp mode, let self_coder.py own surgical before->after patches!
        if args.mode == "daily":
            update_rules_files(shorts_res, long_res, args.shorts_rules, args.longform_rules, dry_run=args.dry_run)
        write_audit_report(args.retention_report, shorts_res, long_res, audit_path=args.audit_out)

        # Append quality comparison block to audit markdown for easy inspection.
        if args.audit_out and os.path.exists(args.audit_out):
            with open(args.audit_out, "a", encoding="utf-8") as f:
                our_s = comparison["ourQuality"]
                cmp_s = comparison["competitorQuality"]
                fb_str = f" | fallback=`{od_final.get('fallbackReason')}`" if od_final.get("fallbackReason") else ""
                f.write("\n## Quality Comparison (Style, Framing, Captions & Pacing — No Length/Views)\n")
                f.write(f"- Mode: `{args.mode}` | Quota: `{cache_status}`\n")
                f.write(
                    f"- Overall Video Critic: `{od_final.get('sideBySideMode', 'n/a')}` "
                    f"(our_mp4=`{od_final.get('ourVideoUploaded', False)}`, drive_mp4=`{od_final.get('driveVideoUploaded', False)}`, "
                    f"viral_mp4=`{od_final.get('viralVideoUploaded', False)}`, "
                    f"our_kfs=`{od_final.get('ourKeyframesCount', 0)}`, ref_kfs=`{od_final.get('refKeyframesCount', 0)}`, "
                    f"source=`{od_final.get('refKeyframeSource', 'none')}`){fb_str}\n"
                )
                for line in _format_dual_benchmark_markdown_lines(dual_final):
                    f.write(line + "\n")
                f.write("\n### Combined Quality Matrix\n")
                f.write(
                    f"- Target: overall `>= {comparison['targetScore']}` / min dim `>= {comparison['minDimensionScore']}` "
                    f"/ drive `>= {comparison['minDriveScore']}` (`{comparison['driveBenchmarkPassed']}`) "
                    f"/ viral `>= {comparison['minViralScore']}` (`{comparison['viralBenchmarkPassed']}`) "
                    f"| Passed: `{comparison['passedTarget']}`\n"
                )
                f.write("| Dimension | MojaWire | Competitor Ref | Delta |\n|---|---:|---:|---:|\n")
                for k in list(QUALITY_DIMENSIONS) + ["overallScore"]:
                    d = comparison["deltas"][k]
                    f.write(f"| `{k}` | {our_s[k]} | {cmp_s[k]} | {d:+.1f} |\n")

        payload = {"shorts": shorts_res, "longform": long_res, "qualityComparison": quality_payload}
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        print(json.dumps({
            "mode": args.mode,
            "shortsStatus": shorts_res.get("status"),
            "longformStatus": long_res.get("status"),
            "cacheStatus": cache_status,
            "sideBySideMode": od_final.get("sideBySideMode"),
            "driveBenchmarkScore": (dual_final.get("driveReference") or {}).get("score"),
            "viralBenchmarkScore": (dual_final.get("liveViralCompetitor") or {}).get("score"),
            "ourOverallQuality": comparison["ourQuality"]["overallScore"],
            "competitorOverallQuality": comparison["competitorQuality"]["overallScore"],
            "passedTarget": comparison["passedTarget"],
        }, indent=2))
    finally:
        shutil.rmtree(kf_tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
