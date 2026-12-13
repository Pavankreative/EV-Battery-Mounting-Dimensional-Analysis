"""Convergence and stress scenarios. No fitting, no new probability law."""
import sys
from pathlib import Path
import math
import argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from WS13_Model import (TRANSFER, REQUIRED, CODES, YAW, ARM, HALF_RUN, ws9, geom, designs,
                        lower, dump, save, require)
def run(out):
    b,study=designs()
    grid=[]
    for n in (128,256,512,1024):
        row=ws9.uniform(geom,bands=n,slabs=3*n//8)
        grid.append(dict(bands=n,slabs=row["lateral_slabs"],tiles=row["active_tiles"],guide=row["guide_motion"],
            **{k:lower(row,v["debit"],TRANSFER) for k,v in study.items()}))
    require(all(a["guide"]>=z["guide"]-1e-12 for a,z in zip(grid,grid[1:])),"Refinement ordering")
    save(out/"partition.csv",grid)
    stress=[]
    for v in (0.,.007,.010,.012,.015,.025,.05,.062):
        stress.append(dict(transfer_mm=v,**{k:lower(b,o["debit"],v) for k,o in study.items()}))
    save(out/"transfer.csv",stress)
    root=b["available"]-b["clock_C"]-b["clock_T"]-TRANSFER-YAW*ARM
    minimum=HALF_RUN-math.sqrt(root**2-.012**2)
    # A reachable comparison with requested service orientation. This zero-yaw
    # subcase uses a circular shank and parallel tray surfaces at both endpoints.
    witness=[]
    for code in ("Legacy",*CODES):
        adverse={"Legacy":.27,"A":.062,"B":.063,"C2":.063,"D":.063,"E":.27}[code]
        half=HALF_RUN if code=="E" else 0
        witness.append(dict(option=code,p1_shift_x=.090,relative_x=-adverse,half_run=half,
                      clearance=.50-max(0,adverse+.090-half),P1=.010,P2=.100))
    save(out/"reachable_x_case.csv",witness)
    dump(out/"sensitivity.json",dict(sufficient_aligned_half_run_mm=minimum,threshold_mm=REQUIRED,
        partial_transfer=-1/b["kmax"],partial_independent_zone_diameter=-.5/b["kmax"],
        convergence_delta_mm=grid[-1]["E"]-grid[1]["E"],
        stress_definition="All other inputs fixed. Negative margin means proof lost, not a demonstrated failure."))
    print("PASS | grids and stress cases",grid[-1],"minimum aligned half-run",minimum)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    run(p.parse_args().out)

