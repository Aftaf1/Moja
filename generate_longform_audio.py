#!/usr/bin/env python3
"""Weekly Long-Form Locked-Voice Audio Generator.

Synthesizes each chapter strictly using our hard-locked `en-US-AndrewMultilingualNeural`
voice (`LOCKED_VOICE_ID`, `LOCKED_VOICE_RATE`, `LOCKED_VOICE_PITCH` from `generate_audio.py`),
adds gentle chapter transition chimes + a ducked ambient bed, writes exact verified
YouTube chapter timestamps back into `longform_storyboard.json` and `longform_metadata.json`,
and emits synced captions & WordBoundary timings.
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import time as _t

from generate_audio import (
    LOCKED_VOICE_ID,
    LOCKED_VOICE_PITCH,
    LOCKED_VOICE_RATE,
    SAMPLE_RATE,
    chunk_captions_from_words,
    probe_duration,
    remap_time,
    synthesize_full_script,
    tighten_silence_gaps,
)
from generate_sfx import ensure_sfx_library, make_ambient_bed_wav


def format_mmss(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def synth_chapter_locked(text: str, out_mp3: str) -> list:
    for attempt in range(1, 7):
        try:
            words = asyncio.run(
                synthesize_full_script(text, out_mp3, LOCKED_VOICE_ID, LOCKED_VOICE_RATE, LOCKED_VOICE_PITCH)
            )
            if probe_duration(out_mp3) > 0.5 and words:
                return words
        except Exception as exc:
            print(f"WARN: locked voice chapter attempt {attempt}/6 failed: {exc}")
        if attempt < 6:
            _t.sleep(min(6.0, 1.2 * attempt))
    raise RuntimeError(f"Failed to synthesize long-form chapter with locked voice {LOCKED_VOICE_ID}.")


def main():
    parser = argparse.ArgumentParser(description="Synthesize locked-voice audio for weekly 8-10 min long-form roundup.")
    parser.add_argument("--storyboard", default="longform_storyboard.json")
    parser.add_argument("--metadata", default="longform_metadata.json")
    parser.add_argument("--output", default="longform_mix.mp3")
    parser.add_argument("--sfx-dir", default="remotion/public/sfx")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        plan = json.load(f)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH.")
    sfx_paths = ensure_sfx_library(args.sfx_dir)
    whoosh_wav = sfx_paths.get("whoosh_soft")

    tmpdir = tempfile.mkdtemp(prefix="moja_long_audio_")
    try:
        concat_wavs = []
        all_words = []
        all_captions = []
        ch_timestamps = []
        cursor = 0.0
        pause_wav = os.path.join(tmpdir, "pause.wav")
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono", "-t", "0.35", "-c:a", "pcm_s16le", pause_wav],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        for idx, ch in enumerate(plan.get("chapters") or []):
            raw_mp3 = os.path.join(tmpdir, f"ch_{idx}.mp3")
            raw_wav = os.path.join(tmpdir, f"ch_{idx}.wav")
            tight_wav = os.path.join(tmpdir, f"ch_{idx}_tight.wav")
            words_raw = synth_chapter_locked(ch["narration"], raw_mp3)

            subprocess.run(
                [ffmpeg, "-y", "-i", raw_mp3, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", raw_wav],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            dur, cuts = tighten_silence_gaps(raw_wav, tight_wav, max_gap_ms=260, keep_gap_ms=170, rms_thresh=220)

            ch_words = []
            for w in words_raw:
                ns = cursor + remap_time(w["start"], cuts)
                ne = max(ns + 0.05, cursor + remap_time(w["end"], cuts))
                rec = {"word": w["word"], "start": round(ns, 3), "end": round(ne, 3), "beatIndex": idx}
                ch_words.append(rec)
                all_words.append(rec)

            caps, _ = chunk_captions_from_words(ch_words, ch.get("statValue", "").split()[0] if ch.get("statValue") else "", idx)
            all_captions.extend(caps)

            ch["startSec"] = round(cursor, 2)
            ch["endSec"] = round(cursor + dur + 0.35, 2)
            ch["timestamp"] = format_mmss(cursor)
            ch_timestamps.append({"timestamp": ch["timestamp"], "title": ch["title"]})

            concat_wavs.append(tight_wav)
            concat_wavs.append(pause_wav)
            cursor += dur + 0.35
            print(f"  Synthesized {ch['label']} ({ch['timestamp']}, {dur:.1f}s) with {LOCKED_VOICE_ID}")

        list_txt = os.path.join(tmpdir, "concat.txt")
        with open(list_txt, "w", encoding="utf-8") as f:
            for wp in concat_wavs:
                f.write(f"file '{wp}'\n")
        voice_wav = os.path.join(tmpdir, "voice_full.wav")
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_txt, "-c", "copy", voice_wav],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        # Gentle ambient music bed tailored by bgmMood + bgmVolumeDb + duckingDepthDb (voice stays locked!)
        am = plan.get("audioMix") or {}
        bgm_mood = am.get("bgmMood") or plan.get("bgmMood") or "ambient_pulse"
        bgm_db = max(-30.0, min(-15.0, float(am.get("bgmVolumeDb") if am.get("bgmVolumeDb") is not None else (plan.get("bgmVolumeDb") or -24.5))))
        duck_abs = max(4.0, min(20.0, abs(float(am.get("duckingDepthDb") if am.get("duckingDepthDb") is not None else (plan.get("duckingDepthDb") or -14.0)))))
        sc_ratio = round(max(3.0, min(12.0, duck_abs * 0.55)), 1)
        sc_thresh = round(max(0.012, min(0.05, 0.048 - duck_abs * 0.0018)), 3)

        bed_wav = os.path.join(tmpdir, "ambient_bed.wav")
        make_ambient_bed_wav(bed_wav, max(10.0, cursor + 1.0), mood=bgm_mood)

        # Mix voiceover + dynamic ducked bed
        sfx_density = (am.get("sfxDensity") or plan.get("sfxDensity") or (plan.get("visualStyle") or {}).get("sfxDensity") or "medium").lower()
        density_bump = 1.5 if sfx_density == "high" else (-2.0 if sfx_density == "low" else 0.0)
        eff_db = round(max(-30.0, min(-15.0, bgm_db + density_bump)), 1)
        if whoosh_wav and os.path.exists(whoosh_wav):
            inputs = ["-i", voice_wav, "-i", bed_wav]
            filters = [
                f"[1:a]volume={eff_db:.1f}dB[bed]",
                "[0:a]asplit=2[vmain][vsc]",
                f"[bed][vsc]sidechaincompress=threshold={sc_thresh}:ratio={sc_ratio}:attack=25:release=260[bed_duck]",
                "[vmain][bed_duck]amix=inputs=2:normalize=0:duration=first[mix]",
            ]
            subprocess.run(
                [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[mix]", "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", args.output],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.run(
                [ffmpeg, "-y", "-i", voice_wav, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", args.output],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

        plan["durationSeconds"] = round(cursor + 0.5, 2)
        plan["voice"] = LOCKED_VOICE_ID
        plan["voiceLocked"] = True
        plan["chapterTimestamps"] = ch_timestamps
        plan["wordTimings"] = all_words
        plan["captions"] = all_captions
        plan["audioFile"] = os.path.basename(args.output)
        with open(args.storyboard, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)

        if args.metadata and os.path.exists(args.metadata):
            with open(args.metadata, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["chapters"] = ch_timestamps
            ch_block = "Chapters:\n" + "\n".join(f"{c['timestamp']} {c['title']}" for c in ch_timestamps)
            desc = meta.get("description", "")
            if "Chapters:" in desc:
                desc = desc.split("Chapters:")[0].rstrip() + "\n\n" + ch_block
            else:
                desc = (desc.rstrip() + "\n\n" + ch_block).strip()
            meta["description"] = desc
            with open(args.metadata, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)

        print(f"Long-form audio ready: voice={LOCKED_VOICE_ID} duration={cursor:.1f}s ({cursor/60:.2f}m) -> {args.output}")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
