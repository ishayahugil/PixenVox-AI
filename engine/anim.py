"""Animation maths. No Blender imports, so it can be tested with plain Python."""
import math


def ease(kind, x):
    x = min(1.0, max(0.0, x))
    if kind == "linear":
        return x
    if kind == "out":
        return 1 - (1 - x) ** 3
    if kind == "in":
        return x ** 3
    if kind == "back":  # overshoots, then settles
        c = 1.9
        return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
    if kind == "smooth":
        return x * x * x * (x * (6 * x - 15) + 10)
    raise ValueError(f"unknown ease '{kind}'")


class Track:
    """One channel. Each move starts from wherever the channel is at that moment."""

    def __init__(self, rest=0.0):
        self.rest, self.moves = rest, []

    def add(self, at, dur, target, kind):
        self.moves.append((at, max(dur, 1e-6), target, kind))

    def build(self):
        self.moves.sort(key=lambda m: m[0])
        self.segs, prev = [], []
        for at, dur, target, kind in self.moves:
            self.segs.append((at, dur, self._at(at, prev), target, kind))
            prev = self.segs
        return self

    def _at(self, t, segs):
        active = None
        for s in segs:
            if s[0] <= t:
                active = s
        if active is None:
            return self.rest
        at, dur, a, b, kind = active
        if isinstance(b, str):
            return b
        return a + (b - a) * ease(kind, (t - at) / dur)

    def value(self, t):
        return self._at(t, self.segs)


def tracks_for(actor, cues, actions, rest, delays):
    """Build channel tracks. delays: channel prefix -> seconds, for overlapping action."""
    out = {name: Track(v) for name, v in rest.items()}
    for cue in cues:
        if cue["actor"] != actor:
            continue
        for step in actions[cue["action"]]:
            for ch, target in step["set"].items():
                if ch not in out:
                    raise KeyError(f"action '{cue['action']}' uses unknown channel '{ch}'")
                lag = delays.get(ch.split(".")[0], 0.0)
                out[ch].add(cue["at"] + step.get("t", 0) + lag, step.get("dur", 0.3), target,
                            step.get("ease", "smooth"))
    return {k: v.build() for k, v in out.items()}


def curve(times, values, t):
    """Monotone cubic: flows through keys, never overshoots, and holds when values repeat."""
    if t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    n = len(times)
    h = [times[i + 1] - times[i] for i in range(n - 1)]
    d = [(values[i + 1] - values[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    i = max(j for j in range(n - 1) if times[j] <= t)
    s = (t - times[i]) / h[i]
    return ((2 * s**3 - 3 * s**2 + 1) * values[i] + (s**3 - 2 * s**2 + s) * h[i] * m[i]
            + (-2 * s**3 + 3 * s**2) * values[i + 1] + (s**3 - s**2) * h[i] * m[i + 1])


def noise(t, seed):
    """Smooth, repeatable wobble in about -1..1."""
    return (math.sin(t * 1.7 + seed * 1.3) + math.sin(t * 2.9 + seed * 2.1) * 0.6
            + math.sin(t * 4.7 + seed * 4.7) * 0.3) / 1.9


class Spring:
    def __init__(self, stiffness=70.0, damping=7.0):
        self.k, self.c, self.x, self.v = stiffness, damping, 0.0, 0.0

    def step(self, force, dt, sub=4):
        for _ in range(sub):
            self.v += (force - self.k * self.x - self.c * self.v) * dt / sub
            self.x += self.v * dt / sub
        return self.x


def blinks(duration, rng):
    out, t = [], rng.uniform(0.9, 1.6)
    while t < duration:
        out.append(t)
        t += rng.uniform(1.8, 3.2)
    return out


def blink_amount(t, times):
    for b in times:
        x = t - b
        if 0 <= x < 0.07:
            return x / 0.07
        if 0.07 <= x < 0.2:
            return 1 - (x - 0.07) / 0.13
    return 0.0
