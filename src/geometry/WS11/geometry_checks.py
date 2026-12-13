"""Inspection of actual B-rep faces and component pairs, before export and after exchange."""
from itertools import combinations
import math
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from geometry_parameters import LEAVES, RAILS, BEAMS, BOLTS

def bbox(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b=Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.wrapped,b,False,False)
    return b.Get()

def rays(shape, point, direction, reach, eps):
    search=IntCurvesFace_ShapeIntersector()
    search.Load(shape.wrapped,eps/10)
    search.Perform(gp_Lin(gp_Pnt(*point),gp_Dir(*direction)),-reach,reach)
    return sorted({round(search.WParameter(i),10) for i in range(1,search.NbPnt()+1)})

def cylinders(shape):
    result=[]
    for f in shape.Faces():
        if f.geomType() != "CYLINDER": continue
        a=BRepAdaptor_Surface(f.wrapped)
        c=a.Cylinder()
        loc, axis, bounds = c.Location(), c.Axis().Direction(), bbox(f)
        result.append(dict(x=loc.X(),y=loc.Y(),r=c.Radius(),vertical=abs(axis.Z()),z0=bounds[2],z1=bounds[5],
                           span=a.LastUParameter()-a.FirstUParameter()))
    return result

def pick(faces, xy, radius):
    return min(faces,key=lambda f:math.dist(xy,(f["x"],f["y"]))+abs(radius-f["r"]))

def horizontal(shape, z, eps):
    return [f for f in shape.Faces() if f.geomType()=="PLANE" and
            max(abs(bbox(f)[k]-z) for k in (2,5))<eps]

def inspect(d, parts):
    """Return numeric inspection evidence, occurrence properties and pairwise interference results."""
    if set(parts)!=set(LEAVES):raise AssertionError("Occurrence inventory differs from the issue.")
    v, s, t, l, c, b, p = (d[k] for k in ("verification","seats","tray","locators","cradle","bolts","provisional"))
    delta=d["assembly"]["nominal_tray_delta"]
    if any(delta):raise ValueError("This inspection certifies the centered issue. Use the witness tool for pose changes.")
    eps=v["length_epsilon"]; z=s["plane_z"]
    checks, components, pairs=[],[],[]
    def check(key, observed, nominal, unit, method, tol=None):
        tol=eps if tol is None else tol
        passed=math.isfinite(observed) and abs(observed-nominal)<=tol
        checks.append(dict(check_id=key,observed=round(observed,10),target=round(nominal,10),unit=unit,
                           numerical_tolerance=tol,status="PASS" if passed else "FAIL",method=method))
        if not passed:raise AssertionError(f"{key}: observed {observed}, expected {nominal} ± {tol}")
    span=max(t["length"],c["opening"])*3
    for n in LEAVES:
        solid=parts[n];bounds=bbox(solid);vol=solid.Volume()
        if not (not solid.isNull() and solid.isValid() and len(solid.Solids())==1 and math.isfinite(vol)
                and vol>0 and all(math.isfinite(k) for k in bounds) and all(bounds[i+3]>bounds[i] for i in range(3))):
            raise AssertionError(f"Invalid B-rep or bounding box: {n}")
        components.append(dict(component=n,solids=len(solid.Solids()),valid=True,faces=len(solid.Faces()),volume_mm3=round(vol,8),
                               **{k:round(nm,8) for k,nm in zip(("xmin","ymin","zmin","xmax","ymax","zmax"),bounds)}))
    compound=cq.Compound.makeCompound(list(parts.values()))
    outer_y=c["opening"]/2+c["land_width"]
    outer_x=t["length"]/2+p["rail_end_extension"]
    expected=(-outer_x,-outer_y,z-p["rail_drop"],outer_x,outer_y,
              max(c["land_z"],z+max(t["rear_flange_t"],t["front_flange_t"])+b["envelope_d"]*p["head_h_to_shank"]))
    for label,actual,wanted in zip(("xmin","ymin","zmin","xmax","ymax","zmax"),bbox(compound),expected):
        check("ASM."+label,actual,wanted,"mm","Union envelope of 10 distinct occurrences")
    tray=parts["T-TR"];tray_cyl=cylinders(tray)
    check("TRAY.length",bbox(tray)[3]-bbox(tray)[0],t["length"],"mm","Opposed extreme faces")
    check("TRAY.width",bbox(tray)[4]-bbox(tray)[1],t["width"],"mm","Opposed extreme faces")
    def cyl_check(key,face,xy,diameter,extent):
        for name,val,ref in [("x",face["x"],xy[0]),("y",face["y"],xy[1]),("diameter",face["r"]*2,diameter)]:
            check(key+"."+name,val,ref,"mm","Analytic cylindrical surface")
        check(key+".axisZ",face["vertical"],1,"ratio","Absolute direction cosine of cylinder axis")
        check(key+".span",face["span"],extent,"rad","B-rep angular parameter range")
    pins=[]
    for i in (1,2):
        name=f"P{i}";proj=l[name]
        pin=pick(cylinders(parts["C-"+name]),proj,l["pin_d"]/2);pins.append(pin)
        cyl_check(name+".pin",pin,proj,l["pin_d"],2*math.pi)
    check("LOC.spacing",math.dist((pins[0]["x"],pins[0]["y"]),(pins[1]["x"],pins[1]["y"])),
          math.dist(l["P1"],l["P2"]),"mm","Distance between measured pin axes")
    hole=pick(tray_cyl,l["P1"],l["round_d"]/2)
    cyl_check("P1.hole",hole,l["P1"],l["round_d"],2*math.pi)
    check("P1.radial",hole["r"]-pins[0]["r"]-math.dist((hole["x"],hole["y"]),(pins[0]["x"],pins[0]["y"])),
          (l["round_d"]-l["pin_d"])/2,"mm","Measured concentric circle margin")
    slot_r=l["slot_w"]/2; pitch=l["slot_l"]-l["slot_w"];u=(math.cos(l["slot_angle_rad"]), math.sin(l["slot_angle_rad"]))
    cap=[]
    for sign in (-1,1):
        xy=tuple(a+sign*pitch/2*ax for a,ax in zip(l["P2"],u))
        end=pick(tray_cyl,xy,slot_r);cap.append(end)
        cyl_check("P2.cap"+str(sign),end,xy,l["slot_w"],math.pi)
    between=math.dist((cap[0]["x"],cap[0]["y"]),(cap[1]["x"],cap[1]["y"]))
    w=cap[0]["r"]+cap[1]["r"]
    check("P2.slot_width",w,l["slot_w"],"mm","Arc radii and inspection of straight sides")
    check("P2.overall",between+w,l["slot_l"],"mm","Arc-center distance plus two radii")
    check("P2.side_clearance",w/2-pins[1]["r"],(l["slot_w"]-l["pin_d"])/2,"mm","Perpendicular clearance at centered pin")
    check("P2.one_way_axial",(between+w)/2-pins[1]["r"],(l["slot_l"]-l["pin_d"])/2,"mm","Local capsule relief at zero side offset")
    for sign in (-1,1):
        mid=(l["P2"][0]-sign*u[1]*slot_r,l["P2"][1]+sign*u[0]*slot_r,z+t["front_flange_t"]/2)
        walls=[f for f in tray.Faces() if f.geomType()=="PLANE" and math.dist(f.Center().toTuple(),mid)<eps]
        check("P2.straight_wall_count"+str(sign),len(walls),1,"count","Planar face at predicted side midpoint",0)
        check("P2.straight_wall_area"+str(sign),walls[0].Area(),pitch*t["front_flange_t"],"mm²","Straight side face area",v["area_epsilon"])
    for i,guide in enumerate((hole,cap[0]),1):
        pin=pins[i-1]
        check(f"P{i}.overlap",min(pin["z1"],guide["z1"])-max(pin["z0"],guide["z0"]),l["engagement"],"mm","Intersection of actual barrel and aperture axial intervals")
    for i in (1,2,3):
        bid=f"B{i}";xy=s[f"S{i}"];fl=t["front_flange_t" if i==3 else "rear_flange_t"]
        beam=parts[BEAMS[1 if i==3 else 0]]
        bore=pick(tray_cyl,xy,b["bore_d"]/2)
        recv=pick(cylinders(beam),xy,b["bore_d"]/2)
        bolt=parts[f"B-{i}"];shank=pick(cylinders(bolt),xy,b["envelope_d"]/2)
        for role,face,dia in (("bore",bore,b["bore_d"]),("receiver_proxy",recv,b["bore_d"]),("shank",shank,b["envelope_d"])):
            cyl_check(bid+"."+role,face,xy,dia,2*math.pi)
        offset=math.dist((bore["x"],bore["y"]),(recv["x"],recv["y"]))
        check(bid+".receiver_offset",offset,0,"mm","XY centerline contrast")
        margin=bore["r"]-shank["r"]-math.dist((bore["x"],bore["y"]),(shank["x"],shank["y"]))
        check(bid+".clearance",margin,(b["bore_d"]-b["envelope_d"])/2,"mm","Minimum over parallel straight sections; centered pose")
        if margin+eps<d["requirements"]["bolt_min"]:raise AssertionError(bid+" requirement")
        check(bid+".through_depth",min(bore["z1"],shank["z1"])-max(bore["z0"],shank["z0"]),fl,"mm","Measured overlap of continuous cylindrical faces")
        pads=[f for f in horizontal(beam,z,eps) if math.dist(f.Center().toTuple()[:2],xy)<eps]
        check(f"S{i}.regions",len(pads),1,"count","Disconnected annular upper face at prescribed center",0)
        contact=sum(pads[0].intersect(f).Area() for f in horizontal(tray,z,eps))
        check(f"S{i}.contact",contact,math.pi/4*(p["seat_od"]**2-b["bore_d"]**2),"mm²","Coplanar face common with underside; provisional footprint",v["area_epsilon"])
        clamp=sum(a.intersect(k).Area() for a in horizontal(bolt,z+fl,eps) for k in horizontal(tray,z+fl,eps))
        check(bid+".bearing_contact",clamp,math.pi/4*((b["envelope_d"]*p["head_d_to_shank"])**2-b["bore_d"]**2),
              "mm²","Underhead face intersection with pierced flange; proxy",v["area_epsilon"])
    for station,m in d["inspection"].items():
        side=m["side"];rail=parts["C-RL" if side==1 else "C-RR"]
        point=(m["x"],0,m["gap_z"]);direction=(0,side,0)
        outer=max(rays(tray,point,direction,span,eps))
        inner=min(rays(rail,point,direction,span,eps))
        gap=inner-outer
        check(station+".gap",gap,(c["opening"]-t["width"])/2,"mm","Fixed project-X/Z lateral line intersections")
        heights=[max(rays(part,(m["x"],y,0),(0,0,1),span,eps)) for part,y in ((tray,m["tray_y"]),(rail,m["rail_y"]))]
        flush=heights[0]-heights[1]
        check(station+".flush",flush,z+t["rear_flange_t" if m["x"]<0 else "front_flange_t"]-c["land_z"],"mm","Two vertical lines, tray top minus rail top")
        for val,key in ((gap,"gap_limits"),(flush,"flush_limits")):
            lo,hi=d["requirements"][key]
            if not lo-eps<=val<=hi+eps:raise AssertionError(station+" "+key)
    contacts={frozenset((rail,beam)):"rail/member joint proxy" for rail in RAILS for beam in BEAMS}
    contacts.update({frozenset((beam,"T-TR")):"one or two annular seat patches" for beam in BEAMS})
    contacts.update({frozenset((bolt,"T-TR")):"underhead/flange proxy" for bolt in BOLTS})
    contacts.update({frozenset((f"C-P{i}",BEAMS[i-1])):"pin base/member proxy" for i in (1,2)})
    for a,bid in combinations(LEAVES,2):
        aa,bb=parts[a],parts[bid]
        interference=sum(abs(solid.Volume()) for solid in aa.intersect(bb).Solids())
        distance=aa.distance(bb);contact=contacts.get(frozenset((a,bid)))
        if interference>v["volume_epsilon"] or (distance<=eps)!=bool(contact):
            raise AssertionError(f"Unexpected interference/contact {a} {bid}: {interference} {distance}")
        pairs.append(dict(first=a,second=bid,common_volume_mm3=round(interference,10),minimum_distance_mm=round(distance,8),
                          expected_interface=contact or "separated",status="PASS"))
    return checks,components,pairs

def pose_witnesses(d):
    """Analytic seated in-plane offsets. Uses exact circular/capsule sections and fixed-X rail probes."""
    l,b,t,c=d["locators"],d["bolts"],d["tray"],d["cradle"];v=d["verification"]
    result=[]
    for tag,dx,yaw in (("center",0,0),("positive X",v["test_shift_x"],0),("negative X",-v["test_shift_x"],0),
                        ("positive yaw",0,v["test_yaw"]),("negative yaw",0,-v["test_yaw"])):
        co,si=math.cos(yaw),math.sin(yaw);p1=l["P1"]
        def inverse(pt):
            x=pt[0]-p1[0]-dx;y=pt[1]-p1[1]
            return p1[0]+co*x+si*y,p1[1]-si*x+co*y
        p1margin=(l["round_d"]-l["pin_d"])/2-math.dist(inverse(p1),p1)
        sx,sy=(a-bb for a,bb in zip(inverse(l["P2"]),l["P2"]))
        sc,ss=math.cos(l["slot_angle_rad"]),math.sin(l["slot_angle_rad"])
        axial,transverse=sx*sc+sy*ss,-sx*ss+sy*sc
        p2margin=(l["slot_w"]-l["pin_d"])/2-math.hypot(max(0,abs(axial)-(l["slot_l"]-l["slot_w"])/2),transverse)
        row=dict(pose=tag,shift_x_mm=dx,yaw_rad=yaw,P1_margin_mm=p1margin,P2_margin_mm=p2margin)
        for i in (1,2,3):
            xy=d["seats"][f"S{i}"];row[f"B{i}_mm"]=(b["bore_d"]-b["envelope_d"])/2-math.dist(xy,inverse(xy))
        for st,m in d["inspection"].items():
            sy0=m["side"]*t["width"]/2-p1[1]
            tray_y=p1[1]+math.tan(yaw)*(m["x"]-p1[0]-dx)+sy0/co
            row[st+"_gap_mm"]=c["opening"]/2-m["side"]*tray_y
        row["scope"]="Finite XY witness; no certification over the pose domain."
        result.append(row)
    return result
