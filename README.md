# PixenVox AI

Makes short 3D animated shots on this PC: a JSON file describes the shot, Qwen3-TTS speaks the lines,
Blender renders the picture and FFmpeg adds sound and captions. The pipeline itself needs no Python packages.

![Twelve frames from the first finished shot](docs/images/ancient-engine.jpg)

## Project status
| Stage | Goal | Status |
|---|---|---|
| 1 | One excellent 5-8 second shot | **Done**, 2026-12-20 |
| 2 | First complete video, 40-50 seconds | **In progress**: story approved, casting voices |
| 3 | A second video with the same characters, without changing the engine | Waiting |
| 4 | More sets, actions and automation | Waiting |

Details and acceptance criteria are in [docs/PLAN.md](docs/PLAN.md).

## What you need
Tested only on Windows 11 with an NVIDIA RTX 4070 Ti SUPER (16 GB). Other systems are untested.
- Python 3.11 or newer, [Blender 5.3](https://www.blender.org/download/) and [FFmpeg](https://ffmpeg.org/) on the PATH.
- Qwen3-TTS in its own environment. This downloads several GB:

```powershell
python -m venv C:\AI\qwen3-tts
C:\AI\qwen3-tts\Scripts\python -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
C:\AI\qwen3-tts\Scripts\python -m pip install qwen-tts==0.1.1
$env:HF_HOME = "C:\AI\hf"
C:\AI\qwen3-tts\Scripts\hf download Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign --revision 5ecdb67327fd37bb2e042aab12ff7391903235d3
```

If your paths differ, set them in `config/local.toml`.
Voices, frames and videos are not in this repository; the commands below create them.

## Make a shot
Run these from the project folder. `ancient-engine` is a folder inside `projects/`.

| Command | What it does |
|---|---|
| `python -m engine voices good-night` | Makes several takes per line of `script.json`, picks the closest match and joins them for listening |
| `python -m engine check ancient-engine` | Checks the shot file for mistakes |
| `python -m engine preview ancient-engine` | Small, fast version with voice, sound and captions |
| `python -m engine approve ancient-engine` | Approves the latest preview, after you have watched it |
| `python -m engine final ancient-engine` | Full 1080x1920 version. Refuses if the preview was not approved |
| `python -m engine still ancient-engine --at 1.5 6` | Single frames at the given seconds |
| `python -m unittest discover -s tests` | Runs the tests |

Finished videos, captions (`.srt`) and contact sheets go to `projects/<id>/exports/`.
If a render stops halfway, run the same command again: only missing frames are rendered.

## Change a shot
Edit `projects/<id>/shot.json`.
- **Words:** `lines`. New text, direction or `seed` creates a new voice take; old takes are kept.
- **Timing:** times can follow the voice, for example `"moss_1.end+0.4"`.
- **Acting:** `cues` start actions from `packs/blocks/actions.json`.
- **Camera:** `camera` keys set position, look-at point, focus point and lens.

Any change after approval needs a new preview and a new approval.

## Where things are
- `engine/`: the pipeline. It does not know about specific characters.
- `packs/blocks/`: block characters, the cave set, actions and generated sound effects.
- `config/default.toml`: paths, voice model, captions and quality. Put your own changes in `config/local.toml`.
- `C:\AI`: the voice model and its Python environment, outside this project.

## Credits
Characters, sets and sound effects are original work made for this project. Voices are synthetic, made with
[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) (Apache 2.0). Not affiliated with Roblox or any other game.

## License
The code is open source under the [MIT License](LICENSE).
The license does not cover the characters Moss and Pixel (names, designs and `packs/blocks/characters/`), the stories
and scripts in `projects/`, or the images in `docs/images/`. Those are copyright 2026 ishayahu, all rights reserved.
To make your own videos, add your own character files.
