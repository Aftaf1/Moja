#!/usr/bin/env python3
"""Agent 1 — MojaWire Channel Analyst (YouTube Analytics API v2).

Pulls recent Shorts (<60s) and Long-Form (>=60s) performance from YouTube
Analytics API v2 (`yt-analytics.readonly`, `dimensions=elapsedVideoTimeRatio`,
`metrics=relativeRetentionPerformance,audienceWatchRatio` + views, AVD, APV),
maps opening losses (0-2s / 0-30s), drop-off cliffs, and rewatch peaks to
saved beat/chapter timestamps, and handles low-view videos gracefully.

Writes:
  - state/retention_report.json
  - optionally updates `lastRetentionAudit` in config/optimization_rules.json
    and config/longform_rules.json (when enough views exist to act safely).

Usage:
    python scripts/retention_agent.py
    python scripts/retention_agent.py --offline-sample sample.json --out state/retention_report.json
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import re

LOCKED_COMPONENTS = ["Presenter2D", "OriginalTTSVoice"]
LOW_VIEW_THRESHOLD = 50


def parse_iso_duration(iso: str) -> int:
    if not iso:
        return 0
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso)
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mn = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mn * 60 + s


def analyze_retention_curve(
    curve_rows: list,
    duration_sec: float,
    fmt: str = "short",
    beats: list = None,
) -> dict:
    """Analyze `[elapsedVideoTimeRatio, audienceWatchRatio, relativeRetentionPerformance]` rows.

    Maps:
      - openingLossPct (0-2s for Shorts, 0-30s for Long-Form)
      - cliffs (steepest negative drops) mapped to nearest saved beat/chapter
      - rewatchPeaks (relativeRetentionPerformance >= 1.05 or upward watchRatio bumps)
    """
    if not curve_rows or len(curve_rows) < 5 or duration_sec <= 0:
        return {
            "status": "insufficient_curve_data",
            "openingLossPct": None,
            "cliffs": [],
            "rewatchPeaks": [],
            "avgRelativeRetention": None,
        }

    # Sort by elapsedVideoTimeRatio ascending (0.0 -> 1.0)
    pts = sorted(
        [
            (float(r[0]), float(r[1]), float(r[2]) if len(r) > 2 and r[2] is not None else 1.0)
            for r in curve_rows
        ],
        key=lambda x: x[0],
    )
    start_ratio = pts[0][1] if pts[0][1] > 0 else 1.0
    opening_window_sec = 2.0 if fmt == "short" else 30.0
    opening_cutoff = min(0.35, opening_window_sec / max(1.0, float(duration_sec)))
    opening_end_val = min(
        (p[1] for p in pts if p[0] <= opening_cutoff),
        default=start_ratio,
    )
    opening_loss_pct = round(max(0.0, (start_ratio - opening_end_val) * 100.0), 1)

    def map_to_beat(t_sec: float):
        if not beats:
            return None
        for b in beats:
            bs = float(b.get("startSec", 0.0))
            be = float(b.get("endSec", bs + 1.0))
            if bs <= t_sec <= be:
                return b.get("id") or b.get("title") or f"beat_{b.get('index', 0) + 1}"
        return None

    cliffs = []
    for i in range(1, len(pts)):
        drop = pts[i - 1][1] - pts[i][1]
        span = max(0.005, pts[i][0] - pts[i - 1][0])
        if drop >= 0.025:
            t_sec = round(pts[i - 1][0] * duration_sec, 1)
            cliffs.append(
                {
                    "atRatio": round(pts[i - 1][0], 3),
                    "atSec": t_sec,
                    "dropPct": round(drop * 100.0, 1),
                    "steepness": round((drop / span) * 100.0, 1),
                    "beat": map_to_beat(t_sec),
                }
            )
    cliffs.sort(key=lambda c: (-c["dropPct"], -c["steepness"]))
    cliffs = cliffs[:4]

    rewatch_peaks = []
    for i, (ratio, watch, rel) in enumerate(pts):
        up_bump = (watch - pts[i - 1][1]) if i > 0 else 0.0
        if rel >= 1.08 or up_bump >= 0.015:
            t_sec = round(ratio * duration_sec, 1)
            rewatch_peaks.append(
                {
                    "atRatio": round(ratio, 3),
                    "atSec": t_sec,
                    "relativeRetention": round(rel, 3),
                    "bumpPct": round(max(0.0, up_bump * 100.0), 1),
                    "beat": map_to_beat(t_sec),
                }
            )
    rewatch_peaks.sort(key=lambda p: (-p["relativeRetention"], -p["bumpPct"]))
    rewatch_peaks = rewatch_peaks[:3]

    avg_rel = round(sum(p[2] for p in pts) / float(len(pts)), 3)
    return {
        "status": "analyzed",
        "openingWindowSec": opening_window_sec,
        "openingLossPct": opening_loss_pct,
        "cliffs": cliffs,
        "rewatchPeaks": rewatch_peaks,
        "avgRelativeRetention": avg_rel,
    }


def _format_api_error(exc: Exception) -> dict:
    """Extract exact HTTP status, reason, and body from Google API/OAuth exceptions."""
    status = None
    detail = str(exc)
    resp = getattr(exc, "resp", None)
    if resp is not None:
        status = getattr(resp, "status", None)
    content = getattr(exc, "content", None)
    if content:
        try:
            body_text = content.decode("utf-8", errors="replace") if isinstance(content, (bytes, bytearray)) else str(content)
            parsed = json.loads(body_text)
            err_obj = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(err_obj, dict):
                msg = err_obj.get("message") or ""
                code = err_obj.get("code") or status
                errs = err_obj.get("errors") or []
                reasons = ", ".join(str(e.get("reason")) for e in errs if isinstance(e, dict) and e.get("reason"))
                err_status = err_obj.get("status") or ""
                parts = [f"HTTP {code}" if code else "", err_status, f"({reasons})" if reasons else "", msg]
                detail = " ".join(p for p in parts if p).strip() or body_text[:400]
                status = code or status
            else:
                detail = body_text[:400]
        except Exception:
            pass
    lower = detail.lower()
    scope_missing = any(
        k in lower
        for k in ("invalid_scope", "insufficient", "yt-analytics.readonly", "access_token_scope_insufficient")
    )
    hint = (
        "Regenerate YOUTUBE_REFRESH_TOKEN with https://www.googleapis.com/auth/yt-analytics.readonly "
        "in addition to your existing YouTube upload/readonly scopes."
        if scope_missing
        else ""
    )
    return {"message": detail[:600], "httpStatus": status, "scopeHint": hint}


def fetch_youtube_analytics(max_videos: int = 12, days: int = 30) -> dict:
    cid = os.environ.get("YOUTUBE_CLIENT_ID")
    csec = os.environ.get("YOUTUBE_CLIENT_SECRET")
    rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if not (cid and csec and rtok):
        return {
            "status": "no_credentials",
            "message": "YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN not set; skipping live Analytics v2 pull.",
            "httpStatus": None,
            "scopeHint": "",
            "videoErrors": [],
            "videos": [],
        }

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        # Omit scopes= so OAuth refreshes using the scopes already granted to YOUTUBE_REFRESH_TOKEN.
        # If yt-analytics.readonly is missing, Analytics v2 returns a clear HTTP 403 error message.
        creds = Credentials(
            token=None,
            refresh_token=rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=cid,
            client_secret=csec,
        )
        youtube = build("youtube", "v3", credentials=creds)
        yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)

        ch_resp = youtube.channels().list(part="contentDetails,snippet", mine=True).execute()
        items = ch_resp.get("items") or []
        if not items:
            return {"status": "no_channel", "message": "No YouTube channel found.", "httpStatus": None, "scopeHint": "", "videoErrors": [], "videos": []}

        uploads_pl = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_resp = youtube.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_pl,
            maxResults=max_videos,
        ).execute()
        vid_ids = [it["contentDetails"]["videoId"] for it in (pl_resp.get("items") or [])]
        if not vid_ids:
            return {"status": "no_videos", "message": "No uploaded videos found yet.", "httpStatus": None, "scopeHint": "", "videoErrors": [], "videos": []}

        v_resp = youtube.videos().list(
            part="snippet,contentDetails,statistics",
            id=",".join(vid_ids),
        ).execute()

        end_date = datetime.now(timezone.utc).date()
        start_date = end_date - timedelta(days=days)
        results = []
        video_errors = []

        for v in v_resp.get("items") or []:
            vid = v["id"]
            title = v["snippet"].get("title", "")
            dur = parse_iso_duration(v["contentDetails"].get("duration", ""))
            fmt = "short" if (0 < dur <= 65) else "longform"
            stats = v.get("statistics") or {}
            views = int(stats.get("viewCount", 0) or 0)
            likes = int(stats.get("likeCount", 0) or 0)
            comments = int(stats.get("commentCount", 0) or 0)

            entry = {
                "videoId": vid,
                "title": title,
                "format": fmt,
                "durationSec": dur,
                "views": views,
                "likes": likes,
                "comments": comments,
                "averageViewDuration": None,
                "averageViewPercentage": None,
                "retention": {"status": "low_views", "cliffs": [], "rewatchPeaks": []},
            }

            if views < LOW_VIEW_THRESHOLD:
                entry["note"] = f"Low view count ({views} < {LOW_VIEW_THRESHOLD}); skipping noisy retention adjustments."
                results.append(entry)
                continue

            # Summary metrics from Analytics v2
            try:
                summary_q = yt_analytics.reports().query(
                    ids="channel==MINE",
                    startDate=start_date.isoformat(),
                    endDate=end_date.isoformat(),
                    metrics="views,averageViewDuration,averageViewPercentage,estimatedMinutesWatched",
                    filters=f"video=={vid}",
                ).execute()
                rows = summary_q.get("rows") or []
                if rows:
                    entry["views"] = int(rows[0][0] or views)
                    entry["averageViewDuration"] = round(float(rows[0][1] or 0.0), 1)
                    entry["averageViewPercentage"] = round(float(rows[0][2] or 0.0), 1)
            except Exception as exc:
                err_info = _format_api_error(exc)
                entry["summaryError"] = err_info["message"]
                video_errors.append({"videoId": vid, "stage": "summary", **err_info})

            # Relative retention curve mapped against elapsedVideoTimeRatio
            try:
                ret_q = yt_analytics.reports().query(
                    ids="channel==MINE",
                    startDate=start_date.isoformat(),
                    endDate=end_date.isoformat(),
                    dimensions="elapsedVideoTimeRatio",
                    metrics="audienceWatchRatio,relativeRetentionPerformance",
                    filters=f"video=={vid}",
                ).execute()
                curve_rows = ret_q.get("rows") or []
                entry["retention"] = analyze_retention_curve(curve_rows, dur, fmt=fmt)
            except Exception as exc:
                err_info = _format_api_error(exc)
                entry["retention"] = {
                    "status": "analytics_error",
                    "error": err_info["message"],
                    "httpStatus": err_info["httpStatus"],
                    "scopeHint": err_info["scopeHint"],
                    "cliffs": [],
                    "rewatchPeaks": [],
                }
                video_errors.append({"videoId": vid, "stage": "retention_curve", **err_info})

            results.append(entry)

        top_status = "ok"
        top_msg = ""
        top_http = None
        top_hint = ""
        if video_errors and not any(v.get("retention", {}).get("status") == "analyzed" for v in results):
            top_status = "api_error"
            top_msg = video_errors[0]["message"]
            top_http = video_errors[0]["httpStatus"]
            top_hint = video_errors[0]["scopeHint"]

        return {
            "status": top_status,
            "message": top_msg,
            "httpStatus": top_http,
            "scopeHint": top_hint,
            "videoErrors": video_errors[:5],
            "channelTitle": items[0]["snippet"].get("title", ""),
            "videos": results,
        }
    except Exception as exc:
        err_info = _format_api_error(exc)
        return {
            "status": "api_error",
            "message": f"YouTube Analytics v2 request failed: {err_info['message']}",
            "httpStatus": err_info["httpStatus"],
            "scopeHint": err_info["scopeHint"],
            "videoErrors": [],
            "videos": [],
        }


def build_recommendations(report: dict) -> dict:
    shorts = [v for v in report.get("videos", []) if v.get("format") == "short" and v.get("retention", {}).get("status") == "analyzed"]
    longs = [v for v in report.get("videos", []) if v.get("format") == "longform" and v.get("retention", {}).get("status") == "analyzed"]

    short_recs = {}
    long_recs = {}
    notes = []

    if shorts:
        avg_open_loss = sum(v["retention"]["openingLossPct"] for v in shorts if v["retention"]["openingLossPct"] is not None) / len(shorts)
        avg_apv = sum(v.get("averageViewPercentage") or 0 for v in shorts) / len(shorts)
        notes.append(f"Shorts ({len(shorts)} analyzed): avg opening 0-2s loss={avg_open_loss:.1f}%, avg % viewed={avg_apv:.1f}%.")
        if avg_open_loss >= 28:
            short_recs["hookIntensity"] = "ultra"
            short_recs["introHookSec"] = 1.8
            short_recs["maxMicroFrameHoldSec"] = 1.65
            short_recs["cutRhythm"] = "rapid"
            short_recs["zoomIntensity"] = "high"
            short_recs["cameraShakeOnImpact"] = True
            notes.append("Action: Tightened Shorts opening (1.8s hook, 1.65s hold, rapid cutRhythm, ultra hookIntensity, high zoom) to curb 0-2s swipe-away.")
        elif avg_open_loss <= 14 and avg_apv >= 75:
            short_recs["cutRhythm"] = "punchy"
            short_recs["maxMicroFrameHoldSec"] = 2.1
            notes.append("Action: Keeping punchy Shorts cadence (2.1s hold) while opening retention stays strong.")
        if avg_apv < 65:
            short_recs["maxMicroFrameHoldSec"] = min(float(short_recs.get("maxMicroFrameHoldSec", 1.9)), 1.9)
            short_recs["endingStyle"] = "seamless_loop"
            short_recs["chapterBeatSec"] = 3.8
            notes.append("Action: Enabled seamless_loop ending + 3.8s beat cadence to lift Shorts completion.")
    else:
        notes.append("Shorts: waiting for >=50 views per video (or Analytics scope) before shifting pacing rules.")

    if longs:
        avg_open_loss_l = sum(v["retention"]["openingLossPct"] for v in longs if v["retention"]["openingLossPct"] is not None) / len(longs)
        avg_apv_l = sum(v.get("averageViewPercentage") or 0 for v in longs) / len(longs)
        notes.append(f"Long-Form ({len(longs)} analyzed): avg 0-30s opening loss={avg_open_loss_l:.1f}%, avg % viewed={avg_apv_l:.1f}%.")
        if avg_open_loss_l >= 32:
            long_recs["introHookSec"] = 20
            long_recs["hookIntensity"] = "ultra"
            long_recs["visualChangeSec"] = 3.8
            notes.append("Action: Shortened Long-Form intro hook target to 20s and visualChangeSec to 3.8s to plug early drop-off.")
        elif avg_open_loss_l >= 22:
            long_recs["introHookSec"] = 24
            notes.append("Action: Trimmed Long-Form intro hook target to 24s.")
        if avg_apv_l < 42:
            long_recs["chapterBeatSec"] = 58
            long_recs["cutRhythm"] = "punchy"
            long_recs["visualChangeSec"] = min(float(long_recs.get("visualChangeSec", 4.2)), 4.2)
            notes.append("Action: Shortened Long-Form chapterBeatSec to 58s and switched cutRhythm=punchy to eliminate mid-video sag.")
    else:
        notes.append("Long-Form: waiting for >=50 views per video (or Analytics scope) before shifting chapter rhythm.")

    return {"shortsRulePatch": short_recs, "longformRulePatch": long_recs, "notes": notes}


def apply_rule_patches(
    recs: dict,
    shorts_rules_path: str = "config/optimization_rules.json",
    longform_rules_path: str = "config/longform_rules.json",
    dry_run: bool = False,
):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if dry_run:
        return

    if os.path.exists(shorts_rules_path):
        with open(shorts_rules_path, "r", encoding="utf-8") as f:
            rules = json.load(f)
        for k, v in (recs.get("shortsRulePatch") or {}).items():
            rules[k] = v
        rules.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        rules["lastRetentionAudit"] = {"updatedAt": now_iso, "notes": recs["notes"][:2]}
        rules["updatedAt"] = now_iso
        with open(shorts_rules_path, "w", encoding="utf-8") as f:
            json.dump(rules, f, indent=2)

    if os.path.exists(longform_rules_path):
        with open(longform_rules_path, "r", encoding="utf-8") as f:
            lrules = json.load(f)
        lpatch = recs.get("longformRulePatch") or {}
        if "introHookSec" in lpatch:
            lrules.setdefault("chapterRhythm", {})["introHookSec"] = lpatch["introHookSec"]
            lrules.setdefault("introHookPattern", {})["durationSec"] = lpatch["introHookSec"]
        if "chapterBeatSec" in lpatch:
            lrules.setdefault("chapterRhythm", {})["chapterBeatSec"] = lpatch["chapterBeatSec"]
            lrules.setdefault("chapterRhythm", {})["reengageEverySec"] = lpatch["chapterBeatSec"]
        if "visualChangeSec" in lpatch:
            lrules.setdefault("chapterRhythm", {})["visualChangeSec"] = lpatch["visualChangeSec"]
            lrules.setdefault("visualStyle", {})["visualChangeSec"] = lpatch["visualChangeSec"]
        for k in ("hookIntensity", "cutRhythm"):
            if k in lpatch:
                lrules.setdefault("visualStyle", {})[k] = lpatch[k]
        lrules.setdefault("constraints", {})["lockedComponents"] = LOCKED_COMPONENTS
        lrules["lastRetentionAudit"] = {"updatedAt": now_iso, "notes": recs["notes"][-2:]}
        lrules["updatedAt"] = now_iso
        with open(longform_rules_path, "w", encoding="utf-8") as f:
            json.dump(lrules, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Agent 1 — MojaWire YouTube Analytics v2 Retention Analyst.")
    parser.add_argument("--out", default="state/retention_report.json")
    parser.add_argument("--offline-sample", default="", help="Optional JSON file with mock Analytics v2 curve rows")
    parser.add_argument("--shorts-rules", default="config/optimization_rules.json")
    parser.add_argument("--longform-rules", default="config/longform_rules.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.offline_sample and os.path.exists(args.offline_sample):
        with open(args.offline_sample, "r", encoding="utf-8") as f:
            sample = json.load(f)
        videos = []
        for v in sample.get("videos", []):
            views = int(v.get("views", 0))
            if views < LOW_VIEW_THRESHOLD:
                ret = {"status": "low_views", "cliffs": [], "rewatchPeaks": []}
            else:
                ret = analyze_retention_curve(
                    v.get("curve", []),
                    float(v.get("durationSec", 22)),
                    fmt=v.get("format", "short"),
                    beats=v.get("beats"),
                )
            videos.append({**{k: val for k, val in v.items() if k not in ("curve", "beats")}, "retention": ret})
        report = {"status": "offline_sample", "generatedAt": datetime.now(timezone.utc).isoformat(), "videos": videos}
    else:
        report = fetch_youtube_analytics()
        report["generatedAt"] = datetime.now(timezone.utc).isoformat()

    recs = build_recommendations(report)
    report["recommendations"] = recs
    apply_rule_patches(recs, args.shorts_rules, args.longform_rules, dry_run=args.dry_run)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"Retention Analyst status={report['status']} videos={len(report['videos'])} -> {args.out}")
    if report.get("httpStatus"):
        print(f"  HTTP status: {report['httpStatus']}")
    if report.get("message"):
        print(f"  Detail: {report['message']}")
    if report.get("scopeHint"):
        print(f"  Action needed: {report['scopeHint']}")
    for note in recs["notes"]:
        print(f"  - {note}")


if __name__ == "__main__":
    main()
