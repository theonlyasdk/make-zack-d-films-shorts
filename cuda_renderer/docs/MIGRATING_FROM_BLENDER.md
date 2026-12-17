# Fallback Guide: Switching From Blender/Cycles (`studio.py`) to `cuda_studio.py`

**Blender with Cycles (`scripts/studio.py`) is the primary default renderer** for `make-zack-d-films-shorts`. Use [`cuda_studio.py`](../cuda_studio.py) (backed by [`zdf_render.exe`](../zdf_render.exe)) as a fallback when Blender/Cycles is unavailable or fails on an NVIDIA RTX host.

---

## API Mapping

| Blender / `studio.py` | CUDA / `cuda_studio.py` | Notes |
| --- | --- | --- |
| `studio.configure(scene, preview=True)` | `cs.configure(scene, preview=True)` | Identical resolution, `30000/1001` fps, `seed=73129`, `AgX - Medium High Contrast`, `film_transparent=True`. |
| `studio.lights(scene, center, radius)` | `cs.lights(scene, center, radius)` | Exact `ASDK_Key`, `ASDK_Fill`, `ASDK_Rim` disk positions, radii, colors, and `watts * radius^2`. |
| `bpy.data.objects` / `bmesh` | `scene.add_sphere/box/tube/lathe/gltf/obj/particles` | Built-in parametric shapes + glTF/OBJ loaders. |
| Boolean modifier + interior cap material | `scene.add_cutaway(...)` + `cutaway=...` | Ray-time analytic capping with zero non-manifold boolean failures. |
| Cycles `OPENIMAGEDENOISE` | `denoiser="optix_temporal"` | Hardware OptiX AI Temporal Denoiser using Albedo + Normal + Motion Vectors. |
| `overlay.py` per-frame Python composite | `scene.render_mp4(..., captions=..., watermark=...)` | Caches unique `overlay.py` layers and composites on GPU before FFmpeg pipe. |
| Manual test render | `scene.preflight(frame=1)` | Returns JSON framing `(50%, 44%)`, width `%`, clipping `%`, VRAM, and ETA. |

---

## When to Keep Using Blender (`studio.py`)

Fall back to Blender/Cycles if:
- No NVIDIA RTX/CUDA GPU or `zdf_render.exe` binary is available on the host.
- A shot depends on complex Blender-specific Geometry Nodes, Cloth/Fluid modifiers not exported to glTF/OBJ, or custom shader node graphs beyond Principled BSDF / SSS / Transmission / Volume / Cutaways.
