# -*- coding: utf-8 -*-
"""Extract tidy tables from the published Source Data of
Ding et al., Nat. Commun. 16:5401 (2025), doi:10.1038/s41467-025-61064-x.

The workbook is the publisher's "Source Data" file (MOESM9).  Each worksheet
is a figure panel; panels are laid out side by side, so every reader below
takes an explicit column range and a header row.

Run:  python prepare_data.py
Input : ../data/source_data.xlsx
Output: ../data/*.csv
"""
from pathlib import Path
import re

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
XLSX = DATA / "source_data.xlsx"


def panel(ws, c0, c1, header_row=1, data_start=2):
    """Return one side-by-side panel as a DataFrame with padded columns."""
    rows = list(ws.iter_rows(values_only=True))
    header = []
    for c in range(c0, c1):
        value = rows[header_row][c] if c < len(rows[header_row]) else None
        header.append(value if value not in (None, "") else f"col{c}")
    records = []
    for row in rows[data_start:]:
        row = list(row) + [None] * (c1 - len(row))
        if any(v not in (None, "") for v in row[c0:c1]):
            records.append(row[c0:c1])
    return pd.DataFrame(records, columns=header)


def numeric(df, columns):
    for col in columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def main():
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)

    # ---------------------------------------------------------------- online MI / ME
    online = []
    for sheet, task in (("Fig. 1AB,EF", "MI"), ("Fig. 3AB, EF", "ME")):
        ws = wb[sheet]
        for c0, c1, nclass in ((0, 7, 2), (8, 15, 3)):
            df = panel(ws, c0, c1)
            df = df.rename(columns={"class": "session_label"})
            df["task"] = task
            df["nclass"] = nclass
            online.append(df[["subject", "session_num", "session_label",
                              "nclass", "task", "group", "value"]])
    online = pd.concat(online, ignore_index=True)
    online = online.rename(columns={"value": "accuracy"})
    online = numeric(online, ["session_num", "nclass", "accuracy"])
    online = online.dropna(subset=["subject", "accuracy"])
    online["subject"] = online["subject"].astype(str)
    online.to_csv(DATA / "online.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- within-session runs
    ws = wb["Fig. 2"]
    runs = panel(ws, 4, 12)
    runs = runs.rename(columns={"maj_accuracy": "accuracy_majority"})
    runs = numeric(runs, ["session_num", "nclass", "accuracy", "accuracy_majority"])
    runs = runs.dropna(subset=["subject", "accuracy_majority"])
    runs["subject"] = runs["subject"].astype(str)
    runs.to_csv(DATA / "runs.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- five sessions
    ws = wb["Fig. 4"]
    sessions = pd.DataFrame(list(ws.iter_rows(values_only=True))[1:],
                            columns=[c.value for c in ws[1]])
    sessions = sessions.rename(columns={
        "2-Class Original": "acc_2_orig",
        "2-Class Finetuned": "acc_2_ft",
        "3-Class Original": "acc_3_orig",
        "3-Class Finetuned": "acc_3_ft",
    })
    sessions = numeric(sessions, ["session_num", "acc_2_orig", "acc_2_ft",
                                  "acc_3_orig", "acc_3_ft"])
    sessions = sessions.dropna(subset=["subject"])
    sessions.to_csv(DATA / "sessions.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- smoothing
    ws = wb["Fig. 5"]
    smooth = []
    for c0, c1 in ((0, 6), (7, 13)):
        df = panel(ws, c0, c1)
        smooth.append(df)
    smooth = pd.concat(smooth, ignore_index=True)
    smooth = numeric(smooth, ["Accuracy", "Shifts", "AllHits"])
    smooth = smooth.rename(columns={"Accuracy": "accuracy", "Shifts": "shifts",
                                    "AllHits": "all_hits", "Subject": "subject"})
    smooth = smooth.dropna(subset=["subject", "accuracy"])
    # Each subject has 16 rows per task: the first 8 belong to the 2-finger
    # paradigm and the last 8 to the 3-finger paradigm (verified against the
    # chance levels and the paper's Fig. 5 caption).
    smooth["row_idx"] = smooth.groupby(["Task", "subject"]).cumcount()
    smooth["nclass"] = np.where(smooth["row_idx"] < 8, 2, 3)
    smooth = smooth.drop(columns=["row_idx"])
    smooth.to_csv(DATA / "smoothing.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- offline pairs
    ws = wb["Fig. 6"]
    offline = []
    for c0, c1 in ((0, 4), (5, 9)):
        df = panel(ws, c0, c1)
        offline.append(df)
    offline = pd.concat(offline, ignore_index=True)
    offline = offline.rename(columns={"Accuracy": "accuracy", "Method": "method",
                                      "Pair": "pair", "task": "task"})
    offline = numeric(offline, ["accuracy"])
    offline = offline.dropna(subset=["accuracy", "pair"])
    offline["method"] = offline["method"].astype(str)
    offline["task"] = offline["task"].astype(str)
    offline.to_csv(DATA / "offline.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- channel subsets
    ws = wb["Fig. S16"]
    channels = []
    for c0, c1 in ((0, 4), (5, 9)):
        df = panel(ws, c0, c1)
        channels.append(df)
    channels = pd.concat(channels, ignore_index=True)
    channels = channels.rename(columns={"Accuracy": "accuracy", "Condition": "channels",
                                        "Model": "model", "Subject": "subject"})
    channels = numeric(channels, ["accuracy", "channels", "subject"])
    channels = channels.dropna(subset=["accuracy", "channels"])
    channels["model"] = channels["model"].astype(str)
    # panel D is ME, panel E is MI; recover the task from the panel order
    # (both panels have the same number of rows)
    n = len(channels) // 2
    channels["task"] = ["ME"] * n + ["MI"] * (len(channels) - n)
    channels.to_csv(DATA / "channels.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- frequency bands
    ws = wb["Fig. S14"]
    bands = []
    for c0, c1 in ((0, 5), (6, 11)):
        df = panel(ws, c0, c1)
        bands.append(df)
    bands = pd.concat(bands, ignore_index=True)
    bands = bands.rename(columns={"Accuracy": "accuracy", "Condition": "band",
                                  "Model": "model", "Subject": "subject", "Task": "task"})
    bands = numeric(bands, ["accuracy", "subject"])
    bands = bands.dropna(subset=["accuracy", "band"])
    bands["model"] = bands["model"].astype(str)
    bands["task"] = bands["task"].astype(str)
    bands.to_csv(DATA / "bands.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------- per-class precision / recall (new)
    ws = wb["Fig. 1CD, 3CD, S1AB, S5AB"]
    raw = list(ws.iter_rows(values_only=True))
    cols = ["subject", "task", "nclass", "class", "session", "model",
            "precision", "recall"]
    class_rows = []
    for c0, c1 in ((0, 8), (9, 17), (18, 26), (27, 35)):
        part = pd.DataFrame([r[c0:c1] for r in raw[1:]], columns=cols)
        part = part.dropna(subset=["subject", "precision", "recall"])
        class_rows.append(part)
    class_metrics = pd.concat(class_rows, ignore_index=True)
    class_metrics["nclass"] = numeric(class_metrics, ["nclass"])["nclass"].astype(int)
    for c in ("precision", "recall"):
        class_metrics[c] = pd.to_numeric(class_metrics[c], errors="coerce")
    class_metrics = class_metrics.dropna(subset=["precision", "recall"])
    class_metrics["session"] = class_metrics["session"].replace(
        {"Session1": 1, "Session2": 2})
    class_metrics.to_csv(DATA / "class_metrics.csv", index=False,
                         encoding="utf-8-sig")

    # ---------------------------------------- trial-level labels / preds (new)
    # Fig. S1CD (MI) / Fig. S5CD (ME): eight side-by-side condition panels,
    # each with a `labels` and a `preds` column.  Rows are pooled across the
    # 21 responders in blocks of 160 (2-class) / 240 (3-class) trials.
    trial_rows = []
    for sheet, task in (("Fig. S1CD", "MI"), ("Fig. S5CD", "ME")):
        ws = wb[sheet]
        arr = list(ws.iter_rows(values_only=True))
        for i in range(0, len(arr[0]), 3):
            cond = arr[0][i]
            if not cond:
                continue
            nclass = 2 if str(cond).startswith("2class") else 3
            session = 1 if "S1" in str(cond) else 2
            model = "Fine-tuned" if "Fine" in str(cond) else "Base"
            labels = pd.to_numeric(pd.Series([r[i] for r in arr[2:]]),
                                   errors="coerce")
            preds = pd.to_numeric(pd.Series([r[i + 1] for r in arr[2:]]),
                                  errors="coerce")
            d = pd.DataFrame({"label": labels, "pred": preds}).dropna()
            d["task"] = task
            d["nclass"] = nclass
            d["session"] = session
            d["model"] = model
            d["condition"] = cond
            # 21 responders, equal trials per subject (160 / 240)
            per_subject = 160 if nclass == 2 else 240
            d["subject_idx"] = np.repeat(np.arange(1, 22),
                                         per_subject)[:len(d)]
            trial_rows.append(d[["task", "nclass", "session", "model",
                                 "condition", "subject_idx", "label", "pred"]])
    trials = pd.concat(trial_rows, ignore_index=True)
    trials["label"] = trials["label"].astype(int)
    trials["pred"] = trials["pred"].astype(int)
    trials.to_csv(DATA / "trial_labels.csv", index=False,
                  encoding="utf-8-sig")

    # ---------------------------------------------------------------- report
    print("online:", online.shape, "| tasks:", online.task.unique().tolist())
    headline = (online[(online.task == "MI") & (online.session_num == 2) &
                       (online.group == "Fine-tuned")]
                .groupby("nclass")["accuracy"].mean().round(2))
    print("MI, session 2, fine-tuned (paper: 80.56 / 60.61):\n", headline)
    headline_me = (online[(online.task == "ME") & (online.session_num == 2) &
                          (online.group == "Fine-tuned")]
                   .groupby("nclass")["accuracy"].mean().round(2))
    print("ME, session 2, fine-tuned (paper: 81.10 / 60.12):\n", headline_me)
    print("channels:", channels.groupby(["task", "channels", "model"])["accuracy"]
          .mean().round(2).to_string())
    print("bands:", bands.groupby(["task", "band", "model"])["accuracy"]
          .mean().round(2).head(12).to_string())
    print("wrote:", sorted(p.name for p in DATA.glob("*.csv")))


if __name__ == "__main__":
    main()
