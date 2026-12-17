# Make Zack D. Films-Style Shorts

An AI agent skill that turns a single prompt (like *"What would happen if Earth lost its atmosphere?"*) into a finished 29.5-second vertical 3D explainer video (9:16, 1296×2304) with synced narration, captions, and sound effects.

It uses **Blender (Cycles)** by default for realistic 3D rendering, and includes a compiled **Windows CUDA + OptiX** fallback renderer (`cuda_renderer/`) in case Blender isn't available.

---

## How to Use It (Simple Guide)

### 1. Add the skill to your AI agent
Clone or copy this folder into your agent's skills directory:

```bash
git clone https://github.com/theonlyasdk/make-zack-d-films-shorts.git
```

For example:
- **Global skills:** `~/.agents/skills/make-zack-d-films-shorts`
- **Project-only skills:** `<your-project>/.agents/skills/make-zack-d-films-shorts`

### 2. Install the required tools
Make sure these are available on your computer:
- **Blender** (with Cycles) — primary 3D renderer
- **Python 3** with **Pillow** (`pip install pillow`) — for captions & watermark
- **FFmpeg** & **FFprobe** — for audio mixing, video encoding, and quality checks
- **Fonts** — static **Inter Bold** and **Barlow Condensed Bold** (set `ASDK_INTER_BOLD` and `ASDK_BARLOW_BOLD` environment variables to their `.ttf` file paths if not auto-detected)

> **Optional fallback:** If you are on Windows with an NVIDIA RTX GPU and Blender isn't installed or fails, the agent can automatically fall back to `cuda_renderer/zdf_render.exe`.

### 3. Customize your watermark
Search for `@yourhandle` in `SKILL.md`, `scripts/overlay.py`, and `cuda_renderer/cuda_studio.py`, and replace it with your own channel handle (or pass an empty string `""` for no watermark).

### 4. Ask your agent to make a video
Once installed, just give your AI coding agent a topic in plain English, for example:
- *"Use make-zack-d-films-shorts to make a video about what would happen if Earth lost its atmosphere."*
- *"Make a Zack D. Films-style Short explaining how noise-canceling headphones work."*

The agent will research the facts, write the ~85-word script, generate narration, build and render the 3D scenes, overlay captions, mix the audio, and verify the final `.mp4`.

---

## Repository Structure

| Path | Purpose |
| --- | --- |
| `SKILL.md` | Full instructions and production standards the AI agent follows |
| `agents/openai.yaml` | Skill metadata and default prompt |
| `scripts/studio.py` | Primary Blender Cycles render & 3-point studio lighting setup |
| `scripts/overlay.py` | Pillow caption & watermark overlay generator |
| `scripts/check.py` | FFprobe/FFmpeg delivery check (1296×2304, 30000/1001 fps, −14 LUFS) |
| `cuda_renderer/` | Standalone Windows CUDA + OptiX fallback renderer (`zdf_render.exe`) and docs |
