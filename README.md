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
| `agent.py` | 単体エージェント。ツール（時刻・Web検索・ページ取得・ファイル操作・シェル実行※確認あり）を自律的に使う |
| `app.py` | Gradio 画面。役割ごとの進行をリアルタイム表示（http://127.0.0.1:7860） |
| `multi_agent.py` | 役割分担型。計画役 → 実行役 → レビュー役 → 報告役 |

```bash
python agent.py
python multi_agent.py
python app.py
```

画面ではシェル実行は既定で無効です（「シェル実行を許可」で有効化）。

ファイル操作は `workspace/` フォルダ内に限定されます。

## Web検索
`web_search`（DuckDuckGo等、APIキー不要）と `fetch_url`（ページ本文取得）を搭載。検索時のみインターネット接続が必要です。
