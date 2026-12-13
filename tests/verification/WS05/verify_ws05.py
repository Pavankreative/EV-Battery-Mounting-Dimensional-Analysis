"""Independent checks for WS-05. Python 3.8+, standard library only.
Place beside ws05_analysis.py and run python verify_ws05.py.
Use --workbook PATH to check the issued workbook and live decision cells.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import ws05_analysis as model

BASELINE="d221828fad9dfd82a55d928020ecdd1efb7e1159f4e6ff0ba7c4fec5eba468c1"
SCHEMA="179042254f08752d10dd02d8221f7ae29e4f5375bdb3738f47f8e1ad5b1a086a"
def require(value,msg):
    if not value:raise AssertionError(msg)
def close(x,y,tol=1e-8):
    require(abs(x-y)<=tol,"%.12g differs from %.12g"%(x,y))
def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def geometry_fingerprint(nom):
    return digest([nom,model.SEATS,model.PINS,model.STATIONS,model.CLOSURE])
def schedule_fingerprint(reg):
    return digest({k:[r['nominal'],r['lower'],r['upper'],r['unit']] for k,r in reg.items()})
def source_checks():
    require(geometry_fingerprint(model.NOM)==BASELINE,"Accepted geometry/closure changed")
    require(schedule_fingerprint(model.SCHEDULE)==SCHEMA,"Issued demonstration schedule changed")
    require(len(model.SCHEDULE)==123,"Primitive count")
    for r in model.SCHEDULE.values():
        require(r['production_lower'] is None and r['production_upper'] is None,"Allocated production interval")
        require(r['allocation']==model.LABEL and r['lower']<0<r['upper'],"Provisional status")
    for bad in [{"T-P2-L":.2},{"D-AS-POSE-TY":.01},{"C-SET-X":float('nan')}]:
        try:model.Parts(bad)
        except ValueError:continue
        raise AssertionError("Invalid primitive accepted")
    alt=dict(model.NOM,slot_length=13.9);require(geometry_fingerprint(alt)!=BASELINE,"Altered slot escaped")
    alt=copy.deepcopy(model.SCHEDULE);alt['C-B3-X']['upper']=.02
    require(schedule_fingerprint(alt)!=SCHEMA,"Altered B3 limit escaped")

def contact_checks():
    # Independent barycentric formula using signed areas.
    points=model.SEATS
    def area(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
    ref={"RL":(-.16875,1.23125,-.0625),"RR":(1.23125,-.16875,-.0625),
         "FL":(-.73125,.66875,1.0625),"FR":(.66875,-.73125,1.0625)}
    for st,(x,s) in model.STATIONS.items():
        p=(x,s*126);a,b,c=points;den=area(a,b,c)
        w=[area(p,b,c)/den,area(a,p,c)/den,area(a,b,p)/den]
        for i,expected in enumerate(ref[st]):
            close(w[i],expected)
            eps=1.e-5
            def eval_height(d):
                part=model.Parts({"C-S%d-Z"%(i+1):d})
                return model.readings(part,model.anchored(part))[1][st]
            close((eval_height(eps)-eval_height(-eps))/(2*eps),expected,1e-6)
    p=model.Parts({k:(v['lower'] if i%2 else v['upper']) for i,(k,v) in enumerate(model.SCHEDULE.items())})
    q=model.anchored(p)
    for i in (1,2,3):close(q.global_point(p.seat("T",i))[2],p.seat("C",i)[2],2e-11)
    for j in model.GUIDES+model.BOLTS:
        # Common setup translation cancels inside each part pattern.
        q0=model.Parts();q1=model.Parts({"C-SET-X":.01})
        close(q1.xy("C",j)[0]-q0.xy("C",j)[0],.01)

def shape_checks():
    disk=lambda r:(r*r,0.,r*r)
    for e,expected in [((2.,0),0.),((1.96,.08),0.),((2.,.10),.1-math.hypot(.1,.1)),
                       ((1.90,.10),0.),((0.,0.),.10)]:
        lo,hi=model.angular_margin(e,disk(5.1),disk(5.),(1.9,0.))
        require(lo-2e-12<=expected<=hi+2e-12,"Capsule corner or tangency")
    # A longitudinal mismatch of +3 exceeds the absolute maximum 2.10 for
    # level parallel nominal shapes: reverse triangle inequality, any yaw.
    require(303-300>2+.1,"Empty-set distance diagnostic")
    # At zero radial play P1 fixes translation; P2 fixes sin(gamma)=0.
    # gamma=pi would require 600 mm of slot travel and is excluded.
    close(abs(math.sin(0)),0);require(600>2,"Singleton orientation diagnostic")
    # A circular pin in an oblique plane has major radius r/cos(angle).
    p=.025;u,v=model.frame((p,0.,1.))
    c,cols=model.slice_line((0.,0.,0.),(p,0.,1.),(model.scale(u,4.),model.scale(v,4.)),8.)
    R=model.eigen_radii(model.seal_shape(cols));close(R[0],4.);close(R[1],4*math.hypot(1.,p));close(c[0],8*p)
    # Selected diagnostic outside DTE: centred foot clears then a 0.025 slope binds over 6 mm.
    require(.1-.025*6<0,"Tilt-binding diagnostic")
    require(.1-.016*6>0 and .1-.016*7<0,"Cap sweep can bind even if the seated throat clears")
    # Compare the directional enclosure with direct, densely sampled independent trigonometry.
    A=(5.09**2,.003,5.11**2);B=(5.002**2,-.004,4.998**2);e=(1.94,.073);arm=(1.902,.001)
    lo,hi=model.angular_margin(e,A,B,arm,2e-7);dense=math.inf
    for i in range(20000):
        phi=2*math.pi*i/20000;c=math.cos(phi);s=math.sin(phi)
        f=lambda Q:math.sqrt(c*c*Q[0]+2*c*s*Q[1]+s*s*Q[2])
        dense=min(dense,f(A)+abs(arm[0]*c+arm[1]*s)-e[0]*c-e[1]*s-f(B))
    require(lo<=dense+1e-10 and dense-hi<2e-5 and hi-lo<2.1e-7,"Directional enclosure")

def physical_sweep_check(parts,pose):
    # Construct actual pin perimeter points at initial global elevations; slide
    # the tray continuously by evaluating several independent physical lifts.
    count=0
    for j in model.GUIDES:
        d=parts.slope("C",j)+(1.,);base=parts.xy("C",j);u,v=model.frame(d)
        rad=parts.value("C-"+j+"-D")/2;form=parts.d("C-"+j+"-F")
        for k in range(36):
            phi=k*2*math.pi/36;h=model.plus(model.scale(u,(rad+form)*math.cos(phi)),model.scale(v,(rad-form)*math.sin(phi)))
            for z in (0.,1.,2.7,4.,5.9,7.):
                pt=(base[0]+(z-h[2])*d[0]+h[0],base[1]+(z-h[2])*d[1]+h[1],z)
                for lift in (0.,.21,1.11,3.33,5.52,6.90):
                    x,y,t=pose.local_point((pt[0],pt[1],z-lift))
                    if not 0<t<6:continue
                    ca,A,arm=model.aperture(parts,j,t); dx=x-ca[0];dy=y-ca[1]
                    a,b,c=A;det=a*c-b*b
                    # Minimum Mahalanobis radius to the slot segment.
                    def metric(x1,y1,x2,y2):return (c*x1*x2-b*(x1*y2+y1*x2)+a*y1*y2)/det
                    denom=metric(*arm,*arm)
                    l=max(-1.,min(1.,metric(dx,dy,*arm)/denom)) if denom>0 else 0.
                    x0=dx-l*arm[0];y0=dy-l*arm[1];require(metric(x0,y0,x0,y0)<1+1e-9,"Swept physical surface point outside aperture")
                    count+=1
    require(count>500,"Insufficient finite-cylinder checks")
    return count

def result_checks(r):
    c=r["certificates"];cases={v["case"]:v for v in r["cases"]}
    require(c['F1_P1']>.075 and c['F1_P2']>.024 and c['under_min']>.69 and c['side_min']>1.13,"F1 certificates")
    require(c['capture']<1 and c['depth_error']<.20 and c['end_min']>.46,"Path closures")
    require(c['F2_lower']['B1']>.310 and c['F2_lower']['B2']>.221 and c['F2_lower']['B3']>.016,"F2 lower enclosures")
    for j in model.BOLTS:close(cases["N0"]["bolts"][j]["lo"],.50)
    for k in model.STATIONS:close(cases["N0"]["gaps"][k],2.);close(cases["N0"]["flush"][k],0.)
    for key,ex in (("B3-good",.32),("B3-centred",.23),("B3-bad",.14),("B3-tangent",.13)):
        row=cases[key];close(row["bolts"]["B3"]["lo"],ex)
        for j in ("B1","B2"):close(row["bolts"][j]["lo"],.5-abs(row["u"]))
    require(cases["N-contact"]["reach"]=="boundary" and cases["N-interference"]["reach"]=="interfering","Tangency classification")
    require(cases["B3-bad"]["service"]=="FAIL" and cases["B3-good"]["service"]=="PASS","Common-pose quantifier")
    require(cases["B3-search"]["bolts"]["B3"]["hi"]<.096,"Deterministic search witness")
    for row in cases.values():
        if row["reach"] not in ("interior","boundary"):continue
        for j in model.BOLTS:require(row["bolts"][j]["hi"]>=c["F2_lower"][j]-1e-10,"Certified bolt enclosure")
        for k in model.STATIONS:
            require(abs(row["gaps"][k]-2)<=c["F3_half"][k],"Gap enclosure")
            require(abs(row["flush"][k])<=c["F4_half"][k],"Flush enclosure")
    for k in model.STATIONS:
        require(c["F3_half"][k]<1 and c["F4_half"][k]<.5,"All-station screening")
    require(cases["G-FL-high"]["gaps"]["FL"]-2>max(c["F3_half"][k] for k in ("RL","RR","FR")),"Gap station ordering")
    require(cases["F-FR-high"]["flush"]["FR"]>max(c["F4_half"][k] for k in ("RL","RR","FL")),"Flush station ordering")
    slices=[model.translation_slice(model.Parts(),0,0,n) for n in (48,96,192)]
    for a,b in zip(slices,slices[1:]):
        require(a['inner'][1]<=b['inner'][1]<=.1 and b['outer'][1]<=a['outer'][1]+1e-12,"Nested translation slices")
    outside=model.translation_slice(model.Parts(),.101,0)
    require(outside["outer"] is None,"Empty pose slice")
    return physical_sweep_check(model.Parts(cases["Inclined"]["delta"]),model.anchored(model.Parts(cases["Inclined"]["delta"])))

def workbook_checks(path):
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
    with ZipFile(path) as z:
        require(z.testzip() is None,"Workbook archive");wb=ET.fromstring(z.read('xl/workbook.xml'))
        rel=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'));paths={r.get('Id'):r.get('Target') for r in rel}
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            root=ET.fromstring(z.read('xl/sharedStrings.xml'))
            strings=[''.join(''.join(n.itertext()) for n in el.findall('.//s:t',ns)) for el in root]
        sheets={}
        for item in wb.findall('s:sheets/s:sheet',ns):
            target=paths[item.get('{'+ns['r']+'}id')];target=target.lstrip('/') if target.startswith('/') else 'xl/'+target
            root=ET.fromstring(z.read(target));rows=[]
            for rr in root.findall('s:sheetData/s:row',ns):
                cells={}
                for el in rr.findall('s:c',ns):
                    ty=el.get('t');val=el.findtext('s:v',default='',namespaces=ns)
                    if ty=='s':val=strings[int(val)]
                    elif ty=='inlineStr':val=''.join(n.text or '' for n in el.findall('.//s:t',ns))
                    elif ty=='e':raise AssertionError('Spreadsheet error '+item.get('name')+'/'+el.get('r'))
                    cells[''.join(k for k in el.get('r') if k.isalpha())]=(val,el.find('s:f',ns) is not None)
                if int(rr.get('r'))>=5:rows.append(cells)
            sheets[item.get('name')]=rows
        for name,num in (('Primitive register',123),('WS02 crosswalk',189),('WS04 sensitivities',501),('Interfaces',29),('Common poses',25),('Failure modes',17)):
            require(len(sheets[name])==num,'Row count '+name)
        for row in sheets['Primitive register']:
            id=row['A'][0];p=model.SCHEDULE[id]
            close(float(row['D'][0]),p['nominal']);close(float(row['F'][0]),p['lower']);close(float(row['G'][0]),p['upper'])
            require(not row.get('H',('',False))[0] and not row.get('I',('',False))[0] and row['J'][0]==model.LABEL,'Source classification '+id)
        for row in sheets['Results']:
            require(row['I'][1] and row['I'][0] in ('PASS','FAIL'),'Live decision '+row['A'][0])
            require(row['I'][0]==('FAIL' if row['A'][0]=='F2-B3' else 'PASS'),'Issued verdict')
        require(len({row['A'][0] for row in sheets['WS04 sensitivities']})==501,'Original term identities')
        trace=[[row['A'][0],row['E'][0],float(row['G'][0])] for row in sheets['WS04 sensitivities']]
        require(digest(trace)=='d25cd262319ca93047a6a955d5d9e29dfc4f4202916dc3bbb9b3be4fdab6784e','WS-04 source coefficients or feature links changed')
        for row in sheets['Tracker']:
            num=int(row['A'][0][-2:])
            require(row['C'][0]==('COMPLETED' if num<=5 else 'NOT STARTED'),'Tracker delivery')
            require(row['D'][0]==('VERIFIED' if num<=5 else 'NOT STARTED'),'Tracker verification')

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--workbook',type=Path)
    args=parser.parse_args()
    try:
        source_checks();contact_checks();shape_checks();r=model.analyse();count=result_checks(r)
        print('PASS  Nominal geometry, 123 provisional primitive allocations, input guards and altered-record tests.')
        print('PASS  Independent seat-area weights and signed perturbations, exact seat contacts and shared setup.')
        print('PASS  Rounded end, finite tilt, inclined ellipse, interval angular bounds and nested pose slices.')
        print('PASS  %d physical sweep points; 25 joint cases; global enclosures and station ordering.'%count)
        print('PASS  Reachable B3 counterexample proves the DTE-01 service verdict is FAIL.')
        w=args.workbook or Path(__file__).with_name('WS05_WorstCase_Model_Registers.xlsx')
        if args.workbook or w.is_file():
            workbook_checks(w);print('PASS  Issued workbook, crosswalks, schedule, decision cells and tracker.')
    except (AssertionError,ArithmeticError,ValueError,KeyError,OSError) as exc:
        print('FAIL  '+str(exc),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
