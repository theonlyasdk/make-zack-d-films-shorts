# Renderer Architecture (`zdf_render`)

`zdf_render` is a **C++20 + CUDA 13.5 + NVIDIA OptiX 9.1** hardware-accelerated raytraced renderer built specifically for high-throughput, deterministic agentic video generation.

---

## 1. Execution Pipeline

```
Scene JSON / Python SDK
   │
   ▼
[Host: C++20] scene_ir + asset_loader (glTF/OBJ/Procedural)
   │  └─ Geometry Fingerprint (FNV-1a) ──► Skip upload if already in VRAM (Daemon mode)
   ▼
[OptiX 9.1] Compacted Static BLAS + Per-Frame TLAS
   │
   ▼
[OptiX Device Kernels: optix_programs.optixir]
   ├─ Stratified Van der Corput / PCG Subpixel Sampling (seed 73129)
   ├─ Adaptive Per-Pixel Variance Stopping (every 8 samples)
   ├─ Principled BSDF (Anisotropic GGX VNDF, Beer-Lambert Transmission, Random-Walk SSS, Micro-Wear)
   ├─ Ray-Time Analytic Cutaway Capping (__anyhit__ah + back-face cap in __closesthit__ch)
   ├─ Depth-Tested Fresnel Annotation Shells + Volume Scattering (HG Phase)
   ├─ MIS Direct Lighting (Disk, Rect, Point, Sun) + Studio/HDRI Env
   └─ Primary AOVs: Beauty, Albedo, World Normal, Motion Vectors, Depth, ObjectID, ShadowCatcher
   │
   ▼
[OptiX AI Denoiser] OPTIX_DENOISER_MODEL_KIND_TEMPORAL_AOV (or AOV / none)
   │
   ▼
[CUDA Post-Process: post_agx.cu]
   ├─ Studio Gradient Composite (#83BCE5 -> #D9EFFB) or Transparent Straight Alpha
   ├─ AgX + Medium High Contrast View Transform
   ├─ Optional GPU Caption & Watermark RGBA8 Alpha-Over Composite
   └─ Preflight Hero BBox + Highlight Clipping GPU Reduction
   │
   ▼
[Host Output] 16-bit PNG / FP16 Multi-Channel EXR / Direct FFmpeg Raw Pipe (H.264 BT.709)
```

---

## 2. Performance Optimizations for RTX Hardware (e.g., RTX 5060 8 GB)

1. **OptiX-IR (`--optix-ir`) + Hardware RT Cores**: Ray-triangle intersection and BVH traversal run natively on RT Cores; static BLAS structures are compacted (`OPTIX_BUILD_FLAG_ALLOW_COMPACTION`).
2. **Persistent VRAM Daemon (`zdf_render daemon`)**: Keeps meshes, textures, and compacted BLAS resident in GPU memory across agent edits, `preflight`, `crop`, and frame-range retries.
3. **Direct FFmpeg Raw RGBA8 Pipe (`--mp4`)**: Streams graded frames directly into FFmpeg over stdin without writing/reading 884 intermediate PNGs on disk.
4. **Frame-Hash Manifest Caching (`--resume`)**: Writes per-frame fingerprints to `manifest.json` so re-renders skip unchanged frames automatically.
5. **Adaptive Variance Sampling**: Converged studio backgrounds and smooth surfaces stop early at `samples_min` (`32`), focusing samples on glossy, refractive, and SSS silhouettes up to `samples_max` (`256`).

---

## 3. CLI Reference

```powershell
# Inspect GPU & OptiX runtime
cuda_renderer\zdf_render.exe info

# Fast agent framing, clipping, and VRAM preflight
cuda_renderer\zdf_render.exe preflight scene.json --frame 1 --mode preview

# Render 360x640 mute hook preview directly to MP4 (NVENC optional)
cuda_renderer\zdf_render.exe render scene.json --frames 1-90 --mp4 hook.mp4 --mode mute_hook --nvenc

# Render 16-bit PNG sequence with manifest resume
cuda_renderer\zdf_render.exe render scene.json --frames 1-884 --out frames_out --mode master --resume

# Render full-res inspection crop
cuda_renderer\zdf_render.exe render scene.json --frame 142 --crop 300,600,512,512 --out crops

# Start persistent VRAM daemon
cuda_renderer\zdf_render.exe daemon --port 7319
```

---

## 4. Rebuilding From Source

```powershell
# Prerequisites: VS 2022/2026 C++ Build Tools + .build-venv CUDA 13.5 wheels + third_party/optix-dev
$vs = "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
cmd /c "`"$vs`" && cmake -S engine -B engine/build && cmake --build engine/build --config Release -j"
```
