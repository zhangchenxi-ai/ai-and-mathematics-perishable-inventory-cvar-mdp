# -*- coding: utf-8 -*-
"""批量实验：单配置求解 + 参数网格扫描，结果落 CSV。"""
import argparse
import csv
import os

from model import Config, PerishableMDP
from solver import solve
from structure import check_all

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def run_case(**kw):
    cfg = Config(**kw)
    mdp = PerishableMDP(cfg)
    res = solve(cfg, mdp)
    st = check_all(res, mdp)
    return {"cfg": cfg, "model": mdp, "result": res, "structure": st,
            "V0": res["V0"]}


def summarize_case(bundle):
    cfg = bundle["cfg"]
    st = bundle["structure"]
    return {
        "L": cfg.L, "N": cfg.N, "lam": cfg.lam,
        "p": "|".join(f"{v:.3f}" for v in bundle["model"].p),
        "b": cfg.b, "h": cfg.h, "v": cfg.v, "alpha": cfg.alpha,
        "V0": round(float(bundle["V0"]), 4),
        "weak_ok": int(st["weak_ok_all"]),
        "strong_ok": int(st["strong_ok_all"]),
    }


def sweep(alphas=(0.0, 0.5, 0.7, 0.9),
          p_curves=((0.02, 0.10, 0.30), (0.05, 0.20, 0.50)),
          bh_pairs=((8.0, 1.0), (5.0, 1.0)),
          vs=(2.0, 5.0), base=None, out="results/sweep.csv"):
    base = dict(base or {})
    base.setdefault("L", 2)
    base.setdefault("N", 10)
    base.setdefault("lam", 4.0)
    base.setdefault("T", 10)
    rows = []
    for pc in p_curves:
        for bh in bh_pairs:
            for v in vs:
                for a in alphas:
                    kw = dict(base, p=tuple(pc), b=bh[0], h=bh[1], v=v, alpha=a)
                    bundle = run_case(**kw)
                    rows.append(summarize_case(bundle))
    os.makedirs(RES, exist_ok=True)
    path = os.path.join(HERE, out) if not os.path.isabs(out) else out
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows, path


def main():
    ap = argparse.ArgumentParser(description="易腐库存 MDP 结构实验")
    ap.add_argument("--L", type=int, default=2)
    ap.add_argument("--N", type=int, default=10)
    ap.add_argument("--lam", type=float, default=4.0)
    ap.add_argument("--alpha", type=float, default=0.0)
    ap.add_argument("--T", type=int, default=10)
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--show", type=int, default=3, help="打印前几个状态策略")
    args = ap.parse_args()

    if args.sweep:
        rows, path = sweep()
        ok_w = sum(r["weak_ok"] for r in rows)
        ok_s = sum(r["strong_ok"] for r in rows)
        print(f"扫描 {len(rows)} 组：弱判据成立 {ok_w}，强 base-stock 成立 {ok_s}")
        print("结果写入", path)
        for r in rows[:6]:
            print(r)
        return

    pc = (0.02, 0.10, 0.30)[: args.L]
    bundle = run_case(L=args.L, N=args.N, lam=args.lam, p=pc,
                      alpha=args.alpha, T=args.T)
    cfg = bundle["cfg"]
    print("模型：", bundle["model"].describe())
    print(f"V0(空库存) = {bundle['V0']:.4f}")
    st = bundle["structure"]
    print("弱单调判据全部成立：", st["weak_ok_all"])
    print("强 base-stock 全部成立：", st["strong_ok_all"])
    for t, v in st["focus_t"].items():
        print(f"  t={t}: weak={v['weak']['ok']} "
              f"base_stock={v['base_stock']['ok']} S={v['base_stock'].get('S')}")
    pol = bundle["result"]["policies"][0]
    items = sorted(pol.items())[: args.show]
    print("t=0 前几个状态 y*：", [(list(s), y) for s, y in items])


if __name__ == "__main__":
    main()
