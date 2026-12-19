import asyncio
import json
import os
import random
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import edge_tts
from google import genai
from google.genai import types

MODELS_TO_TRY = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

FALLBACK_PALETTES = [
    ("0x0b0f19", "0x162138"),
    ("0x09203f", "0x1e3a5f"),
    ("0x141e30", "0x243b55"),
    ("0x111827", "0x312e81"),
]


def get_trending_ai_headline():
    try:
        url = "https://news.google.com/rss/search?q=artificial+intelligence+OR+AI+tools+when:1d&hl=en-US&gl=US&ceid=US:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        items = root.findall("./channel/item/title")
        headlines = [item.text.split(" - ")[0].strip() for item in items[:10] if item.text]
        if headlines:
            return random.choice(headlines)
    except Exception as e:
        print(f"RSS fetch failed ({e}); using fallback topic.")
    return "A new AI breakthrough is changing how people work and study"


def generate_short_plan():
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today = datetime.now().strftime("%B %d, %Y")
    headline = get_trending_ai_headline()
    print(f"Selected headline: {headline}")

    script_prompt = f"""
Today is {today}.
Turn this real AI/tech headline into a gripping 30-35 second YouTube Short:
Headline: "{headline}"

Use this exact high-retention storytelling structure:
- 0-3s: Punchy, curiosity-gap hook (never say "welcome back" or "today we talk about").
- 3-25s: 2-3 fast, clear beats explaining what happened and why people are shocked or worried.
- 25-32s: A short debate question that makes viewers comment.

Return ONLY valid JSON with these exact keys:
{{
  "title": "Catchy curiosity/debate title under 75 chars",
  "description": "2 short sentences summarizing the topic + a question for the comments",
  "hashtags": ["#Shorts", "#AI", "#TechNews", "#AITools", "#Viral"],
  "tags": ["AI news", "AI tools", "tech shorts", "artificial intelligence", "viral tech"],
  "voiceover": "Natural, energetic spoken script of 75-90 words. Zero emojis, zero stage directions.",
  "scene_prompts": [
    "Vertical 9:16 moody 3D cinematic animation matching scene 1 (no text, no watermark)",
    "Vertical 9:16 moody 3D cinematic animation matching scene 2 (no text, no watermark)",
    "Vertical 9:16 moody 3D cinematic animation matching scene 3 (no text, no watermark)",
    "Vertical 9:16 moody 3D cinematic animation matching scene 4 (no text, no watermark)"
  ]
}}
"""

    last_err = None
    for model_name in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                print(f"Trying {model_name} (attempt {attempt + 1})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=script_prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.85,
                    ),
                )
                plan = json.loads(response.text)
                with open("metadata.json", "w", encoding="utf-8") as f:
                    json.dump(plan, f, indent=2)
                print(f"Script generated successfully with {model_name}.")
                return plan
            except Exception as e:
                last_err = e
                print(f"{model_name} failed: {e}")
                time.sleep(4)

    raise RuntimeError(f"All Gemini models failed. Last error: {last_err}")


async def make_voiceover_and_subs(text):
    communicate = edge_tts.Communicate(text, voice="en-US-AndrewNeural", rate="+6%")
    submaker = edge_tts.SubMaker()
    with open("voice.mp3", "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                submaker.feed(chunk)
    srt_content = submaker.get_srt().strip()
    with open("captions.srt", "w", encoding="utf-8") as srt_file:
        srt_file.write(srt_content)


def get_audio_duration(path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ]
    return float(subprocess.check_output(cmd).decode().strip())


def make_fallback_background(out_path, width=1080, height=1920, index=0):
    c0, c1 = FALLBACK_PALETTES[index % len(FALLBACK_PALETTES)]
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"gradients=s={width}x{height}:c0={c0}:c1={c1}:x0=0:y0=0:x1={width}:y1={height}:duration=1",
        "-frames:v", "1", out_path,
    ]
    try:
        subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        subprocess.check_call([
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"color=c={c0}:s={width}x{height}:d=1",
            "-frames:v", "1", out_path,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def get_flow_clips():
    clips_dir = Path("clips")
    if not clips_dir.exists():
        return []
    return sorted(
        str(p) for p in clips_dir.iterdir()
        if p.suffix.lower() in (".mp4", ".mov", ".webm") and p.is_file()
    )


def render_from_clips(clip_paths, audio_path, srt_path, output_path):
    print(f"Found {len(clip_paths)} Google Flow clip(s) in clips/. Stitching video...")
    concat_list = "concat_clips.txt"
    # Repeat clips in order if needed so video covers full audio length
    with open(concat_list, "w", encoding="utf-8") as f:
        for _ in range(3):
            for c in clip_paths:
                f.write(f"file '{c}'\n")

    has_subs = os.path.exists(srt_path) and os.path.getsize(srt_path) > 10
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
    if has_subs:
        vf += (
            f",subtitles={srt_path}:force_style="
            "'Fontsize=22,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "Outline=3,Shadow=1,Alignment=2,MarginV=190'"
        )

    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
        "-i", audio_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k", "-shortest", output_path,
    ]
    subprocess.check_call(cmd)

    # Save clean vertical thumbnail from frame 1 of the first clip
    subprocess.run([
        "ffmpeg", "-y", "-i", clip_paths[0],
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-frames:v", "1", "thumbnail.jpg",
    ], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def render_fallback_video(audio_path, srt_path, output_path):
    print("No clips found in clips/; rendering watermark-free dark gradient fallback.")
    scene_files = []
    for i in range(4):
        img_path = f"scene_{i}.jpg"
        make_fallback_background(img_path, index=i)
        scene_files.append(img_path)
    make_fallback_background("thumbnail.jpg", index=0)

    total_dur = get_audio_duration(audio_path)
    per_scene = total_dur / len(scene_files)
    concat_list = "concat.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for img in scene_files:
            f.write(f"file '{img}'\n")
            f.write(f"duration {per_scene:.2f}\n")
        f.write(f"file '{scene_files[-1]}'\n")

    has_subs = os.path.exists(srt_path) and os.path.getsize(srt_path) > 10
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    if has_subs:
        vf += (
            f",subtitles={srt_path}:force_style="
            "'Fontsize=22,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "Outline=3,Shadow=1,Alignment=2,MarginV=190'"
        )

    subprocess.check_call([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
        "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k", "-shortest", output_path,
    ])


def main():
    plan = generate_short_plan()
    asyncio.run(make_voiceover_and_subs(plan["voiceover"]))

    clips = get_flow_clips()
    if clips:
        render_from_clips(clips, "voice.mp3", "captions.srt", "video.mp4")
    else:
        render_fallback_video("voice.mp3", "captions.srt", "video.mp4")

    print("Generated watermark-free AI & Tech Short successfully.")


if __name__ == "__main__":
    main()
