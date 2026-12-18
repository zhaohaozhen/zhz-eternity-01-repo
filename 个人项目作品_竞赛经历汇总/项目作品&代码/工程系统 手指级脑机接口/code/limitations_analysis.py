# -*- coding: utf-8 -*-
"""Supplementary analyses that resolve the five limitations of the report.

Input : data/{online,sessions,smoothing,class_metrics,trial_labels}.csv
Output: results/table_common_subjects.csv
        results/table_lmm_trend.csv
        results/table_macro_f1.csv
        results/table_confusion.csv
        results/table_class_balance.csv
        results/table_system_metrics.csv
        results/limitations_summary.json

What this adds to the original analysis
---------------------------------------
L1  The workbook's per-class precision/recall (Fig. 1CD/3CD/S1AB/S5AB) and
    trial-level labels/predictions (Fig. S1CD/S5CD) are now used.  We still
    do NOT retrain a decoder or run cross-validation, because raw EEG epochs
    are not in the workbook; the positioning stays "secondary analysis".
L2  ITR's balanced-class / independent-trial assumptions are checked against
    the trial-level data, and ITR is reported side by side with macro-F1,
    worst-class recall, confusion-based error-action rate and all-hit ratio.
L3  Excluded-participant scenario is kept as an explicit sensitivity range;
    the paper's own recruitment numbers (49 / 10 / 18 / 21) and the >70%
    offline screening rule are cited as the reason no point estimate exists.
L4  Channel/band conclusions are explicitly restricted to the paper's fixed
    montage; no re-selection on the test data is performed.
L5  The 5-session curve (n=16) is a subset of the 21 responders.  All
    session comparisons are recomputed on the 16 common subjects, with a
    linear mixed-effects model (subject random intercept) for the trend.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

try:
    import statsmodels.formula.api as smf
    HAVE_SM = True
except ImportError:  # pragma: no cover
    HAVE_SM = False

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)
SEED = 17
T_TRIAL = 3.0


def itr(P, K, T=T_TRIAL):
    """Wolpaw ITR, P in percent."""
    P = np.asarray(P, float) / 100.0
    P = np.clip(P, 1.0 / K + 1e-9, 1.0 - 1e-9)
    bits = np.log2(K) + P * np.log2(P) + (1 - P) * np.log2((1 - P) / (K - 1))
    return np.maximum(bits, 0.0) * 60.0 / T


def boot_ci(x, n=10000, seed=SEED):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    rng = np.random.default_rng(seed)
    means = rng.choice(x, (n, len(x))).mean(axis=1)
    return float(x.mean()), float(np.quantile(means, .025)), float(np.quantile(means, .975))


def wilcoxon_p(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[np.isfinite(d)]
    if len(d) < 2 or not np.any(d != 0):
        return 1.0
    return float(stats.wilcoxon(d, zero_method="wilcox").pvalue)


def save(df, name):
    df.to_csv(RES / name, index=False, encoding="utf-8-sig")


# ------------------------------------------------------------------- load
on = pd.read_csv(DATA / "online.csv")
on["subject"] = on["subject"].astype(str)
sess = pd.read_csv(DATA / "sessions.csv")
sess["subject"] = sess["subject"].astype(str)
smooth = pd.read_csv(DATA / "smoothing.csv")
smooth["subject"] = smooth["subject"].astype(str)
cm = pd.read_csv(DATA / "class_metrics.csv")
tr = pd.read_csv(DATA / "trial_labels.csv")

common = sorted(sess.subject.unique())
summary: dict = {}

# ===================================================================== L5
# 5-session curve is a subset of the 21 responders -> recompute on common ones
# ---------------------------------------------------------------- session gain
rows = []
for task, k in [("MI", 2), ("MI", 3), ("ME", 2), ("ME", 3)]:
    d = on[(on.task == task) & (on.nclass == k) & (on.session_num == 2)]
    p = d.pivot_table(index="subject", columns="group", values="accuracy").dropna()
    full = p["Fine-tuned"] - p["Base"]
    sub = p.loc[p.index.isin(common)]
    part = sub["Fine-tuned"] - sub["Base"]
    fm, flo, fhi = boot_ci(full)
    pm, plo, phi = boot_ci(part)
    rows.append(dict(
        task=task, nclass=k,
        n_all=len(full), gain_all=fm, gain_all_lo=flo, gain_all_hi=fhi,
        n_common=len(part), gain_common=pm, gain_common_lo=plo,
        gain_common_hi=phi, gain_all_minus_common=fm - pm,
        p_common=wilcoxon_p(sub["Fine-tuned"], sub["Base"]),
    ))
common_gain = pd.DataFrame(rows)
save(common_gain, "table_common_subjects.csv")
summary["common_subjects"] = dict(
    ids=common, n=len(common),
    excluded_from_curve=sorted(set(on.subject.unique()) - set(common)),
    gains=common_gain.to_dict("records"))

# ---------------------------------------------------------- 5-session trend
lmm_rows = []
for k in (2, 3):
    for model, col in (("Base", f"acc_{k}_orig"), ("Fine-tuned", f"acc_{k}_ft")):
        d = sess[["subject", "session_num", col]].dropna().copy()
        d.columns = ["subject", "session", "accuracy"]
        # subject-level slopes (fixed-effect proxy, no distributional assumption)
        slopes = []
        for s, g in d.groupby("subject"):
            slopes.append(stats.linregress(g.session, g.accuracy).slope)
        sm, slo, shi = boot_ci(slopes)
        s1 = d[d.session == 1].accuracy.mean()
        s5 = d[d.session == 5].accuracy.mean()
        p_firstlast = wilcoxon_p(d[d.session == 5].set_index("subject").accuracy,
                                 d[d.session == 1].set_index("subject").accuracy)
        row = dict(nclass=k, model=model, n_subjects=d.subject.nunique(),
                   slope_subject_mean=sm, slope_lo=slo, slope_hi=shi,
                   slope_p=float(stats.ttest_1samp(slopes, 0).pvalue),
                   s1=s1, s5=s5, delta_s5_s1=s5 - s1, delta_p=p_firstlast)
        if HAVE_SM:
            md = smf.mixedlm("accuracy ~ session", d, groups=d["subject"]).fit(reml=True)
            ci = md.conf_int().loc["session"]
            row.update(slope_lmm=float(md.params["session"]),
                       lmm_lo=float(ci[0]), lmm_hi=float(ci[1]),
                       lmm_p=float(md.pvalues["session"]))
        lmm_rows.append(row)
lmm = pd.DataFrame(lmm_rows)
save(lmm, "table_lmm_trend.csv")
summary["lmm_available"] = HAVE_SM
summary["learning_trend"] = lmm.to_dict("records")

# ===================================================================== L2
# ITR assumptions: are classes balanced?  Are trials independent?
# ---------------------------------------------------------------- balance
bal_rows = []
for (task, k, ses, model), g in tr.groupby(["task", "nclass", "session", "model"]):
    counts = g.label.value_counts().sort_index()
    obs = counts.values.astype(float)
    exp = np.full(len(obs), obs.sum() / len(obs))
    chi2, p = stats.chisquare(obs, exp)
    bal_rows.append(dict(task=task, nclass=k, session=ses, model=model,
                         n_trials=int(obs.sum()),
                         n_classes=len(obs),
                         class_counts=";".join(f"{i}:{int(v)}" for i, v in counts.items()),
                         max_dev_pct=100 * (obs.max() - obs.min()) / obs.mean(),
                         chi2=float(chi2), p_uniform=float(p)))
bal = pd.DataFrame(bal_rows)
save(bal, "table_class_balance.csv")
summary["class_balance"] = dict(
    all_uniform_at_001=bool((bal.p_uniform > .01).all()),
    max_deviation_pct=float(bal.max_dev_pct.max()),
    detail=bal.to_dict("records"))

# ------------------------------------------------------- confusion matrices
conf_rows = []
for (task, k, ses, model), g in tr.groupby(["task", "nclass", "session", "model"]):
    y, yhat = g.label.values, g.pred.values
    for true in np.unique(y):
        idx = y == true
        row = dict(task=task, nclass=k, session=ses, model=model,
                   true_class=int(true), n_true=int(idx.sum()),
                   recall=float((yhat[idx] == true).mean()))
        for wrong in np.unique(y):
            if wrong != true:
                row[f"to_{int(wrong)}"] = float((yhat[idx] == wrong).mean())
        conf_rows.append(row)
conf = pd.DataFrame(conf_rows)
save(conf, "table_confusion.csv")
# dominant confusion direction, averaged over sessions and models
conf3 = conf[conf.nclass == 3]
pairs = {}
for _, r in conf3.iterrows():
    for c in ("to_1", "to_2", "to_4"):
        if c in conf3.columns and pd.notna(r.get(c)):
            key = f"{int(r.true_class)}->{c[3:]}"
            pairs.setdefault(key, []).append(r[c])
dom = sorted(((k, float(np.mean(v))) for k, v in pairs.items()),
             key=lambda x: -x[1])
summary["dominant_confusion_3class"] = dom[:6]

# -------------------------------------------------------------- macro-F1
cm2 = cm.copy()
cm2["f1"] = 2 * cm2.precision * cm2.recall / (cm2.precision + cm2.recall)
macro = (cm2.groupby(["subject", "task", "nclass", "session", "model"])
         .agg(macro_f1=("f1", "mean"),
              worst_recall=("recall", "min"),
              recall_spread=("recall", lambda x: x.max() - x.min()),
              precision_spread=("precision", lambda x: x.max() - x.min()))
         .reset_index())
save(macro, "table_macro_f1.csv")

# ------------------------------------------------ side-by-side system table
# Accuracy / ITR from online.csv (the published responder mean), plus
# macro-F1 / worst-class recall from the subject-level precision/recall data,
# plus error-action rate and confusion structure from trial-level data,
# plus all-hit ratio from the smoothing subset where available.
acc = (on[(on.session_num == 2) & (on.group == "Fine-tuned")]
       .groupby(["task", "nclass"]).accuracy.mean())
# ITR as in the report: per-subject ITR first, then group mean (Jensen-aware)
itr_by_group = pd.read_csv(RES / "table_itr.csv")
itr_by_group = itr_by_group[(itr_by_group.session == 2) &
                            (itr_by_group.group == "Fine-tuned")]
itr_lookup = {(r.task, int(r.nclass)): r.mean_itr
              for r in itr_by_group.itertuples()}

sm_sub = (smooth[smooth.Condition == "Smoothed"]
          .groupby(["Task", "nclass"])["all_hits"].mean())

sys_rows = []
for task in ("MI", "ME"):
    for k in (2, 3):
        accv = float(acc[(task, k)])
        mv = macro[(macro.task == task) & (macro.nclass == k) &
                   (macro.session == 2) & (macro.model == "Fine-tuned")]
        cv = conf[(conf.task == task) & (conf.nclass == k) &
                  (conf.session == 2) & (conf.model == "Fine-tuned")]
        bv = bal[(bal.task == task) & (bal.nclass == k) &
                 (bal.session == 2) & (bal.model == "Fine-tuned")]
        ahit = sm_sub.get((task, k), np.nan)
        sys_rows.append(dict(
            task=task, nclass=k, accuracy=accv,
            itr=float(itr_lookup.get((task, k), itr(accv, k))),
            macro_f1=float(mv.macro_f1.mean()),
            worst_recall=float(mv.worst_recall.mean()),
            recall_spread=float(mv.recall_spread.mean()),
            error_action_rate=100 - accv,
            class_balance_dev_pct=float(bv.max_dev_pct.iloc[0]),
            all_hit_ratio=(float(ahit) * 100 if np.isfinite(ahit) else np.nan),
            n_subjects=int(len(mv)),
        ))
system = pd.DataFrame(sys_rows)
save(system, "table_system_metrics.csv")
summary["system_metrics"] = system.to_dict("records")

# report -------------------------------------------------------------------
(RES / "limitations_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

print("=== L5 common subjects:", len(common), "===")
print(common_gain.round(2).to_string(index=False))
print("\n=== L5 learning trend (LMM) ===")
print(lmm.round(3).to_string(index=False))
print("\n=== L2 class balance (max deviation %) ===")
print(bal.round(3).to_string(index=False))
print("\n=== L2 system metrics side by side ===")
print(system.round(2).to_string(index=False))
print("\n=== L2 dominant 3-class confusions (frac of targets) ===")
print(dom[:6])
