# Zack D. Films Visual Patterns (`cuda_studio`)

Concrete recipes for every visual requirement in [`SKILL.md`](../../SKILL.md).

---

## 1. Ray-Time Capped Cutaways (Cross-Sections Without Mesh Artifacts)

Instead of fragile boolean mesh operations that fail on curved surfaces, `zdf_render` evaluates cutaways analytically during hardware ray traversal:

```python
scene.set_material("outer_wall", cs.Material.principled((0.82, 0.45, 0.38), roughness=0.4))
scene.set_material("inner_core", cs.Material.principled((0.95, 0.18, 0.14), roughness=0.28, subsurface_weight=0.5))

# Animate the slicing wedge opening between frames 60 and 150
scene.add_cutaway(
    "wedge_cut",
    shape="box",
    interior_material="inner_core",
    position=cs.keys([(1, (1.2, -1.2, 1.2)), (60, (0.35, -0.35, 0.6)), (150, (0.2, -0.2, 0.5))]),
    size=(0.8, 0.8, 0.8),
)
scene.add_sphere("organ", material="outer_wall", radius=0.45, cutaway="wedge_cut", position=(0, 0, 0.5), is_hero=True)
```

- **Why it works:** Closed meshes intersected by `box`, `halfspace`, `cylinder`, or `sphere` cutaways automatically cap the exposed cross-section with exact analytic normals and shade it using `interior_material`.
- **Supported shapes:** `"box"`, `"halfspace"` (`z > 0` clipped in local space), `"cylinder"`, `"sphere"`.

---

## 2. Depth-Tested Translucent Pressure & Stress Shells

To visualize internal pressure, shockwaves, or heat without looking like solid plastic:

```python
scene.set_material("pressure_red", cs.Material.pressure_shell((0.98, 0.10, 0.08), opacity=0.50, fresnel_power=2.2, emission_strength=0.7))
scene.add_sphere(
    "pressure_shell",
    material="pressure_red",
    radius=cs.keys([(90, 0.1), (130, 0.52)]),  # or animate scale!
    scale=cs.keys([(90, (0.2, 0.2, 0.2)), (130, (1.05, 1.05, 1.05))]),
    position=(0, 0, 0.5),
)
```

- Shadow rays automatically ignore `fresnel_shell` objects so the annotation never casts fake opaque shadows onto physical parts.

---

## 3. Continuous Push-In & `35mm -> 50mm -> 85mm` Choreography

Avoid cycling random cuts. Use eased focal-length and camera-position keyframes aligned to speech timestamps:

```python
scene.camera["focal_length_mm"] = cs.keys([
    (1,   35.0, "ease_in_out"),  # Context establish
    (90,  50.0, "ease_in_out"),  # Physical interaction
    (240, 85.0, "ease_in_out"),  # Macro causal reveal
])
scene.camera["position"] = cs.keys([
    (1,   (0.0, -3.2, 1.1), "ease_in_out"),
    (90,  (0.3, -2.1, 0.8), "ease_in_out"),
    (240, (0.15, -1.2, 0.58), "ease_in_out"),
])
```

---

## 4. Studio Backdrop (`#83BCE5 -> #D9EFFB`) & Shadow Catcher

- **Single-pass studio render:** Set `scene.render["film_transparent"] = False`, `scene.environment["mode"] = "studio_gradient"`, and call `scene.add_shadow_catcher_floor(z=0.0)`.
- **Multipass EXR compositing:** Set `scene.render["film_transparent"] = True`, `scene.render["output_format"] = "exr16"`, and `scene.render["aovs"] = ["beauty", "albedo", "normal", "depth", "shadow_catcher", "motion"]`.

---

## 5. Slow-Motion Decisive Instant (Bullet Time)

Keep physical motion continuous while slowing time around contact:
- Place keyframes closer in value / farther apart in `frame` across the contact window (e.g., `240 -> 360` spans `0.2s` of physical travel over `4.0s` of screen time), and optionally enable `scene.render["shutter_angle"] = 0.25` for subtle motion blur only where needed.
