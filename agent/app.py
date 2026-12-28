# -*- coding: utf-8 -*-
"""智能体入口：命令行交互、单次提问、演示脚本、本地网页。"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.loop import Agent  # noqa: E402

DEMO = [
    "求解 L=2、alpha=0 的模型，看最优补货是不是 base-stock",
    "把 alpha 从 0 调到 0.9，结构有没有被破坏",
    "给我 t=0 的策略表",
    "跑一遍参数扫描",
    "解释一下 CVaR 和 base-stock",
]


def render(res, show_trace=True):
    if show_trace:
        for t in res["trace"]:
            tag = {"plan": "[规划]", "tool": "[工具]", "observation": "[观察]",
                   "thought": "[思考]", "memory": "[记忆]", "notice": "[提示]",
                   "answer": "[回答]"}.get(t["type"], "[信息]")
            print(f"{tag} {t['content']}")
    print(f"\n智能体（{res['mode']}）：{res['answer']}\n")


def main():
    ap = argparse.ArgumentParser(description="易腐库存 MDP 结构研究智能体")
    ap.add_argument("--ask", help="单次提问后退出")
    ap.add_argument("--demo", action="store_true", help="运行内置演示")
    ap.add_argument("--web", action="store_true", help="启动本地网页")
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--host", default="127.0.0.1",
                    help="0.0.0.0 表示允许局域网访问")
    ap.add_argument("--no-llm", action="store_true", help="强制规则模式")
    ap.add_argument("--quiet", action="store_true", help="不打印执行轨迹")
    ap.add_argument("--set-key", help="写入大模型 API Key 到 config.json")
    ap.add_argument("--base-url", help="大模型接口地址，默认 DeepSeek")
    ap.add_argument("--model", help="模型名，默认 deepseek-chat")
    ap.add_argument("--check", action="store_true", help="测试大模型连通性")
    ap.add_argument("--config", action="store_true", help="查看当前大模型配置")
    args = ap.parse_args()

    from agent.config import save as save_cfg, describe
    if args.set_key is not None:
        try:
            path = save_cfg(api_key=args.set_key.strip(),
                            base_url=args.base_url, model=args.model)
        except ValueError as exc:
            print(f"配置失败：{exc}")
            return
        print(f"已写入 {path}；配置：{describe()}")
        if not (args.ask or args.demo or args.web or args.check or args.config):
            return
    if args.config:
        print(describe())
        if not (args.ask or args.demo or args.web or args.check):
            return
    if args.check:
        from agent.llm import LLMClient, LLMError
        client = LLMClient()
        if not client.available:
            print("未配置 API Key，请先 --set-key")
            return
        try:
            msg = client.chat([{"role": "user",
                                "content": "只回复两个字：可用"}])
            print(f"连接成功：{msg.get('content', '')}（模型 {client.model}）")
        except LLMError as exc:
            print(f"连接失败：{exc}")
        return

    if args.web:
        from agent.web import serve
        serve(port=args.port, use_llm=not args.no_llm, host=args.host)
        return

    agent = Agent(use_llm=not args.no_llm)

    if args.ask:
        render(agent.ask(args.ask), show_trace=not args.quiet)
        return

    if args.demo:
        print(f"模式：{agent.mode}\n" + "=" * 60)
        for q in DEMO:
            print(f"\n用户：{q}")
            render(agent.ask(q), show_trace=not args.quiet)
        return

    print("易腐库存 MDP 研究智能体（输入 exit 退出）")
    while True:
        try:
            q = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break
        if q.lower() in ("exit", "quit", "q", ""):
            break
        render(agent.ask(q), show_trace=not args.quiet)


if __name__ == "__main__":
    main()
