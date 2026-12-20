"""Load and validate a shot spec, then turn its relative times into seconds."""
import json
import re

from .config import ROOT

TIME = re.compile(r"^\s*(?:(start|[a-z0-9_]+\.(?:start|end)))?\s*([+-]?\s*\d+(?:\.\d+)?)?\s*$")


class SpecError(ValueError):
    pass


def _need(obj, where, **fields):
    if not isinstance(obj, dict):
        raise SpecError(f"{where}: expected an object")
    for name, kind in fields.items():
        if name not in obj:
            raise SpecError(f"{where}: missing '{name}'")
        if not isinstance(obj[name], kind) or isinstance(obj[name], bool):
            raise SpecError(f"{where}.{name}: wrong type")


def _vec(v, where):
    if not (isinstance(v, list) and len(v) == 3 and all(isinstance(n, (int, float)) for n in v)):
        raise SpecError(f"{where}: expected [x, y, z]")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_pack(name):
    base = ROOT / "packs" / name
    if not re.fullmatch(r"[a-z0-9_-]+", name) or not (base / "pack.json").exists():
        raise SpecError(f"unknown pack '{name}'")
    pack = load_json(base / "pack.json")
    pack["actions"] = load_json(base / "actions.json")
    pack["characters"] = {p.stem: load_json(p) for p in sorted((base / "characters").glob("*.json"))}
    return pack


def validate(spec, pack):
    _need(spec, "spec", id=str, pack=str, set=str, fps=int, tail=(int, float), seed=int,
          characters=list, lines=list, cues=list, camera=list)
    if spec["set"] not in pack["sets"]:
        raise SpecError(f"unknown set '{spec['set']}'")
    names = set()
    for i, c in enumerate(spec["characters"]):
        _need(c, f"characters[{i}]", id=str, asset=str, position=list)
        _vec(c["position"], f"characters[{i}].position")
        if c["asset"] not in pack["characters"]:
            raise SpecError(f"unknown character asset '{c['asset']}'")
        if c["id"] in names or c["id"] == "set":
            raise SpecError(f"duplicate or reserved character id '{c['id']}'")
        names.add(c["id"])
    known = set()
    for i, l in enumerate(spec["lines"]):
        _need(l, f"lines[{i}]", id=str, character=str, text=str, direction=str, at=(str, int, float), seed=int)
        if l["character"] not in names:
            raise SpecError(f"lines[{i}]: unknown character '{l['character']}'")
        _check_time(l["at"], known, f"lines[{i}].at")
        if l["id"] in known:
            raise SpecError(f"duplicate line id '{l['id']}'")
        known.add(l["id"])
    for i, c in enumerate(spec["cues"]):
        _need(c, f"cues[{i}]", actor=str, action=str, at=(str, int, float))
        if c["actor"] not in names | {"set"}:
            raise SpecError(f"cues[{i}]: unknown actor '{c['actor']}'")
        if c["action"] not in pack["actions"]:
            raise SpecError(f"cues[{i}]: unknown action '{c['action']}'")
        _check_time(c["at"], known, f"cues[{i}].at")
    if len(spec["camera"]) < 2:
        raise SpecError("camera: at least two keys are needed")
    for i, k in enumerate(spec["camera"]):
        _need(k, f"camera[{i}]", at=(str, int, float), position=list, look=list, focus=list, lens=(int, float))
        for f in ("position", "look", "focus"):
            _vec(k[f], f"camera[{i}].{f}")
        _check_time(k["at"], known, f"camera[{i}].at")
    for i, s in enumerate(spec.get("sounds", [])):
        _need(s, f"sounds[{i}]", sound=str, at=(str, int, float), gain_db=(int, float))
        if s["sound"] not in pack["sounds"]:
            raise SpecError(f"sounds[{i}]: unknown sound '{s['sound']}'")
        _check_time(s["at"], known, f"sounds[{i}].at")


def _check_time(expr, known, where):
    if isinstance(expr, (int, float)):
        return
    m = TIME.match(expr)
    if not m or not expr.strip():
        raise SpecError(f"{where}: bad time '{expr}'")
    if m[1] and m[1] != "start" and m[1].split(".")[0] not in known:
        raise SpecError(f"{where}: unknown line in '{expr}'")


def length(script, durations, target):
    """Expected video length: speech plus each line's hold, the silent acting time after it."""
    total = target["lead_s"] + sum(durations[l["id"]] + l.get("hold", 0.5) for l in script["lines"])
    if total > target["max_s"]:
        advice = f"too long by {total - target['max_s']:.1f}s: shorten it, or split it into {-int(-total // target['max_s'])} parts"
    elif total < target["min_s"]:
        advice = f"too short by {target['min_s'] - total:.1f}s: add a beat or longer holds"
    else:
        advice = "within target"
    return round(total, 1), advice


def resolve(spec, durations):
    """durations: line id -> seconds. Returns a copy of the spec with numeric times."""
    out = json.loads(json.dumps(spec))
    marks = {"start": 0.0}

    def t(expr):
        if isinstance(expr, (int, float)):
            return float(expr)
        m = TIME.match(expr)
        return max(0.0, marks[m[1] or "start"] + float((m[2] or "0").replace(" ", "")))

    for l in out["lines"]:
        l["at"] = t(l["at"])
        l["duration"] = durations[l["id"]]
        marks[l["id"] + ".start"], marks[l["id"] + ".end"] = l["at"], l["at"] + l["duration"]
    for group in ("cues", "camera", "sounds"):
        for item in out.get(group, []):
            item["at"] = t(item["at"])
    times = [k["at"] for k in out["camera"]]
    if any(b <= a for a, b in zip(times, times[1:])):
        raise SpecError(f"camera keys must move forward in time, got {times}")
    end = max([l["at"] + l["duration"] for l in out["lines"]] or [0]) + spec["tail"]
    out["frames"] = round(end * spec["fps"])
    out["duration"] = out["frames"] / spec["fps"]
    return out
