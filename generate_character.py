"""Procedural Blender 3D atmospheric cityscape stage generator for Moja Shorts.

Builds a dark isometric-inspired 3D cityscape/block skyline with zero-noise
Mist-pass blue-slate fog, subtle glowing blue (#3b82f6) and yellow (#facc15)
accents, a sleek glossy dark floor plane, and an animated stylized 3D robotic
presenter framed cleanly in the lower-center so Remotion's top kinetic captions
and center glassmorphism UI cards sit over open atmospheric sky.

All animations are strictly periodic over --duration (default 12s / 360 frames)
so the rendered clip loops seamlessly inside Remotion for 24-30s+ Shorts.

Usage:
    blender --background --factory-startup --python generate_character.py -- \
        --output stage_output.mp4 \
        --width 1080 --height 1920 \
        --render-width 720 --render-height 1280 \
        --fps 30 --duration 12 --samples 4
"""

import argparse
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector


# ---------------- PALETTE (matching Remotion UI system) ----------------
HEX_BG = "#070c17"
HEX_FOG = "#16233b"
HEX_FLOOR = "#090e18"
HEX_BLOCK_DARK = "#0f1728"
HEX_BLOCK_MID = "#162138"
HEX_BLOCK_LIGHT = "#1d2c4a"
HEX_BLUE = "#3b82f6"
HEX_CYAN = "#38bdf8"
HEX_EMERALD = "#22c55e"
HEX_YELLOW = "#facc15"
HEX_ARMOR = "#222c40"
HEX_ARMOR_DARK = "#121826"
HEX_METAL = "#8091ab"
HEX_VISOR = "#050810"
# -----------------------------------------------------------------------


def srgb_channel_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_color: str, alpha: float = 1.0):
    h = hex_color.lstrip("#")
    r = srgb_channel_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_channel_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_channel_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Render 9:16 3D cityscape loop.")
    parser.add_argument("--output", default="stage_output.mp4", help="Output MP4 path")
    parser.add_argument("--width", type=int, default=1080, help="Final video width")
    parser.add_argument("--height", type=int, default=1920, help="Final video height")
    parser.add_argument("--render-width", type=int, default=720, help="Cycles render width")
    parser.add_argument("--render-height", type=int, default=1280, help="Cycles render height")
    parser.add_argument("--fps", type=int, default=30, help="Frame rate")
    parser.add_argument(
        "--duration", type=float, default=12.0, help="Seamless loop duration in seconds"
    )
    parser.add_argument("--samples", type=int, default=4, help="Cycles CPU samples per frame")
    parser.add_argument("--scene-seed", type=int, default=42, help="Cityscape layout seed")
    parser.add_argument(
        "--preview-frames",
        default="",
        help="Optional comma-separated frame numbers to render (e.g. 1,180,359)",
    )
    parser.add_argument(
        "--keep-frames-dir",
        default="",
        help="Optional directory to keep rendered PNG frames",
    )
    parser.add_argument(
        "--no-encode",
        action="store_true",
        help="Skip FFmpeg encoding (useful when rendering preview frames)",
    )
    return parser.parse_args(argv)


def set_bsdf_input(bsdf, names, value):
    for name in names:
        sock = bsdf.inputs.get(name)
        if sock is not None:
            sock.default_value = value
            return True
    return False


def make_material(
    name: str,
    hex_color: str,
    metallic: float = 0.0,
    roughness: float = 0.5,
    specular: float = 0.5,
    coat_weight: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")

    set_bsdf_input(bsdf, ["Base Color"], hex_to_rgba(hex_color))
    set_bsdf_input(bsdf, ["Metallic"], metallic)
    set_bsdf_input(bsdf, ["Roughness"], roughness)
    set_bsdf_input(bsdf, ["Specular IOR Level", "Specular"], specular)
    set_bsdf_input(bsdf, ["Coat Weight", "Clearcoat"], coat_weight)
    return mat


def make_emission_material(
    name: str, hex_color: str, strength: float = 6.0, light_sample: bool = False
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = hex_to_rgba(hex_color)
    emit.inputs["Strength"].default_value = strength
    links.new(emit.outputs["Emission"], out.inputs["Surface"])

    # Disable MIS light sampling on decorative glows so Cycles CPU skips heavy light trees
    if hasattr(mat, "cycles") and hasattr(mat.cycles, "emission_sampling"):
        mat.cycles.emission_sampling = "AUTO" if light_sample else "NONE"
    return mat


def set_smooth(obj):
    if obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def add_bevel(obj, width: float = 0.03, segments: int = 2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "NONE"
    return mod


def create_empty(name: str, location=(0, 0, 0), parent=None):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty.location = location
    if parent is not None:
        empty.parent = parent
    return empty


def add_box(
    name: str,
    size,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    mat=None,
    parent=None,
    bevel=0.0,
    segments=2,
    smooth=True,
):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        add_bevel(obj, width=bevel, segments=segments)
    if smooth:
        set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def add_cylinder(
    name: str,
    radius: float,
    depth: float,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    vertices: int = 40,
    mat=None,
    parent=None,
    bevel: float = 0.0,
    segments: int = 2,
):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    if bevel > 0.0:
        add_bevel(obj, width=bevel, segments=segments)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def add_sphere(
    name: str,
    radius: float,
    location=(0, 0, 0),
    scale=(1, 1, 1),
    segments: int = 28,
    rings: int = 14,
    mat=None,
    parent=None,
):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, radius=radius, location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def add_torus(
    name: str,
    major_radius: float,
    minor_radius: float,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    major_segments: int = 64,
    minor_segments: int = 12,
    mat=None,
    parent=None,
):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def add_area_light(name: str, location, target, color_rgb, energy: float, size: float):
    light_data = bpy.data.lights.new(name=name, type="AREA")
    light_data.energy = energy
    light_data.color = color_rgb
    light_data.size = size
    light_obj = bpy.data.objects.new(name=name, object_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = location

    direction = Vector(target) - Vector(location)
    light_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light_obj


def build_cityscape_stage(mats, seed: int):
    rng = random.Random(seed)

    # Sleek glossy dark floor plane catching soft presenter + skyline reflections
    add_box(
        "GlossyStudioFloor",
        size=(36.0, 36.0, 0.2),
        location=(0.0, 4.0, -0.1),
        mat=mats["floor"],
        smooth=False,
    )

    # Minimal flush recessed anchor rings beneath the presenter's feet
    add_torus(
        "FloorAnchorBlue",
        major_radius=0.92,
        minor_radius=0.014,
        location=(0.0, 0.0, 0.008),
        mat=mats["blue_glow_soft"],
    )
    add_torus(
        "FloorAnchorOuter",
        major_radius=1.55,
        minor_radius=0.009,
        location=(0.0, 0.0, 0.006),
        mat=mats["cyan_glow_dim"],
    )
    add_torus(
        "FloorAnchorYellow",
        major_radius=0.62,
        minor_radius=0.008,
        location=(0.0, 0.0, 0.009),
        mat=mats["yellow_glow_soft"],
    )

    # Isometric-inspired stepped architectural cityscape blocks
    city_root = create_empty("CityscapeRoot", location=(0.0, 0.0, 0.0))
    block_mats = [mats["block_dark"], mats["block_mid"], mats["block_light"]]

    # Hand-placed framing monoliths (left/right corridors & rear skyline)
    rows = [
        # (y_center, x_positions, height_range, footprint_range, rot_deg)
        (2.8, [-2.95, -1.85, 1.85, 2.95], (1.2, 3.0), (0.72, 1.05), 45.0),
        (4.6, [-4.1, -2.7, -1.35, 1.35, 2.7, 4.1], (1.8, 4.6), (0.85, 1.35), 45.0),
        (6.8, [-5.0, -3.4, -1.9, -0.35, 1.1, 2.55, 4.0, 5.2], (2.6, 6.2), (1.0, 1.55), 45.0),
        (9.6, [-6.2, -4.4, -2.6, -0.9, 0.85, 2.5, 4.3, 6.1], (3.4, 7.6), (1.2, 1.9), 45.0),
        (12.8, [-7.2, -5.0, -2.8, -0.6, 1.5, 3.6, 5.8, 7.5], (4.2, 8.8), (1.45, 2.2), 45.0),
    ]

    glow_idx = 0
    block_idx = 0
    for row_i, (ry, xs, h_rng, f_rng, base_rot) in enumerate(rows):
        for bx in xs:
            w = rng.uniform(*f_rng)
            d = rng.uniform(*f_rng)
            h = rng.uniform(*h_rng)
            # Keep the center-rear lane slightly lower so upper sky stays spacious for cards
            if abs(bx) < 1.5 and row_i <= 1:
                h *= 0.65
            elif abs(bx) > 2.4:
                h *= 1.12

            jx = bx + rng.uniform(-0.22, 0.22)
            jy = ry + rng.uniform(-0.35, 0.35)
            rz = math.radians(base_rot + rng.choice([0.0, 90.0]))

            bmat = block_mats[(block_idx + row_i) % len(block_mats)]
            add_box(
                f"CityBlock_{block_idx}",
                size=(w, d, h),
                location=(jx, jy, h * 0.5),
                rotation=(0.0, 0.0, rz),
                mat=bmat,
                parent=city_root,
                bevel=0.04,
                segments=2,
                smooth=False,
            )

            # Stepped rooftop cap on some towers for crisp isometric block silhouette
            if rng.random() < 0.55:
                cap_h = rng.uniform(0.22, 0.55)
                add_box(
                    f"CityCap_{block_idx}",
                    size=(w * 0.68, d * 0.68, cap_h),
                    location=(jx, jy, h + cap_h * 0.5),
                    rotation=(0.0, 0.0, rz),
                    mat=mats["block_dark"],
                    parent=city_root,
                    bevel=0.025,
                    segments=2,
                    smooth=False,
                )

            # Subtle glowing architectural trim / window bars on front-facing edges
            if rng.random() < 0.72:
                accent_choice = rng.random()
                if accent_choice < 0.52:
                    emat = mats["blue_glow_soft"]
                elif accent_choice < 0.80:
                    emat = mats["cyan_glow_dim"]
                else:
                    emat = mats["yellow_glow_soft"]

                strip_z = rng.uniform(h * 0.38, h * 0.86)
                face_dist = min(w, d) * 0.505
                # Horizontal neon floor-band accent
                add_box(
                    f"CityBand_{glow_idx}",
                    size=(w * 0.72, 0.04, 0.055),
                    location=(jx, jy - face_dist * 0.85, strip_z),
                    rotation=(0.0, 0.0, rz),
                    mat=emat,
                    parent=city_root,
                    smooth=False,
                )
                glow_idx += 1

            # Occasional vertical skyline light strip on hero flanking blocks
            if abs(bx) >= 1.7 and row_i in (0, 1, 2) and rng.random() < 0.65:
                vmat = mats["yellow_glow_soft"] if bx < 0 and rng.random() < 0.4 else mats["blue_glow"]
                add_box(
                    f"CityVert_{glow_idx}",
                    size=(0.05, 0.05, h * 0.68),
                    location=(
                        jx + (-0.32 if bx > 0 else 0.32),
                        jy - min(w, d) * 0.54,
                        h * 0.46,
                    ),
                    rotation=(0.0, 0.0, rz),
                    mat=vmat,
                    parent=city_root,
                    smooth=False,
                )
                glow_idx += 1

            block_idx += 1

    # Subtle glowing isometric data cubes drifting smoothly across mid-ground
    particles = []
    particle_specs = [
        (-1.35, 1.35, 2.35, 0.095, "blue_glow_soft"),
        (1.45, 1.65, 2.65, 0.085, "yellow_glow_soft"),
        (-2.05, 2.25, 3.25, 0.11, "cyan_glow_dim"),
        (2.15, 2.05, 1.95, 0.09, "blue_glow_soft"),
        (-1.05, 2.85, 3.65, 0.08, "emerald_glow_soft"),
        (0.95, 3.15, 3.45, 0.075, "yellow_glow_soft"),
    ]
    for idx, (x, y, z, s, mkey) in enumerate(particle_specs):
        cube = add_box(
            f"FloatingBlock_{idx}",
            size=(s, s, s),
            location=(x, y, z),
            rotation=(math.radians(35), math.radians(45), 0.0),
            mat=mats[mkey],
            bevel=0.012,
            segments=1,
            smooth=False,
        )
        particles.append((cube, (x, y, z), idx))

    return {"particles": particles}


def build_presenter(mats):
    # Feet rest directly on glossy floor (z = 0.0)
    root = create_empty("HostRoot", location=(0.0, 0.0, 0.0))

    # --- Legs & Feet ---
    for side, sx in (("Left", -0.18), ("Right", 0.18)):
        add_box(
            f"Foot_{side}",
            size=(0.19, 0.29, 0.095),
            location=(sx, -0.04, 0.0475),
            mat=mats["armor_dark"],
            parent=root,
            bevel=0.024,
            segments=3,
        )
        add_box(
            f"FootTrim_{side}",
            size=(0.13, 0.035, 0.026),
            location=(sx, -0.18, 0.04),
            mat=mats["blue_glow"],
            parent=root,
            bevel=0.007,
            segments=2,
        )
        add_cylinder(
            f"Shin_{side}",
            radius=0.072,
            depth=0.36,
            location=(sx, 0.0, 0.27),
            mat=mats["armor"],
            parent=root,
            bevel=0.014,
        )
        add_sphere(
            f"Knee_{side}",
            radius=0.078,
            location=(sx, 0.0, 0.46),
            mat=mats["metal"],
            parent=root,
        )
        add_cylinder(
            f"Thigh_{side}",
            radius=0.082,
            depth=0.29,
            location=(sx, 0.0, 0.62),
            mat=mats["armor"],
            parent=root,
            bevel=0.014,
        )

    # --- Pelvis & Waist ---
    add_box(
        "Pelvis",
        size=(0.48, 0.30, 0.15),
        location=(0.0, 0.0, 0.78),
        mat=mats["armor_dark"],
        parent=root,
        bevel=0.034,
    )
    add_cylinder(
        "WaistCore",
        radius=0.14,
        depth=0.15,
        location=(0.0, 0.0, 0.91),
        mat=mats["metal"],
        parent=root,
    )

    # --- Torso Pivot ---
    torso_pivot = create_empty("TorsoPivot", location=(0.0, 0.0, 0.94), parent=root)

    add_box(
        "ChestMain",
        size=(0.62, 0.36, 0.54),
        location=(0.0, 0.0, 0.29),
        mat=mats["armor"],
        parent=torso_pivot,
        bevel=0.075,
        segments=4,
    )
    add_box(
        "ChestFrontPlate",
        size=(0.42, 0.08, 0.34),
        location=(0.0, -0.175, 0.31),
        mat=mats["armor_dark"],
        parent=torso_pivot,
        bevel=0.028,
        segments=3,
    )
    # Glowing blue outer core + yellow inner center
    add_torus(
        "ChestCoreRing",
        major_radius=0.092,
        minor_radius=0.017,
        location=(0.0, -0.216, 0.315),
        rotation=(math.radians(90), 0.0, 0.0),
        mat=mats["blue_glow"],
        parent=torso_pivot,
    )
    chest_core = add_cylinder(
        "ChestCoreCenter",
        radius=0.05,
        depth=0.02,
        location=(0.0, -0.216, 0.315),
        rotation=(math.radians(90), 0.0, 0.0),
        mat=mats["yellow_glow_bright"],
        parent=torso_pivot,
    )
    for side, sx in (("Left", -0.26), ("Right", 0.26)):
        add_box(
            f"CollarAccent_{side}",
            size=(0.055, 0.22, 0.028),
            location=(sx, -0.02, 0.565),
            mat=mats["cyan_glow_soft"],
            parent=torso_pivot,
            bevel=0.007,
        )

    # --- Neck & Head Pivot ---
    add_cylinder(
        "Neck",
        radius=0.088,
        depth=0.13,
        location=(0.0, 0.0, 0.59),
        mat=mats["metal"],
        parent=torso_pivot,
    )
    head_pivot = create_empty("HeadPivot", location=(0.0, 0.0, 0.65), parent=torso_pivot)

    add_box(
        "HeadShell",
        size=(0.55, 0.43, 0.43),
        location=(0.0, 0.0, 0.235),
        mat=mats["armor"],
        parent=head_pivot,
        bevel=0.105,
        segments=4,
    )
    add_box(
        "Visor",
        size=(0.44, 0.08, 0.28),
        location=(0.0, -0.20, 0.24),
        mat=mats["visor"],
        parent=head_pivot,
        bevel=0.044,
        segments=3,
    )
    eyes = []
    for side, ex in (("Left", -0.105), ("Right", 0.105)):
        eye = add_box(
            f"Eye_{side}",
            size=(0.072, 0.024, 0.09),
            location=(ex, -0.242, 0.275),
            mat=mats["yellow_glow_bright"],
            parent=head_pivot,
            bevel=0.018,
            segments=2,
        )
        eyes.append(eye)

    mouth_bars = []
    for i in range(5):
        mx = (i - 2) * 0.041
        bar = add_box(
            f"MouthBar_{i}",
            size=(0.021, 0.018, 0.026),
            location=(mx, -0.242, 0.172),
            mat=mats["cyan_glow_soft"],
            parent=head_pivot,
            bevel=0.005,
            segments=2,
        )
        mouth_bars.append(bar)

    for side, sx in (("Left", -0.298), ("Right", 0.298)):
        add_cylinder(
            f"EarPod_{side}",
            radius=0.082,
            depth=0.068,
            location=(sx, 0.0, 0.235),
            rotation=(0.0, math.radians(90), 0.0),
            mat=mats["armor_dark"],
            parent=head_pivot,
            bevel=0.014,
        )
        add_torus(
            f"EarRing_{side}",
            major_radius=0.066,
            minor_radius=0.011,
            location=(sx + (0.035 if sx > 0 else -0.035), 0.0, 0.235),
            rotation=(0.0, math.radians(90), 0.0),
            mat=mats["blue_glow"],
            parent=head_pivot,
        )

    add_cylinder(
        "AntennaStem",
        radius=0.015,
        depth=0.13,
        location=(0.0, 0.0, 0.495),
        mat=mats["metal"],
        parent=head_pivot,
    )
    add_sphere(
        "AntennaTip",
        radius=0.036,
        location=(0.0, 0.0, 0.57),
        mat=mats["emerald_glow"],
        parent=head_pivot,
    )

    # --- Arms ---
    arm_pivots = {}
    for side, sign in (("Left", -1.0), ("Right", 1.0)):
        shoulder = create_empty(
            f"{side}ShoulderPivot", location=(sign * 0.40, 0.0, 0.46), parent=torso_pivot
        )
        add_sphere(
            f"ShoulderJoint_{side}",
            radius=0.09,
            location=(0.0, 0.0, 0.0),
            mat=mats["metal"],
            parent=shoulder,
        )
        add_cylinder(
            f"UpperArm_{side}",
            radius=0.065,
            depth=0.27,
            location=(0.0, 0.0, -0.155),
            mat=mats["armor"],
            parent=shoulder,
            bevel=0.014,
        )
        elbow = create_empty(
            f"{side}ElbowPivot", location=(0.0, 0.0, -0.30), parent=shoulder
        )
        add_sphere(
            f"ElbowJoint_{side}",
            radius=0.065,
            location=(0.0, 0.0, 0.0),
            mat=mats["metal"],
            parent=elbow,
        )
        add_cylinder(
            f"Forearm_{side}",
            radius=0.061,
            depth=0.25,
            location=(0.0, 0.0, -0.145),
            mat=mats["armor"],
            parent=elbow,
            bevel=0.013,
        )
        add_torus(
            f"WristGlow_{side}",
            major_radius=0.064,
            minor_radius=0.011,
            location=(0.0, 0.0, -0.245),
            mat=mats["blue_glow"] if side == "Left" else mats["yellow_glow"],
            parent=elbow,
        )
        add_sphere(
            f"Hand_{side}",
            radius=0.07,
            location=(0.0, -0.01, -0.31),
            scale=(0.85, 1.0, 1.15),
            mat=mats["armor_dark"],
            parent=elbow,
        )
        arm_pivots[side] = (shoulder, elbow)

    return {
        "root": root,
        "torso": torso_pivot,
        "head": head_pivot,
        "eyes": eyes,
        "mouth_bars": mouth_bars,
        "chest_core": chest_core,
        "arms": arm_pivots,
    }


def setup_lighting_and_world(scene):
    world = bpy.data.worlds.new("CityscapeWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = hex_to_rgba(HEX_BG)
        bg.inputs["Strength"].default_value = 0.65

    # Configure Mist pass for crisp, zero-noise blue-slate atmospheric depth fog
    world.mist_settings.use_mist = True
    world.mist_settings.start = 4.6
    world.mist_settings.depth = 13.5
    world.mist_settings.falloff = "QUADRATIC"

    # Four focused studio lights (keeps Cycles CPU fast)
    add_area_light(
        "KeyLight",
        location=(-2.8, -3.5, 3.6),
        target=(0.0, 0.0, 1.25),
        color_rgb=(0.94, 0.96, 1.0),
        energy=300.0,
        size=2.4,
    )
    add_area_light(
        "FillLight",
        location=(3.1, -2.7, 2.2),
        target=(0.0, 0.0, 1.2),
        color_rgb=(0.56, 0.76, 1.0),
        energy=135.0,
        size=3.2,
    )
    add_area_light(
        "RimLightCyan",
        location=(2.4, 2.2, 2.8),
        target=(0.0, 0.0, 1.35),
        color_rgb=hex_to_rgba(HEX_CYAN)[:3],
        energy=340.0,
        size=1.8,
    )
    add_area_light(
        "RimLightYellow",
        location=(-2.4, 2.0, 1.55),
        target=(0.0, 0.0, 1.05),
        color_rgb=hex_to_rgba(HEX_YELLOW)[:3],
        energy=185.0,
        size=1.5,
    )


def setup_camera(scene, focus_target):
    cam_data = bpy.data.cameras.new("StageCamera")
    cam_data.lens = 36.0
    cam_data.sensor_width = 36.0
    cam_data.dof.use_dof = False

    cam_obj = bpy.data.objects.new("StageCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = focus_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    return cam_obj


def animate_scene_seamless(stage, rig, cam_obj, total_frames: int):
    """All curves use integer multiples of 2*pi*u so frame N loops cleanly into frame 1."""
    torso = rig["torso"]
    head = rig["head"]
    left_shoulder, left_elbow = rig["arms"]["Left"]
    right_shoulder, right_elbow = rig["arms"]["Right"]
    eyes = rig["eyes"]
    mouth_bars = rig["mouth_bars"]
    chest_core = rig["chest_core"]
    particles = stage["particles"]

    step = 2
    blink_phases = [0.22, 0.56, 0.84]
    frames = list(range(1, total_frames + 1, step))
    if frames[-1] != total_frames + 1:
        frames.append(total_frames + 1)

    for f in frames:
        u = (f - 1) / float(total_frames)
        tau = 2.0 * math.pi * u

        # Torso idle breathing & slight presenter turn
        torso.location.z = 0.94 + 0.014 * math.sin(2.0 * tau)
        torso.rotation_euler = (
            math.radians(1.6 * math.sin(tau)),
            0.0,
            math.radians(4.8 * math.sin(tau)),
        )
        torso.keyframe_insert(data_path="location", frame=f)
        torso.keyframe_insert(data_path="rotation_euler", frame=f)

        # Head nods & gentle gaze sway
        head.rotation_euler = (
            math.radians(3.8 * math.sin(3.0 * tau + 0.3) - 2.0),
            math.radians(2.6 * math.sin(2.0 * tau)),
            math.radians(7.2 * math.sin(tau + 0.5)),
        )
        head.keyframe_insert(data_path="rotation_euler", frame=f)

        # Expressive open-arm presenter gestures (strictly periodic)
        r_raise = 0.42 + 0.36 * math.sin(tau - 0.6) + 0.14 * math.sin(2.0 * tau)
        l_raise = 0.34 + 0.30 * math.sin(tau + 1.9) + 0.10 * math.sin(2.0 * tau + 0.8)

        right_shoulder.rotation_euler = (
            math.radians(-16.0 - 26.0 * r_raise + 5.0 * math.sin(2.0 * tau)),
            math.radians(-22.0 - 18.0 * r_raise),
            math.radians(10.0 + 6.0 * math.sin(tau)),
        )
        right_elbow.rotation_euler = (
            math.radians(-24.0 - 22.0 * r_raise + 5.0 * math.sin(3.0 * tau)),
            math.radians(-14.0 * r_raise),
            0.0,
        )

        left_shoulder.rotation_euler = (
            math.radians(-14.0 - 24.0 * l_raise + 5.0 * math.sin(2.0 * tau + 1.1)),
            math.radians(22.0 + 18.0 * l_raise),
            math.radians(-10.0 - 6.0 * math.sin(tau + 0.7)),
        )
        left_elbow.rotation_euler = (
            math.radians(-20.0 - 20.0 * l_raise + 5.0 * math.sin(3.0 * tau + 0.8)),
            math.radians(14.0 * l_raise),
            0.0,
        )

        for obj in (right_shoulder, right_elbow, left_shoulder, left_elbow):
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

        # Natural eye blinks
        eye_scale_z = 1.0
        for bp in blink_phases:
            d = min(abs(u - bp), 1.0 - abs(u - bp))
            if d < 0.015:
                eye_scale_z = min(eye_scale_z, max(0.08, (d / 0.015) ** 1.6))
        for eye in eyes:
            eye.scale.z = eye_scale_z
            eye.keyframe_insert(data_path="scale", frame=f)

        # Speaking audio-waveform mouth bars
        for i, bar in enumerate(mouth_bars):
            freq = 6 + i * 2
            bar_h = 0.58 + 1.05 * (0.5 + 0.5 * math.sin(freq * tau + i * 1.1)) * (
                1.0 - 0.16 * abs(i - 2)
            )
            bar.scale.z = bar_h
            bar.keyframe_insert(data_path="scale", frame=f)

        # Chest core gentle pulse
        pulse = 0.92 + 0.16 * math.sin(4.0 * tau)
        chest_core.scale = (pulse, pulse, 1.0)
        chest_core.keyframe_insert(data_path="scale", frame=f)

        # Floating isometric data blocks (exact seamless orbits)
        for cube, (bx, by, bz), idx in particles:
            cube.location = (
                bx + 0.12 * math.sin(tau + idx * 1.1),
                by + 0.08 * math.cos(tau + idx * 0.9),
                bz + 0.16 * math.sin(2.0 * tau + idx * 1.4),
            )
            cube.rotation_euler = (
                math.radians(35) + tau * (1 if idx % 2 == 0 else -1),
                math.radians(45) + tau,
                0.0,
            )
            cube.keyframe_insert(data_path="location", frame=f)
            cube.keyframe_insert(data_path="rotation_euler", frame=f)

        # Seamless gentle camera sway (keeps lower-center host & open upper sky)
        cam_obj.location = (
            0.34 * math.sin(tau),
            -6.05 + 0.24 * math.cos(tau),
            1.65 + 0.08 * math.sin(tau),
        )
        cam_obj.keyframe_insert(data_path="location", frame=f)


def setup_compositor(scene):
    scene.view_layers[0].use_pass_mist = True
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"

    if hasattr(scene, "node_tree"):
        # Blender 4.x legacy compositor API
        scene.use_nodes = True
        tree = scene.node_tree
        nodes = tree.nodes
        links = tree.links
        nodes.clear()

        rl = nodes.new("CompositorNodeRLayers")

        # Atmospheric blue-slate Mist-pass depth fog (fast, noise-free)
        fog_color = nodes.new("CompositorNodeRGB")
        fog_color.outputs[0].default_value = hex_to_rgba(HEX_FOG)

        mist_scale = nodes.new("CompositorNodeMath")
        mist_scale.operation = "MULTIPLY"
        mist_scale.inputs[1].default_value = 0.82
        mist_scale.use_clamp = True

        mix_fog = nodes.new("CompositorNodeMixRGB")
        mix_fog.blend_type = "MIX"

        # Subtle bloom around emissive city accents & presenter visor/core
        glare = nodes.new("CompositorNodeGlare")
        glare.glare_type = "FOG_GLOW"
        glare.quality = "MEDIUM"
        glare.threshold = 1.75
        glare.size = 7
        glare.mix = -0.22

        comp = nodes.new("CompositorNodeComposite")

        links.new(rl.outputs["Mist"], mist_scale.inputs[0])
        links.new(mist_scale.outputs["Value"], mix_fog.inputs["Fac"])
        links.new(rl.outputs["Image"], mix_fog.inputs[1])
        links.new(fog_color.outputs["RGBA"], mix_fog.inputs[2])
        links.new(mix_fog.outputs["Image"], glare.inputs["Image"])
        links.new(glare.outputs["Image"], comp.inputs["Image"])
    else:
        # Blender 5.0+ node-group compositor API
        tree = bpy.data.node_groups.new("StageComp", "CompositorNodeTree")
        scene.compositing_node_group = tree
        nodes = tree.nodes
        links = tree.links

        rl = nodes.new("CompositorNodeRLayers")

        # Atmospheric blue-slate Mist-pass depth fog (fast, noise-free)
        mist_scale = nodes.new("ShaderNodeMath")
        mist_scale.operation = "MULTIPLY"
        mist_scale.inputs[1].default_value = 0.82
        mist_scale.use_clamp = True

        mix_fog = nodes.new("ShaderNodeMix")
        mix_fog.data_type = "RGBA"
        mix_fog.blend_type = "MIX"
        if hasattr(mix_fog, "clamp_factor"):
            mix_fog.clamp_factor = True

        def find_rgba_socket(sockets, name):
            for sock in sockets:
                if sock.name == name and sock.type == "RGBA":
                    return sock
            return sockets[name]

        mix_a = find_rgba_socket(mix_fog.inputs, "A")
        mix_b = find_rgba_socket(mix_fog.inputs, "B")
        mix_out = find_rgba_socket(mix_fog.outputs, "Result")
        mix_b.default_value = hex_to_rgba(HEX_FOG)

        # Subtle bloom around emissive city accents & presenter visor/core
        glare = nodes.new("CompositorNodeGlare")
        if "Type" in glare.inputs:
            glare.inputs["Type"].default_value = "Fog Glow"
        if "Quality" in glare.inputs:
            glare.inputs["Quality"].default_value = "Medium"
        if "Threshold" in glare.inputs:
            glare.inputs["Threshold"].default_value = 1.75
        if "Size" in glare.inputs:
            glare.inputs["Size"].default_value = 0.65
        if "Mix" in glare.inputs:
            glare.inputs["Mix"].default_value = -0.22
        elif "Strength" in glare.inputs:
            glare.inputs["Strength"].default_value = 0.35

        out = nodes.new("NodeGroupOutput")
        tree.interface.new_socket(
            name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
        )

        links.new(rl.outputs["Mist"], mist_scale.inputs[0])
        links.new(mist_scale.outputs["Value"], mix_fog.inputs["Factor"])
        links.new(rl.outputs["Image"], mix_a)
        links.new(mix_out, glare.inputs["Image"])
        links.new(glare.outputs["Image"], out.inputs["Image"])


def configure_render(scene, args, total_frames: int):
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.fps = args.fps
    scene.render.resolution_x = args.render_width
    scene.render.resolution_y = args.render_height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.06
    scene.cycles.use_light_tree = False
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 0
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 1
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 4.0
    scene.cycles.use_denoising = False

    try:
        denoiser_prop = scene.cycles.bl_rna.properties.get("denoiser")
        available = (
            [item.identifier for item in denoiser_prop.enum_items]
            if denoiser_prop
            else []
        )
        if "OPENIMAGEDENOISE" in available:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.use_denoising = True
            print("Enabled OpenImageDenoise for Cycles CPU.")
    except Exception as exc:
        print(f"Denoising disabled (fallback): {exc}")

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        try:
            scene.view_settings.view_transform = "Filmic"
            scene.view_settings.look = "Medium High Contrast"
        except Exception:
            pass
    scene.view_settings.exposure = 0.18

    scene.render.use_persistent_data = True
    setup_compositor(scene)


def encode_mp4(frames_dir: str, output_path: str, fps: int, width: int, height: int):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH; cannot encode stage_output.mp4")

    out_abs = os.path.abspath(output_path)
    out_dir = os.path.dirname(out_abs)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    cmd = [
        ffmpeg,
        "-y",
        "-framerate",
        str(fps),
        "-start_number",
        "1",
        "-i",
        os.path.join(frames_dir, "frame_%04d.png"),
        "-vf",
        f"hqdn3d=2.2:1.8:3.8:3.2,scale={width}:{height}:flags=lanczos",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "21",
        "-preset",
        "fast",
        "-an",
        "-movflags",
        "+faststart",
        out_abs,
    ]
    print("Running FFmpeg:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print(f"Encoded {out_abs}")


def main():
    args = parse_args()
    total_frames = max(1, int(round(args.duration * args.fps)))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    mats = {
        "floor": make_material(
            "GlossyFloorMat", HEX_FLOOR, metallic=0.52, roughness=0.16, coat_weight=0.55
        ),
        "block_dark": make_material(
            "BlockDarkMat", HEX_BLOCK_DARK, metallic=0.35, roughness=0.45
        ),
        "block_mid": make_material(
            "BlockMidMat", HEX_BLOCK_MID, metallic=0.30, roughness=0.48
        ),
        "block_light": make_material(
            "BlockLightMat", HEX_BLOCK_LIGHT, metallic=0.25, roughness=0.52
        ),
        "armor": make_material(
            "ArmorMat", HEX_ARMOR, metallic=0.44, roughness=0.28, coat_weight=0.24
        ),
        "armor_dark": make_material(
            "ArmorDarkMat", HEX_ARMOR_DARK, metallic=0.38, roughness=0.36
        ),
        "metal": make_material("MetalMat", HEX_METAL, metallic=0.88, roughness=0.24),
        "visor": make_material(
            "VisorMat", HEX_VISOR, metallic=0.20, roughness=0.05, coat_weight=0.85
        ),
        "blue_glow": make_emission_material("BlueGlow", HEX_BLUE, strength=6.0),
        "blue_glow_soft": make_emission_material("BlueGlowSoft", HEX_BLUE, strength=3.4),
        "cyan_glow_soft": make_emission_material("CyanGlowSoft", HEX_CYAN, strength=3.2),
        "cyan_glow_dim": make_emission_material("CyanGlowDim", HEX_CYAN, strength=1.7),
        "emerald_glow": make_emission_material("EmeraldGlow", HEX_EMERALD, strength=6.0),
        "emerald_glow_soft": make_emission_material(
            "EmeraldGlowSoft", HEX_EMERALD, strength=3.0
        ),
        "yellow_glow_bright": make_emission_material(
            "YellowGlowBright", HEX_YELLOW, strength=9.0
        ),
        "yellow_glow": make_emission_material("YellowGlow", HEX_YELLOW, strength=5.8),
        "yellow_glow_soft": make_emission_material(
            "YellowGlowSoft", HEX_YELLOW, strength=3.2
        ),
    }

    stage = build_cityscape_stage(mats, seed=args.scene_seed)
    rig = build_presenter(mats)
    setup_lighting_and_world(scene)

    # Aim camera high (z=2.35) so the presenter sits cleanly in lower-center
    # and the upper 55-60% stays open for Remotion captions & UI cards.
    focus_target = create_empty("CameraTarget", location=(0.0, 0.0, 2.32))
    cam_obj = setup_camera(scene, focus_target)

    animate_scene_seamless(stage, rig, cam_obj, total_frames)
    configure_render(scene, args, total_frames)

    cleanup_dir = None
    if args.keep_frames_dir:
        frames_dir = os.path.abspath(args.keep_frames_dir)
        os.makedirs(frames_dir, exist_ok=True)
    else:
        cleanup_dir = tempfile.TemporaryDirectory(prefix="blender_stage_")
        frames_dir = cleanup_dir.name

    try:
        if args.preview_frames.strip():
            frame_list = [
                int(x.strip()) for x in args.preview_frames.split(",") if x.strip()
            ]
            for f in frame_list:
                scene.frame_set(f)
                scene.render.filepath = os.path.join(frames_dir, f"frame_{f:04d}.png")
                bpy.ops.render.render(write_still=True)
                print(f"Rendered preview frame {f} -> {scene.render.filepath}")
        else:
            scene.render.filepath = os.path.join(frames_dir, "frame_####.png")
            bpy.ops.render.render(animation=True)
            print(f"Rendered {total_frames} frames into {frames_dir}")

        if not args.no_encode:
            encode_mp4(frames_dir, args.output, args.fps, args.width, args.height)
    finally:
        if cleanup_dir is not None:
            cleanup_dir.cleanup()


if __name__ == "__main__":
    main()
