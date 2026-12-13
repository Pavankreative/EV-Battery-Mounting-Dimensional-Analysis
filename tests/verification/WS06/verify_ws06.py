"""Verify WS-06 without a Monte Carlo study. See README.md for the issued source folder."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys
import numpy as np
from scipy import integrate, stats
import WS06_Statistical_Model as w

def require(value,message):
    if not value:raise AssertionError(message)
def near(actual,expected,tol=1e-10,label="Numerical comparison"):
    if not np.allclose(actual,expected,atol=tol,rtol=0):raise AssertionError(label+" failed")
def must_reject(fn,message):
    try:fn()
    except (ValueError,ArithmeticError):return
    raise AssertionError(message)
def checks(inputs):
    results=[];base=w.StatisticalModel(inputs);out=w.propagate(base)
    def record(k,target,value,criterion):results.append([k,target,value,criterion,"PASS"])
    rows=list(w.schedule_records(base));features,terms=w.traceability(inputs)
    require((len(rows),len(features),len(terms))==(123,189,501),"Source counts")
    require(len({r[0] for r in features})==189 and len({r[0] for r in terms})==501,"Duplicate trace identities")
    require(all(r["production_family"] is None and r["production_parameters"] is None and r["classification"]==w.LABEL for r in rows),"Production allocation")
    require(all(r["WS02_IDs"] for r in rows),"Primitive without WS-02 parent")
    for line in terms:
        require(line[8] or line[9],"Missing functional source")
        require(set(filter(None,line[8].split(", ")))<=set(inputs.ids),"Unknown generated parent")
    record("V01","Issued sources and traceability","123 / 189 / 501","SHA-256 checks, unique IDs, open production fields")
    maxvar=0.
    for m in set(base.marginals):
        scale=m.half
        if m.family=="truncnorm":
            ref=stats.truncnorm(-m.parameter,m.parameter,scale=scale/m.parameter)
        elif m.family=="beta":ref=stats.beta(m.parameter,m.parameter,loc=-scale,scale=2*scale)
        else:ref=stats.uniform(loc=-scale,scale=2*scale)
        maxvar=max(maxvar,abs(m.variance-ref.var())/m.variance)
        for prob in (.01,.25,.5,.8,.99):
            x=float(m.from_normal(stats.norm.ppf(prob)))
            near(x,ref.ppf(prob),1e-10)
            near(m.cdf(x),prob,5e-13)
    require(maxvar<1e-11,"Marginal variance mismatch")
    record("V02","Marginals",maxvar,"Max relative variance mismatch < 1e-11, five inverse-CDF checks per distinct parameterization")
    other=w.StatisticalModel(inputs,order=128);diff=float(np.max(abs(base.corr-other.corr)))
    require(diff<3e-9,"Physical correlation quadrature")
    record("V03","80/128-node quadrature",diff,"Maximum absolute Pearson difference < 3e-9")
    d=np.abs(base.corr-base.Rz)
    require(d.max()>1e-4,"Physical and latent matrices erroneously identical")
    iu,ju=[inputs.index[k] for k in ("H-B1-X","H-B1-Y")]
    rho=base.Rz[iu,ju];near(base.corr[iu,ju],6/math.pi*math.asin(rho/2),3e-10)
    record("V04","Uniform copula identity",float(base.corr[iu,ju]),"Pearson = 6 asin(latent rho/2) / pi")
    eigs=[]
    for name in w.SCENARIOS:
        model=w.StatisticalModel(inputs,name)
        derived=w.propagate(model)
        for mat,iscorr in ((model.Rz,True),(model.corr,True),(model.cov,False),(derived["out_cov"],False)):
            L,method,emin=w.factor_matrix(mat,iscorr)
            require(method=="Cholesky","Issued scenario singular")
            eigs.append(emin)
        cross=derived["seat_land_cov"]
        joint=np.block([[derived["seat_cov"],cross],[cross.T,derived["land_cov"]]])
        for support_cov in (derived["seat_cov"],derived["land_cov"],joint):
            w.factor_matrix(support_cov,False)
        if name=="SETUP-REDISTRIBUTED":
            for part in ("C","T"):
                for seat in (1,2,3):
                    indices=[inputs.index[part+"-SEAT-Z0"],inputs.index[part+"-S%d-Z"%seat]]
                    near(model.cov[np.ix_(indices,indices)].sum(),base.cov[np.ix_(indices,indices)].sum(),1e-15)
        if name in ("B3-POS","B3-NEG"):
            ix,iy=(inputs.index[k] for k in ("C-B3-X","T-B3-X"))
            near(model.Rz[ix,iy],.45 if name=="B3-POS" else -.45)
        if name!="NORMAL-UNBOUNDED":
            require(all(m.half<=float(row["upper"])+1e-14 and m.family!="normal" for m,row in zip(model.marginals,inputs.rows)),"Escaped bounded scenario")
    record("V05","12 scenarios × 4 matrices",min(eigs),"Positive normalized minimum eigenvalue and Cholesky reconstruction on each")
    for bad in ([[1,1.01],[1.01,1]],[[1,.4],[.3,1]],[[1,.9,.9],[.9,1,-.9],[.9,-.9,1]],[[1,np.nan],[np.nan,1]]):
        must_reject(lambda:w.factor_matrix(bad),"Accepted invalid correlation matrix")
    _,method,_=w.factor_matrix([[1,1],[1,1]]);require(method=="spectral (PSD)","Valid singular PSD rejected")
    record("V06","Deliberately altered matrices","4 rejected; singular PSD accepted","No silent jitter or nearest-matrix substitution")
    # Audit all coefficients against direct WS-05 finite rotations and fixed world probe intersections.
    frac=.002;nom=w.anchor_readings(inputs,{})
    one_sided=0.;central=0.
    for i,row in enumerate(inputs.rows):
        h=float(row["upper"]);key=row["id"];expected=out["A"][:,i]*h
        pos=w.anchor_readings(inputs,{key:frac*h});neg=w.anchor_readings(inputs,{key:-frac*h})
        central=max(central,float(np.max(abs((pos-neg)/(2*frac)-expected))))
        one_sided=max(one_sided,float(np.max(abs((pos-nom)/frac-expected))),float(np.max(abs((nom-neg)/frac-expected))))
    near(nom,out["mean"]);require(max(central,one_sided)<1e-7,"WS-05 anchor derivative mismatch")
    record("V07","8 × 123 signed geometry derivatives",max(central,one_sided),"±0.002 half-width tests; max error per half-width < 1e-7 mm")
    A,D,lands=w.jacobians(inputs)
    for i,st in enumerate(w.STATIONS):
        x,side=inputs.geometry.STATIONS[st];coordinates=np.array(inputs.geometry.SEATS)
        lam=np.linalg.solve(np.vstack([np.ones(3),coordinates.T]),np.array([1,x,side*126]))
        near(lam,w.seat_weights(x,side*126))
        v=lam@out["seat_cov"]@lam+out["land_cov"][i,i]+2*lam@out["seat_land_cov"][:,i]
        near(v,out["out_cov"][i+4,i+4],1e-14)
    L=base.cholesky;near((A@L)@(A@L).T,out["out_cov"],2e-14)
    record("V08","Independent seat-plane and covariance identities","Four flush rows, 8 × 8 covariance and 12 seat/land blocks","Barycentric solve, joint block PSD, full seat/land cross term and factor-space multiplication")
    identity=("campaign1","fixC1","cradle1","fixT1","tray1","lotH1","setH1")
    draw=base.sample_pair(1729,identity);require(draw==base.sample_pair(1729,identity),"Seed not repeatable")
    other=base.sample_pair(1729,identity[:4]+("tray2",)+identity[5:])
    require(all(draw[k]==other[k] for k in inputs.ids if k.startswith(("C-","H-"))),"Part reuse lost")
    require(any(draw[k]!=other[k] for k in inputs.ids if k.startswith("T-")),"Tray did not change")
    geo=inputs.geometry;parts=geo.Parts(draw)
    for p in ("C","T"):
        for j in ("B1","B2","B3"):
            for idx,axis in enumerate("XY"):
                near(parts.xy(p,j)[idx]-parts.value(p+"-"+j+"-"+axis),draw[p+"-SET-"+axis])
        near(parts.seat(p,1)[2]-draw[p+"-S1-Z"],parts.seat(p,3)[2]-draw[p+"-S3-Z"])
    record("V09","Keyed generator and reuse","Two distinct synthetic part pair identities","Same seed replays, unchanged cradle/hardware reused; one physical origin and level per component")
    # Independent one-dimensional convolution for the B3 contrast in the independent reference pair.
    x=base.marginals[inputs.index["C-B3-X"]];hh=x.half;kk=x.parameter
    dist=stats.truncnorm(-kk,kk,scale=hh/kk)
    prob=2*integrate.quad(lambda t:dist.pdf(t)*dist.cdf(t-.20),.20-hh,hh,epsabs=1e-14)[0]
    near(w.precursor(base)[1],prob,2e-13)
    box=w.StatisticalModel(inputs,"UNIFORM-BOX");near(w.precursor(box)[1],(1-.2/(2*hh))**2,2e-13)
    closevar=w.StatisticalModel(inputs,"UNIFORM-MATCH-SD");near(closevar.sd,base.sd);near(w.precursor(closevar)[1],0.)
    record("V10","B3 isolated contrast",prob,"Independent density integral; uniform-box triangle law; equal-SD support check")
    nominal=w.screen_pair(inputs,{})
    fail={"C-B3-X":-.135,"T-B3-X":.135}
    goodpose=w.screen_pair(inputs,fail,[(-.09,0,0)])
    badpose=w.screen_pair(inputs,fail,[(.09,0,0)])
    invalidpose=w.screen_pair(inputs,fail,[(.2,0,0)])
    near_boundary=w.screen_pair(inputs,fail,[(.1+2e-10,0,0)])
    require(nominal["decision"]=="PASS" and nominal["B3_all_pose_lower"]>.26,"Nominal universal proof")
    require(goodpose["decision"]=="UNRESOLVED" and goodpose["witnesses"][0]["service"]=="PASS","One good pose was promoted")
    require(badpose["decision"]=="FAIL" and invalidpose["decision"]=="UNRESOLVED","Incorrect witness eligibility")
    require(near_boundary["decision"]=="UNRESOLVED" and not near_boundary["witnesses"][0]["reach_proven"],
            "Numerical boundary band treated as a certified failure")
    near(badpose["witnesses"][0]["bolts"]["B3"]["hi"],.14)
    require(w.pair_decision(False,True,False)=="FAIL","Empty Q gave a vacuous pass")
    must_reject(lambda:w.screen_pair(inputs,{},scenario="NORMAL-UNBOUNDED"),"Unbounded case used DTE certificate")
    must_reject(lambda:w.screen_pair(inputs,{"T-B3-X":.27}),"Out-of-DTE vector allowed")
    must_reject(lambda:w.screen_pair(inputs,fail,scenario="UNIFORM-MATCH-SD"),"Outside selected bounded support")
    severe,_=geo.boundary_search();bounds=geo.certificates()
    require(.095398<severe["bolts"]["B3"]["lo"]<=severe["bolts"]["B3"]["hi"]<.095401,"B3 witness drift")
    for k,t in (("B1",.3108),("B2",.2213),("B3",.0160)):require(t<=bounds["F2_lower"][k]<t+.0001,"WS05 certificate drift")
    record("V11","Three-state event and WS-05 regression","PASS / UNRESOLVED / FAIL","Empty Q, false-pass and unreachable-witness tests; 0.14 mm, ~0.09540 mm and lower bounds reproduced")
    # Unit-test example only; the dimensionless numbers below are not metrology or production allocations.
    H=np.array([[1.],[1.]])
    obs,S=w.observed_moments([2.],[[4.]],H,np.zeros(2),np.eye(2),np.ones((2,1)),np.zeros(3),np.diag([1.,1.,9.]))
    near(obs,[2,2]);near(S,[[14,13],[13,14]])
    must_reject(lambda:w.observed_moments([2.],[[4.]],H,None,np.eye(2),np.ones((2,1)),None,None),"Estimated missing gage data")
    _,within,between,tot=w.parameter_mixture([.5,.5],[[-1],[1]],[[[4]],[[4]]])
    near(within,[[4]]);near(between,[[1]]);near(tot,[[5]])
    _,within,between,tot=w.parameter_mixture([1.],[[0.,2.]],[[[0.,0.],[0.,4.]]])
    near(tot,[[0.,0.],[0.,4.]])
    must_reject(lambda:w.parameter_mixture([1.],[[0.,2.]],[[[0.,1.],[1.,4.]]]),"Invalid covariance for a fixed channel")
    must_reject(lambda:w.parameter_mixture([1.],[[float("nan")]],[[[4.]]]),"Nonfinite parameter mean")
    record("V12","Metrology and outer parameter layers","Repeated readings and mixture identities","Shared remount survives averaging; missing parameters rejected; total covariance = within + between")
    return results

def audit_workbook(path,inputs):
    names={"Station moments","Output covariance","Output correlation","Primitive covariance","Primitive correlation",
        "Latent correlation","Jacobian","A Sigma","STS parameters","WS02 features","WS04 sensitivities","Tracker","Verification",
        "Seat covariance","Seat contribution","Primitive register"}
    wb=w.read_workbook(path,names);m=w.StatisticalModel(inputs);out=w.propagate(m)
    for sheet,cols,ids,expected in (("Primitive covariance",inputs.ids,inputs.ids,m.cov),("Primitive correlation",inputs.ids,inputs.ids,m.corr),
            ("Latent correlation",inputs.ids,inputs.ids,m.Rz),("Jacobian",inputs.ids,w.OUTPUTS,out["A"]),
            ("A Sigma",inputs.ids,w.OUTPUTS,out["A_sigma"]),("Output covariance",w.OUTPUTS,w.OUTPUTS,out["out_cov"]),
            ("Output correlation",w.OUTPUTS,w.OUTPUTS,out["out_cov"]/np.sqrt(np.outer(out["out_cov"].diagonal(),out["out_cov"].diagonal()))),
            ("Seat covariance",["b1","b2","b3"],["b1","b2","b3"],out["seat_cov"])):
        data=wb[sheet];require(list(data[0][1:])==list(cols) and [r[0] for r in data[1:]]==list(ids),"Matrix axis order "+sheet)
        near(np.array([r[1:] for r in data[1:]],dtype=float),expected,3e-12,"All matrix cells "+sheet)
    for n,row in enumerate(wb["Station moments"][1:]):
        near(row[3:6],[out["mean"][n],out["out_cov"][n,n],math.sqrt(out["out_cov"][n,n])],1e-12)
    for n,row in enumerate(wb["Seat contribution"][1:]):
        station=w.STATIONS[n];x,side=inputs.geometry.STATIONS[station]
        lam=w.seat_weights(x,126*side);seat=out["seat_cov"]
        require(row[0]==station,"Seat contribution station order")
        expected=[*lam,lam@np.diag(np.diag(seat))@lam,lam@seat@lam,out["land_cov"][n,n],
                  2*lam@out["seat_land_cov"][:,n],out["out_cov"][n+4,n+4],out["out_cov"][n+4,n+4]]
        near(row[1:],expected,3e-12,"Seat contribution "+station)
    schedule=list(w.schedule_records(m));issued=wb["STS parameters"][1:]
    register=wb["Primitive register"][1:]
    require(len(register)==len(schedule),"Workbook primitive register length")
    for row,primitive in zip(register,schedule):
        require(row[0]==primitive["id"] and all(v=="" for v in row[18:21]) and row[16]==w.LABEL,
                "Primitive register production allocations and evidence label")
    require(len(issued)==123,"Workbook schedule rows")
    for r,s in zip(issued,schedule):
        require(r[0]==s["id"] and r[1]==s["distribution"],"Workbook ID/family")
        near([r[3],r[4],r[9],r[10]],[s["STS_lower"],s["STS_upper"],s["SD"],s["variance"]])
    for nm,rows in zip(("WS02 features","WS04 sensitivities"),w.traceability(inputs)):
        require(len(wb[nm])-1==len(rows),"Crosswalk size "+nm)
        for a,b in zip(wb[nm][1:],rows):require(list(a)==list(b),"Crosswalk content "+nm+"/"+str(b[0]))
    for row in wb["Tracker"][1:]:
        current=int(row[0][-2:]);expect=("COMPLETED","VERIFIED") if current<=6 else ("NOT STARTED","NOT STARTED")
        require(tuple(row[2:4])==expect,"Workbook tracker")
    require(all(r[4]=="PASS" for r in wb["Verification"][1:]),"Workbook verification summaries")

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--source",type=Path,default=Path(__file__).resolve().parent/"source")
    ap.add_argument("--workbook",type=Path);ap.add_argument("--evidence",type=Path,help="Optional JSON test evidence")
    args=ap.parse_args()
    try:
        source=w.Inputs(args.source);rows=checks(source)
        for k,title,value,_,status in rows:print("%s  %s  %s  %s"%(status,k,title,value))
        if args.evidence:args.evidence.write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")
        path=args.workbook or Path(__file__).with_name("WS06_Statistical_Distribution_Registers.xlsx")
        if args.workbook or path.exists():audit_workbook(path,source);print("PASS  Issued workbook matrices, crosswalks, checks, station moments and tracker.")
        print("Scope: statistical architecture and deterministic checks. Manufacturing evidence and production release remain OPEN.")
    except (ArithmeticError,AssertionError,OSError,ValueError,KeyError) as exc:
        print("FAIL  "+str(exc),file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
