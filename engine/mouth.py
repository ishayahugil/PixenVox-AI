"""Mouth shapes from audio: loudness decides when the mouth moves, the text decides its shape.

This is an approximation, not phoneme alignment."""
import array
import math
import re
import wave

SHAPES = ("closed", "small", "wide", "open", "round", "bite")
RULES = [("th", "small"), ("sh", "round"), ("ch", "round"), ("oo", "round"), ("ou", "open"), ("ow", "open"),
         ("ee", "wide"), ("ea", "wide"), ("ai", "wide"), ("wh", "round"), ("ng", "small"),
         ("a", "open"), ("e", "wide"), ("i", "wide"), ("o", "round"), ("u", "round"), ("y", "wide"),
         ("w", "round"), ("m", "closed"), ("b", "closed"), ("p", "closed"), ("f", "bite"), ("v", "bite")]
WEIGHT = {"open": 1.5, "wide": 1.2, "round": 1.3, "closed": 0.8, "small": 0.7, "bite": 0.9}


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("expected 16-bit WAV")
        rate, ch = w.getframerate(), w.getnchannels()
        data = array.array("h", w.readframes(w.getnframes()))
    return rate, data[::ch]


def envelope(path, fps):
    rate, data = read_wav(path)
    hop = rate / fps
    rms = []
    for i in range(math.ceil(len(data) / hop)):
        part = data[int(i * hop):int((i + 1) * hop)]
        rms.append(math.sqrt(sum(x * x for x in part) / max(1, len(part))))
    peak = max(rms or [0]) or 1.0
    return [r / peak for r in rms]


def visemes(text):
    out = []
    for word in re.findall(r"[a-z']+", text.lower()):
        word = re.sub(r"(?<=[a-z]{2})e$", "", word.replace("'", ""))  # silent e
        i = 0
        while i < len(word):
            for pat, shape in RULES:
                if word.startswith(pat, i):
                    out.append(shape)
                    i += len(pat)
                    break
            else:
                out.append("small")
                i += 1
    return out


def _runs(flags):
    runs, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            runs.append((start, i))
            start = None
    return runs


def spoken_phrases(text, env, threshold=0.07):
    """Match each phrase to its voiced frames, using the longest pauses as phrase breaks."""
    voiced = [e > threshold for e in env]
    runs = _runs(voiced)
    if not runs:
        return []
    phrases = [p for p in re.split(r"[.,?!;:]+", text) if re.search("[a-zA-Z]", p)]
    gaps = sorted(((b[0] - a[1], i) for i, (a, b) in enumerate(zip(runs, runs[1:]))), reverse=True)
    cuts = sorted(i + 1 for _, i in gaps[:len(phrases) - 1])
    if len(cuts) < len(phrases) - 1:
        phrases, cuts = [text], []
    groups = [runs[a:b] for a, b in zip([0] + cuts, cuts + [len(runs)])]
    return [(p, [f for a, b in g for f in range(a, b)]) for p, g in zip(phrases, groups)]


def track(text, env):
    """One shape per video frame."""
    out = ["closed"] * len(env)
    for phrase, frames in spoken_phrases(text, env):
        shapes = visemes(phrase)
        total, pos, idx, edge = sum(WEIGHT[s] for s in shapes), 0.0, 0, WEIGHT[shapes[0]]
        for n, f in enumerate(frames):
            pos = (n + 0.5) / len(frames) * total
            while pos > edge and idx < len(shapes) - 1:
                idx += 1
                edge += WEIGHT[shapes[idx]]
            s = shapes[idx]
            if s in ("open", "round", "wide") and env[f] < 0.2:
                s = "small"
            out[f] = s
    # a vowel seen for a single frame flickers: hold each shape at least two frames
    for i in range(1, len(out) - 1):
        if out[i] != out[i - 1] and out[i + 1] != out[i] and out[i] != "closed":
            out[i + 1] = out[i]
    return out
