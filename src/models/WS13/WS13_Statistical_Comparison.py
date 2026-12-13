"""Matched synthetic WS-13 replay. All dimensions mm. No process data or fitted yields."""
import argparse
import json
import hashlib
import math
import os
from pathlib import Path
import struct
from concurrent.futures import ProcessPoolExecutor
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[k]="1"

from WS13_Model import (CODES, REQUIRED, SEED, SOURCES, YAW, ARM, TRANSFER, X_LIMIT,
                        Y_LIMIT, designs, dump, geom, lower, require, rows, save, sha)
import numpy as np
from scipy.stats import beta
import WS06_Statistical_Model as model

IDENTITY=("campaign","cradle_setup","cradle_serial","tray_setup","tray_serial","hardware_lot","hardware_set")
REGISTRY={}
STATIONS=tuple(geom.STATIONS)

def initialize():
    inputs=model.Inputs(SOURCES/"06/source")
    panel=model.StatisticalModel(inputs)
    budget,study=designs()
    REGISTRY.update(panel=panel,budget=budget,study=study)

def digest(v):
    return hashlib.sha256(struct.pack("<123d",*(v[k] for k in REGISTRY["panel"].inputs.ids))).hexdigest()

def residual(v,side):
    return np.array([v[side+"-B3-"+axis] for axis in "XY"])

def project(t,code,design):
    """Preserve all latent draws. Map only four local B3 intercepts as in WS-09."""
    if code=="E":
        return t
    c,b=residual(t,"C"),residual(t,"T")
    radius=math.hypot(X_LIMIT,Y_LIMIT)
    if code=="D":
        average=(c+b)/2
        half=(c-b)*design["matched"]/(4*radius)
        c,b=average+half,average-half
    else:
        c=c*(design["receiver_r"]/radius)
        b=b*(design["tray_r"]/radius)
    value=t.copy()
    for side,pair in (("C",c),("T",b)):
        for axis,number in zip("XY",pair):
            value[side+"-B3-"+axis]=float(number)
    return value

def vector_floor(v,code,design):
    """Keep the full guide/depth/transfer allowances, tighten local support only."""
    budget=REGISTRY["budget"]
    rc,rt=residual(v,"C"),residual(v,"T")
    if code in ("D","E"):
        diff=rc-rt
        debit=math.hypot(max(0.,abs(diff[0])-design["half"]),diff[1])+YAW*ARM
        require(abs(diff[0])<=2*X_LIMIT and abs(diff[1])<=2*Y_LIMIT,"Legacy rectangle")
    else:
        require(math.hypot(*rc)<=design["receiver_r"]+1e-13 and
                math.hypot(*rt)<=design["tray_r"]+1e-13,"Circular zone")
        debit=math.hypot(*rc)+math.hypot(*rt)
    require(debit<=design["debit"]+1e-12,"Local limit")
    extra=(v["T-B3-D"]/2-abs(v["T-B3-F"])+budget["bore_size"]+budget["bore_form"])
    return lower(budget,debit,TRANSFER)+extra/budget["kmax"]

def fixed_pose_interval(t,pose,half):
    """Use the two depth endpoints. At fixed z, add the X segment to the aperture
    support function. The passage is a bound for this pose only."""
    part=geom.Parts(t)
    intervals=[]
    for z in (0.,part.value("T-FLG-F")):
        aperture,A,_=geom.aperture(part,"B3",z)
        shank,S=geom.external(part,pose,"B3",z)
        scaled=tuple((4.+REQUIRED)**2*s for s in S)
        lo,hi=geom.angular_margin(geom.minus(shank,aperture),A,scaled,(half,0.))
        k0,k1=geom.eigen_radii(S)
        intervals.append((REQUIRED+min(lo/k0,lo/k1),REQUIRED+max(hi/k0,hi/k1)))
    return tuple(map(min,zip(*intervals)))

def readings(part,pose):
    gap,flush=geom.readings(part,pose)
    return {**{"G_"+k:v for k,v in gap.items()},**{"F_"+k:v for k,v in flush.items()}}

def one(pair):
    row,probe=pair
    trial=int(row["trial"])
    identity=tuple(row[k] for k in IDENTITY)
    require(int(row["seed"])==SEED and int(probe["trial"])==trial,"Trial pairing")
    original=REGISTRY["panel"].sample_pair(SEED,identity)
    require(digest(original)==row["theta_sha256"],"STS-01 digest at "+str(trial))
    part=geom.Parts(original)
    offset=tuple(float(probe[k]) for k in ("du_mm","dv_mm","yaw_rad"))
    pose=geom.anchored(part,*offset)
    pins=[geom.passage(part,pose,j)["lo"] for j in geom.GUIDES]
    require(min(pins)>5e-10 and max(abs(x-float(probe[k+"_lo_mm"])) for k,x in zip(geom.GUIDES,pins))<5e-10,
            "Archived witness lost its locator clearance")
    anchor=readings(part,geom.anchored(part)) if any(offset) else readings(part,pose)
    shifted=readings(part,pose) if any(offset) else anchor
    result=dict(trial=trial,state=row["WS08_state"],p1=pins[0],p2=pins[1],
                **{"anchor_"+k:v for k,v in anchor.items()},**{"pose_"+k:v for k,v in shifted.items()})
    mapped={}
    for code,design in REGISTRY["study"].items():
        v=project(original,code,design)
        mapped[code]=digest(v)
        level=vector_floor(v,code,design)
        lo,hi=fixed_pose_interval(v,pose,design["half"])
        require(level>=REQUIRED and hi>=lo>=level-2.1e-6 and hi-lo<2.1e-6,"Bracket "+str(trial)+code)
        result[code+"_L"]=level
        result[code+"_pose_lo"]=lo
        result[code+"_pose_hi"]=hi
    return result,mapped

def stats(values):
    a=np.array(values)
    quantiles=np.quantile(a,[.01,.5,.99],method="linear")
    return dict(n=len(a),minimum=float(a.min()),p01=float(quantiles[0]),median=float(quantiles[1]),
                mean=float(a.mean()),sd=float(a.std(ddof=1)),p99=float(quantiles[2]),maximum=float(a.max()))

def simulate(out,workers):
    transitions=rows(SOURCES/"08/results/classification_transitions.csv")
    poses=rows(SOURCES/"09/pose_projection.csv")
    require(len(transitions)==len(poses)==10000 and
            [int(t["trial"]) for t in transitions]==list(range(1,10001)),"Trial identity")
    hashes={k:hashlib.sha256() for k in CODES}
    expected=json.loads((SOURCES/"09/mapping_digests.json").read_text())
    expected["E"]=hashlib.sha256(b"".join(bytes.fromhex(r["theta_sha256"]) for r in transitions)).hexdigest()
    data=[]
    with ProcessPoolExecutor(max_workers=workers,initializer=initialize) as pool:
        for row,keys in pool.map(one,zip(transitions,poses),chunksize=50):
            data.append(row)
            for code in CODES:
                hashes[code].update(bytes.fromhex(keys[code]))
            if len(data)%2000==0:
                print("Synthetic pairs",len(data),flush=True)
    require(all(hashes[k].hexdigest()==expected[k] for k in CODES),"Mapped population changed")
    budget,designs_by_code=designs()
    summaries=[]
    for code,design in designs_by_code.items():
        levels=[r[code+"_L"] for r in data]
        require(min(levels)>=lower(budget,design["debit"],TRANSFER)-1e-12,"Bound ordering")
        for field in ("_L","_pose_lo","_pose_hi"):
            summaries.append(dict(option=code,quantity=field[1:],**stats([r[code+field] for r in data])))
    cert=geom.certificates()
    gf=[]
    for setup in ("anchor","pose"):
        for kind,centre,limits in (("G",2,cert["F3_half"]),("F",0,cert["F4_half"])):
            for station in STATIONS:
                values=[r[f"{setup}_{kind}_{station}"] for r in data]
                require(max(abs(x-centre) for x in values)<=limits[station],"Shared station bound")
                gf.append(dict(pose=setup,characteristic=kind+"_"+station,
                               analytical_low=centre-limits[station],analytical_high=centre+limits[station],**stats(values)))
    save(out/"trials.csv",data)
    save(out/"b3_summary.csv",summaries)
    save(out/"stations.csv",gf)
    save(out/"prior_unresolved.csv",[r for r in data if r["state"]=="UNRESOLVED"])
    panel=model.StatisticalModel(model.Inputs(SOURCES/"06/source"))
    dump(out/"replay.json",dict(seed=SEED,n=10000,
        population="STS-01 | matched synthetic identities | no process inference",
        primitive_count=len(panel.marginals),factors=len(panel.factors),families={k:sum(m.family==k for m in panel.marginals)
        for k in ("truncnorm","uniform","beta")},mapping_stream_sha256=expected,
        original={k:sum(r["state"]==k for r in data) for k in ("PASS","FAIL","UNRESOLVED")},
        options={k:dict(passed=sum(r[k+"_L"]>=REQUIRED for r in data),failed=0,unresolved=0,
                     max_pose_interval=max(r[k+"_pose_hi"]-r[k+"_pose_lo"] for r in data)) for k in CODES},
        distinct_offsets=sum(any(float(r[k]) for k in ("du_mm","dv_mm","yaw_rad")) for r in poses),
        exact_binomial_pass_95_iid_only=[float(beta.ppf(.025,10000,1)),1.0],
        minimum_guide_margin=min(min(r["p1"],r["p2"]) for r in data),
        sha256=sha(out/"trials.csv")))
    print("PASS | 10000 matched IDs | 50000 certificates | 160000 station entries")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=4)
    args=p.parse_args()
    simulate(args.out,args.workers)

