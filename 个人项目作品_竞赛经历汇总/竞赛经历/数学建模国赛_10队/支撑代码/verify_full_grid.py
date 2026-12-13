#!/usr/bin/env python3
"""Optional all-961-node audit against read-only production NPZ, no pickles.

This is stronger than the all-cell XLSX comparison. It is not needed to solve
or verify the four workbooks from the portable package alone.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from validate_results import sha

FILES = {"Q1": "Q1_1s.npz", "Q2": "Q2_first3h_1s.npz", "Q3": "Q3_60s.npz", "Q4": "Q4_60s.npz"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--production-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = {}
    for role, filename in FILES.items():
        family = "Q23" if role in ("Q2", "Q3") else role
        folder = args.run_dir/family
        times = np.load(folder/"t.npy", mmap_mode="r", allow_pickle=False)
        source = args.production_dir/filename
        before = sha(source)
        result = {"source_sha256": before, "fields": {}}
        with np.load(source, allow_pickle=False) as z:
            ix = np.searchsorted(times, z["t"])
            if not np.array_equal(times[ix], z["t"]):
                raise RuntimeError("Production time absent from fresh samples")
            result["samples"], result["nodes"] = len(ix), len(z["xi"])
            for field in ("T", "C", "radius", "cumulative_loss", "xi", "w"):
                actual = np.load(folder/(field+".npy"), mmap_mode="r", allow_pickle=False)
                expected = z[field]
                if field in ("xi", "w"):
                    diff = np.abs(actual-expected)
                    count, maximum, compared = int(np.count_nonzero(diff)), float(diff.max()), diff.size
                else:
                    count, maximum, compared = 0, 0., 0
                    for start in range(0, len(ix), 128):
                        sl = slice(start, start+128)
                        diff = np.abs(actual[ix[sl]]-expected[sl])
                        count += int(np.count_nonzero(diff))
                        maximum = max(maximum, float(diff.max()))
                        compared += diff.size
                result["fields"][field] = {"values_compared": compared, "different_values": count,
                                            "max_abs_difference": maximum, "exact": count == 0}
        if sha(source) != before:
            raise RuntimeError("Production source changed during read-only audit")
        result["source_unchanged_after_read"] = True
        records[role] = result
    passed = all(x["exact"] for r in records.values() for x in r["fields"].values())
    report = {"passed": passed, "method": "all 961 material nodes at every production output time, including root rows; exact binary64 comparison", "roles": records}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "T_C_values_compared": sum(r["fields"][f]["values_compared"] for r in records.values() for f in ("T", "C"))}))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
