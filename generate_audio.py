"""Single-pass continuous neural voiceover + synced SFX + auto-ducked ambient bed.

Synthesizes the ENTIRE flowing script (`fullScript`) in ONE continuous edge-tts
call (no per-beat stitching seams or pitch resets!), trims internal silence gaps
longer than 180ms while shifting every WordBoundary timestamp by the exact cut
delta, maps visual beats directly to the tightened word timestamps, and mixes
script-synced SFX + a sidechain-ducked electronic/tech ambient music bed.

Usage:
    python generate_audio.py --storyboard storyboard.json \
        --voiceover voiceover.mp3 --output audio_mix.mp3
"""

import argparse
import array
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time as _t
import wave

from generate_sfx import ensure_sfx_library, make_ambient_bed_wav

SAMPLE_RATE = 44100
LOCKED_VOICE_ID = "en-US-AndrewMultilingualNeural"
LOCKED_VOICE_RATE = "+10%"
LOCKED_VOICE_PITCH = "+4Hz"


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


async def synthesize_full_script(
    text: str, out_mp3: str, voice: str, rate: str, pitch: str
):
    import edge_tts

    comm = edge_tts.Communicate(
        text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    words = []
    audio_bytes = bytearray()
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_bytes.extend(chunk["data"])
        elif ctype == "WordBoundary":
            start = chunk["offset"] / 1e7
            dur = max(0.05, chunk["duration"] / 1e7)
            words.append(
                {
                    "word": chunk["text"],
                    "start": round(start, 4),
                    "end": round(start + dur, 4),
                }
            )
    with open(out_mp3, "wb") as f:
        f.write(bytes(audio_bytes))
    return words


def tighten_silence_gaps(
    in_wav: str,
    out_wav: str,
    max_gap_ms: int = 180,
    keep_gap_ms: int = 120,
    rms_thresh: int = 340,
):
    """Trim silence gaps > max_gap_ms down to keep_gap_ms using smooth cosine ramps
    and return (new_duration_sec, cuts_list[(orig_start_sec, cut_dur_sec)])."""
    with wave.open(in_wav, "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    samples = array.array("h")
    samples.frombytes(raw)
    total = len(samples)
    if total == 0:
        return 0.0, []

    win = max(1, sr // 100)  # 10ms analysis windows
    is_silent = []
    for pos in range(0, total, win):
        chunk = samples[pos : pos + win]
        sq = sum(int(s) * int(s) for s in chunk)
        rms = math.sqrt(sq / float(len(chunk)))
        is_silent.append(rms < rms_thresh)

    max_win = max(1, int(max_gap_ms / 10))
    keep_win = max(1, int(keep_gap_ms / 10))
    half_keep = keep_win // 2
    fade_len = min(int(0.012 * sr), max(1, (half_keep * win) // 2))

    keep_ranges = []  # (start_sample, end_sample)
    cuts = []  # (orig_cut_start_sec, orig_cut_dur_sec)
    n_win = len(is_silent)
    i = 0
    seg_start = 0
    while i < n_win:
        if not is_silent[i]:
            i += 1
            continue
        j = i
        while j < n_win and is_silent[j]:
            j += 1
        run_len = j - i
        if run_len > max_win:
            if i == 0:
                # Trim leading dead air cleanly down to 40ms
                cut_s = 0
                cut_e = max(0, (j - 4) * win)
            elif j >= n_win:
                # Trim trailing dead air cleanly down to 120ms
                cut_s = min(total, (i + 12) * win)
                cut_e = total
            else:
                cut_s = (i + half_keep) * win
                cut_e = (j - (keep_win - half_keep)) * win
            if cut_e > cut_s + win:
                if cut_s > seg_start:
                    keep_ranges.append((seg_start, cut_s))
                cuts.append((cut_s / float(sr), (cut_e - cut_s) / float(sr)))
                seg_start = cut_e
        i = j

    if seg_start < total:
        keep_ranges.append((seg_start, total))

    out_samples = array.array("h")
    for r_idx, (s0, s1) in enumerate(keep_ranges):
        piece = array.array("h", samples[s0:s1])
        plen = len(piece)
        # Apply gentle 12ms fade ramps at cut boundaries to prevent clicks
        if r_idx > 0 and plen > fade_len:
            for k in range(fade_len):
                gain = 0.5 * (1.0 - math.cos(math.pi * k / float(fade_len)))
                piece[k] = int(piece[k] * gain)
        if r_idx < len(keep_ranges) - 1 and plen > fade_len:
            for k in range(fade_len):
                gain = 0.5 * (1.0 + math.cos(math.pi * k / float(fade_len)))
                piece[plen - fade_len + k] = int(piece[plen - fade_len + k] * gain)
        out_samples.extend(piece)

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(out_samples.tobytes())

    return len(out_samples) / float(sr), cuts


def remap_time(t: float, cuts) -> float:
    shift = 0.0
    for c_start, c_dur in cuts:
        if t >= c_start + c_dur:
            shift += c_dur
        elif t > c_start:
            shift += t - c_start
            break
        else:
            break
    return max(0.0, t - shift)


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
        start = 0.0 if (beat_idx == 0 and i == 0) else grp[0]["start"]
        end = grp[-1]["end"] + 0.08
        content_words = [
            w for w in grp if w["word"].lower().strip(".,!?:;\"'()") not in trivial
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


def _align_subframes_to_words(b: dict, beat_words, max_hold_sec: float = 2.2):
    sub_frames = b.get("subFrames") or []
    if not sub_frames:
        return
    bs = float(b["startSec"])
    be = float(b["endSec"])
    dur = max(0.8, be - bs)
    n_bw = len(beat_words)
    max_hold = max(1.2, min(3.0, float(max_hold_sec or 2.2)))

    if n_bw == 0:
        step = dur / float(len(sub_frames))
        for k, sf in enumerate(sub_frames):
            sf["startSec"] = round(bs + k * step, 3)
            sf["endSec"] = round(bs + (k + 1) * step if k < len(sub_frames) - 1 else be, 3)
        return

    beat_wc = max(1, b.get("wordEnd", 0) - b.get("wordStart", 0) + 1)
    for k, sf in enumerate(sub_frames):
        rel_ws = max(0, sf.get("wordStart", b.get("wordStart", 0)) - b.get("wordStart", 0))
        i0 = int(round((rel_ws / float(beat_wc)) * n_bw))
        i0 = max(0, min(n_bw - 1, i0))
        if k == 0:
            sf["startSec"] = round(bs, 3)
        else:
            t_cand = round(beat_words[i0]["start"], 3)
            min_t = round(sub_frames[k - 1]["startSec"] + 0.72, 3)
            max_t = round(be - 0.72 * (len(sub_frames) - k), 3)
            sf["startSec"] = round(max(min_t, min(max_t, t_cand)), 3)

    # Guarantee every sub-frame stays <= max_hold by gently shifting boundaries inside beat
    target_cap = max(1.15, max_hold - 0.06)
    for _pass in range(6):
        for k in range(len(sub_frames) - 1):
            sub_frames[k]["endSec"] = sub_frames[k + 1]["startSec"]
        sub_frames[-1]["endSec"] = round(be, 3)
        for k, sf in enumerate(sub_frames):
            span = sf["endSec"] - sf["startSec"]
            if span > max_hold and k < len(sub_frames) - 1:
                excess = span - target_cap
                shift = min(excess * 0.85, 0.55)
                next_span = sub_frames[k + 1]["endSec"] - (sub_frames[k + 1]["startSec"] - shift)
                if next_span <= max_hold or span > next_span:
                    sub_frames[k + 1]["startSec"] = round(sub_frames[k + 1]["startSec"] - shift, 3)
                    sub_frames[k]["endSec"] = sub_frames[k + 1]["startSec"]
            elif span > max_hold and k > 0:
                excess = span - target_cap
                shift = min(excess * 0.85, 0.55)
                prev_span = (sf["startSec"] + shift) - sub_frames[k - 1]["startSec"]
                if prev_span <= max_hold or span > prev_span:
                    sf["startSec"] = round(sf["startSec"] + shift, 3)
                    sub_frames[k - 1]["endSec"] = sf["startSec"]

    for k in range(len(sub_frames) - 1):
        sub_frames[k]["endSec"] = sub_frames[k + 1]["startSec"]
    sub_frames[-1]["endSec"] = round(be, 3)


def _norm_alpha(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def map_beats_to_word_timings(beats, word_timings, audio_dur: float, max_hold_sec: float = 2.2):
    """Align each beat sequentially to exact WordBoundary tokens so captions never bleed across beat edges."""
    n_wb = len(word_timings)
    if n_wb == 0:
        total_w = max(1, sum(len(b["narration"].split()) for b in beats))
        cur = 0.04
        for b in beats:
            bw = len(b["narration"].split())
            d = max(1.8, (bw / float(total_w)) * audio_dur)
            b["startSec"] = round(cur, 3)
            b["endSec"] = round(cur + d, 3)
            _align_subframes_to_words(b, [], max_hold_sec=max_hold_sec)
            cur += d
        return

    wb_norms = [_norm_alpha(w.get("word", "")) for w in word_timings]
    cur_idx = 0
    beat_ranges = []
    n_beats = len(beats)

    for b_idx, b in enumerate(beats):
        if b_idx == n_beats - 1:
            i0 = min(cur_idx, n_wb - 1)
            i1 = n_wb - 1
            beat_ranges.append((i0, i1))
            break

        target_norm = _norm_alpha(b.get("narration", ""))
        target_len = len(target_norm)
        next_tokens = [_norm_alpha(tok) for tok in beats[b_idx + 1].get("narration", "").split()]
        next_first = next((t for t in next_tokens if t), "")
        cur_tokens = [_norm_alpha(tok) for tok in b.get("narration", "").split()]
        cur_last = next((t for t in reversed(cur_tokens) if t), "")

        i0 = min(cur_idx, n_wb - 1)
        max_k = n_wb - (n_beats - b_idx)
        acc = ""
        i1 = i0

        for k in range(i0, max_k + 1):
            tok = wb_norms[k]
            acc += tok
            i1 = k
            if len(acc) >= target_len - 1:
                if cur_last and not acc.endswith(cur_last) and k + 1 <= max_k:
                    next_tok = wb_norms[k + 1]
                    if (next_tok != next_first or cur_last.endswith(next_tok)) and abs((len(acc) + len(next_tok)) - target_len) <= abs(len(acc) - target_len) + 2:
                        continue
                break

        beat_ranges.append((i0, i1))
        cur_idx = min(n_wb - 1, i1 + 1)

    for b_idx, b in enumerate(beats):
        i0, i1 = beat_ranges[b_idx]
        for w in word_timings[i0 : i1 + 1]:
            w["beatIndex"] = b["index"]
        b["startSec"] = 0.0 if b_idx == 0 else round(word_timings[i0]["start"], 3)
        b["endSec"] = round(word_timings[i1]["end"] + 0.08, 3)

    # Guarantee seamless contiguous visual beat coverage (no dead gaps between beats)
    for i in range(len(beats) - 1):
        beats[i]["endSec"] = round(max(beats[i]["startSec"] + 0.8, beats[i + 1]["startSec"]), 3)
    beats[-1]["endSec"] = round(max(beats[-1]["endSec"], audio_dur), 3)

    for b_idx, b in enumerate(beats):
        i0, i1 = beat_ranges[b_idx]
        _align_subframes_to_words(b, word_timings[i0 : i1 + 1], max_hold_sec=max_hold_sec)


def mix_audio_with_ffmpeg(
    tight_vo_wav: str,
    sfx_events,
    sfx_paths,
    ambient_wav_path: str,
    total_duration: float,
    voiceover_out: str,
    mixed_out: str,
    bgm_volume_db: float = -22.5,
    ducking_depth_db: float = -12.0,
):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; cannot mix audio.")

    # 1. Normalize single-pass voiceover cleanly (bright presence + loudness target)
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            tight_vo_wav,
            "-af",
            f"highpass=f=85,apad=whole_dur={total_duration:.3f},loudnorm=I=-15:TP=-1.5:LRA=8",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            voiceover_out,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Mix voiceover + auto-ducked ambient tech bed + crisp word-synced SFX
    bed_db = max(-30.0, min(-15.0, float(bgm_volume_db)))
    duck_abs = max(4.0, min(20.0, abs(float(ducking_depth_db))))
    sc_ratio = round(max(3.0, min(12.0, duck_abs * 0.55)), 1)
    sc_thresh = round(max(0.012, min(0.05, 0.048 - duck_abs * 0.0018)), 3)

    mix_inputs = ["-i", voiceover_out, "-i", ambient_wav_path]
    mix_filters = [
        "[0:a]asplit=2[vo_main][vo_sc]",
        f"[1:a]volume={bed_db:.1f}dB[bed_raw]",
        f"[bed_raw][vo_sc]sidechaincompress=threshold={sc_thresh}:ratio={sc_ratio}:attack=35:release=290:makeup=1[bed_duck]",
    ]
    mix_labels = ["[vo_main]", "[bed_duck]"]

    sidx = 2
    for ev in sfx_events:
        spath = sfx_paths.get(ev["type"])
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


def pick_hook_sfx(hook_style: str, theme: str, first_beat_sfx: str = "") -> str:
    if first_beat_sfx in ("rise_tension", "bass_hit", "pop_crisp"):
        return first_beat_sfx
    if theme in ("safety_policy", "debate_opinion") or hook_style in ("curiosity_twist", "in_medias_res"):
        return "rise_tension"
    if hook_style == "stat_shock" or theme in ("benchmarks_funding", "open_source"):
        return "bass_hit"
    return "pop_crisp"


def dedupe_sfx_spacing(events, min_gap: float = 0.11):
    """Ensure no two SFX stack inside 110ms so voiceover clarity stays crisp."""
    ordered = sorted(events, key=lambda e: (float(e.get("timeSec", 0.0)), float(e.get("volumeDb", -18.0)) * -1))
    kept = []
    for ev in ordered:
        t = float(ev.get("timeSec", 0.0))
        if kept and abs(t - float(kept[-1].get("timeSec", 0.0))) < min_gap:
            # Keep higher-priority transition/hook/payoff/bass SFX, drop secondary tick/pop collision
            if ev.get("type") in ("chime_payoff", "rise_tension", "bass_hit"):
                kept[-1] = ev
            continue
        kept.append(ev)
    return kept


def main():
    parser = argparse.ArgumentParser(description="Single-pass continuous TTS + synced SFX + ambient bed.")
    parser.add_argument("--storyboard", default="storyboard.json", help="Storyboard JSON path")
    parser.add_argument("--voiceover", default="voiceover.mp3", help="Voiceover MP3 output")
    parser.add_argument("--output", default="audio_mix.mp3", help="Mixed MP3 output")
    parser.add_argument("--sfx-dir", default="remotion/public/sfx", help="Directory for SFX WAV files")
    parser.add_argument("--voice", default="", help="Optional edge-tts voice override")
    parser.add_argument("--rate", default="", help="Optional edge-tts rate override")
    parser.add_argument("--pitch", default="", help="Optional edge-tts pitch override")
    args = parser.parse_args()

    with open(args.storyboard, "r", encoding="utf-8") as f:
        plan = json.load(f)

    opt_rules = plan.get("optimizationRules") or {}
    max_hold_sec = float(opt_rules.get("maxMicroFrameHoldSec") or 2.2)

    # Hard-lock original MojaWire TTS voice — NEVER silently switch to another speaker.
    requested_voice = args.voice or plan.get("voice") or LOCKED_VOICE_ID
    if requested_voice != LOCKED_VOICE_ID:
        print(f"WARN: Overriding voice '{requested_voice}' -> locked voice '{LOCKED_VOICE_ID}'.")
    voice = LOCKED_VOICE_ID
    rate = args.rate or LOCKED_VOICE_RATE
    pitch = args.pitch or LOCKED_VOICE_PITCH
    theme = plan.get("theme") or "ai_research"
    hook_style = plan.get("hookStyle") or "direct_question"
    full_script = (
        plan.get("fullScript")
        or " ".join(b.get("narration", "").strip() for b in plan["beats"]).strip()
    )

    sfx_paths = ensure_sfx_library(args.sfx_dir)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH.")

    tmpdir = tempfile.mkdtemp(prefix="moja_audio_")
    try:
        raw_mp3 = os.path.join(tmpdir, "full_raw.mp3")
        raw_wav = os.path.join(tmpdir, "full_raw.wav")
        tight_wav = os.path.join(tmpdir, "full_tight.wav")

        # ONE continuous TTS pass using ONLY the locked voice (retry transient 1006 resets, NEVER swap voices!)
        words_raw = []
        used_tts = False
        max_attempts = 6
        for attempt in range(1, max_attempts + 1):
            try:
                words_raw = asyncio.run(
                    synthesize_full_script(full_script, raw_mp3, LOCKED_VOICE_ID, rate, pitch)
                )
                if probe_duration(raw_mp3) > 0.5 and len(words_raw) > 0:
                    used_tts = True
                    voice = LOCKED_VOICE_ID
                    break
                print(f"WARN: locked voice attempt {attempt}/{max_attempts} returned empty/short audio; retrying.")
            except Exception as exc:
                print(f"WARN: edge-tts locked voice attempt {attempt}/{max_attempts} ({LOCKED_VOICE_ID}) failed: {exc}")
            if attempt < max_attempts:
                _t.sleep(min(6.0, 1.2 * attempt))

        if not used_tts:
            raise RuntimeError(
                f"Single-pass edge-tts failed after {max_attempts} attempts on locked voice {LOCKED_VOICE_ID}. "
                "Refusing to substitute a different voice."
            )

        # Convert to mono 44.1kHz PCM WAV and tighten any silence gaps > 180ms
        subprocess.run(
            [ffmpeg, "-y", "-i", raw_mp3, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", raw_wav],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tight_dur, cuts = tighten_silence_gaps(
            raw_wav, tight_wav, max_gap_ms=180, keep_gap_ms=140, rms_thresh=220
        )
        removed_sec = sum(d for _, d in cuts)

        # Remap every WordBoundary timestamp cleanly to tightened audio timeline
        all_words = []
        for w in words_raw:
            ns = remap_time(w["start"], cuts)
            ne = max(ns + 0.05, remap_time(w["end"], cuts))
            all_words.append(
                {
                    "word": w["word"],
                    "start": round(ns, 3),
                    "end": round(ne, 3),
                    "beatIndex": 0,
                }
            )

        # Merge decimal / version tokens split by edge-tts (e.g. "4", ".", "8K-star" -> "4.8K-star", "1", ".", "0" -> "1.0")
        merged_words = []
        wi = 0
        while wi < len(all_words):
            cur_w = dict(all_words[wi])
            cur_t = cur_w["word"]
            if (
                wi + 2 < len(all_words)
                and all_words[wi + 1]["word"] == "."
                and any(ch.isdigit() for ch in cur_t)
                and all_words[wi + 2]["word"]
                and all_words[wi + 2]["word"][0].isdigit()
            ):
                cur_w["word"] = f"{cur_t}.{all_words[wi + 2]['word']}"
                cur_w["end"] = all_words[wi + 2]["end"]
                merged_words.append(cur_w)
                wi += 3
                continue
            if (
                wi + 1 < len(all_words)
                and len(all_words[wi + 1]["word"]) > 1
                and all_words[wi + 1]["word"].startswith(".")
                and any(ch.isdigit() for ch in cur_t)
                and all_words[wi + 1]["word"][1].isdigit()
            ):
                cur_w["word"] = f"{cur_t}{all_words[wi + 1]['word']}"
                cur_w["end"] = all_words[wi + 1]["end"]
                merged_words.append(cur_w)
                wi += 2
                continue
            merged_words.append(cur_w)
            wi += 1
        all_words = merged_words

        # Map each visual beat to its exact spoken word span
        map_beats_to_word_timings(plan["beats"], all_words, tight_dur, max_hold_sec=max_hold_sec)

        # Build crisp 4-word middle-zone captions grouped per beat
        all_captions = []
        sfx_events = []

        # Dynamic SFX density, pack & opening hook gain from config/optimization_rules.json
        sfx_density = opt_rules.get("sfxDensity") or "medium"
        sfx_pack = opt_rules.get("sfxPack") or "crisp_minimal"
        hook_intensity = opt_rules.get("hookIntensity") or "high"
        pack_gain = 1.2 if sfx_pack == "cinematic_impact" else (0.8 if sfx_pack == "cyber_glitch" else (-1.8 if sfx_pack == "editorial_soft" else 0.0))
        sfx_gain_offset = (1.5 if sfx_density == "high" else (-2.0 if sfx_density == "low" else 0.0)) + pack_gain
        hook_vol_db = -13.5 if hook_intensity == "ultra" else (-18.0 if hook_intensity == "normal" else -15.5)
        bgm_mood = opt_rules.get("bgmMood") or "ambient_pulse"
        bgm_volume_db = float(opt_rules.get("bgmVolumeDb") if opt_rules.get("bgmVolumeDb") is not None else -22.5)
        ducking_depth_db = float(opt_rules.get("duckingDepthDb") if opt_rules.get("duckingDepthDb") is not None else -12.0)

        # Frame-1 audio hook right at 0.02s
        first_beat_sfx = plan["beats"][0].get("sfx", "") if plan.get("beats") else ""
        hook_sfx = pick_hook_sfx(hook_style, theme, first_beat_sfx)
        if sfx_pack == "cinematic_impact":
            hook_sfx = "bass_hit"
        elif sfx_pack == "cyber_glitch":
            hook_sfx = "alert_ping"
        sfx_events.append(
            {
                "type": hook_sfx,
                "file": f"sfx/{hook_sfx}.wav",
                "timeSec": 0.02,
                "volumeDb": hook_vol_db,
                "reason": f"hook_{hook_style}_{hook_intensity}",
            }
        )

        total_beats = len(plan["beats"])
        for b_i, beat in enumerate(plan["beats"]):
            b_words = [w for w in all_words if w.get("beatIndex") == beat["index"]]
            b_caps, snap_times = chunk_captions_from_words(
                b_words, beat.get("highlight", ""), beat["index"]
            )
            all_captions.extend(b_caps)

            cs = beat["startSec"]
            dur = max(0.6, beat["endSec"] - cs)

            if b_i > 0:
                trans = beat.get("transition", "whip_slide")
                whoosh = "whoosh_soft" if trans == "blur_swap" else "whoosh_fast"
                sfx_events.append(
                    {
                        "type": whoosh,
                        "file": f"sfx/{whoosh}.wav",
                        "timeSec": round(max(0.0, cs - 0.08), 3),
                        "volumeDb": round(-17.8 + sfx_gain_offset, 1),
                        "reason": f"transition_{trans}",
                    }
                )

            mod = beat["module"]
            if mod == "browser_window":
                sfx_events.append(
                    {
                        "type": "mouse_click",
                        "file": "sfx/mouse_click.wav",
                        "timeSec": round(cs + min(1.3, dur * 0.5), 3),
                        "volumeDb": round(-16.5 + sfx_gain_offset, 1),
                        "reason": "browser_cta_click",
                    }
                )
            elif mod == "terminal_diff":
                sfx_events.append(
                    {
                        "type": "key_type",
                        "file": "sfx/key_type.wav",
                        "timeSec": round(cs + 0.1, 3),
                        "volumeDb": round(-17.5 + sfx_gain_offset, 1),
                        "reason": "terminal_typing",
                    }
                )
            elif mod == "comparison_cards":
                sfx_events.append(
                    {
                        "type": "bass_hit",
                        "file": "sfx/bass_hit.wav",
                        "timeSec": round(cs + 0.16, 3),
                        "volumeDb": round(-16.5 + sfx_gain_offset, 1),
                        "reason": "stat_comparison_reveal",
                    }
                )
            elif mod == "quote_debate":
                sfx_events.append(
                    {
                        "type": "alert_ping",
                        "file": "sfx/alert_ping.wav",
                        "timeSec": round(cs + 0.14, 3),
                        "volumeDb": round(-17.5 + sfx_gain_offset, 1),
                        "reason": "tension_alert_ping",
                    }
                )
            elif b_i > 0 and sfx_density != "low":
                sfx_events.append(
                    {
                        "type": "pop_crisp",
                        "file": "sfx/pop_crisp.wav",
                        "timeSec": round(cs + 0.12, 3),
                        "volumeDb": round(-17.5 + sfx_gain_offset, 1),
                        "reason": f"{mod}_pop",
                    }
                )

            # Pair every sub-frame cut inside the beat with a crisp, subtle SFX (skip when sfxDensity=low)
            if sfx_density != "low":
                for sf_i, sf in enumerate(beat.get("subFrames") or []):
                    if sf_i == 0:
                        continue
                    if b_i == total_beats - 1 and sf.get("mode") == "loop_bridge":
                        continue
                    sf_sfx = sf.get("sfx") or "tick_soft"
                    base_vol = -16.5 if sf_sfx == "bass_hit" else (-17.5 if sf_sfx == "pop_crisp" else -18.5)
                    sfx_events.append(
                        {
                            "type": sf_sfx,
                            "file": f"sfx/{sf_sfx}.wav",
                            "timeSec": round(float(sf["startSec"]), 3),
                            "volumeDb": round(base_vol + sfx_gain_offset, 1),
                            "reason": f"subframe_{b_i+1}_{sf_i}_{sf.get('mode','cut')}",
                        }
                    )

            if snap_times and sfx_density != "low" and b_i < total_beats - 1 and snap_times[0] > cs + 0.35:
                sfx_events.append(
                    {
                        "type": "tick_soft",
                        "file": "sfx/tick_soft.wav",
                        "timeSec": snap_times[0],
                        "volumeDb": round(-19.0 + sfx_gain_offset, 1),
                        "reason": "caption_highlight_snap",
                    }
                )
            if snap_times and sfx_density == "high" and len(snap_times) > 1 and b_i < total_beats - 1:
                sfx_events.append(
                    {
                        "type": "tick_soft",
                        "file": "sfx/tick_soft.wav",
                        "timeSec": snap_times[1],
                        "volumeDb": round(-19.2 + sfx_gain_offset, 1),
                        "reason": "caption_highlight_snap_2",
                    }
                )

            if b_i == total_beats - 1:
                sfx_events.append(
                    {
                        "type": "chime_payoff",
                        "file": "sfx/chime_payoff.wav",
                        "timeSec": round(max(cs + 0.25, tight_dur - 0.18), 3),
                        "volumeDb": round(-15.8 + sfx_gain_offset, 1),
                        "reason": "final_takeaway_chime",
                    }
                )

        sfx_events = dedupe_sfx_spacing(sfx_events, min_gap=0.11 if sfx_density != "low" else 0.18)

        # Clean 0.48s visual hold + loop bridge after last spoken word
        final_hold_sec = 0.48
        total_duration = round(tight_dur + final_hold_sec, 2)
        plan["beats"][-1]["endSec"] = total_duration
        if plan["beats"][-1].get("subFrames"):
            plan["beats"][-1]["subFrames"][-1]["endSec"] = total_duration
        plan["durationSeconds"] = total_duration
        plan["voice"] = voice
        plan["voiceRate"] = rate
        plan["voicePitch"] = pitch
        plan["singlePassTts"] = True
        plan["silenceTrimmedSec"] = round(removed_sec, 3)
        plan["wordTimings"] = all_words
        plan["captions"] = all_captions
        plan["sfxEvents"] = sfx_events
        plan["ambientBed"] = {
            "theme": theme,
            "mood": bgm_mood,
            "baseDb": bgm_volume_db,
            "duckingDepthDb": ducking_depth_db,
            "sfxPack": sfx_pack,
            "sidechainDucked": True,
        }
        plan["audioFile"] = os.path.basename(args.output)
        plan["ttsEnabled"] = True

        ambient_wav = os.path.join(tmpdir, "ambient_bed.wav")
        make_ambient_bed_wav(ambient_wav, total_duration + 0.5, theme=theme, mood=bgm_mood)

        mix_audio_with_ffmpeg(
            tight_wav,
            sfx_events,
            sfx_paths,
            ambient_wav,
            total_duration,
            os.path.abspath(args.voiceover),
            os.path.abspath(args.output),
            bgm_volume_db=bgm_volume_db,
            ducking_depth_db=ducking_depth_db,
        )

        if total_duration > 60.0:
            print(
                f"WARN: rendered Short audio duration={total_duration}s exceeds YouTube Shorts 60s limit "
                f"(targetDurationSec={plan.get('targetDurationSec')})."
            )
        with open(args.storyboard, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)

        print(
            f"Single-pass audio ready: voice={voice} rate={rate} pitch={pitch} "
            f"words={len(all_words)} trimmed={removed_sec:.2f}s ({len(cuts)} gaps) "
            f"sfx={len(sfx_events)} target={plan.get('targetDurationSec', 'n/a')}s "
            f"duration={total_duration}s -> {os.path.abspath(args.output)}"
        )
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
