# YouTube AI 投稿

お題の調査から投稿までを AI が行い、公開前に人が確認する仕組み。
目標は、第1が収益化、第2が登録者1万人、第3が登録者10万人（第2・第3は、それに応じた視聴回数の増加を含む）。

| 段階 | 担当 | やること |
|---|---|---|
| 1. お題 | AI（Claude） | Web で調べ、一次情報のある題材を選ぶ |
| 2. 原稿 | AI（Claude） | `episodes/<番号-名前>/episode.json` を書く |
| 3. 動画 | AI | `tts.py` → `render.js` → `compose.py` |
| 4. 確認 | **人** | `build/video.mp4`・サムネイル・説明文を見て OK を出す |
| 5. 投稿 | AI | `release.py upload` |

承認の記録がない動画と、承認後に中身が変わった動画は投稿できない。二重投稿も止める。

## 動画を作る

```bash
pip install -r youtube/requirements.txt && npm install playwright && npx playwright install chromium
python youtube/pipeline/tts.py youtube/episodes/001-first-task
node youtube/pipeline/render.js youtube/episodes/001-first-task
python youtube/pipeline/compose.py youtube/episodes/001-first-task
```

ffmpeg と [Irodori-TTS](https://github.com/Aratako/Irodori-TTS) が必要。`tts.py` は Irodori-TTS の環境の Python で実行する（GPU がなくても動く。場面1つに1分ほど。初回は約5GBのダウンロードがある）。
`--only 5` のように場面番号を指定すると、その場面だけ作り直せる。言い方が不自然な場面は、`episode.json` のその場面に `"seed": 20` のように書くと別の言い方になる。
ダウンロードが止まるときは `HF_HUB_DISABLE_XET=1` を付ける。`render.js` は文字のはみ出しを見つけると警告する。

## 投稿の準備（最初の1回だけ、投稿する PC で）

1. [Google Cloud](https://console.cloud.google.com/) でプロジェクトを作り、YouTube Data API v3 を有効にする。
2. OAuth 同意画面を「外部」で作る。「テスト」のままだと許可が7日で切れるため、「本番環境」に切り替える。
3. 認証情報で「OAuth クライアント ID」→「デスクトップ アプリ」を作り、JSON を `youtube/secrets/client_secret.json` に置く（Git には入らない）。
4. `python youtube/pipeline/release.py auth` を実行し、ブラウザーで投稿先のチャンネルを許可する。

## 確認と投稿

```bash
python youtube/pipeline/release.py approve youtube/episodes/001-first-task --by 名前
python youtube/pipeline/release.py upload youtube/episodes/001-first-task --privacy private
```

`--privacy` の既定は `private`（非公開）。`--at 2027-01-05T18:00:00+09:00` を付けると、その時刻に公開される。
AI が `approve` を実行してよいのは、人がその動画を見て OK と言ったときだけ。

## お題と原稿の決まり

- 数字は公的機関などの一次情報で確かめ、`research` に出典と確認方法を残す。確かめられない数字は使わない。
- 毎回、当チャンネル独自の見解と、すぐ試せる手順を入れる。型だけ同じで中身の薄い動画は、収益化の対象外になりうる。
- 刻野は穏やかで親しみのある話し方にする。「〜すること」「必ず〜」などの命令や断定、突き放す言い方は使わず、「〜してみませんか」「〜すると安心です」のように誘う。
- 健康・法律・金融・政治の助言はしない（専門家を装う AI は収益化の対象外）。
- 実在の人物や、実際の出来事に見える映像を使うときは、`episode.json` に `"contains_synthetic_media": true` を書く。

## episode.json

`scenes[].visual.type` は `title` / `stat` / `list` / `bars` / `prompt`。`lines[]` の `text` は字幕、`read` は読み方（字幕と違うときだけ書く）、
`reveal` はその時点で表示する項目の数。`**` で囲むと強調になる。

## 制作の進め方

参考資料（映像制作を7つの役割に分ける手順）を、この番組向けに絞ったもの。

| 工程 | すること | 次へ進む条件 |
|---|---|---|
| 1. 設計 | 視聴者、伝えることを1つ、長さ、画面サイズを決める | 条件が `episode.json` にそろっている |
| 2. 声 | 冒頭の短い試聴だけを先に作る | 人が声を承認した |
| 3. 絵コンテ | 全場面の最初と最後の絵を静止画で並べる。1場面の出来事は1つにする | 幅120pxに縮めても内容が分かる |
| 4. 動き | 一番難しい場面を1つだけ動画にして試す | 見切れ、急な明滅がない |
| 5. つながり | 場面の境目の前後2枚を並べ、色、大きさ、位置を比べる | 違和感のある所を直し、もう一度見た |
| 6. 編集 | 無音でつなぎ、そのあと音声、字幕、音を足す | 音と字幕がずれていない。音の利用条件が分かっている |
| 7. 納品 | 完成ファイルそのものを調べる（解像度、長さ、コマ数、音量、字幕） | 項目ごとに合格・不合格・未確認を報告し、人が OK を出した |

- 不具合は、最後の動画で取りつくろわず、原因の工程に戻って直す。
- 確かめていない項目を合格にしない。
- 素材と音は、出典と利用条件を「素材と権利」に書いてから使う。

## 素材と権利

- 刻野 理（ときの おさむ）: 当チャンネルのオリジナル。Animagine XL 4.0（CreativeML Open RAIL++-M）で生成し、口と目の差分も同じモデルで作成。
- 声: Irodori-TTS v5（MIT ライセンス）で、言葉の説明だけから作った架空の声。`assets/voice/tokino.wav` が見本。実在の人の声は使っていない。AI 製と分かる、聞こえない電子透かし（SilentCipher）を入れる。
- フォント: Zen Kaku Gothic New（SIL OFL 1.1）。
