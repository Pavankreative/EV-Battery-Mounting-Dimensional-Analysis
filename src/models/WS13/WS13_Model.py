"""WS-13 design study, rev 0.1. Units mm, rad. Inputs sealed by sources.csv."""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "baseline/sources"
CAD = SOURCES / "11/WS11_CAD_Assembly"
CODES = ("A","B","C2","D","E")
REQUIRED = 0.200
X_LIMIT, Y_LIMIT = 0.135, 0.006
HALF_RUN = 2*X_LIMIT
YAW = 0.000821
TRANSFER = 0.007
ARM = 0.136
SEED = 20261203
SOURCE_DIGEST = "77c5abe1269822f1dd817255972a23e9b5016baf9a416cc3e46147916813d313"

def require(condition, why):
    if not condition:
        raise ValueError(why)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))

def dump(path, content):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes((json.dumps(content,indent=2,allow_nan=False)+"\n").encode())

def save(path, records):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=records[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

def validate():
    ledger=SOURCES/"sources.csv"
    require(sha(ledger)==SOURCE_DIGEST,"Source ledger changed")
    items=rows(ledger)
    for item in items:
        p=SOURCES/item["file"]
        require(p.stat().st_size==int(item["bytes"]) and sha(p)==item["sha256"],str(p))
    return len(items)

validate()
sys.path[:0]=[str(SOURCES/p) for p in ("06","08","09","06/source")]+[str(CAD/"src")]
import WS09_Budget as ws9
import ws05_analysis as geom

def slot_debit(h,angle=0.0):
    """Bound distance to an inscribed horizontal segment and yaw transport.
    Hausdorff displacement of a rotated segment is at most h*abs(angle)."""
    require(math.isfinite(h) and 0<=h<=HALF_RUN and math.isfinite(angle),"Slot extent or angle")
    return math.hypot(max(0,2*X_LIMIT-h),2*Y_LIMIT)+YAW*ARM+h*abs(angle)

def lower(budget, debit, transfer):
    require(math.isfinite(debit) and debit>=0 and math.isfinite(transfer) and transfer>=0,"Debit")
    return REQUIRED+(budget["available"]-budget["clock_C"]-budget["clock_T"]-transfer-debit)/budget["kmax"]

def designs():
    budget=ws9.uniform(geom)
    issued={r["option"]:r for r in rows(SOURCES/"09/results/robust_allocation_scenarios.csv")}
    study={}
    for r in ws9.allocations(budget):
        code=r["option"]
        if code not in CODES:
            continue
        for k in ("uniform_lower_mm","receiver_radius_mm","tray_radius_mm","location_consumption_mm","bridge_allowance_mm"):
            require(abs(r[k]-float(issued[code][k]))<5e-12,code+" "+k)
        study[code]=dict(receiver_r=r["receiver_radius_mm"] if code!="D" else None,
                         tray_r=r["tray_radius_mm"] if code!="D" else None,
                         matched=r["matched_vector_max_mm"],half=0.,debit=r["location_consumption_mm"])
    study["E"]=dict(receiver_r=None,tray_r=None,matched=None,half=HALF_RUN,debit=slot_debit(HALF_RUN))
    require(tuple(study)==CODES,"Alternative identities")
    return budget,study

def formulate(out):
    budget,study=designs()
    cert=geom.certificates()
    for part in "CT":
        for axis,limit in zip("XY",(X_LIMIT,Y_LIMIT)):
            require(geom.SCHEDULE[part+"-B3-"+axis]["upper"]==limit,"Location envelope")
    proposal=[]
    for code,o in study.items():
        floor=lower(budget,o["debit"],TRANSFER)
        proposal.append(dict(option=code,**o,overall=9+2*o["half"],width=9,
            bound_mm=floor,margin_um=1000*(floor-REQUIRED),
            transfer_ceiling_mm=budget["available"]-budget["clock_C"]-budget["clock_T"]-o["debit"],
            area_removed_mm2=18*o["half"],volume_removed_mm3=144*o["half"]))
    require(min(r["bound_mm"] for r in proposal)>REQUIRED,"Insufficient conditional margin")
    require(cert["capture"]<=geom.CLOSURE["seat_capture"] and
        min(cert[k] for k in ("F1_P1","F1_P2","side_min","end_min","under_min"))>0,"No entry")
    require(min(cert["F2_lower"][k] for k in ("B1","B2"))>REQUIRED and
            max(cert["F3_half"].values())<1 and max(cert["F4_half"].values())<.5,"Other functions")
    save(out/"alternatives.csv",proposal)
    dump(out/"enclosure.json",dict(budget=budget,shared=cert,assumed_transfer=TRANSFER,
        unit="mm",angles="rad",legacy_rect_halfwidth=[X_LIMIT,Y_LIMIT],seed=SEED,
        limits="Study only. WS05 B3 terms in shared apply only to the legacy baseline."))
    tests=[]
    for h in (0.,.20,.22,.23,.24,.25,.26,.27):
        for tilt in (0.,.005):
            tests.append(dict(half_run_mm=h,azimuth_rad=tilt,
                debit_mm=slot_debit(h,tilt),bound_mm=lower(budget,slot_debit(h,tilt),TRANSFER)))
    save(out/"profile_sensitivity.csv",tests)
    print("Stage 2 | sealed inputs",validate(),"| five definitions | slot half-run",HALF_RUN)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    formulate(parser.parse_args().out)

