import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def upload_video():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    )

    youtube = build("youtube", "v3", credentials=creds)

    video_file = "video.mp4"
    if not os.path.exists(video_file):
        print("No video.mp4 found in repository; skipping upload.")
        return

    body = {
        "snippet": {
            "title": "Automated Upload Draft",
            "description": "Chapters and affiliate links go here.",
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": "private"
        },
    }

    media = MediaFileUpload(video_file, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )
    response = request.execute()
    print(f"Uploaded successfully! Video ID: {response['id']}")

if __name__ == "__main__":
    upload_video()
