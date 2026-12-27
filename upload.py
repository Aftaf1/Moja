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
    if chapters and fmt == "longform" and "00:00" not in desc_parts[0]:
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


def upload_video(
    video_path: str = "video.mp4",
    metadata_path: str = "metadata.json",
    storyboard_path: str = "storyboard.json",
    thumbnail_path: str = "thumbnail.jpg",
    affiliates_path: str = "config/affiliates.json",
    posted_history_path: str = "data/posted_stories.json",
    fmt: str = "short",
    run_mode: str = "",
    dry_run: bool = False,
):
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

    if dry_run:
        print("=== DRY-RUN YOUTUBE PACKAGE ===")
        print(json.dumps(pkg, indent=2, ensure_ascii=False))
        return pkg

    if not os.path.exists(video_path):
        print(f"{video_path} missing; skipping upload.")
        return None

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

    # Schedule daily Shorts at 13:00 UTC (6:30 PM IST); weekly long-form at 14:30 UTC (8:00 PM IST)
    now_utc = datetime.now(timezone.utc)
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

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status,paidProductPlacementDetails",
        body=body,
        media_body=media,
    )
    response = request.execute()
    video_id = response["id"]
    print(f"Uploaded & scheduled {fmt} successfully! Video ID: {video_id} for {publish_at_iso}")

    logged_story = False
    if fmt == "short" and posted_history_path:
        try:
            from fetch_news import record_posted_story

            lead = storyboard.get("lead") or {}
            story_url = (lead.get("url") or meta.get("sourceUrl") or "").strip()
            story_title = (lead.get("headline") or meta.get("title") or pkg["title"]).strip()
            story_title = re.sub(r"\s+#shorts\b", "", story_title, flags=re.I).strip()
            logged_story = record_posted_story(
                posted_history_path,
                url=story_url,
                title=story_title,
                posted_at=now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
            if logged_story:
                print(f"Logged posted story to {posted_history_path}: {story_title}")
            else:
                print(f"Story already present in {posted_history_path}: {story_title}")
        except Exception as e:
            print(f"WARN: failed to record posted story in {posted_history_path}: {e}")

    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path),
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
        "matchedTools": pkg["matchedTools"],
        "postedHistoryUpdated": logged_story,
    }


def main():
    parser = argparse.ArgumentParser(description="Upload MojaWire Short or Long-Form video to YouTube.")
    parser.add_argument("--video", default="video.mp4")
    parser.add_argument("--metadata", default="metadata.json")
    parser.add_argument("--storyboard", default="storyboard.json")
    parser.add_argument("--thumbnail", default="thumbnail.jpg")
    parser.add_argument("--affiliates", default="config/affiliates.json")
    parser.add_argument("--posted-history", default="data/posted_stories.json")
    parser.add_argument("--run-mode", default="", choices=["", "daily", "bootcamp"])
    parser.add_argument("--format", dest="fmt", choices=["short", "longform"], default="short")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    upload_video(
        video_path=args.video,
        metadata_path=args.metadata,
        storyboard_path=args.storyboard,
        thumbnail_path=args.thumbnail,
        affiliates_path=args.affiliates,
        posted_history_path=args.posted_history,
        fmt=args.fmt,
        run_mode=args.run_mode,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
