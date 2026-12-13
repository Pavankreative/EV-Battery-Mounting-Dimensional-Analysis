"""Verify the WS-04 signed scalar model with Python 3.8+ (standard library only).

    python verify_ws04.py
    python verify_ws04.py --standalone
    python verify_ws04.py --workbook WS04_Dimensional_Stackup_Registers.xlsx --self-test

Without options the reference calculations always run; a workbook next to this
file is also audited when present. Workbook audits expect a recalculated copy
with all trial deviations reset and all unallocated manufacturing limits blank.
No measurements, manufacturing distributions or three-dimensional search are used.
"""
import argparse
import copy
import hashlib
import itertools
import json
import math
import posixpath
import re
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

STATIONS = {"RL":(-180,1),"RR":(-180,-1),"FL":(180,1),"FR":(180,-1)}
SEATS = ((-160,-90),(-160,90),(160,0))
PINS = ((-150,-55),(150,-55))
WEIGHTS = {"RL":(-.16875,1.23125,-.06250), "RR":(1.23125,-.16875,-.06250),
           "FL":(-.73125,.66875,1.06250), "FR":(.66875,-.73125,1.06250)}
FEATURES = {"P1":("CR-PIN-1","TR-ROUND",PINS[0]),"P2":("CR-PIN-2","TR-SLOT",PINS[1])}
for bolt,coordinates in enumerate(SEATS,1):
    FEATURES["B"+str(bolt)]=(f"CR-REC-{bolt}",f"TR-BORE-{bolt}",coordinates)
REFERENCE = {"D-CR-OPEN-W":264,"D-TR-ENV-W":260,"D-TR-ENV-L":400,
             "D-TR-FLG-R-T":8,"D-TR-FLG-F-T":8,"D-TR-ROUND-DIA":10.2,
             "D-TR-SLOT-S-W":10.2,"D-TR-SLOT-E-L":14,"D-TR-SLOT-E-A":1.9,"D-TR-SLOT-E-RAD":5.1}
for idx,(x,y) in enumerate(SEATS,1):
    for feature in ("CR-SEAT","TR-PAD","CR-REC","TR-BORE"):
        REFERENCE.update({f"D-{feature}-{idx}-X":x,f"D-{feature}-{idx}-Y":y})
    REFERENCE.update({f"D-TR-BORE-{idx}-DIA":9,f"D-BL-ENV-{idx}-DIA":8})
for idx,(x,y) in enumerate(PINS,1):
    for feature in (f"CR-PIN-{idx}","TR-ROUND" if idx==1 else "TR-SLOT"):
        REFERENCE.update({f"D-{feature}-X":x,f"D-{feature}-Y":y})
    REFERENCE.update({f"D-CR-PIN-{idx}-DIA":10,f"D-CR-PIN-{idx}-ENG":6})
for name,(x,s) in STATIONS.items():
    side=name[-1]
    REFERENCE.update({f"D-GAP-{name}-X":x,f"D-GAP-{name}-Z":4,f"D-FLUSH-{name}-X":x,
                      f"D-FLUSH-{name}-TY":s*126,f"D-FLUSH-{name}-CY":s*136,
                      f"D-CR-WALL-{side}-Y":s*132,f"D-TR-EDGE-{side}-Y":s*130,
                      f"D-CR-LAND-{side}-Z":8,f"D-TR-LAND-{side}-Z":8,f"D-CR-LAND-{side}-W":12})
REFERENCE.update({"P1-C":.1,"P2-C":.1,"P2-AX":2,"P2-A":1.9,"P2-R":5.1})
REFERENCE.update({f"B{i}-C":.5 for i in range(1,4)})
REFERENCE.update({st+"-"+part:8 for st in STATIONS for part in ("Tz","Cz")})


def assert_that(value,text):
    if not value:
        raise AssertionError(text)


def near(value, expected, name, tol=1e-9):
    assert_that(math.isclose(float(value),float(expected),abs_tol=tol,rel_tol=1e-12),
                f"{name}: expected {expected}, obtained {value}")


def solve3(matrix,rhs):
    """Exact rational Gaussian elimination; accepts rows or a transposed system."""
    rows=[[Fraction(str(v)) for v in list(row)+[target]] for row,target in zip(matrix,rhs)]
    for k in range(3):
        pivot=next(i for i in range(k,3) if rows[i][k])
        rows[k],rows[pivot]=rows[pivot],rows[k]
        scale=rows[k][k]; rows[k]=[v/scale for v in rows[k]]
        for i in range(3):
            if i!=k:
                multiple=rows[i][k];rows[i]=[x-multiple*y for x,y in zip(rows[i],rows[k])]
    return tuple(r[-1] for r in rows)


def area(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def section_weights(x,y):
    a,b,c=SEATS; p=(x,y); det=area(a,b,c)
    return tuple(Fraction(value,det) for value in (area(p,b,c),area(a,p,c),area(a,b,p)))


def seat_plane(b):
    # Fit height h = intercept + slope_X X + slope_Y Y independently of the weight formula.
    return tuple(float(a) for a in solve3([[1,x,y] for x,y in SEATS],b))


def rotate(p,roll,pitch,yaw):
    """Finite rotation Rz Ry Rx used solely as an independent derivative oracle."""
    x,y,z=p
    y,z=math.cos(roll)*y-math.sin(roll)*z, math.sin(roll)*y+math.cos(roll)*z
    x,z=math.cos(pitch)*x+math.sin(pitch)*z, -math.sin(pitch)*x+math.cos(pitch)*z
    return (math.cos(yaw)*x-math.sin(yaw)*y,math.sin(yaw)*x+math.cos(yaw)*y,z)


def values(delta):
    return lambda id: REFERENCE.get(id,0)+delta.get(id,0)


def gap_oracle(st,basis,delta):
    v=values(delta);x,s=STATIONS[st];side=st[-1];z=4
    ca="D-CR-WALL-"+side; tr="D-TR-EDGE-"+side
    if basis=="Width and centre":
        wall=v("CENTRE-C")+s*v("D-CR-OPEN-W")/2
        edge=v("CENTRE-T")+s*v("D-TR-ENV-W")/2
    else:
        wall,edge=v(ca+"-Y"),v(tr+"-Y")
    wall+=v(ca+"-YX")*x+v(ca+"-YZ")*z+v(ca+"-FORM@"+st)
    edge+=v(tr+"-FORM@"+st)
    if basis=="Seat-derived roll":
        b=[v(f"D-CR-SEAT-{i}-Z")-v(f"D-TR-PAD-{i}-Z") for i in (1,2,3)]
        roll=math.atan(seat_plane(b)[2])
    else:
        roll=v("D-AS-POSE-RX")
    # Rotate the entire mathematical tray side plane and intersect a fixed horizontal probe line.
    nx,ny,nz=rotate((-v(tr+"-YX"),1,-v(tr+"-YZ")),roll,0,v("D-AS-POSE-RZ"))
    tray_y=(edge-nx*x-nz*z)/ny+v("D-AS-POSE-TY")
    return s*(wall-tray_y)


def flush_oracle(st,basis,delta):
    v=values(delta);x,s=STATIONS[st];side=st[-1];yt=126*s;yc=136*s
    if basis=="Effective heights":
        b=[v("b"+str(i)) for i in (1,2,3)]
        local=v(st+"-Tz")-v(st+"-Cz")
    else:
        b=[v(f"D-CR-SEAT-{i}-Z")-v(f"D-TR-PAD-{i}-Z") for i in (1,2,3)]
        def land(part,y):
            root="D-"+part+"-LAND-"+side
            return v(root+"-Z")+v(root+"-ZX")*x+v(root+"-ZY")*y+v(root+"-FORM@"+st)
        local=land("TR",yt)-land("CR",yc)
    intercept,dx,dy=seat_plane(b)
    return intercept+dx*x+dy*yt+local


def offset_oracle(key,delta):
    v=values(delta);item,axis,end=key.split("-");fc,ft,_=FEATURES[item]
    span=(fc+"-ENG" if item[0]=="P" else "TR-FLG-"+("F" if item=="B3" else "R")+"-T")
    z=0 if end=="0" else v("D-"+span)
    angles=[v("D-AS-POSE-R"+a) for a in "XYZ"]
    moving_origin=rotate((v("D-"+ft+"-X"),v("D-"+ft+"-Y"),0),*angles)
    moving_direction=rotate((v("D-"+ft+"-SX"),v("D-"+ft+"-SY"),1),*angles)
    t=(z-moving_origin[2]-v("D-AS-POSE-TZ"))/moving_direction[2]
    j=0 if axis=="X" else 1
    aperture=moving_origin[j]+v("D-AS-POSE-T"+axis)+t*moving_direction[j]
    external=v("D-"+fc+"-"+axis)+z*v("D-"+fc+"-S"+axis)
    return external-aperture


def size_oracle(key,delta):
    v=values(delta)
    if key.startswith("B") and key.endswith("-C"):
        i=key[1];return (v("D-TR-BORE-"+i+"-DIA")-v("D-BL-ENV-"+i+"-DIA"))/2
    diameter=v("D-CR-PIN-2-DIA");width=v("D-TR-SLOT-S-W");length=v("D-TR-SLOT-E-L")
    if key=="P1-C":return (v("D-TR-ROUND-DIA")-v("D-CR-PIN-1-DIA"))/2
    if key=="P2-C":return (width-diameter)/2
    if key=="P2-A":return (length-width)/2
    if key=="P2-R":return width/2
    if key=="P2-AX":return (length-diameter)/2
    if "-PITCH-" in key:
        ax=key[-1]
        cr=v("D-CR-PIN-2-"+ax)-v("D-CR-PIN-1-"+ax)
        tr=v("D-TR-SLOT-"+ax)-v("D-TR-ROUND-"+ax)
        return {"CR":cr,"TR":tr,"MIS":cr-tr}[key.split("-")[0]]
    raise KeyError(key)


def oracle(chain,basis,delta):
    if chain.startswith("GAP-"):return gap_oracle(chain[-2:],basis,delta)
    if chain.startswith("FLUSH-"):return flush_oracle(chain[-2:],basis,delta)
    if basis=="Primitive sizes or pattern":return size_oracle(chain,delta)
    if basis=="External minus aperture":return offset_oracle(chain,delta)
    v=values(delta)
    if basis=="Seated pattern difference":
        axis=chain[-1]
        pitch=v("MIS-PITCH-"+axis)
        # Rotate the baseline in the plane, then compare both vectors at z=0.
        vec=rotate((PINS[1][0]-PINS[0][0],PINS[1][1]-PINS[0][1],0),0,0,v("D-AS-POSE-RZ"))
        return pitch+(300-vec[0] if axis=="X" else -vec[1])
    if basis=="Projected side margin":
        item,axis,end,side=chain.split("-");off=v("-".join((item,axis,end)))
        size=v("P2-AX" if item=="P2" and axis=="X" else item+"-C")
        if item=="P2":off*=math.cos(v("D-TR-SLOT-AZ"))  # held orthogonal component is zero in these one-driver probes
        return size+(off if side=="NEG" else -off)
    raise KeyError((chain,basis))


def capsule_slack(ex,ey,width=10.2,length=14.0,diameter=10):
    h=(length-width)/2; radius=(width-diameter)/2
    return radius-math.hypot(max(abs(ex)-h,0),ey)


def physical_slot_test(ex,ey):
    # Independent oracle for selected cases: test the physical circular pin boundary
    # against the union of a rectangle and two end discs. These probes are not a fit solver.
    for j in range(720):
        t=j*math.pi/360;x=ex+5*math.cos(t);y=ey+5*math.sin(t)
        in_rectangle=abs(x)<=1.9+1e-12 and abs(y)<=5.1+1e-12
        in_end=min((x-1.9)**2+y*y,(x+1.9)**2+y*y)<=5.1**2+1e-10
        if not (in_rectangle or in_end):return False
    return True


def interval_test():
    coeff=(2,-3,.5,-1,0)
    limits=((-1,2),(-2,1),(.1,.6),(-.3,.5),(-11,8))
    lower=sum(min(a*l,a*u) for a,(l,u) in zip(coeff,limits))
    upper=sum(max(a*l,a*u) for a,(l,u) in zip(coeff,limits))
    corners=[sum(a*v for a,v in zip(coeff,corner)) for corner in itertools.product(*limits)]
    near(lower,min(corners),"asymmetric lower corner");near(upper,max(corners),"asymmetric upper corner")
    # One common offset on both opposing surfaces cancels at either side.
    for shift in (-.07,.07):
        for st in STATIONS:
            side=st[-1];given={f"D-CR-WALL-{side}-Y":shift,f"D-TR-EDGE-{side}-Y":shift}
            near(gap_oracle(st,"Direct surfaces",given),2,"common cause cancellation")
            near(flush_oracle(st,"Effective heights",{"b1":shift,"b2":shift,"b3":shift}),shift,"common seat error")
    near(sum(abs(float(w)) for w in section_weights(-180,126)),1.4625,"rear seat gain")
    near(sum(abs(float(w)) for w in section_weights(180,126)),2.4625,"front seat gain")


def model_tests():
    assert_that(__debug__,"Run verification with assertions enabled.")
    print("Accepted geometry (mm): tray 400 × 260, opening 264, flange 8, straight guide overlap 6.")
    print("Support XY:",SEATS,"  Pin XY:",PINS,"  Hole / pin / slot width / length: 10.20 / 10.00 / 10.20 / 14.00.")
    print("Station       lambda1     lambda2     lambda3        gap     flush")
    for st,(x,s) in STATIONS.items():
        y=s*126;weights=section_weights(x,y)
        transposed=[[1,1,1],[a[0] for a in SEATS],[a[1] for a in SEATS]]
        assert_that(weights==solve3(transposed,[1,x,y]),"Area and exact system differ "+st)
        for a,b in zip(weights,WEIGHTS[st]):near(a,b,st+" weights")
        assert_that(sum(weights)==1 and min(weights)<0,"Requires extrapolation "+st)
        for heights in ((.032,-.057,.011),(-.045,.019,.067)):
            intercept,dx,dy=seat_plane(heights)
            near(intercept+dx*x+dy*y,sum(float(w)*b for w,b in zip(weights,heights)),"raw plane vs areas")
        g=gap_oracle(st,"Direct surfaces",{});f=flush_oracle(st,"Individual seat heights",{})
        near(g,2,"gap");near(f,0,"flush")
        print(f"{st:4}     "+ "  ".join(f"{float(a):10.5f}" for a in weights)+f"     {g:6.2f}    {f:6.2f}")
        for pert in (-1e-6,1e-6):
            for k,a in (("D-AS-POSE-TY",-s),("D-AS-POSE-RZ",-s*x),("D-AS-POSE-RX",s*4)):
                near((gap_oracle(st,"Direct surfaces",{k:pert})-g)/pert,a,"signed rigid plane derivative",1e-4)
            for i,w in enumerate(weights,1):
                near(flush_oracle(st,"Individual seat heights",{f"D-CR-SEAT-{i}-Z":pert})/pert,float(w),"cradle raw seat derivative")
                near(flush_oracle(st,"Individual seat heights",{f"D-TR-PAD-{i}-Z":pert})/pert,-float(w),"tray raw pad derivative")
    for key,val in (("P1-C",.10),("P2-A",1.9),("P2-C",.10),("P2-R",5.10),("P2-AX",2),("CR-PITCH-X",300),("TR-PITCH-X",300)):
        near(size_oracle(key,{}),val,key)
    for x,y,expected in ((0,0,True),(2,0,True),(-2,0,True),(0,.1,True),(0,-.1,True),(1.96,.08,True),
                         (2,.1,False),(-2,-.1,False),(2.01,0,False),(0,.101,False)):
        assert_that((capsule_slack(x,y)>=-1e-12)==expected and physical_slot_test(x,y)==expected,"Rounded slot case "+str((x,y)))
    for item in FEATURES:
        for axis in "XY":
            for end in ("0","H"):near(offset_oracle(item+"-"+axis+"-"+end,{}),0,"centred intercept")
    for i in range(1,4):near(size_oracle(f"B{i}-C",{}),.50,"centred bolt margin")
    assert_that(.50-.24>=.20 and .50-math.hypot(.24,.24)<.20,"projected bolt counterexample")
    interval_test()
    print("P1 c=0.10, P2 a=1.90, c=0.10 and axial travel=2.00 mm. All three centred bolt margins=0.50 mm.")
    print("PASS  Independent area/plane, signed perturbations, rounded slot, diagonal bolt case, asymmetric intervals and common causes.")


S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
BASE_FIELDS=("Contributor ID","Feature ID","Parameter","Accepted nominal","Unit","Source","Baseline status",
             "WS-03 controls","Component ID","Direction","WS-02 model use","Criticality","WS-02 outputs")
IFACE_FIELDS=("Interface ID","Component A","Component B","Feature A","Feature B","Station feature","Outputs","WS-03 controls","Inspection IDs")
BASE_HASH="053d01e1bccf928085d60d68cb6e1bbf0a584ccf588a306d1fbc560cca14c059"
INTERFACE_HASH="6caee0f05e3101794bc3a7dfd5fdeb5ecaf39fb373bc08de7d35256bbe74fe7b"
SIGNATURE_HASH="d29063ea29cf8fbbcd20077fec47748737a4c5b9411e6fd4287072fe9fc82b27"


def fingerprint(rows,fields):
    def canonical(x):
        return ["n",format(x,".15g")] if isinstance(x,(float,int)) else ["t",x]
    lines=[json.dumps([canonical(row[f]) for f in fields],ensure_ascii=False,separators=(",",":")) for row in rows]
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def load_book(path):
    with ZipFile(path) as z:
        assert_that(z.testzip() is None,"OOXML archive integrity")
        wb=ET.fromstring(z.read("xl/workbook.xml"))
        rels={v.get("Id"):v.get("Target") for v in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            strings=["".join(t.text or "" for t in el.iter(S+"t")) for el in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        book={};formula_cells={}
        for sh in wb.find(S+"sheets"):
            name=sh.get("name");target=rels[sh.get(R+"id")]
            pathx=target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl",target))
            xml=ET.fromstring(z.read(pathx));records=[];head={};forms=set()
            for row in xml.find(S+"sheetData"):
                n=int(row.get("r"))
                if n<4:continue
                vals={}
                for c in row.findall(S+"c"):
                    addr=c.get("r");col=re.match(r"[A-Z]+",addr).group();kind=c.get("t","n");value=c.findtext(S+"v","")
                    if c.find(S+"f") is not None:forms.add(addr)
                    if kind=="s":value=strings[int(value)]
                    elif kind=="inlineStr":value="".join(t.text or "" for t in c.iter(S+"t"))
                    elif kind=="e":raise AssertionError(f"{name}!{addr}: spreadsheet error {value}")
                    elif kind=="n" and value!="":value=float(value)
                    vals[col]=value
                if n==4:head=vals
                elif vals.get("A","")!="":records.append({label:vals.get(col,"") for col,label in head.items()})
            book[name]=records;formula_cells[name]=forms
        return book,formula_cells


def index(rows,field):
    dic={r[field]:r for r in rows}
    assert_that(len(dic)==len(rows) and "" not in dic,"Duplicate or blank "+field)
    return dic


def verify_book(book,forms,detail=True):
    counts={"F3 Side Gap Chains":4,"F4 Flush Chains":4,"F1 Locator Chains":4,"F2 Bolt Chains":6,"Projected Offsets":20,
            "Locator Geometry":16,"Seat Plane":3,"Surface Samples":16,"Baseline Inputs":189,"Sensitivity Coefficients":501,
            "Worst-Case Symbolic Bounds":96,"Interval Inputs":150,"Requirements":4,"Interface and Datum Trace":29,
            "Verification Results":69,"Open Items":7,"Decision Log":9,"Workstream Tracker":14}
    assert_that({k:len(v) for k,v in book.items()}==counts,"Register count or coverage changed.")
    base=book["Baseline Inputs"]
    assert_that(fingerprint(base,BASE_FIELDS)==BASE_HASH,"Accepted contributor, nominal, control mapping or provenance changed.")
    assert_that(fingerprint(book["Interface and Datum Trace"],IFACE_FIELDS)==INTERFACE_HASH,"Interface or datum/control trace changed.")
    ix=index(base,"Contributor ID")
    for id,val in REFERENCE.items():
        if id.startswith("D-"):near(ix[id]["Accepted nominal"],val,id)
    for i in base:
        assert_that(i["Trial deviation"] in (0,""),"Issue verification needs zero trial deviations.")
        if isinstance(i["Accepted nominal"],(float,int)):near(i["Working value"],i["Accepted nominal"],i["Contributor ID"])
        else:assert_that(i["Working value"]=="TBD","Open geometry must remain TBD")
    for r in book["Surface Samples"]:near(r["Local form trial (mm)"],0,"Surface trial at issue")
    req=index(book["Requirements"],"Output ID")
    for k,exp in {"F1":("—","—"),"F2":(.20,"—"),"F3":(1,3),"F4":(-.5,.5)}.items():
        assert_that((req[k]["Lower (mm)"],req[k]["Upper (mm)"])==exp,k+" service limits")
    for r in book["F3 Side Gap Chains"]:
        st=r["Station"];x,s=STATIONS[st]
        assert_that(r["Output ID"]=="GAP-"+st and r["Interface ID"]=="I-GAP-"+st,"F3 identity")
        for col,ex in [("X (mm)",x),("Z (mm)",4),("Side sign",s),("Gap (mm)",2),("Width basis gap (mm)",2),("Centred nominal (mm)",2),
                       ("Wall Y (mm)",132*s),("Tray part Y (mm)",130*s)]:near(r[col],ex,st+" "+col)
    for r in book["F4 Flush Chains"]:
        st=r["Station"];x,s=STATIONS[st]
        assert_that(r["Output ID"]=="FLUSH-"+st and r["Interface ID"]=="I-FLUSH-"+st,"F4 identity")
        for col,ex in zip(("λ1","λ2","λ3"),section_weights(x,s*126)):near(r[col],ex,st+" "+col)
        for col,ex in (("X (mm)",x),("Tray Y (mm)",126*s),("Rail Y (mm)",136*s),("Flush (mm)",0),("Pose plane check (mm)",0),("Sum λ",1)):
            near(r[col],ex,st+" "+col)
    for r in book["Projected Offsets"]:
        external,aperture,point=FEATURES[r["Station"]];ax=r["Axis"];depth=(6 if r["Function"]=="F1" else 8) if r["Section"]=="End" else 0
        near(r["Depth (mm)"],depth,"engaged/pierced span")
        near(r["Cross lever (mm)"],point[1 if ax=="X" else 0],"axis cross-lever")
        near(r["Offset (mm)"],offset_oracle(r["Chain ID"],{}),"centred projection")
    for tab,col,expected in (("F1 Locator Chains","Ideal section slack",.1),("F2 Bolt Chains","Ideal radial margin",.5)):
        for r in book[tab]:near(r[col],expected,r["Chain ID"]+" section")
    intervals=index(book["Interval Inputs"],"Bound key")
    for key,r in intervals.items():
        expected=(0,0) if key.startswith("D-BL-ENV-") else ("","")
        assert_that((r["Lower deviation"],r["Upper deviation"])==expected,"Limits are unallocated at issue: "+key)
    terms=book["Sensitivity Coefficients"]
    assert_that(fingerprint(terms,("Function","Chain ID","Basis","Contributor ID","Evaluation / bound key"))==SIGNATURE_HASH,
                "Sensitivity term mapping changed.")
    grouped=defaultdict(list)
    step=1e-6
    for r in terms:
        tid=r["Term ID"];key=r["Evaluation / bound key"];chain=r["Chain ID"];basis=r["Basis"]
        assert_that(key in intervals and intervals[key]["Identity"]==r["Contributor ID"],"Term source "+tid)
        nom=oracle(chain,basis,{})
        up=oracle(chain,basis,{key:step});down=oracle(chain,basis,{key:-step});a=r["Signed coefficient"]
        near((up-down)/(2*step),a,"independent central derivative "+tid,1e-6)
        for observed in ((up-nom)/step,(nom-down)/step):near(observed,a,"signed one-sided derivative "+tid,4e-4)
        near(r["Nominal contribution"],r["Input nominal"]*a,"nominal term "+tid)
        direction="Increases" if a>0 else "Decreases" if a<0 else "Zero at this section"
        assert_that(direction==r["Effect of positive deviation"],"Slope direction "+tid)
        grouped[chain,basis].append(r)
    lookup=index(terms,"Term ID");keys=list(lookup)
    for r in book["Worst-Case Symbolic Bounds"]:
        group=grouped[(r["Chain ID"],r["Basis"])]
        assert_that([v["Term ID"] for v in group]==keys[keys.index(r["First term"]):keys.index(r["Last term"])+1],"Bound range/terms")
        assert_that(len(group)==r["Term count"],"Bound count")
        near(r["Nominal result"],sum(v["Nominal contribution"] for v in group),"Bound nominal term sum")
        near(r["Nominal result"],oracle(r["Chain ID"],r["Basis"],{}),"Independent bound reference")
        assert_that(r["Lower result"]==r["Upper result"]=="" and r["Interval status"]=="Unallocated / check limits","Unexpected issued numerical bound")
    for row in book["Verification Results"]:assert_that(row["Result"]=="PASS","Calculated check "+row["Check ID"])
    for r in book["Workstream Tracker"]:
        n=int(r["Workstream"][-2:]);ex=("COMPLETED","VERIFIED") if n<=4 else ("NOT STARTED","NOT STARTED")
        assert_that((r["Delivery status"],r["Verification status"])==ex,"Workstream status "+str(n))
    for tab,columns in {"F3 Side Gap Chains":"LMNOPQRS","F4 Flush Chains":"GHIJKLMNOS","Projected Offsets":"OPQ",
                        "F1 Locator Chains":"HIJLMNOPQ","F2 Bolt Chains":"IJKLMNOP","Sensitivity Coefficients":"IKPQ",
                        "Worst-Case Symbolic Bounds":"GKLM","Verification Results":"DEF"}.items():
        required={c+str(i+5) for c in columns for i in range(len(book[tab]))}
        assert_that(required<=forms[tab],"Missing live formula in "+tab)
    if detail:
        print("PASS  189 original contributor records and 29 interface/control mappings. All 69 workbook checks passed.")
        print("PASS  501 signed coefficients checked against positive, negative and central perturbations; 96 symbolic bound groups reconciled.")


def regression(book,forms):
    cases=[("Baseline Inputs","D-TR-SLOT-E-L","Accepted nominal",15),("F3 Side Gap Chains","RR","Side sign",1),
           ("F4 Flush Chains","FL","λ1",.73125),("Sensitivity Coefficients","T001","Signed coefficient",-1),
           ("Interval Inputs","D-CR-PIN-1-DIA","Upper deviation",.05),("Workstream Tracker","WS-05","Delivery status","COMPLETED")]
    for tab,key,field,value in cases:
        changed=copy.deepcopy(book)
        target=next(row for row in changed[tab] if next(iter(row.values()))==key)
        target[field]=value
        try:verify_book(changed,forms,False)
        except (ValueError,AssertionError):continue
        raise AssertionError("Undetected deliberate edit "+tab+"/"+key)
    print("PASS  Six altered records rejected in memory. Issued files untouched.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--workbook",type=Path,help="Explicit path to a recalculated issued workbook")
    group.add_argument("--standalone",action="store_true",help="Run the geometry checks without a workbook")
    parser.add_argument("--self-test",action="store_true",help="Also test rejection of six altered records (requires workbook)")
    opt=parser.parse_args()
    try:
        model_tests()
        path=opt.workbook or Path(__file__).with_name("WS04_Dimensional_Stackup_Registers.xlsx")
        if opt.self_test and (opt.standalone or not path.is_file()):raise ValueError("--self-test requires a readable workbook")
        if not opt.standalone and (opt.workbook is not None or path.exists()):
            book,forms=load_book(path);verify_book(book,forms)
            if opt.self_test:regression(book,forms)
        else:print("Standalone reference model checked. Workbook audit was not run.")
        print("Scope: centred nominal, local scalar derivatives and interval algebra. Manufactured assembly feasibility remains open.")
    except (OSError,AssertionError,ValueError,KeyError,IndexError,BadZipFile,ET.ParseError) as exc:
        print("FAIL  "+str(exc),file=sys.stderr);return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
