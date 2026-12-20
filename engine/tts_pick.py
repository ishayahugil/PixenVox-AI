"""Runs inside the TTS environment. Scores takes by how close they sound to the speaker's approved take.

This is a rough spectral and pitch comparison, not a speaker recognition model. A person makes the final call."""
import json
import sys

import librosa
import numpy as np

job = json.load(open(sys.argv[1], encoding="utf-8"))
takes = job["takes"]
for t in takes:
    y, sr = librosa.load(t["path"], sr=16000)
    y, _ = librosa.effects.trim(y, top_db=35)
    rms = librosa.feature.rms(y=y, hop_length=256)[0]
    loud = rms > rms.max() * 0.12
    m = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=16, n_mels=40, hop_length=256)[1:, :len(loud)][:, loud]
    f0, voiced, _ = librosa.pyin(y, fmin=45, fmax=420, sr=sr)
    t["f0"] = float(np.nanmedian(f0)) if np.any(voiced) else 0.0
    t["sec"] = len(y) / sr
    quiet = np.diff(np.flatnonzero(np.r_[True, loud, True])).max() * 256 / sr
    t["gap"] = float(quiet)
    t["v"] = m.mean(axis=1)
result = {}
for who in {t["speaker"] for t in takes}:
    mine = [t for t in takes if t["speaker"] == who]
    X = np.array([t["v"] for t in mine])
    scale = X.std(axis=0) + 1e-6
    ref = [t for t in mine if t["approved"]]
    center = np.mean([t["v"] for t in ref], axis=0) if ref else np.median(X, axis=0)
    pitch = np.median([t["f0"] for t in (ref or mine)])
    for t in mine:
        timbre = float(np.sqrt(np.mean(((t["v"] - center) / scale) ** 2)))
        octave = abs(np.log2(max(t["f0"], 1) / pitch))
        pace = t["letters"] / t["sec"]
        t["score"] = timbre + 2.5 * octave + 0.6 * max(0, t["gap"] - 0.7) + 0.15 * max(0, 5 - pace) + 0.15 * max(0, pace - 17)
        t["parts"] = {"timbre": round(timbre, 2), "f0": round(t["f0"]), "sec": round(t["sec"], 2), "gap": round(t["gap"], 2)}
    for line in {t["line"] for t in mine}:
        best = sorted((t for t in mine if t["line"] == line), key=lambda t: t["score"])
        result[line] = [{"seed": t["seed"], "score": round(t["score"], 2), "path": t["path"], **t["parts"]} for t in best]
json.dump(result, open(job["report"], "w", encoding="utf-8"), indent=1)
