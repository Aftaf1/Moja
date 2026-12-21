"""Neural voiceover (edge-tts) + procedural UI SFX generator for Moja Shorts.

Reads storyboard.json, synthesizes crisp unhurried narration per beat with exact
WordBoundary timestamps (edge-tts 7.x boundary="WordBoundary"), generates subtle
procedural UI sound effects (whoosh / pop / click) with Python stdlib wave/math,
mixes everything with FFmpeg into audio_mix.mp3, and updates storyboard.json with
frame-accurate beat windows, wordTimings, captions, and sfxEvents.

Usage:
    python generate_audio.py --storyboard storyboard.json \
        --voiceover voiceover.mp3 --output audio_mix.mp3
"""

import argparse
import asyncio
import json
import math
import os
import random
import shutil
import struct
import subprocess
import tempfile
import wave


SAMPLE_RATE = 44100


def write_wav(path: str, samples):
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(clamped * 32767.0)))
        wf.writeframes(bytes(frames))


def make_whoosh_wav(path: str, duration: float = 0.28):
    rng = random.Random(7)
    n = int(SAMPLE_RATE * duration)
    prev = 0.0
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        # Bell envelope with gentle low-pass filtered noise sweep
        env = math.sin(math.pi * u) ** 1.6
        cutoff = 0.04 + 0.22 * math.sin(math.pi * u)
        white = rng.uniform(-1.0, 1.0)
        prev = prev + cutoff * (white - prev)
        samples.append(prev * env * 0.55)
    write_wav(path, samples)


def make_pop_wav(path: str, duration: float = 0.095):
    n = int(SAMPLE_RATE * duration)
    samples = []
    phase = 0.0
    for i in range(n):
        u = i / float(max(1, n - 1))
        freq = 320.0 + 540.0 * (u ** 0.55)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = (1.0 - u) ** 2.4 * math.sin(math.pi * min(1.0, u * 12.0))
        samples.append(math.sin(phase) * env * 0.45)
    write_wav(path, samples)


def make_click_wav(path: str, duration: float = 0.045):
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        env = math.exp(-u * 26.0)
        tone = math.sin(2.0 * math.pi * 1650.0 * i / SAMPLE_RATE)
        tone += 0.4 * math.sin(2.0 * math.pi * 3100.0 * i / SAMPLE_RATE)
        samples.append(tone * env * 0.38)
    write_wav(path, samples)


def probe_duration(path: str) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0.0
    out = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        text=True,
    ).strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


async def synthesize_beat_tts(text: str, out_mp3: str, voice: str, rate: str):
    import edge_tts

    comm = edge_tts.Communicate(
        text, voice=voice, rate=rate, boundary="WordBoundary"
    )
    words = []
    audio_bytes = bytearray()
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_bytes.extend(chunk["data"])
        elif ctype == "WordBoundary":
            start = chunk["offset"] / 1e7
            dur = max(0.06, chunk["duration"] / 1e7)
            words.append(
                {
                    "word": chunk["text"],
                    "start": round(start, 3),
                    "end": round(start + dur, 3),
                }
            )
    with open(out_mp3, "wb") as f:
        f.write(bytes(audio_bytes))
    return words


def chunk_captions_from_words(word_timings, beat_highlight: str, beat_idx: int):
    if not word_timings:
        return []
    chunks = []
    group_size = 5
    for i in range(0, len(word_timings), group_size):
        grp = word_timings[i : i + group_size]
        text = " ".join(w["word"] for w in grp)
        start = grp[0]["start"]
        end = grp[-1]["end"] + 0.14
        # Prefer the beat highlight if present in this chunk; else sharpest word
        hl = grp[0]["word"]
        clean_bh = beat_highlight.lower().strip(".,!?:;\"'()")
        for w in grp:
            cw = w["word"].lower().strip(".,!?:;\"'()")
            if clean_bh and cw == clean_bh:
                hl = w["word"]
                break
            if any(ch.isdigit() for ch in cw) or "$" in cw or "%" in cw:
                hl = w["word"]
        chunks.append(
            {
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text,
                "highlight": hl,
                "beatIndex": beat_idx,
            }
        )
    return chunks


def estimate_word_timings(text: str, start_sec: float, duration: float):
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    per = duration / float(len(words))
    out = []
    for i, w in enumerate(words):
        s = start_sec + i * per
        out.append({"word": w, "start": round(s, 3), "end": round(s + per * 0.9, 3)})
    return out


def mix_audio_with_ffmpeg(
    beat_clips,
    sfx_events,
    sfx_paths,
    total_duration: float,
    voiceover_out: str,
    mixed_out: str,
):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; cannot mix audio.")

    # 1. Build clean voiceover.mp3 track with exact beat start delays
    vo_inputs = ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    vo_filters = []
    vo_labels = ["[0:a]"]
    idx = 1
    for path, start_sec in beat_clips:
        if not path or not os.path.exists(path):
            continue
        delay_ms = max(0, int(round(start_sec * 1000)))
        vo_inputs.extend(["-i", path])
        vo_filters.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms},volume=1.0[b{idx}]")
        vo_labels.append(f"[b{idx}]")
        idx += 1

    vo_filters.append(
        f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[voout]"
    )
    cmd_vo = [
        ffmpeg,
        "-y",
        *vo_inputs,
        "-filter_complex",
        ";".join(vo_filters),
        "-map",
        "[voout]",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        voiceover_out,
    ]
    subprocess.run(cmd_vo, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 2. Mix subtle UI SFX beneath voiceover into audio_mix.mp3
    mix_inputs = ["-i", voiceover_out]
    mix_filters = []
    mix_labels = ["[0:a]"]
    sidx = 1
    vol_map = {"whoosh": 0.22, "pop": 0.24, "click": 0.28}
    for ev in sfx_events:
        spath = sfx_paths.get(ev["type"])
        if not spath or not os.path.exists(spath):
            continue
        delay_ms = max(0, int(round(ev["timeSec"] * 1000)))
        vol = vol_map.get(ev["type"], 0.2)
        mix_inputs.extend(["-i", spath])
        mix_filters.append(f"[{sidx}:a]adelay={delay_ms}|{delay_ms},volume={vol}[s{sidx}]")
        mix_labels.append(f"[s{sidx}]")
        sidx += 1

    mix_filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"aformat=sample_rates=44100:channel_layouts=stereo[mixout]"
    )
    cmd_mix = [
        ffmpeg,
        "-y",
        *mix_inputs,
        "-filter_complex",
        ";".join(mix_filters),
        "-map",
        "[mixout]",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-t",
        f"{total_duration:.3f}",
        mixed_out,
    ]
    subprocess.run(cmd_mix, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description="Generate voiceover + UI SFX audio.")
    parser.add_argument("--storyboard", default="storyboard.json", help="Storyboard JSON path")
    parser.add_argument("--voiceover", default="voiceover.mp3", help="Voiceover MP3 output")
    parser.add_argument("--output", default="audio_mix.mp3", help="Mixed MP3 output")
    parser.add_argument("--voice", default="", help="Optional edge-tts voice override")
    parser.add_argument("--rate", default="", help="Optional edge-tts rate override")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        plan = json.load(f)

    voice = args.voice or plan.get("voice") or "en-US-AndrewMultilingualNeural"
    rate = args.rate or plan.get("voiceRate") or "-8%"

    tmpdir = tempfile.mkdtemp(prefix="moja_audio_")
    try:
        sfx_paths = {
            "whoosh": os.path.join(tmpdir, "whoosh.wav"),
            "pop": os.path.join(tmpdir, "pop.wav"),
            "click": os.path.join(tmpdir, "click.wav"),
        }
        make_whoosh_wav(sfx_paths["whoosh"])
        make_pop_wav(sfx_paths["pop"])
        make_click_wav(sfx_paths["click"])

        cursor = 0.40  # gentle lead-in silence
        pause_between = 0.45
        beat_clips = []
        all_words = []
        all_captions = []
        sfx_events = []
        used_tts = False

        for beat in plan["beats"]:
            idx = beat["index"]
            mp3_path = os.path.join(tmpdir, f"beat_{idx}.mp3")
            text = beat["narration"]

            words_local = []
            dur = 0.0
            fallback_voices = [voice, "en-US-GuyNeural", "en-US-AriaNeural"]
            for attempt, try_voice in enumerate(fallback_voices, start=1):
                try:
                    words_local = asyncio.run(
                        synthesize_beat_tts(text, mp3_path, try_voice, rate)
                    )
                    dur = probe_duration(mp3_path)
                    if dur > 0.2:
                        used_tts = True
                        break
                except Exception as exc:
                    print(
                        f"WARN: edge-tts attempt {attempt} ({try_voice}) failed for beat {idx}: {exc}"
                    )
                    import time as _t
                    _t.sleep(0.8 * attempt)

            if dur <= 0.2:
                # Offline fallback: estimate timing without crashing
                dur = max(3.6, len(text.split()) * 0.42)
                words_global = estimate_word_timings(text, cursor, dur - 0.15)
                beat_clips.append((None, cursor))
            else:
                words_global = [
                    {
                        "word": w["word"],
                        "start": round(cursor + w["start"], 3),
                        "end": round(cursor + w["end"], 3),
                        "beatIndex": idx,
                    }
                    for w in words_local
                ]
                beat_clips.append((mp3_path, cursor))

            for w in words_global:
                w.setdefault("beatIndex", idx)
            all_words.extend(words_global)

            beat["startSec"] = round(cursor, 3)
            beat["endSec"] = round(cursor + dur + 0.18, 3)
            all_captions.extend(
                chunk_captions_from_words(words_global, beat.get("highlight", ""), idx)
            )

            # Sync subtle UI SFX to beat transitions & interactions
            sfx_events.append({"type": "whoosh", "timeSec": round(max(0.0, cursor - 0.14), 3)})
            if beat["module"] == "browser_window":
                sfx_events.append({"type": "click", "timeSec": round(cursor + min(1.85, dur * 0.55), 3)})
            else:
                sfx_events.append({"type": "pop", "timeSec": round(cursor + 0.18, 3)})

            cursor = beat["endSec"] + pause_between

        total_duration = round(cursor + 0.55, 2)
        plan["durationSeconds"] = total_duration
        plan["wordTimings"] = all_words
        plan["captions"] = all_captions
        plan["sfxEvents"] = sfx_events
        plan["audioFile"] = os.path.basename(args.output)
        plan["ttsEnabled"] = used_tts

        vo_abs = os.path.abspath(args.voiceover)
        mix_abs = os.path.abspath(args.output)
        mix_audio_with_ffmpeg(beat_clips, sfx_events, sfx_paths, total_duration, vo_abs, mix_abs)

        with open(args.storyboard, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)

        print(
            f"Audio ready: tts={used_tts} words={len(all_words)} sfx={len(sfx_events)} "
            f"duration={total_duration}s -> {mix_abs}"
        )
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
