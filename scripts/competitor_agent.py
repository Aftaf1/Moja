#!/usr/bin/env python3
"""Agent 2 — Daily Dual-Format Competitor Hunter (Shorts + Long-Form).

Scans rotating AI/tech search queries via `yt-dlp` for faceless & AI-avatar
channels (never locked to one channel), ranks candidates by views + engagement:
    score = view_count * (1 + 5 * ((like_count + 2 * comment_count) / max(view_count, 1)))

Shorts Track (<60s):
  - Downloads ONLY the #1 winner (<=480p) into /tmp (always deleted in finally:)
  - Measures cut density & shot lengths via scenedetect (ffmpeg fallback)
  - Analyzes editing craft with gemini-3.5-flash-lite (when GEMINI_API_KEY is set)
  - Updates `config/optimization_rules.json` (never touching Presenter2D or OriginalTTSVoice)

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
import urllib.parse
import urllib.request

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]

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
        if mime_type.startswith("image/"):
            with open(file_path, "rb") as f:
                data = f.read()
            from google.genai import types

            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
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


SHORTS_CRAFT_SCHEMA = (
    '{"hookStyle": string, '
    '"visualMetaphors": string, '
    '"diagramChoreography": string, '
    '"cutMotionRhythm": string, '
    '"typographyAndColors": string, '
    '"transitionStyleNote": string, '
    '"cardEntranceStyle": "spring_punch"|"slide_whip"|"scale_snap"|"blur_glide", '
    '"transitionStyle": "whip_slide"|"scale_through"|"blur_swap"|"flash_cut", '
    '"zoomIntensity": "subtle"|"medium"|"high", '
    '"captionAnimation": "selection_snap"|"pop_bounce"|"slide_rise"|"pulse_glow", '
    '"sfxDensity": "low"|"medium"|"high", '
    '"hookIntensity": "normal"|"high"|"ultra", '
    '"endingStyle": "comment_bait_split"|"seamless_loop"|"hybrid_loop_split", '
    '"keyTakeaway": string}'
)


def run_shorts_track(queries: list) -> dict:
    print(f"[Shorts Track] Searching queries: {queries}")
    candidates, discovery = discover_top_videos(queries, min_dur=15, max_dur=62, limit=50, is_shorts=True)
    if not candidates:
        return {"status": "no_candidates", "query": discovery.get("query"), "discovery": discovery}

    winner = candidates[0]
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_short_")
    try:
        clip_path = os.path.join(tmp_dir, "short_winner.mp4")
        downloaded, dl_error = download_short_video(winner["url"], clip_path)
        cuts_info = (
            measure_cuts(clip_path)
            if downloaded
            else {"durationSec": winner["durationSec"], "avgShotLengthSec": 2.1, "cutsPerMin": 26.0, "method": "fallback"}
        )

        gemini_info = {}
        gemini_mode = "skipped_no_key"
        if downloaded:
            gemini_info = analyze_media_with_gemini(
                "Analyze this winning tech/AI tool explainer Short specifically to help make tech news explanations look attractive. "
                "Focus on: (1) visual metaphors & diagram/card choreography, (2) cut speed, zoom/pan rhythm & motion energy, "
                "(3) typography, highlight colors & caption emphasis, (4) opening curiosity hook & smooth story transitions. "
                f"Never suggest replacing our locked 2D host or TTS voice. Return JSON: {SHORTS_CRAFT_SCHEMA}",
                clip_path,
                mime_type="video/mp4",
            )
            gemini_mode = "video_clip" if gemini_info else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
        else:
            thumb_path = os.path.join(tmp_dir, "short_thumb.jpg")
            download_thumbnail(winner["id"], winner.get("thumbnail", ""), thumb_path)
            meta_prompt = (
                "Video stream download was blocked, so analyze this winning tech/AI tool explainer Short from its thumbnail and metadata "
                "to make tech news explanations look attractive (visual metaphors, card choreography, cut/motion rhythm, typography, "
                "highlight colors, opening curiosity hook, smooth story transitions). "
                f"Title: {winner['title']!r} | Channel: {winner['channel']!r} | Duration: {winner['durationSec']}s | "
                f"Views: {winner['viewCount']} | Likes: {winner['likeCount']} | Comments: {winner['commentCount']} | "
                f"Description: {winner.get('description', '')!r}. Return JSON: {SHORTS_CRAFT_SCHEMA}"
            )
            gemini_info = _analyze_metadata_with_gemini(meta_prompt, thumb_path=thumb_path)
            gemini_mode = (
                "thumbnail_plus_metadata_fallback"
                if gemini_info
                else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
            )
        gemini_error = _LAST_GEMINI_ERROR

        measured_hold = float(cuts_info.get("avgShotLengthSec") or 2.1)
        recommended_hold = round(max(1.3, min(2.6, measured_hold)), 2)

        return {
            "status": "ok",
            "query": discovery["query"],
            "discovery": discovery,
            "winner": winner,
            "candidatesChecked": len(candidates),
            "downloaded": downloaded,
            "downloadError": dl_error,
            "cutMetrics": cuts_info,
            "geminiUsed": bool(gemini_info),
            "geminiMode": gemini_mode,
            "geminiError": gemini_error,
            "geminiInsights": gemini_info,
            "recommendedRules": {
                "maxMicroFrameHoldSec": recommended_hold,
                "cardEntranceStyle": _clean_enum(gemini_info.get("cardEntranceStyle"), ALLOWED_CARD_ENTRANCES, "spring_punch"),
                "transitionStyle": _clean_enum(gemini_info.get("transitionStyle"), ALLOWED_TRANSITIONS, "whip_slide"),
                "zoomIntensity": _clean_enum(
                    gemini_info.get("zoomIntensity"), ALLOWED_ZOOM, "medium" if measured_hold < 2.2 else "subtle"
                ),
                "captionAnimation": _clean_enum(gemini_info.get("captionAnimation"), ALLOWED_CAPTION_ANIMS, "selection_snap"),
                "sfxDensity": _clean_enum(
                    gemini_info.get("sfxDensity"), ALLOWED_SFX, "high" if measured_hold < 1.8 else "medium"
                ),
                "hookIntensity": _clean_enum(gemini_info.get("hookIntensity"), ALLOWED_HOOK_INTENSITY, "high"),
                "endingStyle": _clean_enum(gemini_info.get("endingStyle"), ALLOWED_ENDINGS, "comment_bait_split"),
            },
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        cleaned = not os.path.exists(tmp_dir)
        print(f"[Shorts Track] /tmp cleanup verified={cleaned} ({tmp_dir})")


def run_longform_track(queries: list) -> dict:
    print(f"[Long-Form Track] Searching queries: {queries}")
    candidates, discovery = discover_top_videos(queries, min_dur=480, max_dur=1200, limit=25, is_shorts=False)
    if not candidates:
        return {"status": "no_candidates", "query": discovery.get("query"), "discovery": discovery}

    winner = candidates[0]
    dur = int(winner["durationSec"])
    tmp_dir = tempfile.mkdtemp(prefix="moja_comp_long_")
    try:
        # 1. Thumbnail download + local color/contrast + craft-focused Gemini blueprint
        thumb_path = os.path.join(tmp_dir, "thumb.jpg")
        thumb_url = download_thumbnail(winner["id"], winner.get("thumbnail", ""), thumb_path)
        thumb_local = analyze_thumbnail_local(thumb_path) if os.path.exists(thumb_path) else {}
        thumb_gemini = analyze_media_with_gemini(
            "Analyze this winning faceless/AI explainer YouTube thumbnail to make tech news look clickable and attractive. "
            "Focus on contrast, focal point, short text formula, highlight colors, and emotion. Return JSON: "
            '{"textWordCount": int, "emotion": string, "focalPoint": string, "layout": string, '
            '"colorContrast": string, "highlightPalette": string, "badgeSuggestion": string, "whyItClicks": string}',
            thumb_path,
            mime_type="image/jpeg",
        ) if os.path.exists(thumb_path) else {}

        # 2. Download ONLY opening hook (0:00-0:60) and ending CTA (last 45s)
        hook_path = os.path.join(tmp_dir, "hook_0_60.mp4")
        end_path = os.path.join(tmp_dir, "ending_45s.mp4")
        hook_ok, hook_err = download_video_section(winner["url"], 0, min(60, dur), hook_path)
        end_ok, end_err = download_video_section(winner["url"], max(0, dur - 45), dur, end_path)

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
                "Analyze this 0-60s opening hook of a winning faceless/AI explainer video. Focus specifically on making news explanations "
                "look attractive: (1) visual metaphors & diagram/card choreography, (2) cut speed, zoom/pan rhythm & motion energy, "
                "(3) typography, highlight colors & caption emphasis, (4) opening curiosity hook & smooth story transitions. Return JSON: "
                '{"introHookSec": int, "openLoop": bool, "style": string, "titleFormula": string, '
                '"visualMetaphors": string, "cutMotionRhythm": string, "typographyAndColors": string, '
                '"transitionCraft": string, "takeaway": string}',
                hook_path,
                mime_type="video/mp4",
            )
            gemini_mode = "video_sections" if hook_gemini else ("skipped_no_key" if not _get_gemini_client() else "error_empty")
        else:
            meta_hook_prompt = (
                "Video section download was blocked, so analyze this winning faceless/AI explainer video using its thumbnail and metadata "
                "to derive attractive news-explainer design (visual metaphors, card choreography, cut/motion rhythm, typography/colors, "
                "opening curiosity hook, title formula, smooth chapter transitions). "
                f"Title: {winner['title']!r} | Channel: {winner['channel']!r} | Duration: {dur}s | "
                f"Views: {winner['viewCount']} | Likes: {winner['likeCount']} | Comments: {winner['commentCount']} | "
                f"Description: {winner.get('description', '')!r}. Return JSON: "
                '{"introHookSec": int, "openLoop": bool, "style": string, "titleFormula": string, '
                '"visualMetaphors": string, "cutMotionRhythm": string, "typographyAndColors": string, '
                '"transitionCraft": string, "takeaway": string}'
            )
            hook_gemini = _analyze_metadata_with_gemini(meta_hook_prompt, thumb_path=thumb_path if os.path.exists(thumb_path) else "")
            if hook_gemini or thumb_gemini:
                gemini_mode = "thumbnail_plus_metadata_fallback"
            elif _get_gemini_client():
                gemini_mode = "error_empty"

        if end_ok:
            end_gemini = analyze_media_with_gemini(
                "Analyze this final 45s ending of a winning faceless/AI explainer video. Focus on ending visual rhythm, "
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
            "query": discovery["query"],
            "discovery": discovery,
            "winner": winner,
            "candidatesChecked": len(candidates),
            "thumbnailUrl": thumb_url,
            "thumbnailAnalysis": {"local": thumb_local, "gemini": thumb_gemini},
            "hookSectionDownloaded": hook_ok,
            "hookDownloadError": hook_err,
            "endingSectionDownloaded": end_ok,
            "endingDownloadError": end_err,
            "hookCutMetrics": hook_cuts,
            "endingCutMetrics": end_cuts,
            "geminiUsed": bool(thumb_gemini or hook_gemini or end_gemini),
            "geminiMode": gemini_mode,
            "geminiError": _LAST_GEMINI_ERROR,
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

    shorts_rec = shorts_res.get("recommendedRules") or {}
    if shorts_res.get("status") == "ok" and os.path.exists(shorts_path):
        with open(shorts_path, "r", encoding="utf-8") as f:
            sr = json.load(f)
        for k, v in shorts_rec.items():
            sr[k] = v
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
        if rec.get("titleFormula"):
            lr["titleFormula"] = rec["titleFormula"]
        if rec.get("thumbnailBlueprint"):
            lr["thumbnailBlueprint"] = rec["thumbnailBlueprint"]
        lr.setdefault("chapterRhythm", {})["introHookSec"] = rec.get("introHookSec", 28)
        lr["chapterRhythm"]["visualChangeSec"] = rec.get("visualChangeSec", 6.0)
        lr.setdefault("introHookPattern", {})["durationSec"] = rec.get("introHookSec", 28)
        lr.setdefault("endingCtaPattern", {})["style"] = rec.get("endingStyle", "next_video_bridge_plus_question")
        vs = lr.setdefault("visualStyle", {})
        for k in ("cardEntranceStyle", "transitionStyle", "zoomIntensity", "captionAnimation", "sfxDensity", "hookIntensity"):
            if k in shorts_rec:
                vs[k] = shorts_rec[k]
        vs["visualChangeSec"] = rec.get("visualChangeSec", 6.0)
        vs["endingStyle"] = rec.get("endingStyle", "next_video_bridge_plus_question")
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
            "craftTakeaway": hi.get("takeaway") or "",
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
        "**Hard-Locked:** `Presenter2D` (2D MojaWire host), `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`). Everything else adapts daily.",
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
                f"- Rules pushed to `config/optimization_rules.json`: `{json.dumps(shorts_res['recommendedRules'])}`",
            ]
        )
        if gi:
            craft = {k: gi[k] for k in ("visualMetaphors", "diagramChoreography", "cutMotionRhythm", "typographyAndColors", "hookStyle", "transitionStyleNote", "keyTakeaway") if gi.get(k)}
            if craft:
                lines.append(f"- Craft Notes: `{json.dumps(craft)}`")
        lines.append("- Discovery Attempts & Rejection Reasons:")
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
        s_rec = shorts_res.get("recommendedRules") or {}
        g_err = f" | error: `{long_res['geminiError']}`" if long_res.get("geminiError") else ""
        lf_pushed = {
            "introHookSec": rec.get("introHookSec"),
            "visualChangeSec": rec.get("visualChangeSec"),
            "endingStyle": rec.get("endingStyle"),
            **{k: s_rec[k] for k in ("cardEntranceStyle", "transitionStyle", "zoomIntensity", "captionAnimation", "sfxDensity", "hookIntensity") if k in s_rec},
        }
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
                f"- Style/rhythm rules pushed to `config/longform_rules.json`: `{json.dumps(lf_pushed)}`",
                f"- Gemini `gemini-3.5-flash-lite`: used=`{long_res['geminiUsed']}` (mode=`{long_res.get('geminiMode')}`){g_err}",
            ]
        )
        if hi:
            craft = {k: hi[k] for k in ("visualMetaphors", "cutMotionRhythm", "typographyAndColors", "transitionCraft", "takeaway") if hi.get(k)}
            if craft:
                lines.append(f"- Craft Notes: `{json.dumps(craft)}`")
        lines.append("- Discovery Attempts & Rejection Reasons:")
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

    s_queries = _query_candidates(SHORTS_QUERIES, explicit=args.shorts_query, seed_offset=0, max_queries=3)
    l_queries = _query_candidates(LONGFORM_QUERIES, explicit=args.longform_query, seed_offset=2, max_queries=3)

    shorts_res = run_shorts_track(s_queries)
    long_res = run_longform_track(l_queries)

    update_rules_files(shorts_res, long_res, args.shorts_rules, args.longform_rules, dry_run=args.dry_run)
    write_audit_report(args.retention_report, shorts_res, long_res, audit_path=args.audit_out)

    payload = {"shorts": shorts_res, "longform": long_res}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    print(json.dumps({"shortsStatus": shorts_res.get("status"), "longformStatus": long_res.get("status")}, indent=2))


if __name__ == "__main__":
    main()
