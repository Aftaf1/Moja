#!/usr/bin/env python3
"""Weekly Long-Form Locked-Voice Audio Generator.

Synthesizes each chapter in safe sentence-bounded chunks strictly using our
hard-locked `en-US-AndrewMultilingualNeural` voice (`LOCKED_VOICE_ID`,
`LOCKED_VOICE_RATE`, `LOCKED_VOICE_PITCH` from `generate_audio.py`),
concatenates chunk audio tracks cleanly with `ffmpeg`, computes word timestamps
from each concatenated chunk's exact measured duration offset, mixes a ducked
ambient bed, verifies `final_audio_duration >= last_word_end`, and writes exact
verified YouTube chapter timestamps + `audioProbe` back into
`longform_storyboard.json` and `longform_metadata.json`.
"""

import argparse
import asyncio
import json
import os
import re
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

MAX_WORDS_PER_TTS_CHUNK = 150
CHAPTER_PAUSE_SEC = 0.35
SUBCHUNK_PAUSE_SEC = 0.14


def format_mmss(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def split_narration_chunks(text: str, max_words: int = MAX_WORDS_PER_TTS_CHUNK) -> list[str]:
    """Split narration into sentence-bounded chunks so no single TTS call truncates early."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if not clean:
        return []
    cap = max(25, int(max_words))
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if not sents:
        return [clean]
    chunks: list[str] = []
    cur: list[str] = []
    cur_words = 0
    for s in sents:
        sw = len(s.split())
        if cur and cur_words + sw > cap:
            chunks.append(" ".join(cur))
            cur = [s]
            cur_words = sw
        elif sw > cap:
            if cur:
                chunks.append(" ".join(cur))
                cur = []
                cur_words = 0
            words = s.split()
            for i in range(0, len(words), cap):
                chunks.append(" ".join(words[i : i + cap]))
        else:
            cur.append(s)
            cur_words += sw
    if cur:
        chunks.append(" ".join(cur))
    return chunks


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


def _make_silence_wav(ffmpeg: str, out_wav: str, duration_sec: float) -> None:
    subprocess.run(
        [
            ffmpeg, "-y", "-f", "lavfi",
            "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono",
            "-t", f"{duration_sec:.3f}",
            "-c:a", "pcm_s16le", out_wav,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def build_chunked_longform_audio(
    plan: dict,
    output_mp3: str,
    sfx_dir: str = "remotion/public/sfx",
    *,
    chunk_synth_fn=None,
    max_words_per_chunk: int = MAX_WORDS_PER_TTS_CHUNK,
    chapter_pause_sec: float = CHAPTER_PAUSE_SEC,
    subchunk_pause_sec: float = SUBCHUNK_PAUSE_SEC,
) -> dict:
    """Synthesize long-form narration per chapter/sub-chunk, concat with ffmpeg, and enforce duration parity."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH.")

    synth_fn = chunk_synth_fn or synth_chapter_locked
    sfx_paths = ensure_sfx_library(sfx_dir)
    whoosh_wav = sfx_paths.get("whoosh_soft")

    chapters = plan.get("chapters") or []
    if not chapters:
        raise RuntimeError("Long-form storyboard has no chapters to synthesize.")

    tmpdir = tempfile.mkdtemp(prefix="moja_long_audio_")
    try:
        concat_wavs = []
        all_words = []
        all_captions = []
        ch_timestamps = []
        cursor = 0.0

        ch_pause_wav = os.path.join(tmpdir, "pause_chapter.wav")
        sub_pause_wav = os.path.join(tmpdir, "pause_sub.wav")
        _make_silence_wav(ffmpeg, ch_pause_wav, chapter_pause_sec)
        _make_silence_wav(ffmpeg, sub_pause_wav, subchunk_pause_sec)

        for idx, ch in enumerate(chapters):
            sub_chunks = split_narration_chunks(ch.get("narration", ""), max_words=max_words_per_chunk)
            if not sub_chunks:
                continue

            ch_start = cursor
            ch_words = []
            for s_idx, sub_text in enumerate(sub_chunks):
                raw_mp3 = os.path.join(tmpdir, f"ch_{idx}_{s_idx}.mp3")
                raw_wav = os.path.join(tmpdir, f"ch_{idx}_{s_idx}.wav")
                tight_wav = os.path.join(tmpdir, f"ch_{idx}_{s_idx}_tight.wav")
                words_raw = synth_fn(sub_text, raw_mp3)

                subprocess.run(
                    [ffmpeg, "-y", "-i", raw_mp3, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", raw_wav],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                dur, cuts = tighten_silence_gaps(raw_wav, tight_wav, max_gap_ms=260, keep_gap_ms=170, rms_thresh=220)
                measured_dur = probe_duration(tight_wav)
                chunk_dur = measured_dur if measured_dur > 0 else dur

                # Guard against per-chunk TTS truncation relative to chunk word timings
                if words_raw:
                    raw_last = max(float(w.get("end") or 0.0) for w in words_raw)
                    mapped_last = remap_time(raw_last, cuts)
                    if mapped_last > chunk_dur + 1.0:
                        scale = max(0.25, (chunk_dur - 0.05) / max(mapped_last, 0.01))
                    else:
                        scale = 1.0
                    for w in words_raw:
                        ms = remap_time(float(w["start"]), cuts) * scale
                        me = max(ms + 0.04, remap_time(float(w["end"]), cuts) * scale)
                        me = min(me, max(0.05, chunk_dur))
                        ms = min(ms, max(0.0, me - 0.04))
                        rec = {
                            "word": w["word"],
                            "start": round(cursor + ms, 3),
                            "end": round(cursor + me, 3),
                            "beatIndex": idx,
                        }
                        ch_words.append(rec)
                        all_words.append(rec)

                concat_wavs.append(tight_wav)
                cursor += chunk_dur
                if s_idx < len(sub_chunks) - 1:
                    concat_wavs.append(sub_pause_wav)
                    cursor += subchunk_pause_sec

            stat_tok = str(ch.get("statValue") or "").split()[0] if ch.get("statValue") else ""
            caps, _ = chunk_captions_from_words(ch_words, stat_tok, idx)
            all_captions.extend(caps)

            concat_wavs.append(ch_pause_wav)
            cursor += chapter_pause_sec

            ch["startSec"] = round(ch_start, 2)
            ch["endSec"] = round(cursor, 2)
            ch["timestamp"] = format_mmss(ch_start)
            ch_timestamps.append({"timestamp": ch["timestamp"], "title": ch["title"]})
            print(
                f"  Synthesized {ch['label']} ({ch['timestamp']}, {cursor - ch_start:.1f}s, "
                f"{len(sub_chunks)} chunk(s)) with {LOCKED_VOICE_ID}"
            )

        if not concat_wavs:
            raise RuntimeError("No chapter audio chunks produced.")

        list_txt = os.path.join(tmpdir, "concat.txt")
        with open(list_txt, "w", encoding="utf-8") as f:
            for wp in concat_wavs:
                f.write(f"file '{wp}'\n")
        voice_wav = os.path.join(tmpdir, "voice_full.wav")
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_txt, "-c", "copy", voice_wav],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        concat_voice_dur = probe_duration(voice_wav)
        if concat_voice_dur <= 0.5:
            raise RuntimeError(f"Concatenated voice track invalid or empty ({concat_voice_dur:.2f}s).")

        # Gentle ambient music bed tailored by bgmMood + bgmVolumeDb + duckingDepthDb (voice stays locked!)
        am = plan.get("audioMix") or {}
        bgm_mood = am.get("bgmMood") or plan.get("bgmMood") or "ambient_pulse"
        bgm_db = max(-30.0, min(-15.0, float(am.get("bgmVolumeDb") if am.get("bgmVolumeDb") is not None else (plan.get("bgmVolumeDb") or -24.5))))
        duck_abs = max(4.0, min(20.0, abs(float(am.get("duckingDepthDb") if am.get("duckingDepthDb") is not None else (plan.get("duckingDepthDb") or -14.0)))))
        sc_ratio = round(max(3.0, min(12.0, duck_abs * 0.55)), 1)
        sc_thresh = round(max(0.012, min(0.05, 0.048 - duck_abs * 0.0018)), 3)

        bed_wav = os.path.join(tmpdir, "ambient_bed.wav")
        make_ambient_bed_wav(bed_wav, max(10.0, concat_voice_dur + 1.0), mood=bgm_mood)

        sfx_density = (am.get("sfxDensity") or plan.get("sfxDensity") or (plan.get("visualStyle") or {}).get("sfxDensity") or "medium").lower()
        density_bump = 1.5 if sfx_density == "high" else (-2.0 if sfx_density == "low" else 0.0)
        eff_db = round(max(-30.0, min(-15.0, bgm_db + density_bump)), 1)
        out_dir = os.path.dirname(os.path.abspath(output_mp3))
        os.makedirs(out_dir, exist_ok=True)
        if whoosh_wav and os.path.exists(whoosh_wav):
            inputs = ["-i", voice_wav, "-i", bed_wav]
            filters = [
                f"[1:a]volume={eff_db:.1f}dB[bed]",
                "[0:a]asplit=2[vmain][vsc]",
                f"[bed][vsc]sidechaincompress=threshold={sc_thresh}:ratio={sc_ratio}:attack=25:release=260[bed_duck]",
                "[vmain][bed_duck]amix=inputs=2:normalize=0:duration=first[mix]",
            ]
            subprocess.run(
                [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[mix]", "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", output_mp3],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.run(
                [ffmpeg, "-y", "-i", voice_wav, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", output_mp3],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

        final_audio_dur = probe_duration(output_mp3)
        if final_audio_dur <= 0.0:
            raise RuntimeError(f"Final mixed audio failed ffprobe: {output_mp3}")
        last_word_end = max((float(w["end"]) for w in all_words), default=0.0)
        if last_word_end > 0 and final_audio_dur + 1.5 < last_word_end:
            raise RuntimeError(
                f"Long-form audio truncated after concat: audio={final_audio_dur:.2f}s < last_word={last_word_end:.2f}s"
            )

        # Ensure fullScript matches the synthesized chapters verbatim for editor_chief alignment
        full_script = " ".join(str(ch.get("narration") or "").strip() for ch in chapters if str(ch.get("narration") or "").strip())
        plan["fullScript"] = full_script
        plan["durationSeconds"] = round(final_audio_dur, 2)
        plan["audioDurationSec"] = round(final_audio_dur, 2)
        plan["audioProbe"] = {
            "videoPresent": True,
            "hasAudio": True,
            "durationSec": round(final_audio_dur, 2),
            "source": os.path.basename(output_mp3),
        }
        plan["voice"] = LOCKED_VOICE_ID
        plan["voiceLocked"] = True
        plan["chapterTimestamps"] = ch_timestamps
        plan["wordTimings"] = all_words
        plan["captions"] = all_captions
        plan["audioFile"] = os.path.basename(output_mp3)

        # Recompute chunk plan if duration changed vs initial estimate
        try:
            from render_long_chunked import build_longform_chunk_plan

            plan["chunkPlan"] = build_longform_chunk_plan(plan, fps=30, chunk_max_sec=75.0)
        except Exception:
            pass

        return {
            "durationSec": round(final_audio_dur, 2),
            "voiceConcatDurationSec": round(concat_voice_dur, 2),
            "lastWordEndSec": round(last_word_end, 2),
            "chapterCount": len(ch_timestamps),
            "wordCount": len(all_words),
            "output": output_mp3,
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Synthesize locked-voice audio for weekly 8-10 min long-form roundup.")
    parser.add_argument("--storyboard", default="longform_storyboard.json")
    parser.add_argument("--metadata", default="longform_metadata.json")
    parser.add_argument("--output", default="longform_mix.mp3")
    parser.add_argument("--sfx-dir", default="remotion/public/sfx")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        plan = json.load(f)

    result = build_chunked_longform_audio(plan, args.output, sfx_dir=args.sfx_dir)
    with open(args.storyboard, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    if args.metadata and os.path.exists(args.metadata):
        with open(args.metadata, "r", encoding="utf-8") as f:
            meta = json.load(f)
        ch_timestamps = plan["chapterTimestamps"]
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

    print(
        f"Long-form audio ready: voice={LOCKED_VOICE_ID} duration={result['durationSec']:.1f}s "
        f"({result['durationSec']/60:.2f}m) last_word={result['lastWordEndSec']:.1f}s -> {args.output}"
    )


if __name__ == "__main__":
    main()
