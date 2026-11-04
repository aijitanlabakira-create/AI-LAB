"""ローカルで動くエージェント型AI（Ollama + ツール呼び出し）
使い方: pip install ollama → ollama pull qwen2.5:7b → python agent.py
"""
import os, subprocess, datetime, ollama

MODEL = "qwen2.5:7b"   # ツール呼び出し対応モデル (qwen2.5 / llama3.1 / mistral-nemo 等)
WORKDIR = os.path.abspath("workspace")
os.makedirs(WORKDIR, exist_ok=True)

def _safe(path):
    p = os.path.abspath(os.path.join(WORKDIR, path))
    if not p.startswith(WORKDIR):
        raise ValueError("workspace外へのアクセスは禁止")
    return p

# ---- ツール定義 ----
def get_time() -> str:
    """現在の日時を返す"""
    return datetime.datetime.now().isoformat()

def list_files() -> str:
    """workspace内のファイル一覧を返す"""
    return "\n".join(os.listdir(WORKDIR)) or "(空)"

def read_file(path: str) -> str:
    """workspace内のファイルを読む

    Args:
        path: ファイル名
    """
    with open(_safe(path), encoding="utf-8") as f:
        return f.read()[:8000]

def write_file(path: str, content: str) -> str:
    """workspace内にファイルを書き込む

    Args:
        path: ファイル名
        content: 書き込む内容
    """
    with open(_safe(path), "w", encoding="utf-8") as f:
        f.write(content)
    return f"{path} に保存しました"

def web_search(query: str, max_results: int = 5) -> str:
    """インターネットを検索して、タイトル・URL・概要を返す（最新情報や知らない事柄の調査に使う）

    Args:
        query: 検索キーワード
        max_results: 取得件数（1〜10）
    """
    from ddgs import DDGS
    hits = DDGS().text(query, region="jp-jp", max_results=max(1, min(int(max_results), 10)))
    return "\n\n".join(f"{h['title']}\n{h['href']}\n{h['body']}" for h in hits) or "結果なし"

def fetch_url(url: str) -> str:
    """Webページを取得して本文テキストを返す（web_searchで見つけたURLの詳細を読む）

    Args:
        url: 取得するURL (http/https)
    """
    import re, urllib.request, html
    if not url.startswith(("http://", "https://")):
        return "http/https のURLのみ対応"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (AI-LAB agent)"})
    raw = urllib.request.urlopen(req, timeout=15).read(2_000_000).decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", text).strip()[:6000]

def confirm(command: str) -> bool:
    """シェル実行の確認。UIなどから差し替え可能"""
    return input(f"\n⚠ 実行しますか？ `{command}` [y/N]: ").lower() == "y"

def run_shell(command: str) -> str:
    """シェルコマンドを実行する（実行前にユーザー確認あり）

    Args:
        command: 実行するコマンド
    """
    if not CONFIRM(command):
        return "ユーザーが拒否しました"
    r = subprocess.run(command, shell=True, cwd=WORKDIR,
                       capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr)[:8000] or "(出力なし)"

CONFIRM = confirm

TOOLS = {f.__name__: f for f in [get_time, web_search, fetch_url, list_files, read_file, write_file, run_shell]}

JA = "【重要】出力は必ず自然な日本語のみで書くこと。中国語・英語で文章を書いてはいけない。"

SYSTEM = JA + ("あなたは有能なエージェントです。目標を達成するため、必要に応じてツールを"
          "何度でも使い、結果を確認しながら進めてください。最後に日本語で結果を報告してください。")

# ---- エージェントループ ----
def run_agent(task, messages, max_steps=15, on_tool=None):
    messages.append({"role": "user", "content": task})
    for _ in range(max_steps):
        res = ollama.chat(model=MODEL, messages=messages, tools=list(TOOLS.values()))
        msg = res.message
        messages.append(msg)
        if not msg.tool_calls:          # ツール不要 → 最終回答
            return msg.content
        for call in msg.tool_calls:     # ツール実行 → 結果をモデルに返す
            name, args = call.function.name, call.function.arguments or {}
            (on_tool or (lambda n, a: print(f"  🔧 {n}({a})")))(name, args)
            try:
                out = str(TOOLS[name](**args))
            except Exception as e:
                out = f"エラー: {e}"
            messages.append({"role": "tool", "content": out, "tool_name": name})
    return "(ステップ上限に達しました)"

if __name__ == "__main__":
    messages = [{"role": "system", "content": SYSTEM}]
    print(f"ローカルエージェント起動 (model={MODEL}, workspace={WORKDIR}) / exitで終了")
    while (task := input("\nあなた: ")) not in ("exit", "quit"):
        print("AI:", run_agent(task, messages))
