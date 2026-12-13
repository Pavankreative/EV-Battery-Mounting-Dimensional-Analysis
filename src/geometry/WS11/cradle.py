"""Rails and crossmember/seat units in separate component coordinate systems."""
from bolt_interfaces import block, cylinder, bore

def rail(d):
    t, c, v, s = (d[k] for k in ("tray","cradle","provisional","seats"))
    span = t["length"] + 2*v["rail_end_extension"]
    bottom = -v["rail_drop"]
    height = c["land_z"] - s["plane_z"] - bottom
    return block(-span/2,-c["land_width"]/2,bottom,span,c["land_width"],height)

def crossmember(d, rear):
    s, c, v = d["seats"], d["cradle"], d["provisional"]
    stations = ("S1","S2") if rear else ("S3",)
    xref = s[stations[0]][0]
    w, depth, recess = v["beam_width"], v["rail_drop"], v["beam_recess"]
    shape = block(-w/2,-c["opening"]/2,-depth,w,c["opening"],depth-recess)
    for name in stations:
        x,y = s[name]
        shape = shape.fuse(cylinder(x-xref,y,-recess,recess,v["seat_od"]))
        shape = bore(shape,x-xref,y,-depth,depth,d["bolts"]["bore_d"])
    return shape.clean()
