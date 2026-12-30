"""台本の各行を VOICEVOX で読み上げる。先に VOICEVOX（アプリかエンジン）を起動しておく。

使い方: python tts.py <エピソードのフォルダー> [--speaker 番号] [--out フォルダー]
各行の accent に標準語のアクセントを書く（書き方は README）。書いていない行は VOICEVOX の自動判定になる。
"""
import argparse, io, json, pathlib, urllib.error, urllib.parse, urllib.request

import numpy as np
import soundfile as sf

ROOT = pathlib.Path(__file__).resolve().parent.parent
a = argparse.ArgumentParser()
a.add_argument("episode", type=pathlib.Path)
a.add_argument("--speaker", type=int)
a.add_argument("--out", type=pathlib.Path)
a = a.parse_args()
cfg = json.loads((ROOT / "config.json").read_text("utf-8"))["voice"]
speaker = a.speaker or cfg["speaker"]
out = a.out or a.episode / "build" / "voice"
out.mkdir(parents=True, exist_ok=True)


def post(path, body=None, **params):
    url = f"{cfg['url']}{path}?{urllib.parse.urlencode({'speaker': speaker, **params})}"
    data = json.dumps(body).encode() if body is not None else b""
    try:
        return urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"})).read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"VOICEVOX のエラー: {params} {e.read().decode()}")
    except urllib.error.URLError as e:
        raise SystemExit(f"VOICEVOX につながりません。起動しているか確認してください: {e.reason}")


def synthesize(query):
    """やわらかい話し方に、はっきりした話し方を混ぜる（同じキャラクターの声どうし）。"""
    if a.speaker or not cfg.get("blend"):
        return post("/synthesis", query)
    return post("/synthesis_morphing", query, base_speaker=speaker, target_speaker=cfg["blend_speaker"], morph_rate=cfg["blend"])


for old in out.glob("*.wav"):
    old.unlink()
for si, scene in enumerate(json.loads((a.episode / "episode.json").read_text("utf-8"))["scenes"]):
    for li, line in enumerate(scene["lines"]):
        q = json.loads(post("/audio_query", text=line["text"].replace("**", "")))
        if "accent" in line:
            q["accent_phrases"] = json.loads(post("/accent_phrases", text=line["accent"], is_kana="true"))
        q.update(speedScale=cfg["speed"], intonationScale=cfg["intonation"], pitchScale=cfg["pitch"],
                 prePhonemeLength=0.12, postPhonemeLength=0.1)
        w, sr = sf.read(io.BytesIO(synthesize(q)), dtype="float32")
        w = w * (0.08 / np.sqrt(np.mean(w[np.abs(w) > 0.01] ** 2)))
        sf.write(out / f"{si}_{li}.wav", np.clip(w, -0.98, 0.98), sr)
        print(f"{si}_{li}", f"{len(w) / sr:.1f}秒", line["text"])
