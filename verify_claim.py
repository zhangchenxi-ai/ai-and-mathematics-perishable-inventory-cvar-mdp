# -*- coding: utf-8 -*-
"""按 claim_id 复算一条结论，验证“报告里的数字确实来自求解器”。

用法：
    python verify_claim.py                 # 列出最近 10 条 claim
    python verify_claim.py 84faea8da6b9c5e9  # 重跑并比对哈希

退出码：0 一致；1 不一致；2 未找到记录。
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import json  # noqa: E402

from agent.research import RESEARCH_DISPATCH  # noqa: E402
from agent.tools import call_tool  # noqa: E402
from agent.verify import CLAIMS, find_claim  # noqa: E402


def rerun(rec):
    """按登记的工具名与参数重跑一次，返回新的结果字典。"""
    name = rec["tool"]
    args = rec.get("args") or {}
    if name in RESEARCH_DISPATCH:
        return RESEARCH_DISPATCH[name](args)
    ok, res = call_tool(name, args)
    if not ok:
        raise RuntimeError(res.get("error"))
    return res


def list_claims(n=10):
    if not os.path.exists(CLAIMS):
        print("还没有 claims 记录：先用智能体跑一次（或 python -m agent.graph_agent --no-llm --demo）")
        return
    rows = []
    with open(CLAIMS, encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    print(f"共 {len(rows)} 条，最近 {min(n, len(rows))} 条：")
    for rec in rows[-n:]:
        print(f"  {rec['claim_id']}  {rec['tool']:24s} {rec.get('ts', '')}")


def main():
    if len(sys.argv) < 2:
        list_claims()
        return 0
    cid = sys.argv[1].strip()
    rec = find_claim(cid)
    if not rec:
        print(f"未找到 claim_id={cid} 的记录。")
        print("提示：只有通过智能体工具产生的 claim 才会登记；"
              "propositions.py 的 claim 可直接重跑脚本比对。")
        return 2
    print(f"claim_id : {cid}")
    print(f"工具     : {rec['tool']}")
    print(f"参数     : {json.dumps(rec.get('args'), ensure_ascii=False)}")
    try:
        out = rerun(rec)
    except Exception as exc:
        print(f"重跑失败：{type(exc).__name__}: {exc}")
        return 1
    new = out.get("claim_id")
    print(f"重跑结果 : {new}")
    if new == cid:
        print("结论：一致（该数字可复算）")
        return 0
    print("结论：不一致（参数或实现已变化，请检查）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
