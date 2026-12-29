# Blender 3D Stage Assets (`assets/blender_3d/`)

Drop optional pre-rendered or exported 3D stage assets here for the MojaWire blueprint + Remotion pipeline.

## Supported Formats
- **`.glb` (glTF 2.0 Binary — recommended for real-time 3D):** Loaded cleanly by Three.js / `@react-three/fiber` / `@remotion/three` with embedded PBR materials and emissive accents. Keep files compact (`< 10 MB` preferred) so headless CI renders stay fast.
- **Looping `.mp4` (H.264, `yuv420p`, muted):** Seamless `1080×1920` (9:16) or `1920×1080` (16:9) background loops at `30fps`, `6–12s` duration. Ideal when Blender Cycles reflections/bloom are pre-rendered ahead of Remotion composition.
- **Looping `.webm` (VP9, optional alpha):** Seamless loops with transparent alpha channel (`yuva420p`) for floating foreground props or layered isometric accents over `BackdropStage`.

## Procedural Stage Generation (`tools/blender_stage_builder.py`)
Generate a palette-matched isometric 3D stage locally from `drive_blueprint.json` (using `dominant_palette` hex codes) whenever Blender 4.x or 5.x is installed:

```bash
# Preview resolved palette & block layout without Blender:
python3 tools/blender_stage_builder.py --blueprint drive_blueprint.json --dry-run

# Export a compact .glb isometric stage:
blender --background --python tools/blender_stage_builder.py -- \
  --blueprint drive_blueprint.json \
  --export-glb assets/blender_3d/isometric_stage.glb

# Render a seamless muted 9:16 looping .mp4 (Cycles CPU):
blender --background --python tools/blender_stage_builder.py -- \
  --blueprint drive_blueprint.json \
  --render-mp4 assets/blender_3d/isometric_stage_loop.mp4 \
  --duration 8 --fps 30 --samples 8
```

## Layout Guidelines
- Keep the **upper-center canvas** clear for Remotion holographic news cards and **lower foreground** uncluttered for the locked 2D MojaWire host (`Presenter2D`).
- Prefer muted dark base colors (`dominant_palette.background_hex`) with crisp accent strips (`primary_hex`, `secondary_hex`) so captions remain razor-sharp.
