"""Continuous vertical entry for the centered, prismatic WS11 issue, bolts omitted."""
import cadquery as cq
from geometry_checks import bbox, horizontal
from geometry_parameters import LEAVES

def sweep(d,parts):
    tray=parts["T-TR"]
    v=d["verification"]
    under=horizontal(tray,d["seats"]["plane_z"],v["length_epsilon"])
    if len(under)!=1:
        raise ValueError("The analytic entry proof requires a single planar underside.")
    face=under[0]
    def prism(height):
        return cq.Solid.extrudeLinear(face.outerWire(),face.innerWires(),cq.Vector(0,0,height))
    zmin,zmax=bbox(tray)[2::3]
    thickness=zmax-zmin
    ref=prism(thickness)
    def volume(shape):
        return sum(abs(s.Volume()) for s in shape.Solids())
    if volume(ref.cut(tray))+volume(tray.cut(ref)) > v["volume_epsilon"]:
        raise ValueError("Tray section changes along Z. A constant-section entry proof cannot be used.")
    fixed=[k for k in LEAVES if k.startswith("C-")]
    # At the starting pose even the tray underside is one flange thickness above the highest fixture.
    lift=max(bbox(parts[k])[5] for k in fixed)-zmin+thickness
    swept=prism(thickness+lift)
    rows=[]
    for part in fixed:
        body=parts[part]
        common=volume(swept.intersect(body))
        dist=swept.distance(body)
        if common>v["volume_epsilon"] or ((dist<=v["length_epsilon"])!=part.startswith("C-XM")):
            raise ValueError(f"Unexpected entry collision at {part}")
        rows.append(dict(obstacle=part,lift_mm=round(lift,8),common_volume_mm3=round(common,10),
                         min_distance_mm=round(dist,10),status="PASS",
                         contact="Seated endpoint only" if part.startswith("C-XM") else "Clear"))
    return rows
