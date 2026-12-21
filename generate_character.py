"""Procedural Blender 3D stage generator for Moja YouTube Shorts.

Builds a dark studio podium with glowing #facc15 yellow accents and an animated
stylized geometric/robotic AI presenter framed for 9:16 vertical Shorts overlays
in Remotion (leaving clear headroom for top cards and bottom captions).

Designed for reliable headless CPU rendering on Ubuntu / GitHub Actions using
Cycles at 720x1280 upscaled via FFmpeg (Lanczos) to 1080x1920 H.264 (yuv420p).

Usage:
    blender --background --factory-startup --python generate_character.py -- \
        --output stage_output.mp4 \
        --width 1080 --height 1920 \
        --render-width 720 --render-height 1280 \
        --fps 30 --duration 15
"""

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector


# ---------------- PALETTE (matching Remotion MainShort.tsx) ----------------
HEX_BG = "#07090f"
HEX_FLOOR = "#11151f"
HEX_PODIUM = "#181d28"
HEX_YELLOW = "#facc15"
HEX_CYAN = "#38bdf8"
HEX_ARMOR = "#202736"
HEX_ARMOR_DARK = "#121620"
HEX_METAL = "#738096"
HEX_VISOR = "#07090e"
# ---------------------------------------------------------------------------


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

    parser = argparse.ArgumentParser(description="Render 9:16 3D stage video.")
    parser.add_argument("--output", default="stage_output.mp4", help="Output MP4 path")
    parser.add_argument("--width", type=int, default=1080, help="Final video width")
    parser.add_argument("--height", type=int, default=1920, help="Final video height")
    parser.add_argument("--render-width", type=int, default=720, help="Cycles render width")
    parser.add_argument("--render-height", type=int, default=1280, help="Cycles render height")
    parser.add_argument("--fps", type=int, default=30, help="Frame rate")
    parser.add_argument("--duration", type=float, default=15.0, help="Duration in seconds")
    parser.add_argument("--samples", type=int, default=4, help="Cycles CPU samples per frame")
    parser.add_argument(
        "--preview-frames",
        default="",
        help="Optional comma-separated frame numbers to render (e.g. 1,225,450)",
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
    emission_hex: str = None,
    emission_strength: float = 0.0,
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

    if emission_hex and emission_strength > 0.0:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], hex_to_rgba(emission_hex))
        set_bsdf_input(bsdf, ["Emission Strength"], emission_strength)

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

    # Skip MIS light sampling on small decorative emissive meshes so Cycles CPU
    # avoids building/traversing expensive light trees across hundreds of tris.
    if hasattr(mat, "cycles") and hasattr(mat.cycles, "emission_sampling"):
        mat.cycles.emission_sampling = "AUTO" if light_sample else "NONE"
    return mat


def set_smooth(obj):
    if obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def add_bevel(obj, width: float = 0.03, segments: int = 3):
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
    segments=3,
):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        add_bevel(obj, width=bevel, segments=segments)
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
    vertices: int = 48,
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
    segments: int = 32,
    rings: int = 16,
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
    minor_segments: int = 16,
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


def build_stage(mats):
    # Main reflective studio floor
    add_cylinder(
        "StudioFloor",
        radius=14.0,
        depth=0.2,
        location=(0.0, 0.0, -0.1),
        vertices=64,
        mat=mats["floor"],
    )

    # Curved dark cyclorama backdrop shell behind the stage
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=12.0, depth=12.0, location=(0.0, 1.5, 5.8)
    )
    cyc = bpy.context.active_object
    cyc.name = "StudioBackdrop"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    set_smooth(cyc)
    cyc.data.materials.append(mats["backdrop"])

    # Two-tier dark podium with glowing yellow rings
    podium_lower = add_cylinder(
        "PodiumLower",
        radius=1.18,
        depth=0.14,
        location=(0.0, 0.0, 0.07),
        vertices=64,
        mat=mats["podium"],
        bevel=0.02,
        segments=3,
    )
    add_torus(
        "PodiumRingOuter",
        major_radius=1.19,
        minor_radius=0.022,
        location=(0.0, 0.0, 0.13),
        mat=mats["yellow_glow"],
    )
    add_cylinder(
        "PodiumUpper",
        radius=0.86,
        depth=0.14,
        location=(0.0, 0.0, 0.20),
        vertices=64,
        mat=mats["podium"],
        bevel=0.02,
        segments=3,
    )
    add_torus(
        "PodiumRingInner",
        major_radius=0.865,
        minor_radius=0.02,
        location=(0.0, 0.0, 0.255),
        mat=mats["yellow_glow_soft"],
    )
    # Soft floor accent ring around podium
    add_torus(
        "FloorAccentRing",
        major_radius=1.85,
        minor_radius=0.012,
        location=(0.0, 0.0, 0.012),
        mat=mats["cyan_glow_soft"],
    )

    # Background vertical light pillars for depth and AI-studio framing
    pillar_specs = [
        (-1.65, 2.35, 3.8, mats["yellow_glow_soft"], 0.032),
        (1.65, 2.35, 3.8, mats["cyan_glow_soft"], 0.032),
        (-2.55, 3.0, 4.6, mats["cyan_glow_dim"], 0.022),
        (2.55, 3.0, 4.6, mats["yellow_glow_dim"], 0.022),
    ]
    for idx, (px, py, ph, pmat, pr) in enumerate(pillar_specs):
        add_box(
            f"BackdropPillar_{idx}",
            size=(0.14, 0.14, ph),
            location=(px, py, ph * 0.5),
            mat=mats["armor_dark"],
            bevel=0.015,
            segments=2,
        )
        add_cylinder(
            f"BackdropLightStrip_{idx}",
            radius=pr,
            depth=ph * 0.86,
            location=(px, py - 0.075, ph * 0.5),
            vertices=16,
            mat=pmat,
        )

    # Floating holographic halo rings behind the presenter
    halo_root = create_empty("HaloRoot", location=(0.0, 0.95, 1.56))
    halo_outer = add_torus(
        "HaloOuter",
        major_radius=1.08,
        minor_radius=0.018,
        rotation=(math.radians(90), 0.0, 0.0),
        major_segments=72,
        mat=mats["yellow_glow_soft"],
        parent=halo_root,
    )
    halo_inner = add_torus(
        "HaloInner",
        major_radius=0.84,
        minor_radius=0.012,
        rotation=(math.radians(78), math.radians(18), 0.0),
        major_segments=64,
        mat=mats["cyan_glow_soft"],
        parent=halo_root,
    )

    # Small floating geometric data particles for parallax
    particles = []
    particle_coords = [
        (-1.05, 0.55, 2.25, 0.055, "yellow_glow"),
        (1.08, 0.72, 2.02, 0.048, "cyan_glow_soft"),
        (-1.22, -0.15, 1.25, 0.042, "cyan_glow_soft"),
        (1.18, 0.25, 1.10, 0.05, "yellow_glow_soft"),
        (0.68, 1.15, 2.48, 0.04, "yellow_glow_soft"),
        (-0.78, 1.25, 2.55, 0.042, "cyan_glow_dim"),
    ]
    for idx, (x, y, z, r, mkey) in enumerate(particle_coords):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=(x, y, z))
        p = bpy.context.active_object
        p.name = f"DataNode_{idx}"
        p.data.materials.append(mats[mkey])
        particles.append((p, (x, y, z), idx))

    return {
        "podium": podium_lower,
        "halo_outer": halo_outer,
        "halo_inner": halo_inner,
        "particles": particles,
    }


def build_presenter(mats):
    # Top of upper podium is at z = 0.27
    root = create_empty("HostRoot", location=(0.0, 0.0, 0.27))

    # --- Legs & Feet (grounded firmly at local z = 0.0) ---
    for side, sx in (("Left", -0.19), ("Right", 0.19)):
        add_box(
            f"Foot_{side}",
            size=(0.20, 0.30, 0.10),
            location=(sx, -0.04, 0.05),
            mat=mats["armor_dark"],
            parent=root,
            bevel=0.025,
            segments=3,
        )
        add_box(
            f"FootTrim_{side}",
            size=(0.14, 0.04, 0.03),
            location=(sx, -0.185, 0.045),
            mat=mats["yellow_glow_soft"],
            parent=root,
            bevel=0.008,
            segments=2,
        )
        add_cylinder(
            f"Shin_{side}",
            radius=0.075,
            depth=0.38,
            location=(sx, 0.0, 0.29),
            mat=mats["armor"],
            parent=root,
            bevel=0.015,
        )
        add_sphere(
            f"Knee_{side}",
            radius=0.08,
            location=(sx, 0.0, 0.49),
            mat=mats["metal"],
            parent=root,
        )
        add_cylinder(
            f"Thigh_{side}",
            radius=0.085,
            depth=0.30,
            location=(sx, 0.0, 0.65),
            mat=mats["armor"],
            parent=root,
            bevel=0.015,
        )

    # --- Pelvis & Waist ---
    add_box(
        "Pelvis",
        size=(0.50, 0.32, 0.16),
        location=(0.0, 0.0, 0.82),
        mat=mats["armor_dark"],
        parent=root,
        bevel=0.035,
    )
    add_cylinder(
        "WaistCore",
        radius=0.145,
        depth=0.16,
        location=(0.0, 0.0, 0.96),
        mat=mats["metal"],
        parent=root,
    )

    # --- Torso Pivot (breathing & lean) ---
    torso_pivot = create_empty("TorsoPivot", location=(0.0, 0.0, 0.98), parent=root)

    add_box(
        "ChestMain",
        size=(0.64, 0.38, 0.56),
        location=(0.0, 0.0, 0.30),
        mat=mats["armor"],
        parent=torso_pivot,
        bevel=0.075,
        segments=4,
    )
    add_box(
        "ChestFrontPlate",
        size=(0.44, 0.08, 0.36),
        location=(0.0, -0.18, 0.32),
        mat=mats["armor_dark"],
        parent=torso_pivot,
        bevel=0.03,
        segments=3,
    )
    # Glowing yellow core emblem on chest
    chest_ring = add_torus(
        "ChestCoreRing",
        major_radius=0.095,
        minor_radius=0.018,
        location=(0.0, -0.222, 0.33),
        rotation=(math.radians(90), 0.0, 0.0),
        mat=mats["yellow_glow"],
        parent=torso_pivot,
    )
    chest_core = add_cylinder(
        "ChestCoreCenter",
        radius=0.052,
        depth=0.02,
        location=(0.0, -0.222, 0.33),
        rotation=(math.radians(90), 0.0, 0.0),
        mat=mats["yellow_glow_bright"],
        parent=torso_pivot,
    )
    # Subtle side collar strips
    for side, sx in (("Left", -0.27), ("Right", 0.27)):
        add_box(
            f"CollarAccent_{side}",
            size=(0.06, 0.24, 0.03),
            location=(sx, -0.02, 0.585),
            mat=mats["cyan_glow_soft"],
            parent=torso_pivot,
            bevel=0.008,
        )

    # --- Neck & Head Pivot ---
    add_cylinder(
        "Neck",
        radius=0.09,
        depth=0.14,
        location=(0.0, 0.0, 0.62),
        mat=mats["metal"],
        parent=torso_pivot,
    )
    head_pivot = create_empty("HeadPivot", location=(0.0, 0.0, 0.68), parent=torso_pivot)

    add_box(
        "HeadShell",
        size=(0.56, 0.44, 0.44),
        location=(0.0, 0.0, 0.24),
        mat=mats["armor"],
        parent=head_pivot,
        bevel=0.105,
        segments=5,
    )
    # Glossy recessed visor
    add_box(
        "Visor",
        size=(0.45, 0.08, 0.29),
        location=(0.0, -0.205, 0.245),
        mat=mats["visor"],
        parent=head_pivot,
        bevel=0.045,
        segments=4,
    )
    # Expressive glowing yellow eyes
    eyes = []
    for side, ex in (("Left", -0.105), ("Right", 0.105)):
        eye = add_box(
            f"Eye_{side}",
            size=(0.075, 0.025, 0.095),
            location=(ex, -0.248, 0.28),
            mat=mats["yellow_glow_bright"],
            parent=head_pivot,
            bevel=0.02,
            segments=3,
        )
        eyes.append(eye)

    # Animated speaking waveform mouth bars (5 glowing bars)
    mouth_bars = []
    for i in range(5):
        mx = (i - 2) * 0.042
        bar = add_box(
            f"MouthBar_{i}",
            size=(0.022, 0.02, 0.028),
            location=(mx, -0.248, 0.175),
            mat=mats["yellow_glow"],
            parent=head_pivot,
            bevel=0.006,
            segments=2,
        )
        mouth_bars.append(bar)

    # Side ear pods & cyan ring accents
    for side, sx in (("Left", -0.305), ("Right", 0.305)):
        add_cylinder(
            f"EarPod_{side}",
            radius=0.085,
            depth=0.07,
            location=(sx, 0.0, 0.24),
            rotation=(0.0, math.radians(90), 0.0),
            mat=mats["armor_dark"],
            parent=head_pivot,
            bevel=0.015,
        )
        add_torus(
            f"EarRing_{side}",
            major_radius=0.068,
            minor_radius=0.012,
            location=(sx + (0.036 if sx > 0 else -0.036), 0.0, 0.24),
            rotation=(0.0, math.radians(90), 0.0),
            mat=mats["cyan_glow_soft"],
            parent=head_pivot,
        )

    # Sleek top antenna fin with glowing beacon tip
    add_cylinder(
        "AntennaStem",
        radius=0.016,
        depth=0.14,
        location=(0.0, 0.0, 0.51),
        mat=mats["metal"],
        parent=head_pivot,
    )
    add_sphere(
        "AntennaTip",
        radius=0.038,
        location=(0.0, 0.0, 0.59),
        mat=mats["yellow_glow_bright"],
        parent=head_pivot,
    )

    # --- Arms (Left & Right Pivots with Elbow Pivots) ---
    arm_pivots = {}
    for side, sign in (("Left", -1.0), ("Right", 1.0)):
        shoulder = create_empty(
            f"{side}ShoulderPivot", location=(sign * 0.41, 0.0, 0.48), parent=torso_pivot
        )
        add_sphere(
            f"ShoulderJoint_{side}",
            radius=0.095,
            location=(0.0, 0.0, 0.0),
            mat=mats["metal"],
            parent=shoulder,
        )
        add_cylinder(
            f"UpperArm_{side}",
            radius=0.068,
            depth=0.28,
            location=(0.0, 0.0, -0.16),
            mat=mats["armor"],
            parent=shoulder,
            bevel=0.015,
        )
        elbow = create_empty(
            f"{side}ElbowPivot", location=(0.0, 0.0, -0.31), parent=shoulder
        )
        add_sphere(
            f"ElbowJoint_{side}",
            radius=0.068,
            location=(0.0, 0.0, 0.0),
            mat=mats["metal"],
            parent=elbow,
        )
        add_cylinder(
            f"Forearm_{side}",
            radius=0.064,
            depth=0.26,
            location=(0.0, 0.0, -0.15),
            mat=mats["armor"],
            parent=elbow,
            bevel=0.014,
        )
        add_torus(
            f"WristGlow_{side}",
            major_radius=0.066,
            minor_radius=0.012,
            location=(0.0, 0.0, -0.255),
            mat=mats["yellow_glow"],
            parent=elbow,
        )
        add_sphere(
            f"Hand_{side}",
            radius=0.072,
            location=(0.0, -0.01, -0.32),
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
        "chest_ring": chest_ring,
        "chest_core": chest_core,
        "arms": arm_pivots,
    }


def setup_lighting_and_world(scene):
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = hex_to_rgba("#0d1322")
        bg.inputs["Strength"].default_value = 0.55

    # Warm key, cool soft fill, crisp cyan rim, subtle yellow kicker
    add_area_light(
        "KeyLight",
        location=(-2.8, -3.6, 3.8),
        target=(0.0, 0.0, 1.50),
        color_rgb=(1.0, 0.96, 0.90),
        energy=300.0,
        size=2.4,
    )
    add_area_light(
        "FillLight",
        location=(3.0, -2.8, 2.3),
        target=(0.0, 0.0, 1.45),
        color_rgb=(0.68, 0.84, 1.0),
        energy=120.0,
        size=3.2,
    )
    add_area_light(
        "RimLightCyan",
        location=(2.3, 2.4, 3.1),
        target=(0.0, 0.0, 1.65),
        color_rgb=hex_to_rgba(HEX_CYAN)[:3],
        energy=320.0,
        size=1.8,
    )
    add_area_light(
        "RimLightYellow",
        location=(-2.3, 2.1, 1.65),
        target=(0.0, 0.0, 1.35),
        color_rgb=hex_to_rgba(HEX_YELLOW)[:3],
        energy=220.0,
        size=1.5,
    )


def setup_camera(scene, focus_target):
    cam_data = bpy.data.cameras.new("StageCamera")
    cam_data.lens = 45.0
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


def animate_scene(stage, rig, cam_obj, total_frames: int, fps: int):
    torso = rig["torso"]
    head = rig["head"]
    left_shoulder, left_elbow = rig["arms"]["Left"]
    right_shoulder, right_elbow = rig["arms"]["Right"]
    eyes = rig["eyes"]
    mouth_bars = rig["mouth_bars"]
    chest_core = rig["chest_core"]
    halo_outer = stage["halo_outer"]
    halo_inner = stage["halo_inner"]
    particles = stage["particles"]

    # Smooth continuous animation keyed at 2-frame intervals
    step = 2
    blink_times = [2.4, 5.8, 9.1, 12.6]

    for f in range(1, total_frames + 1, step):
        t = (f - 1) / float(fps)
        progress = (f - 1) / max(1.0, float(total_frames - 1))

        # Torso idle breathing & subtle turn
        torso.location.z = 0.98 + 0.014 * math.sin(t * 2.1)
        torso.rotation_euler = (
            math.radians(1.8 * math.sin(t * 1.1)),
            0.0,
            math.radians(4.5 * math.sin(t * 0.65)),
        )
        torso.keyframe_insert(data_path="location", frame=f)
        torso.keyframe_insert(data_path="rotation_euler", frame=f)

        # Head expressive nods & turns
        head.rotation_euler = (
            math.radians(4.0 * math.sin(t * 2.6 + 0.3) - 1.5),
            math.radians(2.8 * math.sin(t * 1.4)),
            math.radians(7.0 * math.sin(t * 0.95 + 0.5)),
        )
        head.keyframe_insert(data_path="rotation_euler", frame=f)

        # Natural presenter arm gestures splayed outward for a strong silhouette:
        # 0.5-4.5s hook emphasis (right hand lifts outward), 4.6-9.5s proof (both hands open)
        right_emphasis = math.exp(-((t - 2.3) / 1.4) ** 2)
        both_emphasis = math.exp(-((t - 6.8) / 2.2) ** 2)
        outro_emphasis = math.exp(-((t - 11.8) / 1.8) ** 2)

        r_raise = 0.25 + 0.55 * right_emphasis + 0.50 * both_emphasis + 0.35 * outro_emphasis
        l_raise = 0.20 + 0.48 * both_emphasis + 0.22 * outro_emphasis

        # Negative Y rotation swings right arm (+X side) outward; positive Y swings left arm outward
        right_shoulder.rotation_euler = (
            math.radians(-16.0 - 28.0 * r_raise + 6.0 * math.sin(t * 2.8)),
            math.radians(-22.0 - 20.0 * r_raise),
            math.radians(10.0 + 6.0 * math.sin(t * 1.5)),
        )
        right_elbow.rotation_euler = (
            math.radians(-26.0 - 24.0 * r_raise + 6.0 * math.sin(t * 3.4)),
            math.radians(-16.0 * r_raise),
            0.0,
        )

        left_shoulder.rotation_euler = (
            math.radians(-14.0 - 26.0 * l_raise + 5.0 * math.sin(t * 2.5 + 1.1)),
            math.radians(22.0 + 20.0 * l_raise),
            math.radians(-10.0 - 6.0 * math.sin(t * 1.3 + 0.7)),
        )
        left_elbow.rotation_euler = (
            math.radians(-22.0 - 22.0 * l_raise + 5.0 * math.sin(t * 3.1 + 0.8)),
            math.radians(16.0 * l_raise),
            0.0,
        )

        for obj in (right_shoulder, right_elbow, left_shoulder, left_elbow):
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

        # Eye blink curve
        eye_scale_z = 1.0
        for bt in blink_times:
            d = abs(t - bt)
            if d < 0.14:
                eye_scale_z = min(eye_scale_z, max(0.08, (d / 0.14) ** 1.6))
        for eye in eyes:
            eye.scale.z = eye_scale_z
            eye.keyframe_insert(data_path="scale", frame=f)

        # Speaking audio-waveform mouth bars
        talk_envelope = 0.25 if (0.3 <= t <= 9.6 or 10.6 <= t <= 13.8) else 0.08
        for i, bar in enumerate(mouth_bars):
            phase = t * (9.5 + i * 1.4) + i * 1.1
            bar_h = 0.55 + talk_envelope * 3.6 * (0.5 + 0.5 * math.sin(phase)) * (
                1.0 - 0.18 * abs(i - 2)
            )
            bar.scale.z = bar_h
            bar.keyframe_insert(data_path="scale", frame=f)

        # Chest core gentle pulse
        pulse = 0.92 + 0.16 * math.sin(t * 3.8)
        chest_core.scale = (pulse, pulse, 1.0)
        chest_core.keyframe_insert(data_path="scale", frame=f)

        # Rotating holographic stage rings
        halo_outer.rotation_euler = (
            math.radians(90),
            math.radians(t * 14.0),
            0.0,
        )
        halo_inner.rotation_euler = (
            math.radians(78 + 5.0 * math.sin(t * 0.9)),
            math.radians(-t * 22.0 + 18.0),
            0.0,
        )
        halo_outer.keyframe_insert(data_path="rotation_euler", frame=f)
        halo_inner.keyframe_insert(data_path="rotation_euler", frame=f)

        # Floating background data nodes
        for p, (bx, by, bz), idx in particles:
            p.location = (
                bx + 0.08 * math.sin(t * 0.8 + idx * 1.7),
                by,
                bz + 0.14 * math.sin(t * 1.2 + idx * 1.3),
            )
            p.rotation_euler = (t * 0.6 + idx, t * 0.9 + idx * 0.5, 0.0)
            p.keyframe_insert(data_path="location", frame=f)
            p.keyframe_insert(data_path="rotation_euler", frame=f)

        # Subtle vertical portrait camera drift & push-in (keeps full podium framed)
        cam_obj.location = (
            0.30 * math.sin(progress * math.pi * 1.5 - 0.4),
            -6.45 + 0.48 * progress,
            1.78 + 0.08 * math.sin(t * 0.7),
        )
        cam_obj.keyframe_insert(data_path="location", frame=f)


def setup_compositor(scene):
    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    rl = nodes.new("CompositorNodeRLayers")
    glare = nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 1.6
    glare.size = 7
    glare.mix = -0.15

    comp = nodes.new("CompositorNodeComposite")
    links.new(rl.outputs["Image"], glare.inputs["Image"])
    links.new(glare.outputs["Image"], comp.inputs["Image"])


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

    # Enable OpenImageDenoise only if compiled into this Blender build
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

    # Modern filmic/AgX tone mapping
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        try:
            scene.view_settings.view_transform = "Filmic"
            scene.view_settings.look = "Medium High Contrast"
        except Exception:
            pass
    scene.view_settings.exposure = 0.15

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
        f"hqdn3d=2.5:2.0:4.0:3.5,scale={width}:{height}:flags=lanczos",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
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
        "backdrop": make_material("BackdropMat", "#0b101d", metallic=0.0, roughness=0.92),
        "floor": make_material("FloorMat", HEX_FLOOR, metallic=0.32, roughness=0.34, coat_weight=0.15),
        "podium": make_material("PodiumMat", HEX_PODIUM, metallic=0.45, roughness=0.34),
        "armor": make_material("ArmorMat", HEX_ARMOR, metallic=0.42, roughness=0.30, coat_weight=0.22),
        "armor_dark": make_material("ArmorDarkMat", HEX_ARMOR_DARK, metallic=0.35, roughness=0.38),
        "metal": make_material("MetalMat", HEX_METAL, metallic=0.88, roughness=0.25),
        "visor": make_material("VisorMat", HEX_VISOR, metallic=0.2, roughness=0.06, coat_weight=0.8),
        "yellow_glow_bright": make_emission_material("YellowGlowBright", HEX_YELLOW, strength=9.5),
        "yellow_glow": make_emission_material("YellowGlow", HEX_YELLOW, strength=6.5),
        "yellow_glow_soft": make_emission_material("YellowGlowSoft", HEX_YELLOW, strength=3.8),
        "yellow_glow_dim": make_emission_material("YellowGlowDim", HEX_YELLOW, strength=1.8),
        "cyan_glow_soft": make_emission_material("CyanGlowSoft", HEX_CYAN, strength=3.4),
        "cyan_glow_dim": make_emission_material("CyanGlowDim", HEX_CYAN, strength=1.5),
    }

    stage = build_stage(mats)
    rig = build_presenter(mats)
    setup_lighting_and_world(scene)

    # Frame target centered slightly lower so full podium & headroom frame cleanly
    focus_target = create_empty("CameraTarget", location=(0.0, 0.0, 1.32))
    cam_obj = setup_camera(scene, focus_target)

    animate_scene(stage, rig, cam_obj, total_frames, args.fps)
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
