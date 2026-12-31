"""台本を Irodori-TTS v5 で読み上げる。声は assets/voice の見本に合わせる。

使い方: python tts.py <エピソードのフォルダー> [--only 場面番号 ...] [--model ファイル] [--codec ファイル]
話の流れが切れないよう、場面ごとに続けて話させてから、間（ま）の位置で行に分ける。
声の高さの中央値が config.json の hz から外れた場面は、takes 回まで録り直し、一番近いものを使う。
"""
import argparse, itertools, json, pathlib, re

import librosa
import numpy as np
import soundfile as sf
from irodori_tts.checkpoint import download_hf_checkpoint
from irodori_tts.inference_runtime import InferenceRuntime, RuntimeKey, SamplingRequest

ROOT = pathlib.Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser()
a.add_argument("episode", type=pathlib.Path)
a.add_argument("--only", type=int, nargs="*", help="作り直す場面の番号（0 から）")
a.add_argument("--model", help="ダウンロード済みの model.safetensors")
a.add_argument("--codec", help="ダウンロード済みの weights.pth")
a = a.parse_args()
cfg = json.loads((ROOT / "config.json").read_text("utf-8"))["voice"]
out = a.episode / "build" / "voice"
out.mkdir(parents=True, exist_ok=True)


def split(w, sr, lengths):
    """間が長く、各行の長さが文字数に見合う所で、行の数に分ける。"""
    hop = sr // 100
    level = np.sqrt(np.mean(w[: len(w) // hop * hop].reshape(-1, hop) ** 2, axis=1))
    quiet = level < np.percentile(level, 95) * 0.06
    runs, i = [], 0
    for q, g in itertools.groupby(quiet):
        n = len(list(g))
        runs.append((q, i, i + n))
        i += n
    voiced = [r for r in runs if not r[0]]
    start, end = voiced[0][1], voiced[-1][2]
    gaps = [(s, e) for q, s, e in runs if q and s > start and e < end and e - s >= 12]
    cuts = len(lengths) - 1
    if len(gaps) < cuts:
        raise SystemExit("行の区切りになる間が足りません。場面の seed を変えてください")
    speaking = np.cumsum(~quiet)  # 間を除いた、話している時間

    def score(c):
        spoken = np.diff([speaking[x] for x in (start, *(g[0] for g in c), end - 1)])
        expect = np.array(lengths) / sum(lengths) * spoken.sum()
        return sum(e - s for s, e in c) - 1.5 * np.abs(spoken - expect).sum()

    best = max(itertools.combinations(gaps, cuts), key=score)
    edges = [start, *itertools.chain(*best), end]
    return [w[max(0, edges[i] - 4) * hop: (edges[i + 1] + 10) * hop] for i in range(0, len(edges), 2)]


def pitch(w, sr):
    y = librosa.resample(w, orig_sr=sr, target_sr=16000)
    return float(np.nanmedian(librosa.pyin(y, fmin=60, fmax=350, sr=16000, frame_length=1024)[0]))


def speak(text, seed):
    best = None
    for take in range(cfg["takes"]):
        r = runtime.synthesize(SamplingRequest(
            text=text, ref_wav=str(ROOT / cfg["reference"]), style_caption=cfg["style"],
            seed=seed + take, num_steps=cfg["steps"]), log_fn=None)
        w = r.audio.squeeze().cpu().numpy().astype(np.float32)
        hz = pitch(w, r.sample_rate)
        if best is None or abs(hz - cfg["hz"]) < abs(best[2] - cfg["hz"]):
            best = w, r.sample_rate, hz, seed + take
        if abs(hz - cfg["hz"]) <= cfg["hz_tolerance"]:
            break
    return best


runtime = InferenceRuntime.from_key(RuntimeKey(
    checkpoint=a.model or download_hf_checkpoint(cfg["model"]), codec_repo=a.codec or cfg["codec"],
    model_device="cpu", split_rare_tokens=True))
for si, scene in enumerate(json.loads((a.episode / "episode.json").read_text("utf-8"))["scenes"]):
    if a.only is not None and si not in a.only:
        continue
    texts = [line.get("read", line["text"]).replace("**", "") for line in scene["lines"]]
    w, sr, hz, seed = speak(cfg["tag"] + "[pause]".join(texts), scene.get("seed", cfg["seed"]))
    print(f"場面{si}: {hz:.1f}Hz（seed {seed}）", flush=True)
    w *= 0.08 / np.sqrt(np.mean(w[np.abs(w) > 0.01] ** 2))
    for li, part in enumerate(split(w, sr, [len(re.sub(r"[、。？]", "", t)) for t in texts])):
        fade = np.linspace(0, 1, sr // 100, dtype=np.float32)
        part = np.clip(part, -0.98, 0.98)
        part[: len(fade)] *= fade
        part[-len(fade):] *= fade[::-1]
        sf.write(out / f"{si}_{li}.wav", part, sr)
        print(f"{si}_{li}", f"{len(part) / sr:.1f}秒", texts[li], flush=True)
