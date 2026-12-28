# -*- coding: utf-8 -*-
"""让智能体基于两套文献生成候选猜想，并保存真实输出。

用途：对应课程要求中的“AI 提出新的数学问题/概念/方法”。
运行：python make_conjectures.py
输出：中期/AI候选猜想.md
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.llm import LLMClient  # noqa: E402

PROMPT = """你是数学研究智能体。现在只做一件事：基于下面两套已有研究，提出 5 个
“尚未被回答、但可以用数值实验或反例检验”的候选猜想，供人类研究者筛选。

已有研究 A：年龄依赖随机变质库存 MDP。库存按年龄分层，每件货按年龄以不同概率
独立变质；用动态规划求最优订货；目标通常是期望总成本；多数工作给数值结果，未系统
回答最优补货是否具有 base-stock 阈值结构。

已有研究 B：CVaR 风险库存。用条件风险价值度量最坏尾部损失；研究风险厌恶下的订货；
对象多为固定保质期易腐品或非易腐品；较少处理“年龄越大越容易坏、每件独立随机变质”
的年龄结构，也较少讨论策略结构。

约束：
- 不要编造文献或数字；
- 每个猜想必须能被“有限期 MDP + 值迭代/动态规划 + 结构判据”检验；
- 每个猜想给出：猜想陈述、可检验判据、可能的反例形态、需要调用哪些工具；
- 优先给“有明确判定标准”的猜想，而不是泛泛而谈；
- 用中文，条目化，不要写客套话。

请输出 5 个候选猜想。"""


def main():
    client = LLMClient()
    if not client.available:
        print("未配置 API Key，无法生成。")
        return 1
    msg = client.chat([
        {"role": "system", "content": "你是严谨的数学研究智能体，只提出可检验的猜想。"},
        {"role": "user", "content": PROMPT},
    ], temperature=0.5)
    text = msg.get("content") or ""
    out_dir = os.path.join(os.path.dirname(ROOT), "中期")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "AI候选猜想.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# 智能体生成的候选猜想（真实对话记录）\n\n")
        f.write("模型：%s\n\n" % client.model)
        f.write("## 提示词\n\n```\n%s\n```\n\n" % PROMPT)
        f.write("## 模型输出\n\n%s\n" % text)
    print(text)
    print("\n已保存：", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
