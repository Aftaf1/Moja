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
from PIL import Image, ImageDraw, ImageFont, ImageFilter

MODELS_TO_TRY = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
]

THEMES = [
    {"accent": (0, 212, 255), "card_bg": (12, 18, 30, 230), "border": (0, 212, 255, 235), "glow": (0, 212, 255, 40)},
    {"accent": (168, 85, 247), "card_bg": (18, 12, 32, 230), "border": (168, 85, 247, 235), "glow": (168, 85, 247, 40)},
    {"accent": (52, 211, 153), "card_bg": (10, 24, 24, 230), "border": (52, 211, 153, 235), "glow": (52, 211, 153, 40)},
    {"accent": (251, 146, 60), "card_bg": (26, 16, 14, 230), "border": (251, 146, 60, 235), "glow": (251, 146, 60, 40)},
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
    {{"tag": "HOOK", "stat": "SHORT BIG TEXT", "headline": "Punchy 5-8 word statement", "sub": "Short 1-line detail under 10 words"}},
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


def render_slide_layers(card: dict, top_banner: str, theme: dict, step_idx: int, total: int, prefix: str):
    """Creates 4 separate transparent RGBA PNG layers with glassmorphic glows and premium styling."""
    W, H = 1080, 760
    accent = theme["accent"]

    f_banner = load_font(28, bold=True)
    f_tag = load_font(24, bold=True)
    f_stat = load_font(72, bold=True)
    f_head = load_font(46, bold=True)
    f_sub = load_font(30, bold=False)

    cx0, cy0, cx1, cy1 = 56, 108, W - 56, 690

    # Layer 1: Top banner + glass card container + glow
    l1 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(l1)
    
    # Outer glass shadow/glow
    d1.rounded_rectangle(
        [cx0 - 6, cy0 - 6, cx1 + 6, cy1 + 6],
        radius=38,
        fill=(0, 0, 0, 0),
        outline=theme["glow"],
        width=6,
    )
    
    banner_text = (top_banner or "AI BREAKDOWN").upper()
    bw = d1.textlength(banner_text, font=f_banner)
    px0 = (W - bw) / 2 - 34
    px1 = (W + bw) / 2 + 34
    d1.rounded_rectangle([px0, 14, px1, 78], radius=32, fill=accent + (245,))
    d1.text((W / 2, 46), banner_text, font=f_banner, fill=(10, 14, 22, 255), anchor="mm")
    d1.rounded_rectangle(
        [cx0, cy0, cx1, cy1],
        radius=34,
        fill=theme["card_bg"],
        outline=theme["border"],
        width=4,
    )
    l1_path = f"{prefix}_l1.png"
    l1.save(l1_path, "PNG")

    # Layer 2: Tag pill + counter + big stat + divider
    l2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(l2)
    tag_text = card.get("tag", f"SLIDE {step_idx}").upper()
    tw = d2.textlength(tag_text, font=f_tag)
    d2.rounded_rectangle(
        [cx0 + 40, cy0 + 36, cx0 + 40 + tw + 38, cy0 + 88],
        radius=20,
        fill=(10, 14, 22, 235),
        outline=accent + (225,),
        width=2,
    )
    d2.text((cx0 + 59 + tw / 2, cy0 + 62), tag_text, font=f_tag, fill=accent + (255,), anchor="mm")
    d2.text((cx1 - 48, cy0 + 62), f"{step_idx} / {total}", font=f_tag, fill=(185, 200, 220, 225), anchor="rm")

    stat_text = str(card.get("stat", "AI UPDATE")).upper()
    if len(stat_text) > 13:
        f_stat = load_font(52, bold=True)
    d2.text((W / 2, cy0 + 185), stat_text, font=f_stat, fill=accent + (255,), anchor="mm")
    d2.line([(cx0 + 68, cy0 + 252), (cx1 - 68, cy0 + 252)], fill=(255, 255, 255, 75), width=2)
    l2_path = f"{prefix}_l2.png"
    l2.save(l2_path, "PNG")

    # Layer 3: Main headline
    l3 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d3 = ImageDraw.Draw(l3)
    head_lines = textwrap.wrap(card.get("headline", ""), width=26)[:3]
    hy = cy0 + 322
    for line in head_lines:
        d3.text((W / 2, hy), line, font=f_head, fill=(255, 255, 255, 255), anchor="mm")
        hy += 60
    l3_path = f"{prefix}_l3.png"
    l3.save(l3_path, "PNG")

    # Layer 4: Supporting caption + progress dots
    l4 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d4 = ImageDraw.Draw(l4)
    sub_lines = textwrap.wrap(card.get("sub", ""), width=38)[:2]
    sy = cy1 - 82
    for line in sub_lines:
        d4.text((W / 2, sy), line, font=f_sub, fill=(205, 216, 232, 240), anchor="mm")
        sy += 38

    dot_gap = 36
    start_x = W / 2 - ((total - 1) * dot_gap) / 2
    for i in range(total):
        dx = start_x + i * dot_gap
        if i == step_idx - 1:
            d4.ellipse([dx - 9, 728 - 9, dx + 9, 728 + 9], fill=accent + (255,))
        else:
            d4.ellipse([dx - 6, 728 - 6, dx + 6, 728 + 6], fill=(150, 165, 185, 155))
    l4_path = f"{prefix}_l4.png"
    l4.save(l4_path, "PNG")

    return [l1_path, l2_path, l3_path, l4_path]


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


def build_animated_slide_clip(layer_paths: list, seg_dur: float, out_mp4: str):
    """Animates 4 RGBA layers with cubic ease-out slide-in + smooth scale & fade."""
    fade_out_start = max(0.6, seg_dur - 0.38)
    delays = [0.0, 0.22, 0.48, 0.78]
    anim_dur = 0.45

    inputs = ["-f", "lavfi", "-t", f"{seg_dur:.2f}", "-i", "color=c=black@0.0:s=1080x760:r=30"]
    for lp in layer_paths:
        inputs.extend(["-loop", "1", "-t", f"{seg_dur:.2f}", "-i", lp])

    filters = ["[0:v]format=rgba[base0]"]
    prev = "base0"
    for i, st in enumerate(delays):
        inp_idx = i + 1
        lbl = f"la{i}"
        out = f"base{i + 1}"

        p_in = f"min(1,max(0,(t-{st:.2f})/{anim_dur:.2f}))"
        ease_in = f"(1-pow(1-{p_in},3))"
        y_expr = f"if(lt(t,{st:.2f}),56,if(lt(t,{fade_out_start:.2f}),56*(1-{ease_in}),-24*pow(min(1,(t-{fade_out_start:.2f})/0.38),2)))"

        filters.append(
            f"[{inp_idx}:v]format=rgba,"
            f"fade=t=in:st={st:.2f}:d={anim_dur:.2f}:alpha=1,"
            f"fade=t=out:st={fade_out_start:.2f}:d=0.38:alpha=1[{lbl}]"
        )
        filters.append(f"[{prev}][{lbl}]overlay=x=0:y='{y_expr}':format=auto[{out}]")
        prev = out

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", f"[{prev}]",
        "-c:v", "qtrle",
        "-t", f"{seg_dur:.2f}",
        out_mp4,
    ]
    subprocess.check_call(cmd)


def render_host_with_slides(plan: dict, audio_path: str, srt_path: str, output_path: str):
    theme = random.choice(THEMES)
    cards = plan.get("cards", [])[:4]
    while len(cards) < 4:
        cards.append({"tag": "AI UPDATE", "stat": "LIVE", "headline": plan.get("title", "AI News"), "sub": ""})

    total_dur = get_audio_duration(audio_path)
    n = len(cards)
    seg_dur = total_dur / n

    slide_movs = []
    for idx, card in enumerate(cards, start=1):
        prefix = f"slide_{idx}"
        layers = render_slide_layers(card, plan.get("top_banner", "AI BREAKDOWN"), theme, idx, n, prefix)
        mov_path = f"{prefix}_anim.mov"
        build_animated_slide_clip(layers, seg_dur, mov_path)
        slide_movs.append(mov_path)

    with open("slides_concat.txt", "w", encoding="utf-8") as f:
        for mp in slide_movs:
            f.write(f"file '{mp}'\n")

    subprocess.check_call([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "slides_concat.txt",
        "-c", "copy", "full_deck.mov",
    ])

    # Video Enhancement:
    # 1. scale, crop, conform FPS
    # 2. unsharp (crisper details, 5:5:0.6)
    # 3. eq (boost saturation, subtle contrast enhancement)
    # 4. mosaic pixelation: covers watermark at top-right (x=840:y=30, w=210:h=60)
    filter_parts = [
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,"
        "unsharp=5:5:0.6:5:5:0.0,eq=contrast=1.06:saturation=1.12[host_enhanced]",
        
        # Create a pixelated mosaic patch on the watermark region (top-right area x=840, y=30, w=210, h=60)
        "[host_enhanced]crop=210:60:840:30,scale=21:6:flags=neighbor,scale=210:60:flags=neighbor[mosaic_patch]",
        "[host_enhanced][mosaic_patch]overlay=x=840:y=30[host_censored]",
        
        "[host_censored][2:v]overlay=x=0:y=80:shortest=1[comp]",
    ]

    has_subs = os.path.exists(srt_path) and os.path.getsize(srt_path) > 10
    if has_subs:
        filter_parts.append(
            f"[comp]subtitles={srt_path}:force_style="
            "'Fontsize=16,Bold=1,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,"
            "Outline=3,Shadow=1,Alignment=2,MarginV=140'[vout]"
        )
        v_map = "[vout]"
    else:
        v_map = "[comp]"

    subprocess.check_call([
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", HOST_VIDEO,
        "-i", audio_path,
        "-i", "full_deck.mov",
        "-filter_complex", ";".join(filter_parts),
        "-map", v_map,
        "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total_dur:.2f}",
        output_path,
    ])

    subprocess.run([
        "ffmpeg", "-y", "-ss", "2.0", "-i", output_path,
        "-frames:v", "1", "thumbnail.jpg",
    ], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    plan = generate_short_plan()
    asyncio.run(make_voiceover_and_subs(plan["voiceover"]))

    if not os.path.exists(HOST_VIDEO):
        raise FileNotFoundError(f"Missing {HOST_VIDEO} in repository root.")

    render_host_with_slides(plan, "voice.mp3", "captions.srt", "video.mp4")
    print("Generated enhanced multi-layer Short with watermark mosaic successfully!")


if __name__ == "__main__":
    main()
