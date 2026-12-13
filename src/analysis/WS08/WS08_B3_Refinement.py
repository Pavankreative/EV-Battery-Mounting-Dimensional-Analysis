"""Deterministic geometric refinement of the fixed WS-07 STS-01 population."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import threading
import time
from zipfile import ZipFile
import zlib

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
sys.dont_write_bytecode=True
import numpy as np
import psutil
import scipy
from WS08_Interval_Bounds import all_pose_bound

ROOT=Path(__file__).resolve().parent
ARCHIVE_HASH="4cdf706215895d84c257b8738af10030d5fa6bba740ca102c326c0c47344f89e"
SEED=20261203
EPS=5e-10
LIMIT=.20
MARK="STS-01: HYPOTHETICAL / SYNTHETIC / NOT MEASURED / NOT APPROVED FOR PRODUCTION."
CFG=dict(revision="0.1",seed=SEED,original_pairs=10000,unresolved=2505,
    coarse_yaw_fractions=[-1,-.75,-.5,-.25,0,.25,.5,.75,1],
    lateral_grid_mm=[-.60,-.30,-.10,-.05,0,.05,.10,.30,.60],balance_arm_mm=150.,
    balance_offsets_mm=[-.06,-.03,0,.03,.06],coarse_directions=96,
    levels=[dict(directions=192,yaw_step=.125,dv_step=.015),dict(directions=384,yaw_step=.0625,dv_step=.0075)],
    regions=2,region_separation_yaw_fraction=.20,region_separation_dv_mm=.025,
    endpoint_inset_mm=.000002,yaw_bins=128,outer_lateral_slabs=48,interval_reserve_mm=1e-8,
    reach_guard_mm=EPS,service_guard_mm=EPS,threshold_mm=LIMIT,marking=MARK,ws07_archive_sha256=ARCHIVE_HASH)
TARGETS={
    "A_X_MIDPOINT":("C-B3-X","T-B3-X"),
    "B_BORE_SIZE_FORM":("T-B3-D","T-B3-F"),
    "C_SHANK_ECCENTRICITY":("H-B3-X","H-B3-Y"),
    "D_RECEIVER_SX":("C-B3-SX",),"D_RECEIVER_SY":("C-B3-SY",),
    "D_BORE_SX":("T-B3-SX",),"D_BORE_SY":("T-B3-SY",),"D_FLANGE":("T-FLG-F",),
    "E_SEAT_HEIGHT":tuple(f"{p}-S{i}-Z" for p in "CT" for i in (1,2,3))}
CTX={}

def check(condition,message):
    if not condition: raise ValueError(message)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def jsonbytes(obj):
    return json.dumps(obj,separators=(",",":"),allow_nan=False).encode()
def readrows(path):
    op=gzip.open if path.suffix==".gz" else open
    with op(path,"rt",newline="",encoding="utf-8") as f: yield from csv.DictReader(f)
def savejson(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def manifest(archive,source):
    check(digest(archive.read_bytes())==ARCHIVE_HASH,"WS-07 archive digest mismatch")
    with ZipFile(archive) as z:
        check(z.testzip() is None,"Corrupt WS-07 archive")
        files={n:h for h,n in (line.split("  ",1) for line in z.read("SHA256SUMS.txt").decode().splitlines())}
        check(set(files)|{"SHA256SUMS.txt"}==set(z.namelist()),"Archive listing mismatch")
        for n,h in files.items(): check(digest(z.read(n))==h,"Sealed archive content mismatch "+n)
        if not source.exists(): z.extractall(source)
        for n,h in files.items(): check(digest((source/n).read_bytes())==h,"Unpacked source mismatch "+n)
        check((source/"SHA256SUMS.txt").read_bytes()==z.read("SHA256SUMS.txt"),"Unpacked manifest mismatch")
    return files
def preflight(source,gate,workers):
    gate.mkdir(parents=True,exist_ok=True)
    out=gate/"ws07_replay_verification.json"
    job=subprocess.run([sys.executable,"verify_ws07.py","--workbook","WS07_Monte_Carlo_Results.xlsx",
        "--full-replay","--workers",str(workers),"--evidence",str(out.resolve())],cwd=source,capture_output=True,text=True)
    (gate/"ws07_replay_verification.txt").write_text(job.stdout+job.stderr,encoding="utf-8")
    check(job.returncode==0,"Accepted full replay failed")
    check_gate(gate)
def check_gate(gate):
    tests=json.loads((gate/"ws07_replay_verification.json").read_text())
    check([(x["id"],x["result"]) for x in tests]==[(f"V{i:02}","PASS") for i in range(1,20)],"WS-07 preflight missing a group")
    check("WS-07 verification complete: 19 test groups" in (gate/"ws07_replay_verification.txt").read_text(),"Full replay transcript missing")
def load_model(source):
    sys.path.insert(0,str(source.resolve()))
    import WS07_Monte_Carlo as mc
    mc.materialize(source/"WS06_Reproducibility.zip",source/"baseline")
    w,inputs=mc.accepted(source/"baseline")
    return mc,w,inputs
def ledger(source):
    rows=[r for r in readrows(source/"results/trials.csv.gz") if r["scenario"]=="STS-01"]
    check([int(r["trial"]) for r in rows]==list(range(1,10001)),"Invalid primary trial sequence")
    check(Counter(r["decision"] for r in rows)=={"PASS":7412,"FAIL":83,"UNRESOLVED":2505},"Unexpected baseline counts")
    todo={int(r["trial"]) for r in rows if r["decision"]=="UNRESOLVED"}
    best={}
    for p in readrows(source/"results/candidate_poses.csv.gz"):
        i=int(p["trial"])
        if p["scenario"]=="STS-01" and i in todo and p["reach_proven"]=="1":
            if i not in best or float(p["B3_hi"])<float(best[i]["B3_hi"]): best[i]=p
    check(set(best)==todo,"Missing WS-07 upper witness")
    return rows,best
def init_worker(source):
    mc,w,inputs=load_model(Path(source))
    CTX.update(mc=mc,w=w,inputs=inputs,g=inputs.geometry,model=w.StatisticalModel(inputs),yaw=inputs.geometry.certificates()["yaw"])
def original(theta_row):
    mc=CTX["mc"]; inp=CTX["inputs"];i=int(theta_row["trial"])
    keys=tuple(theta_row[k] for k in mc.ID_FIELDS)
    check(keys==mc.identity(i) and int(theta_row["seed"])==SEED,"Unauthorized trial identity")
    theta=CTX["model"].sample_pair(SEED,keys)
    check(mc.vector_digest(inp,theta)==theta_row["theta_sha256"],"Physical-vector digest mismatch")
    return theta
def margins(parts,du,dv,gamma,guides=True):
    geo=CTX["g"];q=geo.anchored(parts,du,dv,gamma)
    names=("P1","P2","B3") if guides else ("B3",)
    out={"global_u":q.t[0],"global_v":q.t[1]}
    for j in names:
        b=geo.passage(parts,q,j)
        out[j+"_lo"]=b["lo"];out[j+"_hi"]=b["hi"]
    return out
def relation(p):
    p["tangency"]=int(any(p[k+"_lo"]<=EPS and p[k+"_hi"]>=-EPS for k in ("P1","P2")))
    p["reach_proven"]=int(min(p["P1_lo"],p["P2_lo"])>EPS)
    p["failure"]=int(p["reach_proven"] and p["B3_hi"]<LIMIT-EPS)
def pick_regions(regions):
    by_value=sorted(regions,key=lambda r:(r[0],r[1],r[2]))
    chosen=[]
    for p in by_value:
        if all(abs(p[1]-q[1])>=CFG["region_separation_yaw_fraction"] or abs(p[2]-q[2])>=CFG["region_separation_dv_mm"] for q in chosen):
            chosen.append(p)
        if len(chosen)==CFG["regions"]: break
    return chosen
def modified(theta,case):
    keys=TARGETS[case];result=theta.copy()
    value=(theta[keys[0]]+theta[keys[1]])/2 if case=="A_X_MIDPOINT" else 0.
    for k in keys:result[k]=value
    return result
def cf_panel(theta,candidates,best):
    # Include the adverse endpoint on each branch and each sign of yaw.
    sectors={}
    for p in candidates[2:]:
        if not p["reach_proven"]:continue
        key=(p["side"],np.sign(p["yaw_rad"]))
        if key not in sectors or p["B3_hi"]<sectors[key]["B3_hi"]: sectors[key]=p
    panel={p["id"]:p for p in [*candidates[:2],best,*sectors.values()] if p["reach_proven"]}
    ref=min(p["B3_hi"] for p in panel.values())
    items=[]
    for name,keys in TARGETS.items():
        values=modified(theta,name);part=CTX["g"].Parts(values); tested=[]
        for p in panel.values():
            v=margins(part,p["du_mm"],p["dv_mm"],p["yaw_rad"],name=="E_SEAT_HEIGHT")
            if name!="E_SEAT_HEIGHT":
                v.update({k:p[k] for k in ("P1_lo","P1_hi","P2_lo","P2_hi")})
            relation(v)
            if v["reach_proven"]:tested.append((v["B3_hi"],p["id"],v))
        if not tested:raise ArithmeticError("No reachable diagnostic pose including the anchor")
        high,idx,v=min(tested,key=lambda e:(e[0],e[1]))
        items.append(dict(case=name,changed_keys="|".join(keys),cf_digest=CTX["mc"].vector_digest(CTX["inputs"],values),
            original_panel_U_mm=ref,cf_panel_U_mm=high,delta_U_mm=high-ref,cf_B3_lo_mm=v["B3_lo"],
            cf_P1_lo_mm=v["P1_lo"],cf_P2_lo_mm=v["P2_lo"],winning_pose_id=idx,panel_n=len(panel),
            reachable_n=len(tested),panel_ids="|".join(map(str,sorted(panel)))))
    return items
def refine(job):
    src,old=job
    theta=original(src);geo=CTX["g"];parts=geo.Parts(theta);yaw=CTX["yaw"]
    pts=[];coverage={};region_log=[]
    def record(phase,side,fit,u,v,gamma,n,lo=None,hi=None):
        p=dict(id=len(pts),phase=phase,side=side,slice_no=fit,directions=n,du_mm=float(u),dv_mm=float(v),
               yaw_rad=float(gamma),inner_low=lo,inner_high=hi)
        p.update(margins(parts,u,v,gamma));relation(p);pts.append(p);return p
    anchor=record("anchor","anchor",0,0.,0.,0.,0)
    oldp=record("WS07","inherited",0,float(old["du_mm"]),float(old["dv_mm"]),float(old["yaw_rad"]),0)
    check(oldp["reach_proven"] and abs(oldp["B3_hi"]-float(src["best_B3_hi_mm"]))<3e-10,"Inherited U does not replay")
    check(abs(float(src["best_B3_hi_mm"])-float(old["B3_hi"]))<1e-12,"Wrong inherited candidate")
    def slices(phase,conditions,n):
        counter=dict(attempted=0,inner=0,outer_only=0,outer_empty=0,endpoints=0,reachable=0)
        opt=[]
        seen=set()
        for frac,v in conditions:
            if not (-1<=frac<=1 and -.6<=v<=.6):continue
            key=(round(frac,13),round(v,13))
            if key in seen:continue
            seen.add(key)
            g=frac*yaw;idx=sum(c["attempted"] for c in coverage.values())+counter["attempted"]+1
            counter["attempted"]+=1
            iv=geo.translation_slice(parts,v,g,n)
            if iv["inner"] is None:
                counter["outer_only" if iv["outer"] is not None else "outer_empty"]+=1
                continue
            lo,hi=iv["inner"];check(-.60000001<=lo<=hi<=.60000001,"Invalid inner slice")
            counter["inner"]+=1;inset=min(CFG["endpoint_inset_mm"],(hi-lo)/4)
            pair=[record(phase,side,idx,u,v,g,n,lo,hi) for side,u in (("low",lo+inset),("high",hi-inset))]
            counter["endpoints"]+=2
            valid=[p for p in pair if p["reach_proven"]];counter["reachable"]+=len(valid)
            if valid:opt.append((min(p["B3_hi"] for p in valid),frac,v))
        coverage[phase]=counter
        return opt
    coarse=[(f,v) for f in CFG["coarse_yaw_fractions"] for v in CFG["lateral_grid_mm"]+
            [-CFG["balance_arm_mm"]*f*yaw+s for s in CFG["balance_offsets_mm"]]]
    regions=slices("coarse",coarse,CFG["coarse_directions"])
    check(bool(regions),"No reachable coarse endpoints")
    for level in CFG["levels"]:
        seeds=pick_regions(regions)
        candidates=[(f+i*level["yaw_step"],v+j*level["dv_step"]) for _,f,v in seeds for i in (-1,0,1) for j in (-1,0,1)]
        phase="local"+str(level["directions"]);region_log.append([phase,[(f,v) for _,f,v in seeds]])
        ev=slices(phase,candidates,level["directions"]);regions=ev or regions
    proven=[p for p in pts if p["reach_proven"]]
    best=min(proven,key=lambda p:(p["B3_hi"],p["id"]))
    fw=next((p for p in pts if p["failure"]),None)
    cert=all_pose_bound(theta,yaw,CFG["yaw_bins"],CFG["outer_lateral_slabs"])
    L0=float(src["B3_lower_mm"]);U0=float(src["best_B3_hi_mm"])
    L=max(L0,cert["certificate_L_mm"]);U=min(U0,best["B3_hi"])
    check(L<=U and not(fw and L>=LIMIT),"Contradictory certified bracket")
    status="FAIL" if fw else "PASS" if L>=LIMIT else "UNRESOLVED"
    rep=dict(trial=int(src["trial"]),seed=SEED,**{k:src[k] for k in CTX["mc"].ID_FIELDS},theta_sha256=src["theta_sha256"],
        WS07_state="UNRESOLVED",WS08_state=status,reason={"FAIL":"reachable B3 failure","PASS":"continuous all-pose enclosure",
        "UNRESOLVED":"bracket straddles reserve"}[status],L0_mm=L0,U0_mm=U0,L_mm=L,U_mm=U,width_mm=U-L,
        L_gain_mm=L-L0,U_gain_mm=U0-U,original_pose_id=1,best_pose_id=best["id"],first_failure_id=None if fw is None else fw["id"],
        anchor_B3_hi=anchor["B3_hi"],slices=sum(c["attempted"] for c in coverage.values()),candidates=len(pts),
        reachable=len(proven),solver_error=0,error="",**{"best_"+k:best[k] for k in
        ("du_mm","dv_mm","yaw_rad","P1_lo","P1_hi","P2_lo","P2_hi","B3_lo","B3_hi","reach_proven","tangency","failure","directions","phase")},**cert)
    cov=[dict(phase=k,**v) for k,v in coverage.items()]
    for c in cov:c["region_seeds"]=json.dumps(dict(region_log).get(c["phase"],[]),separators=(",",":"))
    return dict(pair=rep,poses=pts,coverage=cov,cf=cf_panel(theta,pts,best),
                failed_vector=[theta[k] for k in CTX["inputs"].ids] if fw else None)
def stage_sets(rows):
    ids=[int(r["trial"]) for r in rows if r["decision"]=="UNRESOLVED"]
    pilot=[ids[j*len(ids)//100] for j in range(100)]
    return {"smoke":pilot[::4],"pilot":pilot,"main":ids}
def db(folder):
    folder.mkdir(parents=True,exist_ok=True);c=sqlite3.connect(folder/"checkpoint.sqlite",timeout=60)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS completed(i INTEGER PRIMARY KEY,data BLOB NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS metadata(signature TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS runtime(stage TEXT,added INTEGER,elapsed REAL,workers INTEGER,peak_mib REAL)")
    sig=digest(jsonbytes(CFG)+Path(__file__).read_bytes()+(ROOT/"WS08_Interval_Bounds.py").read_bytes()+jsonbytes([np.__version__,scipy.__version__]))
    with c:
        existing=c.execute("SELECT signature FROM metadata").fetchall()
        check(not existing or existing==[(sig,)],"Incompatible checkpoint")
        c.execute("INSERT OR IGNORE INTO metadata VALUES(?)",(sig,))
    return c
def run_stage(c,stage,selected,rows,best,source,workers):
    done={x[0] for x in c.execute("SELECT i FROM completed")}
    jobs=[(rows[i-1],best[i]) for i in selected if i not in done]
    if not jobs:return
    start=time.monotonic();peak=[0.];end=threading.Event();proc=psutil.Process()
    def monitor():
        while True:
            mem=0
            for child in [proc,*proc.children(recursive=True)]:
                try:mem+=child.memory_info().rss
                except psutil.Error:pass
            peak[0]=max(peak[0],mem/2**20)
            if end.wait(.25):return
    mon=threading.Thread(target=monitor,daemon=True);mon.start()
    try:
        with ProcessPoolExecutor(max_workers=workers,initializer=init_worker,initargs=(str(source),)) as pool:
            for result in pool.map(refine,jobs,chunksize=1):
                ident=result["pair"]["trial"];blob=zlib.compress(jsonbytes(result),1)
                with c:
                    prior=c.execute("SELECT data FROM completed WHERE i=?",(ident,)).fetchone()
                    check(prior is None or zlib.decompress(prior[0])==zlib.decompress(blob),"Conflicting retry")
                    c.execute("INSERT OR IGNORE INTO completed VALUES(?,?)",(ident,blob))
    finally:
        end.set();mon.join()
    elapsed=time.monotonic()-start
    with c:c.execute("INSERT INTO runtime VALUES(?,?,?,?,?)",(stage,len(jobs),elapsed,workers,peak[0]))
    print(stage,len(jobs),"additional pairs,",round(elapsed,2),"s, sum of RSS peak",round(peak[0],1),"MiB",flush=True)
def stream(c):
    for blob, in c.execute("SELECT data FROM completed ORDER BY i"):
        yield json.loads(zlib.decompress(blob))
def output(c,folder,rows,inputs):
    dest=folder/"results";dest.mkdir(parents=True,exist_ok=True)
    writers={};files={};lookup={}
    def emit(file,r):
        if file not in writers:
            if file.endswith(".gz"):
                f=io.TextIOWrapper(gzip.GzipFile(filename=str(dest/file),mode="wb",mtime=0),encoding="utf-8",newline="")
            else:f=(dest/file).open("w",newline="",encoding="utf-8")
            files[file]=f;writers[file]=csv.DictWriter(f,fieldnames=list(r),lineterminator="\n");writers[file].writeheader()
        writers[file].writerow(r)
    try:
        for payload in stream(c):
            p=payload["pair"];lookup[p["trial"]]=p
            key={k:p[k] for k in ("trial","theta_sha256")}
            emit("pair_bounds.csv",p)
            for q in payload["poses"]:emit("refined_candidate_poses.csv.gz",dict(**key,**q))
            for q in payload["coverage"]:emit("search_coverage.csv",dict(**key,**q))
            for q in payload["cf"]:emit("counterfactuals.csv",dict(**key,**q))
            pose_map={q["id"]:q for q in payload["poses"]}
            for role,i in (("P1-centred",0),("WS07 upper",1),("WS08 upper",p["best_pose_id"]),("first limiting",p["first_failure_id"])):
                if i is not None:emit("pose_comparisons.csv",dict(**key,role=role,**pose_map[i]))
            if payload["failed_vector"] is not None:
                emit("new_failure_vectors.csv.gz",dict(**key,first_failure_id=p["first_failure_id"],best_pose_id=p["best_pose_id"],**dict(zip(inputs.ids,payload["failed_vector"]))))
        for row in rows:
            i=int(row["trial"]);p=lookup.get(i);old=row["decision"]
            state=p["WS08_state"] if p else old if old!="UNRESOLVED" else "PENDING"
            why=p["reason"] if p else "retained WS07 "+row["reason"] if old!="UNRESOLVED" else "pending study stage"
            emit("classification_transitions.csv",dict(trial=i,seed=row["seed"],**{k:row[k] for k in CTX["mc"].ID_FIELDS},
               theta_sha256=row["theta_sha256"],WS07_state=old,WS08_state=state,reason=why,WS07_reason=row["reason"]))
        for a,b,dt,w,m in c.execute("SELECT * FROM runtime ORDER BY rowid"):
            emit("runtime.csv",dict(stage=a,added=b,wall_seconds=dt,workers=w,peak_sum_RSS_MiB=m))
    finally:
        for f in files.values():f.close()
    return lookup
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("stage",choices=("preflight","smoke","pilot","main","all","export"))
    ap.add_argument("--archive",type=Path,default=ROOT/"WS07_Reproducibility.zip")
    ap.add_argument("--source",type=Path,default=ROOT/"accepted");ap.add_argument("--gate",type=Path)
    ap.add_argument("--run-dir",type=Path,default=ROOT/"run");ap.add_argument("--workers",type=int,default=7)
    args=ap.parse_args();source=args.source.resolve();folder=args.run_dir.resolve();folder.mkdir(parents=True,exist_ok=True)
    gate=(args.gate or folder/"preflight").resolve()
    hashes=manifest(args.archive,source)
    if args.stage=="preflight" or not (gate/"ws07_replay_verification.json").exists():preflight(source,gate,args.workers)
    check_gate(gate)
    init_worker(source)
    nested=CTX["mc"].verify_sources(source/"baseline")
    savejson(folder/"source_hashes.json",dict(WS07_archive_sha256=ARCHIVE_HASH,WS07_payloads=hashes,WS06_payloads=nested))
    savejson(folder/"configuration.json",CFG)
    savejson(folder/"environment.json",dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,psutil=psutil.__version__,
        platform=platform.platform(),cpu_count=os.cpu_count(),workers=args.workers,blas_threads=1))
    if args.stage=="preflight":return
    rows,best=ledger(source);targets=stage_sets(rows);c=db(folder)
    try:
        for stage in (list(targets) if args.stage=="all" else [args.stage]):
            if stage in targets:run_stage(c,stage,targets[stage],rows,best,source,args.workers)
        pairs=output(c,folder,rows,CTX["inputs"])
        print("Completed",len(pairs),dict(Counter(p["WS08_state"] for p in pairs.values())),flush=True)
    finally:c.close()
if __name__=="__main__":main()
