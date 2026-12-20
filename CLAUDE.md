# PixenVox AI

Local-first studio for short 3D animated stories (YouTube Shorts, TikTok), rendered in Blender.
First content pack: Roblox-style block characters. The engine must not depend on that pack.
Talk to the user in Hebrew. Code, docs, specs and video content are in English.

**Current state and plan: read `docs/PLAN.md` before starting a stage.**

## Architecture
- Python owns state, scene building, rendering, retries, validation and media processing.
- Claude owns only ideas, scripts, shot choices and creative review.
- Automate everything that can be a rule. Claude writes a short script with tags; the engine turns it into
  voices, timing, cameras, acting, captions, sound, render and QA. If the same manual step happens twice,
  move it into the engine.
- Videos are described by validated JSON specs. Never write one-off Blender scripts per video.
- `projects/<id>/` holds each video; its manifest is the source of truth, never chat history.
- Blender runs headless (`blender --background --factory-startup --python ...`). No Blender MCP in production.
- TTS sits behind a replaceable adapter. Paths, models and settings live in `config/`, never in code.
- AI engines, models and caches live in `C:\AI`, outside this repo, each with its own Python environment.

## Rules
- Animation quality is the main risk. Never accept static, mannequin-like shots.
- Prefer simple solutions. Add folders, asset types, agents or skills only when something needs them.
- A failed step is never marked complete. Retries are safe. Never silently overwrite finished assets.
- One heavy GPU job at a time.
- Never claim something works without running it, and never present a mock as real.
- Record source and license for every asset. Do not copy code or assets that have no license.
- Review visuals with one contact sheet, not many single frames. Keep long logs out of context.
- Finish a stage's acceptance criteria before starting the next.

## Ask the user first
Installing system software, downloading models or assets, spending money or using paid APIs, changes
outside this repo, deleting or overwriting important files, uploading assets, publishing, and changing
permissions or security settings. Never publish automatically. Clone only authorized voices.

## Video defaults (configurable)
40-50 s per part, 1080x1920, 30 fps, English narration and dialogue, EEVEE with ray tracing.
