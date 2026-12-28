# -*- coding: utf-8 -*-
"""有限期 MDP 精确求解：后向动态规划 + 嵌套 CVaR。

Bellman（按研究设定）：
    V_t(x) = min_y { E[单期成本] + CVaR_alpha( V_{t+1}(x') ) }
其中 CVaR_alpha 作用在随机下一步价值 V_{t+1}(x') 上，alpha=0 时退化为期望，
即风险中性基线。该形式是时间一致的嵌套风险。
"""
import numpy as np

from model import Config, PerishableMDP


def cvar(values, probs, alpha):
    """离散分布的 CVaR：rho(Z)=min_eta { eta + 1/(1-alpha) E[(Z-eta)^+] }。"""
    if not values:
        return 0.0
    v = np.asarray(values, dtype=float)
    p = np.asarray(probs, dtype=float)
    s = p.sum()
    if s <= 0:
        return 0.0
    p = p / s
    if alpha <= 1e-9:
        return float(v.dot(p))
    alpha = min(alpha, 0.999999)
    order = np.argsort(v)
    v = v[order]
    p = p[order]
    # 候选 eta 取各端点值；离散情形最优在某个 v_j
    tail = np.maximum(v[None, :] - v[:, None], 0.0)
    rho = v + tail.dot(p) / (1.0 - alpha)
    return float(rho.min())


def solve(cfg: Config, model=None, verbose=False):
    """返回 V_0(初始状态)、逐期策略、以及每个状态的 Q 值。"""
    mdp = model or PerishableMDP(cfg)
    states = mdp.states
    V = {s: 0.0 for s in states}  # 期末 T 价值为 0
    policies = {}                 # t -> {state: y*}
    for t in range(cfg.T - 1, -1, -1):
        Vnew = {}
        pol = {}
        for s in states:
            best_q, best_y = None, None
            for y in mdp.actions(s):
                ec, dist = mdp.trans(s, y)
                vals, probs = [], []
                for ns, pr in dist.items():
                    if pr > 0:
                        vals.append(V[ns])
                        probs.append(pr)
                q = ec + cvar(vals, probs, cfg.alpha)
                if best_q is None or q < best_q - 1e-12:
                    best_q, best_y = q, y
            Vnew[s] = best_q
            pol[s] = best_y
        V = Vnew
        policies[t] = pol
    return {
        "model": mdp,
        "V0": V[mdp.initial()],
        "V": V,
        "policies": policies,
        "t0": 0,
        "cfg": cfg,
    }


def solve_l1_newsvendor(cfg: Config):
    """L=1 特例校验：无在库、只订一次且当期卖完，最优解应满足临界分位数。

    当 L=1 时货架期 1 期，期末剩余全部过期，等价报童：
      c*y + E[b*(D-y)^+ + v*(y-D)^+]  （期末剩余只计变质损失 v）
    最优 y 最小化上式，用穷举给出。
    """
    from math import lgamma, exp
    dmax = cfg.N + 10
    ks = np.arange(dmax + 1)
    logp = -cfg.lam + ks * 0.0
    pmf = np.exp(-cfg.lam + ks * np.log(cfg.lam) - np.array([lgamma(k + 1) for k in ks]))
    pmf = pmf / pmf.sum()
    best_y, best_c = None, None
    for y in range(0, cfg.N + 1):
        cost = cfg.c * y
        for d, pd in zip(ks, pmf):
            if d > y:
                cost += pd * cfg.b * (d - y)
            else:
                cost += pd * cfg.v * (y - d)
        if best_c is None or cost < best_c:
            best_c, best_y = cost, y
    return {"y_star": best_y, "cost": float(best_c)}
