"""複数エージェントの役割分担（計画役 → 実行役 → レビュー役）
使い方: python multi_agent.py   ※ agent.py と同じフォルダに置く
"""
import json, ollama
from agent import TOOLS, run_agent, JA

MODEL = "qwen2.5:7b"

def ask(system, prompt, fmt=None):
    """ツールを使わない単発の問い合わせ"""
    res = ollama.chat(model=MODEL, format=fmt, messages=[
        {"role": "system", "content": JA + system},
        {"role": "user", "content": prompt}])
    return res.message.content

# ---- 役割 ----
def planner(goal):
    """計画役: 目標を小さなステップに分解（JSONで返す）"""
    out = ask("あなたは計画担当です。目標を具体的なステップに分解してください。"
              "簡単な目標なら1〜2ステップ、複雑なものでも最大5ステップにし、重複させないこと。"
              '{"steps": ["...", "..."]} のJSONだけを返してください。', goal, fmt="json")
    try:
        return json.loads(out)["steps"]
    except Exception:
        return [goal]

def worker(step, context, on_tool=None):
    """実行役: ツールを使って1ステップを実行"""
    messages = [{"role": "system", "content": JA +
                 "あなたは実行担当です。与えられたステップだけをツールを使って確実に実行し、"
                 "調べ物は web_search で検索し、必要なら fetch_url で詳細を読んでください。"
                 "何をしたかを簡潔に報告してください。"}]
    return run_agent(f"これまでの経過:\n{context}\n\n今回のステップ: {step}\n\n（日本語で報告すること）", messages,
                     on_tool=on_tool)

def reviewer(goal, report):
    """レビュー役: 目標が達成されたか判定"""
    out = ask("あなたはレビュー担当です。計画の書き方ではなく、作業の『結果』が目標を満たしたかだけを判定してください。"
              "目標が達成されていれば細かい表現の問題では差し戻さず ok を true にすること。"
              '{"ok": true/false, "feedback": "不足点や修正指示"} のJSONだけを返してください。',
              f"目標: {goal}\n\n作業報告:\n{report}", fmt="json")
    try:
        return json.loads(out)
    except Exception:
        return {"ok": True, "feedback": ""}

def summarizer(goal, report):
    """報告役: 最終結果をまとめる"""
    return ask("あなたは報告担当です。作業結果を日本語で分かりやすく要約してください。",
               f"目標: {goal}\n\n作業ログ:\n{report}")

# ---- 全体の進行役 ----
def orchestrate_stream(goal, max_rounds=3):
    """進行状況を (役割, 内容) で逐次 yield する。CLI と UI の両方で使う"""
    import queue, threading
    log, feedback = "", ""
    for rnd in range(1, max_rounds + 1):
        steps = planner(goal if rnd == 1 else f"{goal}\n\n前回の指摘: {feedback}")
        yield "📋 計画役", f"ラウンド{rnd}\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps))
        for i, step in enumerate(steps, 1):
            yield "🛠 実行役", f"ステップ{i}: {step}"
            q, box = queue.Queue(), {}
            def job():
                box["r"] = worker(step, log[-4000:],
                                  on_tool=lambda n, a: q.put(f"🔧 {n}({a})"))
                q.put(None)
            threading.Thread(target=job, daemon=True).start()
            while (item := q.get()) is not None:
                yield "🔧 ツール", item
            result = box.get("r", "")
            yield "🛠 実行役", f"→ {result}"
            log += f"\n[ステップ{i}] {step}\n結果: {result}\n"
        review = reviewer(goal, log[-6000:])
        feedback = review.get("feedback", "")
        yield "🔍 レビュー役", ("合格 " if review.get("ok") else "差し戻し ") + feedback
        if review.get("ok"):
            break
    yield "📝 報告役", summarizer(goal, log[-6000:])

def orchestrate(goal, max_rounds=3):
    final = ""
    for role, text in orchestrate_stream(goal, max_rounds):
        print(f"\n{role}: {text}")
        final = text
    return final

if __name__ == "__main__":
    print("マルチエージェント起動 / exitで終了")
    while (goal := input("\n目標: ")) not in ("exit", "quit"):
        orchestrate(goal)
