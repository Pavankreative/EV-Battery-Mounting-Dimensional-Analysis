"""Independent checks of fixed trial lineage, numerical brackets, proofs and record joins."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
from zipfile import ZipFile
import WS08_B3_Refinement as ref
from WS08_Interval_Bounds import all_pose_bound
import numpy as np
from scipy.stats import binomtest

def assert_(v,msg):
    if not v:raise AssertionError(msg)
def close(a,b,e=3e-9):
    assert_(abs(float(a)-float(b))<=e,f"Numeric difference {a} {b}")
def rejected(fn):
    try:fn()
    except (ValueError,ArithmeticError,AssertionError,RuntimeError):return
    raise AssertionError("Deliberately invalid evidence accepted")
def independent_digest(ids,theta):
    return hashlib.sha256(b"".join(struct.pack("<d",theta[k]) for k in ids)).hexdigest()
def regtests(source,qa):
    qa.mkdir(parents=True,exist_ok=True)
    ref.init_worker(source);g=ref.CTX["g"];w=ref.CTX["w"];inputs=ref.CTX["inputs"];Y=g.certificates()["yaw"]
    nominal=w.screen_pair(inputs,{});assert_(nominal["decision"]=="PASS","Nominal")
    close(nominal["B3_all_pose_lower"],.26927821857285306)
    severe,_=g.boundary_search();a=severe["bolts"]["B3"];close(a["lo"],.095398664);close(a["hi"],.095400560)
    assert_(min(x["lo"] for x in severe["pins"].values())>0,"WS05 regression reach")
    example=json.loads((source/"results/case_example.json").read_text())
    theta=ref.CTX["model"].sample_pair(ref.SEED,ref.CTX["mc"].identity(2102))
    assert_(independent_digest(inputs.ids,theta)==example["theta_sha256"]=="bdb62682485fedc96d03a4912bf58c78304decf2fb4abe04f990dcb722d79d40","2102 digest")
    for key in ("anchor","witness"):
        old=example[key];q=g.make_case(key,theta,old["du"],old["dv"],old["gamma"])
        assert_(all(x["lo"]>0 for x in q["pins"].values()),"2102 guide proof")
        for field in ("lo","hi"):close(old["bolts"]["B3"][field],q["bolts"]["B3"][field])
        if key=="witness":close(old["du"],.09073247608827956);assert_(q["service"]=="FAIL","Lost 2102")
    pair={"C-B3-X":-.135,"T-B3-X":.135}
    assert_(w.screen_pair(inputs,pair,[(-.09,0.,0.)])["decision"]=="UNRESOLVED","False universal pass")
    assert_(not w.screen_pair(inputs,pair,[(.1+2e-10,0.,0.)])["witnesses"][0]["reach_proven"],"Near-boundary exterior promoted")
    tg=w.screen_pair(inputs,pair,[(.1,0.,0.)])["witnesses"][0]
    assert_(not tg["reach_proven"] and tg["pins"]["P1"]["lo"]<=0<=tg["pins"]["P1"]["hi"],"Tangency")
    r={"P1_lo":tg["pins"]["P1"]["lo"],"P1_hi":tg["pins"]["P1"]["hi"],"P2_lo":tg["pins"]["P2"]["lo"],"P2_hi":tg["pins"]["P2"]["hi"],"B3_hi":.14}
    ref.relation(r);assert_(r["tangency"] and not r["failure"],"Tangency promoted")
    rows,_=ref.ledger(source)
    near=sorted((v for v in rows if v["decision"]=="UNRESOLVED"),key=lambda v:float(v["best_B3_hi_mm"]))[:6]
    cases=[("nominal",{}),("2102",theta)]+[(v["trial"],ref.original(v)) for v in near]
    results=[]
    for ident,th in cases:
        p=g.Parts(th)
        for f in (-.45,0,.45):
            yaw=f*Y;dv=-150*yaw;iv=g.translation_slice(p,dv,yaw,192)["inner"]
            assert_(iv is not None,"Dense-test slice unexpectedly empty")
            ms=[g.passage(p,g.anchored(p,float(u),dv,yaw),"B3") for u in np.linspace(*iv,65)]
            low_end=min(ms[0]["lo"],ms[-1]["lo"])
            gaps=[m["hi"]-((1-j/64)*ms[0]["lo"]+(j/64)*ms[-1]["lo"]) for j,m in enumerate(ms[1:-1],1)]
            assert_(min(gaps)>-3e-10 and min(m["hi"] for m in ms[1:-1])>=low_end-3e-10,"Interior below proven concave chord")
            results.append(dict(case=ident,yaw_fraction=f,dv_mm=dv,du_low=iv[0],du_high=iv[1],samples=65,
                endpoint_lower=low_end,minimum_interior_upper=min(m["hi"] for m in ms[1:-1]),minimum_Jensen_slack=min(gaps)))
    with (qa/"concavity_checks.csv").open("w",newline="") as stream:
        wr=csv.DictWriter(stream,list(results[0]));wr.writeheader();wr.writerows(results)
    return dict(nominal_L=nominal["B3_all_pose_lower"],WS05_B3=[a["lo"],a["hi"]],trial2102=[example[k]["bolts"]["B3"]["hi"] for k in ("anchor","witness")],
                false_pass_rejected=True,tangency_rejected=True,slices=len(results),interior_checks=63*len(results))
if __name__=="__main__" and "--regressions-only" in sys.argv:
    a=argparse.ArgumentParser();a.add_argument("--regressions-only",action="store_true");a.add_argument("--source",type=Path,required=True);a.add_argument("--qa",type=Path,required=True);args=a.parse_args()
    data=regtests(args.source.resolve(),args.qa);ref.savejson(args.qa/"regressions.json",data);print(data,flush=True)

def check_id(row,source):
    fields=("trial","seed",*ref.CTX["mc"].ID_FIELDS,"theta_sha256")
    assert_(all(str(row[k])==str(source[k]) for k in fields),"Trial identity or vector digest altered")
def check_state(p,best_upper,min_lower,has_witness):
    L0,U0,L,U=[float(p[k]) for k in ("L0_mm","U0_mm","L_mm","U_mm")]
    assert_(all(math.isfinite(x) for x in (L0,U0,L,U)) and L0<=L<=U<=U0,"Invalid clearance bracket")
    close(L,max(min_lower,L0),2e-12);close(U,min(best_upper,U0),2e-12)
    state="FAIL" if has_witness else "PASS" if L>=.20 else "UNRESOLVED"
    assert_(p["WS08_state"]==state and not (has_witness and L>=.2),"Unsupported classification")
def audit_centres(th):
    """Independent occupied-section centre calculation using global line/plane intersections."""
    from WS08_Interval_Bounds import contact
    geo=ref.CTX["g"];part=geo.Parts(th);Y=geo.certificates()["yaw"]
    w,al,be=part.flat_contact()
    R0=np.asarray(geo.rotation(al,be,0.))
    n0=contact(th)
    for iv,right in zip(n0,(*R0[2],w)):
        assert_(float(iv.lo)-1e-12<=right<=float(iv.hi)+1e-12,"Contact interval vs source")
    t1=np.array(part.xy("T","P1"));c1=np.array(part.xy("C","P1"))
    height=w+R0[2,:2]@t1
    for frac,du,dv in ((-.81,-.08,.04),(0.,.09,-.01),(.64,.03,.05)):
        g=Y*frac
        q=geo.anchored(part,du,dv,g);rot=np.array([[math.cos(g),math.sin(g)],[-math.sin(g),math.cos(g)]])
        v=rot@np.array([du,dv])
        for j in ("P1","P2","B3"):
            sl=np.array(part.slope("C",j));origin=np.array(part.xy("C",j))
            if j=="B3":origin+=np.array([th.get("H-B3-X",0.),th.get("H-B3-Y",0.)])
            a=rot@(origin-c1+height*sl);dloc=R0.T@np.r_[rot@sl,1.]
            s=dloc[:2]/dloc[2];M=R0.T[:2,:2]-np.outer(s,R0.T[2,:2])
            tr=np.array(part.xy("T",j))-t1
            for z in (0.,part.value("T-FLG-F") if j=="B3" else 6.):
                e=M@(a-v)+z*(s-np.array(part.slope("T",j)))-tr
                c,_=geo.external(part,q,j,z,False);ac,*_=geo.aperture(part,j,z)
                assert_(max(abs(e-(np.array(c)-np.array(ac))))<3e-10,"Centre transform disagreement")
def independent_disk_sections(th):
    """Different numerical audit at 257 yaw stations; the issued interval proof covers between stations."""
    g=ref.CTX["g"];p=g.Parts(th);w,a,b=p.flat_contact()
    R=np.array(g.rotation(a,b,0.));n=R[2,:];tilt=math.hypot(n[0],n[1])
    ca=math.cos(a);cb=math.cos(b);sa=math.sin(a);sb=math.sin(b)
    c1=np.array(p.xy("C","P1"));t1=np.array(p.xy("T","P1"));height=w+n[:2]@t1
    az=np.linspace(-ref.CTX["yaw"],ref.CTX["yaw"],257)
    c=np.cos(az);s=np.sin(az)
    def geom(j):
        pC=np.array(p.slope("C",j)); origin=np.array(p.xy("C",j))
        if j=="B3":origin+=np.array([p.d("H-B3-X"),p.d("H-B3-Y")])
        A=origin-c1+height*pC;delta=np.array(p.xy("T",j))-t1
        x=c*A[0]+s*A[1]-delta[0];y=-s*A[0]+c*A[1]-delta[1]
        px=c*pC[0]+s*pC[1];py=-s*pC[0]+c*pC[1]
        dp=np.stack((px,py,np.ones_like(az)),axis=1)@R
        dirs=dp[:,:2]/dp[:,2,None]-np.asarray(p.slope("T",j))
        S=(np.linalg.norm(pC)+tilt)/(n[2]-tilt*np.linalg.norm(pC))
        error=(abs(1-cb)+abs(1-ca)+abs(sb*sa)+S*tilt)*(np.linalg.norm(A)+.85)
        return x,y,dirs,error,S
    x1,y1,_,e1,_=geom("P1");_,y2,_,e2,_=geom("P2");xx,yy,d,e3,S=geom("B3")
    _,shape,_=g.aperture(p,"P1",0.)
    r=g.eigen_radii(shape)[1]-p.value("C-P1-D")/2+abs(p.d("C-P1-F"))+e1
    _,shape,arm=g.aperture(p,"P2",0.)
    r2=math.sqrt(shape[2])+abs(arm[1])-p.value("C-P2-D")/2+abs(p.d("C-P2-F"))+e2
    lo=np.maximum(-r,y2-y1-r2);hi=np.minimum(r,y2-y1+r2);valid=lo<=hi
    worst=0.
    for z in (0.,p.value("T-FLG-F")):
        wx=xx-x1+z*d[:,0];wy=yy-y1+z*d[:,1];size=np.hypot(wx,wy)
        ystar=-r*wy/np.maximum(size,1e-30);ystar=np.maximum(lo,np.minimum(hi,ystar))
        absx=np.sqrt(np.maximum(0.,r*r-ystar*ystar))
        dist=np.hypot(np.abs(wx)+absx,wy-ystar)+e3
        worst=max(worst,float(np.max(dist[valid])))
    return (p.value("T-B3-D")/2-abs(p.d("T-B3-F"))-worst)/math.sqrt(1+S*S)-4

def audit_pair(job):
    source,p,poses,cf,vector=job;g=ref.CTX["g"];inputs=ref.CTX["inputs"]
    th=ref.original(source);part=g.Parts(th);i=int(source["trial"]);ids=inputs.ids
    assert_(independent_digest(ids,th)==p["theta_sha256"],"Pair vector digest")
    check_id(p,source)
    # Audit the complete numerical proof receipt and physical transformation.
    bound=all_pose_bound(th,ref.CTX["yaw"])
    for k,v in bound.items():close(p[k],v,3e-12)
    audit_centres(th)
    assert_(independent_disk_sections(th)+1e-8>=bound["certificate_L_mm"],"Independent disk/strip station audit contradicts the issued bound")
    assert_(len(poses)==int(p["candidates"]) and [int(q["id"]) for q in poses]==list(range(len(poses))),"Candidate numbering")
    has_failure=[];highs=[];min_cert_gap=1e10;phases=defaultdict(list)
    for q in poses:
        assert_(int(q["trial"])==i and q["theta_sha256"]==p["theta_sha256"],"Pose owner")
        du,dv,gamma=[float(q[a]) for a in ("du_mm","dv_mm","yaw_rad")]
        assert_(abs(du)<=.6 and abs(dv)<=.6 and abs(gamma)<=ref.CTX["yaw"]+1e-15,"Pose domain")
        pose=g.anchored(part,du,dv,gamma)
        for k,v in zip(("global_u","global_v"),pose.t):close(q[k],v)
        vals={j:g.passage(part,pose,j) for j in ("P1","P2","B3")}
        for j,m in vals.items():
            for key in ("lo","hi"):close(q[j+"_"+key],m[key],5e-11)
            assert_(m["lo"]<=m["hi"],"Inverted angular enclosure")
        proven=min(vals[j]["lo"] for j in ("P1","P2"))>5e-10
        tang=any(vals[j]["lo"]<=5e-10 and vals[j]["hi"]>=-5e-10 for j in ("P1","P2"))
        fail=proven and vals["B3"]["hi"]<.2-5e-10
        assert_(tuple(int(q[k]) for k in ("reach_proven","tangency","failure"))==(proven,tang,fail),"Misstated witness")
        if proven:highs.append((vals["B3"]["hi"],int(q["id"])));min_cert_gap=min(min_cert_gap,vals["B3"]["hi"]-bound["certificate_L_mm"])
        if fail:has_failure.append(int(q["id"]))
        if q["side"] in ("low","high"):
            lo=float(q["inner_low"]);hi=float(q["inner_high"]);inset=min(2e-6,(hi-lo)/4)
            close(du,lo+inset if q["side"]=="low" else hi-inset,3e-12)
            phases[q["phase"],int(q["slice_no"])].append(q["side"])
    assert_(all(s==["low","high"] for s in phases.values()),"Inner interval endpoint lost")
    assert_(min_cert_gap>=-1e-10,"Proof contradicts reachable evidence")
    u,best=min(highs);assert_(best==int(p["best_pose_id"]),"Best index mismatch")
    close(float(source["B3_lower_mm"]),p["L0_mm"],1e-12);close(float(source["best_B3_hi_mm"]),p["U0_mm"],1e-12)
    for k in ("du_mm","dv_mm","yaw_rad","P1_lo","P1_hi","P2_lo","P2_hi","B3_lo","B3_hi","reach_proven","tangency","failure","directions"):
        close(p["best_"+k],poses[best][k],1e-11)
    check_state(p,u,bound["certificate_L_mm"],bool(has_failure))
    if has_failure:
        assert_(int(p["first_failure_id"])==has_failure[0] and vector is not None,"Missing failure evidence")
        assert_(all(float(vector[k])==th[k] for k in ids) and vector["theta_sha256"]==p["theta_sha256"],"Stored failure vector")
        for idx in set((has_failure[0],best)):
            q=poses[idx];case=g.make_case("independent replay",th,*[float(q[k]) for k in ("du_mm","dv_mm","yaw_rad")])
            assert_(case["service"]=="FAIL" and all(s["lo"]>0 for s in case["pins"].values()),"Complete witness replay")
    else:assert_(p["first_failure_id"]=="" and vector is None,"Spurious failure vector")
    assert_(len(cf)==9 and set(c["case"] for c in cf)==set(ref.TARGETS),"Counterfactual coverage")
    targets_ind={"A_X_MIDPOINT":("C-B3-X","T-B3-X"),"B_BORE_SIZE_FORM":("T-B3-D","T-B3-F"),
        "C_SHANK_ECCENTRICITY":("H-B3-X","H-B3-Y"),"D_RECEIVER_SX":("C-B3-SX",),"D_RECEIVER_SY":("C-B3-SY",),
        "D_BORE_SX":("T-B3-SX",),"D_BORE_SY":("T-B3-SY",),"D_FLANGE":("T-FLG-F",),
        "E_SEAT_HEIGHT":tuple(f"{pt}-S{seat}-Z" for pt in ("C","T") for seat in (1,2,3))}
    for c in cf:
        name=c["case"];target=targets_ind[name];v=th.copy()
        assert_(tuple(c["changed_keys"].split("|"))==target,"Wrong diagnostic factor")
        for k in target:v[k]=.5*(th["C-B3-X"]+th["T-B3-X"]) if name=="A_X_MIDPOINT" else 0.
        assert_(c["theta_sha256"]==p["theta_sha256"] and independent_digest(ids,v)==c["cf_digest"],"Counterfactual changed other primitives")
        panel=[int(a) for a in c["panel_ids"].split("|")]
        assert_(len(panel)==len(set(panel))==int(c["panel_n"]) and best in panel,"Matched panel")
        tested=[];mod=g.Parts(v)
        for k in panel:
            r=poses[k];pose=g.anchored(mod,*[float(r[z]) for z in ("du_mm","dv_mm","yaw_rad")])
            if name=="E_SEAT_HEIGHT":
                pins=[g.passage(mod,pose,j)["lo"] for j in ("P1","P2")]
            else:pins=[float(r[j+"_lo"]) for j in ("P1","P2")]
            if min(pins)>5e-10:
                bolt=g.passage(mod,pose,"B3");tested.append((bolt["hi"],k,bolt["lo"],*pins))
        assert_(len(tested)==int(c["reachable_n"]),"Diagnostic reachable count")
        hi,k,lo,p1,p2=min(tested);assert_(k==int(c["winning_pose_id"]),"Counterfactual winner mismatch")
        for f,val in (("cf_panel_U_mm",hi),("cf_B3_lo_mm",lo),("cf_P1_lo_mm",p1),("cf_P2_lo_mm",p2),("original_panel_U_mm",u),("delta_U_mm",hi-u)):close(c[f],val,5e-11)
    return len(poses),len(cf),int(bool(has_failure)),min_cert_gap
def bytrial(path):
    for i,group in __import__("itertools").groupby(ref.readrows(path),lambda r:int(r["trial"])):
        yield i,list(group)
def compare_summaries(actual,expect):
    for k,v in expect.items():close(actual[k],v,2e-11)
def validate_baseline(rows):
    mc,w,inputs=ref.CTX["mc"],ref.CTX["w"],ref.CTX["inputs"]
    model=ref.CTX["model"];seen=set();cert=inputs.geometry.certificates()
    assert_(all(cert["F2_lower"][j]>=.2 for j in ("B1","B2")) and max(cert["F3_half"].values())<=1
            and max(cert["F4_half"].values())<=.5,"Inherited service bounds")
    for row in rows:
        ident=tuple(row[k] for k in mc.ID_FIELDS);idx=int(row["trial"]);assert_(ident==mc.identity(idx) and ident not in seen,"Identity reuse")
        seen.add(ident);th=model.sample_pair(ref.SEED,ident);assert_(independent_digest(inputs.ids,th)==row["theta_sha256"],"Source vector")
        if row["decision"]=="PASS":
            tested=w.screen_pair(inputs,th);assert_(tested["decision"]=="PASS" and tested["nonempty"],"Retained pass lost")
def restart(source,rows,best):
    from tempfile import TemporaryDirectory
    all_ids=[int(r["trial"]) for r in rows if r["decision"]=="UNRESOLVED"]
    ids=[all_ids[0],all_ids[len(all_ids)//2],all_ids[-1]]
    with TemporaryDirectory() as tmp:
        states=[]
        for j,cuts in enumerate(([ids],[ids[:1],ids])):
            fol=Path(tmp)/str(j)
            for subset in cuts:
                conn=ref.db(fol)
                try:ref.run_stage(conn,"replay",subset,rows,best,source,1 if j==0 else 2)
                finally:conn.close()
            c=ref.db(fol)
            try:
                before=list(ref.stream(c));ref.run_stage(c,"repeat",ids,rows,best,source,1)
                assert_(list(ref.stream(c))==before,"Repeat changed checkpoint");states.append(before)
            finally:c.close()
        assert_(states[0]==states[1],"Resume altered complete records")
def basic_summary(trans):
    n=len(trans);c=Counter(r["WS08_state"] for r in trans);P,F,U=(c[k] for k in ("PASS","FAIL","UNRESOLVED"))
    assert_(P+F+U==n==10000,"Wrong population denominator")
    l=binomtest(P,n).proportion_ci();h=binomtest(P+U,n).proportion_ci()
    return dict(N=n,P=P,F=F,U=U,pass_lower=P/n,pass_upper=(P+U)/n,unresolved_fraction=U/n,
        lower_ci_low=l.low,lower_ci_high=l.high,upper_ci_low=h.low,upper_ci_high=h.high,
        envelope_low=l.low,envelope_high=h.high)

def audit_interval_arithmetic():
    from fractions import Fraction
    from WS08_Interval_Bounds import Interval
    bounds=[(-.60,.60),(-.001,-.0004),(.0001,.0008),(-150.135,-149.8),(310.001,310.003),(.015,.031)]
    for aa,bb in ((a,b) for a in bounds for b in bounds):
        a,b=Interval(*aa),Interval(*bb)
        for op,fn in ((lambda x,y:x+y,lambda:a+b),(lambda x,y:x-y,lambda:a-b),(lambda x,y:x*y,lambda:a*b),
                      (lambda x,y:x/y,lambda:a/b)):
            try:got=fn()
            except ArithmeticError:continue
            combinations=[op(Fraction.from_float(x),Fraction.from_float(y)) for x in aa for y in bb]
            assert_(Fraction.from_float(float(got.lo))<=min(combinations)<=max(combinations)<=Fraction.from_float(float(got.hi)),"Outward arithmetic failure")
    for z in (.000001,.001,1.,8.,300.):
        q=Interval(z).sqrt();v=Fraction.from_float(z)
        assert_(Fraction.from_float(float(q.lo))**2<=v<=Fraction.from_float(float(q.hi))**2,"Inward sqrt")
def verify_archive_manifest(zpath):
    assert_(hashlib.sha256(zpath.read_bytes()).hexdigest()==ref.ARCHIVE_HASH,"Archive SHA")
    with ZipFile(zpath) as z:
        keys={n:h for h,n in [t.split("  ",1) for t in z.read("SHA256SUMS.txt").decode().splitlines()]}
        assert_(set(keys)==set(z.namelist())-{"SHA256SUMS.txt"} and len(keys)==25,"Manifest coverage")
        assert_(all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in keys.items()),"Archive contents")
def verify_numerical(source,gate,root,archive,qa,workers,refresh):
    from concurrent.futures import ProcessPoolExecutor
    notes=[]
    def ok(key,msg):
        notes.append(dict(id=key,status="PASS",check=msg));print("PASS",key,msg,flush=True)
    verify_archive_manifest(archive);ref.manifest(archive,source)
    ok("V01","The controlling WS-07 digest and all 25 manifest contents match.")
    if refresh or not (gate/"ws07_replay_verification.json").exists():ref.preflight(source,gate,workers)
    ref.check_gate(gate)
    ok("V02","All 19 accepted WS-07 groups passed, including the full 110,000-evaluation clean replay.")
    qa.mkdir(parents=True,exist_ok=True)
    regression=regtests(source,qa);ref.savejson(qa/"regressions.json",regression)
    ok("V03","Nominal and 0.09540 mm regressions, trial 2102, a passing singleton and an unproven tangency were reproduced.")
    ok("V04","The normalized true-margin concavity check covered 24 slices and 1,512 strictly interior comparisons.")
    src,prev=ref.ledger(source);validate_baseline(src)
    ok("V05","All 10,000 original seven-key identities and 123-component vector digests regenerated from the original seed.")
    ok("V06","The 7,412 original universal passes were rechecked; F1, rear-bolt, gap and flush scope is preserved.")
    old_fail={int(r["trial"]):r for r in ref.readrows(source/"results/failure_vectors.csv.gz") if r["scenario"]=="STS-01"}
    original_poses=[p for p in ref.readrows(source/"results/candidate_poses.csv.gz") if p["scenario"]=="STS-01" and p["witness"]=="1"]
    assert_(len(old_fail)==len(original_poses)==83,"Retained failure count")
    g=ref.CTX["g"];inputs=ref.CTX["inputs"]
    for old in original_poses:
        i=int(old['trial']);v=old_fail[i];theta={k:float(v[k]) for k in inputs.ids};assert_(independent_digest(inputs.ids,theta)==src[i-1]["theta_sha256"],"Inherited failure digest")
        q=g.make_case("inherited",theta,*[float(old[k]) for k in ("du_mm","dv_mm","yaw_rad")]);assert_(q["service"]=="FAIL" and all(m["lo"]>=0 for m in q["pins"].values()) and q["bolts"]["B3"]["hi"]<.2-5e-10,"Inherited failure lost")
    ok("V07","Each of the 83 original failures retained its exact vector and a reachable B3 witness.")
    pairs=list(ref.readrows(root/"pair_bounds.csv"));trans=list(ref.readrows(root/"classification_transitions.csv"))
    pmap={int(p["trial"]):p for p in pairs}
    assert_(len(trans)==10000 and len(pairs)==len(pmap)==2505 and set(pmap)==set(prev),"Refined population differs")
    for i,(r,t) in enumerate(zip(src,trans),1):
        check_id(t,r);assert_(t["WS07_state"]==r["decision"] and t["WS07_reason"]==r["reason"],"Prior state/reason altered")
        assert_(t["WS08_state"]==(pmap[i]["WS08_state"] if i in pmap else r["decision"]) and t["reason"],"Missing transition")
    ok("V08","Exactly 2,505 original unresolved pairs have one refined record; all 10,000 original decisions are linked.")
    audit_interval_arithmetic()
    ok("V09","Directed primitive bounds enclosed exact rational corner values; square roots enclosed exact rational squares.")
    vector={int(r["trial"]):r for r in ref.readrows(root/"new_failure_vectors.csv.gz")}
    cf={i:v for i,v in bytrial(root/"counterfactuals.csv")}
    assert_(set(cf)==set(pmap) and set(vector)=={i for i,p in pmap.items() if p["WS08_state"]=="FAIL"},"New vector or diagnostic population mismatch")
    cov={i:v for i,v in bytrial(root/"search_coverage.csv")}
    assert_(set(cov)==set(pmap),"Coverage keys")
    for i,records in cov.items():
        assert_(len(records)==3 and [x['phase'] for x in records]==['coarse','local192','local384'] and int(records[0]['attempted'])==125,"A grid stage skipped")
        for x in records:
            assert_(x["theta_sha256"]==pmap[i]["theta_sha256"] and int(x['inner'])+int(x['outer_only'])+int(x['outer_empty'])==int(x['attempted']) and int(x['endpoints'])==2*int(x['inner']),"Coverage counts")
        assert_(sum(int(x['attempted']) for x in records)==int(pmap[i]['slices']) and sum(int(x['endpoints']) for x in records)+2==int(pmap[i]['candidates']),"Pair coverage totals")
    ok("V10","Each pair received the complete 125-slice coarse grid and both local resolutions; both ends of every inner interval were retained.")
    # Bounded submission prevents the large raw pose ledger from being materialized in RAM.
    totals=[0,0,0];gap=math.inf;seen=set()
    from collections import deque
    def updates(future):
        nonlocal gap
        a,b,c,d=future.result();totals[0]+=a;totals[1]+=b;totals[2]+=c;gap=min(gap,d)
    with ProcessPoolExecutor(max_workers=workers,initializer=ref.init_worker,initargs=(str(source),)) as pool:
        pending=deque()
        for i,poses in bytrial(root/"refined_candidate_poses.csv.gz"):
            assert_(i not in seen and i in pmap,"Duplicate pose group");seen.add(i)
            pending.append(pool.submit(audit_pair,(src[i-1],pmap[i],poses,cf[i],vector.get(i))))
            if len(pending)>=max(2,2*workers):updates(pending.popleft())
        for f in pending:updates(f)
    assert_(seen==set(pmap),"Missing candidate groups")
    ok("V11",f"All {totals[0]:,} candidate records were associated with their exact physical vectors and replayed using WS-05 guide and bolt passage.")
    ok("V12","Every reachable flag and tangency classification matched both original guide enclosures and the strict witness guard.")
    ok("V13",f"All {totals[2]} new failures replayed using the physical 123-component vectors, limiting poses and complete service reading.")
    ok("V14","Every issued lower bound reproduced with continuous-yaw coverage. Independent centre transforms, contact attitudes and 257 disk-section yaw checks per pair supported the enclosures.")
    ok("V15","Every updated upper is the best proven-reachable candidate upper or the inherited upper. No upper increased and no lower decreased.")
    ok("V16",f"All brackets are ordered and every state follows its proof. Minimum reachable candidate upper minus certificate lower was {gap:.9g} mm.")
    ok("V17",f"All {totals[1]:,} matched diagnostics preserved non-target primitives. Winner, upper margin and guide proof were independently recalculated.")
    # Explicit negative tests for baseline keys, digests, bracket orientation, witnesses and changed summaries.
    a=next(iter(pmap.values()));src0=src[int(a["trial"])-1]
    rejected(lambda:check_id(dict(a,cradle_serial="CR00000000"),src0))
    rejected(lambda:check_id(dict(a,theta_sha256="0"*64),src0))
    rejected(lambda:check_state(dict(a,L_mm=2.),float(a["U_mm"]),float(a["certificate_L_mm"]),False))
    ucase=next(p for p in pairs if p["WS08_state"]!="FAIL")
    rejected(lambda:check_state(dict(ucase,WS08_state="FAIL"),float(ucase["U_mm"]),float(ucase["certificate_L_mm"]),False))
    fcase=next(p for p in pairs if p["WS08_state"]=="FAIL")
    rejected(lambda:check_state(dict(fcase,WS08_state="PASS"),float(fcase["U_mm"]),float(fcase["certificate_L_mm"]),True))
    ok("V18","Altered trial keys, digests, inverted brackets and fictitious witness or universal classifications were rejected.")
    final=basic_summary(trans);summ=list(ref.readrows(root/"summary.csv"));assert_(summ[-1]["stage"]=="WS08","Wrong summary stage")
    compare_summaries(summ[-1],final);rejected(lambda:compare_summaries(dict(summ[-1],P=99999),final))
    ok("V19","Both exact binomial intervals, the classification bounds, 10,000-pair denominator and all state counts reconcile.")
    restart(source,src,prev)
    ok("V20","Three dispersed computations across two checkpoint sessions reproduced their full records and repeated completion added no rows.")
    return notes

def views(root,qa):
    ps={int(p["trial"]):p for p in ref.readrows(root/"pair_bounds.csv")}
    comparisons=dict(bytrial(root/"pose_comparisons.csv"))
    assert_(set(comparisons)==set(ps),"Missing limiting-pose comparisons")
    for i,rows in comparisons.items():
        p=ps[i];expected={"P1-centred":0,"WS07 upper":1,"WS08 upper":int(p["best_pose_id"])}
        if p["first_failure_id"]:expected["first limiting"]=int(p["first_failure_id"])
        assert_({v["role"]:int(v["id"]) for v in rows}==expected,"Wrong limiting comparison")
        for q in rows:
            assert_(q["theta_sha256"]==p["theta_sha256"] and int(q["reach_proven"]),"Invalid limiting comparison")
            if q["role"]=="WS08 upper":close(q["B3_hi"],p["U_mm"])
    sc=list(ref.readrows(root/"stages.csv"));rt=list(ref.readrows(root/"runtime.csv"))
    assert_([int(x["cumulative"]) for x in sc]==[25,100,2505] and sum(int(x["added"]) for x in rt)==2505,"Stages or runtime")
    assert_(all(int(x["solver_error"])==0 for x in ps.values()),"Solver exception in issued ledger")
    audit=[dict(id="V21",status="PASS",check="Source-stage denominators, limiting-pose comparisons and numerical-accounting records reconcile.")]
    print("PASS V21",audit[0]["check"],flush=True);return audit

def workbook_check(path,root_dir):
    from lxml import etree as E
    from posixpath import normpath,join
    ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main";X="{"+ns+"}"
    with ZipFile(path) as z:
        assert_(z.testzip() is None,"Damaged workbook")
        wb=E.fromstring(z.read("xl/workbook.xml"));rels=E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets={x.get("Id"):x.get("Target") for x in rels};parts={}
        for s in wb.find(X+"sheets"):
            target=targets[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
            parts[s.get("name")]=target.lstrip("/") if target.startswith("/") else normpath(join("xl",target))
        required={"Executive summary","Classifications","Original unresolved","Initial brackets","Refined brackets","Search coverage","Candidate poses","Transitions",
            "New failure witnesses","Counterfactuals","Sensitivity","Numerical diagnostics","Source and preflight","Verification","Open evidence","Tracker","Pose comparisons","Concavity tests"}
        assert_(required<=set(parts),"Missing requested workbook tabs")
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            for si in E.fromstring(z.read("xl/sharedStrings.xml")):
                strings.append("".join(si.itertext()))
        def cells(sheet):
            with z.open(parts[sheet]) as f:
                for _,row in E.iterparse(f,events=("end",),tag=X+"row"):
                    idx=int(row.get("r"));vals={}
                    if idx>=8:
                        for c in row.findall(X+"c"):
                            typ=c.get("t");assert_(typ!="e","Excel error")
                            val=c.findtext(X+"v","")
                            if typ=="s":val=strings[int(val)]
                            if typ=="inlineStr":val="".join(c.find(X+"is").itertext())
                            vals["".join(k for k in c.get("r") if k.isalpha())]=val
                    row.clear()
                    while row.getprevious() is not None:del row.getparent()[0]
                    if vals:yield vals
        def twin(sheet, filename, fields, text_fields=(), filters=None):
            import itertools
            records = ref.readrows(root_dir / filename)
            if filters:
                records = (v for v in records if filters(v))
            count = 0
            for saved, source_row in itertools.zip_longest(cells(sheet), records):
                assert_(saved is not None and source_row is not None, "Workbook length " + sheet)
                for column, field in enumerate(fields.split(), start=ord("B")):
                    value = saved.get(chr(column), "")
                    expected_value = source_row[field]
                    if field in text_fields or expected_value == "":
                        assert_(value == expected_value, "Workbook data " + sheet + "/" + field)
                    else:
                        close(value, expected_value, 2e-11)
                count += 1
            return count

        twin("Transitions", "classification_transitions.csv",
             "trial WS07_state WS08_state reason theta_sha256", ("WS07_state", "WS08_state", "reason", "theta_sha256"))
        id_fields = ("campaign", "cradle_setup", "cradle_serial", "tray_setup", "tray_serial", "hardware_lot", "hardware_set", "theta_sha256")
        twin("Original unresolved", "pair_bounds.csv", "trial " + " ".join(id_fields) + " seed", id_fields)
        twin("Initial brackets", "pair_bounds.csv", "trial L0_mm U0_mm anchor_B3_hi theta_sha256", ("theta_sha256",))
        twin("Refined brackets", "pair_bounds.csv",
             "trial WS08_state L0_mm U0_mm L_mm U_mm width_mm L_gain_mm U_gain_mm best_pose_id certificate_L_mm yaw_bins lateral_slabs", ("WS08_state",))
        nc = twin("Candidate poses", "refined_candidate_poses.csv.gz",
                  "trial id phase side slice_no directions du_mm dv_mm yaw_rad P1_lo P1_hi P2_lo P2_hi B3_lo B3_hi reach_proven tangency failure global_u global_v theta_sha256 inner_low inner_high",
                  ("phase", "side", "theta_sha256"))
        twin("Search coverage", "search_coverage.csv", "trial phase attempted inner outer_only outer_empty endpoints reachable region_seeds", ("phase", "region_seeds"))
        twin("Pose comparisons", "pose_comparisons.csv", "trial role id du_mm dv_mm yaw_rad P1_lo P2_lo B3_lo B3_hi", ("role",))
        twin("Counterfactuals", "counterfactuals.csv",
             "trial case original_panel_U_mm cf_panel_U_mm delta_U_mm cf_B3_lo_mm winning_pose_id reachable_n panel_n cf_P1_lo_mm cf_P2_lo_mm cf_digest changed_keys",
             ("case", "cf_digest", "changed_keys"))
        twin("Sensitivity", "sensitivity.csv",
             "case group N mean_delta_mm median_delta_mm mean_abs_delta_mm p05_delta_mm p95_delta_mm min_delta_mm max_delta_mm panel_U_above_reserve", ("case", "group"))
        twin("New failure witnesses", "pair_bounds.csv",
             "trial best_pose_id best_du_mm best_dv_mm best_yaw_rad best_P1_lo best_P2_lo best_B3_lo best_B3_hi first_failure_id theta_sha256",
             ("theta_sha256",), lambda pair:pair["WS08_state"] == "FAIL")
        expected=list(ref.readrows(root_dir/"summary.csv"))
        twin("Classifications", "summary.csv",
             "stage N P F U pass_lower pass_upper unresolved_fraction lower_ci_low lower_ci_high upper_ci_low upper_ci_high", ("stage",))
        summary=list(cells("Executive summary"));final=expected[-1]
        def check_summary(arr):
            for row,key in zip(arr,("N","P","F","U","pass_lower","pass_upper","unresolved_fraction","envelope_low","envelope_high"), strict=True):
                close(row["C"],final[key],2e-12)
        check_summary(summary);bad=[dict(v) for v in summary];bad[1]["C"]=str(float(bad[1]["C"])+1);rejected(lambda:check_summary(bad))
        track={r["B"]:r for r in cells("Tracker")}
        assert_(track["WS-08"]["D"]=="COMPLETED" and track["WS-08"]["E"]=="VERIFIED" and track["WS-09"]["D"]=="NOT STARTED","Tracker")
    return [dict(id="V22",status="PASS",check=f"Workbook classifications, bounds, {nc:,} candidate records, 22,545 counterfactuals, all new witnesses and tracker reconciled. An altered summary was rejected.")]
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--archive",type=Path,default=ref.ROOT/"WS07_Reproducibility.zip")
    ap.add_argument("--source",type=Path,default=ref.ROOT/"accepted");ap.add_argument("--results",type=Path,default=ref.ROOT/"results")
    ap.add_argument("--gate",type=Path,default=ref.ROOT/"replay_preflight");ap.add_argument("--qa",type=Path,default=ref.ROOT/"audit")
    ap.add_argument("--workers",type=int,default=7);ap.add_argument("--refresh-ws07",action="store_true")
    ap.add_argument("--workbook",type=Path,default=ref.ROOT/"WS08_B3_Clearance_Results.xlsx")
    ap.add_argument("--numerical-only",action="store_true");ap.add_argument("--workbook-only",action="store_true");ap.add_argument("--base-evidence",type=Path)
    args=ap.parse_args();qa=args.qa.resolve();qa.mkdir(parents=True,exist_ok=True)
    if args.workbook_only:
        notes=json.loads(args.base_evidence.read_text()) if args.base_evidence else []
        if notes:assert_([n["id"] for n in notes]==[f"V{i:02}" for i in range(1,22)] and all(n["status"]=="PASS" for n in notes),"Numerical audit receipt")
    else:
        notes=verify_numerical(args.source.resolve(),args.gate.resolve(),args.results,args.archive,qa,args.workers,args.refresh_ws07)
        notes.extend(views(args.results,qa))
    if not args.numerical_only:
        extra=workbook_check(args.workbook,args.results);notes+=extra
        print("PASS V22",extra[0]["check"],flush=True)
    ref.savejson(qa/"verification.json",notes)
    print("WS-08 verification complete:",len(notes),"groups",flush=True)
if __name__=="__main__" and "--regressions-only" not in sys.argv:main()
