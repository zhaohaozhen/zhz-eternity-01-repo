# -*- coding: utf-8 -*-
"""Robustness checks that quantify the limits of the group-level conclusions.

Questions answered
------------------
1. Is the "thumb-pinky" pair optimal for every individual, or only on average?
2. Does the 21-channel / Alpha-band "lossless" conclusion hold subject by subject?
3. How reliable is a single session as a measurement of a participant?
4. How low would the excluded participants have to score for the full cohort to
   fall to 70 % / 75 % / 80 %?
5. How sensitive is the ITR ranking to the trial-duration assumption?

Input : ../data/*.csv
Output: ../results/table_robustness.csv, ../results/robustness.json,
        ../figures/fig11_robustness.png/.pdf
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RES = ROOT / "results"
FIG = ROOT / "figures"

SEED = 17
N_BOOT = 10000
rng = np.random.default_rng(SEED)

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
C_MI, C_ME, C_BASE, C_FT = "#1f4e8c", "#c0504d", "#8a8f98", "#1f4e8c"
GRID = dict(color="#d9dce1", lw=0.6, zorder=0)


def boot_ci(x, n=N_BOOT):
    x = np.asarray(x, float)
    m = rng.choice(x, (n, len(x))).mean(axis=1)
    return float(x.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def wilson(k, n):
    lo, hi = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
    return 100 * lo, 100 * hi


rows = []
summary = {}

# ---------------------------------------------------------------- 1. pair individuality
off = pd.read_csv(DATA / "offline.csv")
off = off[(off.method == "EEGNet") & (off.pair.str.count("-") == 1)].copy()
off["subj"] = off.groupby(["task", "pair"]).cumcount() + 1
pair_stats = {}
for task in ["MI", "ME"]:
    p = off[off.task == task].pivot(index="subj", columns="pair", values="accuracy")
    best = p.idxmax(axis=1)
    margin = p["1-4"] - p.drop(columns=["1-4"]).max(axis=1)
    mean, lo, hi = boot_ci(margin)
    p_w = float(stats.wilcoxon(margin).pvalue)
    d24 = p["1-4"] - p["2-4"]
    m24, lo24, hi24 = boot_ci(d24)
    n_best = int((best == "1-4").sum())
    ci = wilson(n_best, len(best))
    pair_stats[task] = dict(
        best_counts=best.value_counts().to_dict(), n_thumb_pinky=n_best, n=len(best),
        thumb_pinky_share=100 * n_best / len(best), share_ci=list(ci),
        margin_mean=mean, margin_lo=lo, margin_hi=hi, margin_p=p_w,
        vs_2_4_mean=m24, vs_2_4_lo=lo24, vs_2_4_hi=hi24,
        vs_2_4_p=float(stats.wilcoxon(d24).pvalue),
        mean_gap=float(p["1-4"].mean() - p["2-4"].mean()))
    rows.append(dict(block="finger_pair", task=task, metric="individual_margin",
                     value=mean, lo=lo, hi=hi, p=p_w,
                     note=f"{n_best}/{len(best)} 人最优为 1-4"))
summary["pair"] = pair_stats

# ---------------------------------------------------------------- 2. channels / bands
ch = pd.read_csv(DATA / "channels.csv")
band = pd.read_csv(DATA / "bands.csv")
dev = {}
for model in ["EEGNET_2", "EEGNET_3"]:
    q = ch[(ch.task == "MI") & (ch.model == model)].pivot_table(
        index="subject", columns="channels", values="accuracy").dropna()
    d = q[21] - q[128]
    mean, lo, hi = boot_ci(d)
    dev[f"ch21_{model}"] = dict(mean=mean, lo=lo, hi=hi,
                                p=float(stats.wilcoxon(d).pvalue),
                                n_drop5=int((d < -5).sum()), n=len(d),
                                min=float(d.min()),
                                worst_subject=str(d.idxmin()))
    rows.append(dict(block="channel", task="MI", metric=f"{model}_21vs128",
                     value=mean, lo=lo, hi=hi, p=float(stats.wilcoxon(d).pvalue),
                     note=f"降幅>5pp: {int((d < -5).sum())}/{len(d)}"))
    qb = band[(band.task == "MI") & (band.model == model)].pivot_table(
        index="subject", columns="band", values="accuracy").dropna()
    db = qb["Alpha"] - qb["0.3-40 Hz"]
    mb, lob, hib = boot_ci(db)
    dev[f"alpha_{model}"] = dict(mean=mb, lo=lob, hi=hib,
                                 p=float(stats.wilcoxon(db).pvalue),
                                 n_drop5=int((db < -5).sum()), n=len(db),
                                 min=float(db.min()))
    rows.append(dict(block="band", task="MI", metric=f"{model}_alpha_vs_broad",
                     value=mb, lo=lob, hi=hib, p=float(stats.wilcoxon(db).pvalue),
                     note=f"降幅>5pp: {int((db < -5).sum())}/{len(db)}"))
summary["hardware"] = dev

# ---------------------------------------------------------------- 3. test-retest
on = pd.read_csv(DATA / "online.csv")
rel = {}
for k in [2, 3]:
    q = on[(on.task == "MI") & (on.nclass == k) & (on.group == "Fine-tuned")].pivot_table(
        index="subject", columns="session_num", values="accuracy").dropna()
    r, p = stats.pearsonr(q[1], q[2])
    rho, _ = stats.spearmanr(q[1], q[2])
    rel[f"mi{k}"] = dict(r=float(r), p=float(p), rho=float(rho),
                         mae=float(np.abs(q[1] - q[2]).mean()),
                         sd_diff=float((q[2] - q[1]).std()))
    rows.append(dict(block="reliability", task="MI", metric=f"s1_s2_r_k{k}",
                     value=float(r), lo=np.nan, hi=np.nan, p=float(p),
                     note=f"平均绝对变化 {np.abs(q[1] - q[2]).mean():.1f} pp"))
summary["reliability"] = rel

# ---------------------------------------------------------------- 4. screening break-even
head = 80.56547619047619
be = {}
for target in [70, 75, 80]:
    x = (target * 49 - 21 * head) / 28
    be[str(target)] = float(x)
    rows.append(dict(block="screening", task="MI", metric=f"break_even_{target}",
                     value=float(x), lo=np.nan, hi=np.nan, p=np.nan,
                     note="被排除者均值上限/下限"))
summary["break_even"] = be

# ---------------------------------------------------------------- 5. ITR time scaling
itr3 = {"mi2": 7.221691650110315, "mi3": 5.481067918357422}
scale = {str(T): {k: v * 3 / T for k, v in itr3.items()} for T in [2.5, 3, 4]}
summary["itr_time_scaling"] = scale
for T, v in scale.items():
    rows.append(dict(block="itr_time", task="MI", metric=f"T{T}_mi2",
                     value=v["mi2"], lo=np.nan, hi=np.nan, p=np.nan, note=""))

pd.DataFrame(rows).to_csv(RES / "table_robustness.csv", index=False, encoding="utf-8-sig")
(RES / "robustness.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                     encoding="utf-8")

# ---------------------------------------------------------------- figure
fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.45))

# (a) individual margin, MI
ax = axes[0]
p = off[off.task == "MI"].pivot(index="subj", columns="pair", values="accuracy")
margin = (p["1-4"] - p.drop(columns=["1-4"]).max(axis=1)).sort_values()
x = np.arange(len(margin))
cols = [C_MI if v > 0 else "#c9a227" for v in margin]
ax.bar(x, margin.values, color=cols, width=0.72)
ax.axhline(0, color="#333", lw=0.8)
ax.set_xticks([])
ax.set_ylabel("1-4 与个体最优其他组合之差 (pp)")
ax.set_title("(a) 拇指—小指并非人人最优")
ax.text(0.03, 0.95, f"优于其他组合：{(margin > 0).sum()}/{len(margin)} 人\n"
                    f"均值 {margin.mean():+.1f} pp，95%CI {pair_stats['MI']['margin_lo']:+.1f}～"
                    f"{pair_stats['MI']['margin_hi']:+.1f}",
        transform=ax.transAxes, va="top", fontsize=7.2)
ax.grid(axis="y", **GRID)
ax.set_axisbelow(True)

# (b) 21 vs 128 per subject
ax = axes[1]
for i, (model, col, lab) in enumerate([("EEGNET_2", C_MI, "二分类"), ("EEGNET_3", C_ME, "三分类")]):
    q = ch[(ch.task == "MI") & (ch.model == model)].pivot_table(
        index="subject", columns="channels", values="accuracy").dropna()
    d = (q[21] - q[128]).values
    jitter = rng.uniform(-0.09, 0.09, len(d))
    ax.scatter(np.full(len(d), i) + jitter, d, s=14, color=col, alpha=0.75,
               edgecolor="white", lw=0.4, zorder=3)
    ax.hlines(d.mean(), i - 0.25, i + 0.25, color="#333", lw=1.8, zorder=4)
ax.axhline(0, color="#333", lw=0.8)
ax.axhline(-5, color="#c0504d", lw=0.7, ls="--")
ax.text(1.42, -5.6, "−5 pp", fontsize=6.5, color="#c0504d", ha="right")
ax.set_xticks([0, 1])
ax.set_xticklabels(["二分类", "三分类"])
ax.set_ylabel("21 导 − 128 导 (pp)")
ax.set_title("(b) 通道缩减的个体代价")
ax.text(0.03, 0.05, f"二分类降幅>5pp：{dev['ch21_EEGNET_2']['n_drop5']}/21 人\n"
                    f"最差 {dev['ch21_EEGNET_2']['min']:.1f} pp",
        transform=ax.transAxes, va="bottom", fontsize=7.2)
ax.set_xlim(-0.5, 1.5)
ax.grid(axis="y", **GRID)
ax.set_axisbelow(True)

# (c) test-retest
ax = axes[2]
q = on[(on.task == "MI") & (on.nclass == 2) & (on.group == "Fine-tuned")].pivot_table(
    index="subject", columns="session_num", values="accuracy").dropna()
ax.scatter(q[1], q[2], s=20, color=C_FT, alpha=0.85, edgecolor="white", lw=0.5, zorder=3)
lim = [50, 102]
ax.plot(lim, lim, color="#999", lw=0.8, ls="--")
ax.set_xlim(*lim)
ax.set_ylim(*lim)
ax.set_xlabel("会话 1 准确率 (%)")
ax.set_ylabel("会话 2 准确率 (%)")
ax.set_title("(c) 单次测量的可信度")
ax.text(0.04, 0.95, f"r = {rel['mi2']['r']:.2f}\n平均绝对变化 {rel['mi2']['mae']:.1f} pp",
        transform=ax.transAxes, va="top", fontsize=7.2)
ax.grid(**GRID)
ax.set_axisbelow(True)

fig.tight_layout(w_pad=0.9)
fig.savefig(FIG / "fig11_robustness.pdf")
fig.savefig(FIG / "fig11_robustness.png", dpi=300)
plt.close(fig)

print(json.dumps(summary, ensure_ascii=False, indent=2))
print("\nrows:\n", pd.DataFrame(rows).round(3).to_string(index=False))
