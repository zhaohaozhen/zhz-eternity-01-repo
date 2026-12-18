# -*- coding: utf-8 -*-
"""Figures addressing the five limitations (fig9, fig10).

Run: python figures_limitations.py   (after analysis.py + limitations_analysis.py)
Output: figures/fig9_system_metrics.{pdf,png}, fig10_common_subjects.{pdf,png}
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "Noto Sans CJK SC",
    "font.size": 8.5,
    "axes.titlesize": 9.5,
    "axes.labelsize": 8.5,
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

C2 = "#1f4e8c"
C3 = "#c0504d"
CGRID = "#dddddd"


def savefig(name):
    for ext in ("pdf", "png"):
        plt.savefig(FIG / f"{name}.{ext}")
    plt.close()


sys = pd.read_csv(RES / "table_system_metrics.csv")
conf = pd.read_csv(RES / "table_confusion.csv")
bal = pd.read_csv(RES / "table_class_balance.csv")
gain = pd.read_csv(RES / "table_common_subjects.csv")
lmm = pd.read_csv(RES / "table_lmm_trend.csv")
sess = pd.read_csv(ROOT / "data" / "sessions.csv")

# =============================================================== fig 9
fig = plt.figure(figsize=(10, 6.6))
gs = fig.add_gridspec(2, 2, hspace=.38, wspace=.28)

# (a) four system metrics side by side for MI / ME
ax = fig.add_subplot(gs[0, :])
labels = ["准确率/%", "ITR\n(bit/min)", "宏平均F1\n(×100)", "最差类别召回\n(×100)",
          "误动作率/%\n(1−准确率)", "全程无误率/%\n(平滑, n=16)"]
keys = ["accuracy", "itr", "macro_f1", "worst_recall", "error_action_rate",
        "all_hit_ratio"]
scale = [1, 1, 100, 100, 1, 1]
x = np.arange(len(labels))
w = .34
for i, (task, color, off) in enumerate([("MI", C2, -w / 2), ("ME", C3, w / 2)]):
    vals = []
    for key, sc in zip(keys, scale):
        d = sys[(sys.task == task) & (sys.nclass == 2)][key].iloc[0] * sc
        vals.append(d)
    ax.bar(x + off, vals, w, label=f"{task} 二分类", color=color, alpha=.85)
ax.axhline(0, color="#333", lw=.6)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=7.5)
ax.set_ylabel("数值（注意各列量纲）")
ax.set_title("a  同一配置下多类系统指标并列（会话2，微调模型，n=21）")
ax.legend(loc="upper center", ncol=2)
ax.grid(axis="y", color=CGRID, lw=.5)

# (b) ITR vs macro-F1 scatter for all four configurations
ax = fig.add_subplot(gs[1, 0])
for _, r in sys.iterrows():
    color = C2 if r.task == "MI" else C3
    marker = "o" if r.nclass == 2 else "s"
    ax.scatter(r.itr, r.macro_f1 * 100, s=70, color=color, marker=marker, zorder=3)
    ax.annotate(f"{r.task}{int(r.nclass)}", (r.itr, r.macro_f1 * 100),
                textcoords="offset points", xytext=(5, 3), fontsize=7.5)
ax.set_xlabel("ITR (bit/min)")
ax.set_ylabel("宏平均 F1 (×100)")
ax.set_title("b  信息率与类别级质量并不等价")
ax.grid(color=CGRID, lw=.5)

# (c) recall spread (class imbalance) 2 vs 3 class
ax = fig.add_subplot(gs[1, 1])
xs = np.arange(2)
for task, color, off in [("MI", C2, -.18), ("ME", C3, .18)]:
    v2 = sys[(sys.task == task) & (sys.nclass == 2)].recall_spread.iloc[0] * 100
    v3 = sys[(sys.task == task) & (sys.nclass == 3)].recall_spread.iloc[0] * 100
    ax.bar(xs + off, [v2, v3], .36, label=task, color=color, alpha=.85)
    ax.text(xs[0] + off, v2 + .8, f"{v2:.0f}", ha="center", fontsize=7)
    ax.text(xs[1] + off, v3 + .8, f"{v3:.0f}", ha="center", fontsize=7)
ax.set_xticks(xs)
ax.set_xticklabels(["二分类", "三分类"])
ax.set_ylabel("各类召回率极差 (pp)")
ax.set_title("c  三分类的类别不均衡显著扩大")
ax.legend(loc="upper left")
ax.grid(axis="y", color=CGRID, lw=.5)

savefig("fig9_system_metrics")

# =============================================================== fig 10
fig = plt.figure(figsize=(10, 5.6))
gs = fig.add_gridspec(1, 2, wspace=.3)

# (a) full-21 vs common-16 fine-tuning gain
ax = fig.add_subplot(gs[0, 0])
xs = np.arange(len(gain))
w = .36
for col, color, lab in [("gain_all", "#8a8f98", "全部 21 人"),
                        ("gain_common", C2, "共同 16 人")]:
    vals = gain[col].values
    lo = gain[col.replace("gain", "gain") + "_lo"].values if False else None
    err = np.abs(np.vstack([gain[col + "_lo"].values, gain[col + "_hi"].values])
                 - vals)
    ax.bar(xs + (-w / 2 if col == "gain_all" else w / 2), vals, w,
           yerr=err, color=color, alpha=.85, label=lab, capsize=3)
ax.set_xticks(xs)
ax.set_xticklabels([f"{r.task}\n{int(r.nclass)}分类" for r in gain.itertuples()],
                   fontsize=7.5)
ax.axhline(0, color="#333", lw=.6)
ax.set_ylabel("微调增益 / 百分点")
ax.set_title("a  微调增益：全样本 vs 学习曲线共同受试者")
ax.legend(loc="upper left")
ax.grid(axis="y", color=CGRID, lw=.5)

# (b) 5-session curves with LMM slopes
ax = fig.add_subplot(gs[0, 1])
colors = {("2", "Base"): "#8a8f98", ("2", "Fine-tuned"): C2,
          ("3", "Base"): "#c8a0a0", ("3", "Fine-tuned"): C3}
for _, r in lmm.iterrows():
    d = sess.copy()
    col = f"acc_{int(r.nclass)}_{'orig' if r.model == 'Base' else 'ft'}"
    m = d.groupby("session_num")[col].mean()
    c = colors[(str(int(r.nclass)), r.model)]
    ls = "-" if r.model == "Fine-tuned" else "--"
    ax.plot(m.index, m.values, ls, marker="o", ms=4, color=c,
            label=f"{int(r.nclass)}分类 {r.model} (β={r.slope_lmm:.2f})")
    # LMM fit line
    xx = np.array([1, 5])
    yy = r.s1 + r.slope_lmm * (xx - 1)
    ax.plot(xx, yy, ":", color=c, lw=1)
ax.set_xlabel("会话")
ax.set_ylabel("准确率 / %")
ax.set_title("b  五会话学习曲线（共同 16 人，混合效应模型）")
ax.legend(fontsize=6.5, loc="lower right")
ax.grid(color=CGRID, lw=.5)
ax.set_xticks([1, 2, 3, 4, 5])

savefig("fig10_common_subjects")

print("wrote fig9_system_metrics.{pdf,png}, fig10_common_subjects.{pdf,png}")
