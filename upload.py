import json
import os
from datetime import datetime, timedelta, timezone
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def upload_video():
    if not os.path.exists("video.mp4") or not os.path.exists("metadata.json"):
        print("video.mp4 or metadata.json missing; skipping upload.")
        return

    with open("metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    )
    youtube = build("youtube", "v3", credentials=creds)

    hashtags_str = " ".join(meta.get("hashtags", ["#Shorts", "#AI", "#TechNews"]))
    title = meta.get("title", "AI & Tech Short")
    if "#Shorts" not in title and len(title) <= 91:
        title = f"{title} #Shorts"

    description = f"{meta.get('description', '')}\n\n{hashtags_str}".strip()
    tags = list(dict.fromkeys(meta.get("tags", []) + ["Shorts", "AI", "TechNews"]))

    # Schedule to publish automatically at 6:30 PM IST (13:00 UTC)
    now_utc = datetime.now(timezone.utc)
    publish_time = now_utc.replace(hour=13, minute=0, second=0, microsecond=0)
    if publish_time <= now_utc:
        publish_time += timedelta(days=1)
    publish_at_iso = publish_time.strftime("%Y-%m-%dT%H:%M:%SZ")

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_iso,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
        "paidProductPlacementDetails": {
            "hasPaidProductPlacement": False
        },
    }

    media = MediaFileUpload("video.mp4", chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status,paidProductPlacementDetails",
        body=body,
        media_body=media,
    )
    response = request.execute()
    video_id = response["id"]
    print(f"Uploaded & scheduled Short successfully! Video ID: {video_id} for {publish_at_iso}")

    if os.path.exists("thumbnail.jpg"):
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload("thumbnail.jpg"),
            ).execute()
            print("Uploaded custom thumbnail.")
        except Exception as e:
            print(f"Thumbnail upload skipped (video may still be processing): {e}")

if __name__ == "__main__":
    upload_video()
