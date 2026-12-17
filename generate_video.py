import asyncio
import json
import os
import random
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from google import genai
from google.genai import types
import edge_tts

TOPIC_ANGLES = [
    "a mind-blowing free AI tool that replaces expensive paid software",
    "a shocking AI automation trick that saves hours every week",
    "a controversial debate about how AI is changing jobs and creativity",
    "a surprising new tech breakthrough everyday people are ignoring",
    "a hidden smartphone or browser AI feature most people don't know exists",
    "a scary or unexpected real-world consequence of modern AI",
]

MODELS_TO_TRY = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

def generate_short_plan():
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today = datetime.now().strftime("%B %d, %Y")
    angle = random.choice(TOPIC_ANGLES)

    script_prompt = f"""
    Today is {today}. Create a viral 30-second YouTube Short about {angle}.
    Use this exact high-retention structure:
    - 0-2s: Bold, curiosity-gap hook (never say "welcome back" or "today we talk about").
    - 2-22s: 2-3 fast, punchy facts about what it does and why people are shocked or worried.
    - 22-28s: A short debate question that makes viewers argue in the comments.

    Return ONLY valid JSON with these exact keys:
    {{
      "title": "Catchy curiosity/debate title under 75 chars",
      "description": "2 short sentences summarizing the topic + a question for the comments",
      "hashtags": ["#Shorts", "#AI", "#TechNews", "#AITools", "#Viral"],
      "tags": ["AI news", "AI tools", "tech shorts", "artificial intelligence", "viral tech"],
      "voiceover": "Natural, energetic spoken script of 70-85 words.",
      "scene_prompts": [
        "Vertical 9:16 sleek futuristic tech visual matching part 1, cinematic lighting (no text in image)",
        "Vertical 9:16 dramatic high-contrast AI concept visual matching part 2 (no text in image)",
        "Vertical 9:16 neon cyber/tech storytelling visual matching part 3 (no text in image)",
        "Vertical 9:16 striking futuristic finale visual matching part 4 (no text in image)"
      ],
      "thumbnail_prompt": "Bold high-contrast vertical 9:16 futuristic AI cover art, glowing neon accents, no text"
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
                        temperature=0.9,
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
                time.sleep(5)

    raise RuntimeError(f"All Gemini models failed. Last error: {last_err}")

async def make_voiceover_and_subs(text):
    communicate = edge_tts.Communicate(text, voice="en-US-ChristopherNeural", rate="+5%")
    submaker = edge_tts.SubMaker()
    with open("voice.mp3", "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)
    with open("captions.srt", "w", encoding="utf-8") as srt_file:
        srt_file.write(submaker.get_srt())

def download_image(prompt, out_path, width=1080, height=1920):
    encoded = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(out_path, "wb") as f:
        f.write(resp.read())

def get_audio_duration(path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]
    return float(subprocess.check_output(cmd).decode().strip())

def render_vertical_video(scene_files, audio_path, srt_path, output_path):
    total_dur = get_audio_duration(audio_path)
    per_scene = total_dur / len(scene_files)

    concat_list = "concat.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for img in scene_files:
            f.write(f"file '{img}'\n")
            f.write(f"duration {per_scene:.2f}\n")
        f.write(f"file '{scene_files[-1]}'\n")

    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        f"subtitles={srt_path}:force_style='Fontsize=20,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Alignment=2,MarginV=140'"
    )
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat_list,
        "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-shortest",
        output_path
    ]
    subprocess.check_call(cmd)

def main():
    plan = generate_short_plan()
    asyncio.run(make_voiceover_and_subs(plan["voiceover"]))

    scene_files = []
    for i, p in enumerate(plan["scene_prompts"][:4]):
        img_path = f"scene_{i}.jpg"
        download_image(p, img_path)
        scene_files.append(img_path)

    download_image(plan["thumbnail_prompt"], "thumbnail.jpg", width=1080, height=1920)
    render_vertical_video(scene_files, "voice.mp3", "captions.srt", "video.mp4")
    print("Generated viral AI & Tech Short successfully.")

if __name__ == "__main__":
    main()
