# -*- coding: utf-8 -*-
"""策略结构检验：弱单调判据与强 base-stock 判据。"""


def _add_one(s, i, L, N):
    if i < 1 or i >= L:
        return None
    if sum(s) + 1 > N:
        return None
    t = list(s)
    t[i] += 1
    return tuple(t)


def weak_monotone(policy, model):
    """弱判据：某年龄库存多一件，最优订货量不应增加。"""
    L, N = model.cfg.L, model.cfg.N
    violations = []
    for s in model.states:
        ys = policy[s]
        for i in range(1, L):
            s2 = _add_one(s, i, L, N)
            if s2 is None:
                continue
            if policy[s2] > ys:
                violations.append({
                    "state": list(s), "add_age": i + 1,
                    "y_star": ys, "y_star_more": policy[s2],
                    "state_more": list(s2),
                })
    return {"ok": len(violations) == 0, "n_violations": len(violations),
            "examples": violations[:5]}


def base_stock(policy, model):
    """强判据：存在常数 S，使 y*(x)=max(0, S - sum(x))，与年龄构成无关。"""
    cand = {}
    for s, y in policy.items():
        if y > 0:
            key = sum(s) + y
            cand[key] = cand.get(key, 0) + 1
    if not cand:
        return {"ok": True, "S": 0, "note": "所有状态均不订货"}
    if len(cand) > 1:
        return {"ok": False, "S": None,
                "note": f"不同状态补到不同水位：{sorted(cand)}",
                "candidates": sorted(cand)}
    S = next(iter(cand))
    bad = []
    for s, y in policy.items():
        target = max(0, S - sum(s))
        if y != target:
            bad.append({"state": list(s), "y_star": y, "expected": target,
                        "sum": sum(s)})
    return {"ok": len(bad) == 0, "S": S,
            "n_mismatch": len(bad), "examples": bad[:5]}


def check_all(result, model=None):
    """对所有期做结构检验，返回汇总。"""
    mdp = model or result["model"]
    cfg = result["cfg"]
    per_t = {}
    weak_ok = True
    strong_ok = True
    for t, pol in sorted(result["policies"].items()):
        w = weak_monotone(pol, mdp)
        bs = base_stock(pol, mdp)
        per_t[t] = {"weak": w, "base_stock": bs}
        weak_ok = weak_ok and w["ok"]
        strong_ok = strong_ok and bs["ok"]
    # 只展示首个决策期与末期，避免输出过长
    ts = sorted(result["policies"])
    focus = {ts[0]: per_t[ts[0]], ts[-1]: per_t[ts[-1]]}
    return {"weak_ok_all": weak_ok, "strong_ok_all": strong_ok,
            "focus_t": focus, "per_t": per_t, "alpha": cfg.alpha}
