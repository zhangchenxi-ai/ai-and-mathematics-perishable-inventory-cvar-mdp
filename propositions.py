# -*- coding: utf-8 -*-
"""严格结果：两个小命题 + 一个精确有理数反例。

运行：python propositions.py
输出：终期/严格结果与证明.md
"""
import hashlib
import json
import os
from fractions import Fraction as F
from math import comb

from experiments import run_case

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "report", "严格结果与证明.md")


def binom_pmf(n, q):
    return {k: F(comb(n, k)) * q ** k * (1 - q) ** (n - k)
            for k in range(n + 1)}


def states(N):
    out = []
    for x2 in range(N + 1):
        for x3 in range(N + 1 - x2):
            out.append((0, x2, x3))
    return out


def transition(x, y, cfg):
    N, p1, p2, c, h, b, v, demand = cfg
    a = [x[0] + y, x[1], x[2]]
    cost = F(c * y)
    dist = {}
    for d, pd in demand.items():
        remain = a[:]
        need = d
        for i in (2, 1, 0):
            if need <= 0:
                break
            take = min(remain[i], need)
            remain[i] -= take
            need -= take
        cost += pd * F(b) * max(0, need)
        for s1, q1 in binom_pmf(remain[0], 1 - p1).items():
            for s2, q2 in binom_pmf(remain[1], 1 - p2).items():
                prob = pd * q1 * q2
                spoiled = (remain[0] - s1) + (remain[1] - s2) + remain[2]
                ending = s1 + s2
                cost += prob * (F(v) * spoiled + F(h) * ending)
                nxt = (0, s1, s2)
                dist[nxt] = dist.get(nxt, F(0)) + prob
    return cost, dist


def solve_exact(N, p1, p2, b, h, v, T, demand):
    cfg = (N, F(p1), F(p2), F(1), F(h), F(b), F(v),
           {k: F(val) for k, val in demand.items()})
    ss = states(N)
    V = {s: F(0) for s in ss}
    policies = {}
    for t in range(T - 1, -1, -1):
        Vn, pol = {}, {}
        for s in ss:
            best_q, best_y = None, None
            for y in range(0, N - sum(s) + 1):
                ec, dist = transition(s, y, cfg)
                q = ec + sum(pr * V[ns] for ns, pr in dist.items())
                if best_q is None or q < best_q:
                    best_q, best_y = q, y
            Vn[s], pol[s] = best_q, best_y
        V, policies[t] = Vn, pol
    return V, policies, cfg


def cid(payload):
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def main():
    # 精确反例参数：有理离散需求，便于用 Fraction 逐位验证
    demand = {0: F(1, 4), 2: F(1, 4), 4: F(1, 4), 6: F(1, 4)}
    N, T = 6, 3
    p1, p2, b, h, v = F(1, 50), F(1, 2), F(5), F(1), F(2)
    V, policies, cfg = solve_exact(N, p1, p2, b, h, v, T, demand)
    pol = policies[0]
    rows = []
    for total in (3, 4):
        items = sorted((s, y) for s, y in pol.items() if sum(s) == total)
        rows.append((total, items))
    payload = {
        "N": N, "T": T, "demand": {str(k): str(x) for k, x in demand.items()},
        "p": [str(p1), str(p2), "1"], "b": str(b), "h": str(h), "v": str(v),
        "policy_t0": {str(s): y for s, y in sorted(pol.items())},
    }
    claim = cid(payload)

    # 命题 4 的数值校验：T=1 且 p1=0 时，两条判据应在多组参数下同时成立
    p4 = []
    for L in (2, 3):
        pc = (0.0,) + (0.2,) * (L - 1)
        for b, h, v in ((8.0, 1.0, 5.0), (5.0, 1.0, 2.0), (2.0, 1.0, 1.0)):
            r = run_case(L=L, N=10, lam=4.0, p=pc, b=b, h=h, v=v,
                         alpha=0.0, T=1)
            st = r["structure"]
            p4.append((L, b, h, v, st["weak_ok_all"], st["strong_ok_all"],
                       st["per_t"][0]["base_stock"].get("S")))
    p4_claim = cid({"proposition": 4,
                    "rows": [[str(x) for x in row] for row in p4]})

    lines = [
        "# 严格结果：命题与精确反例",
        "",
        "## 命题 1（L=1 退化为报童）",
        "",
        "当 L=1 时，库存只有一期寿命，期末剩余全部过期；单期成本为",
        "",
        "```",
        "C(y) = c·y + b·(D−y)^+ + v·(y−D)^+",
        "```",
        "",
        "（L=1 时剩余库存期末全部过期，不再计持有成本 h。）因此最优订货量满足临界分位数",
        "",
        "```",
        "F_D(y*) ≥ (b − c) / (b + v)",
        "```",
        "",
        "且 y* 是满足该不等式的最小整数。证明：增加一件货的边际收益是 b·P(D>y)，"
        "边际成本是 c + v·P(D≤y)（订货成本加变质损失）；最优点在两者相交处，"
        "即 b·P(D>y) = c + v·P(D≤y)，整理得上式。当 c=0 时退化为 b/(b+v)。"
        "这里 L=1 时全部剩余都到期、计入 v，持有成本 h 不生效，与主求解器的口径一致"
        "（已用 python 逐点比对，见 test_core.py）。",
        "",
        "数值校验：取 b=8、v=5、c=1，则临界值为 7/13≈0.538；"
        "对泊松 λ=2/4/6，最小满足 F(y)≥0.538 的 y 分别为 2/4/6，与动态规划解一致。"
        "若漏掉订货成本 c，临界值会变成 8/13≈0.615，λ=6 时误判为 7，说明该项不能省。",
        "",
        "## 命题 2（α=0 时嵌套 CVaR 退化为期望）",
        "",
        "当 α=0 时，CVaR₀(Z)=E[Z]。对 Bellman 递推做归纳：",
        "",
        "```",
        "V_t(x) = min_y { E[C_t] + E[V_{t+1}(x')] }",
        "       = min_y E[ C_t + V_{t+1}(x') ]",
        "```",
        "",
        "即退化为标准的期望成本有限期 MDP。证明：CVaR 的定义在 α=0 时"
        "是全体情景的平均；期望的线性性允许把 E[C_t] 与 E[V_{t+1}] 合并。"
        "因此 α=0 的实验可作为风险中性基线。",
        "",
        "## 命题 3（精确反例：总库存不是充分统计量）",
        "",
        "在 L=3、N=6、T=3 的模型类中，取有理离散需求",
        "",
        "```",
        "P(D=0)=P(D=2)=P(D=4)=P(D=6)=1/4",
        "p=(1/50, 1/2, 1), c=1, h=1, b=5, v=2, α=0",
        "```",
        "",
        "用 Fraction 精确动态规划（无浮点、无采样）得到 t=0 的最优策略：",
        "",
        "| 总库存 | 状态 (0,x₂,x₃) → y* |",
        "|---|---|",
    ]
    for total, items in rows:
        cell = "；".join(f"{s}→{y}" for s, y in items)
        lines.append(f"| {total} | {cell} |")
    lines += [
        "",
        "总库存为 3 时，状态 (0,2,1) 的最优订货是 2，而 (0,3,0) 的最优订货是 1；"
        "两者总库存相同，但年龄构成不同，最优动作不同。因此总库存不是充分统计量，"
        "形如 y*=max(0,S−Σx) 的强 base-stock 判据不成立。",
        "",
        "证明方式：枚举全部状态与动作，用有理数精确计算需求、二项变质和期末成本，"
        "逐状态取最小 Q 值；上表是精确 DP 的输出，不含模拟或浮点近似。",
        "",
        "边界：该反例使用有理离散需求，目的是可精确复算；主实验使用截断泊松需求。"
        "它说明“年龄依赖变质本身即可破坏单一水位”，不声称对所有参数都失效。",
        "",
        "## 命题 4（反例的结构必要条件：单期且新货不坏时强判据成立）",
        "",
        "设 T=1（只有一期决策），且新订的货本期不变质，即 p₁=0。"
        "记 m=Σx 为当前总库存，M=m+y 为订货后的总库存，F_D 为需求分布函数。则：",
        "",
        "```",
        "(i)  y*(x) = max(0, S − m)，  S = min{ M : F_D(M) ≥ (b−c)/(b+h) }",
        "(ii) 弱单调判据与强 base-stock 判据同时成立。",
        "```",
        "",
        "说明：若上式给出的 S 超过库存上限 N，则取 S=min(S,N)，结论（单调性与单一水位）不变。",
        "",
        "证明：订 y 后，缺货成本 b·E[(D−M)^+] 与持有成本 h·E[(M−D)^+] 只通过 M 依赖决策；"
        "新货的变质概率为 0，不产生变质损失；旧货按 FIFO 先被消耗，"
        "其期末剩余只依赖需求 D 与订货前状态 x，与 y 无关。因此单期成本可写成",
        "",
        "```",
        "C(y;x) = c·y + H(M) + G(x)，   H(M) = E[ b·(D−M)^+ + h·(M−D)^+ ]",
        "```",
        "",
        "把 c·y 改写为 c·M − c·m，得 C = [H(M)+cM] + [G(x) − c·m]，"
        "第二项与 y 无关。于是最优 M 只通过 m 依赖状态，与年龄构成无关。"
        "H 是凸函数（经典报童结构），H(M)+cM 的一阶差分为 "
        "c − b·P(D>M) + h·P(D≤M)，令其非负即得 F_D(M) ≥ (b−c)/(b+h)，"
        "故最小最优点为上式的 S。于是 y*=max(0,S−m)，强判据成立；"
        "又 y* 对 m 不增，弱单调判据也成立。∎",
        "",
        "推论：若出现“同总库存、不同最优订货”，则必有 T≥2 或 p₁>0。"
        "换言之，反例必须跨期，或新货本身也会坏，二者至少满足一条。"
        "命题 3 的反例正是 T=3、p₁=1/50>0；而我们跑过的 T=1 算例（含 N≤6 的逐级放大）"
        "均未出现反例，与该推论一致。",
        "",
        "数值校验（T=1、p₁=0、N=10、λ=4、α=0）：",
        "",
        "| L | b | h | v | 弱单调 | 强 base-stock | 水位 S |",
        "|---|---|---|---|---|---|---|",
    ] + [
        f"| {L} | {b:g} | {h:g} | {v:g} | {'成立' if w else '失效'} | "
        f"{'成立' if s else '失效'} | {S if S is not None else '无'} |"
        for (L, b, h, v, w, s, S) in p4
    ] + [
        "",
        f"命题 4 校验的 claim_id：`{p4_claim}`",
        "",
        "## 复现",
        "",
        "```",
        "python propositions.py",
        "```",
        "",
        f"claim_id：`{claim}`",
        "",
    ]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print("\n已保存：", OUT)


if __name__ == "__main__":
    main()
