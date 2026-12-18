# -*- coding: utf-8 -*-
"""System-level secondary analysis of the finger-level BCI dataset.

Input : ../data/{online,runs,sessions,smoothing,offline,channels,bands}.csv
Output: ../results/*.csv, ../results/summary.json

The source data are the per-participant summary values published with
Ding et al., Nat. Commun. 16:5401 (2025), doi:10.1038/s41467-025-61064-x.
Accuracy values in the workbook are percentages.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

SEED = 17
N_BOOT = 10000
T_TRIAL = 3.0  # seconds per online trial (paper: 3 s trial, feedback 1-3 s)


# ------------------------------------------------------------------ helpers
def itr(P, K, T=T_TRIAL):
    """Wolpaw information transfer rate, P in percent, K classes, T seconds.

    B = log2(K) + P log2(P) + (1-P) log2((1-P)/(K-1));  ITR = 60 B / T.
    """
    P = np.asarray(P, dtype=float) / 100.0
    P = np.clip(P, 1.0 / K + 1e-9, 1.0 - 1e-9)
    bits = np.log2(K) + P * np.log2(P) + (1 - P) * np.log2((1 - P) / (K - 1))
    return np.maximum(bits, 0.0) * 60.0 / T


def boot_ci(x, n=N_BOOT, seed=SEED):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    rng = np.random.default_rng(seed)
    means = rng.choice(x, (n, len(x))).mean(axis=1)
    return float(np.mean(x)), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def paired(a, b):
    """Paired comparison a-b; returns mean, CI, Wilcoxon p, counts."""
    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[np.isfinite(d)]
    mean, lo, hi = boot_ci(d)
    if len(d) and np.any(d != 0):
        p = float(stats.wilcoxon(d, zero_method="wilcox").pvalue)
    else:
        p = 1.0
    return dict(n=len(d), mean=mean, lo=lo, hi=hi, p=p,
                n_pos=int((d > 0).sum()), n_neg=int((d < 0).sum()),
                median=float(np.median(d)))


def bh_fdr(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * len(p) / (np.arange(len(p)) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty_like(q)
    out[order] = np.clip(q, 0, 1)
    return out


def save(df, name):
    df.to_csv(RES / name, index=False, encoding="utf-8-sig")


# ------------------------------------------------------------------ load
on = pd.read_csv(DATA / "online.csv")
on["subject"] = on["subject"].astype(str)
runs = pd.read_csv(DATA / "runs.csv")
runs["subject"] = runs["subject"].astype(str)
sessions = pd.read_csv(DATA / "sessions.csv")
sessions["subject"] = sessions["subject"].astype(str)
smooth = pd.read_csv(DATA / "smoothing.csv")
smooth["subject"] = smooth["subject"].astype(str)
offline = pd.read_csv(DATA / "offline.csv")
channels = pd.read_csv(DATA / "channels.csv")
channels["subject"] = channels["subject"].astype(str)
bands = pd.read_csv(DATA / "bands.csv")
bands["subject"] = bands["subject"].astype(str)

summary = {}

# ------------------------------------------------------------------ 1. accuracy
rows = []
for (task, k, s, g), d in on.groupby(["task", "nclass", "session_num", "group"]):
    x = d.accuracy.dropna()
    rows.append(dict(task=task, nclass=k, session=s, group=g, n=len(x),
                     mean=x.mean(), sd=x.std(), median=x.median(),
                     q1=x.quantile(.25), q3=x.quantile(.75),
                     min=x.min(), max=x.max(),
                     n_below_70=int((x < 70).sum()),
                     n_below_60=int((x < 60).sum())))
acc_table = pd.DataFrame(rows).sort_values(["task", "nclass", "session", "group"])
save(acc_table, "table_accuracy.csv")

headline = on[(on.task == "MI") & (on.nclass == 2) & (on.session_num == 2) &
              (on.group == "Fine-tuned")].accuracy
summary["headline_mi2_s2_ft"] = dict(n=len(headline), mean=float(headline.mean()),
                                     sd=float(headline.std()),
                                     min=float(headline.min()), max=float(headline.max()))

# ------------------------------------------------------------------ 2. ITR per subject
rows = []
for (task, k, s, g), d in on.groupby(["task", "nclass", "session_num", "group"]):
    x = d.accuracy.dropna()
    vals = itr(x, k)
    mean, lo, hi = boot_ci(vals)
    rows.append(dict(task=task, nclass=k, session=s, group=g, n=len(x),
                     mean_itr=mean, itr_lo=lo, itr_hi=hi,
                     itr_of_mean=float(itr(x.mean(), k)),
                     mean_acc=float(x.mean())))
itr_table = pd.DataFrame(rows).sort_values(["task", "nclass", "session", "group"])
save(itr_table, "table_itr.csv")

mi = on[(on.task == "MI") & (on.session_num == 2) & (on.group == "Fine-tuned")]
piv = mi.pivot_table(index="subject", columns="nclass", values="accuracy")
piv["itr2"] = itr(piv[2], 2)
piv["itr3"] = itr(piv[3], 3)
piv["delta_itr"] = piv["itr3"] - piv["itr2"]
piv["best_k"] = np.where(piv["delta_itr"] > 0, 3, 2)
subject_itr = piv.reset_index()[["subject", 2, 3, "itr2", "itr3", "delta_itr", "best_k"]]
subject_itr = subject_itr.rename(columns={2: "acc2", 3: "acc3"})
save(subject_itr, "table_subject_itr.csv")

comp = paired(piv["itr3"], piv["itr2"])
summary["itr_2v3_mi_s2_ft"] = dict(
    n=int(comp["n"]), mean_delta=comp["mean"], lo=comp["lo"], hi=comp["hi"],
    p=comp["p"], prefer_3=int((piv["delta_itr"] > 0).sum()),
    mean_itr2=float(piv["itr2"].mean()), mean_itr3=float(piv["itr3"].mean()))

# ------------------------------------------------------------------ 3. offline pairs
rows = []
for (task, method, pair), d in offline.groupby(["task", "method", "pair"]):
    k = pair.count("-") + 1
    x = d.accuracy.dropna()
    rows.append(dict(task=task, method=method, pair=pair, K=k, n=len(x),
                     mean_acc=x.mean(), sd=x.std(), mean_itr=float(itr(x, k).mean()),
                     itr_of_mean=float(itr(x.mean(), k))))
off_table = pd.DataFrame(rows)
off_table["best_in_k"] = False
for (task, method, k), idx in off_table.groupby(["task", "method", "K"]).groups.items():
    sub = off_table.loc[idx]
    off_table.loc[sub["mean_itr"].idxmax(), "best_in_k"] = True
save(off_table.sort_values(["task", "method", "K", "mean_itr"], ascending=[True, True, True, False]),
     "table_offline_pairs.csv")

# ------------------------------------------------------------------ 4. fine-tuning
rows = []
for (task, k, s), d in on.groupby(["task", "nclass", "session_num"]):
    p = d.pivot_table(index="subject", columns="group", values="accuracy")
    p = p.dropna()
    c = paired(p["Fine-tuned"], p["Base"])
    rows.append(dict(task=task, nclass=k, session=s, n=c["n"],
                     base_mean=p["Base"].mean(), ft_mean=p["Fine-tuned"].mean(),
                     delta=c["mean"], lo=c["lo"], hi=c["hi"], p=c["p"],
                     n_improved=c["n_pos"], n_worse=c["n_neg"], median=c["median"]))
ft_table = pd.DataFrame(rows)
save(ft_table, "table_finetune.csv")

# gain vs baseline (regression to the mean check)
gain_rows = []
for (task, k), d in on[on.session_num == 2].groupby(["task", "nclass"]):
    p = d.pivot_table(index="subject", columns="group", values="accuracy").dropna()
    delta = p["Fine-tuned"] - p["Base"]
    rho, pv = stats.spearmanr(p["Base"], delta)
    gain_rows.append(dict(task=task, nclass=k, rho=rho, p=pv,
                          slope=float(np.polyfit(p["Base"], delta, 1)[0])))
save(pd.DataFrame(gain_rows), "table_gain_vs_baseline.csv")

# ------------------------------------------------------------------ 5. channels
rows = []
for (task, model, ch), d in channels.groupby(["task", "model", "channels"]):
    x = d.accuracy.dropna()
    rows.append(dict(task=task, model=model, channels=int(ch), n=len(x),
                     mean=x.mean(), sd=x.std()))
ch_table = pd.DataFrame(rows)
# paired vs 128
rows = []
for (task, model), d in channels.groupby(["task", "model"]):
    p = d.pivot_table(index="subject", columns="channels", values="accuracy").dropna()
    ref = p[128]
    for ch in [64, 32, 21]:
        c = paired(p[ch], ref)
        rows.append(dict(task=task, model=model, channels=ch, n=c["n"],
                         mean=p[ch].mean(), ref_mean=ref.mean(),
                         delta=c["mean"], lo=c["lo"], hi=c["hi"], p=c["p"],
                         retention=100 * p[ch].mean() / ref.mean()))
ch_cmp = pd.DataFrame(rows)
ch_cmp["p_fdr"] = bh_fdr(ch_cmp["p"])
save(ch_table, "table_channels.csv")
save(ch_cmp, "table_channels_vs128.csv")

# ------------------------------------------------------------------ 6. bands
rows = []
for (task, model, band), d in bands.groupby(["task", "model", "band"]):
    x = d.accuracy.dropna()
    rows.append(dict(task=task, model=model, band=band, n=len(x),
                     mean=x.mean(), sd=x.std()))
band_table = pd.DataFrame(rows)
rows = []
for (task, model), d in bands.groupby(["task", "model"]):
    p = d.pivot_table(index="subject", columns="band", values="accuracy").dropna()
    ref = p["0.3-40 Hz"]
    for band in ["Alpha", "Beta", "Theta", "Delta"]:
        c = paired(p[band], ref)
        rows.append(dict(task=task, model=model, band=band, n=c["n"],
                         mean=p[band].mean(), ref_mean=ref.mean(),
                         delta=c["mean"], lo=c["lo"], hi=c["hi"], p=c["p"],
                         retention=100 * p[band].mean() / ref.mean()))
band_cmp = pd.DataFrame(rows)
band_cmp["p_fdr"] = bh_fdr(band_cmp["p"])
save(band_table, "table_bands.csv")
save(band_cmp, "table_bands_vs_broadband.csv")

# ------------------------------------------------------------------ 7. smoothing
sm = smooth.groupby(["Task", "subject", "Condition"])[["accuracy", "shifts", "all_hits"]].mean().reset_index()
rows = []
for task in ["ME", "MI"]:
    q = sm[sm.Task == task].pivot_table(index="subject", columns="Condition",
                                        values=["accuracy", "shifts", "all_hits"])
    for metric, label in [("accuracy", "accuracy"), ("shifts", "label_shifts"),
                          ("all_hits", "all_hit_ratio")]:
        c = paired(q[(metric, "Smoothed")], q[(metric, "Original")])
        rows.append(dict(task=task, metric=label, n=c["n"],
                         original=q[(metric, "Original")].mean(),
                         smoothed=q[(metric, "Smoothed")].mean(),
                         delta=c["mean"], lo=c["lo"], hi=c["hi"], p=c["p"],
                         n_improved=c["n_pos"], n_worse=c["n_neg"]))
sm_table = pd.DataFrame(rows)
save(sm_table, "table_smoothing.csv")

# ------------------------------------------------------------------ 8. sessions
rows = []
for k in [2, 3]:
    for model, col in [("Base", f"acc_{k}_orig"), ("Fine-tuned", f"acc_{k}_ft")]:
        for s, d in sessions.groupby("session_num"):
            rows.append(dict(nclass=k, model=model, session=int(s), n=len(d),
                             mean=d[col].mean(), sd=d[col].std()))
sess_table = pd.DataFrame(rows)
save(sess_table, "table_sessions.csv")

trend = []
for k in [2, 3]:
    for model, col in [("Base", f"acc_{k}_orig"), ("Fine-tuned", f"acc_{k}_ft")]:
        d = sessions.dropna(subset=[col])
        slope, intercept, r, p, se = stats.linregress(d.session_num, d[col])
        c = paired(d[d.session_num == 5][col].values,
                   d[d.session_num == 1][col].values)
        trend.append(dict(nclass=k, model=model, slope=slope, slope_p=p,
                          s1=d[d.session_num == 1][col].mean(),
                          s5=d[d.session_num == 5][col].mean(),
                          delta_s5_s1=c["mean"], delta_p=c["p"]))
save(pd.DataFrame(trend), "table_session_trend.csv")

# ------------------------------------------------------------------ 9. responder screening
head = float(headline.mean())
scen = []
for x in [50, 55, 60, 65, 70]:
    full39 = (21 * head + 18 * x) / 39
    full49 = (21 * head + 28 * x) / 49
    scen.append(dict(excluded_mean=x, n_evaluable=39, full39_mean=full39,
                     full39_itr=float(itr(full39, 2)),
                     n_enrolled=49, full49_mean=full49,
                     full49_itr=float(itr(full49, 2))))
scen = pd.DataFrame(scen)
save(scen, "table_screening.csv")
summary["screening"] = dict(included=21, excluded=18, withdrew=10,
                             evaluable=39, enrolled=49,
                             headline=head, scenario=scen.to_dict("records"))

# ------------------------------------------------------------------ 10. summary
summary["data"] = dict(n_subjects=int(on.subject.nunique()),
                       n_online_rows=int(len(on)),
                       n_offline_rows=int(len(offline)),
                       n_channel_rows=int(len(channels)),
                       n_band_rows=int(len(bands)))
summary["channels"] = dict(
    mi2_128=float(channels[(channels.task == "MI") & (channels.model == "EEGNET_2") & (channels.channels == 128)].accuracy.mean()),
    mi2_21=float(channels[(channels.task == "MI") & (channels.model == "EEGNET_2") & (channels.channels == 21)].accuracy.mean()),
    mi3_128=float(channels[(channels.task == "MI") & (channels.model == "EEGNET_3") & (channels.channels == 128)].accuracy.mean()),
    mi3_21=float(channels[(channels.task == "MI") & (channels.model == "EEGNET_3") & (channels.channels == 21)].accuracy.mean()))
summary["smoothing"] = sm_table.to_dict("records")
summary["finetune"] = ft_table.to_dict("records")
summary["bands"] = band_cmp.to_dict("records")
(RES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                  encoding="utf-8")

print(json.dumps({k: summary[k] for k in ["headline_mi2_s2_ft", "itr_2v3_mi_s2_ft",
                                          "channels", "data"]}, ensure_ascii=False, indent=2))
print("\nFine-tuning:\n", ft_table.round(2).to_string(index=False))
print("\nSmoothing:\n", sm_table.round(3).to_string(index=False))
print("\nChannels vs 128:\n", ch_cmp.round(2).to_string(index=False))
print("\nBands vs broadband:\n", band_cmp.round(2).to_string(index=False))
print("\nScreening:\n", scen.round(2).to_string(index=False))
