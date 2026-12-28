# -*- coding: utf-8 -*-
"""年龄依赖随机变质易腐库存 MDP：模型定义与转移。

状态 x = (x_1, ..., x_L)，x_i 表示年龄为 i 的库存件数。
约定：每个决策周期开始时，货架上不存在年龄 1 的货（上一周期订的货若存活已变成年龄 2），
因此 x_1 恒为 0；本期订货 y 以年龄 1 到货并参与本期需求。这样状态空间很小。

单周期事件顺序：
  1) 订货 y 到货，年龄 1，总库存不超过 N；
  2) 需求 D ~ 截断泊松，按 FIFO（先卖旧货）满足，缺货计 b；
  3) 期末：年龄 i<L 的每件货以 p_i 独立伯努利变质，年龄 L 全部到期；
  4) 存活品年龄 +1，成为下一周期状态。
成本：c*y + b*缺货 + h*期末在库 + v*变质件数。
"""
from dataclasses import dataclass, field
import math

import numpy as np


@dataclass
class Config:
    L: int = 2                 # 最大货架年龄
    N: int = 10                # 库存上限
    lam: float = 4.0           # 需求泊松均值
    p: tuple = (0.10, 0.35)    # 各年龄单件变质概率，递增
    c: float = 1.0             # 单位订货成本
    h: float = 1.0             # 单位期末持有成本
    b: float = 8.0             # 单位缺货成本
    v: float = 5.0             # 单位变质损失
    T: int = 12                # 有限期
    alpha: float = 0.0         # CVaR 置信水平；0 表示风险中性（退化为期望）

    def norm_p(self):
        p = list(self.p)
        if len(p) < self.L:
            p = p + [p[-1]] * (self.L - len(p))
        return tuple(float(v) for v in p[: self.L])


def _binom_pmf(n, q):
    """Binomial(n, q) 的 pmf，返回长度 n+1 的 numpy 数组。"""
    if n <= 0:
        return np.array([1.0])
    if q <= 0:
        out = np.zeros(n + 1)
        out[0] = 1.0
        return out
    if q >= 1:
        out = np.zeros(n + 1)
        out[n] = 1.0
        return out
    ks = np.arange(n + 1)
    logc = np.array([math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                     for k in ks])
    logp = logc + ks * math.log(q) + (n - ks) * math.log(1 - q)
    out = np.exp(logp)
    return out / out.sum()


class PerishableMDP:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.p = cfg.norm_p()
        self.states = self._enum_states()
        self.index = {s: i for i, s in enumerate(self.states)}
        self.demand = self._demand_pmf()
        self._tcache = {}
        self._binom = {}

    # ---------- 状态 ----------
    def _enum_states(self):
        L, N = self.cfg.L, self.cfg.N
        states = []

        def rec(i, cur, rem):
            if i == L:
                states.append(tuple(cur))
                return
            if i == 0:
                rec(1, [0] + cur[1:], rem)  # x_1 固定为 0
                return
            for k in range(rem + 1):
                cur[i] = k
                rec(i + 1, cur, rem - k)
            cur[i] = 0

        rec(0, [0] * L, N)
        return states

    def initial(self):
        return tuple([0] * self.cfg.L)

    # ---------- 需求 ----------
    def _demand_pmf(self):
        cfg = self.cfg
        dmax = cfg.N + 10
        ks = np.arange(dmax + 1)
        logp = -cfg.lam + ks * math.log(cfg.lam) - np.array(
            [math.lgamma(k + 1) for k in ks])
        pmf = np.exp(logp)
        pmf = pmf[: dmax]  # 0..dmax-1
        pmf = np.clip(pmf, 0, None)
        tail = max(0.0, 1.0 - pmf.sum())
        pmf = np.append(pmf, tail)  # dmax 吸收尾部
        return pmf / pmf.sum()

    def _bpmf(self, n, q):
        key = (n, round(q, 5))
        if key not in self._binom:
            self._binom[key] = _binom_pmf(n, q)
        return self._binom[key]

    # ---------- 转移 ----------
    def _spoilage_joint(self, remain):
        """给定需求后剩余 remain，返回 [(survivor_tuple, prob)]。"""
        L = self.cfg.L
        dist = {(): 1.0}
        for i in range(L):
            n = remain[i]
            if i == L - 1:
                opts = [(0, 1.0)]  # 到期全部离场
            else:
                pmf = self._bpmf(n, 1.0 - self.p[i])
                opts = [(s, float(pmf[s])) for s in range(n + 1) if pmf[s] > 0]
            nxt = {}
            for tup, pr in dist.items():
                for s, ps in opts:
                    key = tup + (s,)
                    nxt[key] = nxt.get(key, 0.0) + pr * ps
            dist = nxt
        return list(dist.items())

    @staticmethod
    def _consume_fifo(a, demand, L):
        remain = list(a)
        need = demand
        for i in range(L - 1, -1, -1):  # 先卖旧货
            if need <= 0:
                break
            take = min(remain[i], need)
            remain[i] -= take
            need -= take
        return remain, max(0, need)

    def trans(self, x, y):
        """返回 (期望单期成本, {next_state: prob})，带缓存。"""
        key = (x, y)
        if key in self._tcache:
            return self._tcache[key]
        cfg = self.cfg
        L = cfg.L
        a = list(x)
        a[0] += y
        exp_cost = cfg.c * y
        dist = {}
        for d, pd in enumerate(self.demand):
            if pd <= 0:
                continue
            remain, shortage = self._consume_fifo(a, d, L)
            exp_cost += pd * cfg.b * shortage
            for s_tup, ps in self._spoilage_joint(remain):
                prob = pd * ps
                spoiled = sum(remain[i] - s_tup[i] for i in range(L))
                ending = sum(s_tup)
                exp_cost += prob * (cfg.v * spoiled + cfg.h * ending)
                nxt = (0,) + tuple(s_tup[:-1])
                dist[nxt] = dist.get(nxt, 0.0) + prob
        out = (exp_cost, dist)
        self._tcache[key] = out
        return out

    def actions(self, x):
        return range(0, self.cfg.N - sum(x) + 1)

    def describe(self):
        cfg = self.cfg
        return {
            "L": cfg.L, "N": cfg.N, "lam": cfg.lam, "p": list(self.p),
            "c": cfg.c, "h": cfg.h, "b": cfg.b, "v": cfg.v,
            "T": cfg.T, "alpha": cfg.alpha,
            "n_states": len(self.states),
            "demand_mean_effective": float(
                sum(d * p for d, p in enumerate(self.demand))),
        }
