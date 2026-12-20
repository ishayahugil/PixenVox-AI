"""Runs inside the Qwen3-TTS environment. Usage: python tts_qwen3_worker.py job.json"""
import json
import sys
import time

import soundfile as sf
import torch
from huggingface_hub import snapshot_download
from qwen_tts import Qwen3TTSModel

job = json.load(open(sys.argv[1], encoding="utf-8"))
t0 = time.time()
# a local path pins the revision for every file, including the speech tokenizer
path = snapshot_download(job["model"], revision=job["revision"], local_files_only=True)
model = Qwen3TTSModel.from_pretrained(path, device_map="cuda:0",
                                      dtype=torch.bfloat16, attn_implementation="sdpa")
report = {"load_s": round(time.time() - t0, 1), "items": []}
for item in job["items"]:
    torch.manual_seed(item["seed"])
    t = time.time()
    wavs, rate = model.generate_voice_design(text=item["text"], language=job["language"], instruct=item["instruct"],
                                             max_new_tokens=400)
    sf.write(item["out"], wavs[0], rate, subtype="PCM_16", format="WAV")
    report["items"].append({"out": item["out"], "audio_s": round(len(wavs[0]) / rate, 2), "took_s": round(time.time() - t, 1)})
report["peak_vram_gb"] = round(torch.cuda.max_memory_reserved() / 1e9, 2)
json.dump(report, open(job["report"], "w", encoding="utf-8"), indent=1)
