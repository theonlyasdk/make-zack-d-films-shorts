# Agent Quickstart — `cuda_studio` & `zdf_render`

> **Role:** Fallback CUDA + OptiX 9.1 3D path-traced renderer used only when Blender with Cycles (`scripts/studio.py`) is unavailable or fails. Produces 29.5-second vertical Zack D. Films Shorts (`1296 × 2304`, `30000/1001` fps, `884` frames).

---

## 1. Coordinate & Scale Contract (Read First)

| Axis / Unit | Convention |
| --- | --- |
| Up axis | `+Z` |
| Front camera | `-Y` looking toward `+Y` |
| Right | `+X` |
| Scale | `1.0` unit = `1.0` meter |
| Sensor | `36 mm` horizontal fit (`35mm` context, `50mm` action, `85mm` macro) |
| Seed | `73129` (fixed, deterministic) |

**Never guess camera coordinates manually.** Call `scene.frame_hero(center, radius)` so the hero subject automatically sits near **(50%, 44%)** and spans **55–80%** of frame width above captions.

---

## 2. Minimal 20-Line Studio Scene (Copy-Paste Pattern)

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path("cuda_renderer").resolve()))
import cuda_studio as cs

scene = cs.Scene()
cs.configure(scene, preview=False)       # 1296x2304, 884 frames, AgX Med-High Contrast
cs.lights(scene, center=(0, 0, 0.5), radius=0.6)
scene.environment["mode"] = "studio_gradient"
scene.render["film_transparent"] = False # True for transparent PNG16 / EXR16 compositing

scene.set_material("shell", cs.Material.principled((0.85, 0.25, 0.20), roughness=0.35, wear_amount=0.15))
scene.set_material("core", cs.Material.principled((0.95, 0.78, 0.30), roughness=0.25, metallic=0.8))

scene.add_cutaway(
    "slice",
    shape="box",
    interior_material="core",
    position=cs.keys([(1, (0.4, -0.4, 0.9)), (45, (0.25, -0.25, 0.75))]),
    size=(0.7, 0.7, 0.7),
)
scene.add_sphere("hero", material="shell", radius=0.5, position=(0, 0, 0.5), cutaway="slice", is_hero=True)
scene.add_shadow_catcher_floor(z=0.0)
scene.frame_hero(center=(0, 0, 0.5), radius=0.5, fill_width_pct=68.0, focal_length_mm=50.0)

# 1) Mandatory fast preflight check before full render
report = scene.preflight(frame=1, mode="preview")
assert report["ok"], report["warnings"]

# 2) Fast 360x640 mute opening comparison (30 frames in ~1-2s)
scene.render_mp4("out/hook_mute.mp4", frame_start=1, frame_end=30, mode="mute_hook", watermark="", nvenc=True)

# 3) Direct captioned master MP4 or 16-bit PNG frames
scene.render_mp4("out/master.mp4", frame_start=1, frame_end=884, mode="master",
                 captions=[(1, 45, "Look inside this")], audio_path="voice_mix.wav")
```

---

## 3. Agent Production Loop (Mandatory Order)

1. **Start persistent VRAM daemon once** (keeps meshes & BVH resident across edits):
   ```python
   cs.DaemonClient.ensure_running()
   ```
2. **Run `scene.preflight(frame=1)`**: Verify `ok == True`, hero `width_pct` in `[55, 80]`, `center_pct` near `[50, 44]`, `clipped_highlight_pct < 2.5`, and `vram_used_mib < 7500`.
3. **Render `mute_hook` (`360×640`)**: Visually inspect the opening 2–3 seconds without sound.
4. **Render `preview` (`25%` = `324×576`)** across the full sequence (`motion pass`) using `nvenc=True` for instant motion review.
5. **Render `master` (`1296×2304`)** (`png16` frames with `--resume` or direct `--mp4` + `overlay.py` captions), inspect crops (`zdf_render crop` / `png16`), mux audio, and validate with `python scripts/check.py master.mp4`.

---

## 4. Material & Geometry Cheat Sheet

| Need | API Call |
| --- | --- |
| Human skin / organ | `cs.Material.skin_sss((0.76, 0.52, 0.42), subsurface_scale=0.025)` |
| Glass / water / lens | `cs.Material.glass((0.94, 0.98, 1.0), ior=1.5, absorption_color=(0.82, 0.95, 0.98))` |
| Brushed / worn metal | `cs.Material.metal((0.8, 0.82, 0.85), roughness=0.22, wear_amount=0.25)` |
| Red pressure shell | `cs.Material.pressure_shell((0.95, 0.12, 0.10), opacity=0.48)` |
| Smoke / shockwave plume | `cs.Material.volume((0.88, 0.9, 0.94), density=1.8, anisotropy=0.35)` |
| Blood vessel / pipe / wire | `scene.add_tube(name, mat, points=[(0,0,0), ...], radii=[0.05, ...])` |
| Bottle / eyeball / nozzle | `scene.add_lathe(name, mat, profile=[(r0, z0), (r1, z1), ...])` |
| External 3D asset | `scene.add_gltf(name, "hero.glb", mat)` or `scene.add_obj(...)` |
| Droplets / debris | `scene.add_particles(name, mat, points=[...], radii=[...])` |

---

## 5. Preflight Warning Fixes

| Warning Code | Fix |
| --- | --- |
| `HERO_NOT_VISIBLE` | Mark hero object `is_hero=True`; ensure `visible=True` and camera points at hero center. |
| `HERO_TOO_SMALL` / `HERO_CROPPED` | Adjust `fill_width_pct=68` in `scene.frame_hero(...)` or change `focal_length_mm` (`35`, `50`, `85`). |
| `HERO_OFF_TARGET` | Let `scene.frame_hero(..., target_y_pct=44.0)` compute `camera["target"]`. |
| `HIGHLIGHT_CLIPPING` | Reduce `ASDK_Key` `power_watts` or set `scene.render["exposure"] = -0.4`. |
