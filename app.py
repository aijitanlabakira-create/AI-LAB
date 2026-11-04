"""Gradio 画面: マルチエージェントの進行を役割ごとに表示
使い方: python app.py → ブラウザで http://127.0.0.1:7860
"""
import gradio as gr
import agent, multi_agent

def run(goal, allow_shell, model):
    agent.MODEL = multi_agent.MODEL = model
    agent.CONFIRM = lambda cmd: allow_shell   # UIでは入力確認できないのでチェックボックスで許可
    chat = [{"role": "user", "content": goal}]
    yield chat, ""
    final = ""
    for role, text in multi_agent.orchestrate_stream(goal):
        chat.append({"role": "assistant", "content": text,
                     "metadata": {"title": role}})
        if role.startswith("📝"):
            final = text
        yield chat, final

with gr.Blocks(title="AI-LAB マルチエージェント") as demo:
    gr.Markdown("# 🤖 AI-LAB マルチエージェント\nローカルLLM (Ollama) で計画 → 実行 → レビュー → 報告")
    with gr.Row():
        goal = gr.Textbox(label="目標", placeholder="例: 1〜100の素数を primes.txt に保存して", scale=4)
        btn = gr.Button("実行", variant="primary", scale=1)
    with gr.Row():
        model = gr.Textbox(label="モデル", value=multi_agent.MODEL)
        allow_shell = gr.Checkbox(label="シェル実行を許可（注意）", value=False)
    try:   # Gradio 4/5 は type 指定が必要、6 以降は messages 形式が標準
        log = gr.Chatbot(label="進行ログ", type="messages", height=500)
    except TypeError:
        log = gr.Chatbot(label="進行ログ", height=500)
    final = gr.Markdown(label="最終報告")
    btn.click(run, [goal, allow_shell, model], [log, final])
    goal.submit(run, [goal, allow_shell, model], [log, final])

if __name__ == "__main__":
    demo.launch()
