# -*- coding: utf-8 -*-
"""终期实验：强 base-stock 的失效区域、alpha 相变、精确反例族。

三个研究问题，对应三个子命令：

1. --region  失效区域：L=3 下扫描变质曲线陡度 × 缺货/变质损失 × alpha，
             统计强 base-stock 判据的成立率，定位失效区域；
2. --alpha   alpha 相变：固定 3 组典型参数，alpha 从 0 到 0.95 细扫，
             找出使强判据恢复成立的最小 alpha*；
3. --exact   精确反例族：用 Fraction 有理数动态规划，在 L=3 的小规模模型类中
             枚举多组参数，统计反例出现比例，并给出最小反例规模。

用法：
    python final_studies.py --all
输出：
    results/final_region.csv
    results/final_alpha.csv
    results/final_exact.csv
    results/final_summary.json
"""
import argparse
import csv
import json
import os
from fractions import Fraction as F
from math import comb

from experiments import run_case
from agent.research import claim_id

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")

P_CURVES = {
    "平缓": (0.01, 0.03, 0.08),
    "中等": (0.02, 0.10, 0.30),
    "陡峭": (0.02, 0.30, 0.80),
}


def _write_csv(name, rows):
    os.makedirs(RES, exist_ok=True)
    path = os.path.join(RES, name)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


# ---------------------------------------------------------------- 失效区域
def region(bh_pairs=((2.0, 1.0), (5.0, 1.0), (8.0, 1.0)),
           vs=(1.0, 2.0, 5.0), alphas=(0.0, 0.3, 0.6, 0.9)):
    rows = []
    for curve, pc in P_CURVES.items():
        for b, h in bh_pairs:
            for v in vs:
                for a in alphas:
                    bundle = run_case(L=3, N=10, lam=4.0, p=pc, b=b, h=h,
                                      v=v, alpha=a, T=8)
                    st = bundle["structure"]
                    S0 = st["per_t"][0]["base_stock"].get("S")
                    rows.append({
                        "curve": curve, "p": "|".join(f"{x:.2f}" for x in pc),
                        "b": b, "h": h, "v": v, "ratio_bv": round(b / v, 3),
                        "alpha": a, "V0": round(float(bundle["V0"]), 4),
                        "weak_ok": int(st["weak_ok_all"]),
                        "strong_ok": int(st["strong_ok_all"]),
                        "S_t0": "" if S0 is None else S0,
                    })
    path = _write_csv("final_region.csv", rows)
    summary = _summarize_region(rows)
    return path, rows, summary


def _summarize_region(rows):
    n = len(rows)
    weak = sum(r["weak_ok"] for r in rows)
    strong = sum(r["strong_ok"] for r in rows)
    by_alpha = {}
    for a in sorted({r["alpha"] for r in rows}):
        sub = [r for r in rows if r["alpha"] == a]
        by_alpha[str(a)] = {
            "n": len(sub),
            "strong_ok": sum(r["strong_ok"] for r in sub),
            "rate": round(sum(r["strong_ok"] for r in sub) / len(sub), 3),
        }
    by_curve = {}
    for c in P_CURVES:
        sub = [r for r in rows if r["curve"] == c]
        by_curve[c] = {
            "n": len(sub),
            "strong_ok": sum(r["strong_ok"] for r in sub),
            "rate": round(sum(r["strong_ok"] for r in sub) / len(sub), 3),
        }
    by_ratio = {}
    for lo, hi, name in ((0, 1, "b/v<1"), (1, 3, "1≤b/v<3"), (3, 99, "b/v≥3")):
        sub = [r for r in rows if lo <= r["ratio_bv"] < hi]
        if sub:
            by_ratio[name] = {
                "n": len(sub),
                "strong_ok": sum(r["strong_ok"] for r in sub),
                "rate": round(sum(r["strong_ok"] for r in sub) / len(sub), 3),
            }
    # 每组参数：alpha=0 与 alpha=0.9 是否成立，是否随 alpha 单调恢复
    per_cfg = {}
    for r in rows:
        key = (r["curve"], r["b"], r["v"])
        per_cfg.setdefault(key, {})[r["alpha"]] = r["strong_ok"]
    fail_at_0 = [k for k, d in per_cfg.items() if d.get(0.0) == 0]
    recover = [k for k in fail_at_0
               if any(per_cfg[k].get(a) == 1 for a in (0.3, 0.6, 0.9))]
    always = [k for k, d in per_cfg.items() if all(v == 1 for v in d.values())]
    never = [k for k, d in per_cfg.items() if all(v == 0 for v in d.values())]
    payload = {
        "n_cases": n, "weak_ok": weak, "strong_ok": strong,
        "by_alpha": by_alpha, "by_curve": by_curve, "by_ratio": by_ratio,
        "n_cfg": len(per_cfg),
        "n_fail_at_alpha0": len(fail_at_0),
        "n_recovered_by_alpha": len(recover),
        "n_always_strong": len(always),
        "n_never_strong": len(never),
        "fail_at_alpha0": [list(k) for k in fail_at_0],
        "never_strong": [list(k) for k in never],
    }
    payload["claim_id"] = claim_id(payload)
    return payload


# ---------------------------------------------------------------- alpha 相变
ALPHA_CFGS = [
    ("失效典型", (0.02, 0.10, 0.30), 5.0, 2.0),
    ("临界", (0.02, 0.10, 0.30), 8.0, 5.0),
    ("偏保守", (0.01, 0.03, 0.08), 8.0, 5.0),
]


def alpha_study(grid=None):
    grid = grid or [round(0.05 * i, 2) for i in range(20)]
    rows = []
    for name, pc, b, v in ALPHA_CFGS:
        for a in grid:
            bundle = run_case(L=3, N=10, lam=4.0, p=pc, b=b, h=1.0,
                              v=v, alpha=a, T=8)
            st = bundle["structure"]
            S0 = st["per_t"][0]["base_stock"].get("S")
            rows.append({
                "cfg": name, "p": "|".join(f"{x:.2f}" for x in pc),
                "b": b, "v": v, "alpha": a,
                "V0": round(float(bundle["V0"]), 4),
                "weak_ok": int(st["weak_ok_all"]),
                "strong_ok": int(st["strong_ok_all"]),
                "S_t0": "" if S0 is None else S0,
            })
    path = _write_csv("final_alpha.csv", rows)
    summary = {}
    for name, _, _, _ in ALPHA_CFGS:
        sub = [r for r in rows if r["cfg"] == name]
        strong_alphas = [r["alpha"] for r in sub if r["strong_ok"] == 1]
        fail_alphas = [r["alpha"] for r in sub if r["strong_ok"] == 0]
        summary[name] = {
            "n": len(sub),
            "weak_ok": sum(r["weak_ok"] for r in sub),
            "n_strong": len(strong_alphas),
            "first_alpha_strong": strong_alphas[0] if strong_alphas else None,
            "fail_alphas": fail_alphas,
            "V0_increase": round(sub[-1]["V0"] - sub[0]["V0"], 3),
            "S_alpha0": sub[0]["S_t0"],
            "S_alpha095": sub[-1]["S_t0"],
        }
    summary["claim_id"] = claim_id(summary)
    return path, rows, summary


# ---------------------------------------------------------------- 精确反例族
def _binom(n, q):
    return {k: F(comb(n, k)) * q ** k * (1 - q) ** (n - k) for k in range(n + 1)}


def _states3(N):
    return [(0, x2, x3) for x2 in range(N + 1) for x3 in range(N + 1 - x2)]


def _trans3(x, y, N, p1, p2, b, h, v, demand):
    a = [x[0] + y, x[1], x[2]]
    cost = F(y)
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
        cost += pd * b * max(0, need)
        for s1, q1 in _binom(remain[0], 1 - p1).items():
            for s2, q2 in _binom(remain[1], 1 - p2).items():
                prob = pd * q1 * q2
                spoiled = (remain[0] - s1) + (remain[1] - s2) + remain[2]
                cost += prob * (v * spoiled + h * (s1 + s2))
                nxt = (0, s1, s2)
                dist[nxt] = dist.get(nxt, F(0)) + prob
    return cost, dist


def exact_solve(N, T, p1, p2, b, h, v, demand):
    ss = _states3(N)
    V = {s: F(0) for s in ss}
    policies = {}
    for t in range(T - 1, -1, -1):
        Vn, pol = {}, {}
        for s in ss:
            best_q, best_y = None, None
            for y in range(0, N - sum(s) + 1):
                ec, dist = _trans3(s, y, N, p1, p2, b, h, v, demand)
                q = ec + sum(pr * V[ns] for ns, pr in dist.items())
                if best_q is None or q < best_q:
                    best_q, best_y = q, y
            Vn[s], pol[s] = best_q, best_y
        V, policies[t] = Vn, pol
    return V, policies


def _witness(pol):
    """找“同总库存、不同最优订货”的状态对，返回 (total, s1, y1, s2, y2)。"""
    groups = {}
    for s, y in pol.items():
        groups.setdefault(sum(s), []).append((s, y))
    for total in sorted(groups):
        items = groups[total]
        ys = {y for _, y in items}
        if len(ys) > 1:
            a = next(it for it in items if it[1] == min(ys))
            bb = next(it for it in items if it[1] == max(ys))
            return total, a[0], a[1], bb[0], bb[1]
    return None


DEMANDS = {
    "D4": {0: F(1, 4), 2: F(1, 4), 4: F(1, 4), 6: F(1, 4)},
    "D3": {0: F(1, 3), 1: F(1, 3), 3: F(1, 3)},
}
P_SETS = [("1/50,1/2", F(1, 50), F(1, 2)),
          ("1/10,1/2", F(1, 10), F(1, 2)),
          ("1/2,1/2", F(1, 2), F(1, 2)),
          ("1/5,4/5", F(1, 5), F(4, 5))]
BV_SETS = [(F(5), F(2)), (F(8), F(5)), (F(2), F(1))]


def exact_family(blocks=((6, 2), (6, 3))):
    rows = []
    for N, T in blocks:
        for dname, dem in DEMANDS.items():
            for pname, p1, p2 in P_SETS:
                for b, v in BV_SETS:
                    V, policies = exact_solve(N, T, p1, p2, b, F(1), v, dem)
                    pol = policies[0]
                    w = _witness(pol)
                    rows.append({
                        "demand": dname, "N": N, "T": T,
                        "p1": str(p1), "p2": str(p2),
                        "b": str(b), "h": "1", "v": str(v),
                        "n_states": len(_states3(N)),
                        "V0": str(V[(0, 0, 0)]),
                        "strong_ok": 0 if w else 1,
                        "witness": "" if not w else
                        f"总库存{w[0]}：{w[1]}→{w[2]}；{w[3]}→{w[4]}",
                    })
    path = _write_csv("final_exact.csv", rows)
    bad = [r for r in rows if r["strong_ok"] == 0]
    per_block = []
    for N, T in blocks:
        sub = [r for r in rows if r["N"] == N and r["T"] == T]
        per_block.append({
            "N": N, "T": T, "n_cases": len(sub),
            "n_violation": sum(r["strong_ok"] == 0 for r in sub),
            "rate_violation": round(sum(r["strong_ok"] == 0 for r in sub) / len(sub), 3),
        })
    payload = {
        "blocks": per_block,
        "n_cases": len(rows),
        "n_violation": len(bad),
        "rate_violation": round(len(bad) / len(rows), 3),
        "min_scale": _min_scale(),
        "examples": [r["witness"] for r in bad[:3]],
    }
    payload["claim_id"] = claim_id(payload)
    return path, rows, payload


def _min_scale():
    """固定反例参数，逐步放大 N 与 T，找首个出现反例的规模。"""
    out = []
    for T in (1, 2, 3):
        for N in (2, 3, 4, 5, 6):
            dem = DEMANDS["D4"]
            _, policies = exact_solve(N, T, F(1, 50), F(1, 2), F(5), F(1),
                                      F(2), dem)
            w = _witness(policies[0])
            if w:
                out.append({"N": N, "T": T, "found": True,
                            "witness": f"总库存{w[0]}：{w[1]}→{w[2]}；{w[3]}→{w[4]}"})
                break
            out.append({"N": N, "T": T, "found": False})
    return out


# ---------------------------------------------------------------- 大网格稳健性
GRID_P2 = ((0.05, 0.25), (0.10, 0.40), (0.02, 0.10))
GRID_P3 = ((0.02, 0.10, 0.30), (0.05, 0.25, 0.60))


def grid_study():
    rows = []
    for L, curves in ((2, GRID_P2), (3, GRID_P3)):
        for pc in curves:
            for lam in (2.0, 4.0, 6.0):
                for b in (2.0, 5.0, 8.0):
                    for v in (1.0, 2.0, 5.0):
                        for a in (0.0, 0.5, 0.9):
                            r = run_case(L=L, N=10, lam=lam, p=pc, b=b, h=1.0,
                                         v=v, alpha=a, T=8)
                            st = r["structure"]
                            rows.append({
                                "L": L, "lam": lam,
                                "p": "|".join(f"{x:.2f}" for x in pc),
                                "b": b, "v": v, "alpha": a,
                                "V0": round(float(r["V0"]), 4),
                                "weak_ok": int(st["weak_ok_all"]),
                                "strong_ok": int(st["strong_ok_all"]),
                            })
    path = _write_csv("final_grid.csv", rows)
    summary = {}
    for L in (2, 3):
        sub = [r for r in rows if r["L"] == L]
        summary[str(L)] = {
            "n": len(sub),
            "weak_ok": sum(r["weak_ok"] for r in sub),
            "strong_ok": sum(r["strong_ok"] for r in sub),
            "rate_strong": round(sum(r["strong_ok"] for r in sub) / len(sub), 3),
            "by_alpha": {
                str(a): round(sum(r["strong_ok"] for r in sub
                                  if r["alpha"] == a)
                              / max(1, sum(1 for r in sub if r["alpha"] == a)), 3)
                for a in (0.0, 0.5, 0.9)},
        }
    summary["claim_id"] = claim_id(summary)
    return path, rows, summary


# ---------------------------------------------------------------- 入口
def main():
    ap = argparse.ArgumentParser(description="终期实验：区域、相变、精确反例族")
    ap.add_argument("--region", action="store_true")
    ap.add_argument("--alpha", action="store_true")
    ap.add_argument("--exact", action="store_true")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    do_all = args.all or not (args.region or args.alpha or args.exact or args.grid)
    out = {}

    if args.region or do_all:
        path, rows, s = region()
        out["region"] = s
        print(f"[region] {len(rows)} 组 -> {path}")
        print("  弱单调成立 {}/{}；强 base-stock 成立 {}/{}".format(
            s["weak_ok"], s["n_cases"], s["strong_ok"], s["n_cases"]))
        print("  alpha=0 失效的配置 {}/{}，其中随 alpha 恢复 {} 个".format(
            s["n_fail_at_alpha0"], s["n_cfg"], s["n_recovered_by_alpha"]))

    if args.alpha or do_all:
        path, rows, s = alpha_study()
        out["alpha"] = s
        print(f"[alpha] {len(rows)} 组 -> {path}")
        for name, v in s.items():
            if name == "claim_id":
                continue
            print(f"  {name}: 首个强判据成立的 alpha={v['first_alpha_strong']}, "
                  f"V0 增幅={v['V0_increase']}")

    if args.exact or do_all:
        path, rows, s = exact_family()
        out["exact"] = s
        print(f"[exact] {len(rows)} 组 -> {path}")
        print("  合计反例 {}/{}（{:.1%}）".format(
            s["n_violation"], s["n_cases"], s["rate_violation"]))
        for blk in s["blocks"]:
            print("  N={} T={}: {}/{} 失效".format(
                blk["N"], blk["T"], blk["n_violation"], blk["n_cases"]))
        print("  最小反例规模：", s["min_scale"])
        print("  示例：", s["examples"])

    if args.grid or do_all:
        path, rows, s = grid_study()
        out["grid"] = s
        print(f"[grid] {len(rows)} 组 -> {path}")
        for L in ("2", "3"):
            v = s[L]
            print("  L={}: 弱单调 {}/{}，强判据 {}/{}".format(
                L, v["weak_ok"], v["n"], v["strong_ok"], v["n"]))

    os.makedirs(RES, exist_ok=True)
    sp = os.path.join(RES, "final_summary.json")
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("汇总：", sp)


if __name__ == "__main__":
    main()
