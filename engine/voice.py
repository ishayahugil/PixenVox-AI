"""Voice adapters. Each returns 16-bit WAV files and never overwrites a finished take."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from .mouth import read_wav


def take_path(folder, line, voice, tts):
    key = json.dumps([line["text"], line["direction"], line["seed"], voice["design"], tts["adapter"], tts["model"],
                      tts["revision"], tts["language"]], ensure_ascii=False)
    return folder / f"{line['id']}-{hashlib.sha256(key.encode()).hexdigest()[:10]}.wav"


def qwen3(jobs, tts, folder):
    job, report = folder / "job.json", folder / "report.json"
    job.write_text(json.dumps({"model": tts["model"], "revision": tts["revision"], "language": tts["language"],
                               "report": str(report), "items": jobs}, ensure_ascii=False), encoding="utf-8")
    report.unlink(missing_ok=True)
    env = dict(os.environ, HF_HOME=tts["hf_home"], HF_HUB_OFFLINE="1", PYTHONUTF8="1")
    r = subprocess.run([tts["python"], str(Path(__file__).with_name("tts_qwen3_worker.py")), str(job)],
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or not report.exists():
        raise RuntimeError("TTS failed:\n" + r.stderr[-1500:])
    return json.loads(report.read_text(encoding="utf-8"))


ADAPTERS = {"qwen3": qwen3}


def duration(path):
    rate, data = read_wav(path)
    return len(data) / rate


def make(spec, pack, cfg, folder):
    """Create any missing takes. Returns ({line id: path}, report or None)."""
    folder.mkdir(parents=True, exist_ok=True)
    assets = {c["id"]: pack["characters"][c["asset"]] for c in spec["characters"]}
    paths, jobs = {}, []
    for l in spec["lines"]:
        voice = assets[l["character"]]["voice"]
        p = paths[l["id"]] = take_path(folder, l, voice, cfg["tts"])
        if not p.exists():
            jobs.append({"text": l["text"], "instruct": voice["design"] + " " + l["direction"], "seed": l["seed"],
                         "out": str(p) + ".part", "final": str(p)})
    report = None
    if jobs:
        report = ADAPTERS[cfg["tts"]["adapter"]](jobs, cfg["tts"], folder)
        for j in jobs:
            if duration(j["out"]) < 0.3:
                raise RuntimeError(f"TTS returned almost no audio for: {j['text']}")
            os.replace(j["out"], j["final"])
    return paths, report
