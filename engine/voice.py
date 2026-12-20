"""Voice adapters. Takes are 16-bit WAV files, and a finished take is never overwritten."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from .mouth import read_wav


def take_path(folder, line, voice, tts):
    parts = [line["text"], line["direction"], line["seed"], voice["design"], tts["adapter"], tts["model"],
             tts["revision"], tts["language"]]
    if voice.get("effect"):
        parts.append(voice["effect"])
    key = json.dumps(parts, ensure_ascii=False)
    return folder / f"{line['id']}-{hashlib.sha256(key.encode()).hexdigest()[:10]}.wav"


def _in_tts_env(script, job_path, report, tts):
    report.unlink(missing_ok=True)
    env = dict(os.environ, HF_HOME=tts["hf_home"], HF_HUB_OFFLINE="1", PYTHONUTF8="1")
    r = subprocess.run([tts["python"], str(Path(__file__).with_name(script)), str(job_path)],
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or not report.exists():
        raise RuntimeError(f"{script} failed:\n" + r.stderr[-1500:])
    return json.loads(report.read_text(encoding="utf-8"))


def qwen3(jobs, tts, folder):
    job, report = folder / "job.json", folder / "report.json"
    job.write_text(json.dumps({"model": tts["model"], "revision": tts["revision"], "language": tts["language"],
                               "report": str(report), "items": jobs}, ensure_ascii=False), encoding="utf-8")
    return _in_tts_env("tts_qwen3_worker.py", job, report, tts)


ADAPTERS = {"qwen3": qwen3}


def duration(path):
    rate, data = read_wav(path)
    return len(data) / rate


def voices_of(spec, pack):
    """Speaker id -> voice. The set may speak too."""
    out = {c["id"]: pack["characters"][c["asset"]]["voice"] for c in spec.get("characters", [])}
    for name, asset in pack["characters"].items():
        out.setdefault(name, asset["voice"])
    if pack["sets"][spec["set"]].get("voice"):
        out["set"] = pack["sets"][spec["set"]]["voice"]
    return out


def make_takes(lines, voices, cfg, folder):
    """Create any missing takes. Returns (paths in the order of lines, report or None)."""
    folder.mkdir(parents=True, exist_ok=True)
    paths, jobs, todo = [], [], []
    for l in lines:
        v = voices[l["character"]]
        p = take_path(folder, l, v, cfg["tts"])
        paths.append(p)
        if not p.exists():
            jobs.append({"text": l["text"], "instruct": v["design"] + " " + l["direction"], "seed": l["seed"], "out": str(p) + ".part"})
            todo.append((p, v.get("effect")))
    if not jobs:
        return paths, None
    report = ADAPTERS[cfg["tts"]["adapter"]](jobs, cfg["tts"], folder)
    for j, (p, effect) in zip(jobs, todo):
        if duration(j["out"]) < 0.3:
            raise RuntimeError(f"TTS returned almost no audio for: {j['text']}")
        done = j["out"]
        if effect:
            done = str(p) + ".fx"
            r = subprocess.run([cfg["paths"]["ffmpeg"], "-y", "-v", "error", "-i", j["out"], "-af", effect, "-ac", "1",
                                "-c:a", "pcm_s16le", "-f", "wav", done], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError("Voice effect failed: " + r.stderr[-500:])
            os.unlink(j["out"])
        os.replace(done, p)
    return paths, report


def make(spec, pack, cfg, folder):
    paths, report = make_takes(spec["lines"], voices_of(spec, pack), cfg, folder)
    return {l["id"]: p for l, p in zip(spec["lines"], paths)}, report


def pick(script, pack, cfg, folder, takes):
    """Make several takes per line and choose the ones that sound most like the same person."""
    lines = []
    for l in script["lines"]:
        seeds = [l["seed"]] if l.get("approved") else range(21, 21 + takes)
        lines += [dict(l, seed=s) for s in seeds]
    paths, made = make_takes(lines, voices_of(script, pack), cfg, folder)
    job, report = folder / "pick_job.json", folder / "pick_report.json"
    job.write_text(json.dumps({"report": str(report), "takes": [
        {"line": l["id"], "speaker": l["character"], "seed": l["seed"], "approved": bool(l.get("approved")), "path": str(p),
         "letters": sum(c.isalpha() for c in l["text"])} for l, p in zip(lines, paths)]}), encoding="utf-8")
    return _in_tts_env("tts_pick.py", job, report, cfg["tts"]), made
