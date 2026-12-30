"""台本の各行を刻野の声で読み上げる。

使い方: python tts.py <エピソードのフォルダー> [--model モデルの場所] [--only 0_1,2_0]
変更のない行は作り直さない。読みが崩れた行は --only で作り直せる（--seed で乱数を変える）。
"""
import argparse, hashlib, json, pathlib, re

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

ROOT = pathlib.Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser()
a.add_argument("episode", type=pathlib.Path)
a.add_argument("--model")
a.add_argument("--only", default="")
a.add_argument("--seed", type=int, default=7)
a = a.parse_args()

cfg = json.loads((ROOT / "config.json").read_text("utf-8"))["voice"]
ep = json.loads((a.episode / "episode.json").read_text("utf-8"))
out = a.episode / "build" / "voice"
out.mkdir(parents=True, exist_ok=True)
only = set(filter(None, a.only.split(",")))
ref = ROOT / cfg["reference"]
ref_id = hashlib.sha256(ref.read_bytes()).hexdigest()

jobs = []
for si, scene in enumerate(ep["scenes"]):
    for li, line in enumerate(scene["lines"]):
        name = f"{si}_{li}"
        text = line.get("read") or re.sub(r"\*\*", "", line["text"])
        key = hashlib.sha256((ref_id + text).encode()).hexdigest()
        stamp = out / f"{name}.key"
        fresh = (out / f"{name}.wav").exists() and stamp.exists() and stamp.read_text() == key
        if name in only or (not only and not fresh):
            jobs.append((name, text, key))
if not jobs:
    raise SystemExit("読み上げはすべて最新です")

gpu = torch.cuda.is_available()
model = Qwen3TTSModel.from_pretrained(
    a.model or cfg["model"], device_map="cuda:0" if gpu else "cpu", dtype=torch.float16 if gpu else torch.float32)
voice = model.create_voice_clone_prompt(ref_audio=str(ref), ref_text=(ROOT / cfg["text"]).read_text("utf-8").strip())
for name, text, key in jobs:
    limit = 2 + len(text) * 0.3  # これより長くなる生成は、止まらなくなった失敗とみなして打ち切る（1秒 = 12.5トークン）
    for attempt in range(8):
        torch.manual_seed(a.seed + attempt)
        wavs, sr = model.generate_voice_clone(text=text, language="Japanese", voice_clone_prompt=voice, max_new_tokens=int(limit * 12.5))
        w = np.asarray(wavs[0], dtype=np.float32)
        loud = np.flatnonzero(np.abs(w) > 0.012)
        if len(loud):
            w = w[max(0, loud[0] - sr // 25): loud[-1] + sr // 8]
            if 0.5 < len(w) / sr and len(wavs[0]) / sr < limit - 0.2:
                break
    else:
        raise SystemExit(f"{name} の読み上げに失敗しました: {text}")
    w = w * (0.08 / np.sqrt(np.mean(w[np.abs(w) > 0.01] ** 2)))
    sf.write(out / f"{name}.wav", np.clip(w, -0.98, 0.98), sr)
    (out / f"{name}.key").write_text(key)
    print(name, f"{len(w) / sr:.1f}秒", text, flush=True)
