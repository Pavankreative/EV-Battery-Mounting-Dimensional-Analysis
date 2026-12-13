"""Independent WS-09 verifier. Run without arguments from an extracted private package."""
import argparse,csv,gzip,hashlib,json,math,struct,sys
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from prepare_ws09 import ROOT,WS08,WS07,hash_file,prepare,seal

GROUPS=[
"Controlling WS-08 and nested WS-07 manifests and source digests",
"All 22 predecessor groups and all 19 WS-07 groups; WS-03 replay",
"10,000 original identities and 123-component vectors",
"Predecessor 9,701 passes and 189 failures retain their evidence",
"110 open vectors and both endpoints of every original bracket",
"Signed local X and Y contrasts and common midpoints",
"Midpoint-neutral and matched transformations preserve the original pair mean",
"Non-target primitives and mapped vector digests",
"3D assembled transformation against physical line/plane intersections",
"Nominal radius, cylindrical shank, angled service and support budget units",
"Every component diametral study zone converts to the issued radial extent",
"Independent disk/strip maximum, signed budgets, reserve and optimal balanced allocation",
"Conditional covariance and fixed-population accounting",
"50,000 scenario evaluations, including 550 near-threshold cases and a strict C witness",
"All PASS classifications use universal bounds; FAIL requires a reachable upper witness",
"Contractual standards lock and status of every proposed specification",
"Separate ASME and ISO GPS tracks; no datum self-reference",
"Inspection operators and stage-to-feature coverage",
"Uncertainty and MSA plan; three-state provisional metrology decision",
"Workbook source-cell reconciliation, near cases, formula caches and status",
"Intentional alterations to hashes, datum order, units, diameter and decision are rejected"]
KEYS=("campaign","cradle_setup","cradle_serial","tray_setup","tray_serial","hardware_lot","hardware_set")
O=("A","B","C","C2","D");reserve=.20;EPS=5e-10
def insist(c,m):
    if not c:raise ValueError(m)
def eq(a,b,tol=2e-10):
    insist(math.isfinite(float(a)) and abs(float(a)-float(b))<=tol, f"Expected {b}, got {a}")
def rows(p):
    opener=gzip.open if p.suffix==".gz" else open
    with opener(p,"rt",newline="",encoding="utf-8") as f: yield from csv.DictReader(f)
def config(c):
    insist(c["frame_C"]==["A","B","C"] and c["frame_T"]==["D","E","F"],"Functional datum precedence")
    eq(c["diameter_to_radius"],.5); eq(c["radial_reserve_mm"],.20);insist(c["contract_standard"]=="UNRESOLVED","Standard lock")
def interval_state(L,U):
    insist(L<=U,"Reversed clearance bracket")
    return "PASS" if L>=reserve else "FAIL" if U<reserve-EPS else "UNRESOLVED"
def zone(o):
    for k in ("receiver","tray"):
        eq(float(o[k+"_zone_diam_mm"]),2*float(o[k+"_radius_mm"]))
def validate_state(row):
    insist(row["state"]==interval_state(float(row["L_mm"]),float(row["U_mm"])),"Classification rule")
def sigdata(root):
    paths=[*sorted((root/"results").glob("*")),*sorted((root/"inputs").glob("*")),*sorted((root/"evidence").glob("*"))]
    paths += [root/k for k in ("configuration.json","source_hashes.json","WS09_Budget.py","WS09_Functional_Allocation.py","verify_ws09.py","prepare_ws09.py","WS09_Engineering_Registers.py")]
    return {str(p.relative_to(root)):hash_file(p) for p in paths if p.is_file() and p.name not in ("numerical_receipt.json","workbook_cells.json")}
def envinit(ws):
    global ref,geometry,refbound,opts
    sys.path.insert(0,str(ws));import WS08_B3_Refinement as r
    from WS08_Interval_Bounds import all_pose_bound
    r.init_worker(ws/"accepted");ref=r;geometry=r.CTX["g"];refbound=all_pose_bound
def floatrow(r,keys):return np.array([float(r[k]) for k in keys])
def replay_vector(job):
    raw,d,options,near,src,rf=job
    trial=int(raw["trial"]); keys=tuple(raw[k] for k in KEYS)
    insist(keys==ref.CTX["mc"].identity(trial)==tuple(d[k] for k in KEYS) and int(raw["seed"])==20261203,"Original keys")
    t=ref.CTX["model"].sample_pair(20261203,keys);order=ref.CTX["inputs"].ids
    digest=lambda x:hashlib.sha256(struct.pack("<123d",*(x[k] for k in order))).hexdigest()
    insist(digest(t)==raw["theta_sha256"]==d["theta_sha256"]==src["theta_sha256"],"Original vector digest")
    insist(d["WS07_state"]==raw["decision"] and d["WS08_state"]==src["WS08_state"],"Inherited classification")
    if rf is not None:
        insist(rf["theta_sha256"]==digest(t) and rf["WS08_state"]==src["WS08_state"],"Refined evidence")
        L,U=map(float,(rf["L_mm"],rf["U_mm"]))
        insist(interval_state(L,U)==rf["WS08_state"],"Predecessor bracket")
    elif raw["decision"]=="PASS":insist(float(raw["B3_lower_mm"])>=reserve,"Inherited universal evidence")
    elif raw["decision"]=="FAIL":insist(float(raw["best_B3_hi_mm"])<reserve-EPS,"Inherited failure evidence")
    c=floatrow(t,["C-B3-X","C-B3-Y"]);b=floatrow(t,["T-B3-X","T-B3-Y"]);D=c-b;m=(c+b)/2
    for k,x in zip(("DX","DY","MX","MY"),(*D,*m)):eq(d[k],x)
    p=geometry.Parts(t);p0=floatrow(d,["du_mm","dv_mm","yaw_rad"]);q=geometry.anchored(p,*p0)
    # Independent construction: intersect the global receiver line with the global plane
    # through tray local Z=z, then rotate the difference between physical points into the tray.
    R=np.asarray(q.R);tr=np.asarray(q.t);n=R[:,2];axis=np.r_[p.slope("C","B3"),1.];hw=floatrow(t,["H-B3-X","H-B3-Y"])
    pc=np.r_[p.xy("C","B3"),0.];bt=np.r_[p.xy("T","B3"),0.];dt=np.r_[p.slope("T","B3"),1.]
    maxerr=0.
    for depth,tag in ((0.,"entry"),(p.value("T-FLG-F"),"exit")):
        track=tr+R@(bt+depth*dt)
        for kind,origin in (("receiver",pc),("shank",pc+np.r_[hw,0.])):
            tip=origin+axis*(np.dot(n,track-origin)/np.dot(n,axis))
            actual=(R.T@(tip-track))[:2];stored=floatrow(d,[tag+"_"+kind+"_x",tag+"_"+kind+"_y"])
            error=np.max(abs(actual-stored));maxerr=max(maxerr,error);insist(error<3e-10,"Independent 3D line/plane transfer")
        for a in "xy":
            base=["yaw","attitude_at_intercept","pose_translation","local_contrast","midpoint_transport","contrast_transport","hardware","height_receiver_slope"]
            if depth:base+=["seat_depth","receiver_depth","bore_depth"]
            eq(sum(float(d[k+"_"+a]) for k in base),d[tag+"_shank_"+a])
    if near:
        insist(rf and near["original_state"]=="UNRESOLVED" and tuple(near[k] for k in KEYS)==keys and near["theta_sha256"]==digest(t),"Near set identity")
        eq(near["original_L_mm"],rf["L_mm"]);eq(near["original_U_mm"],rf["U_mm"])
        tt=dict(t);tt["C-B3-X"]=tt["T-B3-X"]=m[0];eq((t["C-B3-X"]+t["T-B3-X"])/2,(tt["C-B3-X"]+tt["T-B3-X"])/2)
        insist([k for k in t if t[k]!=tt[k] and k not in ("T-B3-X","C-B3-X")]==[],"Neutral-X non-target")
        eq(refbound(tt,ref.CTX["yaw"])["certificate_L_mm"],near["neutral_X_L_mm"])
        red=float(near["sufficient_abs_DX_reduction_mm"]);assert red>=0.
        rem=math.copysign(max(0,abs(D[0])-red),D[0])/2
        tt["C-B3-X"]=m[0]+rem;tt["T-B3-X"]=m[0]-rem
        insist(refbound(tt,ref.CTX["yaw"])["certificate_L_mm"]>=reserve-1e-12,"Near sufficient edit")
    r0=math.hypot(.135,.006)
    for row,opt in options:
        name=row["option"];v=t.copy()
        if name!="D":
            c2=c*(min(float(opt["receiver_radius_mm"]),r0)/r0);t2=b*(min(float(opt["tray_radius_mm"]),r0)/r0)
        else:
            half=D*float(opt["matched_vector_max_mm"])/(4*r0);c2=m+half;t2=m-half
            insist(np.max(abs((c2+t2)/2-m))<1e-15,"Matched mean preservation")
        for pp,val in (("C",c2),("T",t2)):
            for a,x in zip("XY",val):v[pp+"-B3-"+a]=float(x)
        insist(digest(v)==row["modified_hash"] and row["original_hash"]==digest(t),"Scenario digest")
        for a,x in zip(("Cx","Cy","Tx","Ty"),(*c2,*t2)):eq(row[a],x)
        q2=geometry.Parts(v);pose=geometry.anchored(q2,*(float(row[k]) for k in ("du_mm","dv_mm","yaw_rad")))
        exact=geometry.passage(q2,pose,"B3");cert=refbound(v,ref.CTX["yaw"])["certificate_L_mm"]
        eq(cert,row["L_mm"]);eq(exact["hi"],row["U_mm"]);eq(exact["lo"],row["pose_lower_mm"])
        for j in ("P1","P2"):
            g=geometry.passage(q2,pose,j);eq(g["lo"],row[j+"_lo_mm"]);insist(g["lo"]>EPS,"Strictly reachable witness")
        validate_state(row)
        if near:
            eq(near[name+"_L_mm"],cert);eq(near[name+"_U_mm"],exact["hi"]);insist(near[name+"_state"]==row["state"],"Near case")
    return float(maxerr)

def proof(b,opts,root):
    # Alternative independent geometry: maximize distance over an exact disk arc clipped
    # by an interval strip, analytically within fine closed yaw bands, no lateral grid.
    p=math.hypot(.0003,.0003);tilt=.000640;nz=math.sqrt(1-tilt*tilt)
    h=.050+.000313*10.06+.000557*35.06;proj=(p+tilt)/(nz-p*tilt);k=4*tilt**2+proj*tilt
    bnorm=math.hypot(310,55);hw=math.hypot(.0015,.0015)
    rr=(5.106+.002)*math.sqrt(1+p*p)-(4.995-.002)
    r1=rr+k*(h*p+.85)+1e-12
    r2=rr+k*(300+math.hypot(.025,.004)+h*p+.85)+(14.040-10.188)/2*.001*math.sqrt(1+.0003**2)+1e-12
    eq(r1,b["P1_radius"],5e-11);eq(r2,b["P2_strip"],5e-11);worst=0.
    ys=np.linspace(-.000821,.000821,2049)
    for left,right in zip(ys[:-1],ys[1:]):
        sa,sb=math.sin(left),math.sin(right);cs=[math.cos(left),math.cos(right)]
        cl,ch=min(cs),1. if left<=0<=right else max(cs)
        pitch=.025*max(abs(sa),abs(sb))+.004*ch+.004+h*2*p+1e-12
        yl=max(-r1,-300*sb-pitch-r2);yh=min(r1,-300*sa+pitch+r2)
        if yl>yh:continue
        a=max(abs((cl-1)*310+sa*55),abs((ch-1)*310+sb*55))+1e-12
        for vy in ((cl-1)*55-310*sb-1e-12,(ch-1)*55-310*sa+1e-12):
            y=min(yh,max(yl,-r1*vy/math.hypot(a,vy)))
            worst=max(worst,math.hypot(a+math.sqrt(max(0,r1**2-y*y)),vy-y))
    insist(worst<=b["guide_motion"] and b["guide_motion"]-worst<.004,"Independent guide disk/strip maximum")
    kmax=math.sqrt(1+proj**2);expected=(4.5-.008-.002)-(4+reserve)*kmax-b["guide_motion"]-h*2*p-8.04*(p+proj)-k*(bnorm+.136+hw+h*p+.85)-hw-1e-8
    eq(expected,b["available"]);eq(kmax,b["kmax"])
    charged=list(rows(root/"results/relative_location_budget.csv"))
    slack=.3-sum(float(c["charged_radial_mm"]) for c in charged)
    eq(slack,(float(opts["A"]["uniform_lower_mm"])-.2)*kmax)
    for c in charged:eq(float(c["single_term_ceiling_radial_mm"])-float(c["charged_radial_mm"]),slack)
    for o in opts.values():
        zone(o)
        L=reserve+(expected-float(o["clock_allowance_mm"])-float(o["bridge_allowance_mm"])-float(o["location_consumption_mm"]))/kmax
        eq(L,o["uniform_lower_mm"]);insist((L>=reserve)==(o["uniform_proof"]=="CERTIFIED"),"Uniform verdict")
    pool=float(opts["A"]["location_pool_mm"]);ar=float(opts["A"]["receiver_radius_mm"])
    eq(ar,float(opts["A"]["tray_radius_mm"]));insist(2*ar<=pool<2*(ar+.001),"Grid-optimal balanced solution")
    return worst

def verify_numerics(root,ws,workers):
    c=json.loads((root/"configuration.json").read_text());config(c)
    source=json.loads((root/"source_hashes.json").read_text());inp=root/"inputs";r=root/"results";ev=root/"evidence"
    for name,h in source.items():insist(hash_file(inp/name)==h,"Input hash "+name)
    insist(source["WS08_Reproducibility.zip"]==WS08 and source["WS03_GDT_Registers.xlsx"]=="6ae1750420a6fe75f53b4e8f11225598b3ef0bb20cf79b9c3fe104b8ff3bb588" and source["WS03_GDT_Datum_Strategy.docx"]=="15b758941dd97f462e82c1ee475b2aa5d1a5bc16119b82587d7a9a682dd1b039","Source pins")
    mf8=seal(inp/"WS08_Reproducibility.zip",WS08);mf7=seal(ws/"WS07_Reproducibility.zip",WS07)
    for source_dir,mf in ((ws,mf8),(ws/"accepted",mf7),(ws/"accepted/baseline",seal(ws/"accepted/WS06_Reproducibility.zip"))):
        for k,h in mf.items():insist(hash_file(source_dir/k)==h,"Materialized source "+k)
    a=json.loads((ev/"ws08_independent_verification.json").read_text());z=json.loads((ev/"ws07_replay_verification.json").read_text())
    insist([(v["id"],v["status"]) for v in a]==[(f"V{i:02}","PASS") for i in range(1,23)] and [(v["id"],v["result"]) for v in z]==[(f"V{i:02}","PASS") for i in range(1,20)],"Predecessor group set")
    insist("All 7 deliberate edits were rejected" in (ev/"ws03_execution.txt").read_text(),"WS03 replay")
    envinit(ws);b=json.loads((r/"uniform_budget.json").read_text())["budget"]
    opts={o["option"]:o for o in rows(r/"robust_allocation_scenarios.csv")};insist(tuple(opts)==O,"Options")
    worst=proof(b,opts,root)
    s=list(rows(r/"allocation_trials.csv"));d=list(rows(r/"B3_contributor_decomposition.csv"));near={int(t["trial"]):t for t in rows(r/"unresolved_110_analysis.csv")}
    base=[x for x in rows(ws/"accepted/results/trials.csv.gz") if x["scenario"]=="STS-01"]
    tr={int(t["trial"]):t for t in rows(ws/"results/classification_transitions.csv")};rf={int(t["trial"]):t for t in rows(ws/"results/pair_bounds.csv")}
    insist(len(base)==len(d)==10000 and len(near)==110 and len(rf)==2505 and len(s)==50000,"Denominators")
    insist(Counter(x["WS08_state"] for x in d)=={"PASS":9701,"FAIL":189,"UNRESOLVED":110},"Retained state totals")
    insist(set(near)=={n for n,t in tr.items() if t["WS08_state"]=="UNRESOLVED"},"Exact near IDs")
    jobs=[]; byname=defaultdict(list)
    for j,(orig,dec) in enumerate(zip(base,d)):
        i=j+1;insist(int(orig["trial"])==int(dec["trial"])==i,"Population order")
        ar=s[j*5:j*5+5];insist(tuple(t["option"] for t in ar)==O and all(int(t["trial"])==i for t in ar),"Option panel set")
        for t in ar:byname[t["option"]].append(t)
        jobs.append((orig,dec,[(t,opts[t["option"]]) for t in ar],near.get(i),tr[i],rf.get(i)))
    with ProcessPoolExecutor(max_workers=workers,initializer=envinit,initargs=(ws,)) as pool:
        errors=list(pool.map(replay_vector,jobs,chunksize=12))
    for summary in rows(r/"statistical_comparison.csv"):
        original=summary["scenario"]=="Original"; rr=d if original else byname[summary["scenario"]]
        sc=Counter(k["WS08_state" if original else "state"] for k in rr)
        insist(all(sc[k]==int(summary[k]) for k in ("PASS","FAIL","UNRESOLVED")),"Synthetic accounting")
        X=np.array([[float(k[v]) for k in rr] for v in ("Cx","Tx")]);sd=np.std(X[0]-X[1],ddof=1)
        eq(summary["sd_DX_mm"],sd);eq(summary["sd_DX_from_cov_mm"],sd);eq(summary["cov_CT_mm2"],np.cov(X)[0,1])
    corners=list(rows(r/"corner_witnesses.csv"));fail=[]
    for row in corners:
        raw=json.loads(row["nonzero_primitives"]);q=geometry.Parts(raw);pose=geometry.anchored(q,*(float(row[k]) for k in ("du_mm","dv_mm","yaw_rad")))
        for j in ("P1","P2","B3"):eq(geometry.passage(q,pose,j)["lo"],row[j+"_lo_mm"])
        eq(geometry.passage(q,pose,"B3")["hi"],row["B3_hi_mm"]);name=row["option"]
        insist(abs(raw["C-B3-X"])<=float(opts[name]["receiver_radius_mm"]) and abs(raw["T-B3-X"])<=float(opts[name]["tray_radius_mm"]),"Witness zone feasibility")
        if name=="D":insist(abs(raw["C-B3-X"]-raw["T-B3-X"])<=float(opts[name]["matched_vector_max_mm"]),"Matched witness")
        if float(row["B3_hi_mm"])<reserve and min(float(row[j+"_lo_mm"]) for j in ("P1","P2"))>EPS:fail.append(name)
    insist(fail==["C"],"Constructive C counterexample")
    return dict(trials=10000,options=50000,near_options=550,max_independent_coordinate_error_mm=max(errors),independent_guide_max_upper_mm=worst,witness_C_mm=float(corners[2]["B3_hi_mm"]),fingerprint=sigdata(root))

def textchecks(root):
    r=root/"results";c=json.loads((root/"configuration.json").read_text());config(c)
    proposed=list(rows(r/"GDT_control_proposals.csv"));insist(len(proposed)==16 and {z["track"] for z in proposed}=={"ASME","ISO GPS"},"Track coverage")
    for z in proposed:
        insist(z["release"]=="NOT RELEASE-READY","Release scope");txt=z["provisional_specification"]
        if z["track"]=="ISO GPS":insist(not any(k in txt for k in ("RFS","RMB","MMB","SEP REQT","Rule #1")),"ISO track contamination")
        else:insist(not any(k in txt for k in ("ISO","CZR","MMVC"," SIM","CZ ")),"ASME track contamination")
        if z["proposal"] in ("GC-16","GC-19"):
            insist(z["datum_sequence"]==("A | B | C" if z["proposal"]=="GC-16" else "D | E | F"),"Feature self-reference or wrong datum")
    met=list(rows(r/"CMM_verification_plan.csv"));insist({p["method"] for p in met}>={"M05-R","M05-H","M04-H","M04-B","M12-A/D","M12-B/E","M12-C/F","M11","M04/05/12-F"} and all(x["association_and_output"] and x["qualification"] for x in met),"Inspection coverage")
    unc=list(rows(r/"measurement_uncertainty_budget.csv"));insist(len(unc)>=10 and all(x["numerical_standard_uncertainty"]=="" for x in unc),"Fabricated uncertainty")
    rule=next(x for x in met if x["method"]=="M04/05/12-F")["association_and_output"]
    insist(all(t in rule for t in ("Lmeas","Umeasurement","0.20","indeterminate")) and len(list(rows(r/"MSA_plan.csv")))==6 and c["metrology"]["numeric_expanded_uncertainty_mm"] is None,"Decision rule")
    return True

def workbook(root):
    from openpyxl import load_workbook
    from docx import Document
    path=root/"WS09_Functional_Tolerance_Allocation.xlsx";w=load_workbook(path,read_only=True,data_only=True)
    spec=json.loads((root/"evidence/workbook_cells.json").read_text())
    insist(w.sheetnames==[a["sheet"] for a in spec] and len(spec)>=22,"Workbook tabs")
    checks=0
    for tab in spec:
        sh=w[tab["sheet"]];data=iter(sh.values)
        for _ in range(6):next(data)
        hdr=next(data);insist(list(hdr[1:len(tab["headers"])+1])==tab["headers"],"Workbook headers "+sh.title)
        for row in tab["rows"]:
            actual=next(data)
            for ix,v in enumerate(row,1):
                val=actual[ix] if ix<len(actual) else None
                if isinstance(v,(int,float)):eq(val,v,1e-9)
                else:insist((val or None)==(v or None),"Workbook text "+sh.title+" "+str(v)[:30])
                checks+=1
        if tab.get("csv"):
            src=list(rows(root/"results"/tab["csv"]));insist(len(src)==len(tab["rows"]),"Sheet/export row count")
            for d,rw in zip(src,tab["rows"]):
                for ix,key in enumerate(tab["keys"]):
                    val=rw[ix];txt=d[key]
                    if isinstance(val,(int,float)):eq(val,txt,1e-9)
                    else:insist((val or "")==txt,"Sheet/export value")
    w.close();wf=load_workbook(path,read_only=True,data_only=False);ws=wf["Executive summary"]
    insist(all(str(ws[f"C{i}"].value).startswith("=") for i in (8,9,10,11,12)),"Workbook formulas");wf.close()
    doc=Document(root/"WS09_B3_Root_Cause_and_Functional_Tolerance_Allocation_Report.docx")
    tx=" ".join([p.text for p in doc.paragraphs]+[cell.text for table in doc.tables for line in table.rows for cell in line.cells]);insist("HYPOTHETICAL / SYNTHETIC / NOT MEASURED" in tx and "0.185126" in tx and "NOT RELEASE-READY" in tx,"Report evidence status")
    return checks
def negative_tests(root):
    cfg=json.loads((root/"configuration.json").read_text());o=next(rows(root/"results/robust_allocation_scenarios.csv"));s=next(rows(root/"results/allocation_trials.csv"))
    bad=[lambda:seal(root/"inputs/WS08_Reproducibility.zip","0"*64),lambda:config({**cfg,"frame_T":["D","F","E"]}),lambda:config({**cfg,"diameter_to_radius":1}),lambda:zone({**o,"tray_zone_diam_mm":o["tray_radius_mm"]}),lambda:validate_state({**s,"state":"FAIL"}),lambda:validate_state({**s,"L_mm":.19,"U_mm":.3,"state":"PASS"})]
    for test in bad:
        try:test()
        except (ValueError,AssertionError):continue
        raise ValueError("Altered fixture accepted")
    return len(bad)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",type=Path,default=ROOT);p.add_argument("--ws08",type=Path);p.add_argument("--workers",type=int,default=4)
    p.add_argument("--stage",choices=("numeric","full","finish"),default="full");p.add_argument("--receipt",type=Path);p.add_argument("--out",type=Path)
    a=p.parse_args();root=a.root.resolve();dest=a.out or root
    dest.mkdir(parents=True,exist_ok=True);receipt=a.receipt or dest/"numerical_receipt.json"
    if a.stage=="finish":
        cert=json.loads(receipt.read_text());insist(cert["fingerprint"]==sigdata(root),"Numerical issue inputs changed")
    else:
        ws=a.ws08.resolve() if a.ws08 else prepare(root,root/"replay")
        cert=verify_numerics(root,ws,a.workers)
        if a.stage=="numeric":
            receipt.write_text(json.dumps(cert,indent=2)+"\n");print("Numerical replay complete", {k:v for k,v in cert.items() if k!="fingerprint"});return
    textchecks(root);nc=workbook(root);nt=negative_tests(root)
    result=dict(scope="Analytical design study; physical validation and drawing release open",groups=[dict(id=f"V{i:02}",status="PASS",check=t) for i,t in enumerate(GROUPS,1)],evidence={**{k:v for k,v in cert.items() if k!="fingerprint"},"workbook_cells":nc,"negative_fixtures":nt})
    (dest/"verification.json").write_text(json.dumps(result,indent=2)+"\n")
    txt="\n".join(x["status"]+" "+x["id"]+"  "+x["check"] for x in result["groups"])+"\n"+json.dumps(result["evidence"],indent=2)+"\n"
    (dest/"verification.txt").write_text(txt);print(txt)
if __name__=="__main__":main()
