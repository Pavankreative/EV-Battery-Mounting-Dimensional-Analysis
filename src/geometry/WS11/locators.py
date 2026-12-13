"""Cylindrical working barrels and the tray's longitudinal capsule."""
import math
import cadquery as cq
from bolt_interfaces import cylinder, bore

def pin(d):
    base = d["provisional"]["beam_recess"]
    return cylinder(0,0,-base,base+d["locators"]["engagement"],d["locators"]["pin_d"])

def cut_locators(shape,d):
    l, t, z = d["locators"], d["tray"], d["seats"]["plane_z"]
    shape = bore(shape,*l["P1"],z,t["rear_flange_t"],l["round_d"])
    cutter = (cq.Workplane("XY",origin=(0,0,z)).center(*l["P2"])
              .slot2D(l["slot_l"],l["slot_w"],math.degrees(l["slot_angle_rad"]))
              .extrude(t["front_flange_t"]).val())
    return shape.cut(cutter)
