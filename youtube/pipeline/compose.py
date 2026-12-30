"""画面・キャラクター・音声を合わせて video.mp4 を作る。先に tts.py と render.js を実行する。

使い方: python compose.py <エピソードのフォルダー>
"""
import json, math, pathlib, random, subprocess, sys

import numpy as np
import soundfile as sf
from PIL import Image

FPS, GAP, SCENE_GAP, FADE = 30, 0.35, 0.85, 8
PANEL_X, PANEL_W, CHAR_W, CHAR_Y = 1280, 640, 749, 40  # 右側の枠と、その中のキャラクターの大きさ
ep_dir = pathlib.Path(sys.argv[1])
build = ep_dir / "build"
frames = build / "frames"
ep = json.loads((ep_dir / "episode.json").read_text("utf-8"))
rgb = lambda n: Image.open(frames / n).convert("RGB")
rgba = lambda n: Image.open(frames / n).convert("RGBA")


def sprite(name):
    im = Image.open(ep_dir.resolve().parent.parent / "assets" / "character" / f"{name}.png").convert("RGBA")
    im = im.resize((CHAR_W, round(im.height * CHAR_W / im.width)), Image.LANCZOS)
    left = (CHAR_W - PANEL_W) // 2 + 6  # 顔が枠の中央に来る位置
    return im.crop((left, 0, left + PANEL_W, im.height))


MOUTHS = [sprite(n) for n in ("closed_mouth", "small", "open")]
BLINK = sprite("blink")
rnd = random.Random(ep["title"])

audio, timeline, sr = [], [], None
for si, scene in enumerate(ep["scenes"]):
    for li, line in enumerate(scene["lines"]):
        w, rate = sf.read(build / "voice" / f"{si}_{li}.wav", dtype="float32")
        sr = sr or rate
        assert rate == sr, "音声のサンプリング周波数が揃っていません"
        gap = SCENE_GAP if li == len(scene["lines"]) - 1 else GAP
        n = math.ceil((len(w) / sr + gap) * FPS)  # 映像と音声がずれないよう、コマ単位に揃える
        pad = np.zeros(round(n * sr / FPS), np.float32)
        pad[: len(w)] = w
        audio.append(pad)
        timeline.append((si, li, line, n, pad))
sf.write(build / "voice.wav", np.concatenate(audio), sr)

ff = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
     "-i", str(build / "voice.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
     "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", str(build / "video.mp4")],
    stdin=subprocess.PIPE)

t, next_blink, prev = 0, 60, None
for si, li, line, n, wav in timeline:
    base = rgb(f"scene_{si}_{line.get('reveal', 99)}.png")
    sub = rgba(f"sub_{si}_{li}.png")
    hop = sr / FPS
    env = np.array([np.sqrt(np.mean(wav[int(i * hop): int((i + 1) * hop)] ** 2)) for i in range(n)])
    env = np.convolve(env, [0.25, 0.5, 0.25], "same")
    level = np.digitize(env, [0.015, 0.075])
    for i in range(n):
        if t > next_blink + 6:
            next_blink = t + rnd.randint(80, 170)
        b = t - next_blink
        # 口は 2 コマごとに変える。まばたきの差分は口を閉じた絵なので、口が閉じている間だけ使う
        mouth = level[i - i % 2]
        sp = BLINK if 0 <= b <= 4 and mouth == 0 else MOUTHS[mouth]
        bg = Image.blend(prev, base, (i + 1) / FADE) if prev and i < FADE else base.copy()
        y = CHAR_Y + round(3 * math.sin(t / FPS * 1.7)) - round(3 * min(env[i] / 0.1, 1))
        bg.paste(sp, (PANEL_X, y), sp)
        bg.paste(sub, (0, 0), sub)
        ff.stdin.write(bg.tobytes())
        t += 1
    prev = base
ff.stdin.close()
if ff.wait():
    raise SystemExit("ffmpeg が失敗しました")
print(f"{build / 'video.mp4'} {t / FPS:.1f}秒")
