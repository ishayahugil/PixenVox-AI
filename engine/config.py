import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _merge(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load():
    cfg = tomllib.loads((ROOT / "config/default.toml").read_text(encoding="utf-8"))
    local = ROOT / "config/local.toml"
    if local.exists():
        _merge(cfg, tomllib.loads(local.read_text(encoding="utf-8")))
    return cfg
