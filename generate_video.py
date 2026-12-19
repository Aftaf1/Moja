import asyncio
import json
import os
import random
import subprocess
import textwrap
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

import edge_tts
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

MODELS_TO_TRY = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

# High-contrast dark-mode accents (rotates each video so slides stay fresh)
THEMES = [
    {"accent": (0, 212, 255), "card_bg": (12, 18, 30, 232), "border": (0, 212, 255, 220)},
    {"accent": (168, 85, 247), "card_bg": (18, 12, 32, 232), "border": (168, 85, 247, 220)},
    {"accent": (52, 211, 153), "card_bg": (10, 24, 24, 232), "border": (52, 211, 153, 220)},
    {"accent": (251, 146, 60), "card_bg": (26, 16, 14, 232), "border": (251, 146, 60, 220)},
]

HOST_VIDEO = "host.mp4"


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def get_trending_ai_headline() -> str:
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


def generate_short_plan() -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today = datetime.now().strftime("%B %d, %Y")
    headline = get_trending_ai_headline()
    print(f"Selected headline: {headline}")

    script_prompt = f"""
Today is {today}.
Turn this real AI/tech headline into a gripping 30-35 second YouTube Short:
Headline: "{headline}"

Return ONLY valid JSON with these exact keys:
{{
  "title": "Catchy curiosity/debate title under 70 chars",
  "description": "2 short sentences summarizing the topic + a question for the comments",
  "hashtags": ["#Shorts", "#AI", "#TechNews", "#AITools", "#Viral"],
  "tags": ["AI news", "AI tools", "tech shorts", "artificial intelligence", "viral tech"],
  "top_banner": "4 WORDS MAX ALL CAPS",
  "voiceover": "Natural, energetic spoken script of 75-90 words. Zero emojis, zero stage directions.",
  "cards": [
    {{"tag": "HOOK", "stat": "SHORT BIG TEXT (e.g. 1B+ USERS or BREAKING)", "headline": "Punchy 5-8 word statement", "sub": "Short 1-line detail under 10 words"}},
    {{"tag": "THE SHIFT", "stat": "SHORT BIG TEXT", "headline": "Punchy 5-8 word statement", "sub": "Short 1-line detail under 10 words"}},
    {{"tag": "WHY IT MATTERS", "stat": "SHORT BIG TEXT", "headline": "Punchy 5-8 word statement", "sub": "Short 1-line detail under 10 words"}},
    {{"tag": "YOUR TAKE", "stat": "COMMENT BELOW", "headline": "Short debate question?", "sub": "Would you trust it or skip it?"}}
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
                print(f"Script & slide plan generated with {model_name}.")
                return plan
            except Exception as e:
                last_err = e
                print(f"{model_name} failed: {e}")
                time.sleep(4)

    raise RuntimeError(f"All Gemini models failed. Last error: {last_err}")


def render_overlay_slide(card: dict, top_banner: str, theme: dict, step_idx: int, total: int, out_path: str):
    """Creates a crisp 1080x880 transparent PNG slide designed for the upper half above host.mp4."""
    W, H = 1080, 880
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    accent = theme["accent"]

    f_banner = load_font(30, bold=True)
    f_tag = load_font(26, bold=True)
    f_stat = load_font(78, bold=True)
    f_head = load_font(50, bold=True)
    f_sub = load_font(32, bold=False)

    # Top hook pill
    banner_text = (top_banner or "AI BREAKDOWN").upper()
    bw = draw.textlength(banner_text, font=f_banner)
    px0 = (W - bw) / 2 - 36
    px1 = (W + bw) / 2 + 36
    draw.rounded_rectangle([px0, 20, px1, 88], radius=34, fill=accent + (245,))
    draw.text((W / 2, 54), banner_text, font=f_banner, fill=(10, 14, 22, 255), anchor="mm")

    # Main floating presentation panel
    cx0, cy0, cx1, cy1 = 56, 120, W - 56, 800
    draw.rounded_rectangle(
        [cx0, cy0, cx1, cy1],
        radius=36,
        fill=theme["card_bg"],
        outline=theme["border"],
        width=4,
    )

    # Section tag pill
    tag_text = card.get("tag", f"SLIDE {step_idx}").upper()
    tw = draw.textlength(tag_text, font=f_tag)
    draw.rounded_rectangle(
        [cx0 + 44, cy0 + 40, cx0 + 44 + tw + 40, cy0 + 94],
        radius=22,
        fill=(10, 14, 22, 230),
        outline=accent + (220,),
        width=2,
    )
    draw.text((cx0 + 64 + tw / 2, cy0 + 67), tag_text, font=f_tag, fill=accent + (255,), anchor="mm")

    # Slide counter badge (top-right inside panel)
    counter = f"{step_idx} / {total}"
    draw.text((cx1 - 54, cy0 + 67), counter, font=f_tag, fill=(180, 195, 215, 220), anchor="rm")

    # Big stat / callout text
    stat_text = str(card.get("stat", "AI UPDATE")).upper()
    if len(stat_text) > 12:
        f_stat = load_font(56, bold=True)
    draw.text((W / 2, cy0 + 210), stat_text, font=f_stat, fill=accent + (255,), anchor="mm")

    # Divider line
    draw.line([(cx0 + 70, cy0 + 286), (cx1 - 70, cy0 + 286)], fill=(255, 255, 255, 70), width=2)

    # Headline (up to 3 wrapped lines)
    head_lines = textwrap.wrap(card.get("headline", ""), width=26)[:3]
    hy = cy0 + 365
    for line in head_lines:
        draw.text((W / 2, hy), line, font=f_head, fill=(255, 255, 255, 255), anchor="mm")
        hy += 66

    # Supporting 1-2 line caption
    sub_lines = textwrap.wrap(card.get("sub", ""), width=38)[:2]
    sy = cy1 - 95
    for line in sub_lines:
        draw.text((W / 2, sy), line, font=f_sub, fill=(200, 212, 228, 235), anchor="mm")
        sy += 42

    # Progress dots below card
    dot_gap = 38
    start_x = W / 2 - ((total - 1) * dot_gap) / 2
    for i in range(total):
        dx = start_x + i * dot_gap
        if i == step_idx - 1:
            draw.ellipse([dx - 10, 838 - 10, dx + 10, 838 + 10], fill=accent + (255,))
        else:
            draw.ellipse([dx - 6, 838 - 6, dx + 6, 838 + 6], fill=(150, 165, 185, 150))

    img.save(out_path, "PNG")


async def make_voiceover_and_subs(text: str):
    communicate = edge_tts.Communicate(text, voice="en-US-AndrewNeural", rate="+6%")
    submaker = edge_tts.SubMaker()
    with open("voice.mp3", "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                submaker.feed(chunk)
    with open("captions.srt", "w", encoding="utf-8") as srt_file:
        srt_file.write(submaker.get_srt().strip())


def get_audio_duration(path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ]
    return float(subprocess.check_output(cmd).decode().strip())


def render_host_with_slides(plan: dict, audio_path: str, srt_path: str, output_path: str):
    theme = random.choice(THEMES)
    cards = plan.get("cards", [])[:4]
    while len(cards) < 4:
        cards.append({"tag": "AI UPDATE", "stat": "LIVE", "headline": plan.get("title", "AI News"), "sub": ""})

    slide_paths = []
    for idx, card in enumerate(cards, start=1):
        out = f"slide_{idx}.png"
        render_overlay_slide(card, plan.get("top_banner", "AI BREAKDOWN"), theme, idx, len(cards), out)
        slide_paths.append(out)

    total_dur = get_audio_duration(audio_path)
    fade_dur = 0.45
    n = len(slide_paths)
    # Each slide clip runs slightly longer to overlap during smooth crossfade transitions
    seg_dur = (total_dur + fade_dur * (n - 1)) / n

    # Build FFmpeg inputs:
    # 0 = looped host.mp4
    # 1 = voice.mp3
    # 2..n+1 = slide PNGs (looped for seg_dur each)
    inputs = [
        "-stream_loop", "-1", "-i", HOST_VIDEO,
        "-i", audio_path,
    ]
    for sp in slide_paths:
        inputs.extend(["-loop", "1", "-t", f"{seg_dur:.2f}", "-i", sp])

    filter_parts = [
        # Prepare host video at exact 1080x1920
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,format=yuv420p[host]"
    ]

    # Convert each slide PNG to RGBA stream for smooth alpha crossfade
    for i in range(n):
        filter_parts.append(f"[{i + 2}:v]fps=30,format=rgba,setpts=PTS-STARTPTS[s{i}]")

    # Chain smooth fade transitions across the slides
    prev = "s0"
    for i in range(1, n):
        offset = max(0.1, i * (seg_dur - fade_dur))
        out_label = f"xf{i}"
        filter_parts.append(
            f"[{prev}][s{i}]xfade=transition=fade:duration={fade_dur:.2f}:offset={offset:.2f}[{out_label}]"
        )
        prev = out_label

    # Overlay the smooth slide deck onto the upper half of host.mp4
    filter_parts.append(f"[host][{prev}]overlay=x=0:y=110:shortest=1[comp]")

    has_subs = os.path.exists(srt_path) and os.path.getsize(srt_path) > 10
    if has_subs:
        filter_parts.append(
            f"[comp]subtitles={srt_path}:force_style="
            "'Fontsize=22,Bold=1,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,"
            "Outline=3,Shadow=1,Alignment=2,MarginV=190'[vout]"
        )
        v_map = "[vout]"
    else:
        v_map = "[comp]"

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", v_map,
        "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total_dur:.2f}",
        output_path,
    ]
    subprocess.check_call(cmd)

    # Save frame at 1.5s as clean vertical thumbnail
    subprocess.run([
        "ffmpeg", "-y", "-ss", "1.5", "-i", output_path,
        "-frames:v", "1", "thumbnail.jpg",
    ], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    plan = generate_short_plan()
    asyncio.run(make_voiceover_and_subs(plan["voiceover"]))

    if not os.path.exists(HOST_VIDEO):
        raise FileNotFoundError(f"Missing {HOST_VIDEO} in repository root.")

    render_host_with_slides(plan, "voice.mp3", "captions.srt", "video.mp4")
    print("Generated presenter + smooth PPT overlay Short successfully!")


if __name__ == "__main__":
    main()
