"""Verify the WS-12 revision 0.2 closure release without writing into it.

Use python -B -X utf8 WS12_Verify_Closure.py in a clean extraction.
Optional --project-root rechecks the historical source files in the original workspace.
The Windows model and its receipts remain under separate operator control.
"""
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import csv
import hashlib
import importlib.metadata as metadata
import json
import math
import platform
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
HISTORY = ROOT / "evidence/history"
CONTROL = ROOT / "control"
REV02 = "949d7c244d87b8529c57274e27989d183917d5460cb543d62f2949933c895649"
WINDOWS = "1e9948e416f231e56ac1bd3e07ba6b0b2a67273ede94e01ef9d516ab986491d1"
ISSUED = "3bf89d57926de9d3a5f1a9debb190c292fdb07d56ae7044d866f75ba3d1f7315"
STATIONS = ("RL", "RR", "FL", "FR")
IDS = [kind + "-" + station for kind in ("GAP", "FLUSH") for station in STATIONS]
SCOPE = "ISSUED COMPARISON ONLY"
DECISION = "CLOSED WITH LIMITATIONS"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.reader(fh))[1:]


def within(base, name):
    path = (base / name).resolve()
    require(path.is_relative_to(base.resolve()), "Out-of-directory reference " + name)
    return path


def manifest(folder):
    listing = folder / "SHA256SUMS.txt"
    seen = set()
    for line in listing.read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        path = within(folder, name)
        require(name not in seen and path.is_file() and sha(path) == digest, "Digest failed " + name)
        seen.add(name)
    files = {f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file() and f != listing}
    require(seen == files, "Manifest coverage " + str(files ^ seen))
    return len(seen)


def unpack(path, dest, digest, count):
    require(sha(path) == digest, "Pinned release digest " + path.name)
    with ZipFile(path) as archive:
        require(archive.testzip() is None, "ZIP CRC " + path.name)
        names = archive.namelist()
        require(len(set(names)) == len(names) == count + 1, "ZIP member count " + path.name)
        for name in names:
            within(dest, name)
        archive.extractall(dest)
    require(manifest(dest) == count, "Extracted member coverage")


def task(folder, args, marker, label, log):
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", *map(str, args)],
                            cwd=folder, encoding="utf-8", capture_output=True)
    lines = (result.stdout + "\n" + result.stderr).strip().splitlines()
    require(result.returncode == 0 and any(marker in line for line in lines),
            label + " failed\n" + "\n".join(lines[-12:]))
    log.append({"check": label, "exit_code": result.returncode,
                "evidence": next(line for line in lines if marker in line)})


def cross_reference(original, project_root):
    index = rows(CONTROL / "Evidence_Index.csv")
    working = rows(HISTORY / "working_files.csv")
    require([r[0] for r in index] == [f"E{i:02d}" for i in range(1,20)], "Evidence numbering")
    require(len(working) == 54 and len({r[0] for r in working}) == 54, "Working set")
    for _, name, size, digest, _ in index + working:
        path = within(original, name[5:]) if name.startswith("E03!/") else within(ROOT, name)
        require(path.stat().st_size == int(size) and sha(path) == digest, "Evidence reference " + name)
    if project_root:
        for name, _, size, digest, _ in working:
            path = within(project_root, name)
            require(path.stat().st_size == int(size) and sha(path) == digest, "Workspace file " + name)
    inventory = rows(original / "inputs/source_inventory.csv")
    checked = rows(HISTORY / "source_recheck.csv")
    require(len(inventory) == len(checked) == 371, "Inventory length")
    require(len({r[0] for r in inventory}) == 371, "Duplicate source paths")
    for number, (src, record) in enumerate(zip(inventory, checked), 1):
        require(record[:4] == [f"S{number:03d}", *src[:3]], "Inventory index " + src[0])
        expected = ["", "", "PENDING"] if src[-1] == "Local only" else [src[1], src[2], "VERIFIED"]
        require(record[4:] == expected, "Recheck data " + src[0])
    require(Counter(r[-1] for r in checked) == {"VERIFIED":364,"PENDING":7}, "Historical coverage")
    require(inventory[-7][1:3] == ["196006", WINDOWS], "Reported identity in earlier inventory")
    for i, filename in [(220,"WS11_CAD_Registers.xlsx"), (296,"WS11_workstream_tracker.csv")]:
        require(checked[i-1][5] == sha(SOURCE / filename), "WS-11 inventory link")
    previous = read_json(original / "results/stage1_replay.json")
    current = read_json(HISTORY / "stage1_closure_replay.json")
    for key in ("WS11_payloads", "upstream", "geometry", "records", "step_sha256"):
        require(previous[key] == current[key], "Upstream receipt " + key)
    require(current["step_sha256"] == ISSUED, "Issued upstream identity")
    require(current["WS11_payloads"] + sum(current["upstream"]["payloads"].values()) == 296,
            "Manifest total")
    require(current["upstream"]["selected_members"] == 76, "Member count")
    return index


def grid(book, tab, n, width, first=6):
    return [list(r) for r in book[tab].iter_rows(min_row=first, max_row=first+n-1,
            min_col=2, max_col=width+1, values_only=True)]


def workbook(path):
    with ZipFile(path) as package:
        require(package.testzip() is None, "Workbook CRC " + path.name)
    book = load_workbook(path, data_only=True)
    for sheet in book:
        for row in sheet:
            require(all(cell.data_type != "e" for cell in row), "Workbook error in " + sheet.title)
    return book


def check_status():
    old = rows(SOURCE / "WS11_workstream_tracker.csv")
    current = rows(CONTROL / "Master_Project_Tracker.csv")
    baseline = load_workbook(SOURCE / "WS11_CAD_Registers.xlsx", read_only=True, data_only=True)
    require(grid(baseline,"Tracker",14,6,8) == old, "WS-11 tracker mismatch")
    baseline.close()
    book = workbook(ROOT / "Master_Project_Tracker.xlsx")
    require(grid(book, "Tracker", 14, 6) == current, "Tracker CSV mismatch")
    require([r[0] for r in current] == [f"WS-{i:02d}" for i in range(1, 15)], "Workstream IDs")
    require([b[0] for a,b in zip(old,current) if a != b] == ["WS-12"], "Tracker delta")
    require(old[11][2] == "NOT STARTED" and current[11][2:4] == [DECISION,"PARTIAL"], "WS-12 status")
    require(current[0][3] == "VERIFIED" and current[12][2] == "NOT STARTED", "Scope boundary")
    require([r[1:] for r in grid(book,"Change record",6,3)] ==
            [list(x) for x in zip(old[11],current[11])], "Change control comparison")
    book.close()
    book = workbook(ROOT / "WS12_Final_Open_Items_Register.xlsx")
    actions = rows(CONTROL / "WS12_Open_Items.csv")
    evidence = rows(ROOT / "evidence/workstation_evidence.csv")
    require(grid(book, "Open items", 14, 8) == actions, "Open actions sheet")
    require(grid(book, "Workstation evidence", 16, 5) == evidence, "Workstation sheet")
    for i, row in enumerate(actions, 1):
        status = "DEFERRED"
        if i in (1,2,3,9):
            status = "PENDING"
        if i in (10,12,13,14):
            status = "NOT ESTABLISHED"
        require(row[0] == f"WS12-O{i:02d}" and row[2] == status and all(row), "Item " + str(i))
    for i, row in enumerate(evidence, 1):
        require(row[0] == f"M{i:02d}" and row[-1] == "PENDING" and row[2] in {r[0] for r in actions},
                "Workstation evidence link")
    counts = dict(Counter(row[2] for row in actions))
    require(dict(grid(book, "Status key", 3, 2)) == counts, "Item counts")
    book.close()
    return counts


def operator_table():
    statement = (SOURCE / "Operator_statement.txt").read_text(encoding="utf-8")
    require(WINDOWS in statement and "196,006 bytes" in statement, "Operator identity fields")
    values = [[v.strip() for v in line.strip("|").split("|")]
              for line in statement.splitlines() if line.startswith(("| GAP-", "| FLUSH-"))]
    require([r[0] for r in values] == IDS, "Eight distinct operator IDs in order")
    reported = rows(ROOT / "evidence/rebuilt_reported.csv")
    require([r[:4] for r in reported] == values and
            all(r[4:] == ["source/Operator_statement.txt","OPERATOR REPORTED"] for r in reported),
            "Operator transcription")
    require(all(len(r)==4 and all(re.fullmatch(r"-?\d+\.\d{6}",s) for s in r[1:]) for r in values),
            "Required precision")
    return {r[0]: [Decimal(x) for x in r[1:]] for r in values}


def signed_results(run):
    require(run["source"]["sha256"] == ISSUED and run["source"]["bytes"] == 196003, "Replayed source")
    require(run["class"] == SCOPE and len(run["rows"]) == 24, "Issued-only result count")
    samples = {}
    for row in run["rows"]:
        name, method = row["id"], row["run"]
        require(name in IDS and method in ("A","B","C") and (name,method) not in samples, "Row identity")
        require(row["frame"] == "G" and row["unit"] == "mm", "Coordinates and units")
        side = 1 if name.endswith("L") else -1
        x = -180 if name[-2] == "R" else 180
        t, r = [row[body]["xyz_mm"] for body in ("tray","rail")]
        require(t[0] == r[0] == x, "Station X " + name)
        require(row["tray"]["body"] == "T-TR" and row["rail"]["body"] == "C-R" + name[-1], "Part pair")
        if name.startswith("GAP"):
            require(t[2] == r[2] == 4, "Gap height")
            value = r[1]-t[1] if side == 1 else t[1]-r[1]
        else:
            require(t[1] == 126*side and r[1] == 136*side, "Land probe locations")
            value = t[2] - r[2]
        require(value == row["value_mm"], "Signed XYZ discrepancy " + name)
        samples[name,method] = value
    return {k:[samples[k,m] for m in "ABC"] for k in IDS}


def check_register(original, index, reported, issued, independent):
    book = workbook(ROOT / "WS12_Final_Measurement_Register.xlsx")
    require(book["Rebuilt"]["D17"].value == WINDOWS and book["Issued"]["D18"].value == ISSUED,
            "Register source identities")
    require(book["Issued"]["C16"].value == independent["threshold_mm"] == 1e-6, "Numerical threshold")
    require(grid(book,"Evidence",19,5) == [[a,b,int(c),d,e] for a,b,c,d,e in index], "Evidence tab")
    require([r[1] for r in grid(book,"Reconciliation",9,2)] ==
            ["REPORTED","REPORTED","REPORTED PASS","VERIFIED","VERIFIED","PENDING",
             "NOT ESTABLISHED","NOT ESTABLISHED",DECISION], "Reconciliation statuses")
    stations = rows(original / "inputs/issued/ws02_stations.csv")
    for row, previous in zip(grid(book,"Stations",4,12),stations):
        exp = [previous[i] for i in (0,2,3,5,7,8,4,6,9,10,11,12)]
        require([str(v) for v in row] == exp, "Station definition " + exp[0])
    for i, name in enumerate(IDS):
        r = reported[name]
        a,b,c = map(float, r)
        values = issued[name]
        nominal = 2 if name.startswith("GAP") else 0
        axis = "+Z" if name.startswith("FLUSH") else ("+Y" if name.endswith("L") else "-Y")
        require([Decimal(format(x, ".6f")) for x in values] == r, "Reported versus issued " + name)
        require(max(r)-min(r) == 0 and sum(r)/3 == nominal, "Nominal comparison " + name)
        mean = sum(values)/3
        boundary = independent["boundary_check_mm"][name]
        results = grid(book,"Results",1,12,6+i)[0]
        results[1] = results[1].replace("−","-")
        require(results == [name,axis,nominal,a,b,c,a,0,0,mean,a-mean,"AGREE"], "Results " + name)
        require(grid(book,"Rebuilt",1,7,6+i)[0] == [name,a,b,c,b-a,c-a,c-b], "Pairwise " + name)
        check = grid(book,"Issued",1,9,6+i)[0]
        require(check[:6] == [name,*values,mean,max(values)-min(values)] and check[-1]=="PASSED",
                "Issued calculations " + name)
        require(math.isclose(check[6],boundary,rel_tol=1e-14,abs_tol=1e-22)
                and math.isclose(check[7],mean-boundary,rel_tol=1e-14,abs_tol=1e-22), "Boundary " + name)
    book.close()


def check_report(reported, issued):
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with ZipFile(ROOT / "WS12_Formal_Engineering_Closure_Report.docx") as package:
        require(package.testzip() is None, "Word CRC")
        document = ET.fromstring(package.read("word/document.xml"))
    text = "".join(document.itertext())
    for phrase in (DECISION,"PARTIAL",WINDOWS,ISSUED,REV02,"REPORTED PASS","WS-13  NOT STARTED",
                   "Production LSL and USL remain OPEN","24 empty capture rows","NOT ESTABLISHED"):
        require(phrase in text, "Report statement " + phrase)
    headings = ["".join(p.itertext()) for p in document.iter(namespace+"p")]
    require([x.split(".")[0] for x in headings if re.match(r"^\d+\. ",x)] ==
            [str(i) for i in range(1,13)], "Report sections")
    tables = [[["".join(cell.itertext()) for cell in row.findall(namespace+"tc")]
               for row in table.findall(namespace+"tr")] for table in document.iter(namespace+"tbl")]
    table = next(t for t in tables if t[0][0] == "Characteristic")
    expected = [[name,*[str(v) for v in reported[name]],"0.000000",f"{sum(issued[name])/3:.6f}"] for name in IDS]
    require(table[1:] == expected, "Report results table")
    require(len(tables[-1]) == 5 and all(row[1:]==["","",""] for row in tables[-1][1:]), "Sign-off fields")


def replay(temp, original, stage, tasks):
    task(stage, ["verify_ws12_stage2.py","--bundle"], "payload hashes 25", "Stage 2 package", tasks)
    task(stage, ["verify_ws12_stage2.py","--reference-cad"], "10 valid solids", "Stage 2 issued geometry", tasks)
    task(stage, ["tests/test_source_guards.py"], "Ran 3 tests", "Stage 2 source guards", tasks)
    task(original, ["verify_ws12_complete.py"], "24 results, 48 points", "Original release", tasks)
    task(original, ["test_ws12.py"], "Ran 12 tests", "Revision 0.2 regression tests", tasks)
    trial = ROOT / "evidence/issued_trial"
    task(original, ["verify_ws12_complete.py","--issued-run",trial], SCOPE, "Earlier issued trial",tasks)
    fresh = temp / "fresh"
    task(original, ["WS12_Complete_Analysis.py","--reference","--out",fresh], ISSUED, "Fresh extraction",tasks)
    task(original, ["verify_ws12_complete.py","--issued-run",fresh], SCOPE, "Fresh verification",tasks)
    saved = original / "results/issued"
    digests = {}
    for filename in ("numerical.json","independent.json","statistics_mm.csv","WS12_run_report.txt"):
        expected = sha(saved/filename)
        require(expected == sha(trial/filename) == sha(fresh/filename), "Replay mismatch " + filename)
        digests[filename] = expected
    for folder in (trial, saved, fresh):
        require(manifest(folder) == 6, "Run manifest size")
    independent = read_json(fresh / "independent.json")
    require(independent["scope"] == SCOPE and independent["rechecked_rows"] == 24 and
            independent["max_point_difference_mm"] <= independent["threshold_mm"] and
            not independent["outside_numerical_comparison"], "Boundary search")
    measured = signed_results(read_json(fresh / "run.json"))
    require(measured == signed_results(read_json(saved / "run.json")) ==
            signed_results(read_json(trial / "run.json")), "XYZ comparisons")
    return independent, measured, digests


def main(project_root):
    count = manifest(ROOT)
    tasks = []
    with TemporaryDirectory(prefix="ws12_") as staging:
        temp = Path(staging)
        original, stage = temp/"original",temp/"stage2"
        unpack(SOURCE/"WS12_Complete_Reproducibility.zip",original,REV02,39)
        unpack(original/"inputs/WS12_Stage2_Reproducibility.zip",stage,
               "02b91c2163eac3ba01dc7502521b39edc9336b0a690d54bfd91d35d58a1b7e2e",25)
        index = cross_reference(original,project_root)
        statuses = check_status()
        reported = operator_table()
        if project_root:
            repeat = temp / "history"
            task(ROOT,["control/audit_originals.py","--project-root",project_root.resolve(),"--out",repeat],
                 "364 source records","Full workspace and upstream recheck",tasks)
            require(rows(repeat/"source_recheck.csv") == rows(HISTORY/"source_recheck.csv"), "Source audit replay")
        independent, issued, digests = replay(temp, original, stage, tasks)
        check_register(original,index,reported,issued,independent)
        check_report(reported,issued)
    require(manifest(ROOT) == count, "Post-run archive contents changed")
    print(json.dumps({
        "release_checks":"PASSED", "revision":"0.2","disposition":DECISION,"workstream_verification":"PARTIAL",
        "environment":{"python":platform.python_version(),"platform":platform.system()+" "+platform.machine(),
                       **{k:metadata.version(k) for k in ("cadquery","cadquery-ocp","vtk","numpy","openpyxl")}},
        "checks":tasks,"manifest_payloads":{"closure":count,"original":39,"stage2":25},
        "history":{"reference_inventory":371,"matched":364,"workstation_pending":7,"working_files":54,
                   "mode":"Full audit from external workspace" if project_root else "Reconciled archived audit receipts",
                   "evidence_index":len(index),"predecessor_manifest_entries":296,"selected_members":76},
        "rebuilt":{"reported_bytes":196006,"reported_sha256":WINDOWS,"transcribed_cells":24,
                   "comparison":"All reported cells match issued values at six decimals in mm",
                   "independent_verification":"OPERATOR REPORTED PASS","current_bytes_and_raw_run":"PENDING"},
        "issued":{"sha256":ISSUED,"bytes":196003,"valid_solids":10,"nodes":13,"endpoint_observations":48,
                  "signed_values_mm":issued,"independent":independent,"matched_replay_sha256":digests},
        "records":{"report_sections":12,"blank_sign_off_rows":4,"tracker_rows":14,"changed":["WS-12"],
                   "WS-13":"NOT STARTED","workstation_references":16,"open_items":statuses},
        "limits":{"Designcenter_import_and_frame":"PENDING","human_selections":"DEFERRED",
                  "physical_gauge_RR":"NOT ESTABLISHED","physical_metrology":"NOT ESTABLISHED",
                  "manufacturing_variation":"NOT ESTABLISHED","production_capability":"NOT ESTABLISHED",
                  "production_limits":"OPEN","sign_off":"PENDING"}},indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, help="Optional complete prior engineering workspace")
    try:
        main(parser.parse_args().project_root)
    except Exception as exc:
        raise SystemExit("CLOSURE CHECK FAILED | " + str(exc)) from exc
