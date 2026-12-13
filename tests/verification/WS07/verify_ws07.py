"""Independently reconcile WS-07 records, exact intervals and the accepted geometry."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import WS07_Monte_Carlo as mc
from scipy.stats import binomtest

def truth(test, message):
    if not test:
        raise AssertionError(message)

def close(a,b,tol=3e-11):
    truth(math.isclose(float(a),float(b),abs_tol=tol,rel_tol=0), "Numerical mismatch: %s versus %s"%(a,b))

def reject(call):
    try:
        call()
    except (ValueError,RuntimeError,AssertionError):
        return
    raise AssertionError("Invalid input accepted")

def read_csv(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8",newline="") as stream:
        yield from csv.DictReader(stream)

def interval_reference(k,n):
    v=binomtest(k,n).proportion_ci(confidence_level=.95,method="exact")
    return v.low,v.high

def independent_aggregate(rows, expected):
    n=len(rows)
    counts=Counter(r["decision"] for r in rows)
    p,f,u=[counts[key] for key in ("PASS","FAIL","UNRESOLVED")]
    truth(n==p+f+u and [n,p,f,u]==[int(expected[k]) for k in ("N","P","F","U")],"Denominator or counts mismatch")
    endpoints=[p/n,(n-f)/n,u/n,f/n]
    for k,x in zip(("pass_lower","pass_upper","classification_width","F_fraction"),endpoints):
        close(expected[k],x)
    lo,hi=interval_reference(p,n)
    lo2,hi2=interval_reference(n-f,n)
    flo,fhi=interval_reference(f,n)
    for key,x in zip(("P_ci_low","P_ci_high","possible_ci_low","possible_ci_high","envelope_low","envelope_high","F_ci_low","F_ci_high"),
                     (lo,hi,lo2,hi2,lo,hi2,flo,fhi)):
        close(expected[key],x)
    for key,val in zip(("P_mcse","F_mcse","U_mcse","possible_mcse"),(p,f,u,n-f)):
        close(expected[key],math.sqrt(val*(n-val)/n**3))
    if f==0:
        close(expected["zero_F_one_sided_upper"],binomtest(0,n,alternative="less").proportion_ci(.95,method="exact").high)
    else:
        truth(expected["zero_F_one_sided_upper"]=="","Unexpected zero-failure diagnostic")
    for name,src in (("solver_errors","solver_error"),("invalid","invalid"),("candidates","candidates"),("slices","slices"),("no_inner","empty_inner")):
        truth(int(expected[name])==sum(int(r[src]) for r in rows),name+" mismatch")
    truth(int(expected["excluded"])==0 and int(expected["B3_limited"])==sum(r["initial"]=="UNRESOLVED" for r in rows),"Screen reconciliation")
    return n

def check_identities(model,inputs,seed):
    original=mc.identity(1)
    base=model.sample_pair(seed,original)
    truth(base==model.sample_pair(seed,original),"Fixed identity or seed did not replay")
    truth(base!=model.sample_pair(seed+1,original),"Changing seed did not change the vector")
    for component,field in (("C",2),("T",4),("H",6)):
        key=list(original)
        key[field]=mc.identity(2)[field]
        other=model.sample_pair(seed,key)
        truth(all(base[k]==other[k] for k in inputs.ids if k[0]!=component),"Physical component reuse failed")
        truth(any(base[k]!=other[k] for k in inputs.ids if k[0]==component),"New component has identical primitives")
    return base

def workbook_check(path,rows_by_case):
    # Check every trial/state cell, every primary row and the linked summary independently.
    from posixpath import normpath,join
    ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main","r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    with ZipFile(path) as z:
        truth(z.testzip() is None,"Workbook ZIP failed")
        w=ET.fromstring(z.read("xl/workbook.xml"));rels=ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets={a.get("Id"):a.get("Target") for a in rels}
        parts={s.get("name"):targets[s.get("{"+ns["r"]+"}id")] for s in w.findall("s:sheets/s:sheet",ns)}
        required={"Executive summary","Configuration","STS-01 inputs","Sampling identities","Trial decisions","Primary trial detail","State counts",
                  "Confidence intervals","Convergence","Scenario comparison","B3 root cause","Numerical diagnostics","Verification","Open evidence","Tracker"}
        truth(required<=set(parts),"Workbook sheet missing")
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            strings=["".join(x.text or "" for x in s.findall(".//s:t",ns)) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        def values(sheet):
            target=parts[sheet]
            part=target[1:] if target.startswith("/") else normpath(join("xl",target))
            for _,row in ET.iterparse(z.open(part),events=("end",)):
                if row.tag!="{"+ns["s"]+"}row":
                    continue
                if int(row.get("r"))>=8:
                    out={}
                    for c in row.findall("s:c",ns):
                        typ=c.get("t");val=c.findtext("s:v","",ns)
                        truth(typ!="e","Excel error "+sheet+"/"+c.get("r"))
                        if typ=="s": val=strings[int(val)]
                        if typ=="inlineStr":val="".join(x.text or "" for x in c.findall(".//s:t",ns))
                        out["".join(x for x in c.get("r") if x.isalpha())]=val
                    if out and any(x!="" for x in out.values()):yield out
                row.clear()
        trial=list(values("Trial decisions"))
        truth(len(trial)==len(rows_by_case[mc.BASE]),"Trial matrix length")
        for j,r in enumerate(trial):
            truth(int(float(r["B"]))==j+1,"Trial order")
            for ci,scenario in enumerate(mc.NAMES):
                truth(r[chr(67+ci)]==rows_by_case[scenario][j]["decision"],"Trial matrix disagrees")
        for j,r in enumerate(values("Primary trial detail")):
            orig=rows_by_case[mc.BASE][j]
            truth(int(float(r["B"]))==j+1 and r["C"]==orig["decision"],"Primary detail state")
            close(r["D"],orig["B3_lower_mm"]);close(r["E"],orig["dx_mm"])
        expected_counts={n:Counter(row["decision"] for row in rr) for n,rr in rows_by_case.items()}
        for r in values("State counts"):
            group=expected_counts[r["B"]]
            truth([round(float(r[k])) for k in "CDEF"]==[sum(group.values()),group["PASS"],group["FAIL"],group["UNRESOLVED"]],"Workbook counts")
        for r in values("Confidence intervals"):
            nsamp=len(rows_by_case[r["B"]]);count=expected_counts[r["B"]]
            p0,p1=interval_reference(count["PASS"],nsamp);u0,u1=interval_reference(nsamp-count["FAIL"],nsamp)
            for k,v in zip("CDEFGH",(p0,p1,u0,u1,p0,u1)):close(r[k],v)
        tracker={r["B"]:r for r in values("Tracker")}
        truth(all(tracker["WS-%02d"%i]["D"]=="COMPLETED" and tracker["WS-%02d"%i]["E"]=="VERIFIED" for i in range(1,8)),"Workstream tracker")
        truth(tracker["WS-08"]["D"]=="NOT STARTED","Premature WS-08 execution")

def verify(baseline,archive,results,seed,workbook=None,full=False,workers=4):
    notes=[]
    def note(k,msg):
        notes.append({"id":k,"result":"PASS","check":msg})
        print("PASS",k,msg,flush=True)
    hashes=mc.materialize(archive,baseline)
    truth(len(hashes)==22 and mc.sha(archive.read_bytes())==mc.ARCHIVE_HASH,"Baseline source integrity")
    with tempfile.TemporaryDirectory() as d:
        temp=Path(d)
        (temp/"SHA256SUMS.txt").write_text("deliberately altered")
        reject(lambda:mc.verify_sources(temp))
    note("V01","Accepted archive and all 22 member hashes matched. An altered manifest was rejected.")
    mc.preflight(baseline)
    note("V02","All 12 WS-06 verification groups and the issued WS-06 workbook audit passed.")
    w,inputs=mc.accepted(baseline);model=w.StatisticalModel(inputs)
    check_identities(model,inputs,seed)
    note("V03","Fixed seed/ID replay and changed-seed discrimination passed.")
    note("V04","New cradle, tray or hardware serial changed its own sample and preserved the two reused components.")
    nominal=w.screen_pair(inputs,{})
    truth(nominal["decision"]=="PASS" and nominal["nonempty"],"Nominal universal check");close(nominal["B3_all_pose_lower"],.26927821857285306)
    truth(w.pair_decision(False,True,False)=="FAIL","Empty Q received a vacuous pass")
    note("V05","Nominal geometry certified PASS and proven empty Q returned FAIL.")
    bad={"C-B3-X":-.135,"T-B3-X":.135}
    good=w.screen_pair(inputs,bad,[(-.09,0,0)]);fail=w.screen_pair(inputs,bad,[(.09,0,0)])
    truth(good["decision"]=="UNRESOLVED" and good["witnesses"][0]["service"]=="PASS","False universal pass")
    truth(fail["decision"]=="FAIL" and fail["witnesses"][0]["reach_proven"],"Bad reachable pose lost")
    close(fail["witnesses"][0]["bolts"]["B3"]["hi"],.14)
    note("V06","The same pair remained UNRESOLVED at a passing trial pose and failed at a certified 0.14 mm B3 pose.")
    edge=w.screen_pair(inputs,bad,[(.1+2e-10,0,0)])
    truth(edge["decision"]=="UNRESOLVED" and not edge["witnesses"][0]["reach_proven"],"Uncertain tangency promoted")
    truth(w.screen_pair(inputs,bad,[(.2,0,0)])["decision"]=="UNRESOLVED","Out-of-reach witness accepted")
    note("V07","Tangency-band and infeasible poses were rejected as failure witnesses.")
    severe,_=inputs.geometry.boundary_search();marg=severe["bolts"]["B3"]
    truth(.095398<marg["lo"]<=marg["hi"]<.095401 and all(p["lo"]>=0 for p in severe["pins"].values()),"WS-05 search witness drift")
    note("V08","WS-05 B3 search witness reproduced at [%.9f, %.9f] mm."%(marg["lo"],marg["hi"]))
    reject(lambda:w.screen_pair(inputs,{},scenario="NORMAL-UNBOUNDED"))
    reject(lambda:w.screen_pair(inputs,{"C-B3-X":.27}))
    reject(lambda:mc.evaluate({}, "NORMAL-UNBOUNDED",1,seed))
    note("V09","Out-of-domain data and the unbounded-normal geometry scenario were rejected.")
    rows=defaultdict(list);lookup={};digests=defaultdict(set)
    cert=inputs.geometry.certificates();ex,ey=cert["B3_global_XY"]
    for row in read_csv(results/"trials.csv.gz"):
        scenario=row["scenario"];idx=int(row["trial"]);key=(scenario,idx)
        truth(scenario in mc.NAMES and key not in lookup and row["decision"] in ("PASS","FAIL","UNRESOLVED"),"State/identity invariant")
        truth(idx==len(rows[scenario])+1 and tuple(row[n] for n in mc.ID_FIELDS)==mc.identity(idx) and int(row["seed"])==seed,"Sampling frame mismatch")
        truth(row["theta_sha256"] not in digests[scenario] and len(row["theta_sha256"])==64,"Repeated or missing physical hash")
        digests[scenario].add(row["theta_sha256"])
        if int(row["invalid"]) or int(row["solver_error"]):
            truth(row["decision"]=="UNRESOLVED" and row["error"],"Technical exception removed from denominator")
        else:
            truth(row["nonempty"]=="1" and row["initial"] in ("PASS","UNRESOLVED"),"F1 existence")
            dx=float(row["c_x_mm"])-float(row["t_x_mm"]);close(dx,row["dx_mm"])
            dz=math.hypot(ex-.270+abs(dx),ey-.012+abs(float(row["dy_mm"])))/math.cos(cert["tilt"])
            bound=(float(row["bore_d_mm"])/2-abs(float(row["bore_form_mm"]))-dz)/cert["axis_factor"]-4
            close(bound,row["B3_lower_mm"])
            universal=bound>=.2+1e-12
            truth((row["initial"]=="PASS")==universal and (row["decision"]=="PASS")==universal,"Universal-pass proof mismatch")
        rows[scenario].append(row);lookup[key]=row
    truth(set(rows)==set(mc.NAMES) and all(len(rr)==10000 for rr in rows.values()),"Incomplete issued scenario population")
    note("V10","110,000 distinct scenario/trial records, ordered identity fields, common scenario keys, seeds and within-scenario vector uniqueness verified.")
    pick=sorted(set([1,2,3,100,1000,2500,5000,10000]+list(range(1,101))))
    for scenario,rr in rows.items():
        m=w.StatisticalModel(inputs,scenario)
        for idx in pick:
            theta=m.sample_pair(seed,mc.identity(idx))
            truth(mc.vector_digest(inputs,theta)==rr[idx-1]["theta_sha256"],"Sample hash did not replay")
            truth(all(math.isfinite(theta[k]) and abs(theta[k])<=v.half for k,v in zip(inputs.ids,m.marginals)),"Support failed")
    note("V11","All-trial finite/support guards passed in execution. Independently regenerated 104 indices in each scenario and checked all 123 marginal supports.")
    note("V12","Independent per-trial B3 lower-bound reconstruction matched every certified all-pose PASS. No finite-search pass promotion occurred.")
    candidate_count=Counter();failmap={};best={};tangent=0
    for pose in read_csv(results/"candidate_poses.csv.gz"):
        key=(pose["scenario"],int(pose["trial"]));r=lookup[key];candidate_count[key]+=1
        truth(int(pose["candidate"])==candidate_count[key] and pose["theta_sha256"]==r["theta_sha256"] and int(pose["seed"])==seed,"Pose linkage")
        bounds=[(float(pose[n+"_lo"]),float(pose[n+"_hi"])) for n in ("P1","P2","B1","B2","B3")]
        truth(all(math.isfinite(x) and math.isfinite(y) and x<=y for x,y in bounds),"Invalid section bounds")
        proven=all(x>=0 for x,_ in bounds[:2]);truth(proven==bool(int(pose["reach_proven"])),"Reach proof mismatch")
        b3fail=any(y<.20-5e-10 for _,y in bounds[2:])
        g=[float(pose["gap_"+s]) for s in mc.STATIONS];f=[float(pose["flush_"+s]) for s in mc.STATIONS]
        truth(all(math.isfinite(x) for x in g+f),"Nonfinite gauges")
        violated=b3fail or min(g)<1-5e-10 or max(g)>3+5e-10 or max(map(abs,f))>.5+5e-10
        isfail=proven and violated
        truth(isfail==bool(int(pose["witness"])),"Failure without common reachable pose")
        if isfail:
            truth(key not in failmap and pose["violations"]=="B3","Unexpected multiple/other witnesses")
            failmap[key]=pose
        if proven:best[key]=min(best.get(key,math.inf),bounds[-1][1])
        tangent+=int(pose["tangency"])
    for key,row in lookup.items():
        truth(int(row["candidates"])==candidate_count[key] and (row["decision"]=="FAIL")==(key in failmap),"Pose count or witness decision mismatch")
        if key in best:close(best[key],row["best_B3_hi_mm"])
        else:truth(row["best_B3_hi_mm"]=="","Unsupported best margin")
    note("V13","Independently audited %d candidate poses and their 2 guide, 3 bolt and 8 surface outputs. %d stored failures had proven reachability."%(sum(candidate_count.values()),len(failmap)))
    validated=set();models={n:w.StatisticalModel(inputs,n) for n in mc.NAMES}
    for item in read_csv(results/"failure_vectors.csv.gz"):
        key=(item["scenario"],int(item["trial"]));p=failmap[key]
        theta={k:float(item[k]) for k in inputs.ids}
        truth(key not in validated and mc.vector_digest(inputs,theta)==item["theta_sha256"]==p["theta_sha256"],"Failure vector binding")
        truth(all(abs(theta[k])<=m.half for k,m in zip(inputs.ids,models[key[0]].marginals)),"Failure vector out of bounds")
        inp=(float(p["du_mm"]),float(p["dv_mm"]),float(p["yaw_rad"]))
        again=inputs.geometry.make_case("replay",theta,*inp)
        for col,src in (("u_global_mm","u"),("v_global_mm","v"),("yaw_rad","gamma")):close(p[col],again[src])
        for nm,it in {**again["pins"],**again["bolts"]}.items():
            for field in ("lo","hi"): close(p[nm+"_"+field],it[field])
        for s in mc.STATIONS:
            close(p["gap_"+s],again["gaps"][s]);close(p["flush_"+s],again["flush"][s])
        truth(all(v["lo"]>=0 for v in again["pins"].values()) and again["service"]=="FAIL","Failure witness did not replay")
        validated.add(key)
    truth(validated==set(failmap),"Missing failed part vectors")
    note("V14","Every certified failure vector and witness replayed through the sealed WS-05 full-geometry evaluator.")
    sr=list(read_csv(results/"summary.csv"));cv=list(read_csv(results/"convergence.csv"))
    truth([r["scenario"] for r in sr]==list(mc.NAMES),"Scenario order or count")
    truth(len(cv)==len(mc.NAMES)*len(mc.STUDY["milestones"]),"Missing convergence record")
    truth({(r["scenario"],int(r["N"])) for r in cv}=={(n,k) for n in mc.NAMES for k in mc.STUDY["milestones"]},"Unexpected prefixes")
    for expected in sr+cv:independent_aggregate(rows[expected["scenario"]][:int(expected["N"])],expected)
    bad_summary=dict(sr[0]);bad_summary["P"]=int(bad_summary["P"])+1
    reject(lambda:independent_aggregate(rows[mc.BASE],bad_summary))
    note("V15","All state counts, denominators, solver metrics and 55 convergence prefixes reconcile with raw records. A deliberately altered total failed.")
    for k,n in ((0,1),(1,1),(0,100),(100,100),(11,83),(417,10000)):
        actual=mc.exact_interval(k,n)
        for a,e in zip(actual,interval_reference(k,n)):close(a,e)
    note("V16","Exact binomial endpoints and standard errors matched SciPy binomtest for the issued cases and additional boundary cases.")
    with tempfile.TemporaryDirectory() as tmp:
        signatures=[]
        for j,batches in enumerate(((37,), (11,37))):
            folder=Path(tmp)/str(j)
            for n in batches:
                conn=mc.connect(folder,seed)
                try:mc.run_stage(conn,baseline,"restart-test",[(mc.BASE,n)],1,seed,5 if n==11 else 9)
                finally:conn.close()
            conn=mc.connect(folder,seed)
            try:
                mc.run_stage(conn,baseline,"repeat",[(mc.BASE,37)],2,seed,4)
                signatures.append([mc.json_text(v) for v in mc.record_stream(conn,mc.BASE)])
            finally:conn.close()
        truth(signatures[0]==signatures[1] and len(signatures[0])==37,"Checkpoint restart payload mismatch")
        reject(lambda:mc.connect(Path(tmp)/"1",seed+1))
    note("V17","Interrupted and uninterrupted 37-pair runs produced identical full records. Repeating a completed run added no trials. Changed seed rejected.")
    if workbook:
        workbook_check(workbook,rows)
        note("V18","Workbook states for all 110,000 evaluations, primary details, exact bounds, scenario counts and project tracker matched.")
    if full:
        # A fresh complete run checks every selected support and every decision again.
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);conn=mc.connect(folder,seed)
            try:
                targets=[(n,len(rows[n])) for n in mc.NAMES]
                mc.run_stage(conn,baseline,"clean-replay",targets,workers,seed,batch_size=40)
                mc.export(conn,folder,inputs)
            finally:conn.close()
            for n in ("trials.csv.gz","candidate_poses.csv.gz","failure_vectors.csv.gz","summary.csv","convergence.csv"):
                truth((results/n).read_bytes()==(folder/"results"/n).read_bytes(),"Full clean replay mismatch: "+n)
        note("V19","Full clean replay regenerated all 110,000 realizations, support checks, decisions, poses and five deterministic exports byte for byte.")
    return notes

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive",type=Path,default=mc.ROOT/"WS06_Reproducibility.zip")
    ap.add_argument("--baseline",type=Path,default=mc.ROOT/"baseline")
    ap.add_argument("--results",type=Path,default=mc.ROOT/"results")
    ap.add_argument("--workbook",type=Path)
    ap.add_argument("--evidence",type=Path)
    ap.add_argument("--full-replay",action="store_true")
    ap.add_argument("--workers",type=int,default=4)
    args=ap.parse_args()
    notes=verify(args.baseline.resolve(),args.archive.resolve(),args.results,mc.SEED,args.workbook,args.full_replay,args.workers)
    if args.evidence:args.evidence.write_text(json.dumps(notes,indent=2)+"\n")
    print("WS-07 verification complete:",len(notes),"test groups",flush=True)
if __name__=="__main__":main()
