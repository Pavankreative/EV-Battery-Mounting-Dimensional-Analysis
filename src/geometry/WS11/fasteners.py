"""Receiver-guided working shank and simplified bearing head; no modelled threads."""
from bolt_interfaces import cylinder

def bolt(d,index):
    diameter=d["bolts"]["envelope_d"]
    length=d["tray"]["front_flange_t" if index==3 else "rear_flange_t"]
    v=d["provisional"]
    return cylinder(0,0,0,length,diameter).fuse(cylinder(0,0,length,diameter*v["head_h_to_shank"],
                                                         diameter*v["head_d_to_shank"])).clean()
