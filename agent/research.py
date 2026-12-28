# -*- coding: utf-8 -*-
"""研究型工具：把“可判定对象”包装成智能体可调用的 skill。

这些工具是对原始 5 个工具的补充，重点不是再算一遍，而是：
- 找同总库存、不同年龄构成的反例；
- 输出带 claim_id 的结构判定；
- 记录失败路径，避免重复试错。
"""
import hashlib
import json

from experiments import run_case
from agent.verify import register


def claim_id(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _bundle(args):
    L = int(args.get("L", 3))
    p = args.get("p")
    if p is None:
        p = (0.02, 0.10, 0.30) if L == 3 else (0.05, 0.25)
    if isinstance(p, str):
        p = tuple(float(x) for x in p.replace("，", ",").split(","))
    kw = dict(
        L=L, N=int(args.get("N", 10)), lam=float(args.get("lam", 4.0)),
        p=tuple(p), b=float(args.get("b", 8.0)), h=float(args.get("h", 1.0)),
        v=float(args.get("v", 5.0)), alpha=float(args.get("alpha", 0.0)),
        T=int(args.get("T", 8)),
    )
    return run_case(**kw), kw


def structure_check(args=None):
    """结构判定：返回弱单调、强 base-stock、单一水位与 claim_id。"""
    args = args or {}
    bundle, kw = _bundle(args)
    st = bundle["structure"]
    per_t = {}
    for t, v in st["per_t"].items():
        per_t[str(t)] = {
            "weak": bool(v["weak"]["ok"]),
            "strong": bool(v["base_stock"]["ok"]),
            "S": v["base_stock"].get("S"),
        }
    out = {
        "params": {k: (list(v) if isinstance(v, tuple) else v)
                   for k, v in kw.items()},
        "V0": round(float(bundle["V0"]), 6),
        "weak_ok": bool(st["weak_ok_all"]),
        "strong_ok": bool(st["strong_ok_all"]),
        "per_t": per_t,
        "n_states": len(bundle["model"].states),
    }
    out["claim_id"] = claim_id(out)
    register("structure_check", args, out)
    return out


def counterexample_search(args=None):
    """寻找“总库存相同、年龄构成不同、最优订货不同”的状态对。

    这是候选猜想 4 的可检验版本：若找到，则总库存不是充分统计量，
    强 base-stock 不成立。
    """
    args = args or {}
    bundle, kw = _bundle(args)
    pol = bundle["result"]["policies"][0]
    groups = {}
    for s, y in pol.items():
        groups.setdefault(sum(s), []).append((list(s), int(y)))
    examples = []
    for total, items in sorted(groups.items()):
        ys = {y for _, y in items}
        if len(items) >= 2 and len(ys) >= 2:
            examples.append({"total": total, "states": items,
                             "order_values": sorted(ys)})
    out = {
        "params": {k: (list(v) if isinstance(v, tuple) else v)
                   for k, v in kw.items()},
        "V0": round(float(bundle["V0"]), 6),
        "weak_ok": bool(bundle["structure"]["weak_ok_all"]),
        "strong_ok": bool(bundle["structure"]["strong_ok_all"]),
        "n_examples": len(examples),
        "examples": examples[:8],
        "conclusion": ("找到同总库存、不同订货的状态对：总库存不是充分统计量，"
                       "强 base-stock 不成立"
                       if examples else
                       "本参数下未找到同总库存、不同订货的状态对"),
    }
    out["claim_id"] = claim_id(out)
    register("counterexample_search", args, out)
    return out


def _witness_of(pol):
    """从 t=0 策略里找第一组“同总库存、不同订货”的状态。"""
    groups = {}
    for s, y in pol.items():
        groups.setdefault(sum(s), []).append([list(s), int(y)])
    for total, items in sorted(groups.items()):
        ys = {y for _, y in items}
        if len(items) >= 2 and len(ys) >= 2:
            return {"total": total, "states": items,
                    "order_values": sorted(ys)}
    return None


def _p_for(L, p):
    if p is None:
        return (0.02, 0.10, 0.30) if L == 3 else (0.05, 0.25) if L == 2 \
            else (0.02, 0.10, 0.25, 0.50)
    if isinstance(p, str):
        p = [float(x) for x in p.replace("，", ",").split(",")]
    p = list(p)
    if len(p) < L:
        p = p + [min(0.95, p[-1] * 2)] * (L - len(p))
    return tuple(p[:L])


MIN_CURVES = [(0.02, 0.10, 0.30), (0.02, 0.30, 0.80), (0.01, 0.50, 0.95)]


def minimize_counterexample(args=None):
    """把反例“缩到最小”：逐步放大 N 与 T，找首个出现反例的规模。

    若用户没指定变质曲线，则从平缓到陡峭依次尝试，并把“换曲线才找到”
    这一过程写进结果——失败假设也是证据的一部分。
    """
    args = args or {}
    L = int(args.get("L", 3))
    N0 = int(args.get("N", 8))
    T0 = int(args.get("T", 3))
    if args.get("p"):
        curves = [_p_for(L, args.get("p"))]
    else:
        curves = [tuple(list(c)[:L]) if len(c) >= L else _p_for(L, list(c))
                  for c in MIN_CURVES]
    base = dict(L=L, lam=float(args.get("lam", 4.0)),
                b=float(args.get("b", 5.0)), h=float(args.get("h", 1.0)),
                v=float(args.get("v", 2.0)), alpha=float(args.get("alpha", 0.0)))

    best, scanned, n_runs, tried = None, [], 0, []
    for pc in curves:
        tried.append(list(pc))
        for T in range(1, T0 + 1):
            hit = None
            for N in range(2, N0 + 1):
                bundle = run_case(N=N, T=T, p=pc, **base)
                n_runs += 1
                w = _witness_of(bundle["result"]["policies"][0])
                scanned.append({"N": N, "T": T, "p": list(pc),
                                "found": bool(w)})
                if w:
                    hit = {"N": N, "T": T, "p": list(pc), "witness": w}
                    break
            if hit:
                best = hit
                break
        if best:
            break

    if best:
        switched = len(tried) > 1
        note = ("（默认的平缓曲线下未找到，改用更陡的曲线后找到）"
                if switched else "")
        conclusion = (f"最小反例规模：L={L}、N={best['N']}、T={best['T']}；"
                      f"总库存 {best['witness']['total']} 时出现不同订货{note}")
    else:
        conclusion = f"在 N≤{N0}、T≤{T0}、{len(tried)} 条变质曲线下均未找到反例"

    out = {
        "params": {k: (list(v) if isinstance(v, tuple) else v)
                   for k, v in base.items()},
        "scan": {"N_max": N0, "T_max": T0, "runs": n_runs,
                 "tried_curves": tried, "grid": scanned[:24]},
        "min_scale": ({"L": L, "N": best["N"], "T": best["T"],
                       "p": best["p"]} if best else None),
        "witness": best["witness"] if best else None,
        "conclusion": conclusion,
    }
    out["claim_id"] = claim_id(out)
    register("minimize_counterexample", args, out)
    return out


AUTO_TOPICS = {
    "age_composition": "年龄构成是否破坏强 base-stock（扫变质曲线 × b × v，α=0）",
    "alpha_effect": "α 如何影响强判据（固定参数扫 α）",
}


def auto_research(args=None):
    """自动研究循环：设计网格 → 批量求解 → 统计 → 给结论。

    这不是“多跑几个数”，而是把“猜想—网格—证据—结论”串成一次调用，
    返回里同时给失效清单、首个反例与 claim_id。
    """
    args = args or {}
    topic = str(args.get("topic", "age_composition"))
    L = int(args.get("L", 3))
    N = int(args.get("N", 10))
    T = int(args.get("T", 8))
    lam = float(args.get("lam", 4.0))
    out = {"topic": topic, "design": {"L": L, "N": N, "T": T, "lam": lam}}

    if topic == "alpha_effect":
        p = _p_for(L, args.get("p"))
        base = dict(L=L, N=N, T=T, lam=lam, p=p,
                    b=float(args.get("b", 5.0)), h=float(args.get("h", 1.0)),
                    v=float(args.get("v", 2.0)))
        rows, n = [], 0
        for i in range(10):
            a = round(0.1 * i, 1)
            bundle = run_case(alpha=a, **base)
            n += 1
            st = bundle["structure"]
            rows.append({"alpha": a,
                         "strong_ok": bool(st["strong_ok_all"]),
                         "S": st["per_t"][0]["base_stock"].get("S"),
                         "V0": round(float(bundle["V0"]), 4)})
        first = next((r["alpha"] for r in rows if r["strong_ok"]), None)
        out.update({"grid": rows, "n_runs": n,
                    "first_alpha_strong": first,
                    "conclusion": (
                        f"α 从 0 扫到 0.9：强判据首个成立的 α={first}；"
                        f"V0 由 {rows[0]['V0']} 升到 {rows[-1]['V0']}"
                        if first is not None else
                        "α 从 0 扫到 0.9 均未使强判据成立")})
    else:
        curves = [(0.01, 0.03, 0.08), (0.02, 0.10, 0.30), (0.02, 0.30, 0.80)]
        if L == 2:
            curves = [(0.05, 0.25), (0.10, 0.40), (0.02, 0.10)]
        rows, fails, n = [], [], 0
        for pc in curves:
            for b in (2.0, 5.0, 8.0):
                for v in (1.0, 2.0, 5.0):
                    bundle = run_case(L=L, N=N, T=T, lam=lam, p=pc,
                                      b=b, h=1.0, v=v, alpha=0.0)
                    n += 1
                    st = bundle["structure"]
                    ok = bool(st["strong_ok_all"])
                    rows.append({"p": list(pc), "b": b, "v": v,
                                 "strong_ok": ok,
                                 "V0": round(float(bundle["V0"]), 4)})
                    if not ok:
                        w = _witness_of(bundle["result"]["policies"][0])
                        fails.append({"p": list(pc), "b": b, "v": v,
                                      "witness": w})
        out.update({"grid": rows, "n_runs": n,
                    "n_fail": len(fails), "failures": fails[:5],
                    "conclusion": (
                        f"{n} 组中 {len(fails)} 组强判据失效；"
                        + (f"示例：b={fails[0]['b']}、v={fails[0]['v']} 时"
                           f"总库存 {fails[0]['witness']['total']} 出现不同订货"
                           if fails and fails[0].get("witness") else
                           "失效组均未取到反例状态对")
                        if fails else
                        f"{n} 组中强判据全部成立，未发现失效")})
    out["claim_id"] = claim_id(out)
    register("auto_research", args, out)
    return out


RESEARCH_TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "structure_check",
        "description": "对给定参数做结构判定，返回弱单调、强 base-stock、各期水位 S 与 claim_id。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "lam": {"type": "number"}, "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"}, "v": {"type": "number"},
            "alpha": {"type": "number"}, "T": {"type": "integer"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "counterexample_search",
        "description": "搜索“总库存相同、年龄构成不同、最优订货不同”的状态对，用于检验总库存是否充分统计量。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "lam": {"type": "number"}, "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"}, "v": {"type": "number"},
            "alpha": {"type": "number"}, "T": {"type": "integer"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "minimize_counterexample",
        "description": "把反例缩到最小规模：从 T=1、N=2 起逐步放大，找首个出现反例的 (N,T)。",
        "parameters": {"type": "object", "properties": {
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "T": {"type": "integer"}, "lam": {"type": "number"},
            "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"},
            "v": {"type": "number"}, "alpha": {"type": "number"}},
            "required": []}}},
    {"type": "function", "function": {
        "name": "auto_research",
        "description": "自动研究循环：topic=age_composition 扫变质曲线×b×v；topic=alpha_effect 扫 α。返回失效清单、首个反例与 claim_id。",
        "parameters": {"type": "object", "properties": {
            "topic": {"type": "string", "enum": ["age_composition", "alpha_effect"]},
            "L": {"type": "integer"}, "N": {"type": "integer"},
            "T": {"type": "integer"}, "lam": {"type": "number"},
            "p": {"type": "array", "items": {"type": "number"}},
            "b": {"type": "number"}, "h": {"type": "number"},
            "v": {"type": "number"}},
            "required": []}}},
]

RESEARCH_DISPATCH = {
    "structure_check": structure_check,
    "counterexample_search": counterexample_search,
    "minimize_counterexample": minimize_counterexample,
    "auto_research": auto_research,
}
