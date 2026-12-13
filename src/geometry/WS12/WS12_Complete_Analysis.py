"""WS-12 • extraction workbench, revision 0.2. All dimensions are in mm.

The --local route is reserved for the specified Windows STEP. Use --reference
only for the separately archived issue. Three fresh reads and three intersection
algorithms assess numerical extraction consistency. No NX or human selections
are simulated. Requires the companion verify_ws12_complete.py.
"""
import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import platform
import re
import shutil
import statistics
import sys
import tempfile
import zipfile

import cadquery as cq
import OCP
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.TopAbs import TopAbs_IN
import verify_ws12_complete as audit

ROOT = Path(__file__).resolve().parent
FILE = "WS11_EV_Battery_Mounting_Assembly.step"
REBUILT = "1e9948e416f231e56ac1bd3e07ba6b0b2a67273ede94e01ef9d516ab986491d1"
ISSUE = "3bf89d57926de9d3a5f1a9debb190c292fdb07d56ae7044d866f75ba3d1f7315"
EPS = 1e-6  # WS-11 numerical length comparison threshold, not a product limit
UP = (0, 0, 1)
# WS-11 component_verification_step.csv, world bounds and face count.
BOUNDS = {
    "T-TR": ((-200, -130, 0, 200, 130, 8), 18),
    "B-1": ((-168, -98, 0, -152, -82, 12), 5),
    "B-2": ((-168, 82, 0, -152, 98, 12), 5),
    "B-3": ((152, -8, 0, 168, 8, 12), 5),
    "C-P1": ((-155, -60, -4, -145, -50, 6), 3),
    "C-P2": ((145, -60, -4, 155, -50, 6), 3),
    "C-XM-R": ((-182, -132, -16, -138, 132, 0), 12),
    "C-XM-F": ((138, -132, -16, 182, 132, 0), 9),
    "C-RL": ((-210, 132, -16, 210, 144, 8), 6),
    "C-RR": ((-210, -144, -16, 210, -132, 8), 6),
}
STATIONS = {"RL": (-180, 1), "RR": (-180, -1), "FL": (180, 1), "FR": (180, -1)}
IDS = [kind+"-"+code for kind in ("GAP", "FLUSH") for code in STATIONS]
METHOD = {"A":"B-rep line intersection", "B":"plane solution and trim classification",
          "C":"Boolean common of solid and finite probe"}
MASTER = "WS12_Complete_Measurement_Register.xlsx"


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def check_source(path, local):
    expected, size = (REBUILT, 196006) if local else (ISSUE, 196003)
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    require(actual == expected and len(data) == size,
            f"Identity mismatch. Found {len(data)} bytes, SHA-256 {actual}. Check file and path.")
    header, sep, rest = data.partition(b"ENDSEC;")
    require(sep and b"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING" in header, "AP242 expected")
    contexts = re.findall(rb"LENGTH_UNIT\(\)NAMED_UNIT\(\*\)SI_UNIT\(([^)]+)\)",
                          re.sub(rb"\s+", b"", rest))
    require(set(contexts) == {b".MILLI.,.METRE."}, "Unexpected length units")
    writer = "7.9" if local else "7.8"
    require(("Open CASCADE STEP processor "+writer).encode() in header, "STEP writer mismatch")
    return {"name":path.name, "bytes":len(data), "sha256":actual, "units":"mm",
            "protocol":"AP242", "writer":writer}


def read_parts(path):
    """Assign a unique physical solid by its registered world extent, independent of XDE names."""
    shapes = cq.importers.importStep(str(path)).solids().vals()
    require(len(shapes) == len(BOUNDS), "Expected ten solids")
    parts = {}
    for shape in shapes:
        bb = shape.BoundingBox()
        box = (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)
        names = [n for n,(b,count) in BOUNDS.items()
                 if math.dist(box, b) <= EPS and len(shape.Faces()) == count]
        require(len(names) == 1 and names[0] not in parts and shape.isValid(),
                f"Unmatched, duplicate or invalid body {box}")
        parts[names[0]] = shape
    return parts


def plus(origin, direction, distance):
    return tuple(v + distance*u for v,u in zip(origin,direction))


def dot(a,b):
    return sum(v*u for v,u in zip(a,b))


def inward(face, point):
    return BRepClass_FaceClassifier(face.wrapped, gp_Pnt(*point), EPS).State() == TopAbs_IN


def oriented(face, normal):
    return face.geomType() == "PLANE" and math.dist(face.normalAt().toTuple(), normal) < 1e-10


def face_record(i, face, point):
    # Index scopes are per import only. Anchor identity with body, feature, normal and plane.
    return {"xyz_mm":list(point), "face_index":i, "plane_point_mm":list(face.Center().toTuple()),
            "normal":list(face.normalAt().toTuple()), "area_mm2":face.Area(), "trim":"IN"}


def intersect(solid, start, direction, span, normal, run):
    """Find all admissible hits. No expected gap, flush or output ordinate is used for selection."""
    faces = solid.Faces()
    hits = []
    if run == "A":
        query = IntCurvesFace_ShapeIntersector()
        query.Load(solid.wrapped, EPS)
        query.Perform(gp_Lin(gp_Pnt(*start),gp_Dir(*direction)), 0., span)
        require(query.IsDone(), "Ray operation failed")
        for i in range(1,query.NbPnt()+1):
            face = cq.Face(query.Face(i))
            if query.State(i) == TopAbs_IN and oriented(face,normal):
                idx = next(j for j,f in enumerate(faces,1) if f.isSame(face))
                hits.append(face_record(idx,face,query.Pnt(i).Coord()))
    elif run == "B":
        for j,face in enumerate(faces,1):
            if not oriented(face,normal):
                continue
            n = face.normalAt().toTuple()
            den = dot(n,direction)
            require(abs(den)>1e-12, "Parallel probe")
            t = (dot(n,face.Center().toTuple()) - dot(n,start))/den
            p = plus(start,direction,t)
            if 0 < t < span and inward(face,p):
                hits.append(face_record(j,face,p))
    elif run == "C":
        probe = cq.Edge.makeLine(start,plus(start,direction,span))
        common = solid.intersect(probe)
        require(len(common.Edges()) == 1, "Missing or split material chord")
        for vertex in common.Vertices():
            p = vertex.toTuple()
            for j,face in enumerate(faces,1):
                if oriented(face,normal) and face.distance(vertex) <= EPS and inward(face,p):
                    hits.append(face_record(j,face,p))
    else:
        raise ValueError("Unknown run")
    require(len(hits)==1,f"Expected one oriented interior hit, found {len(hits)} at {start}")
    return hits[0]


def extract(code, run, parts):
    kind,station = code.split("-")
    x,side = STATIONS[station]
    hand = station[1]
    rail = "C-R"+hand
    if kind == "GAP":
        start=(x,115*side,4)
        d=(0,side,0)
        t=intersect(parts["T-TR"],start,d,30.,d,run)
        r=intersect(parts[rail],start,d,30.,(0,-side,0),run)
        value=side*(r["xyz_mm"][1]-t["xyz_mm"][1])
        features=("TR-EDGE-"+hand,"CR-WALL-"+hand)
    else:
        t=intersect(parts["T-TR"],(x,126*side,-2),UP,16.,UP,run)
        r=intersect(parts[rail],(x,136*side,-2),UP,16.,UP,run)
        value=t["xyz_mm"][2]-r["xyz_mm"][2]
        features=("TR-LAND-"+hand,"CR-LAND-"+hand)
    t.update(body="T-TR",feature=features[0])
    r.update(body=rail,feature=features[1])
    return {"id":code,"run":run,"method":METHOD[run],"frame":"G","unit":"mm",
            "tray":t,"rail":r,"value_mm":value,"evidence_id":code+"_"+run,
            "screenshot":None,"exception":None}


def summarize(rows):
    groups={}
    for code in IDS:
        cluster=[r for r in rows if r["id"]==code]
        require([r["run"] for r in cluster]==list("ABC"),"Missing or repeated run")
        values=[r["value_mm"] for r in cluster]
        a,b,c=values
        mean=statistics.fmean(values)
        base=2.0 if code.startswith("GAP") else 0.
        groups[code]=dict(mean=mean,minimum=min(values),maximum=max(values),
                          range=max(values)-min(values),sample_sd=statistics.stdev(values),
                          B_minus_A=b-a,C_minus_A=c-a,C_minus_B=c-b,
                          nominal=base,mean_minus_nominal=mean-base)
    return groups


def save_json(p, obj):
    p.write_text(json.dumps(obj,indent=2,allow_nan=False,ensure_ascii=False)+"\n",encoding="utf-8")


def write_csvs(dest, data):
    with (dest/"extractions.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["ID","Run","Tx","Ty","Tz","Rx","Ry","Rz","signed_mm","T body","R body",
                    "T feature","R feature","T face","R face","Frame","Units","Evidence",
                    "Timestamp UTC","Engine","Operator","Method","Class","Screenshot","Exceptions"])
        for r in data["rows"]:
            t,rail=r["tray"],r["rail"]
            w.writerow([r["id"],r["run"],*t["xyz_mm"],*rail["xyz_mm"],r["value_mm"],t["body"],rail["body"],
                        t["feature"],rail["feature"],t["face_index"],rail["face_index"],"G","mm",
                        r["evidence_id"],r["utc"],data["engine"],data["operator"],r["method"],
                        data["class"],r["screenshot"],r["exception"]])
    with (dest/"statistics_mm.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f)
        w.writerow(["ID",*data["summary_mm"][IDS[0]]])
        for key,record in data["summary_mm"].items():
            w.writerow([key,*record.values()])


def execute(source, dest, local, master=None):
    source=source.resolve()
    require(source.name == FILE,"Wrong assembly filename")
    meta=check_source(source,local)
    evidence=audit.check_receipt(source) if local else {}
    model,tree=audit.read_tree(source,local)
    scope="CAD-DERIVED — REBUILT STEP GEOMETRY" if local else "ISSUED COMPARISON ONLY"
    print(scope,meta["sha256"],flush=True)
    rows=[]
    for run in METHOD:
        require(sha(source)==meta["sha256"],"Source changed between runs")
        parts=read_parts(source)
        pilot=extract("GAP-RL",run,parts)
        pilot["utc"]=timestamp()
        audit.check_points(pilot,model)
        print(f"Pilot {run} checked against boundary search. Scaling to seven remaining probes.",flush=True)
        rows.append(pilot)
        for key in IDS[1:]:
            record=extract(key,run,parts)
            record["utc"]=timestamp()
            rows.append(record)
    require(sha(source)==meta["sha256"],"Source changed during read")
    source_name=str(source) if local else "inputs/issued/"+source.name
    result={"revision":"0.2","class":scope,"source":meta,"location":source_name,
            "prior":evidence,"world_tree":tree,"engine":f"CadQuery {cq.__version__}, OCP {OCP.__version__}",
            "python":platform.python_version(),"operator":"WS12_Complete_Analysis 0.2",
            "NX_import":"NOT ESTABLISHED","NX_manual_runs":0,"physical_runs":0,
            "rows":rows,"summary_mm":summarize(rows)}
    save_json(dest/"run.json",result)
    write_csvs(dest,result)
    replay=audit.verify_run(source,dest,local)
    save_json(dest/"independent.json",replay)
    # Keep machine/time metadata separate from the deterministic numeric comparison.
    save_json(dest/"numerical.json",audit.numeric_subset(result))
    if local and master and master.is_file():
        audit.bind_observations(master,dest/"WS12_Local_Measurements.xlsx",result)
    log=[scope,"Source  "+source_name,"SHA-256  "+meta["sha256"],
         "Absolute CAD coordinates in G, mm. Three fresh automated B-rep extractions.",
         "Independent geometry check  "+replay["status"],
         "        ID       A mm       B mm       C mm      range mm     mean-nominal mm"]
    for key,stats in result["summary_mm"].items():
        values=[r["value_mm"] for r in rows if r["id"]==key]
        log.append(f"{key:>10} "+' '.join(f"{v:10.6f}" for v in values)+
                   f"   {stats['range']:11.6g}    {stats['mean_minus_nominal']:11.6g}")
    log += ["See run.json for raw precision and per-face evidence.",
            "Designcenter import and independent human selections remain open.",
            "This study cannot establish production limits or physical capability."]
    (dest/"WS12_run_report.txt").write_text("\n".join(log)+"\n",encoding="utf-8")
    print("\n".join(log),flush=True)
    paths=sorted(f for f in dest.iterdir() if f.is_file() and f.name!="SHA256SUMS.txt")
    (dest/"SHA256SUMS.txt").write_text("".join(sha(f)+"  "+f.name+"\n" for f in paths),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--local",action="store_true",help="Check and read Windows rebuild")
    g.add_argument("--reference",action="store_true",help="Run issued comparison in extracted archive")
    parser.add_argument("--ws11",type=Path,default=Path(r"H:\Tesla Project\WS11"))
    parser.add_argument("--out",type=Path,help="New directory for the run")
    args=parser.parse_args()
    if args.local:
        src=args.ws11/"WS11_rebuilt"/"models"/FILE
        parent=args.ws11
    else:
        src=ROOT/"inputs"/"issued"/FILE
        parent=Path.cwd()
    # Never publish a partial or overwritten measurement set.
    check_source(src,args.local)
    label="WS12_rebuilt_" if args.local else "WS12_issued_"
    dest=args.out or parent/(label+datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    dest=dest.resolve()
    require(not dest.exists(),"Output exists. Select a fresh destination.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix="WS12_draft_",dir=dest.parent))
    try:
        execute(src,tmp,args.local,ROOT/MASTER)
        tmp.rename(dest)
    except BaseException:
        print("Incomplete run retained for diagnosis only:",tmp,file=sys.stderr)
        raise
    print("Evidence folder",dest)
    if args.local and not (dest/"WS12_Local_Measurements.xlsx").is_file():
        print("Master register absent. Raw CSV and verified JSON saved. Place the master beside both scripts to bind the data.")


if __name__=="__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"STOP | {type(error).__name__}: {error}")
