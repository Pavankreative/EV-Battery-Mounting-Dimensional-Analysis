"""Emit a blank operator sheet. Check coverage separately from execution."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from WS13_Model import ROOT,require,rows,sha,save

def template():
    items=[]
    for case in ("Round","E"):
        cad=ROOT/"parametric_cad"/case/("WS13_"+case+"_Assembly.step")
        for measure,unit,target in [("solid_count","count",10),("tree_nodes","count",13),("pins_pitch","mm",300),
            ("B3_X_span","mm",9.54 if case=="E" else 9.),("B3_Y_span","mm",9),("B3_receiver","mm",9),
            ("B3_shank","mm",8),("B3_minimum","mm",.50),("B3_engagement","mm",8),
            ("interfering_pairs","count",0)]+[(k+"-"+s,"mm",2 if k=="GAP" else 0)
                                               for k in ("GAP","FLUSH") for s in ("RL","RR","FL","FR")]:
            for repeat in (1,2,3):
                items.append(dict(config=case,expected_sha256=sha(cad),characteristic=measure,unit=unit,
                  nominal_target=target,repeat=repeat,status="PENDING",operator="",date="",build="",file_sha256="",
                  translation_log="",frame="",units_checked="",entities="",point_1="",point_2="",reading="",
                  displayed_precision="",evidence_path="",evidence_sha256="",comment=""))
    return items

def check():
    records=rows(ROOT/"nx_verification/operator_template.csv")
    expected=[{k:str(v) for k,v in r.items()} for r in template()]
    require(records==expected and len(records)==108,"NX template")
    guide=(ROOT/"WS13_NX_Manual_Verification.md").read_text(encoding="utf-8")
    for token in ("Round","E","45","Z = 4","126s","136s","PENDING","Measure","16, 8, 6","SHA256"):
        require(token in guide,token)
    return len(records)

if __name__=="__main__":
    if "--create" in sys.argv:
        target=ROOT/"nx_verification/operator_template.csv"
        require(not target.exists(),"Refusing to overwrite existing template")
        save(target,template())
    print("PASS | blank NX rows",check(),"| manual execution PENDING")

