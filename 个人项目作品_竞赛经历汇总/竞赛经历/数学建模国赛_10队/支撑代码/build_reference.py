#!/usr/bin/env python3
"""Build small verification-only references from original XLSX and production NPZ.

This maintenance utility is NOT a solve dependency. Run_reproduction reads the
references only after all three family integrations and four exports finish.
All source files are opened read-only; no history pickle is loaded.
"""
import argparse
from pathlib import Path
import json

import numpy as np
from openpyxl import load_workbook
from export_workbooks import requested_times, interpolate
from validate_results import sha, numeric


FILES = {1: "Q1_1s.npz", 2: "Q2_first3h_1s.npz", 3: "Q3_60s.npz", 4: "Q4_60s.npz"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final-dir", type=Path, required=True)
    parser.add_argument("--production-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    before, cells, raw = {}, {}, {}
    manifest = {"schema_version": 1, "workbooks": {}, "raw_sources": {},
                "purpose": "Verification only, never fed into integration or export",
                "compact_raw_definition": "Unrounded values at all Excel physical samples; false valid-mask entries contain zero storage fillers, NOT physical zero values"}
    for number, filename in FILES.items():
        name = f"result{number}.xlsx"
        original = args.final_dir/name
        before[str(original)] = sha(original)
        wb = load_workbook(original, read_only=True, data_only=False)
        specs = []
        for index, ws in enumerate(wb):
            key = f"result{number}_sheet{index}"
            shape = (ws.max_row, ws.max_column)
            values, mask, texts = np.zeros(shape), np.zeros(shape, dtype=bool), []
            for r, row in enumerate(ws.iter_rows()):
                for c, cell in enumerate(row):
                    if cell.data_type in ("f", "e"):
                        raise RuntimeError("Formula/error in original result")
                    if numeric(cell.value):
                        values[r, c], mask[r, c] = cell.value, True
                    elif cell.value is not None:
                        texts.append([r, c, cell.value])
            cells[key+"_values"], cells[key+"_numeric"] = values, mask
            specs.append({"name": ws.title, "key": key, "shape": list(shape), "text_cells": texts})
        wb.close()
        manifest["workbooks"][name] = {"original_sha256": sha(original), "sheets": specs}
        production = args.production_dir/filename
        before[str(production)] = sha(production)
        with np.load(production, allow_pickle=False) as source:
            a = {k: source[k] for k in ("t", "xi", "T", "C", "radius", "strict")}
        strict = float(a["strict"][0]) if a["strict"].size else None
        times = requested_times(f"Q{number}", strict)
        ix = np.searchsorted(a["t"], times)
        if not np.array_equal(a["t"][ix], times):
            raise RuntimeError("Reference sampling time not found")
        prefix = f"result{number}_"
        raw[prefix+"t"], raw[prefix+"radius"] = times, a["radius"][ix]
        for field in (("T", "C") if number < 3 else ("C",)):
            vals, valid = np.zeros((len(times), 21)), np.zeros((len(times), 21), dtype=bool)
            for row, j in enumerate(ix):
                for column, value in enumerate(interpolate(a, j, field)):
                    if value is not None:
                        vals[row, column], valid[row, column] = value, True
            raw[prefix+field], raw[prefix+field+"_valid"] = vals, valid
            raw[prefix+field+"_surface"] = a[field][ix, -1]
        manifest["raw_sources"][filename] = {"sha256": sha(production), "samples_selected": len(ix)}
        del a
    np.savez_compressed(args.output_dir/"reference_cells.npz", **cells)
    np.savez_compressed(args.output_dir/"reference_unrounded.npz", **raw)
    manifest["reference_artifacts_sha256"] = {name: sha(args.output_dir/name) for name in
                                             ("reference_cells.npz", "reference_unrounded.npz")}
    if not all(sha(path) == digest for path, digest in before.items()):
        raise RuntimeError("Read-only reference source changed")
    manifest["source_files_unchanged_after_read"] = True
    (args.output_dir/"reference_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "reference_bytes": sum((args.output_dir/n).stat().st_size
                     for n in ("reference_cells.npz", "reference_unrounded.npz", "reference_manifest.json"))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
