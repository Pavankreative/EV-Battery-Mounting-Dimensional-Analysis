"""Check the issued WS-14 portfolio and optionally reproduce the digital study.

Run with python -B. Receipts are written only to fresh paths outside this tree.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import json
import platform
import re
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
from docx import Document
from openpyxl import load_workbook
from verify_numbers import ROOT, EVIDENCE, WS13, digest, equal, read, reconcile, require, table

STATUS = "PROJECT STATUS — COMPLETED WITH ENGINEERING LIMITATIONS"
DECISION = ("Alternative E is selected for further engineering development. "
            "It is not a physically qualified or production-approved design.")
MANIFEST = "WS14_SHA256SUMS.txt"
ZIP_NAME = "WS14_Reproducibility.zip"
RECEIPT = "WS14_Closure_Verification_Receipt.json"
EXTERNAL = [ZIP_NAME, ZIP_NAME+".sha256", RECEIPT]
REPORTS = ["Final_Engineering_Project_Report","Executive_Summary","Verification_Report","Project_Directory_Guide"]
BOOKS = ["Master_Project_Tracker","Final_Deliverables_Register","Evidence_and_Verification_Register",
         "Open_Items_and_Qualification_Register","Source_Inventory"]
DOCS = [ROOT/"reports"/("WS14_"+n+".docx") for n in REPORTS]
FILES = [ROOT/"registers"/("WS14_"+n+".xlsx") for n in BOOKS]


def check_manifest():
    ledger = ROOT/MANIFEST
    rows = ledger.read_text(encoding="utf-8").splitlines()
    files = {}
    for line in rows:
        sha, name = line.split("  ",1)
        require(re.fullmatch("[a-f0-9]{64}",sha) and name not in files,"Manifest record")
        files[name]=sha
    actual = set()
    for f in ROOT.rglob("*"):
        require(not f.is_symlink(),"Link in sealed tree")
        if f.is_file():
            name=f.relative_to(ROOT).as_posix()
            if name not in [MANIFEST,*EXTERNAL] and "__pycache__" not in f.parts:
                actual.add(name)
    require(actual == set(files), "Manifest coverage "+str(actual.symmetric_difference(files.keys())))
    for name, expected in files.items():
        require(digest((ROOT/name).read_bytes()) == expected, "Digest mismatch "+name)
    return {"payload":len(files),"manifest_sha256":digest(ledger.read_bytes())}


def office():
    for path in DOCS+FILES:
        with ZipFile(path) as z:
            require(z.testzip() is None, path.name)
            for n in z.namelist():
                if n.endswith(".rels"):
                    require(b'TargetMode="External"' not in z.read(n),"External Office relationship "+n)
    reports = [Document(p) for p in DOCS]
    first = reports[0]
    h = [p.text for p in first.paragraphs if p.style.name=="Heading 1" and re.match(r"^\d+   ",p.text)]
    require([int(x.split()[0]) for x in h]==list(range(1,15)), "Chapter count")
    require(len(set(h))==len(h), "Duplicate headings")
    refs = {r["ref"] for r in table(EVIDENCE/"members.csv")}
    for i,document in enumerate(reports):
        paragraphs=[p.text for p in document.paragraphs]
        text="\n".join(paragraphs+[c.text for t in document.tables for r in t.rows for c in r.cells])
        require(STATUS in text, "Document scope "+str(i))
        require(not re.search(r"\b(TODO|FIXME|TBD)\b|Error! Reference source|�",text),"Draft text")
        require(set(re.findall(r"\bM\d{3}\b",text))<=refs, "Member references")
        if i<2:
            require(DECISION in text, "Decision statement")
            for literal in ("0.254503","54.503","0.221388","38.88","3.536%","0.204614",
                            "2.000000","0.000000","9,701","189","110","9.54 × 9.00"):
                require(literal in text,"Report value "+literal)
    illustrations=[p.text for p in first.paragraphs if p.style.name=="Caption" and p.text.startswith("Figure ")]
    require([int(x.split(".")[0].split()[1]) for x in illustrations]==list(range(1,8)),"Caption sequence")
    require(len(first.inline_shapes)==7,"Drawing count")
    narrative=" ".join(p.text for p in first.paragraphs if p.style.name!="Caption")
    require(set(re.findall(r"Figure (\d+)",narrative))==set(map(str,range(1,8))),"Figure references")
    math=first._element.xpath('//*[local-name()="oMath"]')
    require(len(math)==14,"Native equation count")
    before,after=narrative.split(h[10],1)
    require(DECISION in after.split(h[11])[0],"Chapter 11 selection")
    return {"reports":len(reports),"chapters":len(h),"figures":len(illustrations),"native_equations":len(math)}


def load_registers():
    sheets={}
    formula_count=0
    for file in FILES:
        formula_book=load_workbook(file,read_only=True,data_only=False)
        book=load_workbook(file,read_only=True,data_only=True)
        try:
            require(STATUS in str(book.worksheets[0]["B5"].value),"Workbook status "+file.name)
            for ws in book:
                require(ws.title not in sheets and ws["B7"].value,"Sheet ID or header")
                vals=[]
                for cells, source in zip(ws.iter_rows(min_row=8,min_col=2),
                                         formula_book[ws.title].iter_rows(min_row=8,min_col=2),strict=True):
                    for result, original in zip(cells,source,strict=True):
                        require(result.data_type!="e","Spreadsheet error "+ws.title)
                        if original.data_type=="f":
                            formula_count+=1
                            require(isinstance(result.value,(int,float)) or result.value=="Balanced","Formula cache")
                    vals.append([part.value for part in cells])
                sheets[ws.title]=vals
        finally:
            formula_book.close()
            book.close()
    require(len(sheets)==16 and formula_count==19,"Workbook coverage")
    return sheets,formula_count


def registers():
    tabs,formulas=load_registers()
    tracker=tabs["Tracker"]
    history=table(WS13/"registers/Master_Project_Tracker.csv")[:13]
    require(len(tracker)==14 and tracker[-1][0]=="WS-14" and tracker[-1][6]==STATUS,"Final disposition")
    for issued,record in zip(history,tracker[:13],strict=True):
        require(list(issued.values())==record[:4]+record[6:],"Workstream history "+record[0])
    require(tracker[11][2:4]==["CLOSED WITH LIMITATIONS","PARTIAL"],"WS-12 freeze")
    require(tracker[12][2:4]==["COMPLETED WITH LIMITATIONS","DIGITAL SCOPE VERIFIED"],"WS-13 freeze")
    names=[p.name for p in DOCS+FILES]+[MANIFEST,*EXTERNAL]
    require([r[1] for r in tabs["Deliverables"]]==names, "Deliverable inventory")
    for rel,_,_ in tabs["Entry points"]:
        require((ROOT/rel).is_file(),"Entry point "+rel)
    member_data=table(EVIDENCE/"members.csv")
    for r,m in zip(tabs["Members"],member_data,strict=True):
        require([str(x) if x is not None else "" for x in r]==list(m.values()),"Member ledger "+m["ref"])
    for r,m in zip(tabs["Archives"],table(EVIDENCE/"archives.csv"),strict=True):
        require([str(x) for x in r]==list(m.values()),"Archive ledger "+m["key"])
    ref={m["ref"]:m for m in member_data}
    for r in tabs["Controlling"]:
        for i in (2,4):
            require(r[i+1]==Path(ref[r[i]]["member"]).name,"Controlling source "+r[0])
    for r in tabs["Design cases"]:
        a=next(x for x in table(WS13/"registers/decision.csv") if x["option"]==r[0])
        for j,label in [(2,"b3_floor"),(5,"bolt_set_floor"),(6,"stress_12um"),(7,"smallest_pair_floor"),
                        (8,"median_pair_floor"),(9,"synthetic_pass")]:
            equal(r[j],a[label],label)
        equal(r[3],.20,"Requirement")
        equal(r[4],1000*(r[2]-.20),"Margin µm")
    require([r[0] for r in tabs["Design cases"]]==["A","B","C2","D","E"],"Comparison scope")
    for r,m in zip(tabs["Population"],table(EVIDENCE/"WS08/summary.csv"),strict=True):
        for j,key in enumerate(["N","P","F","U","pass_lower","pass_upper","envelope_low","envelope_high"],1):
            equal(r[j],m[key],key)
        require(r[-1]=="Balanced","Population total")
    require(len(tabs["Station readings"])==8,"Station count")
    for r in tabs["Station readings"]:
        gap=r[0].startswith("GAP")
        side=1 if r[0][-1]=="L" else -1
        require(r[1:4]==[-180 if r[0][-2]=="R" else 180,side*(130 if gap else 126),side*(132 if gap else 136)],
                "Station coordinates")
        require(r[4]==(("+Y" if side==1 else "−Y") if gap else "+Z"),"Sign")
        require(r[5:]==[2 if gap else 0]*7,"Nominal values")
    for r in tabs["Seat weights"]:
        equal(r[-2],1,"Common mode")
        equal(r[-1],1.4625 if r[0][0]=="R" else 2.4625,"Seat gain")
    for row,member in zip(tabs["Model identity"],["M259",None,"M478","M465"],strict=True):
        if member:
            require(str(row[1])==ref[member]["bytes"] and row[2]==ref[member]["sha256"],member)
        else:
            require(row[1]==196006 and row[3]=="Operator-reported","Rebuild evidence")
    inherited=table(WS13/"baseline/sources/12/control/WS12_Open_Items.csv")+table(WS13/"registers/open_items.csv")
    actions={r[0]:r[2] for r in tabs["Qualification"]}
    require(set(actions)=={f"Q{i:02}" for i in range(1,19)} and actions["Q18"]=="DEFERRED","Open scope")
    require(all(x in {"PENDING","DEFERRED","NOT ESTABLISHED"} for x in actions.values()),"Release claim")
    for r,old in zip(tabs["Inherited"],inherited,strict=True):
        require(r[:3]==[old.get("ID",old.get("id")),old["subject"],old["status"]],"Inherited status")
        require(r[-1]==old.get("closure_evidence",old.get("required")) and
                set(r[3].split(", "))<=actions.keys(),"Issue mapping")
    return dict(workbooks=len(FILES),sheets=len(tabs),verified_formula_cells=formulas,
                carried_issues=len(inherited),actions=dict(Counter(actions.values())))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="Also replay executable checks and WS-13 generation")
    parser.add_argument("--receipt",type=Path)
    args=parser.parse_args()
    dest=args.receipt
    if dest:
        require(not dest.exists() and ROOT not in dest.resolve().parents and dest.parent.is_dir(),
                "Use a fresh path outside the sealed directory")
    result=dict(project=STATUS,revision="1.0",start_utc=datetime.now(timezone.utc).isoformat(),
                python=platform.python_version(),system=platform.system(),integrity=check_manifest())
    print("PASS | SHA-256 coverage",result["integrity"]["payload"],flush=True)
    result["numbers"]=reconcile()
    require(result["numbers"]==read(ROOT/"verification/reconciliation.json"),"Saved reconciliation changed")
    result["documents"]=office()
    result["registers"]=registers()
    print("PASS | independent arithmetic, original classifications, report and workbook controls",flush=True)
    runs=read(ROOT/"verification/predecessor_runs.json")
    require(set(runs)=={"01","02","03","04","05","06","10","11","12"} and
            all(x["code"]==0 for x in runs.values()),"Historical replay receipt")
    if args.full:
        from replay_sources import replay
        raw=replay(True)
        for key,item in raw.items():
            if key!="13":
                item["stdout_sha256"]=digest(item.pop("stdout").encode("utf-8"))
        result["replay"]=raw
    require(result["integrity"]==check_manifest(),"Input bytes changed")
    result.update(status="PASS",mode="FULL" if args.full else "CHECK",
                  finish_utc=datetime.now(timezone.utc).isoformat(),
                  limits=["Native NX evidence pending","Windows rebuild operator-reported",
                          "Original 110 unresolved","Physical and production qualification open"])
    if dest:
        with dest.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2,allow_nan=False)
    print("PASS | WS-14",result["mode"],"digital verification")


if __name__=="__main__":
    main()

