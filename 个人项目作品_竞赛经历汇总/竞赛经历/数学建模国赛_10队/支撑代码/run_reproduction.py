#!/usr/bin/env python3
"""Fresh, sequential N960/p2 reproduction; no history caches or project imports.

Run in this directory: python -B run_reproduction.py --run-id my-run
All large sampled arrays go to ../runtime/my-run by default, never this source tree.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shlex
import subprocess
import sys
import time

# Set before importing NumPy/SciPy; each family is a fresh separate process.
sys.dont_write_bytecode = True
ENV = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "20260911",
       "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
       "PYTHONWARNINGS": "default"}
os.environ.update(ENV)
ROOT = Path(__file__).resolve().parent
SOURCES = ["drying_model.py", "grid_and_root.py", "export_workbooks.py",
           "validate_results.py", "run_reproduction.py"]


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4194304), b""):
            h.update(block)
    return h.hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False)+"\n", encoding="utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def protected_hashes():
    names = SOURCES + ["production_settings.json", "source_provenance.json", "input_manifest.json"]
    names += list(read(ROOT/"input_manifest.json"))
    return {name: sha(ROOT/name) for name in names}


def preflight():
    import numpy as np
    import drying_model as dm
    for name, info in read(ROOT/"input_manifest.json").items():
        require(sha(ROOT/name) == info["sha256"], "Input hash mismatch: "+name)
    tables = dm.InputTables.load(ROOT/"inputs")
    require(tables.environment(14401.) == (50.165, .04986), "Environment continuation differs")
    try:
        tables.radius(dm.RADIUS_END+1)
    except ValueError:
        pass
    else:
        raise RuntimeError("Radius extrapolation guard failed")
    settings = read(ROOT/"production_settings.json")
    expected = {"N_intervals": 960, "surface_power": 2., "method": "BDF", "rtol": 1e-9,
                "atol_T": 1e-9, "atol_C": 1e-11, "atol_loss": 1e-11,
                "max_step_0_to_4h_s": 15., "max_step_after_4h_s": 150.}
    require(settings["common_settings"] == expected, "Production settings differ")
    return tables, settings


def sample(solution, root_info, folder):
    """Sample at identical physical times in blocks; disk arrays are runtime only."""
    import numpy as np
    from export_workbooks import requested_times
    case = solution.model.family
    roles = ["Q1"] if case == "Q1" else ["Q2", "Q3"] if case == "Q23" else ["Q4"]
    groups = [requested_times(role, root_info["strict_end_time_s"]) for role in roles]
    if root_info["root_time_s"] is not None:
        groups.append(np.array([root_info["root_time_s"]]))
    times = np.unique(np.concatenate(groups))
    n = solution.model.grid.n
    folder.mkdir()
    arrays = {field: np.lib.format.open_memmap(folder/(field+".npy"), mode="w+",
               dtype="float64", shape=(len(times), n)) for field in ("T", "C")}
    loss = np.empty(len(times))
    balance, minimum = 0., float("inf")
    for start in range(0, len(times), 128):
        sl = slice(start, min(start+128, len(times)))
        y = solution.evaluate(times[sl])
        require(np.isfinite(y).all() and y[:, n:2*n].min() >= 0,
                "Invalid dense state; no clipping allowed")
        arrays["T"][sl], arrays["C"][sl], loss[sl] = y[:, :n], y[:, n:2*n], y[:, -1]
        balance = max(balance, float(np.max(np.abs(y[:, n:2*n] @ solution.model.grid.w+y[:, -1]-2.55))))
        minimum = min(minimum, float(y[:, n:2*n].min()))
    require(balance < 1e-9, "Discrete dense water balance failed")
    for value in arrays.values():
        value.flush()
    arrays.update(t=times, xi=solution.model.grid.xi, w=solution.model.grid.w,
                  radius=solution.model.radius(times), cumulative_loss=loss)
    for field in ("t", "xi", "w", "radius", "cumulative_loss"):
        np.save(folder/(field+".npy"), arrays[field])
    return arrays, roles, {"samples": len(times), "nodes": n, "minimum_C": minimum,
                           "max_abs_discrete_water_balance": balance}


def worker(args):
    import numpy as np
    import scipy
    import openpyxl
    import drying_model as dm
    from grid_and_root import model_for, first_root
    from export_workbooks import workbook
    started = time.perf_counter()
    before = protected_hashes()
    tables, settings = preflight()
    family = args.family
    spec = settings["families"][family]
    model = model_for(dm, tables, family, 960, 2.)
    # Fixed integration ends are extracted from production metadata, NOT roots.
    solution = dm.integrate_case(model, fixed_end=spec["fixed_integration_end_s"])
    require(solution.end == spec["fixed_integration_end_s"], "Integration horizon differs")
    root_info = first_root(solution)
    folder = Path(args.runtime_dir)
    arrays, roles, diagnostics = sample(solution, root_info, folder/family)
    full_diagnostics = solution.diagnostics
    solve_seconds = solution.wall_seconds
    del solution
    gc.collect()
    dimensions = {}
    for role in roles:
        dimensions[role] = workbook(folder/"outputs", ROOT/"inputs", role, arrays,
                                    root_info, args.run_id, {n: before[n] for n in SOURCES})
    after = protected_hashes()
    require(before == after, "Input or source changed during worker")
    delta = None if root_info["root_time_s"] is None else root_info["root_time_s"]-spec["reference_root_time_s"]
    result = {"family": family, "fresh_initial_value_integration": True,
              "historical_cache_read": False, "fixed_integration_end_s": solution_end(spec),
              "production_output_end_s": 1800. if family == "Q1" else root_info["strict_end_time_s"],
              "root_info": root_info, "root_minus_reference_s": delta,
              "strict_matches_reference": root_info["strict_end_time_s"] == spec["reference_strict_end_time_s"],
              "sample_diagnostics": diagnostics, "solver_diagnostics": full_diagnostics,
              "solve_wall_seconds": solve_seconds, "worker_wall_seconds": time.perf_counter()-started,
              "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
              "peak_rss_method": "Linux getrusage(RUSAGE_SELF).ru_maxrss / 1024",
              "settings": settings["common_settings"], "workbook_sheets": dimensions,
              "versions": {"python": platform.python_version(), "numpy": np.__version__,
                           "scipy": scipy.__version__, "openpyxl": openpyxl.__version__},
              "protected_hashes_before": before, "protected_hashes_after": after}
    dump(folder/(family+"_run.json"), result)
    print(json.dumps({k: result[k] for k in ("family", "solve_wall_seconds", "peak_rss_mib", "root_minus_reference_s")}), flush=True)
    return 0


def solution_end(spec):
    return spec["fixed_integration_end_s"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("repro-%Y%m%dT%H%M%S"))
    parser.add_argument("--runtime-dir", default="../runtime")
    parser.add_argument("--reference-dir", help="Optional four original workbooks; read only during final comparison")
    parser.add_argument("--keep-runtime-arrays", action="store_true", help="Keep large arrays outside package for external checking")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--family", choices=("Q1", "Q23", "Q4"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_.-]+", args.run_id) is not None, "Unsafe run id")
    if args.worker:
        return worker(args)
    started, started_utc = time.perf_counter(), utc()
    before = protected_hashes()
    preflight()
    runtime = Path(args.runtime_dir).resolve()/args.run_id
    require(not runtime.is_relative_to(ROOT), "Runtime must be outside the portable package")
    require(not runtime.exists(), "Run directory already exists; use a new id (no silent reuse)")
    runtime.mkdir(parents=True)
    (runtime/"outputs").mkdir()
    runs = []
    for family in ("Q1", "Q23", "Q4"):
        argv = [sys.executable, "-B", "run_reproduction.py", "--worker", "--family", family,
                "--run-id", args.run_id, "--runtime-dir", os.path.relpath(runtime, ROOT)]
        t0 = time.perf_counter()
        with (runtime/(family+".stdout.txt")).open("wb") as out, (runtime/(family+".stderr.txt")).open("wb") as err:
            child = subprocess.run(argv, cwd=ROOT, env=os.environ.copy(), stdout=out, stderr=err)
        record = {"family": family, "argv": ["python", *argv[1:]], "cwd": ".",
                  "exit_code": child.returncode, "wall_seconds": time.perf_counter()-t0,
                  "stdout_sha256": sha(runtime/(family+".stdout.txt")),
                  "stderr_sha256": sha(runtime/(family+".stderr.txt")),
                  "stderr_bytes": (runtime/(family+".stderr.txt")).stat().st_size}
        runs.append(record)
        dump(runtime/"execution_records.json", runs)
        print(json.dumps(record, ensure_ascii=False), flush=True)
        if child.returncode:
            dump(runtime/"run_manifest.json", {"run_id": args.run_id, "status": "failed", "runs": runs,
                                              "engineering_auto_retry_count": 0})
            return child.returncode
    from validate_results import validate
    comparison = validate(runtime/"outputs", ROOT, args.reference_dir)
    dump(runtime/"reproduction_validation.json", comparison)
    families = {f: read(runtime/(f+"_run.json")) for f in ("Q1", "Q23", "Q4")}
    if not args.keep_runtime_arrays:
        import shutil
        for family in families:
            shutil.rmtree(runtime/family)
    after = protected_hashes()
    require(before == after, "Source or inputs changed during run")
    result = {"run_id": args.run_id, "status": "passed" if comparison["passed"] else "differences_found",
              "started_utc": started_utc, "finished_utc": utc(), "wall_seconds": time.perf_counter()-started,
              "command": shlex.join(["python", "-B", "run_reproduction.py", *sys.argv[1:]]), "cwd": ".",
              "family_order": ["Q1", "Q23", "Q4"], "runs": runs, "environment_overrides": ENV,
              "families": families, "inputs_and_sources_unchanged": before == after,
              "output_sha256": {p.name: sha(p) for p in sorted((runtime/"outputs").iterdir())},
              "validation_sha256": sha(runtime/"reproduction_validation.json"),
              "engineering_auto_retry_count": 0, "runtime_arrays_kept": args.keep_runtime_arrays,
              "limitations": ["Reproduction is not a new discretization/experimental validation.",
                              "Numerical cells are compared exactly, not XLSX timestamps/comments/ZIP bytes.",
                              "Root and raw differences are reported even if four-decimal cells agree."]}
    dump(runtime/"run_manifest.json", result)
    print(json.dumps({"run_id": args.run_id, "status": result["status"], "wall_seconds": result["wall_seconds"],
                      "cell_differences": comparison["difference_count"]}), flush=True)
    return 0 if comparison["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
