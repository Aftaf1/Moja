"""Neural voiceover (edge-tts) + script-synced SFX + auto-ducked ambient bed.

Reads storyboard.json, synthesizes crisp, tight-paced narration per beat with exact
WordBoundary timestamps (edge-tts 7.x boundary="WordBoundary"), generates/reuses the
10 procedural WAV assets in remotion/public/sfx/, synthesizes a subtle theme-matched
ambient electronic/tech music bed that auto-ducks under speech via FFmpeg sidechain
compression, and writes frame-accurate beat windows, wordTimings, captions, and
detailed sfxEvents back into storyboard.json.

Usage:
    python generate_audio.py --storyboard storyboard.json \
        --voiceover voiceover.mp3 --output audio_mix.mp3
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import tempfile

from generate_sfx import ensure_sfx_library, make_ambient_bed_wav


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
        return [], []
    trivial = {
        "a", "an", "the", "of", "in", "on", "at", "to", "for", "and", "or",
        "by", "is", "it", "as", "be", "that", "this", "with", "from", "was",
    }
    chunks = []
    snap_times = []
    group_size = 4
    for i in range(0, len(word_timings), group_size):
        grp = word_timings[i : i + group_size]
        text = " ".join(w["word"] for w in grp)
        start = grp[0]["start"]
        end = grp[-1]["end"] + 0.08
        # Default to longest non-trivial word in the chunk (never 'an'/'the')
        content_words = [
            w for w in grp
            if w["word"].lower().strip(".,!?:;\"'()") not in trivial
        ]
        fallback_w = max(content_words or grp, key=lambda x: len(x["word"]))
        hl = fallback_w["word"]
        hl_time = fallback_w["start"]
        clean_bh = beat_highlight.lower().strip(".,!?:;\"'()")
        for w in grp:
            cw = w["word"].lower().strip(".,!?:;\"'()")
            if clean_bh and cw == clean_bh:
                hl = w["word"]
                hl_time = w["start"]
                break
            if any(ch.isdigit() for ch in cw) or "$" in cw or "%" in cw:
                hl = w["word"]
                hl_time = w["start"]
        chunks.append(
            {
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text,
                "highlight": hl,
                "beatIndex": beat_idx,
            }
        )
        snap_times.append(round(hl_time, 3))
    return chunks, snap_times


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
    ambient_wav_path: str,
    total_duration: float,
    voiceover_out: str,
    mixed_out: str,
):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; cannot mix audio.")

    # 1. Build clean normalized voiceover.mp3 track with exact beat start delays
    vo_inputs = ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
    vo_filters = []
    vo_labels = ["[0:a]"]
    idx = 1
    for path, start_sec in beat_clips:
        if not path or not os.path.exists(path):
            continue
        delay_ms = max(0, int(round(start_sec * 1000)))
        vo_inputs.extend(["-i", path])
        # Trim tiny leading/trailing dead air per beat clip for punchy pacing
        vo_filters.append(
            f"[{idx}:a]silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,"
            f"adelay={delay_ms}|{delay_ms},volume=1.0[b{idx}]"
        )
        vo_labels.append(f"[b{idx}]")
        idx += 1

    vo_filters.append(
        f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-15:TP=-1.5:LRA=9[voout]"
    )
    subprocess.run(
        [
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
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Mix voiceover + auto-ducked ambient tech bed (-24dB base, ducked when speaking)
    #    + script-synced SFX (-18dB to -14dB under voiceover)
    mix_inputs = ["-i", voiceover_out, "-i", ambient_wav_path]
    # Split voiceover for sidechain key + main output
    mix_filters = [
        "[0:a]asplit=2[vo_main][vo_sc]",
        "[1:a]volume=-22dB[bed_raw]",
        "[bed_raw][vo_sc]sidechaincompress=threshold=0.03:ratio=5:attack=45:release=320:makeup=1[bed_duck]",
    ]
    mix_labels = ["[vo_main]", "[bed_duck]"]

    sidx = 2
    for ev in sfx_events:
        stype = ev["type"]
        spath = sfx_paths.get(stype)
        if not spath or not os.path.exists(spath):
            continue
        delay_ms = max(0, int(round(ev["timeSec"] * 1000)))
        vol_db = float(ev.get("volumeDb", -16.0))
        mix_inputs.extend(["-i", spath])
        mix_filters.append(
            f"[{sidx}:a]adelay={delay_ms}|{delay_ms},volume={vol_db:.1f}dB[s{sidx}]"
        )
        mix_labels.append(f"[s{sidx}]")
        sidx += 1

    mix_filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"alimiter=limit=0.95,aformat=sample_rates=44100:channel_layouts=stereo[mixout]"
    )
    subprocess.run(
        [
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
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def pick_hook_sfx(hook_style: str, theme: str) -> str:
    if theme == "safety_policy" or hook_style in ("curiosity_twist", "in_medias_res"):
        return "rise_tension"
    if hook_style == "stat_shock" or theme == "benchmarks_funding":
        return "bass_hit"
    return "pop_crisp"


def main():
    parser = argparse.ArgumentParser(description="Generate voiceover + synced SFX + ambient bed.")
    parser.add_argument("--storyboard", default="storyboard.json", help="Storyboard JSON path")
    parser.add_argument("--voiceover", default="voiceover.mp3", help="Voiceover MP3 output")
    parser.add_argument("--output", default="audio_mix.mp3", help="Mixed MP3 output")
    parser.add_argument("--sfx-dir", default="remotion/public/sfx", help="Directory for SFX WAV files")
    parser.add_argument("--voice", default="", help="Optional edge-tts voice override")
    parser.add_argument("--rate", default="", help="Optional edge-tts rate override")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        plan = json.load(f)

    voice = args.voice or plan.get("voice") or "en-US-AndrewMultilingualNeural"
    rate = args.rate or plan.get("voiceRate") or "-2%"
    theme = plan.get("theme") or "dev_tools"
    hook_style = plan.get("hookStyle") or "direct_question"

    sfx_paths = ensure_sfx_library(args.sfx_dir)

    tmpdir = tempfile.mkdtemp(prefix="moja_audio_")
    try:
        cursor = 0.06  # instant Frame-1 hook start
        pause_between = 0.14  # tight, zero dead-air transitions
        beat_clips = []
        all_words = []
        all_captions = []
        sfx_events = []
        used_tts = False

        # Frame-1 audio hook cue at 0.0s–0.3s
        hook_sfx = pick_hook_sfx(hook_style, theme)
        sfx_events.append(
            {
                "type": hook_sfx,
                "file": f"sfx/{hook_sfx}.wav",
                "timeSec": 0.02,
                "volumeDb": -15.5,
                "reason": f"hook_{hook_style}",
            }
        )

        total_beats = len(plan["beats"])
        for b_i, beat in enumerate(plan["beats"]):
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
                dur = max(2.2, len(text.split()) * 0.34)
                words_global = estimate_word_timings(text, cursor, dur - 0.10)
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
            # Tighter beat end for crisp 18–23s pacing
            beat["endSec"] = round(cursor + dur + 0.06, 3)
            b_caps, snap_times = chunk_captions_from_words(
                words_global, beat.get("highlight", ""), idx
            )
            all_captions.extend(b_caps)

            # Transition SFX on Beat 2+
            if b_i > 0:
                trans = beat.get("transition", "whip_slide")
                whoosh = "whoosh_soft" if trans == "blur_swap" else "whoosh_fast"
                sfx_events.append(
                    {
                        "type": whoosh,
                        "file": f"sfx/{whoosh}.wav",
                        "timeSec": round(max(0.0, cursor - 0.10), 3),
                        "volumeDb": -17.0,
                        "reason": f"transition_{trans}",
                    }
                )

            # Module-specific synced interaction SFX
            mod = beat["module"]
            if mod == "browser_window":
                sfx_events.append(
                    {
                        "type": "mouse_click",
                        "file": "sfx/mouse_click.wav",
                        "timeSec": round(cursor + min(1.35, dur * 0.52), 3),
                        "volumeDb": -14.5,
                        "reason": "browser_cta_click",
                    }
                )
            elif mod == "terminal_diff":
                sfx_events.append(
                    {
                        "type": "key_type",
                        "file": "sfx/key_type.wav",
                        "timeSec": round(cursor + 0.12, 3),
                        "volumeDb": -16.5,
                        "reason": "terminal_typing",
                    }
                )
            elif mod == "comparison_cards":
                sfx_events.append(
                    {
                        "type": "bass_hit",
                        "file": "sfx/bass_hit.wav",
                        "timeSec": round(cursor + 0.25, 3),
                        "volumeDb": -15.5,
                        "reason": "stat_comparison_reveal",
                    }
                )
            elif mod == "quote_debate" or (theme == "safety_policy" and b_i == 1):
                sfx_events.append(
                    {
                        "type": "alert_ping",
                        "file": "sfx/alert_ping.wav",
                        "timeSec": round(cursor + 0.18, 3),
                        "volumeDb": -17.0,
                        "reason": "tension_alert_ping",
                    }
                )
            elif b_i > 0:
                sfx_events.append(
                    {
                        "type": "pop_crisp",
                        "file": "sfx/pop_crisp.wav",
                        "timeSec": round(cursor + 0.14, 3),
                        "volumeDb": -16.5,
                        "reason": f"{mod}_pop",
                    }
                )

            # Subtle selection-box keyword snap tick (max 1 per beat to stay tasteful)
            if snap_times and b_i < total_beats - 1:
                st = snap_times[0]
                if st > cursor + 0.35:
                    sfx_events.append(
                        {
                            "type": "tick_soft",
                            "file": "sfx/tick_soft.wav",
                            "timeSec": st,
                            "volumeDb": -18.5,
                            "reason": "caption_highlight_snap",
                        }
                    )

            # Final payoff chime on the last beat
            if b_i == total_beats - 1:
                sfx_events.append(
                    {
                        "type": "chime_payoff",
                        "file": "sfx/chime_payoff.wav",
                        "timeSec": round(max(cursor + 0.2, beat["endSec"] - 0.55), 3),
                        "volumeDb": -16.0,
                        "reason": "final_takeaway_chime",
                    }
                )

            # Zero pause between hook (beat 0) and beat 1 for snappy handoff!
            gap = 0.04 if b_i == 0 else pause_between
            cursor = beat["endSec"] + gap

        total_duration = round(cursor + 0.35, 2)
        plan["durationSeconds"] = total_duration
        plan["wordTimings"] = all_words
        plan["captions"] = all_captions
        plan["sfxEvents"] = sfx_events
        plan["ambientBed"] = {
            "theme": theme,
            "baseDb": -22.0,
            "sidechainDucked": True,
        }
        plan["audioFile"] = os.path.basename(args.output)
        plan["ttsEnabled"] = used_tts

        ambient_wav = os.path.join(tmpdir, "ambient_bed.wav")
        make_ambient_bed_wav(ambient_wav, total_duration + 0.5, theme=theme)

        vo_abs = os.path.abspath(args.voiceover)
        mix_abs = os.path.abspath(args.output)
        mix_audio_with_ffmpeg(
            beat_clips,
            sfx_events,
            sfx_paths,
            ambient_wav,
            total_duration,
            vo_abs,
            mix_abs,
        )

        with open(args.storyboard, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)

        print(
            f"Audio ready: tts={used_tts} theme={theme} hook={hook_sfx} "
            f"words={len(all_words)} sfx={len(sfx_events)} duration={total_duration}s -> {mix_abs}"
        )
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
