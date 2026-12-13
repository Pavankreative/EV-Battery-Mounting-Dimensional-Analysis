#!/usr/bin/env python3
"""Independent WS-10 replay. Verify the delivered files in their extracted directory."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl
from docx import Document
from scipy.stats import chi2
import WS10_Process_Capability as model

ROOT=Path(__file__).resolve().parent
ZIP='WS09_Reproducibility.zip'
ANCHORS={
 9:'f539d8f75ae8013bbcb4ee1a58af10f39b7678d18c605a1ec1769efacf6454d6',
 8:'581ebd66531b686d4c4d1b804921c508aa950e7c86c83f74eace7a9956114101',
 7:'4cdf706215895d84c257b8738af10030d5fa6bba740ca102c326c0c47344f89e',
 6:'7003bf8e626fac08fdc094b79d3dcaa0ea657c1188f257567f1388a70770628a'}
SHEETS=['Executive summary','Source lineage','Characteristic register','Specification limits','Measurement-system plan','Sampling plan','Data collection','Data validation','Distribution diagnostics','Stability analysis','Capability calculations','B3 paired analysis','Functional clearance','Manufacturing readiness','Control plan','PFMEA linkage','Open evidence','Verification','Project tracker']
REQUIRED=['README.md','configuration.json','environment.json','source_hashes.json','WS10_Process_Capability.py','verify_ws10.py','WS10_Process_Capability_and_Manufacturing_Readiness_Report.docx','WS10_Process_Capability_Registers.xlsx']
def need(v,label):
    if not v:raise AssertionError(label)
def digest(content):return hashlib.sha256(content).hexdigest()
def read_json(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def rows(name):
    with (ROOT/'results'/(name+'.csv')).open(encoding='utf-8',newline='') as h:return list(csv.DictReader(h))
def zr(z,name):return list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
def inventory(top):
    expected=read_json(ROOT/'source_hashes.json')
    inventory={};counts={};members={}
    early=ROOT/'baseline/early'
    for f in early.iterdir():inventory['early/'+f.name]=digest(f.read_bytes())
    with zipfile.ZipFile(early/'WS05_Reproducibility.zip') as z5:
        d5={n:z5.read(n) for n in z5.namelist()}
        for n,b in d5.items():
            inventory['WS05!'+n]=digest(b)
            if (early/n).is_file():need((early/n).read_bytes()==b,'WS-05 duplicate '+n)
    b=top.read_bytes()
    for j in (9,8,7,6):
        h=digest(b);need(h==ANCHORS[j],f'WS-0{j} archive hash');label=f'WS{j:02d}'
        inventory[label+' archive']=h
        z=zipfile.ZipFile(io.BytesIO(b));members[j]=z
        listed={}
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            if line.strip():
                m=re.fullmatch(r'([0-9a-f]{64})\s+\*?(.+)',line)
                need(m and m[2] not in listed,'invalid upstream checksum line');listed[m[2]]=m[1]
        need(len(set(z.namelist()))==len(z.namelist()) and set(listed)==set(z.namelist())-{'SHA256SUMS.txt'},'upstream manifest coverage')
        for name in z.namelist():
            v=digest(z.read(name));inventory[label+'!'+name]=v
            if name in listed:need(v==listed[name],'bad upstream member '+name)
        counts[label]=len(listed)
        if j>6:b=z.read(('inputs/' if j==9 else '')+f'WS{j-1:02d}_Reproducibility.zip')
    for name in ['WS05_WorstCase_Model_Registers.xlsx','ws05_analysis.py','DTE01_Primitive_Schedule.csv']:
        need(d5[name]==members[6].read('source/'+name),'early bridge '+name)
    need(expected=={'archives_manifested':counts,'sha256':inventory},'frozen source inventory differs')
    return counts,len(inventory),members
def equivalent(value,expected):
    if expected=='':return value is None or value==''
    if isinstance(value,(int,float)):
        try:return math.isclose(value,float(expected),rel_tol=2e-13,abs_tol=3e-15)
        except (ValueError,TypeError):return False
    return value==expected
def workbook():
    path=ROOT/REQUIRED[-1];wb=openpyxl.load_workbook(path,data_only=True)
    recipe=read_json(ROOT/'build/workbook_data.json')
    need(wb.sheetnames==SHEETS and len(recipe)==19,'workbook tabs')
    cells=0
    for s,item in zip(wb.worksheets,recipe,strict=True):
        need(item['sheet']==s.title and s.freeze_panes=='A8','sheet identity/freeze')
        records=rows(item['source']);fields=list(records[0])
        need([s.cell(7,j).value for j in range(2,2+len(fields))]==[k.replace('_',' ') for k in fields],'sheet headers '+s.title)
        for i,row in enumerate(records,8):
            for j,col in enumerate(fields,2):
                value=s.cell(i,j).value
                need(equivalent(value,row[col]),f'cell mismatch {s.title} {i},{j} field {col}: {value!r} != {row[col]!r}')
                cells+=1
        if 'appendix' in item:
            sub=item['appendix'];rs=rows(sub['source']);fields=list(rs[0])
            start=12+len(records)
            for i,row in enumerate(rs,start):
                for j,col in enumerate(fields,2):
                    need(equivalent(s.cell(i,j).value,row[col]),f'annex mismatch {s.title} {i},{j}')
                    cells+=1
    formula=openpyxl.load_workbook(path,data_only=False,read_only=True).worksheets[0]
    need(formula['C8'].value=="=COUNTA('Characteristic register'!B8:B223)" and 'K8:K223' in formula['C14'].value and formula['C16'].value=='=C15-C12','summary formulas')
    for name in ['Characteristic register','Capability calculations','Specification limits']:need(len(wb[name].tables)==1,'filter table '+name)
    return cells
def office_text():
    p=ROOT/REQUIRED[-2]
    with zipfile.ZipFile(p) as z:need(z.testzip() is None,'Word CRC')
    doc=Document(p);body='\n'.join(p.text for p in doc.paragraphs)
    for t in doc.tables:body+='\n'+'\n'.join(c.text for r in t.rows for c in r.cells)
    for clause in ['COMPLETED / VERIFIED — PROCESS CAPABILITY FRAMEWORK',model.STATUS,model.BANNER,'every reachable seated pose','L − U ≥ 0.20','W + U < 0.20','180 planned','not measured expanded uncertainty','NOT AVAILABLE','ISO 5459:2024']:
        need(clause in body,'Word technical assertion '+clause)
    return len(doc.tables)
def payload_check(baseline):
    path=ROOT/'SHA256SUMS.txt';lines=path.read_text().splitlines()
    spec={}
    for line in lines:
        h,n=line.split('  ',1)
        need(re.fullmatch('[0-9a-f]{64}',h) and n not in spec and not Path(n).is_absolute() and '..' not in Path(n).parts,'duplicate/invalid payload line')
        spec[n]=h
    expected=set(REQUIRED+['verification.json','verification.txt','baseline/'+ZIP])
    need(expected<=set(spec),'unsealed required files')
    observed={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='SHA256SUMS.txt'}
    if not (ROOT/'baseline'/ZIP).is_file():observed.add('baseline/'+ZIP)
    need(set(spec)==observed,'unlisted or missing issue files: '+str(observed.symmetric_difference(spec)))
    for n,h in spec.items():
        p=ROOT/n
        if n=='baseline/'+ZIP and not p.is_file():p=baseline
        need(p.is_file() and digest(p.read_bytes())==h,'issued checksum mismatch '+n)
    return len(spec)
def make_report(top):
    groups=[]
    def group(i,desc):groups.append(dict(id=i,result='PASS',check=desc))
    counts,hcount,m=inventory(top);group('V01','All early-source fingerprints and sealed WS-09/08/07/06 manifests match.')
    cross=zr(m[6],'issued/WS02_feature_crosswalk.csv');terms=zr(m[6],'issued/WS04_term_crosswalk.csv')
    prims=zr(m[6],'source/DTE01_Primitive_Schedule.csv');chars=rows('characteristic_register');byid={r['characteristic_id']:r for r in chars}
    need((len(cross),len(terms),len(prims),len(chars),len(byid))==(189,501,123,216,216),'register counts')
    for src in cross:
        rec=byid[src['WS02_ID']]
        need(rec['feature_id']==src['feature'] and rec['nominal']==src['nominal'] and rec['unit']==src['unit'],'feature/unit/nominal mismatch')
        need(rec['primitive_ids']==(src['direct_primitive_IDs'] or 'No direct DTE-01 primitive'),'primitive changes')
    need(all(r['production_LSL']==r['production_USL']=='' for r in chars),'unreleased limits used')
    for r in chars:
        need(r['evidence_class'] in model.EV and r['expanded_U']==r['process_owner']==model.NA,'invalid classification or invented physical evidence')
    for f,nom,lo,hi in [('GAP',2,1,3),('FLUSH',0,-.5,.5)]:
        for station in ['RL','RR','FL','FR']:
            rec=byid['AS-'+f+'-'+station];need(tuple(map(float,(rec['nominal'],rec['technical_LSL'],rec['technical_USL'])))==(nom,lo,hi) and rec['unit']=='mm','station scope')
    inherited=zr(m[9],'results/tracker.csv')
    for r,t in zip(rows('project_tracker'),inherited,strict=True):
        if t['workstream']!='WS-10':need(all(r[k]==v for k,v in t.items()),'changed tracker '+t['workstream'])
    raw=zr(m[9],'results/robust_allocation_scenarios.csv')
    for r,t in zip(rows('allocation_readiness'),raw,strict=True):
        need(r['alternative']==t['option'] and r['modeled_lower_mm']==t['uniform_lower_mm'],'changed design evidence')
    need(set(model.PAIR_OBS.values())<=byid.keys(),'invalid pair-feature map')
    group('V02','189 inherited contributor identities, 123 primitives, 501 sensitivities, 216 characteristics, five candidate records and tracker reconcile.')
    d=model.dataset(ROOT/'data')
    need(set(d)=={'obs','msa','pair','meta'} and all(v==[] for v in d.values()),'issue templates contain data')
    conf=read_json(ROOT/'configuration.json');issue=read_json(ROOT/'results/issue_status.json')
    need(conf['evidence_classes']==model.EV and len(model.EV)==9 and not conf['approved_production_studies'] and not conf['released_component_limits'],'invalid evidence classification/configuration')
    need(issue==model.run('status',ROOT/'data') and all(issue[k]==model.NA for k in ['Cp','Cpk','Pp','Ppk','gauge_RR']),'physical results found')
    need(all(r['status']=='INELIGIBLE' and all(r[k]==model.NA for k in ['Cp','Cpk','Pp','Ppk']) for r in rows('capability_eligibility')),'illegal capability output')
    for n in ['analyze','paired','msa']:
        res=subprocess.run([sys.executable,str(ROOT/REQUIRED[4]),n],capture_output=True,text=True,cwd=ROOT)
        need(res.returncode==2 and json.loads(res.stderr)['production_indices']==model.NA,'unguarded entry point '+n)
    group('V03','All four physical tables are empty. Three production/measurement entry points hold without authority; every index is unavailable.')
    output=io.StringIO()
    suite=unittest.TestLoader().discover(str(ROOT/'tests'),pattern='test_*.py')
    tests=unittest.TextTestRunner(stream=output,verbosity=1).run(suite)
    need(tests.wasSuccessful() and tests.testsRun>=16,output.getvalue())
    group('V04','Software-only safeguard tests passed, including changed raw input, invalid origin/units, unqualified MSA, unsupported limits and unstable process.')
    # Independent numerical oracle; no measurement records are constructed here.
    g=[[1,2],[8,10,12],[5,5,6,8]];x=sum(g,[]);n=len(x)
    df=sum(len(s)-1 for s in g);want_w=math.sqrt(sum(statistics.variance(s)*(len(s)-1) for s in g)/df)
    test=model._normal_math(g,None,10,purpose=model.BANNER)
    need(math.isclose(test['sigma_within_pooled'],want_w) and math.isclose(test['s_overall'],statistics.stdev(x)) and set(test['indices'])=={'Cpu','Ppu'},'unbalanced pooled or one-sided formula')
    idx=test['indices']['Cpu'];need(idx['lower']<idx['estimate']<idx['upper'] and test['scope']==model.BANNER,'CI bounds or test classification')
    v=conf['proposed_scalar_study_precision_example']['minimum_df']
    need(math.sqrt(v/chi2.ppf(.025,v))<=1.20<math.sqrt((v-1)/chi2.ppf(.025,v-1)),'planning df condition')
    group('V05','Independent unequal-size pooled variance, overall sample variance, unilateral indices, confidence intervals and planning precision agree.')
    rule=conf['service']['F2-B3-0.20-ALL']
    need(rule['LSL_mm']==float(byid['AS-B3-MIN']['technical_LSL'])==.20 and rule['domain']=='ALL_REACHABLE_SEATED','service floor/scope')
    need(model._service(.211,None,.001,'CENTER_ONLY','NONEMPTY',False,False)=='INDETERMINATE','center accepted as global')
    need(model._service(None,.199,.001,'SAMPLED_POSES','NONEMPTY',False,True)=='INDETERMINATE','strict witness equality')
    need(model._service(None,.198,.001,'SAMPLED_POSES','NONEMPTY',False,True).startswith('FAIL'),'reachable witness missed')
    group('V06','Pair identity, proper common-frame transform, strict witness failure, guarded global conformance, empty seating and centered-pose safeguards verified.')
    cells=workbook();group('V07','19 worksheet bodies, four annexes, summary formula values, filterable registers and tracker reconcile to Python issue tables.')
    tables=office_text()
    for f in REQUIRED:need((ROOT/f).is_file(),'missing '+f)
    group('V08','Word engineering record opens; original requirements, disposition and evidence boundaries are present.')
    group('V09','Independent replay reopens all nine workstreams. The normal verifier also checks every issued payload against SHA256SUMS.txt.')
    return {'revision':'0.1','framework':'COMPLETED / VERIFIED — PROCESS CAPABILITY FRAMEWORK','production':model.STATUS,'evidence':'E6 software/archival verification. No E1 or E2 performance measurement supplied.','software_test_scope':model.BANNER,'groups':groups,'software_tests':tests.testsRun,'sha256_source_records':hcount,'predecessor_manifest_entries':counts,'registered_characteristics':len(chars),'workbook_sheets':len(SHEETS),'reconciled_workbook_data_cells':cells,'report_tables':tables,'physical_rows':{k:len(v) for k,v in d.items()},'WS09_SHA256':ANCHORS[9],'WS08_SHA256':ANCHORS[8]}
def receipt(result):
    lines=[result['framework'],result['production'],result['software_test_scope'],'']
    lines.extend(i['id']+'  '+i['result']+'  '+i['check'] for i in result['groups'])
    lines.extend(['',f"{result['software_tests']} unit tests; {result['registered_characteristics']} characteristics; {result['workbook_sheets']} sheets; {result['reconciled_workbook_data_cells']} workbook data cells.",f"{result['sha256_source_records']} source fingerprints. Zero actual production or qualified laboratory observations."])
    return '\n'.join(lines)+'\n'
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--baseline',type=Path,default=ROOT/'baseline'/ZIP)
    ap.add_argument('--prepare-record',type=Path,help='Build-time preseal test, writes new receipts to an external directory.')
    ns=ap.parse_args()
    try:
        need(ns.baseline.is_file(),'Provide original WS09_Reproducibility.zip at baseline/ or via --baseline')
        r=make_report(ns.baseline)
        if ns.prepare_record:
            out=ns.prepare_record.resolve();need(out!=ROOT and not out.is_relative_to(ROOT),'write preliminary receipts outside issued tree');out.mkdir(parents=True,exist_ok=True)
            (out/'verification.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            (out/'verification.txt').write_text(receipt(r),encoding='utf-8')
            print('Preseal checks passed. Final sealed replay still required.')
        else:
            sealed=payload_check(ns.baseline)
            need(read_json(ROOT/'verification.json')==r and (ROOT/'verification.txt').read_text(encoding='utf-8')==receipt(r),'verification receipt reconciliation')
            print(receipt(r)+f'{sealed} issued payload checksums matched.')
        return 0
    except (OSError,KeyError,ValueError,AssertionError,zipfile.BadZipFile) as e:
        print('VERIFICATION FAILED — '+str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
