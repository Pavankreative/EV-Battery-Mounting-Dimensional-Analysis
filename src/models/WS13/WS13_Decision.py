"""Apply the project's primary B3 clearance objective after checking other functions.
Selection concerns digital design development. Production authority remains open."""
import argparse
from pathlib import Path
import json
import statistics
from WS13_Model import ROOT, CODES, REQUIRED, require, rows, save, dump

def decide(models,cad,simulation,out):
    limits=json.loads((models/"enclosure.json").read_text())["shared"]
    controls=rows(models/"alternatives.csv")
    measurements=json.loads((cad/"checks.json").read_text())
    trials=rows(simulation/"trials.csv")
    scenarios=rows(simulation/"transfer.csv")
    stress=next(r for r in scenarios if float(r["transfer_mm"])==.012)
    report=json.loads((simulation/"replay.json").read_text())
    require(len(trials)==10000 and tuple(r["option"] for r in controls)==CODES,"Incomplete study")
    require(min(limits["F1_P1"],limits["F1_P2"],limits["side_min"],limits["end_min"],limits["under_min"])>0
            and limits["capture"]<=1 and max(limits["F3_half"].values())<=1 and
            max(limits["F4_half"].values())<=.5,"Shared functions")
    table=[]
    for r in controls:
        k=r["option"]
        c=measurements["E" if k=="E" else "Round"]
        require(c["solid_count"]==10 and c["pairs"]==45 and c["sweep_obstacles"]==6,"CAD gate")
        bound=float(r["bound_mm"])
        system=min(bound,limits["F2_lower"]["B1"],limits["F2_lower"]["B2"])
        passed=report["options"][k]["passed"]
        values=[float(t[k+"_L"]) for t in trials]
        require(system>=REQUIRED and passed==len(trials) and min(values)>=bound-1e-10,"Service gate "+k)
        table.append(dict(option=k,b3_floor=bound,bolt_set_floor=system,stress_12um=float(stress[k]),
            smallest_pair_floor=min(values),median_pair_floor=statistics.median(values),
            synthetic_pass=passed,nominal_head_area=c["head_mm2"],nominal_seat_area=c["seat_mm2"],
            service="Matched set only" if k=="D" else "Independent replacement concept",
            production="OPEN",structural="OPEN"))
    # No weighted score. Rank feasible options by primary certified B3 floor.
    ranked=sorted(table,key=lambda r:r["b3_floor"],reverse=True)
    require(ranked[0]["b3_floor"]>ranked[1]["b3_floor"],"No unique primary leader")
    winner=ranked[0]["option"]
    comparisons=[]
    for k in CODES:
        if k==winner:
            continue
        delta_min=[float(r[winner+"_pose_lo"])-float(r[k+"_pose_hi"]) for r in trials]
        delta_max=[float(r[winner+"_pose_hi"])-float(r[k+"_pose_lo"]) for r in trials]
        win=sum(d>0 for d in delta_min)
        loss=sum(d<0 for d in delta_max)
        comparisons.append(dict(leader=winner,other=k,better=win,worse=loss,overlap=len(trials)-win-loss,
            median_low_mm=statistics.median(delta_min),median_high_mm=statistics.median(delta_max),
            worst_lower_mm=min(delta_min)))
    footprint={}
    for key in ("head_mm2","seat_mm2"):
        old=measurements["Round"][key]
        new=measurements["E"][key]
        footprint[key]=dict(area_loss=old-new,fraction_loss=1-new/old,equal_load_average_ratio=old/new)
    export=dict(priority="Maximise conditional B3 lower bound after shared digital gates",
        next_digital_candidate=winner,round_fallback=next(x["option"] for x in ranked if x["option"]!="E"),
        next_gate="Profile containment, simulator transfer, fastener and support validation before release",
        production_selection="OPEN",structural_validation="NOT ESTABLISHED",footprints=footprint,
        nominal_ligament_mm={"interior_window":160-130-4.77,"outer_end":200-160-4.77})
    save(out/"decision.csv",table)
    save(out/"paired_witness.csv",comparisons)
    dump(out/"selection.json",export)
    print("Conditional digital leader",winner,"| profile, joint and production approval OPEN")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    decide(ROOT/"mathematical_models",ROOT/"verification/geometry",ROOT/"simulations",a.out)

