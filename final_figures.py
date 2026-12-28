# -*- coding: utf-8 -*-
"""终端报告图表：失效区域、alpha 相变、精确反例族。

读取 results/final_*.csv，输出到仓库根目录 figures/。

用法：python final_figures.py
"""
import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False

INK = "#2c3a52"
BLUE = "#6b8fbf"
ORANGE = "#c9773f"
GREEN = "#5b9b6f"
RED = "#c0504d"
GREY = "#8a97a8"


def _rows(name):
    with open(os.path.join(RES, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- 失效区域
def fig_region():
    rows = _rows("final_region.csv")
    alphas = sorted({float(r["alpha"]) for r in rows})
    counts = [sum(1 for r in rows if float(r["alpha"]) == a and r["strong_ok"] == "1")
              for a in alphas]
    totals = [sum(1 for r in rows if float(r["alpha"]) == a) for a in alphas]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.4), dpi=200,
                                   gridspec_kw={"width_ratios": [1, 1.45]})
    bars = ax1.bar([str(a) for a in alphas], counts, color=BLUE, width=0.55)
    for bar, c, t in zip(bars, counts, totals):
        ax1.text(bar.get_x() + bar.get_width() / 2, c + 0.5, f"{c}/{t}",
                 ha="center", va="bottom", fontsize=10, color=INK)
    ax1.set_ylim(0, max(totals) + 3)
    ax1.set_xlabel("CVaR 置信水平 α")
    ax1.set_ylabel("强 base-stock 成立组数")
    ax1.set_title("(a) 强判据成立组数随 α 变化", fontsize=11, color=INK)
    ax1.grid(axis="y", alpha=0.25)

    # alpha=0 时的 (变质曲线 × b/v) 通过表
    curves = ["平缓", "中等", "陡峭"]
    pairs = sorted({(float(r["b"]), float(r["v"])) for r in rows})
    grid = np.ones((len(curves), len(pairs)))
    for i, c in enumerate(curves):
        for j, (b, v) in enumerate(pairs):
            hit = [r for r in rows if r["curve"] == c and float(r["b"]) == b
                   and float(r["v"]) == v and float(r["alpha"]) == 0.0]
            grid[i, j] = int(hit[0]["strong_ok"]) if hit else 1
    ax2.imshow(grid, cmap=ListedColormap([RED, GREEN]),
               vmin=0, vmax=1, aspect="auto")
    ax2.set_xticks(range(len(pairs)))
    ax2.set_xticklabels([f"b={b:g}\nv={v:g}" for b, v in pairs], fontsize=8)
    ax2.set_yticks(range(len(curves)))
    ax2.set_yticklabels(curves, fontsize=10)
    for i in range(len(curves)):
        for j in range(len(pairs)):
            ax2.text(j, i, "成立" if grid[i, j] else "失效", ha="center",
                     va="center", fontsize=8.5,
                     color="white" if grid[i, j] else "white")
    ax2.set_title("(b) α=0 时各参数组合的强判据（L=3, N=10, T=8）",
                  fontsize=11, color=INK)
    ax2.set_xlabel("缺货成本 b 与变质损失 v")
    fig.tight_layout()
    p = os.path.join(OUT, "fig1_region.png")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- alpha 相变
def fig_alpha():
    rows = _rows("final_alpha.csv")
    cfgs = []
    for r in rows:
        if r["cfg"] not in cfgs:
            cfgs.append(r["cfg"])
    colors = {"失效典型": ORANGE, "临界": BLUE, "偏保守": GREEN}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.4), dpi=200)
    for c in cfgs:
        sub = [r for r in rows if r["cfg"] == c]
        xs = [float(r["alpha"]) for r in sub]
        ys = [float(r["V0"]) for r in sub]
        ax1.plot(xs, ys, "-o", ms=3.2, lw=1.9, color=colors.get(c, GREY),
                 label=c)
    ax1.set_xlabel("CVaR 置信水平 α")
    ax1.set_ylabel("期望总成本 V0")
    ax1.set_title("(a) 风险惩罚加强，V0 单调上升后饱和", fontsize=11, color=INK)
    ax1.grid(alpha=0.25)
    ax1.legend(frameon=False, fontsize=9)

    for c in cfgs:
        sub = [r for r in rows if r["cfg"] == c]
        xs, ys, bad = [], [], []
        for r in sub:
            if r["S_t0"] == "":
                bad.append(float(r["alpha"]))
                continue
            xs.append(float(r["alpha"]))
            ys.append(float(r["S_t0"]))
        ax2.step(xs, ys, where="post", lw=2, color=colors.get(c, GREY), label=c)
        for a in bad:
            ax2.axvline(a, color=RED, ls=":", lw=1.1, alpha=0.55)
            ax2.scatter([a], [6.12], marker="x", s=55, color=RED, zorder=5)
    ax2.set_ylim(4.7, 6.28)
    ax2.set_yticks([5, 6])
    ax2.set_xlabel("CVaR 置信水平 α")
    ax2.set_ylabel("t=0 补货水位 S")
    ax2.set_title("(b) 单一水位 S 随 α 下降，高 α 端重新失效", fontsize=11,
                  color=INK)
    ax2.grid(alpha=0.25)
    ax2.legend(frameon=False, fontsize=9, loc="center right")
    ax2.text(0.02, 0.05, "× 与竖虚线：该 α 下强判据失效", transform=ax2.transAxes,
             fontsize=8.5, color=RED)
    fig.tight_layout()
    p = os.path.join(OUT, "fig2_alpha.png")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- 精确反例族
def fig_exact():
    rows = _rows("final_exact.csv")
    blocks = sorted({(int(r["N"]), int(r["T"])) for r in rows})
    labels, totals, bads = [], [], []
    for N, T in blocks:
        sub = [r for r in rows if int(r["N"]) == N and int(r["T"]) == T]
        labels.append(f"N={N}, T={T}")
        totals.append(len(sub))
        bads.append(sum(1 for r in sub if r["strong_ok"] == "0"))

    fig, ax = plt.subplots(figsize=(6.6, 3.8), dpi=200)
    x = np.arange(len(labels))
    ax.bar(x, totals, color=BLUE, width=0.5, label="参数组合数")
    ax.bar(x, bads, color=RED, width=0.5, label="强判据失效")
    for i, (t, b) in enumerate(zip(totals, bads)):
        ax.text(i, t + 0.3, f"{b}/{t}", ha="center", fontsize=10, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(totals) + 3)
    ax.set_ylabel("组数")
    ax.set_title("有理数精确动态规划：反例并不孤立", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    p = os.path.join(OUT, "fig3_exact.png")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- 研究结构
def fig_structure():
    from matplotlib.patches import FancyBboxPatch

    stages = ["① 定题\n与判据", "② 提猜想", "③ 判定与\n反例",
              "④ 严格化", "⑤ 结论与\n边界"]
    rows = [("人", "#dbe7f3", "#6b8fbf", 3.55),
            ("智能体", "#fbe6d8", "#c9773f", 2.2),
            ("求解器", "#dcecdf", "#5b9b6f", 0.85)]
    cells = {
        (0, 0): "选定交集问题\n写出两条判据",
        (0, 1): "设定筛选标准\n可判定、答 Q2",
        (0, 2): "设计网格与 α\n判断可信度",
        (0, 3): "确认命题口径\n复核反例",
        (0, 4): "区分数值判定\n与定理",
        (1, 0): "梳理文献缺口",
        (1, 1): "读摘要\n提 5 条猜想",
        (1, 2): "调 9 个工具\n取真实数值",
        (1, 3): "给 claim_id\n记 failed_path",
        (1, 4): "按“结论—证据\n—边界”作答",
        (2, 0): "—", (2, 1): "—",
        (2, 2): "后向 DP\n嵌套 CVaR",
        (2, 3): "Fraction 精确 DP\n50 位复核",
        (2, 4): "CSV + claim_id\n证据链",
    }

    fig, ax = plt.subplots(figsize=(9.0, 5.2), dpi=220)
    ax.set_xlim(0, 9.0)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    x0, w, gap = 0.58, 1.5, 0.18
    for i, name in enumerate(stages):
        x = x0 + i * (w + gap)
        ax.text(x + w / 2, 4.88, name, ha="center", va="center",
                fontsize=10.5, color=INK, fontweight="bold")
    for i in range(len(stages) - 1):
        x = x0 + i * (w + gap) + w
        ax.annotate("", xy=(x + gap - 0.01, 4.7), xytext=(x + 0.01, 4.7),
                    arrowprops=dict(arrowstyle="-|>", color=GREY, lw=1.2))

    for ri, (name, fill, edge, y) in enumerate(rows):
        ax.text(0.24, y + 0.42, name, ha="center", va="center", fontsize=10.5,
                color=edge, fontweight="bold", rotation=90)
        for ci in range(len(stages)):
            x = x0 + ci * (w + gap)
            box = FancyBboxPatch((x, y), w, 0.85,
                                 boxstyle="round,pad=0.025,rounding_size=0.09",
                                 linewidth=1.1, edgecolor=edge, facecolor=fill)
            ax.add_patch(box)
            txt = cells[(ri, ci)]
            ax.text(x + w / 2, y + 0.425, txt, ha="center", va="center",
                    fontsize=9.5, color=INK, linespacing=1.45)

    for ci in range(len(stages) - 1):
        x = x0 + ci * (w + gap) + w
        ax.annotate("", xy=(x + gap - 0.02, 2.62), xytext=(x + 0.02, 2.62),
                    arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1.1,
                                    connectionstyle="arc3,rad=0.12"))
    ax.text(4.5, 0.5, "同一列：该阶段三方的动作；横向箭头：研究推进方向",
            ha="center", fontsize=9.2, color=GREY)
    fig.tight_layout()
    p = os.path.join(OUT, "fig0_structure.png")
    fig.savefig(p)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- PPT 结果总览
def fig_overview():
    """PPT 第 9 页：405 组大网格通过率 + 60 组 α 细扫相变。"""
    rows = _rows("final_grid.csv")
    Ls = ["2", "3"]
    alphas = sorted({float(r["alpha"]) for r in rows})
    rates = {}
    for L in Ls:
        sub = [r for r in rows if r["L"] == L]
        rates[L] = [
            100.0 * sum(1 for r in sub if float(r["alpha"]) == a
                        and r["strong_ok"] == "1")
            / max(1, sum(1 for r in sub if float(r["alpha"]) == a))
            for a in alphas
        ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.7, 3.3), dpi=220,
                                   gridspec_kw={"width_ratios": [1.0, 1.28]})
    x = np.arange(len(alphas))
    bw = 0.36
    b1 = ax1.bar(x - bw / 2, rates["2"], bw, color=BLUE,
                 label="L=2（243 组）")
    b2 = ax1.bar(x + bw / 2, rates["3"], bw, color=ORANGE,
                 label="L=3（162 组）")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.5,
                     f"{h:.1f}%", ha="center", va="bottom", fontsize=9,
                     color=INK)
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"α={a:g}" for a in alphas])
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("强 base-stock 成立比例")
    ax1.set_title("(a) 405 组大网格：通过率随 α 上升", fontsize=12, color=INK)
    ax1.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax1.grid(axis="y", alpha=0.25)
    ax1.text(0.98, 0.98, "弱单调 405/405 通过", transform=ax1.transAxes,
             ha="right", va="top", fontsize=8.5, color=GREEN)

    rows = _rows("final_alpha.csv")
    cfgs = []
    for r in rows:
        if r["cfg"] not in cfgs:
            cfgs.append(r["cfg"])
    colors = {"失效典型": ORANGE, "临界": BLUE, "偏保守": GREEN}
    for c in cfgs:
        sub = [r for r in rows if r["cfg"] == c]
        xs, ys, bad = [], [], []
        for r in sub:
            if r["S_t0"] == "":
                bad.append(float(r["alpha"]))
                continue
            xs.append(float(r["alpha"]))
            ys.append(float(r["S_t0"]))
        ax2.step(xs, ys, where="post", lw=2.2, color=colors.get(c, GREY),
                 label=c)
        for a in bad:
            ax2.axvline(a, color=RED, ls=":", lw=0.9, alpha=0.5)
            ax2.scatter([a], [6.16], marker="x", s=50, color=RED, zorder=5)
    ax2.set_ylim(4.7, 6.34)
    ax2.set_yticks([5, 6])
    ax2.set_xlabel("CVaR 置信水平 α")
    ax2.set_ylabel("t=0 补货水位 S")
    ax2.set_title("(b) 60 组 α 细扫：恢复与高 α 端再失效", fontsize=12, color=INK)
    ax2.grid(alpha=0.25)
    ax2.legend(frameon=False, fontsize=8.5, loc="center right")
    ax2.text(0.02, 0.04, "× 与竖虚线：该 α 下强判据失效", transform=ax2.transAxes,
             fontsize=8.5, color=RED)
    fig.tight_layout()
    p = os.path.join(OUT, "fig_ppt_overview.png")
    fig.savefig(p)
    plt.close(fig)
    return p


def main():
    for fn in (fig_structure, fig_region, fig_alpha, fig_exact, fig_overview):
        print("saved:", fn())


if __name__ == "__main__":
    main()
