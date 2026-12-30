# AI-LAB

Ollama を使った、ローカルで動くエージェント型AI（API料金・トークン消費なし）。

## セットアップ
```bash
pip install -r requirements.txt
ollama pull qwen2.5:7b
```

## 使い方
| ファイル | 内容 |
|---|---|
| `agent.py` | 単体エージェント。ツール（時刻・ファイル操作・シェル実行※確認あり）を自律的に使う |
| `multi_agent.py` | 役割分担型。計画役 → 実行役 → レビュー役 → 報告役 |

```bash
python agent.py
python multi_agent.py
```

ファイル操作は `workspace/` フォルダ内に限定されます。

## YouTube AI 投稿

お題の調査から動画の制作、確認、投稿までの仕組みは [youtube/README.md](youtube/README.md) を参照。
