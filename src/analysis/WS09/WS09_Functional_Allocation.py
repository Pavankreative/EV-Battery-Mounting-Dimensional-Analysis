"""WS-09 immutable-population B3 functional allocation. All distances in mm."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from WS09_Budget import LEGACY_R, RESERVE, allocations, uniform

SEED = 20261203
EPS = 5e-10
KEYS = ("campaign","cradle_setup","cradle_serial","tray_setup","tray_serial","hardware_lot","hardware_set")
NOTICE = "STS-01: HYPOTHETICAL / SYNTHETIC / NOT MEASURED / NOT APPROVED FOR PRODUCTION."
TARGET = {p+"-B3-"+a for p in "CT" for a in "XY"}

def read(path):
    reader = gzip.open if path.suffix==".gz" else open
    with reader(path,"rt",newline="",encoding="utf-8") as handle:
        yield from csv.DictReader(handle)

def write(path, rows):
    rows=iter(rows); first=next(rows)
    with path.open("w",newline="",encoding="utf-8") as out:
        writer=csv.DictWriter(out,fieldnames=list(first))
        writer.writeheader();writer.writerow(first);writer.writerows(rows)

def activate(ws08):
    global ref, geo, bound
    sys.path.insert(0,str(Path(ws08).resolve()))
    import WS08_B3_Refinement as module
    from WS08_Interval_Bounds import all_pose_bound
    ref=module; bound=all_pose_bound
    ref.init_worker(Path(ws08).resolve()/"accepted");geo=ref.CTX["g"]

def location(t,p):
    return np.array([t[p+"-B3-"+a] for a in "XY"])

def scenario(t, opt):
    c=location(t,"C"); b=location(t,"T"); result=t.copy()
    if opt["option"]=="D":
        midpoint=(c+b)/2
        half=(c-b)*opt["matched_vector_max_mm"]/(4*LEGACY_R)
        c,b=midpoint+half,midpoint-half
    else:
        c=c*min(1.,opt["receiver_radius_mm"]/LEGACY_R)
        b=b*min(1.,opt["tray_radius_mm"]/LEGACY_R)
    for part,v in (("C",c),("T",b)):
        for a,x in zip("XY",v):result[part+"-B3-"+a]=float(x)
    return result

def qr(g, parts, p):
    return g.anchored(parts,*p)

def decompose(t, p):
    parts=geo.Parts(t);pose=qr(geo,parts,p);rt=np.array(pose.Rt);y=p[2]
    inv_yaw=np.array([[math.cos(y),math.sin(y)],[-math.sin(y),math.cos(y)]])
    c=location(t,"C");b=location(t,"T");D=c-b;mid=(c+b)/2
    pc=np.asarray(parts.slope("C","B3"));pt=np.asarray(parts.slope("T","B3"))
    v=rt@np.r_[pc,1.];s=v[:2]/v[2];sseat=rt[:2,2]/rt[2,2]
    f=rt[:2,:2]-np.outer(s,rt[2,:2]);eye=np.eye(2)
    h=pose.t[2]+np.dot(pose.R[2][:2],parts.xy("T","P1"))
    arm=np.array([310.,55.]);eta=np.array([t["H-B3-"+i] for i in "XY"])
    comp={"yaw":(inv_yaw-eye)@arm,"attitude_at_intercept":(f-inv_yaw)@arm,
          "pose_translation":-f@np.array(p[:2]),"local_contrast":D,
          "midpoint_transport":(f-eye)@mid,"contrast_transport":(f-eye)@D/2,
          "hardware":f@eta,"height_receiver_slope":f@(h*pc)}
    e0=sum(comp.values());H=parts.value("T-FLG-F")
    dep={"seat_depth":H*sseat,"receiver_depth":H*(s-sseat),"bore_depth":-H*pt}
    eH=e0+sum(dep.values())
    errors=[]
    out=dict(Cx=c[0],Tx=b[0],Cy=c[1],Ty=b[1],DX=D[0],DY=D[1],MX=mid[0],MY=mid[1],
        H_mm=H,bore_d_mm=parts.value("T-B3-D"),form_mm=t["T-B3-F"],etaX=eta[0],etaY=eta[1],
        receiver_sx=pc[0],receiver_sy=pc[1],bore_sx=pt[0],bore_sy=pt[1],
        setup_Cx=t["C-SET-X"],setup_Cy=t["C-SET-Y"],setup_Tx=t["T-SET-X"],setup_Ty=t["T-SET-Y"],
        pitch_Cx=t["C-PITCH-X"],pitch_Cy=t["C-PITCH-Y"],pitch_Tx=t["T-PITCH-X"],pitch_Ty=t["T-PITCH-Y"],
        heave_mm=pose.t[2],roll_rad=pose.angles[0],pitch_rad=pose.angles[1],h_P1_mm=h,
        du_mm=p[0],dv_mm=p[1],yaw_rad=y)
    for k,v in {**comp,**dep,"entry_shank":e0,"exit_shank":eH,
                "entry_receiver":e0-comp["hardware"],"exit_receiver":eH-comp["hardware"]}.items():
        out[k+"_x"]=v[0];out[k+"_y"]=v[1]
    for z,n in ((0,e0),(H,eH)):
        ext=geo.external(parts,pose,"B3",z)[0];apt=geo.aperture(parts,"B3",z)[0]
        errors.append(float(np.max(np.abs(n-(np.array(ext)-apt)))))
    if max(errors)>1e-10: raise ArithmeticError("Coordinate transformation")
    out["max_transform_error_mm"]=max(errors);return out

def midpoint(t, fraction=0.,axis="X"):
    k,l="C-B3-"+axis,"T-B3-"+axis
    m=(t[k]+t[l])/2; half=(t[k]-t[l])*fraction/2
    return {**t,k:m+half,l:m-half}

def evaluate(t, poses):
    parts=geo.Parts(t)
    cert=bound(t,ref.CTX["yaw"])["certificate_L_mm"]
    upp=[]
    for p in poses:
        z=geo.passage(parts,qr(geo,parts,p),"B3")
        upp.append((z["hi"],z["lo"],p,z["z"]))
    U,pose_lo,p,depth=min(upp)
    if cert>U+1e-9: raise ArithmeticError("Reversed bracket")
    state="PASS" if cert>=RESERVE else "FAIL" if U<RESERVE-EPS else "UNRESOLVED"
    return dict(L_mm=cert,U_mm=U,state=state,pose_lower_mm=pose_lo,du_mm=p[0],dv_mm=p[1],yaw_rad=p[2],limiting_z_mm=depth)

def worker(job):
    orig,detail,opts=job
    t=ref.original(orig);i=int(orig["trial"]);part=geo.Parts(t);identity={k:orig[k] for k in ("trial","seed",*KEYS,"theta_sha256")}
    p=tuple(detail["p"]);pool=list(dict.fromkeys([p,(0.,0.,0.),(-.078,0.,0.),(.078,0.,0.)]))
    poses=[]; pg={}
    for q in pool:
        pose=qr(geo,part,q)
        margins=[geo.passage(part,pose,j)["lo"] for j in ("P1","P2")]
        if min(margins)>EPS:poses.append(q);pg[q]=margins
    if p not in poses:raise ArithmeticError("Archived reference pose ceased to be reachable")
    base=decompose(t,p);base={**identity,"WS07_state":orig["decision"],"WS08_state":detail["state"],**base,
        "P1_lo_mm":pg[p][0],"P2_lo_mm":pg[p][1]}
    rec=[]; results={}
    for o in opts:
        v=scenario(t,o)
        z=evaluate(v,poses);q=tuple(z[k] for k in ("du_mm","dv_mm","yaw_rad"))
        c=location(v,"C");b=location(v,"T")
        within=bool(np.linalg.norm(location(t,"C"))<=o["receiver_radius_mm"] and np.linalg.norm(location(t,"T"))<=o["tray_radius_mm"] and
              (o["matched_vector_max_mm"] is None or np.linalg.norm(location(t,"C")-location(t,"T"))<=o["matched_vector_max_mm"]))
        r=dict(trial=i,option=o["option"],original_state=detail["state"],original_hash=orig["theta_sha256"],
            modified_hash=ref.CTX["mc"].vector_digest(ref.CTX["inputs"],v),as_built_inside_local_zone=int(within),
            Cx=c[0],Cy=c[1],Tx=b[0],Ty=b[1],DX=c[0]-b[0],DY=c[1]-b[1],MX=(c[0]+b[0])/2,
            **z,P1_lo_mm=pg[q][0],P2_lo_mm=pg[q][1],tested_poses=len(poses))
        rec.append(r);results[o["option"]]=z
    near=None
    if detail["state"]=="UNRESOLVED":
        near={**identity,"original_state":detail["state"],"original_L_mm":detail["L"],"original_U_mm":detail["U"],
              **{k:base[k] for k in ("DX","DY","MX","MY","entry_receiver_x","entry_receiver_y","exit_receiver_x","exit_receiver_y","bore_d_mm","form_mm","etaX","etaY","receiver_sx","receiver_sy","bore_sx","bore_sy","H_mm","du_mm","dv_mm","yaw_rad","P1_lo_mm","P2_lo_mm")}}
        for key,v in results.items():
            for s in ("L_mm","U_mm","state"):near[key+"_"+s]=v[s]
        for key,values in (("neutral_X",midpoint(t)),("neutral_Y",midpoint(t,axis="Y")),("nominal_bore",{**t,"T-B3-D":0.,"T-B3-F":0.}),("neutral_hardware",{**t,"H-B3-X":0.,"H-B3-Y":0.})):
            z=evaluate(values,poses)
            near[key+"_L_mm"]=z["L_mm"];near[key+"_U_mm"]=z["U_mm"]
        near["sufficient_abs_DX_reduction_mm"]=None
        if near["neutral_X_L_mm"]>=RESERVE:
            good,bad=0.,1.
            for _ in range(14):
                u=(good+bad)/2
                if bound(midpoint(t,u),ref.CTX["yaw"])["certificate_L_mm"]>=RESERVE:good=u
                else:bad=u
            near["sufficient_abs_DX_reduction_mm"]=(1-good)*abs(base["DX"])
        # Signed central secant of full-depth support at the same strictly reachable pose.
        eps=.0001
        margin=[]
        for sign in (-1,1):
            v={**t,"C-B3-X":t["C-B3-X"]+sign*eps/2,"T-B3-X":t["T-B3-X"]-sign*eps/2}
            if abs(v["C-B3-X"])>.135 or abs(v["T-B3-X"])>.135:break
            pa=geo.Parts(v);margin.append(geo.passage(pa,qr(geo,pa,p),"B3"))
        near["secant_lo_mm_per_mm"]=(margin[1]["lo"]-margin[0]["hi"])/(2*eps) if len(margin)==2 else None
        near["secant_hi_mm_per_mm"]=(margin[1]["hi"]-margin[0]["lo"])/(2*eps) if len(margin)==2 else None
        near["priority"]="Receiver and bore X in qualified functional frames; confirm reachable pose, then bore boundary"
    return base,rec,near

def jobs(ws,options):
    orig=[r for r in read(ws/"accepted/results/trials.csv.gz") if r["scenario"]=="STS-01"]
    tr={int(r["trial"]):r for r in read(ws/"results/classification_transitions.csv")}
    rf={int(r["trial"]):r for r in read(ws/"results/pair_bounds.csv")}
    best={}
    failures={int(r["trial"]) for r in orig if r["decision"]=="FAIL"}
    for r in read(ws/"accepted/results/candidate_poses.csv.gz"):
        i=int(r["trial"])
        if r["scenario"]=="STS-01" and i in failures and r["reach_proven"]=="1" and (i not in best or float(r["B3_hi"])<float(best[i]["B3_hi"])):
            best[i]=r
    assert len(best)==83 and len(orig)==10000 and len(rf)==2505
    for row in orig:
        i=int(row["trial"]);state=tr[i]["WS08_state"]
        if i in rf:
            r=rf[i];p=tuple(float(r["best_"+k]) for k in ("du_mm","dv_mm","yaw_rad"))
            L,U=float(r["L_mm"]),float(r["U_mm"])
        elif i in best:
            r=best[i];p=tuple(float(r[k]) for k in ("du_mm","dv_mm","yaw_rad"));L,U=float(row["B3_lower_mm"]),float(r["B3_hi"])
        else:p=(0.,0.,0.);L,U=float(row["B3_lower_mm"]),None
        yield row,dict(p=p,L=L,U=U,state=state),options

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ws08",type=Path,required=True);parser.add_argument("--skill",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True);parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--limit",type=int,default=10000,help="Smoke-test only below 10000")
    args=parser.parse_args();ws=args.ws08.resolve();out=args.out;out.mkdir(parents=True,exist_ok=True)
    activate(ws);sys.path.insert(0,str(args.skill.resolve()/"scripts"));import tolerance_solver as ts
    bud=uniform(geo);options=allocations(bud)
    skill=dict(nominal_screen=ts.fixed_fastener_clearance(9.,8.+2*RESERVE),
               signed_legacy_X=ts.worst_case_stack([ts.StackTerm("Receiver",-.135,.135,1),ts.StackTerm("Bore",-.135,.135,-1)]),
               projected_bore_slope=vars(ts.projected_zone_envelope(0,8.04,math.degrees(math.atan(math.sqrt(2)*.0003)))))
    (out/"uniform_budget.json").write_text(json.dumps(dict(budget=bud,options=options,skill_checks=skill),indent=2)+"\n")
    write(out/"robust_allocation_scenarios.csv",options)
    population=list(jobs(ws,options))[:args.limit]
    with ProcessPoolExecutor(max_workers=args.workers,initializer=activate,initargs=(ws,)) as ex:
        rows=list(ex.map(worker,population,chunksize=10))
    write(out/"B3_contributor_decomposition.csv",(r[0] for r in rows))
    scenarios=[j for r in rows for j in r[1]];write(out/"allocation_trials.csv",scenarios)
    near=[r[2] for r in rows if r[2]]
    if near:write(out/"unresolved_110_analysis.csv",near)
    stats=[]
    for opt in ["Original",*[o["option"] for o in options]]:
        a=[r[0] for r in rows] if opt=="Original" else [r for r in scenarios if r["option"]==opt]
        c,b,d=np.array([[r[k] for r in a] for k in ("Cx","Tx","DX")]);cov=np.cov(c,b)
        state="WS08_state" if opt=="Original" else "state"
        sc=[r[state] for r in a];sd=np.std(d,ddof=1)
        stats.append(dict(scenario=opt,n=len(a),PASS=sc.count("PASS"),FAIL=sc.count("FAIL"),UNRESOLVED=sc.count("UNRESOLVED"),
            mean_C_mm=np.mean(c),mean_T_mm=np.mean(b),mean_DX_mm=np.mean(d),sd_C_mm=np.std(c,ddof=1),sd_T_mm=np.std(b,ddof=1),
            cov_CT_mm2=cov[0,1],corr_CT=np.corrcoef(c,b)[0,1],sd_DX_mm=sd,sd_DX_from_cov_mm=np.sqrt(cov[0,0]+cov[1,1]-2*cov[0,1]),
            sd_zero_cov_screen_mm=np.sqrt(cov[0,0]+cov[1,1]),p95_abs_DX_mm=np.quantile(abs(d),.95),
            originally_inside_local_zone=sum(r["as_built_inside_local_zone"] for r in a) if opt!="Original" else None,
            minimum_L_mm=min(r["L_mm"] for r in a) if opt!="Original" else None,minimum_reachable_U_mm=min(r["U_mm"] for r in a) if opt!="Original" else None))
    write(out/"statistical_comparison.csv",stats)
    print(args.limit,"fixed identities;",len(scenarios),"scenario brackets;",len(near),"open predecessor vectors",flush=True)

if __name__=="__main__":main()
