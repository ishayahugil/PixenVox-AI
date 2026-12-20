"""python -m engine {check,voices,preview,approve,final,still} <project>"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

from . import captions, config, media, mouth, spec as specs, voice
from .config import ROOT

CODE = ["engine/anim.py", "engine/mouth.py", "engine/blender/kit.py", "engine/blender/render_shot.py"]


class Project:
    def __init__(self, name):
        self.dir = ROOT / "projects" / name
        if not (self.dir / "shot.json").exists():
            raise SystemExit(f"No such project: {name}")
        self.cfg = config.load()
        self.spec = specs.load_json(self.dir / "shot.json")
        self.pack = specs.load_pack(self.spec.get("pack", ""))
        specs.validate(self.spec, self.pack)
        self.path = self.dir / "manifest.json"
        self.manifest = specs.load_json(self.path) if self.path.exists() else {"id": name, "steps": {}}

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def step(self, name, fn):
        """Record a step. It is marked done only after fn returns."""
        t = time.time()
        self.manifest["steps"][name] = {"status": "running"}
        self.save()
        try:
            detail = fn()
        except BaseException as e:
            self.manifest["steps"][name] = {"status": "failed", "error": str(e)[-600:] or type(e).__name__}
            self.save()
            raise
        self.manifest["steps"][name] = {"status": "done", "seconds": round(time.time() - t, 1), **(detail or {})}
        self.save()
        print(f"{name}: done in {time.time() - t:.0f}s", detail or "")

    def voices(self):
        self.wavs, report = voice.make(self.spec, self.pack, self.cfg, self.dir / "voice")
        return {"takes": [p.name for p in self.wavs.values()], "report": report and {k: v for k, v in report.items() if k != "items"},
                "model": self.cfg["tts"]["model"]}

    def prepare(self):
        """Resolve times from real audio and fingerprint everything that affects the picture."""
        self.shot = specs.resolve(self.spec, {k: voice.duration(p) for k, p in self.wavs.items()})
        for l in self.shot["lines"]:
            l["env"] = [round(e, 3) for e in mouth.envelope(self.wavs[l["id"]], self.shot["fps"])]
            l["mouth"] = mouth.track(l["text"], l["env"])
        self.assets = {c["asset"]: self.pack["characters"][c["asset"]] for c in self.shot["characters"]}
        h = hashlib.sha256(json.dumps([{k: v for k, v in self.shot.items() if k != "sounds"}, self.assets, self.pack["actions"]], sort_keys=True).encode())
        for f in [ROOT / c for c in CODE] + sorted((ROOT / "packs" / self.spec["pack"]).glob("*.py")):
            h.update(f.read_bytes())
        self.look = h.hexdigest()[:12]
        s = hashlib.sha256(json.dumps([self.look, self.shot.get("sounds"), self.pack["sounds"], [p.name for p in self.wavs.values()], self.cfg["mix"], self.cfg["captions"]]).encode()
                           + (ROOT / "engine/media.py").read_bytes() + (ROOT / "engine/captions.py").read_bytes())
        self.fingerprint = s.hexdigest()[:12]

    def render(self, profile, only=None):
        prof = self.cfg["profiles"][profile]
        tag = hashlib.sha256(json.dumps([self.look, prof], sort_keys=True).encode()).hexdigest()[:8]
        self.frames = self.dir / "build" / f"{profile}-{tag}"
        self.frames.mkdir(parents=True, exist_ok=True)
        want = only or range(1, self.shot["frames"] + 1)
        missing = [f for f in want if not (self.frames / f"{f:04d}.png").exists()]
        if not missing:
            return {"rendered": 0, "frames": len(list(want))}
        job, report = self.frames / "job.json", self.frames / "report.json"
        report.unlink(missing_ok=True)
        job.write_text(json.dumps({"root": str(ROOT), "shot": self.shot, "assets": self.assets, "actions": self.pack["actions"],
                                   "profile": prof, "frames": missing, "frames_dir": str(self.frames), "report": str(report)}), encoding="utf-8")
        with open(self.frames / "blender.log", "w", encoding="utf-8") as log:
            code = subprocess.run([self.cfg["paths"]["blender"], "--background", "--factory-startup", "--python-exit-code", "3",
                                   "--python", str(ROOT / "engine/blender/render_shot.py"), "--", str(job)], stdout=log, stderr=subprocess.STDOUT).returncode
        left = [f for f in missing if not (self.frames / f"{f:04d}.png").exists()]
        if code or left or not report.exists():
            tail = (self.frames / "blender.log").read_text(encoding="utf-8", errors="replace")[-1500:]
            raise RuntimeError(f"Blender exit {code}, {len(left)} frames missing. Run again to resume.\n{tail}")
        return json.loads(report.read_text(encoding="utf-8"))

    def finish(self, profile):
        prof = self.cfg["profiles"][profile]
        out = self.dir / "exports"
        out.mkdir(exist_ok=True)
        self.video = out / f"{self.spec['id']}-{profile}-{self.fingerprint}.mp4"
        part = self.video.with_name("part_" + self.video.name)
        style = self.cfg["captions"]
        items = captions.cues(self.shot["lines"], self.shot["fps"], style["max_words"], style["max_chars"])
        (self.frames / "captions.ass").write_text(captions.ass(items, style), encoding="utf-8")
        self.video.with_suffix(".srt").write_text(captions.srt(items), encoding="utf-8")
        media.mix(self.shot, self.pack, self.wavs, self.cfg, self.frames / "mix.wav")
        media.encode(self.frames, self.frames / "mix.wav", self.shot, prof, self.cfg, part)
        media.sheet(part, self.shot, self.cfg, self.video.with_suffix(".jpg"))
        ok, found = media.qa(part, self.shot, prof, self.cfg)
        if not ok:
            raise RuntimeError("QA failed: " + json.dumps(found))
        os.replace(part, self.video)
        return {"video": str(self.video.relative_to(ROOT)), "fingerprint": self.fingerprint, "qa": found}


def voices_command(name, takes):
    """Cast a whole script: make takes, pick the closest match per line, and join them for listening."""
    folder = ROOT / "projects" / name
    path = folder / "script.json"
    script, cfg = specs.load_json(path), config.load()
    pack = specs.load_pack(script["pack"])
    ranked, made = voice.pick(script, pack, cfg, folder / "voice", takes)
    text = path.read_text(encoding="utf-8")
    for l in script["lines"]:
        best = ranked[l["id"]][0]
        print(f"{l['id']:8} seed {best['seed']}  score {best['score']:.2f}  {best['f0']:3} Hz  {best['sec']:.2f}s")
        head = f'"id": "{l["id"]}", "character": "{l["character"]}", "seed": '
        if head + str(l["seed"]) not in text:
            raise SystemExit(f"{path}: keep id, character and seed together in that order for {l['id']}")
        text = text.replace(head + str(l["seed"]), head + str(best["seed"]))
    path.write_text(text, encoding="utf-8")
    (folder / "exports").mkdir(exist_ok=True)
    out = folder / "exports" / f"{name}-voices-{hashlib.sha256(text.encode()).hexdigest()[:8]}.m4a"
    media.reel([ranked[l["id"]][0]["path"] for l in script["lines"]], cfg, out)
    total, advice = specs.length(script, {l["id"]: voice.duration(ranked[l["id"]][0]["path"]) for l in script["lines"]}, cfg["length"])
    print(f"Expected length: {total}s, {advice}")
    print(made and {k: v for k, v in made.items() if k != "items"}, out, sep="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m engine")
    ap.add_argument("command", choices=["check", "voices", "preview", "approve", "final", "still"])
    ap.add_argument("project")
    ap.add_argument("--at", type=float, nargs="*", default=[0.5], help="still: times in seconds")
    ap.add_argument("--profile", default="preview", help="still: render profile")
    ap.add_argument("--takes", type=int, default=6, help="voices: takes per line")
    a = ap.parse_args(argv)
    if a.command == "voices":
        voices_command(a.project, a.takes)
        return 0
    p = Project(a.project)
    if a.command == "check":
        print("Spec is valid.")
        return 0
    if a.command == "approve":
        done = p.manifest["steps"].get("preview", {})
        if done.get("status") != "done":
            raise SystemExit("There is no finished preview to approve.")
        p.manifest["approved"] = done["fingerprint"]
        p.save()
        print("Approved preview", done["fingerprint"])
        return 0
    p.step("voice", p.voices)
    p.prepare()
    if a.command == "still":
        frames = sorted({min(p.shot["frames"], max(1, round(t * p.shot["fps"]) + 1)) for t in a.at})
        print(p.render(a.profile, frames), *[p.frames / f"{f:04d}.png" for f in frames], sep="\n")
        return 0
    if a.command == "final" and p.manifest.get("approved") != p.fingerprint:
        raise SystemExit("The current shot has no approved preview. Run preview, review it, then approve.")
    p.step(f"render_{a.command}", lambda: p.render(a.command))
    p.step(a.command, lambda: p.finish(a.command))
    print(p.video)
    return 0


if __name__ == "__main__":
    sys.exit(main())
