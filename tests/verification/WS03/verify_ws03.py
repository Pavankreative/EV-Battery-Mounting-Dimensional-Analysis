"""Verify WS-03 revision 0.1 using the Python 3 standard library (3.8+).

Usage:
    python verify_ws03.py
    python verify_ws03.py WS03_GDT_Registers.xlsx --baseline WS02_Architecture_Registers.xlsx
    python verify_ws03.py --self-test

The default comparison uses fingerprints of the accepted WS-02 register fields.
Save the recalculated workbook before checking edits. This checks the logical
proposal and nominal references. It does not certify ASME notation or hardware.
"""
import hashlib
import json
from copy import deepcopy
import argparse
import math
import posixpath
import re
import sys
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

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

# (WS-03 register, WS-02 register, WS-03 field names). Most field names are unchanged.
PRESERVED = {
    "Feature trace": ("Features", "Feature ID|Component ID|Feature or geometry|Output IDs"),
    "Interface trace": ("Interfaces", "Interface ID|Component A|Component B|Feature A|Feature B|Output IDs|Station feature"),
    "Contributor trace": ("Contributors", "Contributor ID|Component ID|Feature ID|Dimensional parameter|Nominal|Unit|Direction|Output IDs|Source|Baseline status|Model use"),
    "Components": ("Components", "Component ID|Description|Parent|Scope and ownership"),
    "Legacy links": ("Interface inputs", "Interface ID|Contributor ID"),
    "Stations": ("Stations", "Station ID|Side|X (mm)|Side sign|Gap feature|Gap Z (mm)|Flush feature|Tray probe Y (mm)|Rail probe Y (mm)|Rail wall Y (mm)|Tray edge Y (mm)|Nominal gap (mm)|Nominal flush (mm)"),
    "Requirements": ("Requirements", "Output ID|Functional output|Assembly rule|Centred nominal|Scope of evidence|Lower limit (mm)|Upper limit (mm)"),
    "Open items": ("Open items", "Item ID|WS-02 definition"),
}
OLD_FIELD = {"Baseline status":"Status", "WS-02 definition":"Required definition"}


def fingerprint(rows, fields):
    # Retain exact text, normalize the numeric representation, and allow row sorting.
    def normalize(value):
        return ["number", format(value, ".15g")] if isinstance(value, (float, int)) else ["text", value]
    lines = [json.dumps([normalize(row[field]) for field in fields], ensure_ascii=False,
                        separators=(",", ":")) for row in rows]
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def source_hashes(source):
    return {name: fingerprint(source[old], [OLD_FIELD.get(k,k) for k in fields.split("|")])
            for name,(old,fields) in PRESERVED.items()}


BASELINE_HASHES = {'Feature trace': 'e16a1d8b429f795b4442de5637ef917e2c7d4f28dba61cee94e35179b10eadb2',
 'Interface trace': '3aa94ee37dda700029d60f4884685b7e7632a6c987bfcc5bcb805c117994cc18',
 'Contributor trace': '9c88642968b418c66e2039a4ed1cffa0316991e0b14251af1e8aeeddb00c6b9d',
 'Components': 'c81eaa9e88df7746ec336e656e81448971f2ad9bc4d7c8632ef777b4eeed0018',
 'Legacy links': '4890b93ccab9c2fb99a4314ad6e9d61adbe138a4875d70fd385142d4a702b8f6',
 'Stations': '707be92cacc5912889b9d0cc7e09ef647989d2a50a03198922eaedffeda96d13',
 'Requirements': 'd8e77ef396d8f203b5fa7992d1e633f3626fd1d46a4b83baa7d063b79a944f0f',
 'Open items': '211f10b7cbcebea87078ec0f7f1a10f426ac71d76868a77f8abb010cbe11caed'}


def references(row, field, valid):
    actual = tokens(row[field])
    check(actual and actual <= set(valid), f"Unresolved {field} in {next(iter(row.values()))}")
    return actual


def audit(book, baseline=None):
    primary_keys = {
        "Datum frames":"Datum", "Control matrix":"Control ID", "Alternatives":"Option ID",
        "Inspection":"Method ID", "Open items":"Item ID", "Feature trace":"Feature ID",
        "Interface trace":"Interface ID", "Contributor trace":"Contributor ID", "Frame coordinates":"Point ID",
        "Stations":"Station ID", "Components":"Component ID", "Requirements":"Output ID",
        "Standard review":"Check ID", "Decisions":"Decision ID", "Review checklist":"Item ID","Tracker":"Workstream",
    }
    check(set(book) == set(primary_keys)|{"Legacy links"}, "Worksheet set has changed.")
    for name, (_, fields) in PRESERVED.items():
        check(fingerprint(book[name], fields.split("|")) == BASELINE_HASHES[name],
              f"Accepted WS-02 field, ID, relationship or nominal has changed: {name}")
    if baseline is not None:
        check(source_hashes(baseline) == BASELINE_HASHES, "Supplied WS-02 baseline differs from accepted revision 0.1.")
    ix = {name:index(book[name], key) for name,key in primary_keys.items()}
    frames,controls = ix["Datum frames"],ix["Control matrix"]
    features,interfaces,dims = ix["Feature trace"],ix["Interface trace"],ix["Contributor trace"]
    opens,methods,outs = ix["Open items"],ix["Inspection"],ix["Requirements"]
    expected_support = {"A":{"CR-SEAT-1","CR-SEAT-2","CR-SEAT-3"}, "B":{"CR-PIN-1"},
                        "C":{"CR-PIN-2"}, "D":{"TR-PAD-1","TR-PAD-2","TR-PAD-3"},
                        "E":{"TR-ROUND"}, "F":{"TR-SLOT-S"}}
    check(set(frames) == set(expected_support), "Datum label set.")
    for i,letter in enumerate("ABCDEF"):
        r=frames[letter]
        check(r["Drawing"] == ("Cradle" if i<3 else "Tray"), f"Datum owner {letter}")
        check(r["Precedence"] == ("Primary","Secondary","Tertiary")[i%3], f"Precedence {letter}")
        check(tokens(r["New DOF fixed"]) == ({"Tz","Rx","Ry"},{"Tx","Ty"},{"Rz"})[i%3], f"DOF assignment {letter}")
        check(tokens(r["Feature IDs"]) == expected_support[letter], f"Datum feature {letter}")
        references(r,"Method IDs",methods)
    reverse = {fid:set() for fid in features}
    expected_bases = {1:"—",2:"—",3:"—",4:"—",5:"—",6:"A",7:"A B",8:"—",9:"—",10:"D",
                      11:"—",12:"—",13:"D E",14:"D E F",15:"Assembly",16:"A B C",17:"A B C",
                      18:"—",19:"D E F",20:"—",21:"—",22:"D",23:"A B C",24:"D E F",25:"A B C",
                      26:"D E F",27:"Assembly",28:"Receiver axis",29:"Assembly",30:"Build witness",
                      31:"Assembly",32:"Assembly",33:"Assembly",34:"Build witness",35:"Assembly"}
    check(set(controls)=={f"GC-{n:02}" for n in expected_bases}, "Control sequence incomplete.")
    for k,r in controls.items():
        n=int(k[-2:])
        check(all(v!="" for v in r.values()), f"Incomplete control {k}")
        refs=references(r,"Feature IDs",features)
        check(references(r,"Component IDs",ix["Components"]) == {features[f]["Component ID"] for f in refs},
              f"Control/part ownership {k}")
        check(r["Datum references"]==expected_bases[n], f"Datum sequence or frame {k}")
        conditional = n in {3,4,8,11,17,20,22}
        if n in {5,9,12,18,21}:
            role = "Size"
        elif n in {15,27,28,29,31,32,33,35}:
            role = "Functional check"
        elif n in {30,34}:
            role = "Build evidence"
        else:
            role = "Geometric"
        check(r["Role"]==role, f"Control type {k}")
        expected_status = "Conditional" if conditional else "Proposed method" if r["Role"] in {"Build evidence","Functional check"} else "Proposed"
        check(r["Status"]==expected_status, f"Proposal/conditional status {k}")
        references(r,"Open items",opens)
        m=references(r,"Method IDs",methods)
        affected=references(r,"Output IDs",outs)
        check(affected <= set.union(*(tokens(methods[j]["Output IDs"]) for j in m)), f"Inspection coverage {k}")
        for f in refs:
            reverse[f].add(k)
        if r["Role"] == "Geometric" and r["Datum references"] != "—":
            labels = r["Datum references"].split()
            supports = set.union(*(expected_support[d] for d in labels))
            check(not (refs & supports), f"Geometric self-reference in {k}")
            prefix = "CR-" if labels[0] == "A" else "TR-"
            check(all(f.startswith(prefix) for f in refs), f"Cross-drawing reference in {k}")
    for n in (6,7,10,16,19):
        check("⌀t_" in controls[f"GC-{n:02}"]["Zone or basis"],"Missing diametrical zone for axis.")
    check("⌀" not in controls["GC-13"]["Zone or basis"] and "two-plane" in controls["GC-13"]["Control or verification"],
          "The slot width requires a non-diametrical two-plane zone.")
    check(tokens(controls["GC-14"]["Feature IDs"])=={"TR-SLOT-E"},"End profile must exclude the datum sides.")
    check("fore–aft relieved" in frames["C"]["Counterpart and setup"] and "Relieve both ends" in frames["F"]["Counterpart and setup"],
          "Special tertiary counterpart lacks longitudinal relief.")
    for fid, row in features.items():
        check(reverse[fid] and reverse[fid]==references(row,"Control IDs",controls), f"Direct feature mapping {fid}")
        labels=[letter for letter,feats in expected_support.items() if fid in feats]
        check(row["Datum label"]==(labels[0] if labels else "—"), f"Feature datum label {fid}")
    for r in interfaces.values():
        ids=references(r,"Control IDs",controls)
        met=set.union(*(tokens(controls[k]["Method IDs"]) for k in ids))
        check(met==references(r,"Inspection IDs",methods), f"Interface inspection coverage {r['Interface ID']}")
        for side in ("A","B"):
            check(features[r["Feature "+side]]["Component ID"]==r["Component "+side], "Interface endpoint owner.")
        check(reverse[r["Feature A"]] | reverse[r["Feature B"]] <= ids, "Missing direct interface provisions.")
    check({"GC-07","GC-12","GC-13","GC-14","GC-15","GC-31"}<=tokens(interfaces["I-LOC-2"]["Control IDs"]),
          "Straight sides and rounded ends must both reach the second mating interface.")
    for n in (1,2,3):
        check({"GC-16","GC-18","GC-19","GC-21","GC-31","GC-35"} <= tokens(interfaces[f"I-BOLT-{n}"]["Control IDs"]),
              "Incomplete bolt path.")
    check(len([r for r in dims.values() if r["Nominal"]=="TBD"])==24,"Unapproved geometry count changed.")
    for r in dims.values():
        fid=r["Feature ID"]
        check(r["Component ID"]==features[fid]["Component ID"],"Contributor ownership.")
        allowed=set(reverse[fid])
        if fid=="TR-SLOT":
            allowed |= reverse["TR-SLOT-S"]|reverse["TR-SLOT-E"]
        check(references(r,"Control IDs",controls)<=allowed, f"Contributor feature/control link {r['Contributor ID']}")
        check(r["Datum role"]==features[fid]["Datum label"],"Contributor datum role.")
        if r["Nominal"]=="TBD":
            check(r["Baseline status"]=="Proposed","Unapproved nominal acquired a release status.")
    expected_open = {"O01":"Provisional during WS-03", "O02":"Must resolve before scheme finalization",
                     "O03":"CAD or inspection development", "O04":"CAD or inspection development",
                     "O05":"Must resolve before scheme finalization", "O06":"Must resolve before scheme finalization",
                     "O07":"Provisional during WS-03"}
    check({k:r["Primary disposition"] for k,r in opens.items()}==expected_open,"Open-item disposition.")
    check(set(methods)=={f"M{i:02}" for i in range(1,13)},"Inspection inventory.")
    for r in methods.values():
        check(r["Physical status"]=="Proposed / no physical measurement" and all(r.values()),"Inspection status or field.")
    for name,prefix,count in (("Standard review","S",6),("Review checklist","W3-",14),("Alternatives","ALT-",7),
                              ("Decisions","WS03-D",9)):
        check(set(ix[name])=={f"{prefix}{i:02}" for i in range(1,count+1)}, f"Record coverage {name}.")
    check(set.union(*(tokens(r["Method IDs"]) for r in controls.values()))==set(methods),
          "An inspection method has no control or evidence role.")
    for r in ix["Review checklist"].values():
        check(r["Status"]=="VERIFIED / strategy only", "Checklist scope.")
    for r in ix["Standard review"].values():
        check(r["Disposition"]=="Open for drawing release","Licensed review status.")
    for i in range(1,15):
        r=ix["Tracker"][f"WS-{i:02}"]
        state=("COMPLETED","VERIFIED") if i<=3 else ("NOT STARTED","NOT STARTED")
        check((r["Delivery status"],r["Verification status"])==state,"Tracker scope.")
    verify_geometry(ix)


def verify_geometry(ix):
    dimensions=ix["Contributor trace"]
    def nominal(name):
        return dimensions["D-"+name]["Nominal"]
    def xy(name):
        return nominal(name+"-X"),nominal(name+"-Y")
    points=ix["Frame coordinates"]
    stations=ix["Stations"]
    seats=[xy(f"CR-SEAT-{n}") for n in (1,2,3)]
    p1,p2=xy("CR-PIN-1"),xy("CR-PIN-2")
    expected={"P1":p1,"P2":p2}
    for i,pt in enumerate(seats,1):
        expected[f"S{i}"]=pt
        check(pt==xy(f"TR-PAD-{i}")==xy(f"CR-REC-{i}")==xy(f"TR-BORE-{i}"), "Seat/hole nominal overlap.")
    check(xy("TR-ROUND")==p1 and xy("TR-SLOT")==p2, "Locator correspondence.")
    equal(p2[0]-p1[0],300,"Clocking baseline");equal(p2[1]-p1[1],0,"Clocking direction")
    for st,r in stations.items():
        for side,col in (("tray","Tray probe Y (mm)"),("rail","Rail probe Y (mm)")):
            expected[st+"-"+side]=(r["X (mm)"],r[col])
    check(set(expected)==set(points),"Nominal coordinate crosswalk.")
    for k,(x,y) in expected.items():
        pt=points[k]
        for key,val in (("X project (mm)",x),("Y project (mm)",y),("X local (mm)",x-p1[0]),("Y local (mm)",y-p1[1])):
            equal(pt[key],val,k+" "+key)
        equal(pt["X local (mm)"]+p1[0],x,"Return transfer X")
        equal(pt["Y local (mm)"]+p1[1],y,"Return transfer Y")
    # Small-motion compatibility rows in project coordinates at the primary plane.
    support=[[0,0,1,y,-x,0] for x,y in seats]
    secondary=[[1,0,0,0,0,-p1[1]],[0,1,0,0,0,p1[0]]]
    tertiary=[[0,1,0,0,0,p2[0]]]
    check([rank(support),rank(support+secondary),rank(support+secondary+tertiary)]==[3,5,6],"Ideal rank progression.")
    # Manufactured pitch error along the locator line has no independent reaction from the clock jaws.
    angle=lambda dx,dy:math.atan2(p2[1]-p1[1]+dy,p2[0]-p1[0]+dx)
    equal(angle(1,0),0,"Pure longitudinal offset produces no clock")
    check(angle(0,1)>0 and angle(0,-1)<0,"Opposite transverse shifts must clock oppositely.")
    length,width = nominal("TR-SLOT-E-L"),nominal("TR-SLOT-S-W")
    a=(length-width)/2
    c=(width-nominal("CR-PIN-2-DIA"))/2
    equal(2*a,3.8,"Fore-aft straight surface length")
    equal(c,.1,"Slot transverse clearance")
    equal((nominal("TR-ROUND-DIA")-nominal("CR-PIN-1-DIA"))/2,.1,"P1 clearance")
    for x,y in ((0,c),(0,-c),(2,0),(-2,0)):
        equal(math.hypot(max(abs(x)-a,0),y),c,"Obround tangent")
    check(math.hypot(2-a,c)>c,"Corner cannot be admitted.")
    for n in (1,2):
        equal(nominal(f"CR-PIN-{n}-ENG"),6,"Pin straight span")
    for n in (1,2,3):
        equal(nominal("TR-FLG-"+("R" if n<3 else "F")+"-T"),8,"Pierced span")
        margin=(nominal(f"TR-BORE-{n}-DIA")-nominal(f"BL-ENV-{n}-DIA"))/2
        equal(margin,.50,"Centered full-depth radial margin")
    equal(ix["Requirements"]["F2"]["Lower limit (mm)"],.20,"Minimum functional radial reserve")
    for k,r in stations.items():
        sign=r["Side sign"]
        equal(sign*(r["Rail wall Y (mm)"]-r["Tray edge Y (mm)"]),r["Nominal gap (mm)"],"Station gap")
        side=k[-1]
        equal(nominal(f"TR-LAND-{side}-Z")-nominal(f"CR-LAND-{side}-Z"),r["Nominal flush (mm)"],"Station flush")
        # Barycentric coordinates from signed areas; negative weight identifies extrapolation.
        pt=(r["X (mm)"],r["Tray probe Y (mm)"])
        a0,b0,c0=seats
        def area(a,b,c):
            return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        w=[area(pt,b0,c0),area(a0,pt,c0),area(a0,b0,pt)]
        w=[v/area(a0,b0,c0) for v in w]
        equal(sum(w),1,"Seat coefficients reproduce a level plane")
        check(min(w)<0,"Probe outside seat triangle")
        for j in (0,1):
            equal(sum(v*s[j] for v,s in zip(w,seats)),pt[j],"Reconstruct probe location")
        if k=="FL":
            for v,t in zip(w,(-.73125,.66875,1.0625)):
                equal(v,t,"Front-left weights")


def verify_formula_cells(path):
    """Ensure nominal transfer/gauge readings use live Excel formulas with saved values."""
    with ZipFile(path) as archive:
        workbook=ET.fromstring(archive.read("xl/workbook.xml"))
        rels={r.attrib["Id"]:r.attrib["Target"] for r in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))}
        names={s.get("name"):rels[s.get(R+"id")] for s in workbook.find(S+"sheets")}
        for sheet,columns,last in (("Frame coordinates","EF",17),("Stations","CFHIJKLM",8)):
            target=names[sheet]
            member=target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl",target))
            cells=ET.fromstring(archive.read(member)).findall(".//"+S+"c")
            formulas={c.get("r") for c in cells if c.find(S+"f") is not None and c.findtext(S+"v","")!=""}
            needed={f"{col}{row}" for col in columns for row in range(5,last+1)}
            check(needed<=formulas, f"Missing calculated cell in {sheet}: {sorted(needed-formulas)}")


def regression_checks(book):
    edits=[("Control matrix","GC-07","Datum references","A B C"),
           ("Control matrix","GC-19","Datum references","A B C"),
           ("Frame coordinates","FL-tray","Y local (mm)",-71),
           ("Feature trace","TR-ROUND","Control IDs","GC-99"),
           ("Control matrix","GC-16","Status","Approved"),
           ("Datum frames","F","Feature IDs","TR-SLOT-E"),
           ("Contributor trace","D-TR-SLOT-E-L","Nominal",15)]
    for sheet,key,field,bad in edits:
        modified=deepcopy(book)
        row=next(r for r in modified[sheet] if next(iter(r.values()))==key)
        row[field]=bad
        try:
            audit(modified)
        except ValueError:
            continue
        raise ValueError(f"Test edit unexpectedly passed: {sheet}/{key}/{field}")
    return len(edits)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",nargs="?",type=Path,default=Path(__file__).with_name("WS03_GDT_Registers.xlsx"))
    parser.add_argument("--baseline",type=Path,help="Optional original WS-02 Rev 0.1 workbook")
    parser.add_argument("--self-test",action="store_true",help="Check rejection of seven altered in-memory records")
    args=parser.parse_args()
    try:
        verify_formula_cells(args.workbook)
        data=read_book(args.workbook)
        audit(data, read_book(args.baseline) if args.baseline else None)
        print("PASS  Eight accepted WS-02 field groups, including 57 features, 29 interfaces, 189 contributors, 576 links and four stations.")
        print("PASS  Six datums, 35 provisions, 12 inspection methods, seven open-item dispositions, feature/control ownership and stage status.")
        print("PASS  Ideal ranks 3/5/6, directional clocking, 13 nominal coordinate transfers, slot ends, three centred bolt margins and four gap/flush stations.")
        if args.self_test:
            print(f"PASS  All {regression_checks(data)} deliberate edits were rejected.")
        print("Scope: analytical and logical strategy verification. Licensed drawing review and physical qualification remain open.")
    except (ValueError, OSError, KeyError, IndexError, BadZipFile, ET.ParseError) as exc:
        print(f"FAIL  {exc}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
