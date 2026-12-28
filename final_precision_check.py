# -*- coding: utf-8 -*-
"""高精度复核：用 50 位十进制重算 alpha=0.95 的失效点。

背景：5.4 节发现 alpha=0.95 时状态 (0,5,0) 的订货比同总库存的其他状态多 1 件，
两动作 Q 值只差约 0.08。这个差距太小，需要用独立的高精度算术确认它不是浮点误差
或并列解造成的。

做法：用 decimal.Decimal（精度 50 位）重新实现同一套后向动态规划与 CVaR，
参数与主实验完全一致，比较：
  1) 两种算术下 t=0 的完整策略是否一致；
  2) (0,5,0) 与 (0,0,5) 各动作的 Q 值，以及 Q(0)、Q(1) 的差；
  3) 是否仍不存在单一水位。

输出：results/precision_alpha.json
"""
import json
import math
import os
import time
from decimal import Decimal as D, getcontext

from experiments import run_case

getcontext().prec = 50

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")

CFG = dict(L=3, N=10, lam=4.0, p=(0.01, 0.03, 0.08), b=8.0, h=1.0, v=5.0,
           alpha=0.95, T=8)


def dec_poisson(lam, dmax):
    lam = D(str(lam))
    pm = [(-lam).exp() * lam ** k / D(math.factorial(k)) for k in range(dmax + 1)]
    pm = pm[:dmax]
    tail = D(1) - sum(pm)
    return pm + [tail]


def dec_binom(n, q):
    return [D(math.comb(n, k)) * q ** k * (1 - q) ** (n - k)
            for k in range(n + 1)]


def states3(N):
    return [(0, x2, x3) for x2 in range(N + 1) for x3 in range(N + 1 - x2)]


def dec_trans(x, y, N, p, demand, b, h, v, binom_cache):
    L = 3
    a = [x[0] + y, x[1], x[2]]
    cost = D(y)  # c = 1
    dist = {}
    for d, pd in enumerate(demand):
        if pd == 0:
            continue
        remain = a[:]
        need = d
        for i in (2, 1, 0):
            if need <= 0:
                break
            take = min(remain[i], need)
            remain[i] -= take
            need -= take
        cost += pd * D(b) * D(max(0, need))
        for s1, q1 in enumerate(binom_cache[(remain[0], p[0])]):
            if q1 == 0:
                continue
            for s2, q2 in enumerate(binom_cache[(remain[1], p[1])]):
                if q2 == 0:
                    continue
                prob = pd * q1 * q2
                spoiled = (remain[0] - s1) + (remain[1] - s2) + remain[2]
                cost += prob * (D(v) * D(spoiled) + D(h) * D(s1 + s2))
                nxt = (0, s1, s2)
                dist[nxt] = dist.get(nxt, D(0)) + prob
    return cost, dist


def dec_cvar(vals, probs, alpha):
    if alpha == 0:
        return sum(v * p for v, p in zip(vals, probs))
    inv = D(1) / (D(1) - alpha)
    pairs = sorted(zip(vals, probs))
    best = None
    for i in range(len(pairs)):
        eta = pairs[i][0]
        s = eta
        for v, p in pairs:
            if v > eta:
                s += inv * (v - eta) * p
        if best is None or s < best:
            best = s
    return best


def solve_dec(cfg):
    N, T, alpha = cfg["N"], cfg["T"], D(str(cfg["alpha"]))
    p = [D(str(x)) for x in cfg["p"]]
    b, h, v = D(str(cfg["b"])), D(str(cfg["h"])), D(str(cfg["v"]))
    demand = dec_poisson(cfg["lam"], N + 10)
    binom_cache = {}
    for n in range(N + 1):
        for q in (p[0], p[1]):
            binom_cache[(n, q)] = dec_binom(n, 1 - q)

    ss = states3(N)
    V = {s: D(0) for s in ss}
    policies = {}
    Vs = {}
    for t in range(T - 1, -1, -1):
        Vn, pol = {}, {}
        for s in ss:
            best_q, best_y = None, None
            for y in range(0, N - sum(s) + 1):
                ec, dist = dec_trans(s, y, N, p, demand, b, h, v, binom_cache)
                vals = [V[ns] for ns in dist]
                probs = [dist[ns] for ns in dist]
                q = ec + dec_cvar(vals, probs, alpha)
                if best_q is None or q < best_q:
                    best_q, best_y = q, y
            Vn[s], pol[s] = best_q, best_y
        V, policies[t] = Vn, pol
        Vs[t] = Vn
    return Vs, policies


def strong_level(pol):
    cand = {}
    for s, y in pol.items():
        if y > 0:
            cand[sum(s) + y] = cand.get(sum(s) + y, 0) + 1
    if not cand:
        return True, 0
    if len(cand) > 1:
        return False, None
    S = next(iter(cand))
    ok = all(y == max(0, S - sum(s)) for s, y in pol.items())
    return ok, S


def main():
    t0 = time.time()
    Vs, policies = solve_dec(CFG)
    pol = policies[0]
    ok, S = strong_level(pol)
    dt = time.time() - t0

    # 浮点对照
    fp = run_case(**CFG)
    fpol = fp["result"]["policies"][0]
    different = [(list(s), int(pol[s]), int(fpol[s]))
                 for s in sorted(pol) if int(pol[s]) != int(fpol[s])]

    # 关键状态的 Q 值（重算 t=0 的各动作）
    N = CFG["N"]
    p = [D(str(x)) for x in CFG["p"]]
    demand = dec_poisson(CFG["lam"], N + 10)
    bc = {}
    for n in range(N + 1):
        for q in (p[0], p[1]):
            bc[(n, q)] = dec_binom(n, 1 - q)
    alpha = D(str(CFG["alpha"]))
    V1 = Vs[1]

    qs = {}
    for st in [(0, 5, 0), (0, 0, 5)]:
        rows = []
        for y in range(0, 3):
            ec, dist = dec_trans(st, y, N, p, demand, D("8"), D("1"), D("5"), bc)
            vals = [V1[ns] for ns in dist]
            probs = [dist[ns] for ns in dist]
            rows.append((y, str(+ec), str(+dec_cvar(vals, probs, alpha)),
                         str(+(ec + dec_cvar(vals, probs, alpha)))))
        qs[str(st)] = rows
    gap = (D(qs["(0, 5, 0)"][0][3]) - D(qs["(0, 5, 0)"][1][3]))

    out = {
        "config": {k: (list(v) if isinstance(v, tuple) else v)
                   for k, v in CFG.items()},
        "precision_digits": 50,
        "runtime_sec": round(dt, 2),
        "strong_ok": ok, "S": S,
        "n_states": len(pol),
        "policy_t0": {str(s): int(y) for s, y in sorted(pol.items())},
        "diff_vs_float": different,
        "q_table": qs,
        "q_gap_state_0_5_0": str(+gap),
    }
    os.makedirs(RES, exist_ok=True)
    path = os.path.join(RES, "precision_alpha.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("高精度 DP 用时 %.1f s，状态 %d" % (dt, len(pol)))
    print("强判据成立：", ok, "水位：", S)
    print("与浮点策略不一致的状态数：", len(different), different[:5])
    for st, rows in qs.items():
        print("状态", st)
        for y, ec, cv, q in rows:
            print("  y=%d  E[C]=%s  CVaR=%s  Q=%s" % (y, ec[:18], cv[:18], q[:18]))
    print("Q(y=0) − Q(y=1) 的高精度差：", str(+gap)[:20])
    print("已保存：", path)


if __name__ == "__main__":
    main()
