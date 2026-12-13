"""Root-cause, matched-scenario and convergence diagnostics from issued trial records."""
import argparse
from collections import Counter
import csv
import gzip
import json
import math
from pathlib import Path
import numpy as np
import WS07_Monte_Carlo as mc

def read(path):
    op=gzip.open if path.suffix==".gz" else open
    with op(path,"rt",newline="",encoding="utf-8") as f:
        yield from csv.DictReader(f)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results",type=Path,default=Path("results"));ap.add_argument("--baseline",type=Path,default=Path("baseline"))
    args=ap.parse_args();root=args.results
    mc.verify_sources(args.baseline)
    w,inputs=mc.accepted(args.baseline)
    scenarios={n:[] for n in mc.NAMES}
    for r in read(root/"trials.csv.gz"):scenarios[r["scenario"]].append(r)
    base=scenarios[mc.BASE]
    state_stats=[];contrast=[];paired=[]
    for state in ("PASS","FAIL","UNRESOLVED"):
        rr=[r for r in base if r["decision"]==state]
        def arr(key):return np.asarray([float(r[key]) for r in rr])
        state_stats.append(dict(state=state,N=len(rr),mean_abs_dx_mm=np.mean(abs(arr("dx_mm"))),
            median_abs_dx_mm=np.median(abs(arr("dx_mm"))),min_abs_dx_mm=np.min(abs(arr("dx_mm"))),
            max_abs_dx_mm=np.max(abs(arr("dx_mm"))),mean_bore_d_mm=arr("bore_d_mm").mean(),
            mean_shank_ecc_mm=np.hypot(arr("shank_x_mm"),arr("shank_y_mm")).mean(),
            mean_abs_form_mm=np.mean(abs(arr("bore_form_mm"))),mean_tilt_mrad=np.hypot(arr("pitch_rad"),arr("roll_rad")).mean()*1000,
            contrast_gt_020=sum(abs(float(r["dx_mm"]))>.2 for r in rr)))
    accepted_contrast={r["scenario"]:r for r in read(args.baseline/"issued/Sensitivity_scenarios.csv")}
    for name,rs in scenarios.items():
        diff=np.asarray([float(r["dx_mm"]) for r in rs]);n=len(rs)
        cx=np.asarray([float(r["c_x_mm"]) for r in rs]);tx=np.asarray([float(r["t_x_mm"]) for r in rs])
        v=accepted_contrast[name]
        contrast.append(dict(scenario=name,N=n,empirical_SD_dx_mm=np.std(diff,ddof=1),analytical_SD_dx_mm=float(v["B3_X_diff_SD"]),
            empirical_rho=np.corrcoef(cx,tx)[0,1],analytical_rho=float(v["physical_B3_rho"]),exceed_020=int(sum(abs(diff)>.2)),
            empirical_tail=np.mean(abs(diff)>.2),analytical_tail=float(v["contrast_tail"]),
            fail_among_exceed=sum(r["decision"]=="FAIL" and abs(float(r["dx_mm"]))>.2 for r in rs)))
        if name!=mc.BASE:
            trans=Counter((a["decision"],b["decision"]) for a,b in zip(base,rs))
            d=np.array([int(b["decision"]=="FAIL")-int(a["decision"]=="FAIL") for a,b in zip(base,rs)])
            dp=np.array([int(b["decision"]=="PASS")-int(a["decision"]=="PASS") for a,b in zip(base,rs)])
            row=dict(scenario=name,N=n,changed=sum(a["decision"]!=b["decision"] for a,b in zip(base,rs)),
                gained_failure=trans["PASS","FAIL"]+trans["UNRESOLVED","FAIL"],
                lost_failure=trans["FAIL","PASS"]+trans["FAIL","UNRESOLVED"],
                delta_certified_failure=d.mean(),paired_SE_failure=d.std(ddof=1)/math.sqrt(n),
                delta_certified_pass=dp.mean(),paired_SE_pass=dp.std(ddof=1)/math.sqrt(n))
            for a in ("PASS","FAIL","UNRESOLVED"):
                for b in ("PASS","FAIL","UNRESOLVED"):
                    row[a+"_to_"+b]=trans[a,b]
            paired.append(row)
    blocks=[]
    for k in range(0,len(base),1000):
        rows=base[k:k+1000];count=Counter(r["decision"] for r in rows);n=len(rows)
        blocks.append(dict(first=k+1,last=k+n,N=n,P=count["PASS"],F=count["FAIL"],U=count["UNRESOLVED"],
                           lower=count["PASS"]/n,upper=1-count["FAIL"]/n))
    primary_witnesses=[p for p in read(root/"candidate_poses.csv.gz") if p["scenario"]==mc.BASE and p["witness"]=="1"]
    worst=min(primary_witnesses,key=lambda p:float(p["B3_hi"]))
    idx=int(worst["trial"]);theta=w.StatisticalModel(inputs).sample_pair(mc.SEED,mc.identity(idx))
    geom=inputs.geometry
    zero=geom.make_case("anchor",theta)
    witness=geom.make_case("witness",theta,float(worst["du_mm"]),float(worst["dv_mm"]),float(worst["yaw_rad"]))
    example=dict(trial=idx,seed=mc.SEED,theta_sha256=mc.vector_digest(inputs,theta),diagnostic="Smallest certified B3 upper margin among primary failures evaluated",
                 primary_record=base[idx-1],anchor=zero,witness=witness)
    for fname,values in (("b3_by_state.csv",state_stats),("contrast.csv",contrast),("paired_scenarios.csv",paired),("disjoint_blocks.csv",blocks)):
        mc.table(root/fname,values)
    (root/"case_example.json").write_text(json.dumps(example,indent=2,allow_nan=False)+"\n")
    print("B3 example",idx,zero["service"],zero["bolts"]["B3"]["hi"],witness["bolts"]["B3"]["hi"])
if __name__=="__main__":main()
