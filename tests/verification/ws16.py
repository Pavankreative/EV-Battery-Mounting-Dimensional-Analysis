"""WS-16 comparison of two WS-15 implementations with WS-13 and the public CAD."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "archive"
ISSUE = "8cea128f1a8807c02b66abe3e5a54ec007d3ce59306aa7d15da023c8d9081954"
COMPANION = "245557078a9747eba6477980b4bf4dba946e81bbf058c24c10f9caf6a567b4be"
WS14 = "2f9fbb25ff5c5201b5ae9454a4511b6638eaac9c1ac6423cf8de28b0d1cd6bc4"


def require(condition, context):
    if not condition:
        raise ValueError(context)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def extract(target, filename, expected, folder, ledger_name, count):
    path = ARCHIVE / filename
    require(digest(path) == expected, filename)
    with ZipFile(path) as package:
        names = package.namelist()
        require(len(set(names)) == len(names) == count and package.testzip() is None, filename)
        for name in names:
            require(name.startswith(folder + "/") and (target / name).resolve().is_relative_to(target), name)
        package.extractall(target)
    base = target / folder
    ledger = {}
    for line in (base / ledger_name).read_text(encoding="utf-8").splitlines():
        checksum, rel = line.split("  ", 1)
        require(rel not in ledger, rel)
        ledger[rel] = checksum
    for file in base.rglob("*"):
        if file.is_file() and file.name != ledger_name:
            rel = file.relative_to(base).as_posix()
            require(digest(file) == ledger[rel], rel)
    return base, ledger


def align(issue, rev):
    """Check like-for-like records only. A selected pose cannot certify a pose set."""
    public = ROOT / "analysis/design-improvement"
    main = issue / "results"
    other = rev / "execution/results"
    require(read(issue / "source/identity.json")["sha256"] == WS14, "WS14 provenance")
    for key in ("E", "Round"):
        file = Path(key) / f"WS13_{key}_Assembly.step"
        require(digest(issue / "exchange" / file) == digest(ROOT / "cad/assemblies" / file), key)
    for name in ("alternatives.csv", "enclosure.json"):
        require(digest(public / name) == digest(issue / "reference" / name), name)
    copies = {
        "results/Dashboard.html": "visualizations/interactive/WS15_Dashboard.html",
        "deliverables/WS15_Analysis.xlsx": "registers/tolerance/WS15_Analysis.xlsx",
        "WS15_SHA256SUMS.txt": "verification/evidence-index/WS15_SHA256SUMS.txt",
    }
    stage = ROOT / "workstreams/WS-15_Independent-3D-Variation"
    for file in ("WS15_Engineering_Report.docx", "WS15_Limitations.csv"):
        copies["deliverables/" + file] = stage / file
    for original, published in copies.items():
        require(digest(issue / original) == digest(ROOT / published), original)
    results = {r["output"]: r for r in rows(main / "linear.csv")}
    secondary = rows(other / "stackup_summary.csv")
    require(len(secondary) == len({r["output"] for r in secondary}) == 8, "Station count")
    check_fields = ("nominal", "wc_half", "rss_limits", "independent_sd", "correlated_sd")
    values = ("nominal_mm", "wc_half_mm", "rss_half_mm", "independent_sd_mm", "correlated_sd_mm")
    errors = [abs(float(results[r["output"]][a]) - float(r[b]))
              for r in secondary for a, b in zip(check_fields, values, strict=True)]
    require(all(e <= 1e-12 for e in errors), "Station stack-ups")
    full = next(r for r in rows(main / "full_bounds.csv") if (r["bands"], r["slabs"]) == ("256", "96"))
    options = {r["option"]: float(r["bound_mm"]) for r in rows(public / "alternatives.csv")}
    bolts = read(public / "enclosure.json")["shared"]["F2_lower"]
    other_bounds = {(r["design"], r["output"]): float(r["lower_mm"]) for r in rows(other / "conditional_bounds.csv")}
    differences = {}
    for design in ("A", "E"):
        for bolt in ("B1", "B2", "B3"):
            expected = options[design] if bolt == "B3" else bolts[bolt]
            require(abs(other_bounds[design, bolt] - expected) < 1e-12, (design, bolt))
        differences[design] = float(full[design]) - options[design]
        require(-1e-7 < differences[design] <= 0, design + " partition agreement")
    require(min(bolts["B1"], bolts["B2"], options["E"]) == bolts["B2"], "E governing bolt")
    for r in rows(main / "step_witness.csv"):
        # Independent pure-X capsule distance to a finite centreline.
        dx = abs(float(r["receiver_x"]) - float(r["tray_x"]))
        reduced = max(0.0, dx - (0.27 if r["design"] == "E" else 0.0))
        require(abs(0.5 - reduced - float(r["radial"])) < 1e-12, r["design"])
    with gzip.open(main / "trials.csv.gz", "rt", encoding="utf-8", newline="") as stream:
        trials = list(csv.DictReader(stream))
    require([int(r["trial"]) for r in trials] == list(range(1, 10001)), "Fresh trial sequence")
    require(all(int(r["feasible_count"]) == 7 for r in trials), "Seven poses")
    screens = rows(main / "pose_screen.csv")
    total_events = {}
    for key, expected in (("B3", 20), ("B3_A", 0), ("B3_E", 0)):
        hits = [int(r[key + "_failures"]) for r in trials]
        probes = [r for r in screens if r["design"] == key]
        require(len(probes) == 7 and sum(int(r["failure"]) for r in probes) == sum(hits), key)
        require(sum(h > 0 for h in hits) == expected and all(0 <= h <= 7 for h in hits), key)
        total_events[key] = sum(hits)
    points = rows(other / "monte_carlo.csv")
    ids = Counter((int(r["trial"]), r["design"]) for r in points)
    require(ids == Counter((n, d) for n in range(1, 1025) for d in ("Legacy", "A", "E")), "Rev02 identities")
    for r in points:
        require(r["state"] == "PASS_POINT", "Selected pose classification")
        require(min(float(r[b + "_lo"]) for b in ("B1", "B2", "B3")) >= 0.2, "Point lower bound")
        require(min(float(r[b + "_lo"]) for b in ("P1", "P2")) >= 0, "Point feasibility")
        for station in ("RL", "RR", "FL", "FR"):
            require(1 <= float(r["GAP-" + station]) <= 3, station)
            require(abs(float(r["FLUSH-" + station])) <= 0.5, station)
    for r in rows(other / "point_classifications.csv"):
        require(abs(float(r["conditional_95ci_upper"]) - (1 - .025 ** (1 / 1024))) < 1e-14, "Exact interval")
    return {"station_fields": len(errors), "max_station_stack_delta_mm": max(errors),
            "guide_bound_deltas_mm": differences, "governing_E_mm": bolts["B2"],
            "probe_failure_events": total_events, "selected_point_rows": len(points)}


def compare_csv(reference, fresh):
    """Allow only sub-picometre-scale numeric drift in the six listed tables."""
    errors = {}
    with reference.open(encoding="utf8", newline="") as left, fresh.open(encoding="utf8", newline="") as right:
        a, b = csv.reader(left), csv.reader(right)
        header = next(a)
        require(header == next(b), reference.name)
        for old, new in zip(a, b, strict=True):
            for field, x, y in zip(header, old, new, strict=True):
                if x != y:
                    value = abs(float(x) - float(y))
                    require(math.isfinite(value) and value <= 1e-12, (reference.name, field))
                    errors[field] = max(errors.get(field, 0.0), value)
    return errors


def run(folder, *args):
    print("RUN", folder.name, *args, flush=True)
    subprocess.run([sys.executable, "-B", *args], cwd=folder, check=True)


def replay_secondary(rev, ledger):
    import numpy as np
    run(rev, "run.py", "--without-cad", "--out", "new")
    run(rev, "verify_partition.py", "--out", "partition")
    require(read(rev / "partition/receipt.json")["max_bound_difference_mm"] == 0, "Partition")
    new = rev / "new"
    receipt = read(new / "verification/run_receipt.json")
    issued = read(rev / "execution/verification/run_receipt.json")
    for key in ("seed", "samples", "drivers", "factor_count", "input_array_sha256", "screening_samples"):
        require(receipt[key] == issued[key], key)
    files = sorted((new / "results").iterdir())
    allowed = {"b3_sensitivity.csv", "convergence.csv", "monte_carlo.csv", "stackup_summary.csv",
               "stackup_terms.csv", "summary.csv"}
    require(len(files) == 18, "Companion outputs")
    drift = {}
    for file in files:
        name = "execution/results/" + file.name
        if digest(file) != ledger[name]:
            require(file.name in allowed, file.name)
            drift[file.name] = compare_csv(rev / name, file)
    for name in ("angular_convergence.csv", "archived_comparison.csv", "independent_checks.json", "kinematics.json"):
        require(digest(new / "verification" / name) == ledger["execution/verification/" + name], name)
    with np.load(new / "results/synthetic_inputs.npz", allow_pickle=False) as inputs:
        x = inputs["deviations"]
        require(x.shape == (10000, 123), "Rev02 sample size")
        matrix = sha256(x.astype("<f8").tobytes()).hexdigest()
    return {"matrix_sha256": matrix, "exact_result_files": len(files) - len(drift),
            "numeric_drift_by_field": drift, "cad": "OMITTED in companion replay"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Regenerate both campaigns and both historical panel files")
    parser.add_argument("--receipt", type=Path, help="New JSON file outside the checkout")
    args = parser.parse_args()
    require(sys.flags.optimize == 0, "Run with assertions enabled")
    if args.receipt:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT), "Use a new external path")
    require(digest(ARCHIVE / "WS14_Reproducibility.zip") == WS14, "WS14 anchor")
    with TemporaryDirectory(prefix="ws16_") as tmp:
        base = Path(tmp).resolve()
        issue, primary = extract(base, "WS15_Reproducibility.zip", ISSUE,
                                 "WS15_3D_Dimensional_Variation", "WS15_SHA256SUMS.txt", 144)
        rev, ledger = extract(base, "WS15_Rev02_companion.zip", COMPANION,
                              "WS15_Rev02", "issued_SHA256SUMS.txt", 136)
        require(len(primary) == 143 and len(ledger) == 200, "Manifest counts")
        copyfile(ARCHIVE / "WS14_Reproducibility.zip", rev / "frozen/WS14_Reproducibility.zip")
        result = {"scope": "digital only", "full": args.full, "comparison": align(issue, rev)}
        run(issue, "verification/verify.py")
        run(issue, "verification/check_workbook.py")
        run(rev, "-m", "unittest", "discover", "-s", "tests", "-v")
        if args.full:
            run(issue, "run.py", "--out", "../replay")
            run(issue, "verification/verify.py", "--against", "../replay")
            run(issue, "verification/compare_panels.py", "--out", "../panels")
            for name in ("comparison.csv", "summary.json"):
                require(digest(base / "panels" / name) == primary["verification/paired/" + name], name)
            result["primary_matrix_sha256"] = read(base / "replay/receipt.json")["simulation"]["draw_hash"]
            result["companion"] = replay_secondary(rev, ledger)
            require(result["companion"]["matrix_sha256"] != result["primary_matrix_sha256"], "Population separation")
        result["status"] = "PASS"
        text = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.receipt:
            with args.receipt.open("x", encoding="utf-8") as file:
                file.write(text)
        print(text)


if __name__ == "__main__":
    main()
