"""Audit the WS-02 revision 0.1 engineering workbook using only Python 3.8+.

Run: python verify_ws02.py [path/to/WS02_Architecture_Registers.xlsx]
The checks cover baseline and architecture consistency, not manufactured fit.
Save a recalculated workbook before running the audit after a spreadsheet edit.
"""
import argparse
import math
import posixpath
import re
import sys
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

def check(test, message):
    if not test:
        raise ValueError(message)

def equal(actual, expected, label):
    check(math.isclose(float(actual), float(expected), rel_tol=0.0, abs_tol=1e-9),
          f"{label}: expected {expected}, found {actual}")

def read_book(path):
    """Read table headers from row four and the saved values beneath them."""
    with ZipFile(path) as archive:
        check(archive.testzip() is None, "Damaged ZIP member.")
        xl = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = {r.attrib["Id"]:r.attrib["Target"] for r in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))}
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = ["".join(n.text or "" for n in el.iter(S+"t"))
                      for el in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        sheets = {}
        for sh in xl.find(S+"sheets"):
            target = rels[sh.attrib[R+"id"]]
            member = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl",target))
            records = []
            headings = {}
            data = ET.fromstring(archive.read(member)).find(S+"sheetData")
            for r in data:
                number = int(r.attrib["r"])
                if number < 4:
                    continue
                cells = {}
                for c in r.findall(S+"c"):
                    column = re.match(r"[A-Z]+", c.attrib["r"]).group()
                    kind, value = c.get("t","n"), c.findtext(S+"v","")
                    if kind == "s":
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = "".join(t.text or "" for t in c.iter(S+"t"))
                    elif kind == "e":
                        raise ValueError(f"Spreadsheet error at {sh.get('name')}!{c.get('r')}: {value}")
                    elif kind == "n" and value:
                        value = float(value)
                    cells[column] = value
                if number == 4:
                    headings = cells
                elif cells.get("A","") != "":
                    records.append({label:cells.get(col,"") for col,label in headings.items()})
            sheets[sh.attrib["name"]] = records
        return sheets

def index(rows, key):
    answer = {r[key]:r for r in rows}
    check(len(answer)==len(rows) and "" not in answer, f"Missing or duplicate {key}")
    return answer

def tokens(value):
    return {v.strip() for v in value.split(",") if v.strip()}

def rank(rows):
    matrix = [[Fraction(v) for v in row] for row in rows]
    r = 0
    for col in range(len(matrix[0])):
        pivot = next((i for i in range(r,len(matrix)) if matrix[i][col]),None)
        if pivot is None:
            continue
        matrix[r], matrix[pivot] = matrix[pivot], matrix[r]
        div = matrix[r][col]
        matrix[r] = [v/div for v in matrix[r]]
        for i, vals in enumerate(matrix):
            if i != r:
                factor = vals[col]
                matrix[i] = [a-factor*b for a,b in zip(vals,matrix[r])]
        r += 1
    return r

def audit(book):
    keycols={"Requirements":"Output ID","Components":"Component ID","Features":"Feature ID","Interfaces":"Interface ID",
             "Contributors":"Contributor ID","Stations":"Station ID","Dependencies":"Dependency ID","Inspection":"Method ID",
             "Decisions":"Decision ID","Open items":"Item ID","Checklist":"Item ID","Tracker":"Workstream","Priorities":"Priority ID"}
    check(set(book)==set(keycols)|{"Interface inputs"},"Missing or unexpected worksheet.")
    idx={name:index(book[name],key) for name,key in keycols.items()}
    comp, feat, inter, dims = [idx[n] for n in ("Components","Features","Interfaces","Contributors")]
    methods, outs = set(idx["Inspection"]), {"F1","F2","F3","F4"}
    check(set(idx["Requirements"])==outs,"F1–F4 coverage changed.")
    for name in ("Features","Interfaces","Contributors"):
        for r in book[name]:
            check(r["Method ID"] in methods and tokens(r["Output IDs"])<=outs and tokens(r["Output IDs"]),
                  f"Invalid output or method at {next(iter(r.values()))}")
    for k,r in comp.items():
        check(r["Parent"]=="—" or r["Parent"] in comp,f"Unknown parent of {k}")
    for k,r in feat.items():
        check(r["Component ID"] in comp,f"Unknown owner of {k}")
    for k,r in dims.items():
        check(all(v!="" for v in r.values()),f"Missing contributor field in {k}")
        check(r["Feature ID"] in feat and feat[r["Feature ID"]]["Component ID"]==r["Component ID"],f"Contributor owner: {k}")
        check(r["Status"] in ("Proposed","Confirmed"),f"Invalid contributor status at {k}")
        check(r["Criticality"] in ("Critical","Significant","Secondary"),f"Invalid contributor priority at {k}")
        if r["Nominal"]=="TBD" or r["Source"].startswith("WS-02"):
            check(r["Status"]=="Proposed",f"Approval needed for {k}")
        else:
            check(r["Status"]=="Confirmed" and "WS-01" in r["Source"],f"Invalid nominal provenance at {k}")
    for k,r in inter.items():
        for side in ("A","B"):
            check(r["Feature "+side] in feat and feat[r["Feature "+side]]["Component ID"]==r["Component "+side],f"Interface ownership: {k}/{side}")
        check(r["Station feature"]=="—" or r["Station feature"] in feat,f"Unknown station in {k}")
        check(all(v!="" for v in r.values()),f"Missing interface field in {k}")
    links=[(r["Interface ID"],r["Contributor ID"]) for r in book["Interface inputs"]]
    check(len(links)==len(set(links)), "Duplicate interface–contributor link.")
    check({a for a,b in links}==set(inter) and {b for a,b in links}==set(dims),"Missing or orphan register links.")
    for i,k in links:
        check(tokens(inter[i]["Output IDs"]) & tokens(dims[k]["Output IDs"]),f"Output-incompatible link {i} -> {k}")
    known=set(feat)|set(inter)|set(dims)|outs
    for r in book["Dependencies"]:
        check(tokens(r["Source IDs"])<=known and tokens(r["Affected IDs"])<=known,"Unresolved dependency.")
    for r in book["Priorities"]:
        check(tokens(r["Interface IDs"])<=set(inter),"Unresolved priority interface.")
    check(set(idx["Checklist"])=={f"K{i:02}" for i in range(1,11)},"Ten-deliverable checklist incomplete.")
    check(set(idx["Tracker"])=={f"WS-{i:02}" for i in range(1,15)},"Workstream tracker incomplete.")
    for k,r in idx["Tracker"].items():
        expected=("COMPLETED","VERIFIED") if k in ("WS-01","WS-02") else ("NOT STARTED","NOT STARTED")
        check((r["Delivery status"],r["Verification status"])==expected,f"Stage status {k}")
    print(f"PASS  {len(comp)} component/group records, {len(feat)} features, {len(inter)} interfaces, "
          f"{len(dims)} contributors and {len(links)} interface–contributor links.")

    def nominal(id):
        return dims["D-"+id]["Nominal"]
    def xy(id):
        return nominal(id+"-X"),nominal(id+"-Y")
    def endpoints(interface,a,b):
        r=inter[interface]
        check((r["Feature A"],r["Feature B"])==(a,b),f"Incorrect mating pair {interface}")
    def wired(interface,*ids):
        for id in ids:
            check((interface,"D-"+id) in linkset, f"Missing required input {interface}: {id}")
    linkset=set(links)
    anchors={"TR-ENV-W":260,"TR-ENV-L":400,"CR-OPEN-W":264,"TR-ROUND-DIA":10.2,
             "TR-SLOT-S-W":10.2,"TR-SLOT-E-L":14,"TR-SLOT-AZ":0,"TR-FLG-R-T":8,"TR-FLG-F-T":8}
    for k,ex in anchors.items():
        equal(nominal(k),ex,k)
    seats=[]
    for i,(x,y) in enumerate(((-160,-90),(-160,90),(160,0)),1):
        for name in ("CR-SEAT","TR-PAD","CR-REC","TR-BORE"):
            check(xy(f"{name}-{i}")== (x,y),f"Station mismatch: {name}-{i}")
        seats.append(xy(f"CR-SEAT-{i}"))
        for name in ("CR-SEAT","TR-PAD"):
            equal(nominal(f"{name}-{i}-Z"),0,"Seat level")
        endpoints(f"I-SEAT-{i}",f"CR-SEAT-{i}",f"TR-PAD-{i}")
        endpoints(f"I-BOLT-{i}",f"BL-ENV-{i}",f"TR-BORE-{i}")
        endpoints(f"I-GUIDE-{i}",f"CR-REC-{i}",f"BL-THR-{i}")
        endpoints(f"I-CLAMP-{i}",f"BL-BEAR-{i}",f"TR-CLAMP-{i}")
        wired(f"I-BOLT-{i}",f"CR-REC-{i}-X",f"TR-BORE-{i}-DIA",f"BL-ENV-{i}-DIA","AS-POSE-RZ",
              ("TR-FLG-R-T" if i<3 else "TR-FLG-F-T"))
        equal(nominal(f"TR-BORE-{i}-DIA"),9,"Bore")
        equal(nominal(f"BL-ENV-{i}-DIA"),8,"Bolt")
        equal((nominal(f"TR-BORE-{i}-DIA")-nominal(f"BL-ENV-{i}-DIA"))/2,.50,"Nominal bolt radial margin")
    for i,(x,tr) in enumerate(((-150,"TR-ROUND"),(150,"TR-SLOT")),1):
        check(xy(f"CR-PIN-{i}")==xy(tr)==(x,-55),"Locator coordinate mismatch")
        equal(nominal(f"CR-PIN-{i}-DIA"),10,"Pin diameter")
        equal(nominal(f"CR-PIN-{i}-ENG"),6,"Pin engagement")
        endpoints(f"I-LOC-{i}",f"CR-PIN-{i}",tr)
    w=nominal("TR-SLOT-S-W"); length=nominal("TR-SLOT-E-L"); pin=nominal("CR-PIN-2-DIA")
    a=(length-w)/2; side=(w-pin)/2
    equal(a,nominal("TR-SLOT-E-A"),"Segment half-length")
    equal(w/2,nominal("TR-SLOT-E-RAD"),"End radius")
    equal((nominal("TR-ROUND-DIA")-nominal("CR-PIN-1-DIA"))/2,.10,"Round radial clearance")
    equal(side,.10,"Slot side clearance"); equal(a+side,2,"Axial travel on centreline")
    def slot_margin(x,y):
        return side-math.hypot(max(abs(x)-a,0),y)
    for x,y in [(2,0),(-2,0),(0,.10),(0,-.10)]:
        equal(slot_margin(x,y),0,"Boundary contact")
    check(slot_margin(2,.10)<0,"Independent axial and transverse slot limits falsely admit a corner.")
    print("PASS  Three labelled bolt chains, both 6 mm pin spans, 8 mm flanges and rounded-slot boundary cases.")

    seatrows=[[0,0,1,y,-x,0] for x,y in seats]
    x1,y1=xy("CR-PIN-1"); x2,y2=xy("CR-PIN-2")
    locatorrows=[[1,0,0,0,0,-y1],[0,1,0,0,0,x1],[0,1,0,0,0,x2]]
    check([rank(seatrows),rank(seatrows+locatorrows[:2]),rank(seatrows+locatorrows)]==[3,5,6],"Ideal constraint ranks.")
    equal(x2-x1,300,"Yaw lever arm")
    check(y1==y2,"Slot direction must be along the locator baseline.")
    check(set(idx["Stations"])=={"RL","RR","FL","FR"},"Station identity set.")
    for k,r in idx["Stations"].items():
        s=1 if k.endswith("L") else -1
        x=-180 if k.startswith("R") else 180
        suffix=k[-1]
        for label,ex in (("X (mm)",x),("Side sign",s),("Gap Z (mm)",4),("Tray probe Y (mm)",126*s),
                        ("Rail probe Y (mm)",136*s),("Rail wall Y (mm)",132*s),("Tray edge Y (mm)",130*s),
                        ("Nominal gap (mm)",2),("Nominal flush (mm)",0)):
            equal(r[label],ex,k+" "+label)
        for key,ex in ((f"GAP-{k}-X",x),(f"FLUSH-{k}-X",x),(f"FLUSH-{k}-TY",126*s),
                       (f"FLUSH-{k}-CY",136*s),(f"GAP-{k}-Z",4),(f"CR-LAND-{suffix}-W",12),
                       (f"TR-LAND-{suffix}-Z",8),(f"CR-LAND-{suffix}-Z",8)):
            equal(nominal(key),ex,key)
        endpoints("I-GAP-"+k,"CR-WALL-"+suffix,"TR-EDGE-"+suffix)
        endpoints("I-FLUSH-"+k,"CR-LAND-"+suffix,"TR-LAND-"+suffix)
        check(r["Gap feature"]==inter["I-GAP-"+k]["Station feature"]=="GAP-"+k and
              r["Flush feature"]==inter["I-FLUSH-"+k]["Station feature"]=="FLUSH-"+k,"Station link mismatch")
        gap=s*(r["Rail wall Y (mm)"]-r["Tray edge Y (mm)"])
        equal(gap,r["Nominal gap (mm)"],"Signed gap closure")
        equal(s*(r["Rail wall Y (mm)"]-(r["Tray edge Y (mm)"]+.1)),2-s*.1,"Lateral sign perturbation")
        # Invert the seat triangle using signed areas, independently of the printed weights.
        def cross(a,b,c):
            return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        p=(x,r["Tray probe Y (mm)"]); A,B,C=seats
        weights=[cross(p,B,C)/cross(A,B,C),cross(A,p,C)/cross(A,B,C),cross(A,B,p)/cross(A,B,C)]
        equal(sum(weights),1,"Common-height reproduction")
        for j in (0,1):
            equal(sum(wi*pt[j] for wi,pt in zip(weights,seats)),p[j],"Linear plane reproduction")
        check(min(weights)<0,"Flush probe should extrapolate the seat plane.")
        explicit_c=(x+160)/320
        explicit_a=(1-explicit_c-p[1]/90)/2
        explicit_b=(1-explicit_c+p[1]/90)/2
        for result, independent in zip((explicit_a,explicit_b,explicit_c),weights):
            equal(result,independent,k+" seat interpolation shape function")
        if k=="FL":
            for obtained,ex in zip(weights,(-.73125,.66875,1.0625)):
                equal(obtained,ex,"Published front-left seat coefficient")
    for k,ex in {"F1":("—","—"),"F2":(.2,"—"),"F3":(1.,3.),"F4":(-.5,.5)}.items():
        r=idx["Requirements"][k]
        check((r["Lower limit (mm)"],r["Upper limit (mm)"])==ex,"Incorrect registered service limits for "+k)
    for k,strings in {"F2":("0.20",),"F3":("1.00","3.00"),"F4":("−0.50","+0.50")}.items():
        check(all(v in idx["Requirements"][k]["Assembly rule"] for v in strings),"Conflicting service-limit text for "+k)
    print("PASS  Ideal constraint ranks 3 → 5 → 6, four signed gaps, four paired flush readings and seat-plane extrapolation.")
    print("PASS  Architecture only. All-pose manufacturing conformity and physical inspection remain open.")

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",nargs="?",type=Path,default=Path(__file__).with_name("WS02_Architecture_Registers.xlsx"))
    try:
        audit(read_book(parser.parse_args().workbook))
    except (KeyError, OSError, ValueError) as exc:
        sys.exit("FAIL  "+str(exc))
