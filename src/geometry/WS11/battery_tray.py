"""Two functional end flanges, joined by provisional side strips. Local origin D|E|F."""
from bolt_interfaces import block, bore
from locators import cut_locators

def tray(d):
    t, s, v, l = (d[k] for k in ("tray","seats","provisional","locators"))
    length, width, z = t["length"], t["width"], s["plane_z"]
    band, strip = v["end_band_width"], v["side_strip_width"]
    tr, tf = t["rear_flange_t"], t["front_flange_t"]
    rear = block(-length/2,-width/2,z,band,width,tr)
    front = block(length/2-band,-width/2,z,band,width,tf)
    bridges=[block(-length/2+band,y,z,length-2*band,strip,min(tr,tf)) for y in (-width/2,width/2-strip)]
    shape = rear.fuse(front,*bridges).clean()
    for i in (1,2,3):
        shape = bore(shape,*s[f"S{i}"],z,tf if i==3 else tr,d["bolts"]["bore_d"])
    return cut_locators(shape,d).clean().translate((-l["P1"][0],-l["P1"][1],-z))
