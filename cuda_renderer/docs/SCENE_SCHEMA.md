# Declarative Scene IR Schema (`schema/scene.schema.json`)

`zdf_render.exe` consumes a JSON Scene Intermediate Representation validated against [`scene.schema.json`](../scene.schema.json). Python scripts built with [`cuda_studio.py`](../cuda_studio.py) serialize directly to this format.

---

## Top-Level Structure

```json
{
  "version": "1.0",
  "render": { ... },
  "environment": { ... },
  "camera": { ... },
  "lights": [ ... ],
  "materials": { "name": { ... } },
  "cutaways": [ ... ],
  "objects": [ ... ]
}
```

---

## Key Sections

### `render`
- `preset`: `"master"` | `"preview"` | `"mute_hook"` | `"custom"`
- `width`, `height`, `resolution_percentage`: Master default `1296 × 2304` at `100%`; `preview` uses `25%` (`324 × 576`); `mute_hook` uses `360 × 640`.
- `fps_num`, `fps_den`: Constant `30000 / 1001` (`29.97` fps, `884` frames = `29.5s`).
- `seed`, `animated_seed`: Default `73129`, `false`.
- `samples_min`, `samples_max`, `adaptive_threshold`: Default `32`, `256`, `0.008` (preview `8/32/0.04`).
- `max_bounces`, `diffuse_bounces`, `glossy_bounces`, `transmission_bounces`, `transparent_max_bounces`, `volume_bounces`: Defaults `10, 3, 4, 8, 12, 2`.
- `denoiser`: `"optix_temporal"` (recommended for sequences), `"optix_aov"` (single frames), or `"none"`.
- `view_transform`: `"AgX_Medium_High_Contrast"` (default), `"AgX_Base"`, or `"Linear"`.
- `film_transparent`: `true` for RGBA alpha/shadow-catcher export, `false` to bake `#83BCE5 -> #D9EFFB`.
- `output_format`: `"png16"` | `"png8"` | `"exr16"` | `"raw_rgba8"` | `"mp4"`.

### `materials.<name>`
- `kind`: `"principled"` | `"fresnel_shell"` | `"shadow_catcher"` | `"emission"` | `"volume"`.
- Principled PBR: `base_color`, `base_color_tex`, `metallic`, `roughness`, `roughness_tex`, `normal_tex`, `anisotropic`, `ior`, `transmission`, `absorption_color`, `absorption_distance`, `subsurface_weight`, `subsurface_radius`, `subsurface_scale`, `coat_weight`, `coat_roughness`, `emission_color`, `emission_strength`, `wear_amount`, `wear_scale`.

### `objects[]`
- `is_hero`: Boolean; used by `preflight` to measure exact screen-space framing `(50%, 44%)` and width `55–80%`.
- `geometry.kind`: `"gltf"` | `"obj"` | `"sphere"` | `"box"` | `"cylinder"` | `"capsule"` | `"torus"` | `"plane"` | `"tube"` | `"lathe"` | `"volume_box"` | `"particles"`.
- `cutaway`: Optional name referencing `cutaways[].name`.
- `shadow_catcher`: Boolean; captures contact & area shadows without solid diffuse shading.

### Keyframed Properties (`anim_scalar`, `anim_vec3`, `anim_bool`)
Any animatable field accepts either a static constant OR a sorted list of keyframe objects:
```json
[
  { "frame": 1, "value": [0, -3.5, 1.0], "interp": "ease_in_out" },
  { "frame": 90, "value": [0, -1.8, 0.6], "interp": "ease_out" }
]
```
Supported `interp` values: `"linear"`, `"ease_in_out"`, `"ease_in"`, `"ease_out"`, `"step"`.
