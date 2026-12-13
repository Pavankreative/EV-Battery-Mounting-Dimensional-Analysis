"""WS-06 statistical tolerance architecture, Python 3.8+ / NumPy / SciPy.
Default analysis is deterministic. Run --help for source, scenario and export options.
No production distributions have been fitted; no assembly reliability is estimated.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import posixpath
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from scipy import integrate, special

LABEL = "HYPOTHETICAL / SYNTHETIC / NOT MEASURED / NOT APPROVED FOR PRODUCTION"
BASE = "STS-01"
STATIONS = ("RL", "RR", "FL", "FR")
OUTPUTS = tuple("F3-"+s for s in STATIONS) + tuple("F4-"+s for s in STATIONS)
SOURCE_HASH = {
    "ws05_analysis.py": "4492fd60816682c56aa77db4bee1fd293c821c4e9a4caa774132456887a4b97d",
    "WS05_WorstCase_Model_Registers.xlsx": "466eed83c8a3429e6eb5f6dab9c4c3f109dd3dad6d5e7731a72cef0d93cfdf69",
    "DTE01_Primitive_Schedule.csv": "8663b1fa677285f9e8b37c2591de12479be7cca4edb15225ab058ccc37b2a423",
}
SCENARIOS = {
    BASE: "Reference bounded marginals and hierarchical Gaussian copula.",
    "PRIMITIVE-INDEPENDENT": "Zero residual copula links. Reuse each shared physical primitive.",
    "B3-POS": "Add a common campaign factor to C and T B3-X with equal signs; latent pair rho +0.45.",
    "B3-NEG": "As B3-POS with opposite signs; latent pair rho -0.45.",
    "SEAT-INDEPENDENT": "Remove the seat residual contrast factors; both shared seat levels remain.",
    "SEAT-COMMON": "Replace seat residual contrasts by a within-part positive residual factor; latent rho +0.25.",
    "SIZE-SCALE-2": "Use parent sigma h/2 for all truncated-normal marginals, with the same truncation bounds.",
    "SIZE-SCALE-4": "Use parent sigma h/4 for all truncated-normal marginals, with the same truncation bounds.",
    "UNIFORM-BOX": "All primitive marginals uniform across the original DTE intervals; copula retained.",
    "UNIFORM-MATCH-SD": "Uniform marginals of the same SD as base, on equal or narrower support within DTE.",
    "NORMAL-UNBOUNDED": "Use parent-scale normals for truncated-normal families. Analytical stress test only.",
    "SETUP-REDISTRIBUTED": "Move half the common seat-level variance into local residuals at fixed marginal seat-height variance.",
}
GROUPS = {
 "SIZE": ("truncnorm",3., "Centred reference size with reduced boundary density; the hypothetical pre-truncation scale is h/3.", "E-SIZE"),
 "SETUP": ("truncnorm",2.5, "A shared datum-origin shift is continuous; X and Y have a joint model.", "E-SETUP"),
 "PITCH": ("truncnorm",2.5, "Relative pitch is a signed pattern contrast with two coordinated components.", "E-PATTERN"),
 "BOLT-XY": ("truncnorm",2.5, "Signed within-pattern receiver/bore residuals use centred margins and joint axes.", "E-PATTERN"),
 "CONTACT-XY": ("uniform",0., "An effective load-resultant location has no justified most-likely point within its synthetic interval.", "E-CONTACT"),
 "SEAT-LEVEL": ("truncnorm",3., "One setup level per component enters all three effective heights.", "E-CONTACT"),
 "SEAT-LOCAL": ("beta",2., "Bounded symmetric shape downweights extreme effective local contact heights.", "E-CONTACT"),
 "MID": ("truncnorm",3., "One midpoint shifts both faces. A fitted reference is distinct from local end shape.", "E-SURFACE"),
 "LAND-LEVEL": ("truncnorm",3., "One finished land intercept is shared by both sides of a component.", "E-SURFACE"),
 "AXIS": ("truncnorm",3., "Small fitted XY inclinations share a machining or installation operation.", "E-ORIENTATION"),
 "AZIMUTH": ("truncnorm",3., "Signed in-plane angular departure, with the original radians bound.", "E-ORIENTATION"),
 "GRADIENT": ("truncnorm",3., "Fitted gradients within the central surface reference band use slope units.", "E-SURFACE"),
 "END-FORM": ("beta",2., "Signed local profile modes downweight the two ends of their admissible interval.", "E-SURFACE"),
 "SECTION-FORM": ("uniform",0., "No preferred sign for the signed two-lobe distortion is assumed in this demonstration.", "E-FORM"),
 "HARDWARE": ("uniform",0., "Bounded shank intercept components have no measured preferred offset or direction.", "E-HARDWARE"),
}
def group_of(k):
    p=k.split("-")
    if p[0]=="H":return "HARDWARE"
    if p[1]=="SET":return "SETUP"
    if p[1]=="PITCH":return "PITCH"
    if p[1]=="MID":return "MID"
    if p[1]=="SEAT":return "SEAT-LEVEL"
    if p[1]=="LAND" and p[2]=="Z":return "LAND-LEVEL"
    if p[1] in ("SIDE","LAND"):return "GRADIENT" if len(p)==4 else "END-FORM"
    if re.fullmatch(r"S[1-3]",p[1]):return "SEAT-LOCAL" if p[2]=="Z" else "CONTACT-XY"
    if p[-1] in ("SX","SY"):return "AXIS"
    if p[-1]=="AZ":return "AZIMUTH"
    if p[-1] in ("F","FORM"):return "SECTION-FORM"
    if re.fullmatch(r"B[1-3]",p[1]) and p[-1] in ("X","Y"):return "BOLT-XY"
    if p[1] in ("WIDTH","LENGTH","FLG") or p[-1] in ("D","W","L"):return "SIZE"
    raise ValueError("Unclassified primitive "+k)

def read_workbook(path, selected):
    """Read cached scalar cells from named sheets of the issued XLSX."""
    ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    result={}
    with ZipFile(path) as zipped:
        wb=ET.fromstring(zipped.read("xl/workbook.xml"))
        rel=ET.fromstring(zipped.read("xl/_rels/workbook.xml.rels"))
        targets={x.get("Id"):x.get("Target") for x in rel}
        strings=[]
        if "xl/sharedStrings.xml" in zipped.namelist():
            strings=["".join(node.text or "" for node in s.findall(".//s:t",ns))
                     for s in ET.fromstring(zipped.read("xl/sharedStrings.xml"))]
        for sh in wb.findall("s:sheets/s:sheet",ns):
            name=sh.get("name")
            if name not in selected:continue
            target=targets[sh.get("{"+ns["r"]+"}id")]
            path=target[1:] if target.startswith("/") else posixpath.normpath(posixpath.join("xl",target))
            root=ET.fromstring(zipped.read(path));data=[]
            for row in root.findall("s:sheetData/s:row",ns):
                if int(row.get("r"))<4:continue
                values=[]
                for cell in row.findall("s:c",ns):
                    addr=re.match(r"[A-Z]+",cell.get("r")).group()
                    col=0
                    for ch in addr:col=26*col+ord(ch)-64
                    val=cell.findtext("s:v",default="",namespaces=ns)
                    kind=cell.get("t")
                    if kind=="s":val=strings[int(val)]
                    elif kind=="inlineStr":val="".join(t.text or "" for t in cell.findall(".//s:t",ns))
                    elif kind=="e":raise ValueError("Excel error in "+name+"/"+cell.get("r")+": "+val)
                    elif kind not in ("str","b") and val!="":val=float(val)
                    values.extend([""]*max(0,col-len(values)))
                    values[col-1]=val
                if values and any(x!="" for x in values):data.append(values)
            result[name]=data
    if set(result)!=set(selected):raise ValueError("Missing worksheet: "+str(set(selected)-set(result)))
    return result

class Inputs:
    def __init__(self,root):
        self.root=Path(root)
        for name,expected in SOURCE_HASH.items():
            if hashlib.sha256((self.root/name).read_bytes()).hexdigest()!=expected:
                raise ValueError("Issued WS-05 source changed: "+name)
        with (self.root/"DTE01_Primitive_Schedule.csv").open(encoding="utf-8",newline="") as fp:
            self.rows=list(csv.DictReader(fp))
        self.ids=[r["id"] for r in self.rows]
        if len(self.ids)!=123 or len(set(self.ids))!=123:raise ValueError("Expected 123 unique primitive IDs")
        self.index={k:i for i,k in enumerate(self.ids)}
        for row in self.rows:
            if row["production_lower"] or row["production_upper"]:raise ValueError("Unexpected production allocation")
            if float(row["upper"])<=0 or float(row["lower"])!=-float(row["upper"]):raise ValueError("Unsupported DTE interval")
        spec=importlib.util.spec_from_file_location("ws05_accepted",self.root/"ws05_analysis.py")
        geom=importlib.util.module_from_spec(spec);spec.loader.exec_module(geom)
        self.geometry=geom
        self.trace=read_workbook(self.root/"WS05_WorstCase_Model_Registers.xlsx",
                                 ("WS02 crosswalk","WS04 sensitivities","Interfaces","Tracker","Open evidence"))

@dataclass(frozen=True)
class Marginal:
    family:str
    half:float
    parameter:float=0.
    @property
    def variance(self):
        if self.family=="uniform":v=1./3.
        elif self.family=="beta":v=1./(2*self.parameter+1)
        elif self.family=="normal":v=1./self.parameter**2
        elif self.family=="truncnorm":
            k=self.parameter
            v=(1.-2*k*math.exp(-k*k/2)/math.sqrt(2*math.pi)/(2*special.ndtr(k)-1))/k**2
        else:raise ValueError("Unknown marginal family")
        return float(self.half**2*v)

    def from_normal(self,z):
        z=np.asarray(z,dtype=float)
        if self.family=="normal":return self.half*z/self.parameter
        p=special.ndtr(-np.abs(z))
        if self.family=="uniform":x=1-2*p
        elif self.family=="beta":x=1-2*special.betaincinv(self.parameter,self.parameter,p)
        else:
            a=special.ndtr(-self.parameter)
            x=-special.ndtri(a+(1.-2*a)*p)/self.parameter
        return self.half*np.sign(z)*np.clip(x,0.,1.)

    def cdf(self,x):
        t=float(x)/self.half
        if self.family=="normal":return float(special.ndtr(t*self.parameter))
        if t<=-1:return 0.
        if t>=1:return 1.
        if self.family=="uniform":return (t+1)/2
        if self.family=="beta":return float(special.betainc(self.parameter,self.parameter,(t+1)/2))
        a=special.ndtr(-self.parameter)
        return float((special.ndtr(t*self.parameter)-a)/(1.-2*a))

def marginal_for(row,scenario):
    family,param,*_=GROUPS[group_of(row["id"])]
    h=float(row["upper"]);base=Marginal(family,h,param)
    if scenario=="UNIFORM-BOX":return Marginal("uniform",h)
    if scenario=="UNIFORM-MATCH-SD":return Marginal("uniform",min(h,math.sqrt(3*base.variance)))
    if family=="truncnorm" and scenario in ("SIZE-SCALE-2","SIZE-SCALE-4"):
        return Marginal(family,h,float(scenario[-1]))
    if family=="truncnorm" and scenario=="NORMAL-UNBOUNDED":return Marginal("normal",h,param)
    if scenario=="SETUP-REDISTRIBUTED" and group_of(row["id"]) in ("SEAT-LEVEL","SEAT-LOCAL"):
        # Retain each seat's total variance; reduce its common variance by 50%.
        # Both physical supports stay inside the sealed DTE. Change beta shape
        # to increase residual variance without widening its bounds.
        if group_of(row["id"])=="SEAT-LEVEL":return Marginal(family,h/math.sqrt(2),param)
        freed=.5*Marginal("truncnorm",.005,3.).variance
        return Marginal("beta",h,(h*h/(base.variance+freed)-1)/2)
    return base

def loading_map(k,scenario):
    """Named unit-Gaussian factors; each coefficient is a signed STS assumption."""
    if scenario=="PRIMITIVE-INDEPENDENT":return {}
    part,feature,*tail=k.split("-");axis=tail[-1] if tail else "";g=group_of(k)
    d={}
    def add(scope,name,weight):
        d[(scope,part+"."+name)]=weight
    if g=="SETUP":
        add(part+"-setup","fixture-origin",.55 if axis=="X" else .40)
    elif g in ("PITCH","BOLT-XY"):
        add(part+"-setup","pattern-residual-"+axis,.38)
        add(part+"-part","local-xy-"+feature,.32 if axis=="X" else .26)
        if feature=="B3" and axis=="X" and scenario in ("B3-POS","B3-NEG"):
            d[("campaign","paired-front-pattern")]=math.sqrt(.45)*(-1 if part=="T" and scenario=="B3-NEG" else 1)
    elif g in ("SEAT-LEVEL","LAND-LEVEL"):
        add(part+"-setup","height-reference",.55 if g=="SEAT-LEVEL" else .45)
    elif g=="SEAT-LOCAL":
        i=int(feature[-1])-1
        if scenario=="SEAT-COMMON":add(part+"-part","extra-seat-level",.50)
        elif scenario!="SEAT-INDEPENDENT":
            for name,weights in (("seat-length-gradient",(-.30,-.30,.60)),("seat-cross-gradient",(-.45,.45,0.))):
                if weights[i]:add(part+"-part",name,weights[i])
    elif g=="CONTACT-XY":add(part+"-part","resultant-"+feature,.35 if axis=="X" else -.25)
    elif g=="AXIS":
        op="pin-install" if part=="C" and feature.startswith("P") else "aperture-cut"
        add(part+"-setup",op+"-"+axis,.45)
        add(part+"-part","axis-xy-"+feature,.25 if axis=="SX" else -.25)
    elif g=="GRADIENT":
        side=tail[0]
        add(part+"-part","join-or-form",(.50 if feature=="SIDE" else .30)*(1 if side=="L" else -1))
        add(part+"-setup","surface-fit-"+feature+"-"+axis,.28)
    elif g=="END-FORM":
        side=axis[-1]
        add(part+"-part","field-"+feature+"-"+side,.46)
        add(part+"-part","join-or-form",(.22 if feature=="SIDE" else .16)*(1 if side=="L" else -1))
    elif g=="HARDWARE":
        add("H-setup","shank-lot-"+axis,.32)
        add("H-part","shank-xy-"+feature,.30 if axis=="X" else -.22)
    elif g=="SIZE":
        if feature in ("P1","P2") and part=="C":add("C-setup","pin-size-lot",.50)
        elif feature.startswith("B") and axis=="D":add(part+"-setup","bolt-bore-tool",.48)
        elif feature=="P2":add("T-setup","slot-tool",.40)
        elif feature=="FLG":add(part+"-setup","flange-stock",.40)
    return d

@lru_cache(maxsize=None)
def quadrature(order):
    if order<8:raise ValueError("Quadrature order must be at least 8")
    x,w=special.roots_hermitenorm(order)
    return x,w/math.sqrt(2*math.pi)

@lru_cache(maxsize=None)
def normalized_cross(f1,p1,f2,p2,rho,order):
    """Covariance on unit half-widths. Integrate two independent standard normals."""
    x,w=quadrature(order)
    left=Marginal(f1,1.,p1).from_normal(x)
    mixture=rho*x[:,None]+math.sqrt(max(0.,1-rho*rho))*x[None,:]
    right=Marginal(f2,1.,p2).from_normal(mixture)
    return float(np.dot(w*left,np.dot(right,w)))

def factor_matrix(matrix,correlation=True):
    a=np.asarray(matrix,dtype=float)
    if a.ndim!=2 or a.shape[0]==0 or a.shape[0]!=a.shape[1] or not np.all(np.isfinite(a)):
        raise ValueError("Invalid matrix shape or nonfinite value")
    if not np.allclose(a,a.T,rtol=1e-12,atol=1e-15):raise ValueError("Asymmetric matrix")
    diag=np.diag(a)
    if np.any(diag<0) or (correlation and np.any(diag==0)):
        raise ValueError("Invalid marginal variance")
    if not correlation and np.any(diag==0):
        # A known constant has zero covariance with every varying channel.
        active=diag>0
        if np.any(a[~active,:]!=0) or np.any(a[:,~active]!=0):
            raise ValueError("A zero-variance channel has nonzero covariance")
        result=np.zeros_like(a)
        if np.any(active):
            block,_,_=factor_matrix(a[np.ix_(active,active)],False)
            result[np.ix_(active,active)]=block
        return result,"spectral (PSD)",0.
    if correlation and (not np.allclose(diag,1,rtol=0,atol=2e-12) or np.max(np.abs(a))>1+2e-12):
        raise ValueError("Invalid correlation diagonal or range")
    sd=np.sqrt(diag);norm=a/sd[:,None]/sd[None,:]
    ev,U=np.linalg.eigh(norm);tol=1e-11
    if ev[0]<-tol:raise ValueError("Indefinite matrix")
    if ev[0]>tol:
        L=np.linalg.cholesky(norm);method="Cholesky"
    else:
        L=U*np.sqrt(np.maximum(ev,0));method="spectral (PSD)"
    factor=sd[:,None]*L
    if np.max(np.abs((factor@factor.T-a)/sd[:,None]/sd[None,:]))>5e-10:raise ValueError("Factor reconstruction error")
    return factor,method,float(ev[0])

class StatisticalModel:
    def __init__(self,inputs,scenario=BASE,order=80):
        if scenario not in SCENARIOS:raise ValueError("Unknown scenario "+scenario)
        self.inputs=inputs;self.scenario=scenario;self.order=order
        self.marginals=[marginal_for(row,scenario) for row in inputs.rows]
        self.maps=[loading_map(k,scenario) for k in inputs.ids]
        self.factors=sorted({key for item in self.maps for key in item})
        idx={f:i for i,f in enumerate(self.factors)}
        B=np.zeros((len(inputs.ids),len(idx)))
        for i,row in enumerate(self.maps):
            for key,weight in row.items():B[i,idx[key]]=weight
        unique=1.-np.sum(B**2,axis=1)
        if np.any(unique<0):raise ValueError("Factor budget exceeds unit variance")
        self.B=B;self.unique=np.sqrt(unique)
        self.Rz=B@B.T+np.diag(unique)
        factor_matrix(self.Rz)
        self.sd=np.sqrt([m.variance for m in self.marginals]);self.cov=np.diag(self.sd**2)
        for i,ma in enumerate(self.marginals):
            for j in np.flatnonzero(self.Rz[i,:i]):
                mb=self.marginals[j];rho=float(self.Rz[i,j])
                cov=ma.half*mb.half*normalized_cross(ma.family,ma.parameter,mb.family,mb.parameter,rho,order)
                self.cov[i,j]=self.cov[j,i]=cov
        self.corr=self.cov/self.sd[:,None]/self.sd[None,:]
        self.cholesky,self.factorization,self.min_standardized_eigen=factor_matrix(self.cov,False)
        factor_matrix(self.corr)
    def sample_pair(self,seed,identity):
        """A reproducible input vector. One named factor per identity and level.
        Common random numbers across scenarios are intentional. No event is evaluated.
        Identity is campaign, cradle setup/part, tray setup/part and hardware lot/set.
        """
        if len(identity)!=7:raise ValueError("Expected seven string identity fields")
        camp,cs,cp,ts,tp,hs,hp=map(str,identity)
        levels={"campaign":(camp,),"C-setup":(camp,cs),"C-part":(camp,cs,cp),
                "T-setup":(camp,ts),"T-part":(camp,ts,tp),"H-setup":(camp,hs),"H-part":(camp,hs,hp)}
        def draw(scope,name):
            key=json.dumps([str(seed),scope,name,levels[scope]],separators=(",",":"),ensure_ascii=True).encode()
            entropy=int.from_bytes(hashlib.sha256(key).digest()[:16],"big")
            return np.random.Generator(np.random.PCG64(entropy)).standard_normal()
        latent=np.array([draw(*factor) for factor in self.factors])
        eps=np.array([draw(k[0]+"-part","residual."+k) for k in self.inputs.ids])
        z=self.B@latent+self.unique*eps
        return {k:float(m.from_normal(z[i])) for i,(k,m) in enumerate(zip(self.inputs.ids,self.marginals))}

def seat_weights(x,y):
    front=(x+160.)/320.
    return np.array([.5*(1-front)-y/180.,.5*(1-front)+y/180.,front])

def jacobians(inputs):
    n=len(inputs.ids);index=inputs.index
    A=np.zeros((8,n));D=np.zeros((3,n));lands=np.zeros((4,n))
    for i in range(3):
        for part,sign in (("C",1),("T",-1)):
            D[i,index[part+"-SEAT-Z0"]]=sign
            D[i,index[part+"-S%d-Z"%(i+1)]]=sign
    roll=(D[1]-D[0])/180.
    for q,st in enumerate(STATIONS):
        x,side=inputs.geometry.STATIONS[st];letter=st[-1]
        A[q]=4*side*roll
        for part,sg in (("C",1),("T",-1)):
            A[q,index[part+"-WIDTH"]]=sg/2
            for suffix,gain in (("MID",1),("SET-Y",-1),("SIDE-"+letter+"-SX",x),
                                ("SIDE-"+letter+"-SZ",4),("SIDE-"+st,1)):
                A[q,index[part+"-"+suffix]]=side*sg*gain
            for suffix,gain in (("LAND-Z",1),("LAND-"+letter+"-SX",x),
                                ("LAND-"+letter+"-SY",side*(136 if part=="C" else 126)),("LAND-"+st,1)):
                lands[q,index[part+"-"+suffix]]=-sg*gain
        A[4+q]=seat_weights(x,126*side)@D+lands[q]
    return A,D,lands

def propagate(model):
    A,D,lands=jacobians(model.inputs)
    prod=A@model.cov
    return {"A":A,"A_sigma":prod,"mean":np.array([2.]*4+[0.]*4),
            "out_cov":prod@A.T,"seat_cov":D@model.cov@D.T,
            "land_cov":lands@model.cov@lands.T,"seat_land_cov":D@model.cov@lands.T}

def precursor(model,threshold=.20):
    """Distribution of C-B3-X minus T-B3-X only. Not an assembly pass probability."""
    i=model.inputs.index["C-B3-X"];j=model.inputs.index["T-B3-X"]
    a,b=model.marginals[i],model.marginals[j];rho=model.Rz[i,j]
    sd=math.sqrt(model.cov[i,i]+model.cov[j,j]-2*model.cov[i,j])
    if a.family!="normal" and b.family!="normal" and threshold>=a.half+b.half:return sd,0.
    if a.family==b.family=="normal":return sd,float(2*special.ndtr(-threshold/sd))
    def integrand(z):
        v=b.cdf(float(a.from_normal(z))-threshold)
        if v<=0:return 0.
        prob=1. if v>=1 else special.ndtr((special.ndtri(v)-rho*z)/math.sqrt(1.-rho*rho))
        return math.exp(-.5*z*z)*prob/math.sqrt(2*math.pi)
    breaks=[]
    if b.family!="normal":
        for edge in (-b.half,b.half):
            u=a.cdf(threshold+edge)
            if 0<u<1:
                z=float(special.ndtri(u))
                if -11<z<11:breaks.append(z)
    value,err=integrate.quad(integrand,-11.,11.,points=breaks,epsabs=2e-13,epsrel=2e-10,limit=140)
    if err>2e-10:raise ArithmeticError("Diagnostic tail integration did not converge")
    return sd,float(2*value)

def observed_moments(mean, covariance, H, observation_bias, G_instrument, G_registration,
                     nuisance_mean, nuisance_covariance, geometry_nuisance_covariance=None):
    """Observation layer only. Caller supplies evidence for instruments/registration.
    The nuisance vector concatenates instrument channels then registration channels.
    Shared columns represent one session or remount effect on several observations.
    """
    if nuisance_covariance is None or nuisance_mean is None or observation_bias is None:
        raise ValueError("Measurement-system parameters are unallocated")
    H=np.asarray(H,dtype=float);V=np.asarray(covariance,dtype=float)
    G=np.column_stack((G_instrument,G_registration));R=np.asarray(nuisance_covariance,dtype=float)
    mean=np.asarray(mean,dtype=float)
    nuisance_mean=np.asarray(nuisance_mean,dtype=float)
    observation_bias=np.asarray(observation_bias,dtype=float)
    if (H.ndim!=2 or V.shape!=(H.shape[1],H.shape[1]) or mean.shape!=(H.shape[1],)
        or G.shape[0]!=H.shape[0] or observation_bias.shape!=(H.shape[0],)
        or R.shape!=(G.shape[1],G.shape[1]) or nuisance_mean.shape!=(G.shape[1],)):
        raise ValueError("Observation model dimensions disagree")
    if not all(np.all(np.isfinite(a)) for a in (H,G,mean,nuisance_mean,observation_bias)):
        raise ValueError("Nonfinite observation design, means or bias")
    cross=np.zeros((V.shape[0],R.shape[0])) if geometry_nuisance_covariance is None else np.asarray(geometry_nuisance_covariance,dtype=float)
    if cross.shape!=(V.shape[0],R.shape[0]):
        raise ValueError("Physical to nuisance cross-covariance dimensions disagree")
    joint=np.block([[V,cross],[cross.T,R]])
    factor_matrix(joint,False)
    design=np.column_stack((H,G))
    return H@mean+G@nuisance_mean+observation_bias,design@joint@design.T

def parameter_mixture(weights,conditional_means,conditional_covariances):
    """Combine a supplied outer parameter distribution with inner conditional moments."""
    if weights is None:raise ValueError("Parameter uncertainty remains unallocated")
    weights=np.asarray(weights,dtype=float);means=np.asarray(conditional_means,dtype=float)
    covs=np.asarray(conditional_covariances,dtype=float)
    if (weights.ndim!=1 or weights.size==0 or means.ndim!=2 or
        covs.shape!=(len(weights),means.shape[1],means.shape[1]) or len(means)!=len(weights)
        or not np.all(np.isfinite(weights)) or not np.all(np.isfinite(means))
        or np.any(weights<0) or not np.isclose(weights.sum(),1.,atol=1e-12,rtol=0)):
        raise ValueError("Invalid parameter-mixture weights or dimensions")
    for conditional_covariance in covs:
        factor_matrix(conditional_covariance,False)
    combined=weights@means
    centred=means-combined
    within=np.einsum("k,kij->ij",weights,covs)
    between=(centred.T*weights)@centred
    return combined,within,between,within+between

def anchor_readings(inputs,theta):
    parts=inputs.geometry.Parts(theta)
    gap,flush=inputs.geometry.readings(parts,inputs.geometry.anchored(parts))
    return np.array([gap[k] for k in STATIONS]+[flush[k] for k in STATIONS])

def pair_decision(reachable,certified_all,witness_failure):
    """Tri-state result. An empty reachable set fails the installation criterion."""
    if reachable is False or witness_failure:return "FAIL"
    if reachable is True and certified_all:return "PASS"
    return "UNRESOLVED"

def screen_pair(inputs,theta,pose_tests=(),scenario=BASE):
    """Certified screen and witness search. Unknowns are preserved for WS-07."""
    if scenario not in SCENARIOS or scenario=="NORMAL-UNBOUNDED":
        raise ValueError("The DTE proof is unavailable on an unbounded or unknown support")
    geo=inputs.geometry
    checked=geo.checked(theta)
    for key,value in checked.items():
        marginal=marginal_for(inputs.rows[inputs.index[key]],scenario)
        if abs(value)>marginal.half:
            raise ValueError("Input outside the selected bounded scenario: "+key)
    cert=geo.certificates()
    # In the WS-05 X/Y component inequalities replace the sums of the two
    # absolute B3 manufacturing limits by the actual signed residual mismatch.
    # All angular transfer remainders retain their original box-wide bounds.
    comp=[]
    for axis,full in zip("XY",cert["B3_global_XY"]):
        ck="C-B3-"+axis;tk="T-B3-"+axis
        cap=geo.SCHEDULE[ck]["upper"]+geo.SCHEDULE[tk]["upper"]
        comp.append(full-cap+abs(checked.get(ck,0.)-checked.get(tk,0.)))
    offset=math.hypot(*comp)/math.cos(cert["tilt"])
    bore=(9+checked.get("T-B3-D",0.))/2-abs(checked.get("T-B3-F",0.))
    B3=(bore-offset)/cert["axis_factor"]-4.
    records=[]
    for du,dv,g in pose_tests:
        if not all(math.isfinite(a) for a in (du,dv,g)):raise ValueError("Nonfinite pose")
        if abs(du)>.6 or abs(dv)>.6 or abs(g)>cert["yaw"]+1e-10:
            records.append({"reach":"excluded","service":"N/A","reach_proven":False});continue
        row=geo.make_case("WS06 deterministic witness",checked,du,dv,g)
        witness={k:row[k] for k in ("reach","service","pins","bolts","gaps","flush","u","v","gamma")}
        # WS-05 labels contacts within numerical tolerance as "boundary".
        # A straddling interval alone cannot prove a reachable failing pose.
        witness["reach_proven"]=all(guide["lo"]>=0. for guide in row["pins"].values())
        records.append(witness)
    failure=any(z["reach_proven"] and z["service"]=="FAIL" for z in records)
    all_pass=(B3>=.20+1e-12 and all(cert["F2_lower"][k]>=.20 for k in ("B1","B2")) and
              all(v<=1. for v in cert["F3_half"].values()) and all(v<=.5 for v in cert["F4_half"].values()))
    exists=(min(cert[k] for k in ("F1_P1","F1_P2","side_min","end_min","under_min"))>0 and
            cert["capture"]<=geo.CLOSURE["seat_capture"])
    if failure and all_pass:raise ArithmeticError("Contradictory witness and enclosing bound")
    return dict(decision=pair_decision(True if exists else None,all_pass,failure),
                nonempty=exists,B3_all_pose_lower=B3,witnesses=records)

def traceability(inputs):
    physical=set(inputs.ids)
    eyes=inputs.trace["WS02 crosswalk"][1:]
    terms=inputs.trace["WS04 sensitivities"][1:]
    original={row[0]:row for row in eyes}
    def primitives(ref):
        return sorted(set(re.findall(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+",ref)) & physical)
    feature=[]
    for row in eyes:
        keys=primitives(row[9]);other=[x for x in row[9].split(", ") if x not in physical]
        if "ALT-BASE" in other:
            pin="P"+row[0].split("-")[3]
            keys=["C-SET-X","C-SET-Y","C-"+pin+"-SX","C-"+pin+"-SY"]
            if pin=="P2":keys+=["C-PITCH-X","C-PITCH-Y"]
        if "ALT-JOIN" in other:
            side=row[0].split("-")[3]
            keys=["C-WIDTH","C-MID","C-LAND-Z"]+[k for k in inputs.ids if k.startswith(("C-SIDE-","C-LAND-"))
                and (k.split("-")[2]==side or k.split("-")[2] in ("F"+side,"R"+side))]
        feature.append([row[0],row[1],row[2],row[3],row[4],row[7],row[8],", ".join(keys),", ".join(other),row[5],row[6]])
    support=[k for k in inputs.ids if re.match(r"^[CT]-(SEAT-Z0|S[123]-[XYZ])$",k)]
    term_links=[]
    for row in terms:
        term,func,chain,basis,key,eval_key,coefficient,unit,transfer=row
        direct=primitives(transfer);state="";note=transfer
        if transfer.startswith("Coupled centre offset"):
            j,ax,end=key.split("-")
            direct=[k for k in inputs.ids if k.split("-")[0] in ("C","T") and
                    (k.split("-")[1]=="SET" or k.split("-")[1]=="PITCH" and j=="P2" or
                     k.split("-")[1]==j and k.split("-")[-1] in ("SX","SY","X","Y"))]
            if j.startswith("B"):
                direct+=["H-"+j+"-X","H-"+j+"-Y"]
                if end=="H":direct+=["T-FLG-"+("F" if j=="B3" else "R")]
            state="Common pose Q. At the anchor also use support coordinates and heights."
        elif key.startswith("D-AS-POSE"):
            comp=key.rsplit("-",1)[1]
            if comp in ("RX","RY","TZ"):direct=support.copy()
            elif comp in ("TX","TY"):
                direct=support+["C-SET-X","C-SET-Y","T-SET-X","T-SET-Y"]
            state="Q derived state. Anchor yaw fixed to zero." if comp=="RZ" else "Derived state at the common anchor or constrained Q."
        elif key in original and not direct:state=original[key][9]
        term_links.append([term,func,chain,basis,key,eval_key,coefficient,unit,", ".join(sorted(set(direct))),
                           state,note])
    return feature,term_links

def schedule_records(model):
    source=model.inputs
    feature,_=traceability(source)
    for i,(k,row,m) in enumerate(zip(source.ids,source.rows,model.marginals)):
        refs=[r for r in feature if k in r[7].split(", ")]
        g=group_of(k);family,param,reason,evidence=GROUPS[g]
        if m!=marginal_for(row,BASE):
            reason=SCENARIOS[model.scenario]
        yield dict(id=k,component=row["component"],meaning=row["meaning"],nominal=float(row["nominal"]),
            unit=row["unit"],DTE_lo=float(row["lower"]),DTE_hi=float(row["upper"]),
            distribution=m.family,mean_deviation=0.,parent_sigma=(m.half/m.parameter if m.family in ("truncnorm","normal") else None),
            beta_a=m.parameter if m.family=="beta" else None,beta_b=m.parameter if m.family=="beta" else None,
            STS_lower=-m.half if m.family!="normal" else None,STS_upper=m.half if m.family!="normal" else None,
            SD=math.sqrt(m.variance),variance=m.variance,group=g,geometric_role=row["dependency"],
            sharing=("draw once; shared within part" if g in ("SETUP","SEAT-LEVEL","LAND-LEVEL","MID") or k in ("C-WIDTH","T-WIDTH","T-FLG-R")
                     else "one physical primitive per feature or fitted mode"),
            factor_ids=" | ".join(scope+"/"+name for scope,name in model.maps[i]) or "unique residual only",
            independent_loading=float(model.unique[i]),production_family=None,production_parameters=None,
            production_covariance=None,estimation=evidence,affected=row["functions"],source="WS-05 DTE-01 + WS-06 "+model.scenario,
            classification=LABEL,status="Synthetic allocation issued; production OPEN",rationale=reason,
            WS02_IDs=", ".join(r[0] for r in refs),feature_ids=", ".join(sorted({r[1] for r in refs})))

def compare(inputs,order=80):
    records=[]
    for scenario in SCENARIOS:
        model=StatisticalModel(inputs,scenario,order);out=propagate(model)
        sd,tail=precursor(model);i,j=[inputs.index[k] for k in ("C-B3-X","T-B3-X")]
        records.append(dict(scenario=scenario,change=SCENARIOS[scenario],B3_X_diff_SD=sd,
                            contrast_tail=tail,latent_B3_rho=model.Rz[i,j],physical_B3_rho=model.corr[i,j],
                            **{name+"_SD":sdout for name,sdout in zip(OUTPUTS,np.sqrt(np.diag(out["out_cov"])))}))
    return records

def write_dicts(path,records):
    records=list(records)
    with path.open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)

def write_matrix(path,rows,cols,matrix):
    with path.open("w",newline="",encoding="utf-8") as fp:
        writer=csv.writer(fp);writer.writerow(["ID"]+list(cols))
        for name,row in zip(rows,matrix):writer.writerow([name]+[format(float(x),".17g") for x in row])

def export(root,model,with_scenarios=True):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);ids=model.inputs.ids;out=propagate(model)
    write_dicts(root/"STS_Parameter_Schedule.csv",schedule_records(model))
    for n,mat in (("Primitive_covariance",model.cov),("Primitive_correlation",model.corr),("Latent_correlation",model.Rz)):
        write_matrix(root/(n+".csv"),ids,ids,mat)
    write_matrix(root/"Anchor_Jacobian.csv",OUTPUTS,ids,out["A"])
    write_matrix(root/"Anchor_output_covariance.csv",OUTPUTS,OUTPUTS,out["out_cov"])
    write_matrix(root/"Seat_difference_covariance.csv",("b1","b2","b3"),("b1","b2","b3"),out["seat_cov"])
    write_dicts(root/"Anchor_moments.csv",({"output":k,"mean_mm":mu,"variance_mm2":v,"SD_mm":math.sqrt(v)}
                for k,mu,v in zip(OUTPUTS,out["mean"],np.diag(out["out_cov"]))))
    write_dicts(root/"Factor_loadings.csv",
       ({"id":k,"factor":name,"scope":scope,"loading":weight} for k,mp in zip(ids,model.maps)
        for (scope,name),weight in mp.items()) if model.factors else
       [{"id":"","factor":"No shared copula factors","scope":"","loading":""}])
    feature,term=traceability(model.inputs)
    for n,header,rows in (
        ("WS02_feature_crosswalk",["WS02_ID","feature","meaning","nominal","unit","WS03_controls","role","direct_primitive_IDs","state_or_closure","source","status"],feature),
        ("WS04_term_crosswalk",["term","function","chain","basis","contributor","evaluation","coefficient","unit","direct_primitive_IDs","additional_state","WS05_transfer"],term)):
        with (root/(n+".csv")).open("w",encoding="utf-8",newline="") as stream:
            w=csv.writer(stream);w.writerow(header);w.writerows(rows)
    if with_scenarios:write_dicts(root/"Sensitivity_scenarios.csv",compare(model.inputs,model.order))
    (root/"scenario.json").write_text(json.dumps({"scenario":model.scenario,"marking":LABEL,
        "order":model.order,"geometry_domain":"diagnostics only" if model.scenario=="NORMAL-UNBOUNDED" else "within DTE-01",
        "output_pose":"zero-yaw P1 base anchor","assembly_reliability":None},indent=2)+"\n",encoding="utf-8")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",type=Path,default=Path(__file__).resolve().parent/"source",help="Extracted issued WS-05 source folder")
    ap.add_argument("--scenario",choices=list(SCENARIOS),default=BASE)
    ap.add_argument("--out",type=Path,help="Directory for matrices, schedules, crosswalks and deterministic results")
    args=ap.parse_args();inputs=Inputs(args.source);model=StatisticalModel(inputs,args.scenario)
    result=propagate(model)
    print(args.scenario+" | "+LABEL)
    print("Primitive variables: %d. Anchor is the WS-05 feasible zero-yaw P1 construction for bounded scenarios."%len(inputs.ids))
    for name,mu,var in zip(OUTPUTS,result["mean"],np.diag(result["out_cov"])):
        print("%s  mean %.5f mm   variance %.9g mm^2   SD %.6f mm"%(name,mu,var,math.sqrt(var)))
    if args.out:export(args.out,model)
    print("Production allocations open. No simulated reliability estimate.")
if __name__=="__main__":main()
