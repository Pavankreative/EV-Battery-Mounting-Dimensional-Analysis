"""Monte Carlo assembly-event bounds on the immutable WS-06 synthetic model."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import struct
import subprocess
import sys
import time
from zipfile import ZipFile

# The small matrix products in the accepted sampler use one BLAS thread per worker.
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
sys.dont_write_bytecode = True
import numpy as np
import scipy
from scipy.stats import beta

BASE = "STS-01"
ALT = ("PRIMITIVE-INDEPENDENT", "B3-POS", "B3-NEG", "SIZE-SCALE-2", "SIZE-SCALE-4",
       "UNIFORM-BOX", "UNIFORM-MATCH-SD", "SEAT-INDEPENDENT", "SEAT-COMMON", "SETUP-REDISTRIBUTED")
NAMES = (BASE,) + ALT
SEED = 20261203
MARK = "STS-01: HYPOTHETICAL / SYNTHETIC / NOT MEASURED / NOT APPROVED FOR PRODUCTION."
ARCHIVE_HASH = "7003bf8e626fac08fdc094b79d3dcaa0ea657c1188f257567f1388a70770628a"
MANIFEST_HASH = "fce075fbb4da301365996568efdf61e2b0d3645e16f30ba35df7681e520c8598"
ID_FIELDS = ("campaign", "cradle_setup", "cradle_serial", "tray_setup", "tray_serial", "hardware_lot", "hardware_set")
STATIONS = ("RL", "RR", "FL", "FR")
ROOT = Path(__file__).resolve().parent
STUDY = {"revision":"0.1", "seed":SEED, "primary":10000, "sensitivity_per_scenario":10000,
         "milestones":[100,1000,2500,5000,10000], "batch_size":25,
         "scenario_order":list(NAMES), "classification":"WS06 certificate or certified reachable failure; otherwise unresolved",
         "search":{"first_directions":48, "refined_directions":96, "coarse_gate_mm":0.255, "refine_gate_mm":0.225,
                   "coarse_yaw_fractions":[-0.55,0.55], "refined_yaw_fractions":[-0.76,0.76,-0.30,0.30],
                   "balance_arm_mm":150, "refined_lateral_offsets_mm":[-0.018,0.018]},
         "identity":"Unshared eight-digit trial index at all seven scope keys. Same keys and seed across scenarios.",
         "confidence":0.95, "marking":MARK, "accepted_archive_sha256":ARCHIVE_HASH}
WORKER = {}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def json_text(obj):
    return json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",",":"))

def verify_sources(baseline):
    manifest = (baseline/"SHA256SUMS.txt").read_bytes()
    if sha(manifest) != MANIFEST_HASH:
        raise RuntimeError("Accepted WS-06 source manifest mismatch")
    observed = {}
    for line in manifest.decode().splitlines():
        expected, name = line.split("  ",1)
        actual = sha((baseline/name).read_bytes())
        if actual != expected:
            raise RuntimeError("Accepted WS-06 input hash mismatch: "+name)
        observed[name] = actual
    if len(observed) != 22:
        raise RuntimeError("Expected 22 sealed inputs")
    return observed

def materialize(archive, baseline):
    if sha(archive.read_bytes()) != ARCHIVE_HASH:
        raise RuntimeError("Accepted WS-06 archive hash mismatch")
    if not baseline.exists():
        baseline.mkdir(parents=True)
        with ZipFile(archive) as source:
            if source.testzip() is not None:
                raise RuntimeError("Corrupt WS-06 archive")
            source.extractall(baseline)
    return verify_sources(baseline)

def preflight(baseline):
    verify_sources(baseline)
    executed = subprocess.run([sys.executable, "-B", str(baseline/"verify_ws06.py"), "--source", str(baseline/"source"),
                               "--workbook", str(baseline/"WS06_Statistical_Distribution_Registers.xlsx")],
                              text=True, capture_output=True)
    transcript = executed.stdout + executed.stderr
    if executed.returncode or sum(line.startswith("PASS  V") for line in transcript.splitlines()) != 12 or "PASS  Issued workbook" not in transcript:
        raise RuntimeError("WS-06 verifier discrepancy\n"+transcript)
    return transcript

def accepted(baseline):
    spec = importlib.util.spec_from_file_location("ws06_sealed", baseline/"WS06_Statistical_Model.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, module.Inputs(baseline/"source")

def identity(index):
    if index < 1:
        raise ValueError("Trial identity is one-based")
    return tuple("%s%08d" % (prefix,index) for prefix in ("CM","CS","CR","TS","TR","HL","HS"))

def vector_digest(inputs, theta):
    if set(theta) != set(inputs.ids):
        raise ValueError("Sample does not contain the 123 accepted IDs")
    return sha(struct.pack("<123d", *(theta[k] for k in inputs.ids)))

def init_worker(path):
    mod, inputs = accepted(Path(path))
    WORKER.clear()
    WORKER.update(module=mod, inputs=inputs, models={})

def flatten_pose(index, du, dv, yaw, phase, value):
    p = dict(candidate=index, phase=phase, du_mm=du, dv_mm=dv, yaw_rad=yaw,
             u_global_mm=value["u"], v_global_mm=value["v"], reach=value["reach"],
             reach_proven=int(value["reach_proven"]), service=value["service"])
    for key, item in {**value["pins"], **value["bolts"]}.items():
        p[key+"_lo"] = item["lo"]
        p[key+"_hi"] = item["hi"]
    for st in STATIONS:
        p["gap_"+st] = value["gaps"][st]
        p["flush_"+st] = value["flush"][st]
    p["tangency"] = int(any(v["lo"] <= 0 <= v["hi"] for v in value["pins"].values()) or value["reach"] == "boundary")
    failed = [k for k,v in value["bolts"].items() if v["hi"] < 0.2-5e-10]
    failed.extend("gap_"+k for k,v in value["gaps"].items() if v < 1-5e-10 or v > 3+5e-10)
    failed.extend("flush_"+k for k,v in value["flush"].items() if abs(v) > 0.5+5e-10)
    p["violations"] = ",".join(failed)
    p["witness"] = int(value["reach_proven"] and value["service"] == "FAIL")
    p["angular_tol_mm"] = 2e-6
    p["service_epsilon_mm"] = 5e-10
    return p

def search_enclosed_slices(mod, inputs, scenario, theta, row, poses):
    """Search inside certified one-dimensional slices. This routine never returns PASS."""
    geo = inputs.geometry
    parts = geo.Parts(theta)
    ymax = geo.certificates()["yaw"]
    chosen_end = 0 if row["dx_mm"] >= 0 else 1
    opts = STUDY["search"]
    best = math.inf

    def probe(fraction, lateral, directions, phase):
        nonlocal best
        yaw = fraction*ymax
        dv = -opts["balance_arm_mm"]*yaw+lateral
        row["slices"] += 1
        interval = geo.translation_slice(parts, dv, yaw, directions)["inner"]
        if interval is None:
            row["empty_inner"] += 1
            return False
        du = interval[chosen_end]
        tested = mod.screen_pair(inputs,theta,[(du,dv,yaw)],scenario=scenario)
        candidate = flatten_pose(len(poses)+1,du,dv,yaw,phase,tested["witnesses"][0])
        if candidate["reach_proven"]:
            best = min(best,candidate["B3_hi"])
            row["best_B3_hi_mm"] = best
        poses.append(candidate)
        return tested["decision"] == "FAIL" and bool(candidate["witness"])

    if probe(0.,0.,opts["first_directions"],"zero-yaw"):
        return True
    if best > opts["coarse_gate_mm"] and math.isfinite(best):
        return False
    for fraction in opts["coarse_yaw_fractions"]:
        if probe(fraction,0.,opts["first_directions"],"coarse"):
            return True
    if best > opts["refine_gate_mm"] and math.isfinite(best):
        return False
    for fraction in opts["refined_yaw_fractions"]:
        for lateral in opts["refined_lateral_offsets_mm"]:
            if probe(fraction,lateral,opts["refined_directions"],"refined"):
                return True
    return False

def evaluate(context, scenario, index, seed=SEED):
    if scenario not in NAMES:
        raise ValueError("Unbounded or unknown geometry scenario")
    mod, inputs = context["module"], context["inputs"]
    if scenario not in context["models"]:
        context["models"][scenario] = mod.StatisticalModel(inputs,scenario)
    model = context["models"][scenario]
    ident = identity(index)
    row = dict(scenario=scenario, trial=index, seed=seed, **dict(zip(ID_FIELDS,ident)), theta_sha256="",
               decision="UNRESOLVED", reason="solver_error", initial="", nonempty="", B3_lower_mm=None,
               c_x_mm=None,t_x_mm=None,dx_mm=None,dy_mm=None,bore_d_mm=None,bore_form_mm=None,
               shank_x_mm=None,shank_y_mm=None,flange_mm=None,roll_rad=None,pitch_rad=None,
               slices=0,empty_inner=0,candidates=0,best_B3_hi_mm=None,invalid=0,solver_error=0,error="")
    poses = []
    part_values = None
    phase = "sampling"
    try:
        theta = model.sample_pair(seed,ident)
        row["theta_sha256"] = vector_digest(inputs,theta)
        if any(not math.isfinite(theta[k]) or abs(theta[k]) > m.half for k,m in zip(inputs.ids,model.marginals)):
            raise ValueError("Nonfinite value or outside selected support")
        phase = "geometry"
        _,roll,pitch = inputs.geometry.Parts(theta).flat_contact()
        row.update(c_x_mm=theta["C-B3-X"],t_x_mm=theta["T-B3-X"], dx_mm=theta["C-B3-X"]-theta["T-B3-X"],
                   dy_mm=theta["C-B3-Y"]-theta["T-B3-Y"],bore_d_mm=9+theta["T-B3-D"],bore_form_mm=theta["T-B3-F"],
                   shank_x_mm=theta["H-B3-X"],shank_y_mm=theta["H-B3-Y"],flange_mm=8+theta["T-FLG-F"],roll_rad=roll,pitch_rad=pitch)
        start = mod.screen_pair(inputs,theta,scenario=scenario)
        row.update(initial=start["decision"], nonempty=int(start["nonempty"]), B3_lower_mm=start["B3_all_pose_lower"])
        state = start["decision"]
        if state == "UNRESOLVED":
            witnessed = search_enclosed_slices(mod,inputs,scenario,theta,row,poses)
            state = mod.pair_decision(True if start["nonempty"] else None,False,witnessed)
        row.update(decision=state,reason={"PASS":"all_pose_certificate","FAIL":"certified_witness" if poses else "empty_Q",
                                        "UNRESOLVED":"no_all_pose_proof_or_witness"}[state])
        if state == "FAIL":
            part_values = [theta[k] for k in inputs.ids]
    except (ValueError, ArithmeticError, RuntimeError, KeyError) as error:
        row.update(invalid=int(phase=="sampling"),solver_error=int(phase!="sampling"),
                   reason="invalid_input" if phase=="sampling" else "solver_error",error=type(error).__name__+": "+str(error))
    row["candidates"] = len(poses)
    return {"trial":row,"poses":poses,"failed_vector":part_values}

def batch_job(job):
    scenario, indices, seed = job
    return [evaluate(WORKER,scenario,i,seed) for i in indices]

def connect(folder, seed):
    folder.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(folder/"checkpoint.sqlite",timeout=60)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS trial(scenario TEXT, idx INTEGER, payload TEXT NOT NULL, PRIMARY KEY(scenario,idx))")
    conn.execute("CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS timing(stage TEXT, added INTEGER, seconds REAL, workers INTEGER)")
    config = dict(STUDY,seed=seed)
    sig = json_text({"study":config, "engine":sha(Path(__file__).read_bytes()), "numpy":np.__version__, "scipy":scipy.__version__})
    with conn:
        conn.execute("INSERT OR IGNORE INTO metadata VALUES('signature',?)",(sig,))
        if conn.execute("SELECT value FROM metadata WHERE key='signature'").fetchone()[0] != sig:
            raise RuntimeError("Checkpoint uses a different engine, environment or study configuration")
    return conn

def run_stage(conn, baseline, stage, targets, workers, seed=SEED, batch_size=25):
    begin = time.monotonic()
    jobs = []
    for scenario,count in targets:
        if scenario not in NAMES or count < 0:
            raise ValueError("Invalid bounded scenario or sample count")
        done = {r[0] for r in conn.execute("SELECT idx FROM trial WHERE scenario=? AND idx<=?",(scenario,count))}
        new = [i for i in range(1,count+1) if i not in done]
        jobs.extend((scenario,new[k:k+batch_size],seed) for k in range(0,len(new),batch_size))
    if not jobs:
        return 0
    def commit(records):
        with conn:
            for record in records:
                row = record["trial"]
                key = (row["scenario"],row["trial"])
                prior = conn.execute("SELECT payload FROM trial WHERE scenario=? AND idx=?",key).fetchone()
                payload = json_text(record)
                if prior and prior[0] != payload:
                    raise RuntimeError("Conflicting deterministic checkpoint at "+str(key))
                conn.execute("INSERT OR IGNORE INTO trial VALUES(?,?,?)",(*key,payload))
    if workers == 1:
        init_worker(baseline)
        for job in jobs:
            commit(batch_job(job))
    else:
        with ProcessPoolExecutor(max_workers=workers,initializer=init_worker,initargs=(str(baseline),)) as pool:
            for records in pool.map(batch_job,jobs):
                commit(records)
    elapsed = time.monotonic()-begin
    added = sum(len(job[1]) for job in jobs)
    with conn:
        conn.execute("INSERT INTO timing VALUES(?,?,?,?)",(stage,added,elapsed,workers))
    print("%s: %d new attempts in %.2f s with %d workers"%(stage,added,elapsed,workers),flush=True)
    return added

def record_stream(conn,scenario):
    for (payload,) in conn.execute("SELECT payload FROM trial WHERE scenario=? ORDER BY idx",(scenario,)):
        yield json.loads(payload)

def exact_interval(k,n,level=.95):
    if n<1 or not (0<=k<=n) or not (0<level<1):
        raise ValueError("Invalid binomial arguments")
    tail = (1-level)/2
    return (0. if k==0 else float(beta.ppf(tail,k,n-k+1)), 1. if k==n else float(beta.ppf(1-tail,k+1,n-k)))

def summary(rows):
    if not rows:
        raise ValueError("Empty sample")
    n = len(rows)
    counts = Counter(r["decision"] for r in rows)
    p,f,u = (counts[k] for k in ("PASS","FAIL","UNRESOLVED"))
    if n != p+f+u:
        raise ValueError("Unrecognized state")
    a,b = exact_interval(p,n)
    c,d = exact_interval(p+u,n)
    ef,ff = exact_interval(f,n)
    def se(k):
        return math.sqrt((k/n)*(1-k/n)/n)
    return dict(scenario=rows[0]["scenario"],N=n,P=p,F=f,U=u,pass_lower=p/n,pass_upper=(p+u)/n,
                classification_width=u/n,P_ci_low=a,P_ci_high=b,possible_ci_low=c,possible_ci_high=d,
                envelope_low=a,envelope_high=d,P_mcse=se(p),possible_mcse=se(p+u),F_mcse=se(f),U_mcse=se(u),
                F_fraction=f/n,F_ci_low=ef,F_ci_high=ff,zero_F_one_sided_upper=(1-.05**(1/n) if f==0 else None),
                B3_limited=sum(r["initial"]=="UNRESOLVED" for r in rows),
                solver_errors=sum(r["solver_error"] for r in rows),invalid=sum(r["invalid"] for r in rows),excluded=0,
                candidates=sum(r["candidates"] for r in rows),slices=sum(r["slices"] for r in rows),
                no_inner=sum(r["empty_inner"] for r in rows))

def csv_writer(path,fields):
    if path.suffix==".gz":
        handle = io.TextIOWrapper(gzip.GzipFile(filename=str(path),mode="wb",mtime=0),encoding="utf-8",newline="")
    else:
        handle = path.open("w",encoding="utf-8",newline="")
    writer=csv.DictWriter(handle,fieldnames=fields,lineterminator="\n")
    writer.writeheader()
    return handle,writer

def table(path,rows):
    rows=list(rows)
    if rows:
        handle,writer=csv_writer(path,list(rows[0]))
        with handle:
            writer.writerows(rows)

def export(conn,folder,inputs):
    dest=folder/"results"
    dest.mkdir(parents=True,exist_ok=True)
    summaries,convergence=[],[]
    handles={}
    def put(name,data):
        if name not in handles:
            handles[name]=csv_writer(dest/name,list(data))
        handles[name][1].writerow(data)
    try:
        for scenario in NAMES:
            rows=[]
            for entry in record_stream(conn,scenario):
                row=entry["trial"]
                rows.append(row)
                put("trials.csv.gz",row)
                prefix={k:row[k] for k in ("scenario","trial","seed","theta_sha256")}
                for pose in entry["poses"]:
                    put("candidate_poses.csv.gz",dict(prefix,**pose))
                if entry["failed_vector"] is not None:
                    put("failure_vectors.csv.gz",dict(prefix,**dict(zip(inputs.ids,entry["failed_vector"]))))
            if rows:
                if [r["trial"] for r in rows] != list(range(1,len(rows)+1)):
                    raise RuntimeError("Incomplete trial prefix for "+scenario)
                summaries.append(summary(rows))
                for k in sorted(set(STUDY["milestones"]+[len(rows)])):
                    if k<=len(rows):
                        convergence.append(summary(rows[:k]))
    finally:
        for h,_ in handles.values():
            h.close()
    table(dest/"summary.csv",summaries)
    table(dest/"convergence.csv",convergence)
    table(dest/"runtime.csv",(dict(stage=a,added=b,elapsed_s=c,workers=d) for a,b,c,d in conn.execute("SELECT * FROM timing ORDER BY rowid")))
    return summaries

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight","smoke","pilot","main","sensitivity","all","export"))
    parser.add_argument("--archive",type=Path,default=ROOT/"WS06_Reproducibility.zip")
    parser.add_argument("--baseline",type=Path,default=ROOT/"baseline")
    parser.add_argument("--run-dir",type=Path,default=ROOT/"run")
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--seed",type=int,default=SEED)
    args=parser.parse_args()
    if args.workers<1:
        parser.error("workers must be positive")
    baseline=args.baseline.resolve()
    hashes=materialize(args.archive,baseline)
    args.run_dir.mkdir(parents=True,exist_ok=True)
    if args.stage=="preflight" or not (args.run_dir/"ws06_verification.txt").exists():
        log=preflight(baseline)
        (args.run_dir/"ws06_verification.txt").write_text(log,encoding="utf-8")
        print(log,flush=True)
    (args.run_dir/"source_hashes.json").write_text(json.dumps(hashes,indent=2)+"\n")
    (args.run_dir/"configuration.json").write_text(json.dumps(dict(STUDY,seed=args.seed),indent=2)+"\n")
    (args.run_dir/"environment.json").write_text(json.dumps(dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,
        platform=platform.platform(),machine=platform.machine(),logical_cpus=os.cpu_count(),blas_threads=1),indent=2)+"\n")
    if args.stage=="preflight":
        return
    conn=connect(args.run_dir,args.seed)
    try:
        stages={"smoke":[(BASE,100)],"pilot":[(BASE,1000)],"main":[(BASE,STUDY["primary"])],
                "sensitivity":[(n,STUDY["sensitivity_per_scenario"]) for n in ALT]}
        order=list(stages) if args.stage=="all" else [args.stage]
        for stage in order:
            if stage in stages:
                run_stage(conn,baseline,stage,stages[stage],args.workers,args.seed,STUDY["batch_size"])
        _,inputs=accepted(baseline)
        for row in export(conn,args.run_dir,inputs):
            print(row["scenario"],row["N"],row["P"],row["F"],row["U"],flush=True)
    finally:
        conn.close()

if __name__=="__main__":
    main()
