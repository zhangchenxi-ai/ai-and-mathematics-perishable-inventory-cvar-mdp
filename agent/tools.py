# -*- coding: utf-8 -*-
"""智能体工具层：把 MDP 建模、求解、结构检验、参数扫描包装成可被 LLM 调用的工具。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from model import Config, PerishableMDP          # noqa: E402
from solver import solve                          # noqa: E402
from structure import check_all                   # noqa: E402
from experiments import run_case, summarize_case, sweep as run_sweep  # noqa: E402
from agent.research import claim_id               # noqa: E402

DEFAULT_P = {1: (0.10,), 2: (0.05, 0.25), 3: (0.02, 0.10, 0.35)}

_CACHE = {}


def _with_cid(out):
    """数值类工具结果统一附 claim_id，便于智能体引用与复算。"""
    out["claim_id"] = claim_id(out)
    return out


def _key(kw):
    return tuple(sorted((k, tuple(v) if isinstance(v, (list, tuple)) else v)
                        for k, v in kw.items()))


def _cfg_args(args):
    """从工具参数构造 Config 关键字，补默认值。"""
    L = int(args.get("L", 2))
    p = args.get("p")
    if p is None:
        p = DEFAULT_P.get(L, (0.05, 0.25))
    if isinstance(p, str):
        p = tuple(float(x) for x in p.replace("，", ",").split(","))
    kw = dict(
        L=L,
        N=int(args.get("N", 10)),
        lam=float(args.get("lam", 4.0)),
        p=tuple(p),
        c=float(args.get("c", 1.0)),
        h=float(args.get("h", 1.0)),
        b=float(args.get("b", 8.0)),
        v=float(args.get("v", 5.0)),
        T=int(args.get("T", 8)),
        alpha=float(args.get("alpha", 0.0)),
    )
    return kw


def get_case(args):
    kw = _cfg_args(args)
    k = _key(kw)
    if k not in _CACHE:
        _CACHE[k] = run_case(**kw)
    return _CACHE[k], kw


TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "solve_model",
        "description": "构建并求解年龄依赖随机变质易腐库存 MDP，检验最优补货策略是否满足弱单调与强 base-stock 结构。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer", "description": "最大货架年龄，默认 2"},
            "N": {"type": "integer", "description": "库存上限，默认 10"},
            "lam": {"type": "number", "description": "需求泊松均值，默认 4"},
            "p": {"type": "array", "items": {"type": "number"},
                  "description": "各年龄单件变质概率，递增"},
            "b": {"type": "number", "description": "缺货成本，默认 8"},
            "h": {"type": "number", "description": "持有成本，默认 1"},
            "v": {"type": "number", "description": "变质损失，默认 5"},
            "alpha": {"type": "number", "description": "CVaR 水平，0 为风险中性，默认 0"},
            "T": {"type": "integer", "description": "决策期数，默认 8"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "policy_map",
        "description": "输出指定决策期下每个库存状态的最优订货量 y*，用于观察策略形状。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "lam": {"type": "number"}, "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"}, "v": {"type": "number"},
            "alpha": {"type": "number"}, "T": {"type": "integer"},
            "t": {"type": "integer", "description": "决策期，默认 0（最早一期）"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "compare_alpha",
        "description": "固定其他参数，改变 CVaR 水平 alpha，比较最优策略结构是否被破坏（弱单调 / 强 base-stock）。",
        "parameters": {"type": "object", "properties": {
            "alphas": {"type": "array", "items": {"type": "number"},
                       "description": "待比较的 CVaR 水平，默认 [0,0.5,0.7,0.9]"},
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "lam": {"type": "number"}, "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"}, "v": {"type": "number"},
            "T": {"type": "integer"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "sweep",
        "description": "对 alpha、变质曲线、缺货/持有成本、变质损失做参数网格扫描，统计弱判据与强 base-stock 成立比例。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "lam": {"type": "number"}, "T": {"type": "integer"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "explain",
        "description": "解释术语：CVaR、base-stock、次模、弱判据、强判据、嵌套风险、伯努利变质、FIFO、MDP。",
        "parameters": {"type": "object", "properties": {
            "term": {"type": "string"}}, "required": ["term"]}}},
]


def tool_solve(args=None):
    args = args or {}
    b, kw = get_case(args)
    cfg = b["cfg"]
    st = b["structure"]
    pol0 = b["result"]["policies"][0]
    S_by_t = {t: v["base_stock"].get("S") for t, v in st["per_t"].items()}
    viol = []
    for t, v in st["per_t"].items():
        if not v["weak"]["ok"]:
            viol.extend(v["weak"]["examples"])
    return _with_cid({
        "params": {"L": cfg.L, "N": cfg.N, "lam": cfg.lam,
                   "p": [round(x, 3) for x in b["model"].p],
                   "b": cfg.b, "h": cfg.h, "v": cfg.v, "alpha": cfg.alpha,
                   "T": cfg.T},
        "n_states": len(b["model"].states),
        "V0": round(float(b["V0"]), 3),
        "weak_ok": st["weak_ok_all"],
        "strong_ok": st["strong_ok_all"],
        "S_by_t": {str(k): v for k, v in S_by_t.items()},
        "policy_t0": [[list(s), int(y)] for s, y in sorted(pol0.items())],
        "weak_violations": viol[:5],
    })


def tool_policy_map(args=None):
    args = args or {}
    b, kw = get_case(args)
    t = int(args.get("t", 0))
    pol = b["result"]["policies"][t]
    rows = [{"state": list(s), "sum": sum(s), "y_star": int(y)}
            for s, y in sorted(pol.items(), key=lambda z: (sum(z[0]), z[0]))]
    return _with_cid({"params": {"L": kw["L"], "alpha": kw["alpha"], "t": t},
                      "rows": rows})


def tool_compare_alpha(args=None):
    args = args or {}
    alphas = args.get("alphas") or [0.0, 0.5, 0.7, 0.9]
    base = {k: v for k, v in (args or {}).items() if k != "alphas"}
    rows = []
    first_viol = None
    for a in alphas:
        b, kw = get_case(dict(base, alpha=float(a)))
        st = b["structure"]
        S0 = st["per_t"][0]["base_stock"].get("S")
        rows.append({"alpha": float(a), "weak_ok": st["weak_ok_all"],
                     "strong_ok": st["strong_ok_all"], "S_t0": S0,
                     "V0": round(float(b["V0"]), 3)})
        if not st["weak_ok_all"] and first_viol is None:
            first_viol = {"alpha": float(a),
                          "example": st["per_t"][0]["weak"]["examples"][0]}
    return _with_cid({"rows": rows, "weak_violation_found": first_viol is not None,
                      "first_violation": first_viol})


def tool_sweep(args=None):
    args = args or {}
    base = {"L": int(args.get("L", 2)), "N": int(args.get("N", 10)),
            "lam": float(args.get("lam", 4.0)), "T": int(args.get("T", 8))}
    rows, path = run_sweep(base=base)
    nw = sum(r["weak_ok"] for r in rows)
    ns = sum(r["strong_ok"] for r in rows)
    return _with_cid({"n_cases": len(rows), "weak_ok": nw, "strong_ok": ns,
                      "path": os.path.relpath(path, ROOT),
                      "sample": rows[:4]})


TERMS = {
    "cvar": "CVaR（条件风险价值）刻画最坏 (1-alpha) 分位的平均损失：rho(Z)=min_eta{eta + 1/(1-alpha)E[(Z-eta)^+]}。alpha 越大越厌恶尾部风险；alpha=0 退化为期望。",
    "base-stock": "base-stock（基准库存/阈值）策略：存在目标水位 S，使订货量 y*=max(0, S-当前总库存)，与库存的年龄构成无关。",
    "次模": "次模性描述‘多一件库存’与‘多订一件’的边际收益递减，是保证 base-stock 结构的关键性质。",
    "弱判据": "弱单调判据：任一年龄的库存多一件，最优订货量不增加，即 y*(x+e_i) <= y*(x)。",
    "强判据": "强 base-stock 判据：存在单一水位 S，使 y*(x)=max(0,S-sum(x))，与年龄构成无关。",
    "嵌套": "嵌套风险：把 CVaR 递归地作用在下一期价值上，V_t(x)=min_y{E[成本]+CVaR_alpha(V_{t+1}(x'))}，保证时间一致性。",
    "伯努利变质": "每件年龄 i 的货在本期内以概率 p_i 独立变质报废，p_i 随年龄递增。",
    "fifo": "FIFO 先卖旧货：需求优先消耗年龄最大的库存，以降低过期损失。",
    "mdp": "MDP（马尔可夫决策过程）：状态为各年龄库存向量，动作为订货量，转移由需求与随机变质决定。",
    "反例": "反例指一组参数与状态，使弱单调或 base-stock 判据被违反，从而否定阈值结构猜想。",
    "alpha": "alpha 是 CVaR 置信水平；alpha=0 为风险中性，alpha 越接近 1 越只看最坏尾部。",
}


def tool_explain(args=None):
    term = str((args or {}).get("term", "")).strip().lower()
    for k, v in TERMS.items():
        if k in term or term in k:
            return {"term": k, "definition": v}
    return {"term": term,
            "definition": "暂未收录，可解释：" + "、".join(TERMS.keys())}


DISPATCH = {
    "solve_model": tool_solve,
    "policy_map": tool_policy_map,
    "compare_alpha": tool_compare_alpha,
    "sweep": tool_sweep,
    "explain": tool_explain,
}


def call_tool(name, args):
    fn = DISPATCH.get(name)
    if fn is None:
        return False, {"error": f"未知工具：{name}"}
    try:
        res = fn(args or {})
        if isinstance(res, dict) and res.get("claim_id"):
            from agent.verify import register
            register(name, args or {}, res)
        return True, res
    except Exception as exc:
        return False, {"error": f"{type(exc).__name__}: {exc}"}


def tool_names():
    return list(DISPATCH)


def spec_json():
    return json.dumps(TOOL_SPECS, ensure_ascii=False)
