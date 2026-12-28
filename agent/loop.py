# -*- coding: utf-8 -*-
"""智能体编排：LLM 工具调用优先，未配置时退回规则规划器。"""
import json
import re

from .llm import LLMClient, LLMError
from .memory import Memory
from .prompts import SYSTEM, RULE_HINT
from .tools import TOOL_SPECS, call_tool


def _num(pat, text, default=None):
    m = re.search(pat, text)
    return float(m.group(1)) if m else default


def parse_params(text):
    out = {}
    L = _num(r"\bL\s*[=:：]?\s*(\d+)", text)
    N = _num(r"\bN\s*[=:：]?\s*(\d+)", text)
    lam = _num(r"(?:lam|λ|需求均值|需求)\s*[=:：]?\s*(\d+(?:\.\d+)?)", text, None)
    alpha = _num(r"(?:alpha|α|置信水平|置信度|置信)\s*[=:：]?\s*(0?\.\d+|\d+(?:\.\d+)?)",
                 text, None)
    T = _num(r"\bT\s*[=:：]?\s*(\d+)", text)
    b = _num(r"(?:缺货成本|缺货费用|缺货|b)\s*[=:：]\s*(\d+(?:\.\d+)?)", text)
    h = _num(r"(?:持有成本|持有|h)\s*[=:：]\s*(\d+(?:\.\d+)?)", text)
    v = _num(r"(?:变质损失|变质|v)\s*[=:：]\s*(\d+(?:\.\d+)?)", text)
    if L is not None:
        out["L"] = int(L)
    if N is not None:
        out["N"] = int(N)
    if lam is not None:
        out["lam"] = lam
    if alpha is not None:
        out["alpha"] = max(0.0, min(0.99, alpha))
    if T is not None:
        out["T"] = int(T)
    for k, val in (("b", b), ("h", h), ("v", v)):
        if val is not None:
            out[k] = val
    m = re.search(r"(?:p|变质概率)\s*[=:：]?\s*[\[\(]?([\d.]+(?:[\s,，]+[\d.]+)*)",
                  text)
    if m:
        parts = re.split(r"[\s,，]+", m.group(1).strip())
        nums = [float(x) for x in parts if x]
        if nums:
            out["p"] = nums
    return out


def _fmt_y(res):
    p = res["params"]
    return (f"L={p['L']}, N={p['N']}, 需求均值={p['lam']}, "
            f"p={p['p']}, b={p['b']}, h={p['h']}, v={p['v']}, "
            f"alpha={p['alpha']}, T={p['T']}")


def answer_solve(res):
    s = f"在 {_fmt_y(res)} 下，空库存期望成本 V0={res['V0']}（状态数 {res['n_states']}）。"
    s += f"弱单调判据：{'全部成立' if res['weak_ok'] else '被违反'}；"
    s += f"强 base-stock 判据：{'全部成立' if res['strong_ok'] else '不成立'}。"
    if res["weak_violations"]:
        ex = res["weak_violations"][0]
        s += (f"\n反例：状态 {ex['state']} 的 y*={ex['y_star']}，"
              f"但年龄 {ex['add_age']} 多一件（{ex['state_more']}）时 "
              f"y*={ex['y_star_more']}，订货量反而增加。")
    pol = res["policy_t0"]
    preview = "、".join(f"{st}:{y}" for st, y in pol[:6])
    s += f"\nt=0 前几个状态 x→y*：{preview}。"
    if res["strong_ok"]:
        s += " 该参数下策略可写成一个统一补货水位 S。"
    else:
        s += " 该参数下不存在统一水位：订货量随年龄构成变化。"
    return s


def answer_compare(res):
    rows = res["rows"]
    lines = [f"alpha={r['alpha']}：弱单调 {'成立' if r['weak_ok'] else '违反'}，"
             f"强 base-stock {'成立' if r['strong_ok'] else '不成立'}"
             f"（S_t0={r['S_t0']}，V0={r['V0']}）" for r in rows]
    s = "不同 CVaR 水平下的结构检验：\n" + "\n".join(lines)
    if res["weak_violation_found"]:
        v = res["first_violation"]
        s += (f"\n结论：在 alpha={v['alpha']} 出现弱单调反例 "
              f"{v['example']}，说明 CVaR 尾部惩罚破坏了阈值结构。")
    else:
        strong_ok = [r["alpha"] for r in rows if r["strong_ok"]]
        s += (f"\n结论：本组参数下弱单调判据始终成立，未发现反例；"
              f"强 base-stock 在 alpha∈{strong_ok} 时成立。"
              f" CVaR 主要改变了补货水位，而非单调性。")
    return s


def answer_policy(res):
    rows = res["rows"]
    lines = [f"x={r['state']}（合计{r['sum']}） → y*={r['y_star']}" for r in rows]
    return (f"L={res['params']['L']}、alpha={res['params']['alpha']}、"
            f"t={res['params']['t']} 的最优策略表：\n" + "\n".join(lines))


def answer_sweep(res):
    return (f"参数扫描共 {res['n_cases']} 组：弱单调判据成立 {res['weak_ok']} 组，"
            f"强 base-stock 成立 {res['strong_ok']} 组。结果已写入 {res['path']}。"
            f"\n示例：{res['sample'][0]}")


TERM_KEYS = ["CVaR", "base-stock", "次模", "弱判据", "强判据", "嵌套",
             "伯努利变质", "FIFO", "MDP", "反例", "alpha", "变质概率"]


def _detect_term(text):
    low = text.lower()
    for k in TERM_KEYS:
        if k.lower() in low:
            return k
    if "阈值" in text:
        return "base-stock"
    if "条件风险" in text or "尾部" in text:
        return "CVaR"
    return None


def rule_plan(text):
    t = text.strip()
    low = t.lower()
    params = parse_params(t)

    term = _detect_term(t)
    ask_explain = any(w in t for w in ("解释", "是什么", "什么是", "含义",
                                       "原理", "术语", "意思", "怎么算"))
    if term and ask_explain:
        return "explain", {"term": term}, f"识别术语 {term}"

    if any(w in t for w in ("扫描", "网格", "批量", "参数空间", "多组", "sweep")):
        args = {k: params[k] for k in ("L", "N", "lam", "T") if k in params}
        return "sweep", args, "参数网格扫描"

    alpha_words = ("alpha", "α", "置信", "风险", "cvar")
    if any(w in low for w in alpha_words) and any(
            w in t for w in ("对比", "比较", "变化", "从", "调到", "不同", "各",
                             "系列", "影响")):
        alphas = sorted(set([0.0, 0.5, 0.7, 0.9] + (
            [params["alpha"]] if "alpha" in params else [])))
        base = {k: params[k] for k in ("L", "N", "lam", "p", "b", "h", "v", "T")
                if k in params}
        return "compare_alpha", dict(base, alphas=alphas), "不同 alpha 下结构对比"

    if any(w in t for w in ("策略表", "每个状态", "政策表", "policy", "状态表",
                            "具体策略")):
        args = dict(params)
        tm = _num(r"(?:t|期)\s*[=:：]?\s*(\d+)", t)
        if tm is not None:
            args["t"] = int(tm)
        return "policy_map", args, "输出策略表"

    if any(w in t for w in ("求解", "base-stock", "base stock", "阈值", "结构",
                            "策略", "最优", "验证", "猜想", "solve")):
        return "solve_model", params, "求解并检验结构"

    if term:
        return "explain", {"term": term}, f"识别术语 {term}"

    if params:
        return "solve_model", params, "按给定参数求解"

    return "help", {}, "未识别意图"


def rule_answer(name, res, ok):
    if not ok:
        return f"工具执行失败：{res.get('error', '未知错误')}。可以换个参数再试。"
    if name == "solve_model":
        return answer_solve(res)
    if name == "compare_alpha":
        return answer_compare(res)
    if name == "policy_map":
        return answer_policy(res)
    if name == "sweep":
        return answer_sweep(res)
    if name == "explain":
        return res["definition"]
    return ""


class Agent:
    def __init__(self, use_llm=True, memory=None):
        self.memory = memory or Memory()
        self.llm = LLMClient() if use_llm else None
        self.mode = "llm" if (self.llm and self.llm.available) else "rule"

    def ask(self, text):
        trace = []
        if self.mode == "llm":
            try:
                answer = self._ask_llm(text, trace)
                self.memory.add(text, answer)
                self.memory.save()
                return {"answer": answer, "trace": trace, "mode": "llm"}
            except LLMError as exc:
                trace.append({"type": "notice",
                              "content": f"LLM 不可用，转规则模式：{exc}"})
                self.mode = "rule"

        name, args, why = rule_plan(text)
        trace.append({"type": "plan", "content": f"{why}，参数 {args or '默认'}"})

        if name == "help":
            answer = RULE_HINT.strip()
            trace.append({"type": "plan", "content": "直接给出能力说明"})
            self.memory.add(text, answer)
            self.memory.save()
            return {"answer": answer, "trace": trace, "mode": "rule"}

        if name == "memory":
            last = self.memory.last_result
            if not last:
                answer = "还没有可复用的结果，先让我求解一次吧。"
            else:
                answer = "上一次结果：" + rule_answer(
                    last.get("tool"), last.get("result", {}), True)
            self.memory.add(text, answer)
            self.memory.save()
            return {"answer": answer, "trace": trace, "mode": "rule"}

        trace.append({"type": "tool",
                      "content": f"{name}({json.dumps(args, ensure_ascii=False)})"})
        ok, res = call_tool(name, args)
        trace.append({"type": "observation",
                      "content": json.dumps(res, ensure_ascii=False)[:600]})
        answer = rule_answer(name, res, ok)
        self.memory.add(text, answer)
        if ok:
            self.memory.last_result = {"tool": name, "result": res}
        self.memory.save()
        return {"answer": answer, "trace": trace, "mode": "rule"}

    def _ask_llm(self, text, trace):
        messages = [{"role": "system", "content": SYSTEM}]
        recent = self.memory.recent_text()
        if recent:
            messages.append({"role": "system",
                             "content": "最近对话（可作为上下文）：\n" + recent})
        messages.append({"role": "user", "content": text})
        for _ in range(6):
            msg = self.llm.chat(messages, tools=TOOL_SPECS)
            messages.append(msg)
            if msg.get("content"):
                trace.append({"type": "thought", "content": msg["content"][:200]})
            calls = msg.get("tool_calls") or []
            if not calls:
                return msg.get("content") or "（模型未返回内容）"
            for tc in calls:
                fn = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                if isinstance(args, dict) and "p" in args and isinstance(
                        args["p"], str):
                    args["p"] = [float(x) for x in re.split(r"[,\s，]+", args["p"])
                                 if x]
                trace.append({"type": "tool",
                              "content": f"{fn}({json.dumps(args, ensure_ascii=False)})"})
                ok, res = call_tool(fn, args)
                trace.append({"type": "observation",
                              "content": json.dumps(res, ensure_ascii=False)[:600]})
                messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                                 "content": json.dumps(res, ensure_ascii=False)})
        return "步骤过多，已停止。可以把问题拆小一点再问。"
