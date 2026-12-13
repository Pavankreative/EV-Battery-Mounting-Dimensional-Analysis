"""Read-only WS-13 integrity gate. --full regenerates numerics and CAD in temporary storage."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from importlib.metadata import version

ROOT=Path(__file__).resolve().parent
MANIFEST="WS13_SHA256SUMS.txt"
sys.dont_write_bytecode=True

def expect(ok,what):
    if not ok:
        raise RuntimeError(what)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def json_data(p):
    return json.loads(p.read_text(encoding="utf-8"))

def ledger(root):
    entries={}
    for line in (root/MANIFEST).read_text(encoding="utf-8").splitlines():
        sha,name=line.split("  ",1)
        entry=root/name
        expect(name not in entries and not entry.is_symlink() and root.resolve() in entry.resolve().parents,
               "Unsafe or duplicate record "+name)
        expect(len(sha)==64 and entry.is_file() and digest(entry)==sha,"Payload mismatch "+name)
        entries[name]=sha
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and
            not ({".work","__pycache__",".git"} & set(p.relative_to(root).parts)) and p!=root/MANIFEST}
    expect(actual==set(entries),"Inventory mismatch "+str(actual.symmetric_difference(entries)))
    previous=None
    checks=sorted((root/"verification").glob("stage[2-8].json"))
    expect(len(checks)>=5,"Missing stage record")
    for index,p in enumerate(checks,2):
        stage=json_data(p)
        expect(index==stage["stage"] and previous==stage["previous_stage_sha256"],"Stage chain")
        expect(all(entries[k]==v for k,v in stage["sha256"].items()),"Stage files")
        previous=digest(p)
    return len(entries),len(checks)

def command(*args):
    result=subprocess.run([sys.executable,"-B","-X","utf8",*map(str,args)],cwd=ROOT,
               capture_output=True,encoding="utf-8",env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    if result.returncode:
        raise RuntimeError(" ".join(map(str,args))+"\n"+result.stderr[-2400:]+"\n"+result.stdout[-1000:])
    if args[0]=="-m":
        tests=[s.split(" ")[0] for s in result.stderr.splitlines() if s.startswith("test_") and s.endswith("... ok")]
        expect(len(tests)==10,"Regression count")
        return tests
    return result.stdout.strip()

def inspect_export(root,case):
    return json_data(root/case/"configuration.json")

def verify(all_steps,workers):
    count,stages=ledger(ROOT)
    sys.path[:0]=[str(ROOT/"tests"),str(ROOT/"nx_verification")]
    import check_bounds,check_population,protocol
    from WS13_Model import validate
    result=dict(status="PASS",scope="Digital analytic, synthetic and exchanged CAD only",
         payload=count,stage_snapshots=stages,manifest_sha256=digest(ROOT/MANIFEST),sources=validate(),
         python=platform.python_version(),platform=platform.system(),
         versions={n:version(n) for n in ("cadquery","cadquery-ocp","vtk","numpy","scipy")},
         native_NX="PENDING",physical="NOT ESTABLISHED",git="BLOCKED")
    print("PASS | payload, source ledger and stage record chain",count,flush=True)
    result["analytic"]=check_bounds.run(ROOT/"mathematical_models")
    result["population"]=check_population.run(ROOT/"simulations")
    result["operator_template_rows"]=protocol.check()
    result["regression"]=command("-m","unittest","discover","-s","tests","-v") or "PASS"
    result["office_containers"]=[]
    for p in sorted(ROOT.rglob("*")):
        if p.suffix.lower() in (".docx",".xlsx") and ".work" not in p.relative_to(ROOT).parts:
            with ZipFile(p) as z:
                expect(z.testzip() is None,"Office contents "+p.name)
                expect(("word/document.xml" if p.suffix==".docx" else "xl/workbook.xml") in z.namelist(),p.name)
            result["office_containers"].append(p.relative_to(ROOT).as_posix())
    expect(len(result["office_containers"])>=3,"Missing original Office inputs")
    print("PASS | regression, independent clearance and probe checks, blank NX template",flush=True)
    with tempfile.TemporaryDirectory(prefix="w13_") as tmp:
        scratch=Path(tmp)
        geom=scratch/"issued"
        cad=ROOT/"parametric_cad"
        result["issued_check"]=command("WS13_Geometry_Verification.py","--cad",cad,"--out",geom)
        print(result["issued_check"],flush=True)
        def compare(expected,other):
            for case in ("Round","E"):
                a,b=expected[case],other[case]
                for k in a:
                    if k not in ("source","facets"):
                        expect(abs(a[k]-b[k])<=1e-5,case+" "+k)
        controls=json_data(ROOT/"verification/geometry/checks.json")
        compare(controls,json_data(geom/"checks.json"))
        if all_steps:
            models,sim,newcad,newcheck,verdict=(scratch/n for n in ("models","sim","cad","new","decision"))
            command("WS13_Model.py","--out",models)
            command("mathematical_models/robustness.py","--out",sim)
            command("WS13_Parametric_CAD_Generator.py","--out",newcad)
            command("WS13_Geometry_Verification.py","--cad",newcad,"--out",newcheck)
            compare(controls,json_data(newcheck/"checks.json"))
            result["regenerated_vs_issued"]={}
            for case in ("Round","E"):
                a=inspect_export(cad,case)["exports"]
                b=inspect_export(newcad,case)["exports"]
                expect(a.keys()==b.keys(),"CAD file set")
                result["regenerated_vs_issued"][case]=dict(geometry="PASS",
                   files=len(a),byte_matches=sum(a[k]==b[k] for k in a),differences=[k for k in a if a[k]!=b[k]])
            print("PASS | regenerated AP242 assemblies and part files",flush=True)
            command("WS13_Statistical_Comparison.py","--workers",workers,"--out",sim)
            command("WS13_Decision.py","--out",verdict)
            identical=[]
            for folder,name in ((models,"mathematical_models"),(sim,"simulations"),(verdict,"registers")):
                for p in sorted(folder.iterdir()):
                    dest=ROOT/name/p.name
                    expect(p.read_bytes()==dest.read_bytes(),"Nonidentical computed record "+name+"/"+p.name)
                    identical.append(name+"/"+p.name)
            expect(len(identical)>=15,"Missing outputs")
            result["identical_numerical_exports"]=identical
            print("PASS | regenerated matched synthetic panel and byte-checked",len(identical),"outputs",flush=True)
    expect(ledger(ROOT)==(count,stages),"Input change during verification")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true")
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--receipt",type=Path)
    opt=p.parse_args()
    if opt.receipt:
        dest=opt.receipt.resolve()
        expect(ROOT not in dest.parents and not dest.exists(),"Write a fresh receipt outside the sealed tree")
    info=verify(opt.full,opt.workers)
    info["mode"]="FULL" if opt.full else "CHECK"
    payload=json.dumps(info,indent=2,allow_nan=False)
    if opt.receipt:
        dest.write_text(payload+"\n",encoding="utf-8")
    print("PASS |",info["mode"],"WS-13 digital verification")

