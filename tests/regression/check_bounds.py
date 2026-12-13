"""Independent Stage 2 check. Does not use WS13_Model or WS09_Budget."""
import csv
import json
import math
import sys
from decimal import Decimal,localcontext
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"source_audit"))
from WS13_Stage1_Verification import clearance, check, close

def run(out):
    files={}
    for key in ("05","06","09","11"):
        where=root/"baseline/sources"/key
        files[key]={p.relative_to(where).as_posix():p.read_bytes()
                    for p in where.rglob("*") if p.is_file()}
    with localcontext() as ctx:
        ctx.prec=44
        ref=clearance(files)
    with (out/"alternatives.csv").open(encoding="utf8") as f:
        rows={r["option"]:r for r in csv.DictReader(f)}
    check(set(rows)==set(("A","B","C2","D","E")),"Codes")
    errors={}
    for code in ("A","B","C2","D"):
        errors[code]=abs(float(rows[code]["bound_mm"])-float(ref["options"][code]["lower"]))
        check(errors[code]<5e-12,code)
    # Convex distance to a segment reaches its box maximum at a vertex.
    e=rows["E"]
    run_length=(float(e["overall"])-float(e["width"]))/2
    close(run_length,.27,"E run")
    corners=[(a-b,c-d) for a in (-.135,.135) for b in (-.135,.135)
             for c in (-.006,.006) for d in (-.006,.006)]
    residual=max(math.dist((x,y),(min(run_length,max(-run_length,x)),0)) for x,y in corners)
    # Use the larger tangent-angle product in the issued convention.
    effective=residual+.136*.000821
    independent=.2+(float(ref["available"])-float(ref["clock"])-.007-effective)/float(ref["inputs"]["kmax"])
    close(independent,e["bound_mm"],"E")
    errors["E"]=abs(independent-float(e["bound_mm"]))
    close(float(e["area_removed_mm2"]),2*run_length*9,"section")
    close(float(e["volume_removed_mm3"]),2*run_length*9*8,"volume")
    check(float(ref["ws05_witness"])<.2 and float(ref["c_upper"])<.2,"Controls")
    return dict(independent_max_absolute_error_mm=max(errors.values()),corner_residual_mm=residual,
        guide_by_clipped_arc_mm={k:float(v) for k,v in ref["arc"].items()},
        strict_legacy_mm=float(ref["ws05_witness"]),negative_C_upper_mm=float(ref["c_upper"]))

if __name__=="__main__":
    print(json.dumps(run(root/"mathematical_models"),indent=2))

