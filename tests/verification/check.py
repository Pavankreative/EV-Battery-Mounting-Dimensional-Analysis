"""Publication gate. Run from any directory with Python 3.12 and the pinned dependencies."""
from collections import Counter
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import re
from zipfile import ZipFile

from openpyxl import load_workbook
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
INDEX = "verification/evidence-index/source-to-repository.csv"
MANIFEST = "verification/checksums/SHA256SUMS.txt"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def integrity():
    ledger = {}
    for row in (ROOT / MANIFEST).read_text(encoding="utf-8").splitlines():
        digest, name = row.split("  ", 1)
        path = ROOT / name
        require(name not in ledger and path.resolve().is_relative_to(ROOT), name)
        require(path.is_file() and not path.is_symlink(), name)
        require(path.stat().st_size < 50 * 1024**2, name)
        require(sha256(path.read_bytes()).hexdigest() == digest, name)
        ledger[name] = digest
    require(len(set(ledger.values())) == len(ledger), "Duplicate byte streams in publication index")
    mapping = rows(INDEX)
    require(len(mapping) == len(ledger)+1, "Index size")
    require({r["repository_path"] for r in mapping} == set(ledger) | {MANIFEST}, "Mapping coverage")
    for row in mapping:
        key = row["repository_path"]
        require(row["source"] and row["basis"], key)
        if key in (INDEX, MANIFEST):
            continue
        require(row["sha256"] == ledger[key] and int(row["bytes"]) == (ROOT / key).stat().st_size, key)
    for stage, size, entries, digest in [
        ("13",4913107,135,"5f8b233930a3f30d680fe82d122eab8dff40c2b5a6b387c268f64d4bb0e218c5"),
        ("14",10664423,224,"2f9fbb25ff5c5201b5ae9454a4511b6638eaac9c1ac6423cf8de28b0d1cd6bc4")]:
        file = next((ROOT / "archive").rglob(f"WS{stage}_Reproducibility.zip"))
        require(file.stat().st_size == size and sha256(file.read_bytes()).hexdigest() == digest, file)
        require(Path(str(file)+".sha256").read_text().split()[0] == digest, "Archive sidecar")
        with ZipFile(file) as pack:
            require(pack.testzip() is None and len(set(pack.namelist())) == entries, "Archive CRC")
            prefix = f"WS{stage}/"
            ledger_file = prefix + f"WS{stage}_SHA256SUMS.txt"
            internal = pack.read(ledger_file)
            require(internal == (ROOT / "verification/evidence-index" / Path(ledger_file).name).read_bytes(), "Manifest copy")
            checked = {ledger_file}
            for line in internal.decode().splitlines():
                expected, rel = line.split("  ",1)
                require(sha256(pack.read(prefix+rel)).hexdigest() == expected, rel)
                checked.add(prefix+rel)
            require(checked == set(pack.namelist()), "Archive coverage")
    for path in ledger:
        if path.endswith((".xlsx",".docx")):
            with ZipFile(ROOT/path) as book:
                require(book.testzip() is None and "[Content_Types].xml" in book.namelist(), path)
    print("PASS |",len(ledger),"publication digests, path map, WS-13/14 manifests and Office CRCs")
    return ledger


def engineering():
    for stage, counts in [
        (2,{"Features":57, "Interfaces":29, "Contributors":189, "Interface inputs":576}),
        (3,{"Control matrix":35, "Inspection":12, "Standard review":6, "Open items":7}),
        (4,{"Sensitivity Coefficients":501, "Worst-Case Symbolic Bounds":96})]:
        file = next(ROOT.glob(f"registers/*/WS{stage:02}*.xlsx"))
        book = load_workbook(file,read_only=True,data_only=True)
        for sheet, expected in counts.items():
            require(sum(1 for _ in book[sheet].values)-4 == expected, sheet)
        book.close()
    require(len(rows("verification/evidence-index/members.csv"))==546, "Source references")
    classification = rows("data/synthetic/classification_transitions.csv")
    trials = rows("data/synthetic/trials.csv")
    require(Counter(r["distribution"] for r in rows("data/synthetic/STS_Parameter_Schedule.csv")) ==
            {"truncnorm":75,"uniform":26,"beta":22}, "Marginal counts")
    require(Counter((r["WS07_state"], r["WS08_state"]) for r in classification) ==
            {("PASS","PASS"):7412, ("FAIL","FAIL"):83, ("UNRESOLVED","PASS"):2289,
             ("UNRESOLVED","FAIL"):106, ("UNRESOLVED","UNRESOLVED"):110}, "Classification transitions")
    open_ids = {r["trial"] for r in classification if r["WS08_state"] == "UNRESOLVED"}
    for file in ("root-cause/unresolved_110_analysis.csv","design-improvement/prior_unresolved.csv"):
        records = rows("analysis/"+file)
        require(len(records)==110 and {r["trial"] for r in records}==open_ids, file)
    for index, (c, t) in enumerate(zip(classification, trials, strict=True),1):
        require(str(index)==c["trial"]==t["trial"] and c["seed"]=="20261203", "Trial identity")
        require(c["WS08_state"]==t["state"], "Historical state")
        for key in ("A","B","C2","D","E"):
            require(float(t[key+"_L"])>=.200 and float(t[key+"_pose_lo"])<=float(t[key+"_pose_hi"]), key)
    witness = {r["case"]:r for r in rows("analysis/worst-case/WS05_Common_Pose_Results.csv")}
    for name, c in (("good",.32),("centred",.23),("bad",.14)):
        r = witness["B3-"+name]
        require(r["reach"]=="interior" and isclose(float(r["B3_lower"]), c, abs_tol=1e-9), name)
    data = read("analysis/design-improvement/enclosure.json")
    b = data["budget"]
    for item in rows("analysis/design-improvement/alternatives.csv"):
        floor = .2 + (b["available"]-b["clock_C"]-b["clock_T"]-data["assumed_transfer"]-float(item["debit"]))/b["kmax"]
        require(isclose(float(item["bound_mm"]),floor,abs_tol=1e-12), "Conditional floor")
    require(round(data["shared"]["F2_lower"]["B2"],6)==.221388,"B2 floor")
    require(round(floor,6)==.254503 and item["option"]=="E","E floor")
    checks = read("cad/cad-documentation/checks.json")
    for key, config in checks.items():
        file = ROOT/f"cad/assemblies/{key}/WS13_{key}_Assembly.step"
        require(sha256(file.read_bytes()).hexdigest()==config["source"],key)
        require((config["solid_count"], config["pairs"], config["contact_pairs"])==(10,45,11),key)
        require(config["span_X_z4"]==(9.54 if key=="E" else 9),key)
    weights = rows("analysis/tolerance-stack-up/flush_weights.csv")
    extraction = rows("analysis/gap-flush/extractions.csv")
    require(len(weights)==12 and len(extraction)==24, "Station row counts")
    for name in ("RL","RR","FL","FR"):
        x = -180 if name[0]=="R" else 180
        side = 1 if name[1]=="L" else -1
        a = (x+160)/320
        expected = [(1-a)/2-side*126/180,(1-a)/2+side*126/180,a]
        actual = [float(r["coefficient_mm_per_mm"]) for r in weights if r["station"]=="FLUSH-"+name]
        require(all(isclose(v,w) for v,w in zip(expected,actual,strict=True)),name)
        for label in ("GAP","FLUSH"):
            rec = [r for r in extraction if r["ID"]==label+"-"+name]
            require({r["Run"] for r in rec}==set("ABC"), label)
            for r in rec:
                value = side*(float(r["Ry"])-float(r["Ty"])) if label=="GAP" else float(r["Tz"])-float(r["Rz"])
                require(float(r["Tx"])==x and r["Frame"]=="G" and r["Units"]=="mm", r["ID"])
                require(value==float(r["signed_mm"])==(2 if label=="GAP" else 0),r["ID"])
    replay = read("verification/reproducibility/publication-full.json")
    require(replay["status"]=="PASS" and replay["mode"]=="FULL", "Full receipt")
    require(len(replay["replay"]["13"]["identical_numerical_exports"])==15,"Rebuild")
    print("PASS | WS-02–04 counts, 10,000 identities, 110 open cases, 50,000 design brackets, two STEP identities, 24 probes")


def presentation(ledger):
    links = 0
    for name in ledger:
        path = ROOT/name
        if name.endswith(".md"):
            doc=path.read_text(encoding="utf-8")
            for url in re.findall(r"\]\(([^)\n]+)\)", doc):
                if url.startswith(("https://","#")):
                    continue
                dest=(path.parent / url.split("#")[0]).resolve()
                require(dest.is_relative_to(ROOT) and dest.exists(),(name,url))
                links+=1
        if name.endswith((".png",".gif")):
            with Image.open(path) as pic:
                if name.endswith(".gif"):
                    require(pic.n_frames==28 and pic.size==(900,540),name)
                    pic.seek(pic.n_frames-1)
                pic.load()
    require(len(list((ROOT/"animations").rglob("*.gif")))==5,"Animations")
    require(len(list((ROOT/"visualizations").rglob("*.png")))==11,"Views")
    require(len(list((ROOT/"workstreams").glob("WS-*/README.md")))==16, "Workstream count")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    sections = re.findall(r"^## (\d+)\.", readme, re.M)
    require(sections == [str(i) for i in range(1, 18)], "Reader guide")
    for name in ledger:
        if name.endswith(".py"):
            compile((ROOT / name).read_bytes(), name, "exec")
    report = "docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx"
    require(report in ledger and "RELEASE_NOTES.md" in ledger, "Closeout documents")
    master = (ROOT / "MASTER_ENGINEERING_INDEX.md").read_text(encoding="utf-8")
    records = rows("WS16_VERIFICATION_MANIFEST.csv")
    require(len(records) == len(ledger) + 1, "File manifest length")
    require({r["filename"] for r in records} == set(ledger) | {MANIFEST}, "File manifest scope")
    for r in records:
        name = r["filename"]
        require(all(r.values()) and r["evidence_location"] in ledger, name)
        require("](" + name + ")" in master, "Missing catalogue entry " + name)
    for n in range(1, 17):
        require(len(list((ROOT / "workstreams").glob(f"WS-{n:02}_*/README.md"))) == 1, n)
    package = ROOT / "archive/WS15_Reproducibility.zip"
    sidecar = Path(str(package) + ".sha256")
    require(sha256(package.read_bytes()).hexdigest() == sidecar.read_text().split()[0], sidecar)
    print("PASS |",links,"local Markdown references, 16 workstreams, 11 figures, 5 motion sequences")


if __name__=="__main__":
    manifest=integrity()
    engineering()
    presentation(manifest)
