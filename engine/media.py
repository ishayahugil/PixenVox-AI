"""FFmpeg work: sound mix, encoding, contact sheet and technical checks."""
import json
import re
import subprocess


def run(args, cwd=None):
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"{args[0]} failed:\n{r.stderr[-1200:]}")
    return r


def mix(shot, pack, voices, cfg, out):
    """Two passes, so the loudness target is met without pumping."""
    args, graph, names = [cfg["paths"]["ffmpeg"], "-y", "-hide_banner"], [], []
    n = 0
    for l in shot["lines"]:
        args += ["-i", voices[l["id"]]]
        ms = round(l["at"] * 1000)
        graph.append(f"[{n}:a]aresample=48000,highpass=f=60,dynaudnorm=f=250:g=5:p=0.7:m=4,adelay={ms}:all=1,aresample=async=1:first_pts=0,aformat=channel_layouts=stereo[a{n}]")
        names.append(f"[a{n}]")
        n += 1
    for s in shot.get("sounds", []):
        args += ["-f", "lavfi", "-i", pack["sounds"][s["sound"]]]
        ms = round(s["at"] * 1000)
        graph.append(f"[{n}:a]aresample=48000,volume={s['gain_db']}dB,adelay={ms}:all=1,aresample=async=1:first_pts=0,aformat=channel_layouts=stereo[a{n}]")
        names.append(f"[a{n}]")
        n += 1
    d = shot["duration"]
    base = ";".join(graph) + f";{''.join(names)}amix=inputs={n}:normalize=0,apad,atrim=0:{d},afade=t=out:st={d - 0.12}:d=0.12"
    target = f"loudnorm=I={cfg['mix']['loudness_lufs']}:TP={cfg['mix']['true_peak_db']}:LRA=11"
    log = run(args + ["-filter_complex", base + f",{target}:print_format=json[o]", "-map", "[o]", "-f", "null", "-"]).stderr
    m = json.loads(re.findall(r"\{[^{}]+\}", log)[-1])
    second = (f"{target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
    run(args + ["-filter_complex", base + f",{second},aresample=48000:async=1:first_pts=0,apad,atrim=0:{d}[o]", "-map", "[o]", "-c:a", "pcm_s16le", out])


def reel(paths, cfg, out, gap=0.6):
    """Join voice takes with short pauses, for a listening review."""
    args = [cfg["paths"]["ffmpeg"], "-y"]
    for p in paths:
        args += ["-i", p]
    graph = ";".join(f"[{i}:a]aresample=48000,dynaudnorm=f=250:g=5:p=0.7:m=4,apad=pad_dur={gap}[a{i}]" for i in range(len(paths)))
    run(args + ["-filter_complex", graph + ";" + "".join(f"[a{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=0:a=1[o]",
                "-map", "[o]", "-c:a", "aac", "-b:a", "192k", out])


def encode(frames_dir, audio, shot, prof, cfg, out):
    run([cfg["paths"]["ffmpeg"], "-y", "-framerate", shot["fps"], "-i", frames_dir / "%04d.png", "-i", audio,
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,ass=captions.ass", "-c:v", "libx264", "-preset", "slow", "-crf", prof["crf"],
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k",
         "-frames:v", shot["frames"], "-movflags", "+faststart", out], cwd=frames_dir)  # a relative captions path avoids Windows escaping


def sheet(video, shot, cfg, out, count=12):
    """Contact sheet of the finished video, so captions are reviewed too."""
    step = shot["frames"] / count
    expr = "+".join(f"eq(n\\,{int(i * step + step / 2)})" for i in range(count))
    run([cfg["paths"]["ffmpeg"], "-y", "-i", video, "-vf", f"select={expr},scale=300:-1,tile=6x2:padding=4",
         "-frames:v", "1", "-update", "1", out])


def qa(video, shot, prof, cfg):
    """Returns (passed, findings)."""
    info = json.loads(run([cfg["paths"]["ffprobe"], "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", video]).stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    log = run([cfg["paths"]["ffmpeg"], "-hide_banner", "-i", video, "-vf", "blackdetect=d=0.1:pix_th=0.03,freezedetect=n=-70dB:d=0.4",
               "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
    checks = {
        "resolution": v and (v["width"], v["height"]) == (prof["width"], prof["height"]),
        "fps": v and v["r_frame_rate"] == f"{shot['fps']}/1",
        "frame_count": v and int(v["nb_read_frames"]) == shot["frames"],
        "audio_stream": a is not None,
        "audio_matches_video": a is not None and abs(float(a["duration"]) - shot["duration"]) < 0.06,
        "no_black": "black_start" not in log,
        "no_freeze": "freeze_start" not in log,
        "loudness": abs(lufs - cfg["mix"]["loudness_lufs"]) <= 1.5,
        "true_peak": peak <= -1.0,
    }
    return all(checks.values()), {"checks": {k: bool(x) for k, x in checks.items()}, "lufs": lufs, "peak_dbfs": peak,
                                  "duration": shot["duration"], "codec": v and v["codec_name"]}
