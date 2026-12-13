"""Strict cell-by-cell verification; reference data are read only AFTER solving."""
from pathlib import Path
import hashlib
import json
import math

import numpy as np
from openpyxl import load_workbook


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4194304), b""):
            h.update(block)
    return h.hexdigest()


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate(output, package, reference_dir=None):
    """No tolerance hides stored-value differences: all cells must match exactly.

    Compact reference numbers were independently read from the four final XLSX
    files. Optional reference_dir reopens those actual files as an extra check.
    JSON lists every difference; raw physical-sample differences are always given.
    """
    output, package = Path(output), Path(package)
    manifest = json.loads((package / "reference_manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["reference_artifacts_sha256"].items():
        if sha(package / name) != digest:
            raise RuntimeError("Reference artifact hash mismatch: " + name)
    differences, unrounded, sheets, total_numeric, total_blank = [], {}, [], 0, 0
    with np.load(package / "reference_cells.npz", allow_pickle=False) as reference:
        for filename, info in manifest["workbooks"].items():
            wb = load_workbook(output / filename, read_only=True, data_only=False)
            if wb.sheetnames != [s["name"] for s in info["sheets"]]:
                differences.append({"file": filename, "kind": "sheet_names"})
            actual_ref = (load_workbook(Path(reference_dir) / filename, read_only=True, data_only=False)
                          if reference_dir else None)
            if actual_ref and sha(Path(reference_dir) / filename) != info["original_sha256"]:
                raise RuntimeError("Original comparison workbook changed: " + filename)
            for spec in info["sheets"]:
                ws = wb[spec["name"]]
                key = spec["key"]
                vals, mask = reference[key+"_values"], reference[key+"_numeric"]
                texts = {tuple(x[:2]): x[2] for x in spec["text_cells"]}
                expected_shape = tuple(spec["shape"])
                if (ws.max_row, ws.max_column) != expected_shape:
                    differences.append({"file": filename, "sheet": ws.title, "kind": "shape",
                                        "actual": [ws.max_row, ws.max_column], "expected": list(expected_shape)})
                ref_rows = iter(actual_ref[ws.title].iter_rows()) if actual_ref else None
                numeric_count = blank_count = 0
                for r, row in enumerate(ws.iter_rows(max_row=expected_shape[0], max_col=expected_shape[1])):
                    rr = next(ref_rows) if ref_rows else None
                    for c, cell in enumerate(row):
                        value = cell.value
                        expected = float(vals[r, c]) if mask[r, c] else texts.get((r, c))
                        kind = None
                        if mask[r, c]:
                            numeric_count += 1
                            if not numeric(value) or not math.isfinite(float(value)) or value != expected:
                                kind = "numeric"
                        elif value != expected:
                            kind = "text_or_blank"
                        if expected is None:
                            blank_count += 1
                        if cell.data_type in ("f", "e"):
                            kind = "formula_or_error"
                        if r > 0 and cell.number_format != "0.0000":
                            kind = "number_format"
                        if rr and (value != rr[c].value or (r > 0 and cell.number_format != rr[c].number_format)):
                            kind = "direct_original_cell"
                        if kind:
                            differences.append({"file": filename, "sheet": ws.title,
                                                "cell": cell.coordinate, "kind": kind,
                                                "expected": expected, "actual": value})
                total_numeric += numeric_count
                total_blank += blank_count
                sheets.append({"file": filename, "sheet": ws.title, "shape": list(expected_shape),
                               "numeric_cells_checked": numeric_count, "blank_cells_checked": blank_count,
                               "text_cells_checked": len(texts)})
            wb.close()
            if actual_ref:
                actual_ref.close()
    with np.load(package / "reference_unrounded.npz", allow_pickle=False) as ref:
        for number in range(1, 5):
            name = f"result{number}"
            stats = {}
            with np.load(output / (name+"_unrounded.npz"), allow_pickle=False) as a:
                for field in a.files:
                    b = ref[name+"_"+field]
                    value = a[field]
                    if b.shape != value.shape:
                        stats[field] = {"shape_matches": False, "actual": list(value.shape), "expected": list(b.shape)}
                        continue
                    if field.endswith("_valid"):
                        stats[field] = {"shape_matches": True, "exact": bool(np.array_equal(value, b)),
                                        "different_values": int(np.count_nonzero(value != b))}
                    else:
                        valid = a[field+"_valid"] if field in ("T", "C") else np.ones(value.shape, dtype=bool)
                        diff = np.abs(value[valid]-b[valid])
                        stats[field] = {"shape_matches": True, "values_compared": int(diff.size),
                                        "exact": bool(np.array_equal(value[valid], b[valid])),
                                        "different_values": int(np.count_nonzero(diff)),
                                        "max_abs_difference": float(diff.max(initial=0)),
                                        "rms_difference": float(np.sqrt(np.mean(diff**2))) if diff.size else 0.}
            unrounded[name] = stats
    result = {"passed": not differences, "comparison": "exact stored values at every cell, including headers/blanks; all data cells use 0.0000",
              "timestamp_byte_identity_required": False, "numeric_cells_checked": total_numeric,
              "blank_cells_checked": total_blank, "sheets": sheets,
              "difference_count": len(differences), "differences": differences,
              "direct_original_workbook_comparison": reference_dir is not None,
              "unrounded_physical_samples": unrounded,
              "reference_manifest_sha256": sha(package / "reference_manifest.json")}
    return result
