"""Read the archived STEP with XDE. Compare against the independently issued model.
No calls to the WS13 generator. The volume control uses the exact swept area."""
import argparse
from itertools import combinations
import json
import math
from pathlib import Path
import struct
import cadquery as cq
from WS13_Model import CAD, sha, save, dump, require
from geometry_checks import rays, bbox, horizontal, cylinders, inspect
from geometry_parameters import load, LEAVES
from entry_check import sweep
from step_exchange import read, ASSEMBLY_FILE

def common(a,b):
    return sum(abs(s.Volume()) for s in a.intersect(b).Solids())

def compare(a,b,reason,tol=1e-6):
    require(math.isfinite(a) and abs(a-b)<=tol,f"{reason} | {a} vs {b}")

def verify(source,out):
    d=load(CAD/"config/parameters.json")
    original,issued=read(CAD/"models"/ASSEMBLY_FILE)
    _,_,baseline_pairs=inspect(d,issued)
    require(len(original)==13 and len(issued)==10,"Issued structure")
    expected={frozenset((r["first"],r["second"])):r["expected_interface"]!="separated" for r in baseline_pairs}
    results={}
    for case in ("Round","E"):
        path=source/case
        info=json.loads((path/"configuration.json").read_text())
        slot=case=="E"
        half=.27 if slot else 0.
        area=9*2*half
        name="WS13_"+case+"_Assembly"
        require(info["applies_to"]==(["E"] if slot else ["A","B","C2","D"]),"Configuration")
        require(info["base_parameters_sha256"]==sha(CAD/"config/parameters.json"),"Baseline parameters")
        for f,h in info["exports"].items():
            require(sha(path/f)==h,f)
        tree,parts=read(path/(name+".step"))
        require(tree.keys()==original.keys() and parts.keys()==issued.keys(),"Component set")
        frames=[]
        for key,(parent,local,world) in tree.items():
            require(parent==original[key][0],"Parent")
            for matrix,ref in zip((local,world),original[key][1:]):
                for a,b in zip(matrix,ref):
                    for x,y in zip(a,b):
                        compare(x,y,key+" transform",1e-9)
            frames.append(dict(node=key,parent=parent,world_x=world[0][3],world_y=world[1][3],
                               world_z=world[2][3],all_24_terms="PASS"))
        save(out/case/"frames.csv",frames)
        components=[]
        for key,solid in parts.items():
            nodes,piece=read(path/"components"/(key+".step"))
            require(set(nodes)=={key} and piece[key].isValid() and solid.isValid(),"Part "+key)
            offset=[r[3] for r in tree[key][2]]
            placed=piece[key].translate(offset)
            compare(placed.Volume(),solid.Volume(),key+" local volume")
            compare(common(placed,solid),solid.Volume(),key+" component spatial common")
            compare(info["native_volumes_mm3"][key],solid.Volume(),key+" native")
            loss=issued[key].Volume()-solid.Volume()
            compare(loss,8*area if key=="T-TR" else 0,key+" volume loss")
            compare(common(issued[key],solid),solid.Volume(),key+" material added")
            components.append(dict(component=key,mm3=solid.Volume(),delta_mm3=-loss,component_and_occurrence="PASS"))
        save(out/case/"components.csv",components)
        if not slot:
            checks=inspect(d,parts)[0]
            save(out/case/"control_reinspection.csv",checks)
        compound=cq.Compound.makeCompound(list(parts.values()))
        for a,b in zip(bbox(compound),(-210,-144,-16,210,144,12)):
            compare(a,b,"Envelope")
        mesh=(path/(name+".stl")).read_bytes()
        facets=struct.unpack_from("<I",mesh,80)[0]
        require(facets>0 and len(mesh)==84+50*facets,"Mesh length")
        contacts=[]
        for a,b in combinations(LEAVES,2):
            overlap=common(parts[a],parts[b])
            separate=parts[a].distance(parts[b])
            require(overlap<=1e-6 and (separate<=1e-6)==expected[frozenset((a,b))],"Interference "+a+" "+b)
            contacts.append(dict(a=a,b=b,volume_mm3=overlap,separation_mm=separate,
                                 expected_touch=expected[frozenset((a,b))],result="PASS"))
        save(out/case/"pairs.csv",contacts)
        entry=sweep(d,parts)
        save(out/case/"entry.csv",entry)
        tray,beam,bolt=parts["T-TR"],parts["C-XM-F"],parts["B-3"]
        ends=sorted((c for c in cylinders(tray) if abs(c["y"])<.01),key=lambda c:c["x"])
        require(len(ends)==1+int(slot),"B3 ends")
        for c,x in zip(ends,([159.73,160.27] if slot else [160.])):
            for a,b in zip((c["x"],c["y"],c["r"],c["span"],c["vertical"],c["z0"],c["z1"]),
                            (x,0,4.5,math.pi if slot else 2*math.pi,1,0,8)):
                compare(a,b,"B3 face")
        for body,r in ((beam,4.5),(bolt,4.)):
            require(any(max(abs(c[k]-v) for k,v in zip(("r","x","y","vertical","span"),(r,160,0,1,2*math.pi)))<1e-6
                        for c in cylinders(body)),"Receiver or shank")
        def hits(obj,point,axis,reach=900):
            return rays(obj,point,axis,reach,1e-6)
        values={}
        for z in (.01,4,7.99):
            for axis,ray,rad in (("X",(1,0,0),4.5+half),("Y",(0,1,0),4.5)):
                hit=hits(tray,(160,0,z),ray,10)
                require(len(hit)==2,"Cross section")
                compare(hit[0],-rad,axis)
                compare(hit[1],rad,axis)
                values[f"span_{axis}_z{z}"]=hit[1]-hit[0]
        for station,m in d["inspection"].items():
            x,side=m["x"],m["side"]
            rail=parts["C-RL" if side==1 else "C-RR"]
            line=(x,0,4),(0,side,0)
            values["gap_"+station]=min(hits(rail,*line))-max(hits(tray,*line))
            values["flush_"+station]=max(hits(tray,(x,126*side,0),(0,0,1)))-max(hits(rail,(x,136*side,0),(0,0,1)))
            compare(values["gap_"+station],2,station)
            compare(values["flush_"+station],0,station)
        for body,z,radius,key in ((beam,0,11,"seat_mm2"),(bolt,8,8,"head_mm2")):
            measured=sum(a.intersect(b).Area() for a in horizontal(body,z,1e-6) for b in horizontal(tray,z,1e-6))
            compare(measured,math.pi*(radius**2-4.5**2)-area,key,1e-5)
            values[key]=measured
        results[case]=dict(source=sha(path/(name+".step")),nodes=len(tree),solid_count=len(parts),
             components_checked=len(components),pairs=len(contacts),sweep_obstacles=len(entry),lift=entry[0]["lift_mm"],
             contact_pairs=sum(expected.values()),facets=facets,nominal_clearance_mm=values["span_Y_z4"]/2-4,
             **values)
    dump(out/"checks.json",results)
    print("PASS | Round and E AP242 | 26 nodes, 20 positioned solids, 90 pairs, 12 swept obstacles, 16 stations")
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cad",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    verify(a.cad,a.out)

