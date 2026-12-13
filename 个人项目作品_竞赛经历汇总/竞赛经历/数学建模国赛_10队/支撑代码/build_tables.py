#!/usr/bin/env python3
"""只读授权 JSON 生成论文六表；逐值及四位格式核验后写入相对路径。"""
from pathlib import Path
from decimal import Decimal
import hashlib
import json
import re
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "final" / "paper_tables_1_6.json"
OUT = ROOT / "tables"
def main():
    raw = SOURCE.read_bytes()
    data = json.loads(raw)
    assert [t["table_number"] for t in data["tables"]] == list(range(1, 7))
    OUT.mkdir(exist_ok=True)
    checked = []
    for table in data["tables"]:
        number = table["table_number"]
        n = len(table["columns"])
        unit = r"$^{\circ}\mathrm{C}$" if table["field"] == "T" else r"$\mathrm{kg/kg}$"
        lines = ["% 自动生成；唯一数值源 ../final/paper_tables_1_6.json",
                 r"\begin{table}[H]", r"\centering\small",
                 r"\caption{" + table["title"] + "（" + unit + r"）}\label{tab:" + str(number) + "}",
                 r"\setlength{\tabcolsep}{" + ("4.3pt" if number == 6 else "8pt") + "}",
                 r"\begin{tabular}{" + "c" * (n + 1) + "}", r"\toprule"]
        if number < 6:
            lines += [r"\multirow{2}{*}{时间/" + table["time_unit"] + "} & "
                      + r"\multicolumn{5}{c}{到药材中心的距离/cm}\\",
                      r"\cmidrule(lr){2-6}", " & " + " & ".join(c["label"] for c in table["columns"]) + r"\\"]
        else:
            lines += [r"\multirow{2}{*}{时间/h} & \multicolumn{5}{c}{到药材中心的距离/cm} & \multirow{2}{*}{药材表面} & \multirow{2}{*}{半径/cm}\\",
                      r"\cmidrule(lr){2-6}", r" & 0 & 0.5 & 1 & 1.5 & 2 & &\\"]
        lines.append(r"\midrule")
        count = blank = 0
        expected_rows = []
        for row in table["rows"]:
            assert len(row["display_4dp"]) == len(row["values_4dp"]) == n
            time = row["time_display_4dp"]
            assert re.fullmatch(r"-?\d+\.\d{4}", time)
            assert Decimal(time) == Decimal(str(row["time_value_4dp"]))
            cells = [time]
            for display, value in zip(row["display_4dp"], row["values_4dp"]):
                if value is None:
                    assert display is None and number == 6
                    cells.append("")
                    blank += 1
                else:
                    assert re.fullmatch(r"-?\d+\.\d{4}", display)
                    assert Decimal(display) == Decimal(str(value))
                    cells.append(display)
                    count += 1
            line = " & ".join(cells) + r"\\"
            lines.append(line)
            expected_rows.append(line)
        lines += [r"\bottomrule", r"\end{tabular}"]
        if number >= 5:
            lines += [r"\par\vspace{2pt}\footnotesize 最后一行为严格终止时刻；显示值 $0.1500$ 不用于判定达标。"]
        if number == 6:
            lines += [r"空白表示 $r>R(t)$，不表示零含水率；表面列取真实 $\xi=1$ 节点。"]
        lines += [r"\end{table}", ""]
        path = OUT / f"table{number}.tex"
        text = "\n".join(lines)
        path.write_text(text, encoding="utf-8")
        # Generated strings are checked independently of any rounding operation.
        parsed = [line for line in text.splitlines() if re.match(r"^\d+\.\d{4} &", line)]
        assert parsed == expected_rows
        checked.append({"table": number, "rows": len(expected_rows), "numeric_values": count,
                        "time_values": len(expected_rows), "domain_blanks": blank,
                        "differences": 0, "file": f"tables/table{number}.tex",
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    result = {"status": "passed", "source": "../final/paper_tables_1_6.json",
              "source_sha256": hashlib.sha256(raw).hexdigest(), "tables": checked,
              "rounding": "直接使用原 JSON 的 display_4dp，不再舍入、不重算 PDE。"}
    (ROOT / "logs" / "table_validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
if __name__ == "__main__":
    main()
