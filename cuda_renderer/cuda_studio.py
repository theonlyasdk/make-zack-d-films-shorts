"""High-performance CUDA + OptiX 3D studio SDK for make-zack-d-films-shorts.

Drop-in accelerated counterpart to studio.py with:
- Exact SKILL.md defaults (1296x2304, 30000/1001 fps, 884 frames, seed 73129, AgX Medium High Contrast)
- Identical three-point disk lighting (ASDK_Key, ASDK_Fill, ASDK_Rim)
- Ergonomic Python builders for PBR/SSS/glass materials, ray-time capped cutaways,
  depth-tested pressure shells, volumes, camera framing math, and persistent VRAM daemon control.
"""
from __future__ import annotations

import json
import math
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

CUDA_ROOT = Path(__file__).resolve().parent
SKILL_ROOT = CUDA_ROOT.parent


def find_renderer_binary() -> Path:
    candidates = [
        CUDA_ROOT / "zdf_render.exe",
        SKILL_ROOT / "cuda_renderer" / "zdf_render.exe",
    ]
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError(
        "zdf_render.exe not found in cuda_renderer/. Use Blender/Cycles (scripts/studio.py)."
    )


def keyframe(frame: float, value: Any, interp: str = "ease_in_out") -> dict[str, Any]:
    return {"frame": float(frame), "value": value, "interp": interp}


def keys(points: Sequence[tuple[Any, ...]]) -> list[dict[str, Any]]:
    """Convert [(frame, value[, interp]), ...] into Scene IR keyframes."""
    out = []
    for item in points:
        if len(item) == 2:
            f, v = item
            interp = "ease_in_out"
        else:
            f, v, interp = item[0], item[1], item[2]
        out.append({"frame": float(f), "value": v, "interp": interp})
    return out


class Material:
    """Factory helpers for physically based materials aligned with ZDF style."""

    @staticmethod
    def principled(
        base_color: Sequence[float] = (0.8, 0.8, 0.8),
        *,
        metallic: float = 0.0,
        roughness: float = 0.35,
        anisotropic: float = 0.0,
        ior: float = 1.45,
        transmission: float = 0.0,
        absorption_color: Sequence[float] = (1.0, 1.0, 1.0),
        absorption_distance: float = 1.0,
        subsurface_weight: float = 0.0,
        subsurface_radius: Sequence[float] = (1.0, 0.25, 0.12),
        subsurface_scale: float = 0.02,
        coat_weight: float = 0.0,
        coat_roughness: float = 0.05,
        emission_color: Sequence[float] = (0.0, 0.0, 0.0),
        emission_strength: Any = 0.0,
        wear_amount: float = 0.0,
        wear_scale: float = 8.0,
        base_color_tex: str = "",
        roughness_tex: str = "",
        normal_tex: str = "",
    ) -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": "principled",
            "base_color": list(base_color),
            "metallic": float(metallic),
            "roughness": float(roughness),
            "anisotropic": float(anisotropic),
            "ior": float(ior),
            "transmission": float(transmission),
            "absorption_color": list(absorption_color),
            "absorption_distance": float(absorption_distance),
            "subsurface_weight": float(subsurface_weight),
            "subsurface_radius": list(subsurface_radius),
            "subsurface_scale": float(subsurface_scale),
            "coat_weight": float(coat_weight),
            "coat_roughness": float(coat_roughness),
            "emission_color": list(emission_color),
            "emission_strength": emission_strength,
            "wear_amount": float(wear_amount),
            "wear_scale": float(wear_scale),
        }
        if base_color_tex:
            d["base_color_tex"] = base_color_tex
        if roughness_tex:
            d["roughness_tex"] = roughness_tex
        if normal_tex:
            d["normal_tex"] = normal_tex
        return d

    @staticmethod
    def skin_sss(
        base_color: Sequence[float] = (0.76, 0.52, 0.42),
        roughness: float = 0.42,
        subsurface_scale: float = 0.025,
    ) -> dict[str, Any]:
        return Material.principled(
            base_color,
            roughness=roughness,
            subsurface_weight=0.85,
            subsurface_radius=(1.0, 0.28, 0.14),
            subsurface_scale=subsurface_scale,
            coat_weight=0.08,
            coat_roughness=0.25,
            wear_amount=0.12,
            wear_scale=18.0,
        )

    @staticmethod
    def glass(
        tint: Sequence[float] = (0.94, 0.98, 1.0),
        ior: float = 1.5,
        roughness: float = 0.02,
        absorption_color: Sequence[float] = (0.85, 0.95, 0.98),
        absorption_distance: float = 0.8,
    ) -> dict[str, Any]:
        return Material.principled(
            tint,
            roughness=roughness,
            ior=ior,
            transmission=1.0,
            absorption_color=absorption_color,
            absorption_distance=absorption_distance,
        )

    @staticmethod
    def metal(
        base_color: Sequence[float] = (0.82, 0.84, 0.86),
        roughness: float = 0.22,
        wear_amount: float = 0.25,
        anisotropic: float = 0.0,
    ) -> dict[str, Any]:
        return Material.principled(
            base_color,
            metallic=1.0,
            roughness=roughness,
            anisotropic=anisotropic,
            wear_amount=wear_amount,
            wear_scale=12.0,
        )

    @staticmethod
    def pressure_shell(
        color: Sequence[float] = (0.95, 0.12, 0.10),
        opacity: float = 0.48,
        fresnel_power: float = 2.2,
        emission_strength: Any = 0.6,
    ) -> dict[str, Any]:
        return {
            "kind": "fresnel_shell",
            "base_color": list(color),
            "shell_opacity": float(opacity),
            "shell_fresnel_power": float(fresnel_power),
            "emission_strength": emission_strength,
        }

    @staticmethod
    def volume(
        color: Sequence[float] = (0.88, 0.90, 0.94),
        density: float = 1.8,
        anisotropy: float = 0.35,
        emission_color: Sequence[float] = (0.0, 0.0, 0.0),
        emission_strength: Any = 0.0,
    ) -> dict[str, Any]:
        return {
            "kind": "volume",
            "base_color": list(color),
            "volume_density": float(density),
            "volume_anisotropy": float(anisotropy),
            "emission_color": list(emission_color),
            "emission_strength": emission_strength,
        }

    @staticmethod
    def shadow_catcher() -> dict[str, Any]:
        return {"kind": "shadow_catcher"}


@dataclass
class Scene:
    """Complete Zack D. Films 3D Scene IR builder."""

    render: dict[str, Any] = field(default_factory=dict)
    environment: dict[str, Any] = field(
        default_factory=lambda: {
            "mode": "studio_gradient",
            "top_srgb": [0.5137, 0.7373, 0.8980],     # #83BCE5
            "bottom_srgb": [0.8510, 0.9373, 0.9843],  # #D9EFFB
            "ambient_strength": 0.12,
        }
    )
    camera: dict[str, Any] = field(
        default_factory=lambda: {
            "sensor_width_mm": 36.0,
            "focal_length_mm": 50.0,
            "position": [0.0, -4.0, 0.8],
            "target": [0.0, 0.0, 0.0],
            "up": [0.0, 0.0, 1.0],
            "roll_deg": 0.0,
            "f_stop": 0.0,
            "focus_distance": 0.0,
        }
    )
    lights: list[dict[str, Any]] = field(default_factory=list)
    materials: dict[str, dict[str, Any]] = field(default_factory=dict)
    cutaways: list[dict[str, Any]] = field(default_factory=list)
    objects: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.render:
            configure(self, preview=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": "1.0",
            "render": self.render,
            "environment": self.environment,
            "camera": self.camera,
            "lights": self.lights,
            "materials": self.materials,
            "cutaways": self.cutaways,
            "objects": self.objects,
        }

    def to_json(self, path: Optional[str | Path] = None) -> str:
        s = json.dumps(self.to_dict(), indent=2)
        if path is not None:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(s, encoding="utf-8")
        return s

    def set_material(self, name: str, spec: dict[str, Any]) -> str:
        self.materials[name] = spec
        return name

    def add_cutaway(
        self,
        name: str,
        *,
        shape: str = "box",
        interior_material: str,
        position: Any = (0.0, 0.0, 0.0),
        rotation_deg: Any = (0.0, 0.0, 0.0),
        size: Any = (1.0, 1.0, 1.0),
        enabled: Any = True,
    ) -> str:
        self.cutaways.append(
            {
                "name": name,
                "shape": shape,
                "position": position if isinstance(position, list) and position and isinstance(position[0], dict) else list(position),
                "rotation_deg": rotation_deg if isinstance(rotation_deg, list) and rotation_deg and isinstance(rotation_deg[0], dict) else list(rotation_deg),
                "size": size if isinstance(size, list) and size and isinstance(size[0], dict) else list(size),
                "interior_material": interior_material,
                "enabled": enabled,
            }
        )
        return name

    def _add_obj(
        self,
        name: str,
        geometry: dict[str, Any],
        material: str,
        *,
        is_hero: bool = False,
        cutaway: str = "",
        shadow_catcher: bool = False,
        visible: Any = True,
        position: Any = (0.0, 0.0, 0.0),
        rotation_deg: Any = (0.0, 0.0, 0.0),
        scale: Any = (1.0, 1.0, 1.0),
    ) -> str:
        def _v3(x: Any) -> Any:
            return x if isinstance(x, list) and x and isinstance(x[0], dict) else list(x)

        obj: dict[str, Any] = {
            "name": name,
            "is_hero": bool(is_hero),
            "geometry": geometry,
            "material": material,
            "shadow_catcher": bool(shadow_catcher),
            "visible": visible,
            "position": _v3(position),
            "rotation_deg": _v3(rotation_deg),
            "scale": _v3(scale),
        }
        if cutaway:
            obj["cutaway"] = cutaway
        self.objects.append(obj)
        return name

    def add_sphere(self, name: str, material: str, radius: float = 0.5, segments: int = 64, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "sphere", "radius": radius, "segments": segments}, material, **kw)

    def add_box(self, name: str, material: str, size: Sequence[float] = (1, 1, 1), bevel: float = 0.0, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "box", "size": list(size), "bevel": bevel}, material, **kw)

    def add_cylinder(self, name: str, material: str, radius: float = 0.5, height: float = 1.0, segments: int = 64, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "cylinder", "radius": radius, "height": height, "segments": segments}, material, **kw)

    def add_capsule(self, name: str, material: str, radius: float = 0.3, height: float = 1.2, segments: int = 48, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "capsule", "radius": radius, "height": height, "segments": segments}, material, **kw)

    def add_torus(self, name: str, material: str, radius: float = 0.5, radius_minor: float = 0.15, segments: int = 64, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "torus", "radius": radius, "radius_minor": radius_minor, "segments": segments}, material, **kw)

    def add_plane(self, name: str, material: str, size: Sequence[float] = (20.0, 20.0, 1.0), **kw: Any) -> str:
        return self._add_obj(name, {"kind": "plane", "size": list(size)}, material, **kw)

    def add_tube(self, name: str, material: str, points: Sequence[Sequence[float]], radii: Optional[Sequence[float]] = None, radius: float = 0.05, segments: int = 24, **kw: Any) -> str:
        geom: dict[str, Any] = {"kind": "tube", "points": [list(p) for p in points], "radius": radius, "segments": segments}
        if radii is not None:
            geom["radii"] = [float(r) for r in radii]
        return self._add_obj(name, geom, material, **kw)

    def add_lathe(self, name: str, material: str, profile: Sequence[Sequence[float]], segments: int = 64, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "lathe", "profile": [list(p) for p in profile], "segments": segments}, material, **kw)

    def add_gltf(self, name: str, path: str, material: str, mesh_index: int = -1, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "gltf", "path": str(path), "mesh_index": mesh_index}, material, **kw)

    def add_obj(self, name: str, path: str, material: str, **kw: Any) -> str:
        return self._add_obj(name, {"kind": "obj", "path": str(path)}, material, **kw)

    def add_particles(self, name: str, material: str, points: Sequence[Sequence[float]], radii: Optional[Sequence[float]] = None, radius: float = 0.03, segments: int = 14, **kw: Any) -> str:
        geom: dict[str, Any] = {"kind": "particles", "points": [list(p) for p in points], "radius": radius, "segments": segments}
        if radii is not None:
            geom["radii"] = [float(r) for r in radii]
        return self._add_obj(name, geom, material, **kw)

    def add_shadow_catcher_floor(self, z: float = 0.0, size: float = 120.0) -> str:
        self.set_material("ASDK_ShadowCatcher", Material.shadow_catcher())
        return self.add_plane("ASDK_Floor", "ASDK_ShadowCatcher", size=(size, size, 1.0), position=(0.0, 0.0, z), shadow_catcher=True)

    def frame_hero(
        self,
        center: Sequence[float] = (0.0, 0.0, 0.0),
        radius: float = 1.0,
        *,
        fill_width_pct: float = 68.0,
        target_y_pct: float = 44.0,
        focal_length_mm: float = 50.0,
        azimuth_deg: float = 0.0,
        elevation_deg: float = 12.0,
    ) -> None:
        """Position camera automatically to satisfy SKILL.md framing (center ~50%,44%, width 55-80%)."""
        sensor_w = float(self.camera.get("sensor_width_mm", 36.0))
        half_fov_x = math.atan((sensor_w * 0.5) / focal_length_mm)
        dist = radius / (math.tan(half_fov_x) * (fill_width_pct / 100.0))

        # Shift target slightly downward in world Z so subject projects near 44% vertical (upper-middle above captions)
        aspect = float(self.render.get("height", 2304)) / float(self.render.get("width", 1296))
        half_view_h = dist * math.tan(half_fov_x) * aspect
        # Screen center is 50%; 44% is 6% above center => aim camera slightly lower (-Z)
        z_shift = -((50.0 - target_y_pct) / 50.0) * half_view_h

        az = math.radians(azimuth_deg)
        el = math.radians(elevation_deg)
        # Front camera on -Y
        dx = math.sin(az) * math.cos(el) * dist
        dy = -math.cos(az) * math.cos(el) * dist
        dz = math.sin(el) * dist

        tgt = [float(center[0]), float(center[1]), float(center[2]) + z_shift]
        pos = [tgt[0] + dx, tgt[1] + dy, tgt[2] + dz]
        self.camera["focal_length_mm"] = focal_length_mm
        self.camera["target"] = tgt
        self.camera["position"] = pos

    def preflight(self, frame: Optional[int] = None, mode: str = "preview", use_daemon: bool = True) -> dict[str, Any]:
        f = frame if frame is not None else int(self.render.get("frame_start", 1))
        if use_daemon:
            try:
                return DaemonClient().request({"op": "preflight", "scene_json": self.to_dict(), "frame": f, "mode": mode})
            except OSError:
                pass
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
            tf.write(self.to_json())
            tmp_path = tf.name
        try:
            exe = find_renderer_binary()
            cmd = [str(exe), "preflight", tmp_path, "--frame", str(f)]
            if mode:
                cmd += ["--mode", mode]
            out = subprocess.check_output(cmd, text=True)
            return json.loads(out)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def render_frames(
        self,
        out_dir: str | Path,
        *,
        frame_start: Optional[int] = None,
        frame_end: Optional[int] = None,
        mode: str = "master",
        resume: bool = True,
        use_daemon: bool = True,
    ) -> dict[str, Any]:
        fs = frame_start if frame_start is not None else int(self.render.get("frame_start", 1))
        fe = frame_end if frame_end is not None else int(self.render.get("frame_end", 884))
        if use_daemon:
            try:
                return DaemonClient().request(
                    {
                        "op": "render",
                        "scene_json": self.to_dict(),
                        "frame_start": fs,
                        "frame_end": fe,
                        "out_dir": str(Path(out_dir).resolve()),
                        "mode": mode,
                        "resume": resume,
                    }
                )
            except OSError:
                pass
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
            tf.write(self.to_json())
            tmp_path = tf.name
        try:
            exe = find_renderer_binary()
            cmd = [
                str(exe),
                "render",
                tmp_path,
                "--frames",
                f"{fs}-{fe}",
                "--out",
                str(out_dir),
                "--mode",
                mode,
            ]
            if resume:
                cmd.append("--resume")
            out = subprocess.check_output(cmd, text=True)
            return json.loads(out)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def render_mp4(
        self,
        out_mp4: str | Path,
        *,
        frame_start: Optional[int] = None,
        frame_end: Optional[int] = None,
        mode: str = "master",
        captions: Optional[Sequence[tuple[int, int, str]]] = None,
        watermark: str = "@yourhandle",
        audio_path: Optional[str | Path] = None,
        nvenc: bool = False,
        use_daemon: bool = True,
    ) -> dict[str, Any]:
        """Render frame range directly to MP4 via FFmpeg pipe with optional cached overlay.py captions & audio."""
        fs = frame_start if frame_start is not None else int(self.render.get("frame_start", 1))
        fe = frame_end if frame_end is not None else int(self.render.get("frame_end", 884))

        overlay_dir_obj: Optional[tempfile.TemporaryDirectory] = None
        overlay_dir_str = ""
        if captions is not None or watermark:
            import sys
            scripts_dir = str(SKILL_ROOT / "scripts")
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            import overlay as zdf_overlay

            overlay_dir_obj = tempfile.TemporaryDirectory()
            ov_root = Path(overlay_dir_obj.name)
            overlay_dir_str = str(ov_root)

            # Determine target pixel size
            if mode == "mute_hook":
                tw, th = 360, 640
            elif mode == "preview":
                tw = int(self.render.get("width", 1296)) * 25 // 100
                th = int(self.render.get("height", 2304)) * 25 // 100
            else:
                tw = int(self.render.get("width", 1296)) * int(self.render.get("resolution_percentage", 100)) // 100
                th = int(self.render.get("height", 2304)) * int(self.render.get("resolution_percentage", 100)) // 100

            frame_text: dict[int, str] = {}
            if captions:
                for cs, ce, txt in captions:
                    for fi in range(max(fs, cs), min(fe, ce) + 1):
                        frame_text[fi] = txt

            layer_cache: dict[str, Path] = {}
            for fi in range(fs, fe + 1):
                txt = frame_text.get(fi, "")
                if txt not in layer_cache:
                    img = zdf_overlay.layer(txt, watermark=watermark)
                    if (tw, th) != img.size:
                        img = img.resize((tw, th))
                    cached_p = ov_root / f"_uniq_{len(layer_cache)}.png"
                    img.save(cached_p)
                    layer_cache[txt] = cached_p
                dst = ov_root / f"frame_{fi:04d}.png"
                if not dst.exists():
                    try:
                        dst.hardlink_to(layer_cache[txt])
                    except OSError:
                        dst.write_bytes(layer_cache[txt].read_bytes())

        raw_mp4 = Path(out_mp4)
        temp_video_only = raw_mp4.with_suffix(".video_only.mp4") if audio_path else raw_mp4

        try:
            if use_daemon:
                try:
                    res = DaemonClient().request(
                        {
                            "op": "render",
                            "scene_json": self.to_dict(),
                            "frame_start": fs,
                            "frame_end": fe,
                            "mp4": str(temp_video_only.resolve()),
                            "overlay_dir": overlay_dir_str,
                            "mode": mode,
                            "nvenc": nvenc,
                        }
                    )
                except OSError:
                    res = self._run_cli_mp4(fs, fe, temp_video_only, overlay_dir_str, mode, nvenc)
            else:
                res = self._run_cli_mp4(fs, fe, temp_video_only, overlay_dir_str, mode, nvenc)

            if audio_path:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-loglevel",
                        "error",
                        "-i",
                        str(temp_video_only),
                        "-i",
                        str(audio_path),
                        "-c:v",
                        "copy",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-ar",
                        "48000",
                        "-ac",
                        "2",
                        "-movflags",
                        "+faststart",
                        "-shortest",
                        str(raw_mp4),
                    ],
                    check=True,
                )
                temp_video_only.unlink(missing_ok=True)
                res["mp4"] = str(raw_mp4)
            return res
        finally:
            if overlay_dir_obj is not None:
                overlay_dir_obj.cleanup()

    def _run_cli_mp4(
        self, fs: int, fe: int, mp4_path: Path, overlay_dir: str, mode: str, nvenc: bool
    ) -> dict[str, Any]:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
            tf.write(self.to_json())
            tmp_path = tf.name
        try:
            exe = find_renderer_binary()
            cmd = [
                str(exe),
                "render",
                tmp_path,
                "--frames",
                f"{fs}-{fe}",
                "--mp4",
                str(mp4_path),
                "--mode",
                mode,
            ]
            if overlay_dir:
                cmd += ["--overlay-dir", overlay_dir]
            if nvenc:
                cmd.append("--nvenc")
            out = subprocess.check_output(cmd, text=True)
            return json.loads(out)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


def configure(scene: Scene, preview: bool = False, mute_hook: bool = False) -> None:
    """Drop-in parity with studio.configure(scene, preview=False)."""
    if mute_hook:
        preset = "mute_hook"
        w, h, pct = 360, 640, 100
        s_min, s_max, thresh = 8, 24, 0.05
    elif preview:
        preset = "preview"
        w, h, pct = 1296, 2304, 25
        s_min, s_max, thresh = 8, 32, 0.04
    else:
        preset = "master"
        w, h, pct = 1296, 2304, 100
        s_min, s_max, thresh = 32, 256, 0.008

    scene.render = {
        "preset": preset,
        "width": w,
        "height": h,
        "resolution_percentage": pct,
        "fps_num": 30000,
        "fps_den": 1001,
        "frame_start": 1,
        "frame_end": 884,
        "seed": 73129,
        "animated_seed": False,
        "samples_min": s_min,
        "samples_max": s_max,
        "adaptive_threshold": thresh,
        "max_bounces": 10,
        "diffuse_bounces": 3,
        "glossy_bounces": 4,
        "transmission_bounces": 8,
        "transparent_max_bounces": 12,
        "volume_bounces": 2,
        "denoiser": "optix_temporal",
        "view_transform": "AgX_Medium_High_Contrast",
        "exposure": 0.0,
        "film_transparent": True,
        "output_format": "png16",
        "aovs": ["beauty"],
        "shutter_angle": 0.0,
    }


def lights(scene: Scene, center: Sequence[float] = (0.0, 0.0, 0.0), radius: float = 1.0) -> None:
    """Drop-in parity with studio.lights(scene, center, radius). Front camera on -Y."""
    if radius <= 0:
        raise ValueError("Positive radius in scene units required")
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    scene.lights = [l for l in scene.lights if not l.get("name", "").startswith("ASDK_")]
    rig = [
        ("Key", (-3.0, -4.0, 4.0), 3.0, 1250.0, (1.0, 0.89, 0.79)),
        ("Fill", (3.0, -3.0, 2.0), 4.0, 410.0, (0.74, 0.87, 1.0)),
        ("Rim", (2.0, 3.0, 3.0), 2.0, 950.0, (0.84, 0.93, 1.0)),
    ]
    for role, offset, size, watts, rgb in rig:
        scene.lights.append(
            {
                "name": f"ASDK_{role}",
                "type": "disk",
                "position": [cx + offset[0] * radius, cy + offset[1] * radius, cz + offset[2] * radius],
                "target": [cx, cy, cz],
                "color": list(rgb),
                "power_watts": float(watts * (radius ** 2)),
                "radius": float(size * radius),
            }
        )


class DaemonClient:
    """Persistent VRAM scene server client (keeps BLAS & textures hot between renders)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 7319) -> None:
        self.host = host
        self.port = port

    def request(self, payload: dict[str, Any], timeout: float = 300.0) -> dict[str, Any]:
        with socket.create_connection((self.host, self.port), timeout=timeout) as sock:
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            chunks: list[bytes] = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data:
                    break
        text = b"".join(chunks).decode("utf-8").strip()
        resp = json.loads(text)
        if resp.get("status") == "error":
            raise RuntimeError(resp.get("error", "Daemon error"))
        return resp

    @classmethod
    def ensure_running(cls, port: int = 7319) -> "DaemonClient":
        cli = cls(port=port)
        try:
            cli.request({"op": "info"}, timeout=1.0)
            return cli
        except OSError:
            exe = find_renderer_binary()
            subprocess.Popen(
                [str(exe), "daemon", "--port", str(port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
            )
            for _ in range(30):
                time.sleep(0.15)
                try:
                    cli.request({"op": "info"}, timeout=1.0)
                    return cli
                except OSError:
                    continue
            raise RuntimeError("Failed to start zdf_render daemon")
