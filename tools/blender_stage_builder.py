#!/usr/bin/env python3
"""Procedural Blender 3D Isometric Stage Builder (`tools/blender_stage_builder.py`).

Generates a sleek, blueprint-matched isometric 3D stage using `bpy` from
`dominant_palette` hex codes (e.g., `drive_blueprint.json`), with optional
`.glb` export, `.mp4` seamless loop rendering, and `.blend` output.

Compatible with Blender 4.x and 5.x (avoids removed `scene.node_tree` API).
Supports `--dry-run` outside Blender to validate palette & layout JSON.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
from typing import Any


DEFAULT_PALETTE = {
    "background_hex": "#0a1020",
    "primary_hex": "#38bdf8",
    "secondary_hex": "#facc15",
    "hex_codes": ["#0a1020", "#1e293b", "#38bdf8", "#22d3ee", "#facc15"],
}


def _clean_hex(value: Any, fallback: str) -> str:
    raw = str(value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", raw):
        return raw.lower()
    return fallback


def hex_to_linear_rgba(hx: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Convert sRGB `#rrggbb` hex string to Blender linear RGBA tuple."""
    clean = _clean_hex(hx, "#0a1020").lstrip("#")
    out = []
    for i in (0, 2, 4):
        srgb = int(clean[i : i + 2], 16) / 255.0
        lin = srgb / 12.92 if srgb <= 0.04045 else ((srgb + 0.055) / 1.055) ** 2.4
        out.append(lin)
    return (out[0], out[1], out[2], alpha)


def load_palette_from_args(
    blueprint_path: str = "",
    bg_hex: str = "",
    primary_hex: str = "",
    secondary_hex: str = "",
) -> dict[str, Any]:
    """Resolve `dominant_palette` hex codes from a blueprint JSON and/or CLI overrides."""
    pal = dict(DEFAULT_PALETTE)
    if blueprint_path and os.path.exists(blueprint_path):
        with open(blueprint_path, "r", encoding="utf-8") as f:
            bp = json.load(f) or {}
        dp = bp.get("dominant_palette") if isinstance(bp.get("dominant_palette"), dict) else bp
        if isinstance(dp, dict):
            codes = [_clean_hex(c, "") for c in (dp.get("hex_codes") or [])]
            codes = [c for c in codes if c]
            if codes:
                pal["hex_codes"] = codes
            pal["background_hex"] = _clean_hex(dp.get("background_hex"), codes[0] if codes else pal["background_hex"])
            pal["primary_hex"] = _clean_hex(dp.get("primary_hex"), codes[1] if len(codes) > 1 else pal["primary_hex"])
            pal["secondary_hex"] = _clean_hex(dp.get("secondary_hex"), codes[2] if len(codes) > 2 else pal["secondary_hex"])
    if bg_hex:
        pal["background_hex"] = _clean_hex(bg_hex, pal["background_hex"])
    if primary_hex:
        pal["primary_hex"] = _clean_hex(primary_hex, pal["primary_hex"])
    if secondary_hex:
        pal["secondary_hex"] = _clean_hex(secondary_hex, pal["secondary_hex"])
    return pal


def build_stage_layout(seed: int = 42, ring_blocks: int = 16) -> list[dict[str, Any]]:
    """Compute a U-shaped terraced isometric block layout leaving center clear for Remotion cards."""
    rng = random.Random(seed)
    blocks: list[dict[str, Any]] = []
    # Perimeter towers around back & sides so upper-center/host zone stays uncluttered
    candidates = [
        (-4.2, 3.6), (-2.8, 4.1), (-1.2, 4.4), (0.6, 4.5), (2.2, 4.2), (3.8, 3.7),
        (-4.8, 2.0), (-3.8, 2.2), (3.8, 2.1), (4.9, 1.9),
        (-5.2, 0.2), (-4.0, 0.3), (4.0, 0.4), (5.2, 0.1),
        (-4.6, -1.5), (4.6, -1.4),
    ]
    for idx, (x, y) in enumerate(candidates[: max(6, ring_blocks)]):
        w = round(rng.uniform(0.72, 1.18), 2)
        d = round(rng.uniform(0.72, 1.18), 2)
        dist = math.hypot(x, y)
        h = round(rng.uniform(0.9, 2.9) + max(0.0, (dist - 3.6) * 0.45), 2)
        accent_role = "primary" if idx % 2 == 0 else "secondary"
        blocks.append(
            {
                "name": f"IsoBlock_{idx:02d}",
                "location": [round(x + rng.uniform(-0.18, 0.18), 2), round(y + rng.uniform(-0.18, 0.18), 2), round(h / 2.0, 3)],
                "dimensions": [w, d, h],
                "accent_role": accent_role,
                "bevel": 0.04,
            }
        )
    return blocks


def _make_principled_mat(bpy, name: str, hx: str, roughness: float = 0.28, metallic: float = 0.25):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(hx)
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = roughness
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def _make_emissive_mat(bpy, name: str, hx: str, strength: float = 6.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = hex_to_linear_rgba(hx)
    emit.inputs["Strength"].default_value = strength
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    if hasattr(mat, "cycles") and hasattr(mat.cycles, "emission_sampling"):
        mat.cycles.emission_sampling = "NONE"
    return mat


def _add_area_light(bpy, name: str, loc: tuple[float, float, float], target: tuple[float, float, float], hx: str, energy: float, size: float):
    from mathutils import Vector

    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = hex_to_linear_rgba(hx)[:3]
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    bpy.context.collection.objects.link(lobj)
    lobj.location = loc
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


def build_blender_scene(args: argparse.Namespace, palette: dict[str, Any], layout: list[dict[str, Any]]) -> None:
    import bpy
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = int(args.width)
    scene.render.resolution_y = int(args.height)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(args.fps)
    total_frames = max(1, int(round(args.duration * args.fps)))
    scene.frame_start = 1
    scene.frame_end = total_frames

    # World background tinted from dominant_palette.background_hex
    world = bpy.data.worlds.new("MojaIsoWorld")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs["Color"].default_value = hex_to_linear_rgba(palette["background_hex"])
        bg_node.inputs["Strength"].default_value = 0.35

    mat_floor = _make_principled_mat(bpy, "StageFloor", palette["background_hex"], roughness=0.14, metallic=0.65)
    mat_block = _make_principled_mat(bpy, "StageBlock", palette["hex_codes"][1] if len(palette["hex_codes"]) > 1 else palette["background_hex"], roughness=0.34, metallic=0.45)
    mat_primary = _make_emissive_mat(bpy, "AccentPrimary", palette["primary_hex"], strength=7.0)
    mat_secondary = _make_emissive_mat(bpy, "AccentSecondary", palette["secondary_hex"], strength=5.5)

    # Glossy floor plane
    bpy.ops.mesh.primitive_plane_add(size=36.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "GlossyStageFloor"
    floor.data.materials.append(mat_floor)

    # Subtle glowing podium ring marking host/stage anchor
    bpy.ops.mesh.primitive_torus_add(
        major_radius=2.15,
        minor_radius=0.04,
        major_segments=64,
        minor_segments=12,
        location=(0.0, -0.35, 0.05),
    )
    ring = bpy.context.active_object
    ring.name = "StageAccentRing"
    ring.data.materials.append(mat_primary)

    # Procedural isometric blocks + emissive top trim strips
    for spec in layout:
        w, d, h = spec["dimensions"]
        x, y, z = spec["location"]
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z))
        blk = bpy.context.active_object
        blk.name = spec["name"]
        blk.scale = (w, d, h)
        blk.data.materials.append(mat_block)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, h + 0.03))
        cap = bpy.context.active_object
        cap.name = f"{spec['name']}_AccentCap"
        cap.scale = (w * 0.92, d * 0.92, 0.05)
        cap.data.materials.append(mat_primary if spec["accent_role"] == "primary" else mat_secondary)

    # Three-point studio lighting anchored to dominant_palette
    _add_area_light(bpy, "KeyLight", (-5.5, -5.0, 7.5), (0.0, 1.5, 1.0), "#f8fafc", energy=480.0, size=4.5)
    _add_area_light(bpy, "PrimaryRim", (6.0, 2.5, 5.0), (0.0, 1.5, 1.2), palette["primary_hex"], energy=360.0, size=3.5)
    _add_area_light(bpy, "SecondaryRim", (-6.2, 4.0, 4.2), (0.0, 1.8, 1.1), palette["secondary_hex"], energy=260.0, size=3.0)

    # Isometric orthographic camera with subtle seamless-loop parallax drift
    cam_data = bpy.data.cameras.new(name="IsoCamera")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 11.5
    cam_obj = bpy.data.objects.new(name="IsoCamera", object_data=cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    base_loc = Vector((7.6, -7.8, 7.2))
    target = Vector((0.0, 1.4, 1.45))
    for frame in (1, max(2, total_frames // 2), total_frames):
        tau = 2.0 * math.pi * ((frame - 1) / float(max(1, total_frames)))
        cam_obj.location = (
            base_loc.x + 0.35 * math.sin(tau),
            base_loc.y + 0.25 * math.cos(tau),
            base_loc.z + 0.12 * math.sin(tau),
        )
        direction = target - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=frame)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=frame)

    if args.save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))

    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=os.path.abspath(args.export_glb),
            export_format="GLB",
            use_selection=False,
            export_materials="EXPORT",
            export_lights=False,
            export_cameras=False,
        )

    if args.render_mp4:
        os.makedirs(os.path.dirname(os.path.abspath(args.render_mp4)), exist_ok=True)
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = int(args.samples)
        scene.cycles.use_denoising = False
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
        scene.render.filepath = os.path.abspath(args.render_mp4)
        bpy.ops.render.render(animation=True)


def _extract_script_argv(argv: list[str]) -> list[str]:
    if "--" in argv:
        return argv[argv.index("--") + 1 :]
    return argv[1:]


def main(argv: list[str] | None = None) -> int:
    raw = _extract_script_argv(sys.argv if argv is None else argv)
    parser = argparse.ArgumentParser(description="Build a palette-matched procedural 3D isometric stage in Blender.")
    parser.add_argument("--blueprint", default="", help="Optional blueprint JSON (e.g., drive_blueprint.json)")
    parser.add_argument("--bg", default="", help="Override background hex (#rrggbb)")
    parser.add_argument("--primary", default="", help="Override primary accent hex (#rrggbb)")
    parser.add_argument("--secondary", default="", help="Override secondary accent hex (#rrggbb)")
    parser.add_argument("--seed", type=int, default=42, help="Layout RNG seed")
    parser.add_argument("--blocks", type=int, default=16, help="Number of perimeter isometric blocks")
    parser.add_argument("--width", type=int, default=1080, help="Render width")
    parser.add_argument("--height", type=int, default=1920, help="Render height")
    parser.add_argument("--fps", type=int, default=30, help="Loop FPS")
    parser.add_argument("--duration", type=float, default=8.0, help="Loop duration in seconds")
    parser.add_argument("--samples", type=int, default=8, help="Cycles CPU samples per frame")
    parser.add_argument("--export-glb", default="", help="Output .glb path")
    parser.add_argument("--render-mp4", default="", help="Output .mp4 loop path")
    parser.add_argument("--save-blend", default="", help="Optional .blend output path")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved palette & layout JSON without calling bpy")
    args = parser.parse_args(raw)

    palette = load_palette_from_args(args.blueprint, args.bg, args.primary, args.secondary)
    layout = build_stage_layout(seed=args.seed, ring_blocks=args.blocks)

    if args.dry_run:
        print(json.dumps({"palette": palette, "block_count": len(layout), "blocks": layout}, indent=2))
        return 0

    try:
        import bpy  # noqa: F401
    except ImportError:
        print(
            "ERROR: Blender's `bpy` module is not available in this Python environment. "
            "Run via `blender --background --python tools/blender_stage_builder.py -- ...` "
            "or pass --dry-run to preview the layout JSON.",
            file=sys.stderr,
        )
        return 1

    build_blender_scene(args, palette, layout)
    print(
        f"Built isometric stage with palette={palette['background_hex']}/{palette['primary_hex']}/{palette['secondary_hex']} "
        f"({len(layout)} blocks)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
