# -*- coding: utf-8 -*-
"""Figures for the systems-level report.

Run: python figures.py   (after analysis.py)
Output: ../figures/fig1..fig8 .pdf/.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RES = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "Noto Sans CJK SC",
    "font.size": 9,
    "axes.titlesize": 9.5,
    "axes.labelsize": 9,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
    "legend.frameon": False,
    "figure.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.03,
    "pdf.fonttype": 42,
})

C_BASE = "#8a8f98"
C_FT = "#1f4e8c"
C_MI = "#1f4e8c"
C_ME = "#c0504d"
C_ACC = "#2e7d5b"
C_WARN = "#c0504d"
GRID = dict(color="#d9dce1", lw=0.6, zorder=0)


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png", dpi=300)
    plt.close(fig)


def panel_tag(ax, tag, x=-0.16, y=1.06):
    ax.text(x, y, tag, transform=ax.transAxes, fontsize=10, fontweight="bold",
            va="top", ha="left")


# =====================================================================  Fig 1
def fig1():
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4.0)
    ax.set_aspect("equal")
    ax.axis("off")

    boxes = [
        (0.10, "① 采集层", "128 导 EEG\n1024 Hz", "#e8eef7"),
        (2.05, "② 预处理", "0.3–40 Hz 滤波\n分段·去伪迹", "#e8eef7"),
        (4.00, "③ 时空解码", "EEGNet-8,2\n后四层微调", "#dce8f5"),
        (5.95, "④ 决策整形", "指数平滑\n投票·置信门控", "#dce8f5"),
        (7.90, "⑤ 执行层", "机械手\n五指分级动作", "#f7eee6"),
        (9.85, "⑥ 用户", "视觉与\n本体反馈", "#f7eee6"),
    ]
    w, h, y0 = 1.75, 1.15, 1.55
    for x, head, body, color in boxes:
        ax.add_patch(FancyBboxPatch((x, y0), w, h,
                                    boxstyle="round,pad=0.03,rounding_size=0.06",
                                    fc=color, ec="#4a5568", lw=0.9))
        ax.text(x + w / 2, y0 + h - 0.28, head, ha="center", va="center",
                fontsize=7.6, fontweight="bold")
        ax.text(x + w / 2, y0 + 0.36, body, ha="center", va="center",
                fontsize=6.8, linespacing=1.45, color="#333")

    def arrow(p0, p1, color="#4a5568", ls="-", lw=1.0):
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=9,
                                     color=color, lw=lw, linestyle=ls,
                                     shrinkA=0, shrinkB=0))

    for i in range(5):
        x_end = 0.10 + i * 1.95 + w
        arrow((x_end + 0.01, y0 + h / 2), (x_end + 0.19, y0 + h / 2))

    # co-adaptation loop: user -> acquisition, routed above the pipeline
    ytop = 3.35
    ax.plot([10.72, 10.72], [y0 + h + 0.02, ytop], color=C_WARN, lw=1.0, ls="--")
    ax.plot([10.72, 0.97], [ytop, ytop], color=C_WARN, lw=1.0, ls="--")
    arrow((0.97, ytop), (0.97, y0 + h + 0.02), color=C_WARN, ls="--")
    ax.text(6.0, ytop + 0.14, "共适应回路：用户学习调制策略，模型追踪脑电漂移",
            color=C_WARN, ha="center", va="bottom", fontsize=7.2)

    # calibration loop: decision log -> preprocessing
    ax.add_patch(FancyArrowPatch((6.82, y0 - 0.02), (3.3, y0 - 0.02),
                                 arrowstyle="-|>", mutation_scale=9, color="#6b7280",
                                 lw=0.9, linestyle=":", shrinkA=0, shrinkB=0,
                                 connectionstyle="arc3,rad=-0.32"))
    ax.text(7.0, 1.22, "误判日志 →\n阈值与模型再校准", color="#6b7280",
            fontsize=6.8, ha="left", va="center", linespacing=1.5)

    ax.add_patch(mpatches.Rectangle((0.1, 0.08), 11.8, 0.62, fc="#f4f5f7", ec="none"))
    ax.text(6.0, 0.39,
            "系统约束：误动作代价 ≫ 漏动作代价　|　校准预算 ≤ 10 min　|　"
            "可穿戴通道 ≤ 32　|　端到端延迟 ≤ 1 s",
            fontsize=6.9, va="center", ha="center", color="#333")
    save(fig, "fig1_system")


# =====================================================================  Fig 2
def fig2():
    on = pd.read_csv(DATA / "online.csv")
    d = on[on.session_num == 2]
    panels = [("MI", 2, "运动想象 · 二分类"), ("MI", 3, "运动想象 · 三分类"),
              ("ME", 2, "实际运动 · 二分类"), ("ME", 3, "实际运动 · 三分类")]
    fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.5), sharey=True)
    for ax, (task, k, title) in zip(axes, panels):
        q = d[(d.task == task) & (d.nclass == k)].pivot_table(
            index="subject", columns="group", values="accuracy").dropna()
        q = q.sort_values("Base")
        x0, x1 = 0, 1
        for i, (_, row) in enumerate(q.iterrows()):
            up = row["Fine-tuned"] >= row["Base"]
            ax.plot([x0, x1], [row["Base"], row["Fine-tuned"]],
                    color="#b9c6d8" if up else "#e3b5b3", lw=0.7, zorder=1)
            ax.scatter([x0], [row["Base"]], s=7, color=C_BASE, zorder=2, lw=0)
            ax.scatter([x1], [row["Fine-tuned"]], s=7,
                       color=C_FT if up else C_WARN, zorder=3, lw=0)
        ax.scatter([x0], [q["Base"].mean()], marker="_", s=400, color="#333", lw=2.2, zorder=4)
        ax.scatter([x1], [q["Fine-tuned"].mean()], marker="_", s=400, color="#333", lw=2.2, zorder=4)
        ax.axhline(100 / k, **GRID, ls="--")
        ax.set_xlim(-0.35, 1.35)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["基座", "微调"])
        delta = q["Fine-tuned"].mean() - q["Base"].mean()
        ax.set_title(f"{title}\n(Δ = {delta:+.1f} pp)", pad=4)
        ax.grid(axis="y", **GRID)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("在线准确率 (%)")
    axes[0].set_ylim(30, 102)
    fig.tight_layout(w_pad=0.6)
    save(fig, "fig2_finetune")


# =====================================================================  Fig 3
def fig3():
    s = pd.read_csv(RES / "table_subject_itr.csv")
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.9),
                             gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    lim = max(s.itr2.max(), s.itr3.max()) * 1.08
    ax.plot([0, lim], [0, lim], **GRID, ls="--")
    ax.scatter(s.itr2, s.itr3, s=26, color=C_MI, alpha=0.85, edgecolor="white", lw=0.6, zorder=3)
    for _, r in s.iterrows():
        if r.delta_itr > 0:
            ax.annotate(r.subject, (r.itr2, r.itr3), textcoords="offset points",
                        xytext=(4, 3), fontsize=6.5, color=C_WARN)
    ax.set_xlabel("二分类 ITR (bit/min)")
    ax.set_ylabel("三分类 ITR (bit/min)")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.grid(**GRID)
    ax.set_axisbelow(True)
    ax.text(0.04, 0.93, "对角线以上：三分类更优", transform=ax.transAxes,
            fontsize=7.2, color="#555")
    ax.text(0.05, 0.80, f"仅 {int((s.delta_itr > 0).sum())}/21 名受试者\n位于对角线上方",
            transform=ax.transAxes, fontsize=7.2, ha="left", color="#555")

    ax = axes[1]
    order = s.sort_values("itr2").reset_index(drop=True)
    y = np.arange(len(order))
    ax.barh(y - 0.2, order.itr2, height=0.38, color=C_MI, alpha=0.85, label="二分类")
    ax.barh(y + 0.2, order.itr3, height=0.38, color="#c9a227", alpha=0.9, label="三分类")
    ax.set_yticks(y)
    ax.set_yticklabels(order.subject, fontsize=6)
    ax.set_xlabel("ITR (bit/min)")
    ax.grid(axis="x", **GRID)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right")
    ax.set_ylim(-0.8, len(order) - 0.2)
    ax.set_xlim(0, order.itr2.max() * 1.12)
    fig.tight_layout(w_pad=1.2)
    save(fig, "fig3_itr")


# =====================================================================  Fig 4
def fig4():
    off = pd.read_csv(DATA / "offline.csv")
    off = off[off.method == "EEGNet"]
    pairs = ["1-2", "1-3", "1-4", "2-3", "2-4", "3-4"]
    labels = ["拇指", "食指", "中指", "小指"]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.75))
    for ax, task, title in zip(axes, ["MI", "ME"], ["运动想象", "实际运动"]):
        d = off[off.task == task].groupby("pair").accuracy.mean()
        M = np.full((4, 4), np.nan)
        for p in pairs:
            i, j = [int(v) - 1 for v in p.split("-")]
            M[i, j] = M[j, i] = d[p]
        im = ax.imshow(M, cmap="YlGnBu", vmin=50, vmax=80)
        for i in range(4):
            for j in range(4):
                if not np.isnan(M[i, j]):
                    ax.text(j, i, f"{M[i, j]:.1f}", ha="center", va="center",
                            fontsize=7.6, color="white" if M[i, j] > 70 else "#222")
        ax.set_xticks(range(4))
        ax.set_xticklabels(labels, rotation=35, ha="right")
        ax.set_yticks(range(4))
        ax.set_yticklabels(labels)
        ax.set_title(title)
        ax.set_xticks(np.arange(-0.5, 4, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 4, 1), minor=True)
        ax.grid(which="minor", color="white", lw=1.2)
        ax.tick_params(which="minor", length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
    cb = fig.colorbar(im, ax=axes, fraction=0.035, pad=0.02)
    cb.set_label("二指配对解码准确率 (%)", fontsize=8)
    cb.ax.tick_params(labelsize=7)
    save(fig, "fig4_pairs")


# =====================================================================  Fig 5
def fig5():
    ch = pd.read_csv(RES / "table_channels.csv")
    band = pd.read_csv(RES / "table_bands.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
    ax = axes[0]
    styles = {2: ("o", C_MI, "二分类"), 3: ("s", C_ME, "三分类")}
    for task, ls in (("MI", "-"), ("ME", "--")):
        for k, (mk, color, _) in styles.items():
            model = f"EEGNET_{k}"
            d = ch[(ch.task == task) & (ch.model == model)].sort_values("channels")
            ax.plot(d.channels, d["mean"], marker=mk, ls=ls, ms=4.5, lw=1.1,
                    color=color, alpha=1.0 if task == "MI" else 0.55,
                    mfc="white" if task == "ME" else color, label=f"{'MI' if task == 'MI' else 'ME'}-{'2' if k == 2 else '3'}")
    ax.set_xscale("log")
    ax.set_xticks([21, 32, 64, 128])
    ax.set_xticklabels(["21", "32", "64", "128"])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel("通道数")
    ax.set_ylabel("离线准确率 (%)")
    ax.set_title("通道缩减的代价")
    ax.legend(ncol=2, loc="upper right", fontsize=6.5, handlelength=1.4,
              columnspacing=0.9, handletextpad=0.4)
    ax.grid(**GRID)
    ax.set_axisbelow(True)
    ax.set_ylim(30, 88)

    ax = axes[1]
    order = ["0.3-40 Hz", "Alpha", "Beta", "Theta", "Delta"]
    names = ["宽带", "Alpha", "Beta", "Theta", "Delta"]
    width = 0.36
    for i, (task, color, lab) in enumerate([("MI", C_MI, "运动想象"), ("ME", C_ME, "实际运动")]):
        d = band[(band.task == task) & (band.model == "EEGNET_2")].set_index("band").loc[order]
        ax.bar(np.arange(5) + (i - 0.5) * width, d["mean"], width, color=color,
               alpha=0.85, label=lab)
    ax.set_xticks(range(5))
    ax.set_xticklabels(names)
    ax.set_ylabel("二分类准确率 (%)")
    ax.set_title("频带选择的代价")
    ax.set_ylim(40, 82)
    ax.legend(loc="upper right")
    ax.grid(axis="y", **GRID)
    ax.set_axisbelow(True)
    fig.tight_layout(w_pad=1.6)
    save(fig, "fig5_channels_bands")


# =====================================================================  Fig 6
def fig6():
    t = pd.read_csv(RES / "table_smoothing.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.35))
    items = [("accuracy", "在线准确率 (%)", 100, (0, 92)),
             ("label_shifts", "标签切换次数", 1, (0, 2.1)),
             ("all_hit_ratio", "全指全中比例 (%)", 100, (0, 65))]
    for ax, (metric, title, scale, ylim) in zip(axes, items):
        sub = t[t.metric == metric].set_index("task")
        x = np.arange(2)
        w = 0.36
        o = [sub.loc["MI", "original"] * scale, sub.loc["ME", "original"] * scale]
        sm = [sub.loc["MI", "smoothed"] * scale, sub.loc["ME", "smoothed"] * scale]
        b1 = ax.bar(x - w / 2, o, w, color="#b9c6d8", label="原始")
        b2 = ax.bar(x + w / 2, sm, w, color=C_FT, label="平滑")
        fmt = "{:.2f}" if scale == 100 else "{:.1f}"
        for bars in (b1, b2):
            for b in bars:
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(),
                        fmt.format(b.get_height()), ha="center", va="bottom", fontsize=6.4)
        ax.set_xticks(x)
        ax.set_xticklabels(["MI", "ME"])
        ax.set_title(title)
        ax.set_ylim(*ylim)
        ax.grid(axis="y", **GRID)
        ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.subplots_adjust(left=0.06, right=0.99, top=0.86, bottom=0.26, wspace=0.38)
    fig.legend(handles, labels, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.01))
    save(fig, "fig6_smoothing")


# =====================================================================  Fig 7
def fig7():
    s = pd.read_csv(RES / "table_sessions.csv")
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.5), sharey=True)
    for ax, k, title in zip(axes, [2, 3], ["二分类", "三分类"]):
        for model, color, lab, ls in [("Base", C_BASE, "基座模型", "--"),
                                      ("Fine-tuned", C_FT, "逐会话微调", "-")]:
            d = s[(s.nclass == k) & (s.model == model)].sort_values("session")
            ax.errorbar(d.session, d["mean"], yerr=d.sd / np.sqrt(d.n), fmt=ls,
                        marker="o", ms=4, lw=1.4, capsize=2.5, color=color, label=lab)
        ax.axhline(100 / k, **GRID, ls=":")
        ax.set_xticks([1, 2, 3, 4, 5])
        ax.set_xlabel("会话序号")
        ax.set_title(f"运动想象 · {title}")
        ax.grid(**GRID)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("准确率 (%)")
    axes[0].set_ylim(35, 92)
    axes[0].legend(loc="lower right")
    fig.tight_layout(w_pad=0.8)
    save(fig, "fig7_sessions")


# =====================================================================  Fig 8
def fig8():
    t = pd.read_csv(RES / "table_screening.csv")
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    ax.plot(t.excluded_mean, t.full39_mean, marker="o", color=C_FT, lw=1.5,
            label="39 名可评估者")
    ax.plot(t.excluded_mean, t.full49_mean, marker="s", color="#c9a227", lw=1.5,
            label="49 名入组者")
    ax.axhline(80.57, **GRID, ls="--")
    ax.text(50.2, 81.2, "已发表 80.6%（仅响应者）", fontsize=7, color="#555")
    ax.set_xlabel("被排除者假设平均准确率 (%)")
    ax.set_ylabel("全队列平均准确率 (%)")
    ax.set_ylim(55, 85)
    ax.grid(**GRID)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right")
    save(fig, "fig8_screening")


if __name__ == "__main__":
    fig1(); fig2(); fig3(); fig4(); fig5(); fig6(); fig7(); fig8()
    print("figures:", sorted(p.name for p in FIG.glob("*.pdf")))
