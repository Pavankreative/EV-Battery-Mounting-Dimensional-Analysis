"""Manufacturing occurrences in the centered seated configuration. No CAD mates."""
import cadquery as cq
from geometry_parameters import GROUPS, LEAVES, PARENTS, BOLTS, coords, parent_offsets
from cradle import rail, crossmember
from locators import pin
from fasteners import bolt
from battery_tray import tray

def local_parts(d):
    parts={"C-RL":rail(d),"C-RR":rail(d),"C-XM-R":crossmember(d,True),"C-XM-F":crossmember(d,False),
           "C-P1":pin(d),"C-P2":pin(d),"T-TR":tray(d),**{name:bolt(d,i) for i,name in enumerate(BOLTS,1)}}
    for name, shape in parts.items():
        if len(shape.Solids()) != 1:
            raise ValueError(f"{name} must contain one connected solid")
    return {name:shape.Solids()[0] for name,shape in parts.items()}

def rgb(name):
    if name.startswith("B-"): return (.72,.76,.78)
    if name in ("C-P1","C-P2"):return (.90,.58,.21)
    if name=="T-TR":return (.29,.57,.72)
    if name.startswith("C-XM"):return (.21,.47,.46)
    return (.22,.31,.38)

def world_parts(d, parts):
    locations=coords(d)
    return {n:s.translate(locations[n]) for n,s in parts.items()}

def make_assembly(d,parts):
    offsets=parent_offsets(d)
    groups={n:cq.Assembly(name=n) for n in GROUPS}
    for name in LEAVES:
        groups[PARENTS[name]].add(parts[name],name=name,color=cq.Color(*rgb(name)),loc=cq.Location(offsets[name]))
    for name in reversed(GROUPS[1:]):
        groups[PARENTS[name]].add(groups[name],name=name,loc=cq.Location(offsets[name]))
    return groups["ASM"]
