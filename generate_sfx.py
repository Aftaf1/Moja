"""Procedural SFX library + theme-matched ambient tech bed generator for Moja.

Generates 10 crisp, subtle WAV sound effects into remotion/public/sfx/ using only
Python stdlib (wave, math, struct, random) so CI and local renders work offline
with zero third-party asset licensing risk.

Usage:
    python generate_sfx.py --out-dir remotion/public/sfx
"""

import argparse
import math
import os
import random
import struct
import wave

SAMPLE_RATE = 44100

SFX_NAMES = [
    "whoosh_fast",
    "whoosh_soft",
    "pop_crisp",
    "tick_soft",
    "key_type",
    "mouse_click",
    "rise_tension",
    "chime_payoff",
    "alert_ping",
    "bass_hit",
]


def _write_mono_wav(path: str, samples):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        buf = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            buf.extend(struct.pack("<h", int(clamped * 32767.0)))
        wf.writeframes(bytes(buf))


def _write_stereo_wav(path: str, left, right):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        buf = bytearray()
        for sl, sr in zip(left, right):
            cl = max(-0.98, min(0.98, sl))
            cr = max(-0.98, min(0.98, sr))
            buf.extend(struct.pack("<hh", int(cl * 32767.0), int(cr * 32767.0)))
        wf.writeframes(bytes(buf))


def make_whoosh(path: str, duration: float, bright: bool, seed: int):
    rng = random.Random(seed)
    n = int(SAMPLE_RATE * duration)
    lp = 0.0
    hp = 0.0
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        env = (math.sin(math.pi * u) ** (1.3 if bright else 1.8)) * (1.0 - 0.15 * u)
        cutoff = (0.08 + 0.34 * math.sin(math.pi * u)) if bright else (0.03 + 0.16 * math.sin(math.pi * u))
        white = rng.uniform(-1.0, 1.0)
        lp = lp + cutoff * (white - lp)
        # Gentle high-pass to remove mud
        hp = hp + 0.015 * (lp - hp)
        val = (lp - hp) * env * (0.78 if bright else 0.62)
        # Subtle pitched air sweep
        f = (260.0 + 980.0 * u) if bright else (140.0 + 360.0 * u)
        val += math.sin(2.0 * math.pi * f * i / SAMPLE_RATE) * env * 0.05
        samples.append(val)
    _write_mono_wav(path, samples)


def make_pop_crisp(path: str, duration: float = 0.092):
    n = int(SAMPLE_RATE * duration)
    phase = 0.0
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        freq = 360.0 + 680.0 * (u ** 0.5)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        attack = min(1.0, u * 18.0)
        env = attack * ((1.0 - u) ** 2.6)
        tone = math.sin(phase) + 0.25 * math.sin(phase * 2.0)
        samples.append(tone * env * 0.55)
    _write_mono_wav(path, samples)


def make_tick_soft(path: str, duration: float = 0.032):
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        env = math.exp(-u * 38.0)
        tone = 0.7 * math.sin(2.0 * math.pi * 2400.0 * i / SAMPLE_RATE)
        tone += 0.35 * math.sin(2.0 * math.pi * 4100.0 * i / SAMPLE_RATE)
        samples.append(tone * env * 0.42)
    _write_mono_wav(path, samples)


def make_key_type(path: str, duration: float = 0.52):
    rng = random.Random(19)
    n = int(SAMPLE_RATE * duration)
    samples = [0.0] * n
    offsets = [0.0, 0.075, 0.14, 0.22, 0.285, 0.355, 0.43]
    for off in offsets:
        jitter = rng.uniform(-0.008, 0.008)
        start = max(0, int((off + jitter) * SAMPLE_RATE))
        clen = int(0.028 * SAMPLE_RATE)
        pitch = rng.uniform(1150.0, 1750.0)
        amp = rng.uniform(0.32, 0.46)
        for j in range(clen):
            if start + j >= n:
                break
            u = j / float(max(1, clen - 1))
            env = math.exp(-u * 28.0)
            noise = rng.uniform(-1.0, 1.0) * math.exp(-u * 45.0) * 0.4
            tone = math.sin(2.0 * math.pi * pitch * j / SAMPLE_RATE) * 0.65
            samples[start + j] += (tone + noise) * env * amp
    _write_mono_wav(path, samples)


def make_mouse_click(path: str, duration: float = 0.055):
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        # Press + tiny mechanical release transient
        env1 = math.exp(-u * 52.0)
        u2 = max(0.0, u - 0.36)
        env2 = math.exp(-u2 * 64.0) if u >= 0.36 else 0.0
        tone1 = math.sin(2.0 * math.pi * 1850.0 * i / SAMPLE_RATE)
        tone2 = math.sin(2.0 * math.pi * 2650.0 * i / SAMPLE_RATE)
        samples.append((tone1 * env1 * 0.55) + (tone2 * env2 * 0.30))
    _write_mono_wav(path, samples)


def make_rise_tension(path: str, duration: float = 0.40):
    n = int(SAMPLE_RATE * duration)
    phase1 = 0.0
    phase2 = 0.0
    samples = []
    rng = random.Random(31)
    lp = 0.0
    for i in range(n):
        u = i / float(max(1, n - 1))
        freq1 = 150.0 * (2.6 ** u)
        freq2 = 225.0 * (2.6 ** u)
        phase1 += 2.0 * math.pi * freq1 / SAMPLE_RATE
        phase2 += 2.0 * math.pi * freq2 / SAMPLE_RATE
        env = (u ** 1.35) * min(1.0, (1.0 - u) * 14.0)
        cutoff = 0.04 + 0.25 * u
        lp = lp + cutoff * (rng.uniform(-1.0, 1.0) - lp)
        val = (0.48 * math.sin(phase1) + 0.28 * math.sin(phase2) + 0.35 * lp) * env
        samples.append(val * 0.72)
    _write_mono_wav(path, samples)


def make_chime_payoff(path: str, duration: float = 0.48):
    n = int(SAMPLE_RATE * duration)
    samples = []
    # Pleasant ascending perfect-fifth chime (E5 -> B5)
    f1, f2 = 659.25, 987.77
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env1 = math.exp(-t * 6.5) * min(1.0, t * 80.0)
        t2 = max(0.0, t - 0.085)
        env2 = (math.exp(-t2 * 5.8) * min(1.0, t2 * 90.0)) if t >= 0.085 else 0.0
        s1 = (math.sin(2.0 * math.pi * f1 * t) + 0.3 * math.sin(2.0 * math.pi * f1 * 2.0 * t)) * env1
        s2 = (math.sin(2.0 * math.pi * f2 * t2) + 0.25 * math.sin(2.0 * math.pi * f2 * 2.0 * t2)) * env2
        samples.append((s1 * 0.42 + s2 * 0.45) * 0.75)
    _write_mono_wav(path, samples)


def make_alert_ping(path: str, duration: float = 0.30):
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        env = math.exp(-t * 10.5) * min(1.0, t * 140.0)
        # Warm muted amber radar ping
        sig = (
            math.sin(2.0 * math.pi * 880.0 * t)
            + 0.35 * math.sin(2.0 * math.pi * 1318.5 * t)
        )
        samples.append(sig * env * 0.48)
    _write_mono_wav(path, samples)


def make_bass_hit(path: str, duration: float = 0.32):
    n = int(SAMPLE_RATE * duration)
    phase = 0.0
    samples = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        freq = 108.0 * (0.39 ** (u ** 0.7))
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        attack = min(1.0, u * 45.0)
        env = attack * math.exp(-u * 6.2)
        sub = math.sin(phase) + 0.25 * math.sin(phase * 2.0) * math.exp(-u * 12.0)
        samples.append(math.tanh(sub * 1.4) * env * 0.82)
    _write_mono_wav(path, samples)


def ensure_sfx_library(out_dir: str) -> dict:
    """Create any missing SFX WAV assets in out_dir and return name->path map."""
    os.makedirs(out_dir, exist_ok=True)
    builders = {
        "whoosh_fast": lambda p: make_whoosh(p, 0.20, bright=True, seed=7),
        "whoosh_soft": lambda p: make_whoosh(p, 0.34, bright=False, seed=13),
        "pop_crisp": make_pop_crisp,
        "tick_soft": make_tick_soft,
        "key_type": make_key_type,
        "mouse_click": make_mouse_click,
        "rise_tension": make_rise_tension,
        "chime_payoff": make_chime_payoff,
        "alert_ping": make_alert_ping,
        "bass_hit": make_bass_hit,
    }
    paths = {}
    for name, fn in builders.items():
        p = os.path.join(out_dir, f"{name}.wav")
        if not os.path.exists(p) or os.path.getsize(p) < 128:
            fn(p)
        paths[name] = p
    return paths


def make_ambient_bed_wav(path: str, duration: float, theme: str = "dev_tools", mood: str = "ambient_pulse"):
    """Synthesize a clean, subtle electronic/tech ambient music bed tailored to theme & bgmMood."""
    progressions = {
        "ai_research": [(146.83, 220.0, 261.63, 329.63), (130.81, 196.0, 246.94, 293.66)],
        "dev_tools": [(110.0, 164.81, 196.0, 246.94), (130.81, 196.0, 246.94, 329.63)],
        "benchmarks_funding": [(130.81, 196.0, 246.94, 293.66), (146.83, 220.0, 277.18, 329.63)],
        "safety_policy": [(110.0, 155.56, 196.0, 233.08), (103.83, 155.56, 196.0, 233.08)],
        "debate_opinion": [(123.47, 185.0, 220.0, 293.66), (110.0, 164.81, 196.0, 261.63)],
        "open_source": [(116.54, 174.61, 220.0, 261.63), (130.81, 196.0, 246.94, 293.66)],
        "product_launch": [(164.81, 246.94, 293.66, 369.99), (146.83, 220.0, 261.63, 329.63)],
    }
    mood_cfg = {
        "ambient_pulse": {"bpm": 96.0, "pulse": 0.20, "shimmer": 0.03, "chords": None},
        "urgent_news": {"bpm": 118.0, "pulse": 0.28, "shimmer": 0.045, "chords": progressions["safety_policy"]},
        "cyber_drive": {"bpm": 126.0, "pulse": 0.30, "shimmer": 0.055, "chords": progressions["dev_tools"]},
        "minimal_focus": {"bpm": 82.0, "pulse": 0.09, "shimmer": 0.015, "chords": progressions["ai_research"]},
        "optimistic_tech": {"bpm": 106.0, "pulse": 0.18, "shimmer": 0.04, "chords": progressions["product_launch"]},
    }.get(mood, {"bpm": 96.0, "pulse": 0.20, "shimmer": 0.03, "chords": None})

    chords = mood_cfg["chords"] or progressions.get(theme, progressions["dev_tools"])
    n = int(SAMPLE_RATE * duration)
    chord_sec = 4.0
    beat_sec = 60.0 / mood_cfg["bpm"]

    left = []
    right = []
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        fade_in = min(1.0, t / 0.8)
        fade_out = min(1.0, max(0.0, (duration - t) / 1.2))
        env_master = fade_in * fade_out

        cyc = (t / chord_sec) % len(chords)
        c_idx = int(cyc)
        next_idx = (c_idx + 1) % len(chords)
        blend = max(0.0, min(1.0, (cyc - c_idx - 0.72) / 0.28))

        pad_l = 0.0
        pad_r = 0.0
        for k, (f_a, f_b) in enumerate(zip(chords[c_idx], chords[next_idx])):
            f = f_a + (f_b - f_a) * blend
            lfo = 1.0 + 0.002 * math.sin(2.0 * math.pi * (0.18 + 0.05 * k) * t)
            w = 0.26 if k == 0 else (0.18 if k == 1 else 0.12)
            pad_l += math.sin(2.0 * math.pi * f * lfo * t) * w
            pad_r += math.sin(2.0 * math.pi * f * (2.0 - lfo) * t + 0.6) * w

        bp = (t % beat_sec) / beat_sec
        pulse = math.exp(-bp * 6.5) * mood_cfg["pulse"] * math.sin(2.0 * math.pi * (chords[c_idx][0] * 0.5) * t)

        ep = ((t + beat_sec * 0.5) % beat_sec) / beat_sec
        shimmer = math.exp(-ep * 28.0) * mood_cfg["shimmer"] * math.sin(2.0 * math.pi * chords[c_idx][3] * 2.0 * t)

        left.append((pad_l * 0.62 + pulse + shimmer * 0.7) * env_master)
        right.append((pad_r * 0.62 + pulse + shimmer * 1.1) * env_master)

    _write_stereo_wav(path, left, right)


def main():
    parser = argparse.ArgumentParser(description="Generate Moja SFX WAV library.")
    parser.add_argument(
        "--out-dir",
        default="remotion/public/sfx",
        help="Output directory for SFX WAV files",
    )
    args = parser.parse_args()
    paths = ensure_sfx_library(args.out_dir)
    print(f"Generated {len(paths)} SFX assets in {os.path.abspath(args.out_dir)}")


if __name__ == "__main__":
    main()
