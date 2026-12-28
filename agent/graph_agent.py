# -*- coding: utf-8 -*-
"""基于开源 LangGraph 的四节点研究智能体（MIT 基线：LangGraph 1.3.4）。

图结构（LangGraph StateGraph）：
    START -> planner -> (tool_executor -> verifier -> planner)* -> reporter -> END

改造点（相对 LangGraph 最小图与旧版 loop.py）：
- 用 LangGraph StateGraph 显式编排 planner / tool_executor / verifier / reporter；
- 条件边由 verifier 根据 claim_id 与 failed_path 决定继续或收尾；
- 显式 skill 层：structure_check / counterexample_search /
  minimize_counterexample / auto_research；
- claim_id：每次工具结果生成可追溯的声明编号；
- failed_path：工具失败时记录步骤、错误与障碍类别；
- 数字对账：回答里的数值必须能在工具输出中找到，否则标注出来；
- 轨迹落盘：每轮问答写入 results/traces，可用 verify_claim.py 复算。
"""
import json
import os
import sys
from typing import TypedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from langgraph.graph import END, START, StateGraph

from agent import verify
from agent.llm import LLMClient, LLMError
from agent.tools import TOOL_SPECS, call_tool
from agent.research import (RESEARCH_TOOL_SPECS, RESEARCH_DISPATCH,
                            claim_id)


class AgentState(TypedDict, total=False):
    """LangGraph 图状态：节点读写同一份结构化字段。"""
    query: str
    steps: int
    route: str
    messages: list
    observations: list
    claim_ids: list
    failed_path: list
    trace: list
    pending_calls: list
    draft: str
    answer: str
    reconcile: dict

SYSTEM = """你是“易腐库存研究智能体”，目标是推进一个可判定对象，而不是泛泛回答。

工作准则：
1. 先判断问题对应哪个可判定对象：结构判定、反例搜索、参数对比、术语解释；
2. 优先调用工具拿真实数值，不要凭记忆编造；
3. 每次工具结果都带 claim_id，最终回答必须引用；
4. 如果工具失败，记录 failed_path：卡在哪一步、错误类型、下一步怎么绕开；
5. 结论必须带边界：是数值判定就说“测试范围内”，不要冒充定理；
6. 用中文，简洁，先给结论再给证据。"""

MAX_STEPS = 6


def _tool_specs():
    return TOOL_SPECS + RESEARCH_TOOL_SPECS


def _dispatch(name, args):
    if name in RESEARCH_DISPATCH:
        try:
            return True, RESEARCH_DISPATCH[name](args or {})
        except Exception as exc:
            return False, {"error": f"{type(exc).__name__}: {exc}"}
    return call_tool(name, args)


class GraphAgent:
    def __init__(self, use_llm=True):
        self.llm = LLMClient() if use_llm else None
        self.mode = "llm" if (self.llm and self.llm.available) else "rule"
        self.graph = self._build_graph()

    # ---------- LangGraph 构图 ----------
    def _build_graph(self):
        """用 LangGraph StateGraph 编译四节点图（条件边由 verifier 决定）。"""
        builder = StateGraph(AgentState)
        builder.add_node("planner", self.planner)
        builder.add_node("tool_executor", self.tool_executor)
        builder.add_node("verifier", self.verifier)
        builder.add_node("reporter", self.reporter)
        builder.add_edge(START, "planner")
        builder.add_conditional_edges("planner", self._route_after_planner, {
            "tool_executor": "tool_executor",
            "reporter": "reporter",
        })
        builder.add_edge("tool_executor", "verifier")
        builder.add_conditional_edges("verifier", self._route_after_verifier, {
            "planner": "planner",
            "reporter": "reporter",
        })
        builder.add_edge("reporter", END)
        return builder.compile()

    @staticmethod
    def _route_after_planner(state):
        return state.get("route", "reporter")

    @staticmethod
    def _route_after_verifier(state):
        return state.get("route", "reporter")

    # ---------- 节点 ----------
    def planner(self, state):
        """决定下一步：调用工具，还是直接进入报告。"""
        state["trace"].append({"node": "planner", "step": state["steps"]})
        if self.mode == "llm":
            try:
                msg = self.llm.chat(state["messages"], tools=_tool_specs(),
                                    temperature=0.2)
                state["messages"].append(msg)
                calls = msg.get("tool_calls") or []
                if calls:
                    state["pending_calls"] = calls
                    state["route"] = "tool_executor"
                    return state
                if msg.get("content"):
                    state["draft"] = msg["content"]
                    state["route"] = "reporter"
                    return state
            except LLMError as exc:
                state["trace"].append({"node": "planner", "notice": str(exc)})
                self.mode = "rule"

        # 规则兜底
        q = state["query"]
        if any(w in q for w in ("最小反例", "最小规模", "缩到最小")):
            state["pending_calls"] = [{"function": {
                "name": "minimize_counterexample",
                "arguments": json.dumps({
                    "L": 3, "N": 8, "T": 3, "lam": 4,
                    "b": 5, "h": 1, "v": 2, "alpha": 0.0},
                    ensure_ascii=False)}}]
        elif any(w in q for w in ("自动研究", "研究一下", "扫一遍")):
            topic = ("alpha_effect" if "alpha" in q.lower() or "α" in q
                     else "age_composition")
            state["pending_calls"] = [{"function": {
                "name": "auto_research",
                "arguments": json.dumps({
                    "topic": topic, "L": 3, "N": 10, "T": 8, "lam": 4},
                    ensure_ascii=False)}}]
        elif any(w in q for w in ("反例", "年龄构成", "总库存相同", "充分统计量")):
            state["pending_calls"] = [{"function": {
                "name": "counterexample_search",
                "arguments": json.dumps({
                    "L": 3, "N": 10, "lam": 4,
                    "p": [0.02, 0.10, 0.30],
                    "b": 5, "h": 1, "v": 2, "alpha": 0.0, "T": 8},
                    ensure_ascii=False)}}]
        elif any(w in q for w in ("解释", "什么是", "含义")):
            term = "CVaR" if "CVaR" in q or "cvar" in q.lower() else "base-stock"
            state["pending_calls"] = [{"function": {
                "name": "explain",
                "arguments": json.dumps({"term": term}, ensure_ascii=False)}}]
        else:
            state["pending_calls"] = [{"function": {
                "name": "structure_check",
                "arguments": json.dumps({
                    "L": 3, "N": 10, "lam": 4,
                    "p": [0.02, 0.10, 0.30],
                    "b": 5, "h": 1, "v": 2, "alpha": 0.9, "T": 8},
                    ensure_ascii=False)}}]
        state["route"] = "tool_executor"
        return state

    def tool_executor(self, state):
        """执行工具，记录 observation、claim_id 与失败路径。"""
        state["trace"].append({"node": "tool_executor", "step": state["steps"]})
        calls = state.get("pending_calls") or []
        state["pending_calls"] = []
        for tc in calls:
            fn = tc.get("function", {}).get("name", "")
            raw = tc.get("function", {}).get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                args = {}
            ok, res = _dispatch(fn, args)
            state["trace"].append({"node": "tool", "name": fn, "args": args,
                                   "ok": ok})
            if ok:
                state["observations"].append({"tool": fn, "result": res})
                cid = res.get("claim_id") if isinstance(res, dict) else None
                if cid and cid not in state["claim_ids"]:
                    state["claim_ids"].append(cid)
                content = json.dumps(res, ensure_ascii=False)
            else:
                err = str(res.get("error", res))
                state["failed_path"].append({
                    "step": state["steps"], "tool": fn,
                    "error": err, "obstacle": "tool_error",
                    "next": "换参数或改用 structure_check",
                })
                content = json.dumps({"error": err}, ensure_ascii=False)
            state["messages"].append({
                "role": "tool", "tool_call_id": tc.get("id", ""),
                "content": content[:4000],
            })
        state["steps"] += 1
        state["route"] = "verifier"
        return state

    def verifier(self, state):
        """检查本轮是否推进了可判定对象，决定继续还是收尾。"""
        state["trace"].append({"node": "verifier", "step": state["steps"]})
        if state["steps"] >= MAX_STEPS:
            state["route"] = "reporter"
            return state
        if state["claim_ids"]:
            # 规则模式下一步一结论；LLM 模式交给 planner 判断是否还要补工具
            state["route"] = ("reporter" if self.mode == "rule"
                              else "planner")
            return state
        if state["failed_path"]:
            state["route"] = "planner"
            return state
        state["route"] = "reporter"
        return state

    def reporter(self, state):
        """生成研究型回答：结论 + 证据 + claim_id + 边界/失败路径。"""
        state["trace"].append({"node": "reporter", "step": state["steps"]})
        if state.get("draft"):
            answer = state["draft"]
        elif self.mode == "llm":
            prompt = ("请基于下面的工具观察写一个研究型回答：先给结论，再给证据，"
                      "最后给边界。必须引用 claim_id；如果有 failed_path，要说明。\n\n"
                      + json.dumps(state["observations"], ensure_ascii=False)[:6000])
            try:
                msg = self.llm.chat([
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt},
                ], temperature=0.2)
                answer = msg.get("content") or ""
            except LLMError:
                answer = self._rule_answer(state)
        else:
            answer = self._rule_answer(state)

        cid = state["claim_ids"][-1] if state["claim_ids"] else "无"
        footer = f"\n\nclaim_id：{cid}"
        if state["failed_path"]:
            footer += "\nfailed_path：" + json.dumps(
                state["failed_path"], ensure_ascii=False)
        state["answer"] = answer.strip() + footer

        # 数字对账：回答里的数值必须能在工具输出中找到
        rec = verify.reconcile(state["answer"], state["observations"])
        state["reconcile"] = rec
        state["trace"].append({"node": "reporter", "reconcile": rec})
        if not rec["ok"]:
            state["answer"] += ("\n[核对] 以下数值未在工具输出中找到："
                                + "、".join(rec["unknown"])
                                + "（请以工具输出为准）")
        state["route"] = "end"
        return state

    def _rule_answer(self, state):
        if not state["observations"]:
            return "没有拿到工具结果，无法下结论。"
        obs = state["observations"][-1]
        res = obs["result"]
        if obs["tool"] == "counterexample_search":
            ex = res.get("examples") or []
            if ex:
                e = ex[0]
                rows = "；".join(f"{s}->{y}" for s, y in e["states"])
                return (f"找到反例：总库存 {e['total']} 时，{rows}。"
                        "同一总库存对应不同最优订货，说明总库存不是充分统计量，"
                        "强 base-stock 不成立。")
            return "本参数下未找到同总库存、不同订货的状态对。"
        if obs["tool"] == "structure_check":
            return (f"V0={res.get('V0')}；弱单调={res.get('weak_ok')}；"
                    f"强 base-stock={res.get('strong_ok')}。")
        if obs["tool"] in ("minimize_counterexample", "auto_research"):
            return str(res.get("conclusion", ""))
        return json.dumps(res, ensure_ascii=False)[:800]

    # ---------- 图执行（LangGraph） ----------
    def ask(self, query):
        state: AgentState = {
            "query": query, "steps": 0, "route": "planner",
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": query}],
            "observations": [], "claim_ids": [], "failed_path": [],
            "trace": [], "pending_calls": [], "draft": "", "answer": "",
        }
        result = self.graph.invoke(state, config={"recursion_limit": MAX_STEPS * 4 + 10})
        if not result.get("answer"):
            result = self.reporter(result)
        out = {"answer": result["answer"], "trace": result["trace"],
               "claim_ids": result["claim_ids"],
               "failed_path": result["failed_path"], "mode": self.mode,
               "reconcile": result.get("reconcile")}
        out["trace_file"] = verify.save_trace(query, out)
        return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description="基于 LangGraph 的四节点研究智能体")
    ap.add_argument("--query", "-q", default="")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--no-llm", action="store_true", help="强制规则模式，便于复现")
    args = ap.parse_args()
    agent = GraphAgent(use_llm=not args.no_llm)
    queries = [args.query] if args.query else ([
        "搜索反例：总库存相同但年龄构成不同时，最优订货是否不同？",
        "做一次结构判定：L=3、alpha=0.9",
    ] if args.demo else [])
    for q in queries:
        out = agent.ask(q)
        print("=" * 60)
        print("Q:", q)
        print("A:", out["answer"])
        print("claim_ids:", out["claim_ids"])
        print("trace:", json.dumps(out["trace"], ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
