"""WS-05 coupled deterministic assembly model. Python 3.8+, standard library.
Run python ws05_analysis.py --out results. Read README.md for the DTE geometry.
All DTE values are HYPOTHETICAL / NOT MEASURED / NOT APPROVED FOR PRODUCTION.
"""
import argparse
import csv
import heapq
import json
import math
from pathlib import Path

LABEL = "HYPOTHETICAL / NOT MEASURED / NOT APPROVED FOR PRODUCTION"
SEATS = ((-160.,-90.),(-160.,90.),(160.,0.))
PINS = ((-150.,-55.),(150.,-55.))
STATIONS = {"RL":(-180.,1),"RR":(-180.,-1),"FL":(180.,1),"FR":(180.,-1)}
GUIDES = ("P1","P2")
BOLTS = ("B1","B2","B3")
NOM = {"tray_length":400., "tray_width":260., "opening":264., "pin_dia":10.,
       "round_dia":10.2, "slot_width":10.2, "slot_length":14., "bolt_dia":8.,
       "bore_dia":9., "guide_depth":6., "flange":8., "gap_z":4., "land_z":8.,
       "tray_probe_y":126., "rail_probe_y":136., "rail_land_width":12.,
       "bolt_min":.20, "gap_min":1., "gap_max":3., "flush_limit":.5}
# Geometry closures are proposed only for DTE-01. Z levels in the cradle frame.
CLOSURE = {"pin_bottom":-.5, "pin_top":7., "approach_lift":8., "end_halfspan":201.,
           "obstruction_top":-1., "body_bottom":-.10, "body_top":8.30,
           "wall_z_abs":9., "seat_capture":1., "land_halfpatch":1.0}
def primitive_schedule():
    rows = {}
    def add(key,part,nominal,limit,unit,meaning,kind,outputs,reason):
        rows[key] = dict(id=key,component=part,nominal=nominal,unit=unit,
            lower=-limit,upper=limit,production_lower=None,production_upper=None,
            meaning=meaning,dependency=kind,functions=outputs,rationale=reason,
            source="WS-05 DTE-01 on WS-01–04 reference",allocation=LABEL)
    for part in "CT":
        for axis in "XY":
            add(part+"-SET-"+axis,part,0,.010,"mm","Common guide and bolt machining origin along "+axis,"shared setup","F1 F2 F3 F4","Move both locator and bolt patterns together within a small part-frame offset.")
            add(part+"-PITCH-"+axis,part,300 if axis=="X" else 0,.025 if axis=="X" else .004,"mm","P2 minus P1 "+axis+" separation","pattern difference","F1 F2 F3","Allow more pitch variation along the slot than across its narrow sides.")
        add(part+"-WIDTH",part,264 if part=="C" else 260,.08,"mm","Opening or tray total width","part size","F1 F3","Allocate a small fraction of the 2 mm seam to total width.")
        add(part+"-MID",part,0,.012,"mm","Midpoint of the opposing side faces in Y","shared feature pair","F1 F3","Allows a side-pair shift without redefining its width.")
        add(part+"-SEAT-Z0",part,0,.005,"mm","Common height shift of all three contacts","shared setup","F1 F2 F3 F4","Tests common seat elevation separately from differential support error.")
        add(part+"-LAND-Z",part,8,.012,"mm","Common finished upper-land height intercept","shared surface intercept","F4","Retain a common height offset separately from each local surface.")
        for i in range(1,4):
            b="B"+str(i)
            for ax in "XY":
                add(part+"-"+b+"-"+ax,part,SEATS[i-1]["XY".index(ax)],.135 if (i==3 and ax=="X") else .006,"mm","Local receiver/bore intercept error after the shared setup","feature residual","F2","Front X deliberately challenges the 0.30 mm bolt budget." if i==3 and ax=="X" else "Keep the other bore pattern errors small to isolate the critical passage.")
                add(part+"-S"+str(i)+"-"+ax,part,SEATS[i-1]["XY".index(ax)],.05,"mm","Actual XY of effective contact or capture centre","feature residual","F1 F2 F3 F4","Tests stability of the support triangle and contact transfer.")
            add(part+"-S"+str(i)+"-Z",part,0,.020,"mm","Effective contact height residual after common seat level","effective surface","F1 F2 F3 F4","Excites pitch and roll independently of heave. Effective height includes contact form.")
        for feature in GUIDES+BOLTS:
            for ax in "XY":
                add(part+"-"+feature+"-S"+ax,part,0,.00030,"mm/mm","Physical axis slope toward "+ax,"feature orientation","F1 F2" if feature in GUIDES else "F2","At 8 mm span this slope contributes 0.0024 mm in one component.")
        for side in "LR":
            for ax,lim in (("X",.00012),("Z",.00025)):
                add(part+"-SIDE-"+side+"-S"+ax,part,0,lim,"mm/mm","Side-face Y gradient with "+ax,"surface orientation","F1 F3","Allows axial rail runout and lean across the occupied height.")
            for ax in "XY":
                add(part+"-LAND-"+side+"-S"+ax,part,0,.00008,"mm/mm","Upper-land Z gradient with "+ax,"surface orientation","F4","Produces a measurable slope contribution at the remote probes.")
        for st in STATIONS:
            side_lim=.012 if part=="C" else (.420 if st=="FL" else .018)
            land_lim=.008 if part=="C" else (.150 if st=="FR" else .012)
            add(part+"-SIDE-"+st,part,0,side_lim,"mm","Signed side-face form ordinate at "+st,"continuous profile mode","F1 F3","Front-left tray edge tests a localized bow." if side_lim==.420 else "Bound finished-side residuals without adding another width error.")
            add(part+"-LAND-"+st,part,0,land_lim,"mm","Signed upper-land form ordinate at "+st,"continuous profile mode","F4","Front-right land tests a local proud or recessed condition." if land_lim==.150 else "Reserve a small contribution for local land form.")
    add("T-LENGTH","T",400,.10,"mm","Overall tray length","part size","F1","Allows the end-clearance proof to include actual part length.")
    for j in GUIDES:
        add("C-"+j+"-D","C",10,.010,"mm","Pin reference diameter","size","F1 F2 F3","Preserve a positive construction budget inside the nominal 0.10 mm radius clearance.")
        add("C-"+j+"-F","C",0,.002,"mm","Pin two-lobe radial form amplitude","form mode","F1 F2 F3","Tests elliptical working sections in both orientations.")
    for j in ("P1",)+BOLTS:
        add("T-"+j+"-D","T",10.2 if j=="P1" else 9,.012 if j=="P1" else .016,"mm","Reference bore diameter","size","F1 F2" if j=="P1" else "F2","Radial budget is half the selected diameter excursion.")
        add("T-"+j+"-F","T",0,.002,"mm","Two-lobe radial bore deviation","form mode","F1 F2" if j=="P1" else "F2","Admits noncircular bore sections independently of reference size.")
    for key,nom,lim,unit,meaning,why in (
        ("W",10.2,.012,"mm","Slot reference width","Use the round-hole transverse budget."),
        ("L",14.,.040,"mm","Slot overall reference length","Exercise longitudinal relief with limited transverse effect."),
        ("AZ",0,.001,"rad","Slot major-axis azimuth","Tilts relief direction relative to the pin pattern."),
        ("FORM",0,.002,"mm","Zero-mean ellipse distortion of the slot cross section","Use opposite axial and transverse radial deviations. This separates working size from cap form.")):
        add("T-P2-"+key,"T",nom,lim,unit,meaning,"slot geometry","F1 F2 F3",why)
    for side in ("R","F"):
        add("T-FLG-"+side,"T",8,.040,"mm","Pierced flange thickness","shared depth" if side=="R" else "part size","F2","Allows actual projection length to vary about 8 mm.")
    for j in BOLTS:
        for ax in "XY":
            add("H-"+j+"-"+ax,"hardware",0,.0015,"mm","Shank eccentricity relative to receiver along "+ax,"hardware residual","F2","Small receiver-to-shank intercept allowance with the fixed diameter envelope.")
    for key,row in rows.items():
        if key.split("-")[1] in ("P1","P2","PITCH","SET"):
            row["functions"]="F1 F2 F3 F4"
    return rows
SCHEDULE=primitive_schedule()

def checked(delta):
    if set(delta)-set(SCHEDULE):
        raise ValueError("Unknown primitive: "+str(set(delta)-set(SCHEDULE)))
    for k,x in delta.items():
        if not math.isfinite(x) or not SCHEDULE[k]["lower"]-1e-14<=x<=SCHEDULE[k]["upper"]+1e-14:
            raise ValueError("Value outside DTE-01: "+k)
    return dict(delta)

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def plus(a,b):return tuple(x+y for x,y in zip(a,b))
def minus(a,b):return tuple(x-y for x,y in zip(a,b))
def scale(a,k):return tuple(x*k for x in a)
def length(a):return math.sqrt(dot(a,a))
def unit(a):return scale(a,1/length(a))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def mv(m,x):return tuple(dot(row,x) for row in m)
def trans(m):return tuple(zip(*m))
def solve2(a,b,y,z):
    det=a[0]*b[1]-a[1]*b[0]
    if abs(det)<1e-12:raise ValueError("Degenerate geometry")
    return ((y*b[1]-a[1]*z)/det,(a[0]*z-y*b[0])/det)
def frame(d,az=0):
    n=unit(d); u=unit(minus((1,0,0),scale(n,n[0]))); v=cross(n,u)
    return plus(scale(u,math.cos(az)),scale(v,math.sin(az))),plus(scale(u,-math.sin(az)),scale(v,math.cos(az)))
def rotation(a,b,g):
    sa,ca=math.sin(a),math.cos(a);sb,cb=math.sin(b),math.cos(b);sg,cg=math.sin(g),math.cos(g)
    return ((cg*cb,cg*sb*sa-sg*ca,cg*sb*ca+sg*sa),(sg*cb,sg*sb*sa+cg*ca,sg*sb*ca-cg*sa),(-sb,cb*sa,cb*ca))
def interp(x,rear,front):
    # The central reference band identifies the intercept and fitted slopes.
    # One end mode acts on each side of the band; each saturates beyond its gauge.
    fraction=min(1.,max(0.,(abs(x)-20.)/160.))
    return fraction*(rear if x<0. else front)

class Parts:
    def __init__(self,delta=None):
        self.delta=checked(delta or {})
    def d(self,k):return self.delta.get(k,0.)
    def value(self,k):return SCHEDULE[k]["nominal"]+self.d(k)
    def xy(self,p,j):
        o=tuple(self.d(p+"-SET-"+a) for a in "XY")
        if j in GUIDES:
            pt=PINS[0]
            if j=="P2":pt=plus(pt,tuple(self.value(p+"-PITCH-"+a) for a in "XY"))
        else:pt=tuple(self.value(p+"-"+j+"-"+a) for a in "XY")
        return plus(pt,o)
    def slope(self,p,j):return tuple(self.d(p+"-"+j+"-S"+a) for a in "XY")
    def seat(self,p,i):
        base=p+"-S"+str(i)+"-"
        return (self.value(base+"X"),self.value(base+"Y"),self.d(base+"Z")+self.d(p+"-SEAT-Z0"))
    def surface(self,p,side,x,other,land=False):
        typ="LAND" if land else "SIDE"; prefix=p+"-"+typ+"-"
        s=1 if side=="L" else -1
        intercept=self.value(p+"-LAND-Z") if land else self.d(p+"-MID")+s*self.value(p+"-WIDTH")/2
        return (intercept+self.d(prefix+side+"-SX")*x+self.d(prefix+side+("-SY" if land else "-SZ"))*other+
                interp(x,self.d(prefix+"R"+side),self.d(prefix+"F"+side)))
    def flat_contact(self):
        C=[self.seat("C",i) for i in (1,2,3)]; T=[self.seat("T",i) for i in (1,2,3)]
        dx=minus(T[1][:2],T[0][:2]); dy=minus(T[2][:2],T[0][:2])
        a=solve2(dx,dy,C[1][2]-C[0][2],C[2][2]-C[0][2])
        b=solve2(dx,dy,T[1][2]-T[0][2],T[2][2]-T[0][2])
        aa=1+dot(b,b); ab=dot(a,b); cc=dot(a,a)-1
        nz=(ab+math.sqrt(ab*ab-aa*cc))/aa
        nx,ny=minus(a,scale(b,nz)); pitch=-math.asin(nx); roll=math.atan2(ny,nz)
        w=C[0][2]-dot((nx,ny,nz),T[0])
        return w,roll,pitch

class Pose:
    def __init__(self,parts,u,v,gamma):
        w,alpha,beta=parts.flat_contact()
        self.t=(u,v,w);self.angles=(alpha,beta,gamma);self.R=rotation(alpha,beta,gamma);self.Rt=trans(self.R)
    def global_point(self,p):return plus(self.t,mv(self.R,p))
    def local_point(self,p):return mv(self.Rt,minus(p,self.t))
def anchored(parts,du=0.,dv=0.,yaw=0.):
    temp=Pose(parts,0,0,yaw)
    t=minus(parts.xy("C","P1"),temp.global_point(parts.xy("T","P1")+(0,))[:2])
    return Pose(parts,t[0]+du,t[1]+dv,yaw)

def seal_shape(columns):
    x,y=columns
    return (x[0]**2+y[0]**2,x[0]*x[1]+y[0]*y[1],x[1]**2+y[1]**2)
def radius(S,n):
    x,y=n
    return math.sqrt(max(0.,S[0]*x*x+2*S[1]*x*y+S[2]*y*y))
def eigen_radii(S):
    avg=(S[0]+S[2])/2;diff=math.hypot((S[0]-S[2])/2,S[1])
    return math.sqrt(avg-diff),math.sqrt(avg+diff)
def slice_line(origin,d,cols,z):
    p=scale(d[:2],1/d[2])
    centre=plus(origin[:2],scale(p,z-origin[2]))
    return centre,tuple(minus(v[:2],scale(p,v[2])) for v in cols)
def aperture(parts,j,z):
    d=parts.slope("T",j)+(1.,); slot=j=="P2"
    u,v=frame(d,parts.d("T-P2-AZ") if slot else 0)
    if slot:
        W=parts.value("T-P2-W"); r=(W/2+parts.d("T-P2-FORM"),W/2-parts.d("T-P2-FORM"))
        half=(parts.value("T-P2-L")-W)/2
    else:
        R=parts.value("T-"+j+"-D")/2; f=parts.d("T-"+j+"-F"); r=(R+f,R-f);half=0.
    c,xy=slice_line(parts.xy("T",j)+(0,),d,(u,v),z)
    return c,seal_shape((scale(xy[0],r[0]),scale(xy[1],r[1]))),scale(xy[0],half)
def external(parts,pose,j,z,cap=False):
    guide=j in GUIDES
    d=parts.slope("C",j)+(1.,);o=parts.xy("C",j)+(0.,)
    u,v=frame(d)
    if guide:r=parts.value("C-"+j+"-D")/2;f=parts.d("C-"+j+"-F")
    else:
        r=1.;f=0.;o=plus(o,tuple(parts.d("H-"+j+"-"+a) for a in "XY")+(0.,))
    cols=(scale(u,r+f),scale(v,r-f))
    if cap:
        c,edges=slice_line(o,d,cols,CLOSURE["pin_top"])
        o=c+(CLOSURE["pin_top"],);cols=tuple(e+(0.,) for e in edges);d=(0.,0.,1.)
    c,xy=slice_line(pose.local_point(o),mv(pose.Rt,d),tuple(mv(pose.Rt,k) for k in cols),z)
    return c,seal_shape(xy)

def angular_margin(e,A,B,segment,tol=2e-6):
    """Certified directional minimum. Each smooth arc uses the chord error M*h^2/8."""
    amin,amax=eigen_radii(A); bmin,bmax=eigen_radii(B); arm=length(segment)
    if (amax-amin)<1e-13 and (bmax-bmin)<1e-13:
        pr=0. if arm==0. else max(-1.,min(1.,dot(e,segment)/(arm*arm)))
        gap=amin-bmin-length(minus(e,scale(segment,pr)))
        return gap-1e-12,gap+1e-12
    def curvature(lo,hi):
        spread=hi*hi-lo*lo
        return spread/lo+spread*spread/(4*lo**3)
    M=length(e)+arm+curvature(amin,amax)+curvature(bmin,bmax)
    def f(phi):
        n=(math.cos(phi),math.sin(phi))
        return radius(A,n)+abs(dot(segment,n))-dot(e,n)-radius(B,n)
    split=[i*math.pi/4 for i in range(9)]
    if arm:
        z=(math.atan2(segment[1],segment[0])+math.pi/2)%(2*math.pi)
        split.extend([z,(z+math.pi)%(2*math.pi)])
    points=sorted(set(split)); pq=[]; best=math.inf
    def push(x,y,fx,fy):
        heapq.heappush(pq,(min(fx,fy)-M*(y-x)**2/8,x,y,fx,fy))
    for x,y in zip(points,points[1:]):
        fx,fy=f(x),f(y);best=min(best,fx,fy);push(x,y,fx,fy)
    while best-pq[0][0]>tol:
        _,x,y,fx,fy=heapq.heappop(pq);mid=(x+y)/2;fm=f(mid)
        best=min(best,fm);push(x,mid,fx,fm);push(mid,y,fm,fy)
    return pq[0][0]-1e-11,best+1e-11

def passage(parts,pose,j):
    guide=j in GUIDES
    depth=NOM["guide_depth"] if guide else parts.value("T-FLG-"+("F" if j=="B3" else "R"))
    bounds=[];reserve=NOM["bolt_min"]
    for z in (0.,depth):
        ca,A,a=aperture(parts,j,z)
        for cap in ((False,True) if guide else (False,)):
            cb,S=external(parts,pose,j,z,cap)
            e=minus(cb,ca)
            if guide:
                lo,hi=angular_margin(e,A,S,a)
            else:
                B=tuple((NOM["bolt_dia"]/2+reserve)**2*v for v in S)
                lo,hi=angular_margin(e,A,B,a)
                k0,k1=eigen_radii(S)
                lo=reserve+min(lo/k0,lo/k1);hi=reserve+max(hi/k0,hi/k1)
            bounds.append((lo,hi,z,"swept cap" if cap else "barrel" if guide else "bolt"))
    worst=min(bounds,key=lambda x:x[0])
    return {"lo":worst[0],"hi":min(b[1] for b in bounds),"z":worst[2],"section":worst[3]}

def weights(x,y):
    l3=(x+160.)/320.
    return ((1-l3)/2-y/180.,(1-l3)/2+y/180.,l3)

def certificates():
    """Outward analytical enclosures for all DTE-01 parts. Baseline geometry closures are explicit."""
    T=lambda key:SCHEDULE[key]["upper"]
    # Shared levels cancel in the relative slope equations. Using total height is conservative.
    h=T("C-SEAT-Z0")+T("C-S1-Z")+T("T-SEAT-Z0")+T("T-S1-Z")
    xy=max(T("T-S%d-%s"%(i,a)) for i in (1,2,3) for a in "XY")
    # Solve |nx| <= (2h+2xy|ny|)/(320-2xy) and the corresponding rear-seat inequality.
    A=2*h/(320-2*xy);B=2*xy/(320-2*xy); C=2*h/(180-2*xy);D=2*xy/(180-2*xy)
    nx=(A+B*C)/(1-B*D);ny=C+D*nx;tilt=math.asin(math.hypot(nx,ny)); sec=1/math.cos(tilt)
    eps=2*tilt*tilt   # spectral norm enclosure for the 2x2 tilt block minus I
    p=math.sqrt(2)*T("C-P1-SX"); pT=math.sqrt(2)*T("T-P1-SX")
    cmin=(10.2-T("T-P1-D"))/2-T("T-P1-F")-(10+T("C-P1-D"))/2-T("C-P1-F")
    pinmin=(10-T("C-P1-D"))/2-T("C-P1-F")
    holemax=(10.2+T("T-P1-D"))/2+T("T-P1-F")
    cmax=holemax*math.sqrt(1+pT*pT)-pinmin
    arm=(14+T("T-P2-L")-10.2+T("T-P2-W"))/2*math.sqrt(1+pT*pT)
    e2=arm+cmax; psi=T("T-P2-AZ")+3*pT*pT
    e2y=cmax+e2*math.sin(psi);Htip=CLOSURE["pin_top"]
    dcx=T("C-PITCH-X")+2*Htip*T("C-P1-SX"); dcy=T("C-PITCH-Y")+2*Htip*T("C-P1-SY")
    yaw=(math.atan2(dcy,300.-dcx)+math.atan2(T("T-PITCH-Y")+e2y+cmax,
            300.-T("T-PITCH-X")-e2-cmax)+math.asin(eps/(1-eps)))
    rot=yaw+eps
    setup=math.hypot(T("C-SET-X")+T("T-SET-X"),T("C-SET-Y")+T("T-SET-Y"))
    trans_bound=setup+Htip*p+cmax+rot*(length(PINS[0])+math.sqrt(2)*T("T-SET-X"))
    # Existence: choose zero yaw and align lower P1 aperture intercept in global XY with pin base.
    # Over both shaft and vertical swept cap, XY error <= projection of pitch mismatch, lean and tilt.
    maxZ=h+201*nx+138*ny+8.30
    guide_project=sec*(math.hypot(T("C-PITCH-X")+T("T-PITCH-X"),T("C-PITCH-Y")+T("T-PITCH-Y"))
                       +eps*(300.1)+max(maxZ,Htip)*p+6*math.sin(tilt))+6*pT
    p1_project=sec*(max(maxZ,Htip)*p+6*math.sin(tilt))+6*pT
    ext_factor=1/math.cos(tilt+math.atan(p))
    # The projected horizontal cap ellipse has at most sec(tilt)*sec(pin tilt) enlargement.
    pinrad=(10+T("C-P1-D"))/2+T("C-P1-F")
    growth=pinrad*(ext_factor-1)
    witness1=cmin-growth-p1_project;witness2=cmin-growth-guide_project
    # Probe points, station faces and flange edges all move less than this in XY.
    sample_shift=sec*(trans_bound+rot*math.hypot(202,138)+9*math.sin(tilt))
    capture=trans_bound+rot*math.hypot(161,91)+math.sqrt(2)*2*xy+.025*math.sin(tilt)
    gauge_z_error=h+201*nx+138*ny+.01
    gap_bounds={};flush_bounds={};bolt_lower={};bolt_offset={}
    commonH=T("C-SEAT-Z0")+T("T-SEAT-Z0")
    localH=T("C-S1-Z")+T("T-S1-Z")
    def form(part,mode,station):
        row=T(part+"-"+mode+"-"+station)
        # sample_shift < 1 mm; the sample remains in its own end mode.
        return row
    def gap_motion(front,lever):
        at=cmax if not front else e2y+rot*e2
        pitch=(T("C-PITCH-Y")+T("T-PITCH-Y")) if front else 0.
        return (at+pitch+T("C-SET-Y")+T("T-SET-Y")+Htip*p+
                rot*(lever+sample_shift+.04)+(eps+yaw*yaw)*190+9*math.sin(tilt))
    for st,(x,s) in STATIONS.items():
        side=st[-1]; m=gap_motion(x>0,30)
        for part in "CT":
            m+=T(part+"-WIDTH")/2+T(part+"-MID")+T(part+"-SIDE-"+side+"-SX")*(abs(x)+sample_shift)+T(part+"-SIDE-"+side+"-SZ")*9+form(part,"SIDE",st)
        gap_bounds[st]=m
        S=sum(abs(v) for v in weights(x,s*126))
        hf=commonH+(localH+xy*(nx+ny))*S+sample_shift*(nx+ny)+(1-math.cos(tilt))*8
        for part in "CT":
            yp=126 if part=="T" else 136
            hf+=T(part+"-LAND-Z")+T(part+"-LAND-"+side+"-SX")*(abs(x)+sample_shift)+T(part+"-LAND-"+side+"-SY")*(yp+sample_shift)+form(part,"LAND",st)
        flush_bounds[st]=hf
    edge_motion=max(gap_motion(False,151),gap_motion(True,151))
    edge_loss=edge_motion+sum(T(p0+"-WIDTH")/2+T(p0+"-MID")+
       202*T(p0+"-SIDE-L-SX")+9*T(p0+"-SIDE-L-SZ")+max(T(p0+"-SIDE-"+s) for s in STATIONS) for p0 in "CT")
    for i,j in enumerate(BOLTS):
        loc=sum(math.hypot(T(part+"-"+j+"-X"),T(part+"-"+j+"-Y")) for part in "CT")
        H=8+T("T-FLG-F" if i==2 else "T-FLG-R")
        offset=sec*(cmax+Htip*p+rot*length(minus(SEATS[i],PINS[0]))+loc+
                   math.hypot(T("H-"+j+"-X"),T("H-"+j+"-Y"))+maxZ*p+H*math.sin(tilt))+H*pT
        bolt_offset[j]=offset
        bolt_lower[j]=((9-T("T-"+j+"-D"))/2-T("T-"+j+"-F")-offset)/ext_factor-4.
    # At B3 use P1 to bound X and the nearby P2 to bound Y. Both inequalities
    # enclose the SAME physical offset. The norm bound can then use their rectangle.
    j="B3"; H=8+T("T-FLG-F"); small_diag=eps+yaw*yaw
    tail=Htip*T("C-P1-SX")+maxZ*T("C-B3-SX")+H*math.sin(tilt)+H*pT+T("H-B3-X")
    r3=math.hypot(T("T-B3-X"),T("T-B3-Y")); rp=math.hypot(T("T-PITCH-X"),T("T-PITCH-Y"))
    ex=cmax+rot*55+small_diag*310+T("C-B3-X")+T("T-B3-X")+rot*r3+tail
    ey=e2y+rot*e2+rot*10+small_diag*55+T("C-B3-Y")+T("T-B3-Y")+T("C-PITCH-Y")+T("T-PITCH-Y")+rot*(r3+rp)+tail
    bolt_offset[j]=min(bolt_offset[j],sec*math.hypot(ex,ey))
    bolt_lower[j]=((9-T("T-B3-D"))/2-T("T-B3-F")-bolt_offset[j])/ext_factor-4.
    # Upper estimate of |P2 longitudinal offset| throughout the shaft and swept cap.
    end_offset=sec*(cmax+2*Htip*p+2*maxZ*p+rot*300.1+
                  math.hypot(2*T("C-PITCH-X"),2*T("C-PITCH-Y"))+6*math.sin(tilt))+6*pT
    return dict(nx=nx,ny=ny,tilt=tilt,tilt_block=eps,yaw=yaw,translation=trans_bound,
         sample_shift=sample_shift,capture=capture,depth_error=gauge_z_error,
         first_locator_radius=cmax,slot_y=e2y,pin_slope=p,axis_factor=ext_factor,
         F1_P1=witness1,F1_P2=witness2,P2_axial=end_offset,side_min=2-edge_loss,
         end_min=CLOSURE["end_halfspan"]-(200+T("T-LENGTH")/2+trans_bound+rot*math.hypot(201,132)+9*math.sin(tilt)),
         under_min=(CLOSURE["body_bottom"]-gauge_z_error)-CLOSURE["obstruction_top"],
         B3_global_XY=(ex,ey),B_offset=bolt_offset,F2_lower=bolt_lower,F3_half=gap_bounds,F4_half=flush_bounds)

def root_scalar(fn,centre,width):
    lo,hi=centre-width,centre+width
    a,b=fn(lo),fn(hi)
    if a*b>0:raise ValueError("Gauge misses defined land or face")
    for _ in range(43):
        mid=(lo+hi)/2;v=fn(mid)
        if (a<=0)==(v<=0):lo=mid;a=v
        else:hi=mid
    return (lo+hi)/2

def readings(parts,pose):
    gaps={};flush={}
    for st,(x,s) in STATIONS.items():
        side=st[-1]
        def side_fn(Y):
            xx,yy,zz=pose.local_point((x,Y,NOM["gap_z"]))
            return yy-parts.surface("T",side,xx,zz)
        edge=root_scalar(side_fn,s*130.,4.)
        gaps[st]=s*(parts.surface("C",side,x,NOM["gap_z"])-edge)
        def land_fn(Z):
            xx,yy,zz=pose.local_point((x,s*126.,Z))
            return zz-parts.surface("T",side,xx,yy,True)
        flush[st]=root_scalar(land_fn,8.,2.)-parts.surface("C",side,x,s*136.,True)
    return gaps,flush

def make_case(name,delta,du=0.,dv=0.,yaw=0.):
    parts=Parts(delta);pose=anchored(parts,du,dv,yaw)
    pins={j:passage(parts,pose,j) for j in GUIDES}
    bolts={j:passage(parts,pose,j) for j in BOLTS}
    gaps,flush=readings(parts,pose)
    # For DTE parts, any pose passing both swept guides has positive wall, end,
    # underbody and capture reserves by the all-pose certificates.
    eps=5e-10
    reach="interfering" if any(r["hi"] < -eps for r in pins.values()) else (
        "interior" if all(r["lo"]>eps for r in pins.values()) else
        "boundary" if all(r["lo"]>=-eps for r in pins.values()) else "unresolved")
    reserves={j:r["lo"]-.2 for j,r in bolts.items()}
    reserves.update({"G-"+k:min(v-1,3-v) for k,v in gaps.items()})
    reserves.update({"F-"+k:.5-abs(v) for k,v in flush.items()})
    worst=min(reserves,key=reserves.get)
    service=("N/A" if reach not in ("interior","boundary") else
        "FAIL" if any(r["hi"]<.2-eps for r in bolts.values()) or any(v<1-eps or v>3+eps for v in gaps.values()) or any(abs(v)>.5+eps for v in flush.values()) else
        "PASS" if min(reserves.values())>=-eps else "unresolved")
    return dict(case=name,delta=delta,u=pose.t[0],v=pose.t[1],w=pose.t[2],alpha=pose.angles[0],
        beta=pose.angles[1],gamma=yaw,du=du,dv=dv,reach=reach,service=service,
        governing=worst,pins=pins,bolts=bolts,gaps=gaps,flush=flush)

def demo_cases():
    cases=[make_case("N0",{}),make_case("N-contact",{},.1),make_case("N-interference",{},.101)]
    b3={"C-B3-X":-.135,"T-B3-X":.135}
    cases.extend(make_case(n,b3,u) for n,u in (("B3-good",-.09),("B3-centred",0.),("B3-bad",.09),("B3-tangent",.10)))
    for st in STATIONS:
        side=st[-1];x,s=STATIONS[st]
        for sign,name in ((1,"high"),(-1,"low")):
            d={}
            def setat(k,sg):d[k]=sg*SCHEDULE[k]["upper"]
            for part,sg in (("C",1),("T",-1)):
                setat(part+"-WIDTH",sign*sg);setat(part+"-MID",sign*sg*s)
                setat(part+"-SIDE-"+side+"-SX",sign*sg*s*(1 if x>0 else -1))
                setat(part+"-SIDE-"+side+"-SZ",sign*sg*s);setat(part+"-SIDE-"+st,sign*sg*s)
            cases.append(make_case("G-"+st+"-"+name,d,dv=-.09*sign*s))
            d={}
            for i,l in enumerate(weights(x,s*126),1):
                a=sign*(1 if l>=0 else -1)
                setat("C-S%d-Z"%i,a);setat("T-S%d-Z"%i,-a)
            for part,sg in (("C",-1),("T",1)):
                setat(part+"-SEAT-Z0",-sg*sign);setat(part+"-LAND-Z",sg*sign)
                setat(part+"-LAND-"+side+"-SX",sg*sign*(1 if x>0 else -1))
                setat(part+"-LAND-"+side+"-SY",sg*sign*s);setat(part+"-LAND-"+st,sg*sign)
            cases.append(make_case("F-"+st+"-"+name,d))
    # Inclined axes, noncircular profiles, shifted contact centres and a nonzero slot azimuth.
    d={k:(r["upper"] if i%3 else r["lower"]) for i,(k,r) in enumerate(SCHEDULE.items())}
    cases.append(make_case("Inclined",d))
    return cases

def translation_slice(parts,dv,yaw,directions=96):
    """Inner/outer du intervals of Q at fixed P1-relative dv and project yaw.
    Directional halfspaces are affine in du. The inner set deducts the rigorous
    maximum chord error between adjacent directions, including slot breakpoints.
    """
    if directions<8:raise ValueError("directions must be at least 8")
    if abs(yaw)>certificates()["yaw"]+1e-10:return {"inner":None,"outer":None}
    q0=anchored(parts,0,dv,yaw);q1=anchored(parts,1,dv,yaw)
    inner=[-.60,.60];outer=inner[:]
    def restrict(iv,b,c):
        if abs(b)<1e-14:
            if c<0:iv[0]=math.inf
        elif b>0:iv[1]=min(iv[1],c/b)
        else:iv[0]=max(iv[0],c/b)
    for j in GUIDES:
        for h in (0.,6.):
            ac,A,arm=aperture(parts,j,h)
            for cap in (False,True):
                c0,B=external(parts,q0,j,h,cap);c1,_=external(parts,q1,j,h,cap)
                e0=minus(c0,ac);slope=minus(c1,c0)
                al,ah=eigen_radii(A);bl,bh=eigen_radii(B)
                def curv(lo,hi):
                    spread=hi*hi-lo*lo
                    return spread/lo+spread**2/(4*lo**3)
                M=length(e0)+.6*length(slope)+length(arm)+curv(al,ah)+curv(bl,bh)
                deduction=M*(2*math.pi/directions)**2/8+1e-12
                angles=[2*math.pi*i/directions for i in range(directions)]
                if length(arm):
                    m=math.atan2(arm[1],arm[0])+math.pi/2;angles.extend((m,m+math.pi))
                for ang in angles:
                    n=(math.cos(ang),math.sin(ang))
                    c=radius(A,n)+abs(dot(arm,n))-radius(B,n)-dot(e0,n);b=dot(slope,n)
                    restrict(outer,b,c+1e-12);restrict(inner,b,c-deduction)
    return {k:(v if v[0]<=v[1] else None) for k,v in (("inner",inner),("outer",outer))}

def boundary_search():
    """Deterministic selected-box-edge search. Bounds for all parts come from certificates()."""
    best=math.inf;chosen=None;nslice=npose=0
    for ysign in (-1,1):
        delta={"C-B3-X":-.135,"T-B3-X":.135,"C-B3-Y":ysign*.006,"T-B3-Y":-ysign*.006,
               "T-B3-D":-.016,"T-B3-F":-.002,"H-B3-X":-.0015}
        parts=Parts(delta)
        for g in (-.00065,-.00045,-.00025,0.,.00025,.00045,.00065):
            for v in (-.095,-.060,-.030,0.,.030,.060,.095):
                nslice+=1;interval=translation_slice(parts,v,g,64)["inner"]
                if interval is None:continue
                for u in interval:
                    npose+=1;pose=anchored(parts,u,v,g)
                    margin=passage(parts,pose,"B3")["hi"]
                    if margin<best:best=margin;chosen=(delta,u,v,g)
    if chosen is None:raise AssertionError("No certified search witness")
    row=make_case("B3-search",*chosen)
    if row["reach"]!="interior":raise AssertionError("Search witness is not certified interior")
    return row,dict(slices=nslice,feasible_endpoints=npose,angle_directions=64,
                    classification="Selected cases only; rigorous all-part enclosures are separate.")

def analyse():
    bounds=certificates(); cases=demo_cases(); pick,search=boundary_search();cases.append(pick)
    return {"envelope":"DTE-01","marking":LABEL,"certificates":bounds,"cases":cases,"search":search}
def write_outputs(root,report):
    root.mkdir(parents=True,exist_ok=True)
    (root/"ws05_results.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (root/"DTE01_Primitive_Schedule.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(next(iter(SCHEDULE.values()))))
        writer.writeheader();writer.writerows(SCHEDULE.values())
    with (root/"WS05_Common_Pose_Results.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream)
        writer.writerow(["case","reach","service","governing","u","v","w","alpha","beta","gamma","P1_lower","P2_lower"]+
              [j+"_lower" for j in BOLTS]+["g_"+j for j in STATIONS]+["f_"+j for j in STATIONS])
        for c in report["cases"]:
            writer.writerow([c[k] for k in ("case","reach","service","governing","u","v","w","alpha","beta","gamma")]+
                [c["pins"][j]["lo"] for j in GUIDES]+[c["bolts"][j]["lo"] for j in BOLTS]+list(c["gaps"].values())+list(c["flush"].values()))
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--out",type=Path)
    parser.add_argument("--realization",type=Path,help="JSON mapping of DTE IDs to signed deviations")
    parser.add_argument("--pose",nargs=3,type=float,metavar=("DU","DV","YAW"),default=(0.,0.,0.))
    args=parser.parse_args()
    if args.realization:
        try:
            delta=json.loads(args.realization.read_text(encoding="utf-8"))
            if not isinstance(delta,dict):raise ValueError("Expected an object of signed primitive deviations")
            parts=Parts(delta)
        except (ValueError,TypeError,OSError) as exc:
            parser.error(str(exc))
        du,dv,yaw=args.pose
        if not all(math.isfinite(v) for v in (du,dv,yaw)) or abs(yaw)>math.pi:
            parser.error("Use finite translations and principal yaw in [-pi, pi]")
        possible=abs(du)<=.6 and abs(dv)<=.6 and abs(yaw)<=certificates()["yaw"]+1e-10
        result=make_case("specified",delta,du,dv,yaw) if possible else {"reach":"excluded by locator pose enclosure","service":"N/A"}
        print(json.dumps({"assessment":result,
              "du_slice":translation_slice(parts,dv,yaw),"anchor":make_case("construction",delta),
              "whole_envelope":certificates()},indent=2,allow_nan=False))
        return
    r=analyse()
    if args.out:write_outputs(args.out,r)
    c=next(z for z in r["cases"] if z["case"]=="B3-bad")
    print("DTE-01 | "+LABEL)
    print("Reachable counterexample: "+c["case"]+"; "+", ".join("%s %.5f mm"%(j,c["bolts"][j]["lo"]) for j in BOLTS))
    print("Simultaneous verdict: "+c["service"]+" | controlling passage "+c["governing"])
    print(json.dumps(r["certificates"],indent=2))
if __name__=="__main__":main()
