#!/usr/bin/env python3
"""Blender-Free Procedural CC0 glTF 2.0 Binary (`.glb`) Prop Generator.

Generates 3 lightweight, spec-compliant `.glb` 3D newsroom props using only
Python's standard library (`struct`, `json`, `math`) — zero paid APIs, zero
network dependency, zero `bpy` or `trimesh` requirement:

  1. `assets/blender_3d/iso_city_cluster.glb` — Terraced isometric blocks with emissive caps
  2. `assets/blender_3d/holo_chip_core.glb`   — AI processor chip with heatsink fins & glowing core
  3. `assets/blender_3d/orbital_ring_beacon.glb` — Geodesic core + dual tilted orbital torus rings

All generated geometry is original procedural CC0 work ready for Three.js /
`@remotion/three` `GLTFLoader` inside `Perspective3DStage`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
from typing import Any


class _MeshBuilder:
    """Accumulates triangulated geometry grouped by PBR material index."""

    def __init__(self, materials: list[dict[str, Any]]) -> None:
        self.materials = materials
        self.buckets: dict[int, dict[str, list[Any]]] = {
            i: {"pos": [], "norm": [], "idx": []} for i in range(len(materials))
        }

    def _add_quad(
        self,
        mat_idx: int,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        p3: tuple[float, float, float],
        n: tuple[float, float, float],
    ) -> None:
        b = self.buckets[mat_idx]
        base = len(b["pos"])
        b["pos"].extend([p0, p1, p2, p3])
        b["norm"].extend([n, n, n, n])
        b["idx"].extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def _add_tri(
        self,
        mat_idx: int,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        n0: tuple[float, float, float],
        n1: tuple[float, float, float] | None = None,
        n2: tuple[float, float, float] | None = None,
    ) -> None:
        b = self.buckets[mat_idx]
        base = len(b["pos"])
        b["pos"].extend([p0, p1, p2])
        b["norm"].extend([n0, n1 or n0, n2 or n0])
        b["idx"].extend([base, base + 1, base + 2])

    def add_box(
        self,
        mat_idx: int,
        cx: float,
        cy: float,
        cz: float,
        sx: float,
        sy: float,
        sz: float,
    ) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        x0, x1 = cx - hx, cx + hx
        y0, y1 = cy - hy, cy + hy
        z0, z1 = cz - hz, cz + hz
        # Front (+Z), Back (-Z), Right (+X), Left (-X), Top (+Y), Bottom (-Y)
        self._add_quad(mat_idx, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0.0, 0.0, 1.0))
        self._add_quad(mat_idx, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0.0, 0.0, -1.0))
        self._add_quad(mat_idx, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (1.0, 0.0, 0.0))
        self._add_quad(mat_idx, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1.0, 0.0, 0.0))
        self._add_quad(mat_idx, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0.0, 1.0, 0.0))
        self._add_quad(mat_idx, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0.0, -1.0, 0.0))

    def add_cylinder(
        self,
        mat_idx: int,
        cx: float,
        cy: float,
        cz: float,
        radius: float,
        height: float,
        segments: int = 24,
    ) -> None:
        hy = height * 0.5
        for i in range(segments):
            a0 = (2.0 * math.pi * i) / segments
            a1 = (2.0 * math.pi * (i + 1)) / segments
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            x0, z0 = cx + radius * c0, cz + radius * s0
            x1, z1 = cx + radius * c1, cz + radius * s1
            # Side quad (smooth radial normals)
            b = self.buckets[mat_idx]
            base = len(b["pos"])
            b["pos"].extend([(x0, cy - hy, z0), (x1, cy - hy, z1), (x1, cy + hy, z1), (x0, cy + hy, z0)])
            b["norm"].extend([(c0, 0.0, s0), (c1, 0.0, s1), (c1, 0.0, s1), (c0, 0.0, s0)])
            b["idx"].extend([base, base + 2, base + 1, base, base + 3, base + 2])
            # Top & bottom caps
            self._add_tri(mat_idx, (cx, cy + hy, cz), (x1, cy + hy, z1), (x0, cy + hy, z0), (0.0, 1.0, 0.0))
            self._add_tri(mat_idx, (cx, cy - hy, cz), (x0, cy - hy, z0), (x1, cy - hy, z1), (0.0, -1.0, 0.0))

    def add_torus(
        self,
        mat_idx: int,
        major_r: float,
        minor_r: float,
        *,
        major_seg: int = 36,
        minor_seg: int = 12,
        rot_x: float = 0.0,
        rot_z: float = 0.0,
        offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        cx_o, cy_o, cz_o = offset
        crx, srx = math.cos(rot_x), math.sin(rot_x)
        crz, srz = math.cos(rot_z), math.sin(rot_z)

        def _xform(x: float, y: float, z: float) -> tuple[float, float, float]:
            # Rotate X then Z
            y1 = y * crx - z * srx
            z1 = y * srx + z * crx
            x2 = x * crz - y1 * srz
            y2 = x * srz + y1 * crz
            return (x2, y2, z1)

        b = self.buckets[mat_idx]
        for i in range(major_seg):
            u0 = (2.0 * math.pi * i) / major_seg
            u1 = (2.0 * math.pi * (i + 1)) / major_seg
            for j in range(minor_seg):
                v0 = (2.0 * math.pi * j) / minor_seg
                v1 = (2.0 * math.pi * (j + 1)) / minor_seg
                pts = []
                nrms = []
                for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                    cu, su = math.cos(u), math.sin(u)
                    cv, sv = math.cos(v), math.sin(v)
                    r = major_r + minor_r * cv
                    px, py, pz = _xform(r * cu, minor_r * sv, r * su)
                    nx, ny, nz = _xform(cv * cu, sv, cv * su)
                    pts.append((px + cx_o, py + cy_o, pz + cz_o))
                    nrms.append((nx, ny, nz))
                base = len(b["pos"])
                b["pos"].extend(pts)
                b["norm"].extend(nrms)
                b["idx"].extend([base, base + 1, base + 2, base, base + 2, base + 3])

    def add_octahedron(
        self,
        mat_idx: int,
        cx: float,
        cy: float,
        cz: float,
        radius: float,
    ) -> None:
        top = (cx, cy + radius, cz)
        bot = (cx, cy - radius, cz)
        ring = [
            (cx + radius, cy, cz),
            (cx, cy, cz + radius),
            (cx - radius, cy, cz),
            (cx, cy, cz - radius),
        ]
        for i in range(4):
            a = ring[i]
            b = ring[(i + 1) % 4]
            self._add_tri_flat(mat_idx, top, b, a)
            self._add_tri_flat(mat_idx, bot, a, b)

    def _add_tri_flat(
        self,
        mat_idx: int,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
    ) -> None:
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        self._add_tri(mat_idx, p0, p1, p2, (nx / ln, ny / ln, nz / ln))

    def to_glb_bytes(self, name: str) -> bytes:
        bin_buf = bytearray()
        buffer_views: list[dict[str, Any]] = []
        accessors: list[dict[str, Any]] = []
        primitives: list[dict[str, Any]] = []

        def _append(raw: bytes, target: int) -> int:
            while len(bin_buf) % 4 != 0:
                bin_buf.append(0)
            offset = len(bin_buf)
            bin_buf.extend(raw)
            idx = len(buffer_views)
            buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
            return idx

        for mat_idx, data in self.buckets.items():
            pos = data["pos"]
            norm = data["norm"]
            ind = data["idx"]
            if not pos or not ind:
                continue
            pos_raw = b"".join(struct.pack("<fff", p[0], p[1], p[2]) for p in pos)
            norm_raw = b"".join(struct.pack("<fff", n[0], n[1], n[2]) for n in norm)
            ind_raw = b"".join(struct.pack("<H", idx) for idx in ind)

            bv_pos = _append(pos_raw, 34962)   # ARRAY_BUFFER
            bv_norm = _append(norm_raw, 34962) # ARRAY_BUFFER
            bv_ind = _append(ind_raw, 34963)   # ELEMENT_ARRAY_BUFFER

            xs = [p[0] for p in pos]
            ys = [p[1] for p in pos]
            zs = [p[2] for p in pos]
            acc_pos = len(accessors)
            accessors.append(
                {
                    "bufferView": bv_pos,
                    "componentType": 5126,  # FLOAT
                    "count": len(pos),
                    "type": "VEC3",
                    "min": [round(min(xs), 6), round(min(ys), 6), round(min(zs), 6)],
                    "max": [round(max(xs), 6), round(max(ys), 6), round(max(zs), 6)],
                }
            )
            acc_norm = len(accessors)
            accessors.append(
                {
                    "bufferView": bv_norm,
                    "componentType": 5126,
                    "count": len(norm),
                    "type": "VEC3",
                }
            )
            acc_ind = len(accessors)
            accessors.append(
                {
                    "bufferView": bv_ind,
                    "componentType": 5123,  # UNSIGNED_SHORT
                    "count": len(ind),
                    "type": "SCALAR",
                    "min": [min(ind)],
                    "max": [max(ind)],
                }
            )
            primitives.append(
                {
                    "attributes": {"POSITION": acc_pos, "NORMAL": acc_norm},
                    "indices": acc_ind,
                    "material": mat_idx,
                }
            )

        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)

        gltf = {
            "asset": {"version": "2.0", "generator": "MojaWire CC0 procedural glb generator"},
            "scene": 0,
            "scenes": [{"name": name, "nodes": [0]}],
            "nodes": [{"name": name, "mesh": 0}],
            "meshes": [{"name": f"{name}_mesh", "primitives": primitives}],
            "materials": self.materials,
            "buffers": [{"byteLength": len(bin_buf)}],
            "bufferViews": buffer_views,
            "accessors": accessors,
        }
        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        while len(json_bytes) % 4 != 0:
            json_bytes += b" "

        total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
        header = struct.pack("<III", 0x46546C67, 2, total_len)      # magic='glTF', version=2
        json_chunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes  # 'JSON'
        bin_chunk = struct.pack("<II", len(bin_buf), 0x004E4942) + bytes(bin_buf)  # 'BIN\0'
        return header + json_chunk + bin_chunk


def _mat(name: str, rgba: tuple[float, float, float, float], metallic: float, roughness: float, emissive: tuple[float, float, float] | None = None) -> dict[str, Any]:
    m: dict[str, Any] = {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": list(rgba),
            "metallicFactor": metallic,
            "roughnessFactor": roughness,
        },
    }
    if emissive:
        m["emissiveFactor"] = list(emissive)
    return m


def build_iso_city_cluster() -> bytes:
    mats = [
        _mat("Plinth", (0.04, 0.06, 0.12, 1.0), 0.65, 0.25),
        _mat("Tower", (0.10, 0.15, 0.26, 1.0), 0.48, 0.32),
        _mat("CyanGlow", (0.13, 0.83, 0.93, 1.0), 0.1, 0.2, (0.13, 0.83, 0.93)),
        _mat("AmberGlow", (0.98, 0.80, 0.08, 1.0), 0.1, 0.2, (0.98, 0.72, 0.08)),
    ]
    mb = _MeshBuilder(mats)
    mb.add_cylinder(0, 0.0, -0.15, 0.0, 3.2, 0.3, segments=32)
    mb.add_torus(2, 2.95, 0.04, major_seg=48, minor_seg=8, offset=(0.0, 0.03, 0.0))
    towers = [
        (-1.6, -1.2, 0.78, 2.4, 2), (-0.4, -1.5, 0.92, 3.3, 3), (0.9, -1.3, 0.84, 2.8, 2),
        (1.8, -0.4, 0.72, 2.0, 3), (-1.9, 0.1, 0.76, 1.8, 2), (-0.9, 0.3, 0.70, 2.2, 3),
        (0.7, 0.2, 0.80, 2.5, 2), (0.0, -0.2, 1.05, 3.8, 2), (-1.1, 1.3, 0.68, 1.4, 3),
        (1.2, 1.1, 0.70, 1.6, 2),
    ]
    for x, z, w, h, cap_m in towers:
        mb.add_box(1, x, h * 0.5, z, w, h, w)
        mb.add_box(cap_m, x, h + 0.04, z, w * 0.90, 0.08, w * 0.90)
        mb.add_box(cap_m, x, h * 0.62, z + w * 0.51, w * 0.66, 0.05, 0.03)
    return mb.to_glb_bytes("iso_city_cluster")


def build_holo_chip_core() -> bytes:
    mats = [
        _mat("Substrate", (0.05, 0.09, 0.16, 1.0), 0.72, 0.24),
        _mat("Silicon", (0.14, 0.20, 0.34, 1.0), 0.85, 0.18),
        _mat("GoldPin", (0.95, 0.74, 0.22, 1.0), 0.92, 0.20),
        _mat("CoreCyan", (0.22, 0.74, 0.97, 1.0), 0.15, 0.15, (0.22, 0.74, 0.97)),
    ]
    mb = _MeshBuilder(mats)
    # Multi-tier chip package
    mb.add_box(0, 0.0, 0.0, 0.0, 3.6, 0.28, 3.6)
    mb.add_box(1, 0.0, 0.28, 0.0, 2.5, 0.30, 2.5)
    mb.add_box(3, 0.0, 0.46, 0.0, 1.45, 0.10, 1.45)
    mb.add_torus(3, 1.25, 0.05, major_seg=40, minor_seg=10, offset=(0.0, 0.52, 0.0))
    # Heatsink fins around upper deck
    for i in range(-2, 3):
        mb.add_box(1, i * 0.42, 0.56, -0.95, 0.12, 0.30, 0.45)
        mb.add_box(1, i * 0.42, 0.56, 0.95, 0.12, 0.30, 0.45)
    # Gold contact pins on all 4 sides
    for i in range(-4, 5):
        pos = i * 0.34
        mb.add_box(2, pos, -0.05, 1.92, 0.12, 0.12, 0.30)
        mb.add_box(2, pos, -0.05, -1.92, 0.12, 0.12, 0.30)
        mb.add_box(2, 1.92, -0.05, pos, 0.30, 0.12, 0.12)
        mb.add_box(2, -1.92, -0.05, pos, 0.30, 0.12, 0.12)
    return mb.to_glb_bytes("holo_chip_core")


def build_orbital_ring_beacon() -> bytes:
    mats = [
        _mat("Pedestal", (0.06, 0.08, 0.15, 1.0), 0.70, 0.22),
        _mat("VioletCore", (0.75, 0.52, 0.99, 1.0), 0.25, 0.18, (0.75, 0.52, 0.99)),
        _mat("SkyRing", (0.22, 0.74, 0.97, 1.0), 0.35, 0.15, (0.22, 0.74, 0.97)),
        _mat("EmeraldRing", (0.20, 0.83, 0.60, 1.0), 0.35, 0.15, (0.20, 0.83, 0.60)),
    ]
    mb = _MeshBuilder(mats)
    mb.add_cylinder(0, 0.0, -1.25, 0.0, 1.5, 0.24, segments=28)
    mb.add_cylinder(0, 0.0, -0.92, 0.0, 0.85, 0.42, segments=20)
    mb.add_octahedron(1, 0.0, 0.45, 0.0, 0.78)
    mb.add_torus(2, 1.55, 0.06, major_seg=42, minor_seg=10, rot_x=0.58, rot_z=0.35, offset=(0.0, 0.45, 0.0))
    mb.add_torus(3, 1.92, 0.05, major_seg=46, minor_seg=10, rot_x=-0.52, rot_z=0.88, offset=(0.0, 0.45, 0.0))
    return mb.to_glb_bytes("orbital_ring_beacon")


def generate_all(out_dir: str = "assets/blender_3d") -> list[tuple[str, int]]:
    os.makedirs(out_dir, exist_ok=True)
    items = [
        ("iso_city_cluster.glb", build_iso_city_cluster()),
        ("holo_chip_core.glb", build_holo_chip_core()),
        ("orbital_ring_beacon.glb", build_orbital_ring_beacon()),
    ]
    written = []
    for fname, raw in items:
        path = os.path.join(out_dir, fname)
        with open(path, "wb") as f:
            f.write(raw)
        written.append((path, len(raw)))
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate lightweight CC0 procedural .glb props (zero Blender/API needed).")
    parser.add_argument("--out-dir", default="assets/blender_3d")
    args = parser.parse_args()
    for path, sz in generate_all(args.out_dir):
        print(f"Wrote {path}: {sz} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
