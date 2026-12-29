"""MojaWire YouTube uploader with affiliate "Tools Mentioned" stacking,
chapter timestamps, disclosure comment posting, and Shorts/Long-Form scheduling.

Usage:
    python upload.py                                        # daily Short defaults
    python upload.py --format longform --video video_longform.mp4 \
        --metadata longform_metadata.json --storyboard longform_storyboard.json \
        --thumbnail thumbnail.jpg
    python upload.py --dry-run --metadata metadata.json --storyboard storyboard.json
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import re


def load_affiliates(path: str = "config/affiliates.json") -> dict:
    if not path or not os.path.exists(path):
        return {"tools": {}, "disclosure": "", "commentHeader": "Tools mentioned in this video:"}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def match_mentioned_tools(text_blob: str, affiliates: dict) -> list:
    low = (text_blob or "").lower()
    matched = []
    for slug, info in (affiliates.get("tools") or {}).items():
        kws = info.get("keywords") or [slug]
        if any(re.search(rf"\b{re.escape(k.lower())}\b", low) for k in kws):
            matched.append(
                {
                    "slug": slug,
                    "label": info.get("label", slug.title()),
                    "url": info.get("url", ""),
                    "blurb": info.get("blurb", ""),
                }
            )
    return matched


def format_tools_description_block(matched: list, affiliates: dict) -> str:
    if not matched:
        return ""
    lines = ["Tools Mentioned:"]
    for item in matched:
        blurb = f" — {item['blurb']}" if item.get("blurb") else ""
        lines.append(f"• {item['label']}: {item['url']}{blurb}")
    disc = (affiliates.get("disclosure") or "").strip()
    if disc:
        lines.append("")
        lines.append(disc)
    return "\n".join(lines)


def format_tools_comment(matched: list, affiliates: dict, custom_cta: str = "") -> str:
    if not matched:
        return ""
    header = (affiliates.get("commentHeader") or "Tools mentioned in this video:").strip()
    lines = [header]
    for item in matched:
        lines.append(f"- {item['label']}: {item['url']}")
    if custom_cta:
        lines.append("")
        lines.append(custom_cta.strip())
    disc = (affiliates.get("disclosure") or "").strip()
    if disc:
        lines.append("")
        lines.append(disc)
    return "\n".join(lines)


def build_package(meta: dict, storyboard: dict, affiliates: dict, fmt: str = "short") -> dict:
    raw_title = (meta.get("title") or "AI & Tech Brief").strip()
    if fmt == "short" and "#Shorts" not in raw_title and len(raw_title) <= 91:
        title = f"{raw_title} #Shorts"
    else:
        title = raw_title[:100]

    sb_blob_parts = [
        storyboard.get("fullScript", ""),
        " ".join(storyboard.get("tools") or []),
        (storyboard.get("lead") or {}).get("headline", ""),
        (storyboard.get("lead") or {}).get("summary", ""),
    ]
    for ch in storyboard.get("chapters") or []:
        sb_blob_parts.append(ch.get("title", ""))
        sb_blob_parts.append(ch.get("narration", ""))

    scan_blob = " ".join([title, meta.get("description", "")] + sb_blob_parts)
    matched = match_mentioned_tools(scan_blob, affiliates)

    desc_parts = [(meta.get("description") or "").strip()]
    chapters = meta.get("chapters") or storyboard.get("chapterTimestamps") or []
    if chapters and fmt in ("long", "longform") and "00:00" not in desc_parts[0]:
        ch_lines = ["Chapters:"]
        for c in chapters:
            ch_lines.append(f"{c['timestamp']} {c['title']}")
        desc_parts.append("\n".join(ch_lines))

    tools_block = format_tools_description_block(matched, affiliates)
    if tools_block and "Tools Mentioned:" not in desc_parts[0]:
        desc_parts.append(tools_block)

    default_tags = ["#Shorts", "#AI", "#TechNews"] if fmt == "short" else ["#AI", "#AINews", "#TechNews"]
    hashtags_str = " ".join(meta.get("hashtags", default_tags))
    if hashtags_str:
        desc_parts.append(hashtags_str)

    description = "\n\n".join(p for p in desc_parts if p).strip()[:5000]
    tags = list(dict.fromkeys((meta.get("tags") or []) + (["Shorts", "AI", "TechNews"] if fmt == "short" else ["AI", "AI News", "TechNews", "Weekly Roundup"])))

    comment_cta = meta.get("pinnedCommentPrompt", "")
    comment_text = format_tools_comment(matched, affiliates, custom_cta=comment_cta)

    return {
        "title": title[:100],
        "description": description,
        "tags": tags,
        "matchedTools": matched,
        "commentText": comment_text,
    }


DEFAULT_POSTED_HISTORY = "data/posted_history.json"
DEFAULT_PENDING_UPLOAD_PATH = "state/pending_upload.json"
DEFAULT_UPLOAD_HEALTH_PATH = "state/upload_health.json"
QUOTA_ERROR_REASONS = frozenset({"quotaExceeded", "uploadLimitExceeded", "dailyLimitExceeded"})
AUTH_ERROR_REASONS = frozenset({"authError", "insufficientPermissions", "invalidCredentials"})
TRANSIENT_HTTP_CODES = frozenset({429, 500, 502, 503, 504})
MAX_TRANSIENT_RETRIES = 3


def _load_json_safe(path: str, default):
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _save_json_safe(path: str, payload) -> None:
    if not path:
        return
    abs_path = os.path.abspath(path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _extract_http_error_info(exc: Exception) -> tuple[int | None, list[str], str]:
    """Extract (status_code, reason_list, message) from googleapiclient HttpError or compatible fakes."""
    status = None
    resp = getattr(exc, "resp", None)
    if resp is not None:
        raw_status = getattr(resp, "status", None)
        if raw_status is not None:
            try:
                status = int(raw_status)
            except (TypeError, ValueError):
                status = None

    reasons: list[str] = []
    msg = str(exc or "")
    content = getattr(exc, "content", None)
    if content:
        try:
            raw_txt = content.decode("utf-8", errors="replace") if isinstance(content, (bytes, bytearray)) else str(content)
            body = json.loads(raw_txt)
            err = body.get("error") if isinstance(body, dict) else {}
            if isinstance(err, dict):
                if err.get("message"):
                    msg = str(err["message"])
                for item in err.get("errors") or []:
                    if isinstance(item, dict) and item.get("reason"):
                        reasons.append(str(item["reason"]))
        except Exception:
            pass
    return status, reasons, msg


def classify_youtube_error(exc: Exception) -> dict:
    """Classify YouTube API exceptions as quota_exceeded, auth_error, transient, or permanent."""
    status, reasons, msg = _extract_http_error_info(exc)
    low_msg = msg.lower()
    reason_set = set(reasons)

    if status == 403 and (reason_set & QUOTA_ERROR_REASONS or "quotaexceeded" in low_msg or "uploadlimitexceeded" in low_msg or "quota exceeded" in low_msg):
        matched = sorted(reason_set & QUOTA_ERROR_REASONS)
        return {
            "kind": "quota_exceeded",
            "status": status,
            "reasons": matched or ["quotaExceeded"],
            "message": msg[:300],
            "retryable": False,
        }

    if (
        status == 401
        or (status == 403 and bool(reason_set & AUTH_ERROR_REASONS))
        or "invalid_grant" in low_msg
        or "token has been expired" in low_msg
        or "token revoked" in low_msg
        or type(exc).__name__ == "RefreshError"
    ):
        return {
            "kind": "auth_error",
            "status": status,
            "reasons": reasons or [type(exc).__name__],
            "message": msg[:300],
            "retryable": False,
        }

    if status in TRANSIENT_HTTP_CODES or any(m in low_msg for m in ("too many requests", "backend error", "service unavailable", "internal error", "timed out")):
        return {
            "kind": "transient",
            "status": status,
            "reasons": reasons or [f"http_{status}" if status else type(exc).__name__],
            "message": msg[:300],
            "retryable": True,
        }

    return {
        "kind": "permanent",
        "status": status,
        "reasons": reasons or [type(exc).__name__],
        "message": msg[:300],
        "retryable": False,
    }


def _save_pending_upload(
    pending_path: str,
    *,
    video_path: str,
    metadata_path: str,
    storyboard_path: str,
    thumbnail_path: str,
    fmt: str,
    pkg: dict,
    reason: str,
    detail: str,
    now_iso: str,
) -> None:
    _save_json_safe(
        pending_path,
        {
            "savedAt": now_iso,
            "format": fmt,
            "videoPath": video_path,
            "metadataPath": metadata_path,
            "storyboardPath": storyboard_path,
            "thumbnailPath": thumbnail_path,
            "title": pkg.get("title", ""),
            "reason": reason,
            "detail": detail[:300],
        },
    )


def _update_upload_health(health_path: str, *, succeeded: bool, error_kind: str = "", message: str = "", now_iso: str = "") -> dict:
    health = _load_json_safe(health_path, {"consecutiveFailures": 0, "consecutiveAuthFailures": 0})
    if succeeded:
        health["consecutiveFailures"] = 0
        health["consecutiveAuthFailures"] = 0
        health["lastSuccessAt"] = now_iso
        health.pop("lastError", None)
    else:
        health["consecutiveFailures"] = int(health.get("consecutiveFailures") or 0) + 1
        if error_kind == "auth_error":
            health["consecutiveAuthFailures"] = int(health.get("consecutiveAuthFailures") or 0) + 1
        health["lastFailureAt"] = now_iso
        health["lastError"] = {"kind": error_kind, "message": message[:300]}
    _save_json_safe(health_path, health)
    return health


def _append_step_summary(text: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(text.rstrip() + "\n\n")
    except Exception:
        pass


def _execute_insert_with_backoff(request_factory, *, max_retries: int = MAX_TRANSIENT_RETRIES, sleep_fn=None):
    """Execute videos().insert() retrying ONLY transient 429/5xx errors; never retry quotaExceeded."""
    import time

    sleeper = sleep_fn or time.sleep
    attempts = 0
    while True:
        attempts += 1
        try:
            req = request_factory()
            return req.execute(), attempts
        except Exception as exc:
            info = classify_youtube_error(exc)
            if not info["retryable"] or attempts >= max_retries:
                raise
            delay = 2 ** attempts
            print(
                f"[upload] Transient YouTube error ({info['kind']}, status={info['status']}) "
                f"on attempt {attempts}/{max_retries}; retrying in {delay}s..."
            )
            sleeper(delay)


def upload_video(
    video_path: str = "video.mp4",
    metadata_path: str = "metadata.json",
    storyboard_path: str = "storyboard.json",
    thumbnail_path: str = "thumbnail.jpg",
    affiliates_path: str = "config/affiliates.json",
    posted_history_path: str = DEFAULT_POSTED_HISTORY,
    pending_upload_path: str = DEFAULT_PENDING_UPLOAD_PATH,
    upload_health_path: str = DEFAULT_UPLOAD_HEALTH_PATH,
    fmt: str = "short",
    run_mode: str = "",
    dry_run: bool = False,
    consume_entry_dir: str = "",
    youtube_client=None,
    retry_sleep_fn=None,
):
    from utils.alerts import send_alert

    effective_mode = (run_mode or os.environ.get("MOJA_RUN_MODE") or "daily").strip().lower()
    if effective_mode == "bootcamp":
        print("[upload] BLOCKED: run_mode=bootcamp — skipping YouTube videos.insert (no private drafts or Studio clutter).")
        return {"skipped": True, "reason": "bootcamp_mode_no_upload", "postedHistoryUpdated": False}

    if not os.path.exists(metadata_path):
        print(f"{metadata_path} missing; skipping upload.")
        return None

    with open(metadata_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    storyboard = {}
    if storyboard_path and os.path.exists(storyboard_path):
        with open(storyboard_path, "r", encoding="utf-8") as f:
            storyboard = json.load(f)

    affiliates = load_affiliates(affiliates_path)
    pkg = build_package(meta, storyboard, affiliates, fmt=fmt)

    lead = storyboard.get("lead") or {}
    story_url = (lead.get("url") or meta.get("sourceUrl") or "").strip()
    story_title = (lead.get("headline") or meta.get("title") or pkg["title"]).strip()
    story_title = re.sub(r"\s+#shorts\b", "", story_title, flags=re.I).strip()
    story_id = str(lead.get("id") or meta.get("storyId") or "").strip()
    hn_id = str(lead.get("hnId") or meta.get("hnId") or "").strip()

    if dry_run:
        print("=== DRY-RUN YOUTUBE PACKAGE ===")
        print(json.dumps(pkg, indent=2, ensure_ascii=False))
        return pkg

    if not os.path.exists(video_path):
        print(f"{video_path} missing; skipping upload.")
        return None

    # Hard-fail safety guard: NEVER upload altered/obscured/cropped character, altered voice, or truncated sentences!
    hard_violations = []
    try:
        from identity_guard import check_identity_locks

        id_res = check_identity_locks(storyboard)
        if not id_res["passed"]:
            hard_violations.extend(id_res["violations"])
        for fl in ("characterAltered", "characterObscured", "characterCropped", "voiceAltered", "identityLockFailed"):
            if storyboard.get(fl) is True:
                hard_violations.append(f"hard_flag:{fl}")
    except Exception:
        pass
    try:
        from ready_queue import find_truncated_sentences

        trunc = find_truncated_sentences(storyboard)
        if trunc:
            hard_violations.extend(f"truncated:{t}" for t in trunc[:3])
    except Exception:
        pass
    if hard_violations:
        msg = f"BLOCKED upload due to hard-fail safety violation(s): {', '.join(hard_violations)}"
        print(f"[upload] {msg}")
        return {"skipped": True, "reason": "hard_fail_blocked", "violations": hard_violations, "postedHistoryUpdated": False}

    if fmt == "short" and posted_history_path:
        try:
            from fetch_news import is_story_posted, load_posted_stories

            posted_entries = load_posted_stories(posted_history_path)
            cand = {"url": story_url, "title": story_title, "id": story_id, "hnId": hn_id}
            already, dup_reason = is_story_posted(cand, posted_entries)
            if already:
                print(f"[upload] SKIPPED duplicate Short ({dup_reason}): {story_title}")
                return {"skipped": True, "reason": "duplicate_story", "dupReason": dup_reason, "postedHistoryUpdated": False}
        except Exception as e:
            print(f"[upload] WARN: pre-upload duplicate check failed ({e}); continuing.")

    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        if youtube_client is None:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload

            creds = Credentials(
                token=None,
                refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
                token_uri="https://oauth2.googleapis.com/token",
                client_id=os.environ["YOUTUBE_CLIENT_ID"],
                client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
            )
            youtube = build("youtube", "v3", credentials=creds)
            media_factory = lambda: MediaFileUpload(video_path, chunksize=-1, resumable=True)
            thumb_media_factory = lambda p: MediaFileUpload(p)
        else:
            youtube = youtube_client
            media_factory = lambda: None
            thumb_media_factory = lambda p: None

        # Schedule daily Shorts at 13:00 UTC (6:30 PM IST); weekly long-form at 14:30 UTC (8:00 PM IST)
        target_hour, target_min = (13, 0) if fmt == "short" else (14, 30)
        publish_time = now_utc.replace(hour=target_hour, minute=target_min, second=0, microsecond=0)
        if publish_time <= now_utc:
            publish_time += timedelta(days=1)
        publish_at_iso = publish_time.strftime("%Y-%m-%dT%H:%M:%SZ")

        body = {
            "snippet": {
                "title": pkg["title"],
                "description": pkg["description"],
                "tags": pkg["tags"],
                "categoryId": "28",  # Science & Technology
            },
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_at_iso,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": True,
            },
            "paidProductPlacementDetails": {"hasPaidProductPlacement": False},
        }

        def _make_insert_req():
            return youtube.videos().insert(
                part="snippet,status,paidProductPlacementDetails",
                body=body,
                media_body=media_factory(),
            )

        response, attempts = _execute_insert_with_backoff(
            _make_insert_req,
            max_retries=MAX_TRANSIENT_RETRIES,
            sleep_fn=retry_sleep_fn,
        )
    except Exception as exc:
        err_info = classify_youtube_error(exc)
        _save_pending_upload(
            pending_upload_path,
            video_path=video_path,
            metadata_path=metadata_path,
            storyboard_path=storyboard_path,
            thumbnail_path=thumbnail_path,
            fmt=fmt,
            pkg=pkg,
            reason=err_info["kind"],
            detail=err_info["message"],
            now_iso=now_iso,
        )
        health = _update_upload_health(
            upload_health_path,
            succeeded=False,
            error_kind=err_info["kind"],
            message=err_info["message"],
            now_iso=now_iso,
        )
        if err_info["kind"] == "quota_exceeded":
            msg = (
                f"YouTube API quota/upload limit hit ({', '.join(err_info['reasons'])}): "
                f"skipped retries, saved pending upload metadata to {pending_upload_path} for the next run."
            )
            print(f"[upload] QUOTA EXCEEDED — {msg}")
            _append_step_summary(f"### YouTube Upload Deferred (`quotaExceeded`)\n- {msg}\n- Video preserved at `{video_path}`.")
            send_alert(
                "YouTube quotaExceeded / uploadLimitExceeded",
                msg,
                level="warning",
                context=f"title={pkg['title']}",
            )
            return {
                "skipped": True,
                "reason": "quota_exceeded",
                "reasons": err_info["reasons"],
                "pendingUploadPath": pending_upload_path,
                "postedHistoryUpdated": False,
            }

        if err_info["kind"] == "auth_error":
            send_alert(
                "YouTube OAuth / auth failure",
                f"Upload failed due to auth/refresh token error: {err_info['message']}",
                level="critical",
                context=f"consecutiveAuthFailures={health.get('consecutiveAuthFailures', 1)}",
            )
        elif int(health.get("consecutiveFailures") or 0) >= 2:
            send_alert(
                "Repeated YouTube upload failures",
                f"Upload failed ({err_info['kind']}) {health['consecutiveFailures']} times in a row: {err_info['message']}",
                level="error",
                context=f"title={pkg['title']}",
            )
        raise

    video_id = response["id"]
    print(f"Uploaded & scheduled {fmt} successfully! Video ID: {video_id} for {publish_at_iso} (attempts={attempts})")
    _update_upload_health(upload_health_path, succeeded=True, now_iso=now_iso)
    if pending_upload_path and os.path.exists(pending_upload_path):
        try:
            os.remove(pending_upload_path)
        except OSError:
            pass

    queue_consumed = False
    if consume_entry_dir:
        try:
            from ready_queue import consume_entry

            queue_consumed = consume_entry(consume_entry_dir)
            if queue_consumed:
                print(f"Dequeued approved entry from ready_queue: {consume_entry_dir}")
        except Exception as e:
            print(f"WARN: failed to dequeue {consume_entry_dir}: {e}")

    logged_story = False
    if fmt == "short" and posted_history_path:
        try:
            from fetch_news import record_posted_story

            logged_story = record_posted_story(
                posted_history_path,
                url=story_url,
                title=story_title,
                posted_at=now_iso,
                story_id=story_id,
                hn_id=hn_id,
                youtube_video_id=video_id,
            )
            if logged_story:
                print(f"Logged posted story to {posted_history_path}: {story_title} (videoId={video_id})")
            else:
                print(f"Story already present in {posted_history_path}: {story_title}")
        except Exception as e:
            print(f"WARN: failed to record posted story in {posted_history_path}: {e}")

    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=thumb_media_factory(thumbnail_path),
            ).execute()
            print(f"Uploaded custom thumbnail: {thumbnail_path}")
        except Exception as e:
            print(f"Thumbnail upload skipped (video may still be processing): {e}")

    # Post matching Tools Mentioned comment with disclosure (note: pin is a Studio UI action in API v3)
    if pkg["commentText"]:
        try:
            youtube.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "topLevelComment": {"snippet": {"textOriginal": pkg["commentText"]}},
                    }
                },
            ).execute()
            print("Posted top-level 'Tools Mentioned' comment with affiliate disclosure (ready to pin in Studio).")
        except Exception as e:
            print(f"Comment posting skipped (scheduled/scope check): {e}")

    return {
        "videoId": video_id,
        "publishAt": publish_at_iso,
        "attempts": attempts,
        "matchedTools": pkg["matchedTools"],
        "postedHistoryUpdated": logged_story,
        "queueEntryConsumed": queue_consumed,
    }


def main():
    parser = argparse.ArgumentParser(description="Upload MojaWire Short or Long-Form video to YouTube.")
    parser.add_argument("--video", default="video.mp4")
    parser.add_argument("--metadata", default="metadata.json")
    parser.add_argument("--storyboard", default="storyboard.json")
    parser.add_argument("--thumbnail", default="thumbnail.jpg")
    parser.add_argument("--affiliates", default="config/affiliates.json")
    parser.add_argument("--posted-history", default=DEFAULT_POSTED_HISTORY)
    parser.add_argument("--pending-upload", default=DEFAULT_PENDING_UPLOAD_PATH)
    parser.add_argument("--upload-health", default=DEFAULT_UPLOAD_HEALTH_PATH)
    parser.add_argument("--run-mode", default="", choices=["", "daily", "bootcamp"])
    parser.add_argument("--format", dest="fmt", choices=["short", "long", "longform"], default="short")
    parser.add_argument("--consume-entry-dir", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    upload_video(
        video_path=args.video,
        metadata_path=args.metadata,
        storyboard_path=args.storyboard,
        thumbnail_path=args.thumbnail,
        affiliates_path=args.affiliates,
        posted_history_path=args.posted_history,
        pending_upload_path=args.pending_upload,
        upload_health_path=args.upload_health,
        fmt=args.fmt,
        run_mode=args.run_mode,
        dry_run=args.dry_run,
        consume_entry_dir=args.consume_entry_dir,
    )


if __name__ == "__main__":
    main()
