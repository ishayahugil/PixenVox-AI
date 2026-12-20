# Plan

Updated 2026-12-20. The project moved from AI-generated images and video to 3D animation in Blender.
**Stage 1 was completed and approved by the user on 2026-12-20. Stage 2 is in progress:
the story `projects/good-night/script.json` is approved, and the voices are waiting for the user's approval.**

## Environment (observed 2026-12-20)
| Item | State |
|---|---|
| OS / shell | Windows 11 Pro, native (not WSL), Windows PowerShell 5.1 |
| GPU | RTX 4070 Ti SUPER, 16 GB, driver 617.14; about 3 GB in use at idle |
| CPU / RAM / disk | i7-14700KF / 32 GB / one SSD with 458 GB free |
| Installed | Blender 5.3.1, Git, FFmpeg 9.1, Python 3.12.2, Node 26.15.1, winget |
| Installed in Stage 1 | Qwen3-TTS 1.7B VoiceDesign in `C:\AI` (16 GB with its Python environment and install cache) |
| Not found | uv, ComfyUI, any image or video generation models |

- Blender: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` (not on PATH; set it in config).
- Git and FFmpeg are on PATH, but shells opened before they were installed may not see them.
- The Windows user profile path contains Hebrew and the ANSI code page is 1255. Keep engines, models
  and caches in ASCII paths (for example `HF_HOME=C:\AI\hf`) and pass `encoding="utf-8"` in Python.

## Render benchmark (measured)
Two block characters plus 60 background blocks, 1080x1920, Blender 5.3.1 headless. Average per frame
after the first, including PNG writing:

| Engine | Seconds/frame | 35 s at 30 fps |
|---|---|---|
| EEVEE, 64 samples | 0.33 | about 6 min |
| EEVEE, 64 samples + ray tracing | 0.37 | about 6.5 min |
| Cycles, OptiX, 128 samples + denoise | 1.16 | about 20 min |

Peak GPU memory for the whole PC was 6.5 GB. The scene was very simple, so real scenes will be
slower. EEVEE and Cycles looked similar. Blender warned that `use_nodes` on materials and worlds is
expected to be removed in 6.0.

## Decisions
1. Blender 5.3 headless is the renderer, and EEVEE with ray tracing is the default. Pin the version.
2. Voice comes first, because real audio length sets shot timing:
   `idea > script > voice + timing > shot spec > scene build > preview > review > final render > edit > qa`
3. Characters are original block-style designs, not copies of Roblox characters.
4. Mouth animation swaps a small set of mouth shapes driven by the audio. No heavy lip-sync model.
5. Two render profiles: `preview` and `final`. Render to PNG frames, so a crash resumes at the
   missing frames.
6. Small asset registry with four types: characters, sets, animations, voices. Each entry has a
   stable ID, path, version, rig, source and license. Add types only when a video needs them.
7. One subagent: an independent quality reviewer. No `AGENTS.md`.
8. Add a skill only after its workflow has worked by hand. Avoid the names `/review` and `/status`.
9. Deferred: Unreal, ComfyUI, AI video enhancement, dashboard, analytics, batch production.

## Length and parts
- Each part is 40-50 seconds. `voices` measures the real audio and says if a script is too long or too short.
- Every part must work alone: a hook in the first 2 seconds, one small problem, and a payoff.
- A longer story becomes Part 2, 3 and so on. Each part ends with a new question, not in the middle of a scene.
- Do not stretch one idea over parts. Plan at most 3 parts, and write the next one after the previous is done.
- Parts share characters, sets and voices. `series` and `part` in `script.json` link them.

## Who does what
| Claude (decisions) | Engine (automatic) | User (approval) |
|---|---|---|
| Idea, script, mood and framing tags | Voices and take selection, length check | Script |
| New character, set or action when needed | Cameras, acting, cuts, mouths, captions, sound | Voices and preview |
| Review of one contact sheet | Render, resume, mix, QA, export | Final and publishing |

## Voice
First choice: `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`, Apache 2.0, 4.2 GB plus Python libraries.
- Installed and verified. Measured: 4.4 GB peak GPU memory, 4 s load, 13-17 s for a 4-5 s line, without
  FlashAttention.
- The `-Base` model (4.2 GB) may be needed to keep a designed voice identical across videos.
- The README recommends FlashAttention 2, which may be hard to install on Windows. Test without it.

## Stages
### 1. One excellent shot (done, approved by the user 2026-12-20)
A 5-8 second shot: two characters, real voice, mouth movement, and an intentional camera move.
- Minimal structure: `.gitignore`, `README.md`, `pyproject.toml`, `config/`, `engine/`, `packs/`, `projects/`, `tests/`
- One shared block rig with expressions, one set, and the few actions this shot needs
- A validated JSON shot spec that drives the scene build, preview, contact sheet and final render
- TTS adapter

Accept when the same command rebuilds the shot from its spec, tests pass, FFprobe confirms the
export, and **the user approves how the shot looks, moves and sounds**. If it is not good enough,
improve it here; do not move on.

Result: `projects/ancient-engine`, 7.97 s, characters Moss and Pixel.
- The preview was approved by the user, who then asked for burned-in English captions (moved up from Stage 2).
- Final: 1080x1920, 30 fps, H.264/AAC, 1.55 s per frame, 6 min 13 s in total. Preview: about 55 s.
- All technical checks pass: -14.5 LUFS, -1.5 dBFS peak. Both voices measured at their planned start times.
- 11 of 11 tests pass. The same command rebuilds the shot from `shot.json`.

Known limits:
- Mouth shapes and caption word times are estimated from loudness and text, not from phoneme alignment.
- Claude cannot hear audio or watch motion, so the user must judge voices, lip sync and pacing.
- Approval covers the exact shot, captions and sound. Any change needs a new preview and approval.
- Old previews and frames are kept, with no cleanup command.
- Git tracks code and specs only. Videos, voice takes and frames are ignored and need a separate backup.

### 2. First complete video (next)
Order of work:
1. Story with Moss and Pixel, 40-50 seconds. **The user approves the script.**
2. Voices for every line, then real timing.
3. Build the director: the engine picks cameras, acting and cuts from tags in the script, for example
   `"mood": "smug"` and `"frame": "close"`. It supports several shots per video, and any automatic choice
   can be overridden in the script.
4. New actions, and a second set if the story needs one.
5. Preview of the whole video. **The user approves it.**
6. Final render, technical QA, then stop before Stage 3.

Scope:
- 40-50 seconds, several shots, more sound effects, licensed or original music, audio mix
  (captions and generated sound effects already work)
- Grow to about 15 polished actions: idle, walk, run, talk, point, surprise, laugh, fall and similar
- Per-shot status, caching and reruns that leave other shots untouched
- Technical QA: resolution, frame count, black frames, streams, sync, loudness, clipping, captions

Accept when QA passes and the user would be willing to publish it.

### 3. Prove reuse
A second video with the same characters and voices and a new story. Accept when it needs only new
specs and assets, with no changes to core engine code.

### 4. Expand
More sets, actions, content packs and automation, guided by what slowed down the first two videos.

## Reference repositories
README, file list and license metadata were checked. The code was not audited or run.
- `foukae3-spec/roblox-animation-workflow`: closest idea, but **no license, so copy nothing**. Uses
  Gemini and ElevenLabs or Edge TTS.
- `proyecto26/blender-ai-plugin`: MIT, active, large, aimed at game assets. Possible source of
  individual rig checks after review.
- `ra100/blender-claude-plugin`: MIT, mostly reference docs for Blender 5.0-5.1. Not needed now.

## Rights and monetization
- A 2022 Roblox staff post says videos with R6/R15 avatars are allowed and may earn YouTube ad revenue:
  https://devforum.roblox.com/t/update-to-roblox-licensing-program-brand-guidelines/1843674
- The same post restricts other commercial use, such as merchandise, and logo use. Channels with
  "Roblox" or "Blox" in the name should state that they are not affiliated.
- YouTube denies monetization to mass-produced or templated content and can apply that to the whole
  channel: https://support.google.com/youtube/answer/1311392. Every video needs an original story.
- **Before the first upload, still to check:** current Roblox guidelines
  (https://en.help.roblox.com/hc/articles/115001708126, must be opened in a browser), YouTube
  "Made for Kids" rules, and AI disclosure rules.

## Open questions for the user
- Story for the first complete video. The main characters are Moss and Pixel.
