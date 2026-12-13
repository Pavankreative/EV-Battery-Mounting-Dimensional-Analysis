"""Reconcile frozen source outputs by a separate calculation. Units mm, rad and mm².
This module does not import the WS-13 model, its decision routine or its test functions.
"""
import csv
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
WS13 = ROOT / "engineering" / "WS13"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def equal(value, target, label, tol=2e-11):
    require(math.isclose(float(value), float(target), abs_tol=tol, rel_tol=0),
            f"{label}: {value} vs {target}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def source_control():
    member_rows = table(EVIDENCE / "members.csv")
    data = {a["ref"]: a for a in member_rows}
    require(len(data) == len(member_rows) == 546, "Source member IDs")
    seen, blobs = {}, {}
    sources = table(EVIDENCE / "archives.csv")
    require(len(sources) == 12 and sum(int(r["entries"]) for r in sources) == 546, "Source set")
    require(len(table(EVIDENCE / "workspace_matches.csv")) == 244, "Workspace match count")
    for row in sources:
        key = row["key"]
        require(int(row["entries"]) == sum(a["member"].startswith(key+"!/") for a in member_rows),
                "Container count "+key)
        if key in ("11", "12"):
            raw = (ROOT/row["location"]).read_bytes()
            require(digest(raw) == row["sha256"] and len(raw) == int(row["bytes"]), key)
        if key == "13":
            receipt = read(EVIDENCE/"WS13_Closure_Verification_Receipt.json")
            require(receipt["archive_sha256"] == row["sha256"], "WS13 receipt")
    for ref, item in data.items():
        h, path = item["sha256"], item["portable_locator"]
        require(item["same_bytes_as"] == seen.get(h, ""), "Duplicate "+ref)
        seen.setdefault(h, ref)
        if path.startswith("External"):
            continue
        parts = path.split("!/")
        content = (ROOT/parts[0]).read_bytes()
        for entry in parts[1:]:
            with ZipFile(io.BytesIO(content)) as z:
                content = z.read(entry)
        require(len(content) == int(item["bytes"]) and digest(content) == h, "Member "+ref)
        blobs[ref] = content
    require(len(blobs) == 411 and len(seen) == 449, "Portable coverage")
    return blobs


def historical():
    archive = read(ROOT / "verification/source_audit.json")
    budget, pop = archive["budget"], archive["population"]
    require(archive["member_count"] == 411 and archive["matched_copies"] == 244, "Prior scope")
    for ws, n in (("07",19), ("08",22), ("09",21)):
        rec = read(EVIDENCE / ("WS"+ws) / "verification.json")
        groups = rec["groups"] if isinstance(rec,dict) else rec
        require(len(groups) == n and all(r.get("status",r.get("result")) == "PASS" for r in groups),
                "Historical verification groups "+ws)
    panel = table(EVIDENCE/"WS07/summary.csv")
    refine = table(EVIDENCE/"WS08/summary.csv")
    require(len(panel) == 11 and sum(int(a["N"]) for a in panel) == 110000, "Scenario count")
    for row, target in zip([panel[0],*refine],[(7412,83,2505),(7412,83,2505),(9701,189,110)],strict=True):
        p,f,u = (int(row[k]) for k in ("P","F","U"))
        require(p+f+u == 10000 and (p,f,u) == target, "Legacy class counts")
        equal(row["pass_lower"],p/10000,"Empirical lower endpoint")
        equal(row["pass_upper"],1-f/10000,"Empirical upper endpoint")
    require(pop["refined"] == 2289+106+110 and pop["near"] == 110, "Open identity count")
    equal(pop["medians"]["A_X_MIDPOINT"][0],0.09401618799501055,"X contrast")
    equal(pop["median_X_by_refined_class"]["FAIL"],0.15144393091330494,"Failure contrast")
    require(pop["mapped"]["C"]["pass"] == 10000 and float(budget["c_upper"]) < 0.20,"Negative control")
    gate = {a["subject"]:a["value"] for a in table(EVIDENCE/"WS10/executive_summary.csv")}
    require(gate["Registered characteristics"] == "216" and gate["Production capability"] == "NOT ESTABLISHED",
            "Capability framework")
    for name in ("Actual production observations","Physical B3 pairs","Qualified MSA readings","Eligible characteristics"):
        require(gate[name] == "0", name)
    return archive


def check_stations(blobs):
    def rows(ref):
        return list(csv.DictReader(io.StringIO(blobs[ref].decode("utf-8-sig"))))
    # Solve for each barycentric coordinate from signed sub-triangle areas.
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    a,b,c = (-160,-90),(-160,90),(160,0)
    span = cross(a,b,c)
    coords = {}
    for station in ("RL","RR","FL","FR"):
        s = 1 if station[1] == "L" else -1
        x = -180 if station[0] == "R" else 180
        probe = (x,126*s)
        w = [cross(probe,b,c)/span,cross(a,probe,c)/span,cross(a,b,probe)/span]
        equal(sum(w),1,"Seat level")
        equal(sum(map(abs,w)),1.4625 if x == -180 else 2.4625,"Extrapolation gain")
        coords[station]=dict(x=x,side=s,weights=w,yaw_mm_rad=-s*x)
    defs = {k+"-"+st:2 if k == "GAP" else 0 for k in ("GAP","FLUSH") for st in coords}
    observed = set()
    for r in rows("M335"):
        ident = r["ID"]
        st = coords[ident.split("-")[1]]
        x,s = st["x"],st["side"]
        gap = ident.startswith("GAP")
        z = 4 if gap else 8
        for field, value in zip(("Tx","Ty","Tz","Rx","Ry","Rz"),
                                 (x,s*(130 if gap else 126),z,x,s*(132 if gap else 136),z),strict=True):
            equal(r[field],value,field)
        value = s*(float(r["Ry"])-float(r["Ty"])) if gap else float(r["Tz"])-float(r["Rz"])
        require(r["Units"]=="mm" and r["Frame"]=="G" and r["T body"]=="T-TR" and
                r["R body"]==("C-RL" if s==1 else "C-RR"),"Probe frame")
        equal(value,defs[ident],ident)
        equal(value,r["signed_mm"],ident)
        observed.add((ident,r["Run"]))
    require(len(rows("M335"))==24 and observed == {(i,m) for i in defs for m in "ABC"}, "Probe coverage")
    reported = rows("M340")
    require(len(reported)==8 and {r["id"] for r in reported}==set(defs),"Transcription coverage")
    for r in reported:
        require(r["evidence_class"]=="OPERATOR REPORTED","Rebuilt source class")
        for method in "ABC":
            equal(r["method_"+method+"_mm"],defs[r["id"]],"Transcription only")
    return coords


def clearance(archive):
    model = read(WS13/"mathematical_models/enclosure.json")
    comp = table(WS13/"registers/decision.csv")
    specs = table(WS13/"mathematical_models/alternatives.csv")
    geometry = read(WS13/"verification/geometry/checks.json")
    proof = archive["budget"]
    # Use the prior high-precision audit's individual charges, independently of the decision table.
    charges = proof["debits"]
    pool = 0.3 - math.fsum(float(charges[k]) for k in ("G","HX","P","AR","AT","B","F","E","K","NC"))
    equal(pool,model["budget"]["available"],"Reserve")
    k = float(proof["inputs"]["kmax"])
    clock = float(charges["CC"]) + float(charges["TC"])
    t = float(proof["bridge"])
    equal(t,0.007,"Pair transfer assumption")
    equal(k,model["budget"]["kmax"],"Projection")
    tilt_charge = 0.000821*0.136
    h = (geometry["E"]["span_X_z4"]-geometry["E"]["span_Y_z4"])/2
    equal(h,0.27,"Half-run")
    residual = math.hypot(max(0,2*0.135-h),2*0.006)
    debit = dict(A=(.062+.062)/2,B=(.042+.084)/2,C2=(.084+.042)/2,
                 D=.063+tilt_charge,E=residual+tilt_charge)
    rear = model["shared"]["F2_lower"]
    equal(rear["B2"],0.22138752553869256,"Rear control")
    equal(rear["B1"],0.31088879518006785,"Rear control")
    lower = {}
    errors = []
    require([r["option"] for r in comp] == list(debit), "Options")
    for record,design in zip(comp,specs,strict=True):
        name = record["option"]
        require(name == design["option"],"Case join")
        equal(debit[name],design["debit"],"Debit "+name)
        result = 0.2+(pool-clock-t-debit[name])/k
        lower[name] = result
        errors.append(abs(result-float(record["b3_floor"])))
        equal(result,record["b3_floor"],name)
        equal(result,design["bound_mm"],name)
        equal(result-.005/k,record["stress_12um"],"Transfer "+name)
        equal(min(result,rear["B1"],rear["B2"]),record["bolt_set_floor"],"System "+name)
        require(record["production"]==record["structural"]=="OPEN","Release hold")
    for case in ("Round","E"):
        g = geometry[case]
        require((g["nodes"],g["solid_count"],g["pairs"],g["contact_pairs"],g["lift"])==(13,10,45,11,16),case)
        for z in ("0.01","4","7.99"):
            equal(g["span_X_z"+z],9.54 if case=="E" else 9,"X span")
            equal(g["span_Y_z"+z],9,"Y span")
        for st in ("RL","RR","FL","FR"):
            equal(g["gap_"+st],2,st)
            equal(g["flush_"+st],0,st)
    area = 2*h*9
    loss = {}
    for part in ("head_mm2","seat_mm2"):
        initial = geometry["Round"][part]
        equal(initial-geometry["E"][part],area,"Projected loss")
        loss[part] = area*100/initial
    equal(area*8,specs[-1]["volume_removed_mm3"],"Volume loss")
    choice = read(WS13/"registers/selection.json")
    require(choice["next_digital_candidate"]==max(lower,key=lower.get)=="E" and
            choice["round_fallback"]=="A" and choice["production_selection"]=="OPEN","Decision")
    pair = read(WS13/"baseline/sources/05/b3_pair.json")
    delta = abs(pair["C-B3-X"]-pair["T-B3-X"]-.090)
    equal(.5-delta,.14,"Original reachable failure")
    equal(.5-max(delta-h,0),.41,"Same pose relief")
    return dict(floors_mm=lower, max_difference_mm=max(errors), margin_E_um=1000*(lower["E"]-.20),
                head_loss_percent=loss["head_mm2"], seat_loss_percent=loss["seat_mm2"],
                volume_loss_mm3=area*8, minimum_bolt_E_mm=rear["B2"])


def matched():
    data = table(WS13/"simulations/trials.csv")
    prior = table(WS13/"simulations/prior_unresolved.csv")
    require(len(data)==10000 and {int(a["trial"]) for a in data}==set(range(1,10001)),"Matched IDs")
    require(Counter(r["state"] for r in data)=={"PASS":9701,"FAIL":189,"UNRESOLVED":110},"Historical states")
    require([r for r in data if r["state"]=="UNRESOLVED"]==prior,"110 original rows")
    for row in table(WS13/"registers/decision.csv"):
        case=row["option"]
        values=[float(r[case+"_L"]) for r in data]
        require(min(values)>=float(row["b3_floor"]) and sum(x>=.20 for x in values)==int(row["synthetic_pass"])==10000,
                "Certificates "+case)
        equal(min(values),row["smallest_pair_floor"],"Minimum "+case)
        equal(statistics.median(values),row["median_pair_floor"],"Median "+case)
        for r,x in zip(data,values,strict=True):
            require(x<=float(r[case+"_pose_lo"])<=float(r[case+"_pose_hi"]),"Witness order")
    for s in table(WS13/"simulations/stations.csv"):
        values=[float(r[s["pose"]+"_"+s["characteristic"]]) for r in data]
        equal(min(values),s["minimum"],"Station min")
        equal(max(values),s["maximum"],"Station max")
        equal(statistics.stdev(values),s["sd"],"Station spread")
        require(float(s["analytical_low"])<=min(values)<=max(values)<=float(s["analytical_high"]),"Station bound")
    wins = sum(float(r["E_pose_lo"])>float(r["A_pose_hi"]) for r in data)
    losses = sum(float(r["A_pose_lo"])>float(r["E_pose_hi"]) for r in data)
    require((wins,losses)==(8845,1155),"Interval comparison")
    return dict(identities=len(data),original_unresolved=len(prior),E_above_A=wins,A_above_E=losses)


def reconcile():
    blobs = source_control()
    archive = historical()
    return dict(portable_source_references=len(blobs), stations=check_stations(blobs),
                comparison=clearance(archive), matched=matched(), status="PASS")


if __name__ == "__main__":
    print(json.dumps(reconcile(),indent=2,allow_nan=False))

