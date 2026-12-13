"""Parametric AP242 configurations, control family ABC2D and proposal E, mm."""
import argparse
from pathlib import Path
import cadquery as cq
from WS13_Model import CAD, HALF_RUN, dump, require, sha
import assembly
from geometry_parameters import load, LEAVES, coords, parent_offsets
from step_exchange import write

def generate(out):
    parameters=load(CAD/"config/parameters.json")
    loc=parameters["locators"]["P1"]
    seat=parameters["seats"]["S3"]
    tx,ty=(a-b for a,b in zip(seat,loc))
    width=parameters["bolts"]["bore_d"]
    thickness=parameters["tray"]["front_flange_t"]
    for config,options,half in (("Round",["A","B","C2","D"],0.),("E",["E"],HALF_RUN)):
        dest=out/config
        dest.mkdir(parents=True,exist_ok=False)
        (dest/"components").mkdir()
        parts=assembly.local_parts(parameters)
        if half:
            # Recut only the tray after the receiver and all nominal parts exist.
            cutter=(cq.Workplane("XY",origin=(tx,ty,-1)).slot2D(width+2*half,width,0)
                    .extrude(thickness+2).val())
            new=parts["T-TR"].cut(cutter).clean()
            require(len(new.Solids())==1 and new.isValid(),"B3 recut invalid")
            parts["T-TR"]=new.Solids()[0]
        for name in LEAVES:
            part=parts[name]
            require(part.isValid() and len(part.Solids())==1,"Native solid "+name)
            write(dest/"components"/(name+".step"),name,part)
        tree=assembly.make_assembly(parameters,parts)
        filename="WS13_"+config+"_Assembly.step"
        write(dest/filename,"ASM",tree)
        # Update the issue identifier date only in the new STEP exports.
        for p in dest.rglob("*.step"):
            raw=p.read_bytes()
            require(raw.count(b"2026-12-11T00:00:00")==1,"STEP metadata")
            p.write_bytes(raw.replace(b"2026-12-11T00:00:00",b"2026-12-12T00:00:00"))
        placed=assembly.world_parts(parameters,parts)
        compound=cq.Compound.makeCompound([placed[k] for k in LEAVES])
        require(compound.exportStl(str(dest/filename.replace(".step",".stl")),tolerance=.06,
              angularTolerance=.12,relative=False,parallel=False),"STL failed")
        dump(dest/"configuration.json",dict(revision="0.1",applies_to=options,assembly=filename,
             length_unit="mm",frame="G",step_schema="AP242DIS",base_parameters_sha256=sha(CAD/"config/parameters.json"),
             tray_feature="TR-BORE-3",receiver="CR-REC-3",tray_local_xy=[tx,ty],global_xy=seat,
             receiver_proxy_diameter=width,width=width,overall=width+2*half,end_centres_half_pitch=half,
             direction=[1,0,0],depth=thickness,positions=coords(parameters),local_offsets=parent_offsets(parameters),
             native_volumes_mm3={k:parts[k].Volume() for k in LEAVES},
             exports={p.relative_to(dest).as_posix():sha(p) for p in sorted(dest.rglob("*")) if p.is_file()}))
        print(config,filename,sha(dest/filename))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",required=True,type=Path,help="Fresh directory for Round and E")
    generate(parser.parse_args().out.resolve())

