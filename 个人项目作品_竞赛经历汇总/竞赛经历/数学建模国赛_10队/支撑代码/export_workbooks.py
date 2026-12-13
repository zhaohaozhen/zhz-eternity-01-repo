"""Template-faithful numerical export, adapted from export_results.py.

The provenance map records the original source SHA256. Numerical PDE constants
are intentional, not Excel formulas. No radial extrapolation or C clipping.
"""
from copy import copy
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import math

import numpy as np
from openpyxl import load_workbook
from openpyxl.comments import Comment

FIXED_CM = [k / 10 for k in range(21)]
FIXED_M = np.array([k / 1000 for k in range(21)], dtype=float)
NUMFMT = "0.0000"
FOUR = Decimal("0.0001")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def q4(value):
    require(math.isfinite(float(value)), "Cannot round nonfinite value")
    return float(Decimal(str(float(value))).quantize(FOUR, rounding=ROUND_HALF_UP))


def comment(text):
    c = Comment(text, "数值结果导出说明")
    c.width, c.height = 580, 290
    return c


def requested_times(role, strict):
    if role == "Q1":
        return np.arange(1801, dtype=float)
    if role == "Q2":
        return np.arange(10801, dtype=float)
    return np.unique(np.r_[np.arange(0, strict + .01, 60.), strict])


def interpolate(a, j, field, metres=FIXED_M):
    radius = float(a["radius"][j])
    x = np.asarray(metres, dtype=float)
    valid = (x >= 0) & (x <= radius)
    out = [None] * len(x)
    queries = x[valid] / radius
    require(np.all((queries >= 0) & (queries <= 1)), "Radial extrapolation")
    values = np.interp(queries, a["xi"], a[field][j])
    for k, value in zip(np.flatnonzero(valid), values):
        out[k] = float(value)
    return out


def workbook(output, inputs, role, a, root_info, run_id, code_hashes):
    """Expand the original ellipsis and export only actual requested time rows."""
    number = int(role[-1])
    times = requested_times(role, root_info["strict_end_time_s"])
    ix = np.searchsorted(a["t"], times)
    require(np.all(ix < len(a["t"])) and np.array_equal(a["t"][ix], times),
            "Requested time is missing from freshly solved arrays")
    wb = load_workbook(Path(inputs) / f"result{number}.xlsx")
    expected = ["温度", "水分浓度"] if number < 3 else ["Sheet1"]
    require(wb.sheetnames == expected, "Unexpected template sheet names")
    wb.properties.creator = "ClawsGO Science Agent"
    wb.properties.lastModifiedBy = "portable-drying-reproduction-v1"
    wb.properties.description = "Fresh N960/p2 BDF solution; relative provenance in source_provenance.json."
    details, compact = [], {"t": times, "radius": np.asarray(a["radius"][ix])}
    for ws in wb:
        field = "T" if ws.title == "温度" else "C"
        unit = "°C" if field == "T" else "kg/kg干物质（干基）"
        require(ws.max_row == 5 and ws.max_column == 6 and not list(ws.merged_cells),
                "Unexpected template layout")
        require([ws.cell(1, k).value for k in range(2, 6)] == [0, .1, .2, "…"],
                "Unexpected physical-distance header")
        terminal = ws["F1"].value
        require(terminal == ("药材表面" if role == "Q4" else 2), "Terminal header differs")
        require(not any(c.data_type in ("f", "e") for row in ws for c in row),
                "Formula/error in template")
        styles = {key: copy(ws[key]._style) for key in
                  ("A1", "A2", "B1", "C1", "D1", "F1", "B2", "F2")}
        for row in ws:
            for c in row:
                c.value = None
        ws["A1"] = "时间\\到药材中心的距离"
        ws["A1"]._style = styles["A1"]
        for k, cm in enumerate(FIXED_CM, start=2):
            c = ws.cell(1, k, cm)
            c._style = styles[("B1", "C1", "D1")[k-2]] if k <= 4 else styles["B1"]
            if role != "Q4" and k == 22:
                c._style = styles["F1"]
            c.comment = comment(f"固定物理距离r={cm:g}cm；xi=r/R(t)逐行分段线性插值，使用未舍入半径。单位{unit}；域外留真正空白。来源：inputs/result{number}.xlsx。")
        if role == "Q4":
            ws.cell(1, 23, terminal)._style = styles["F1"]
            ws.cell(1, 24, "药材半径/cm")._style = styles["F1"]
            ws.column_dimensions["W"].width = 12
            ws.column_dimensions["X"].width = 15
            ws["W1"].comment = comment("沿用模板真实表面列，F扩展到W；C(t,xi=1)，不是最外侧域内固定采样点。")
            ws["X1"].comment = comment("附件2分段线性时间插值半径，单位cm，禁止时间外推。域内判断使用未舍入半径，而非本列四位值。")
        ws["A1"].comment = comment(
            f"{role}；时间s，固定距离cm，数据{unit}。\n"
            "模板工作表名/标题/字体/对齐保留，展开省略号；加入t=0。Q1/Q2逐秒，Q3/Q4逐60s加严格终止秒。\n"
            "实际重新积分的PDE数值常量，不是Excel公式。Decimal(str(float)) ROUND_HALF_UP四位舍入，格式0.0000。\n"
            "阈值以未舍入961节点max C<0.15判定；root为相等，strict=ceil(root)+1。0.1500显示值不用于达标判定。\n"
            "4小时后环境保持50.165°C、0.04986 kg/kg；未计潜热/端面传输，不添加移动域对流或浓度稀释。\n"
            f"本次运行id：{run_id}\n复现源码哈希：{code_hashes['drying_model.py']}\n"
            "原源码哈希及来源见source_provenance.json；精确设置见production_settings.json。"
        )
        values = np.zeros((len(ix), 21), dtype=np.float64)
        valid = np.zeros((len(ix), 21), dtype=bool)
        blanks = 0
        for rownum, j in enumerate(ix, start=2):
            tc = ws.cell(rownum, 1, q4(a["t"][j]))
            tc._style, tc.number_format = styles["A2"], NUMFMT
            vals = interpolate(a, j, field)
            for k, value in enumerate(vals, start=2):
                c = ws.cell(rownum, k)
                c._style = styles["F2"] if k == 22 and role != "Q4" else styles["B2"]
                c.number_format = NUMFMT
                if value is None:
                    c.value = None
                    blanks += 1
                else:
                    c.value = q4(value)
                    values[rownum-2, k-2] = value
                    valid[rownum-2, k-2] = True
            if role == "Q4":
                ws.cell(rownum, 23, q4(a[field][j, -1]))._style = styles["F2"]
                ws.cell(rownum, 24, q4(float(a["radius"][j])*100))._style = styles["F2"]
                ws.cell(rownum, 23).number_format = ws.cell(rownum, 24).number_format = NUMFMT
        compact[field], compact[field+"_valid"] = values, valid
        compact[field+"_surface"] = np.asarray(a[field][ix, -1])
        ws["A2"].comment = comment("t=0为题给初始状态；模板示意起始时间不覆盖初值。")
        if role in ("Q3", "Q4"):
            root, strict = root_info["root_time_s"], root_info["strict_end_time_s"]
            cmax = float(a["C"][ix[-1]].max())
            note = f"root={root!r}s仅表示相等；strict=ceil(root)+1={strict!r}s；未舍入max C={cmax!r}，严格裕量={.15-cmax!r}>0。"
            ws.cell(len(ix)+1, 1).comment = ws.cell(len(ix)+1, 2).comment = comment(note)
        details.append({"sheet": ws.title, "data_rows": len(ix), "columns": ws.max_column,
                        "time_end_s": float(times[-1]), "out_of_domain_blank_cells": blanks})
    output = Path(output)
    wb.save(output / f"result{number}.xlsx")
    wb.close()
    np.savez_compressed(output / f"result{number}_unrounded.npz", **compact)
    return details
