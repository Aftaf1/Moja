#!/usr/bin/env python3
"""Canonical Locked Identity Anchors + Full Creative Freedom contract for MojaWire.

Enforced consistently across `self_coder.py`, `competitor_agent.py` (Vision Critic),
`agents/editor_chief.py`, `generate_scene_plan.py`, and `generate_longform_plan.py`.

Rule:
  - NEVER change, recolor, distort, crop out, or obscure `Presenter2D` (character face,
    body, clothing) or alter/drown `OriginalTTSVoice` (`en-US-AndrewMultilingualNeural`).
  - EVERY OTHER creative layer (layouts, backgrounds, color palettes, typography/fonts,
    3D stage setups, camera framing, motion/parallax curves, transitions, and SFX styling)
    has FULL creative freedom whenever it improves visual quality or reference/viral parity.
"""

from __future__ import annotations

from typing import Any

LOCKED_CHARACTER_ID = "Presenter2D"
LOCKED_CHARACTER_FILE = "remotion/src/components/Presenter.tsx"
LOCKED_VOICE_ID = "en-US-AndrewMultilingualNeural"
LOCKED_COMPONENTS = [LOCKED_CHARACTER_ID, "OriginalTTSVoice"]

LOCKED_IDENTITY_RULE = (
    "LOCKED IDENTITY ANCHORS: NEVER alter, recolor, distort, crop out, or obscure the host "
    "character (`Presenter2D` face, body, clothing), and NEVER change or drown the locked "
    "voiceover identity (`en-US-AndrewMultilingualNeural`; SFX/music must duck cleanly beneath speech). "
    "FULL CREATIVE FREEDOM EVERYWHERE ELSE: freely redesign layouts, backgrounds, color palettes, "
    "typography/fonts, 3D stage setups, camera framing, motion/parallax curves, transitions, and "
    "SFX styling whenever doing so improves visual quality or parity with references and live viral benchmarks. "
    "Reward bold creative redesigns that improve parity; FAIL the gate immediately if the character or voice is altered or obscured."
)

CREATIVE_FREEDOM_SCOPE = (
    "layoutTemplate",
    "backgroundPreset",
    "dominantBg",
    "accentPrimary",
    "accentSecondary",
    "highlightColor",
    "fontStyle",
    "badgeStyle",
    "captionAnimation",
    "keywordPopScale",
    "textWordCountMax",
    "blender3dStageSetup",
    "cameraFraming",
    "motionAndParallaxCurves",
    "transitionStyle",
    "cardEntranceStyle",
    "cutRhythm",
    "zoomIntensity",
    "panDirection",
    "sfxPack",
    "sfxDensity",
    "bgmMood",
    "bgmVolumeDb",
    "duckingDepthDb",
    "glowIntensity",
    "vignetteOpacity",
    "splitRatio",
    "hostPosition",
    "maxMicroFrameHoldSec",
)

FORBIDDEN_MUTATION_KEYS = {
    "characterRecolor",
    "presenterRecolor",
    "presenterFilter",
    "presenterTint",
    "presenterCrop",
    "presenterHidden",
    "presenterDistort",
    "presenterSkew",
    "voiceOverride",
    "voiceIdOverride",
    "ttsVoiceOverride",
    "disableVoiceDucking",
}

FORBIDDEN_FILE_TARGETS = (
    "presenter.tsx",
    "generate_audio.py",
    "generate_longform_audio.py",
    "posted_stories.json",
    "posted_history.json",
)


def get_identity_lock_manifest() -> dict[str, Any]:
    return {
        "lockedComponents": list(LOCKED_COMPONENTS),
        "lockedCharacter": {
            "id": LOCKED_CHARACTER_ID,
            "file": LOCKED_CHARACTER_FILE,
            "protections": ["no_recolor", "no_distort", "no_crop", "no_obscure_face_body_clothing"],
        },
        "lockedVoice": {
            "id": "OriginalTTSVoice",
            "voiceId": LOCKED_VOICE_ID,
            "protections": ["no_voice_swap", "duck_sfx_music_under_speech"],
        },
        "creativeFreedomScope": list(CREATIVE_FREEDOM_SCOPE),
        "rule": LOCKED_IDENTITY_RULE,
    }


def _boxes_overlap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    try:
        ax0, ay0, ax1, ay1 = float(a["x"]), float(a["y"]), float(a["x"]) + float(a["w"]), float(a["y"]) + float(a["h"])
        bx0, by0, bx1, by1 = float(b["x"]), float(b["y"]), float(b["x"]) + float(b["w"]), float(b["y"]) + float(b["h"])
        ix = max(0.0, min(ax1, bx1) - max(ax0, bx0))
        iy = max(0.0, min(ay1, by1) - max(ay0, by0))
        return (ix * iy) > 0.0
    except Exception:
        return False


def check_identity_locks(
    storyboard: dict[str, Any] | None = None,
    editing_rules: dict[str, Any] | None = None,
    *,
    vision_flags: dict[str, Any] | None = None,
    target_files: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically verify character (`Presenter2D`) and voice (`en-US-AndrewMultilingualNeural`) locks."""
    sb = storyboard if isinstance(storyboard, dict) else {}
    rules = editing_rules if isinstance(editing_rules, dict) else (sb.get("optimizationRules") or {})
    vf = vision_flags if isinstance(vision_flags, dict) else {}
    violations: list[str] = []

    # 1. Locked voice identity check
    voice = str(sb.get("voice") or "").strip()
    if voice and voice != LOCKED_VOICE_ID:
        violations.append(f"voice_altered: expected '{LOCKED_VOICE_ID}', got '{voice}'")
    if sb.get("voiceLocked") is False:
        violations.append("voice_unlocked: storyboard sets voiceLocked=false")

    # 2. Forbidden mutation keys inside storyboard or editing_rules
    for src_name, obj in (("storyboard", sb), ("editing_rules", rules)):
        if not isinstance(obj, dict):
            continue
        for k in FORBIDDEN_MUTATION_KEYS:
            val = obj.get(k)
            if val not in (None, False, "", "none"):
                violations.append(f"identity_mutation:{src_name}.{k}={val!r}")
        if obj.get("presenterOpacity") is not None:
            try:
                if float(obj["presenterOpacity"]) < 0.95:
                    violations.append(f"character_obscured:{src_name}.presenterOpacity={obj['presenterOpacity']}")
            except Exception:
                pass
        sx = obj.get("presenterScaleX")
        sy = obj.get("presenterScaleY")
        if sx is not None and sy is not None:
            try:
                if abs(float(sx) - float(sy)) > 0.05:
                    violations.append(f"character_distorted:{src_name}.scale=({sx},{sy})")
            except Exception:
                pass

    # 3. Clean SFX ducking guard (SFX/music must stay ducked below voiceover)
    duck_db = rules.get("duckingDepthDb")
    if duck_db is not None:
        try:
            if float(duck_db) > -4.0:
                violations.append(f"voice_drowned: duckingDepthDb={duck_db} > -4.0dB")
        except Exception:
            pass
    for cue in sb.get("sfxCues") or []:
        if isinstance(cue, dict) and cue.get("volume") is not None:
            try:
                if float(cue["volume"]) > 0.45:
                    violations.append(f"voice_drowned: sfx cue '{cue.get('type')}' volume={cue['volume']} > 0.45")
                    break
            except Exception:
                pass

    # 4. Explicit layout overlap check when geometry boxes are provided
    host_box = sb.get("hostBounds")
    caption_box = sb.get("captionBounds")
    if isinstance(host_box, dict) and isinstance(caption_box, dict) and _boxes_overlap(host_box, caption_box):
        violations.append("character_obscured: captionBounds overlaps hostBounds")

    # 5. Forbidden file targets (for self_coder / autonomous patchers)
    for fp in target_files or []:
        low = str(fp or "").lower()
        for bad in FORBIDDEN_FILE_TARGETS:
            if bad in low:
                violations.append(f"locked_file_targeted: {fp}")

    # 6. Vision Critic flags (live rendered frame / audio inspection)
    for flag, label in (
        ("characterAltered", "character_altered_in_render"),
        ("characterObscured", "character_obscured_in_render"),
        ("characterCropped", "character_cropped_in_render"),
        ("voiceAltered", "voice_altered_in_render"),
    ):
        if vf.get(flag) is True:
            violations.append(f"vision_lock_fail:{label}")

    return {
        "passed": len(violations) == 0,
        "lockedComponents": list(LOCKED_COMPONENTS),
        "violations": violations,
        "creativeFreedomAllowed": True,
        "creativeFreedomScope": list(CREATIVE_FREEDOM_SCOPE),
    }
