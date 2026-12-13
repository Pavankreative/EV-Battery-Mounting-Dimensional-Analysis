#!/usr/bin/env python3
"""WS-10 0.1: physical-evidence gates, statistical kernels and B3 decision rules."""
import argparse
import csv
import inspect
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy import special, stats

ROOT = Path(__file__).resolve().parent
NA = 'NOT AVAILABLE'
STATUS = 'PRODUCTION CAPABILITY STATUS: NOT ESTABLISHED'
BANNER = 'SYNTHETIC DEMONSTRATION — NOT PRODUCTION DATA — NOT A CAPABILITY RESULT.'
EV = dict(zip(('E1','E2','E3','E4','E5','E6','E7','E8','E9'),(
    'Actual measured production data','Qualified laboratory measurement','Published or manufacturer-supplied specification',
    'Engineering drawing requirement','Synthetic STS-01 model data','Analytical calculation','Assumption',
    'Proposed future measurement','Unresolved evidence')))
SCHEMAS = {
'production_measurement_template': 'observation_id characteristic_id part_serial component frame_id process_record_id subgroup_id sequence measurement_utc value unit resolution expanded_U coverage_factor instrument_id calibration_id msa_id raw_record_ref evidence_class',
'paired_B3_measurement_template': 'pair_id cradle_serial tray_serial hardware_serial cradle_process_id tray_process_id hardware_process_id assembly_process_id cradle_x_obs cradle_y_obs cradle_sx_obs cradle_sy_obs tray_x_obs tray_y_obs tray_sx_obs tray_sy_obs bore_size_obs bore_form_obs depth_obs shank_obs eccentricity_obs locator_record_ref seat_record_ref transfer_record_ref contour_record_ref reachable_set_ref evaluator_validation_ref certificate_ref witness_ref service_rule_id lower_mm witness_upper_mm expanded_U_mm coverage_factor pose_domain seating_state global_certified witness_reachable evidence_class',
'MSA_collection_template':'reading_id study_id characteristic_id part_serial paired_serial operator_id setup_id fixture_id remount_id repeat_id mandrel_id orientation_id timestamp_utc instrument_id calibration_id resolution unit value reference_value raw_record_ref evidence_class',
'process_metadata_template':'process_record_id part_serial component operation_id machine_id fixture_id tool_id supplier_id site_id material_id batch_id production_utc shift_id operator_id setup_id tool_life_state maintenance_state temperature_C environment_ref measurement_instrument_id calibration_id datum_simulator_id drawing_revision process_revision sampling_frame_id selection_ref',
}
SCHEMAS = {k:v.split() for k,v in SCHEMAS.items()}
M_KEYS=dict(zip(('obs','pair','msa','meta'),SCHEMAS))
class Hold(ValueError):
    """Evidence or model does not qualify for the requested interpretation."""

def require(ok, msg):
    if not ok:
        raise Hold(msg)

def num(v,label='value'):
    try:
        x=float(v)
    except (TypeError,ValueError):
        raise Hold(label+' must be numeric') from None
    require(math.isfinite(x),label+' must be finite')
    return x

def read_rows(path, fields=None):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames),'missing or duplicate CSV headers')
        if fields:
            require(reader.fieldnames==fields, 'schema mismatch: '+Path(path).name)
        rows=list(reader)
        require(all(None not in r and None not in r.values() for r in rows),'malformed CSV record')
        return rows

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def stamp(value):
    try:
        t=datetime.fromisoformat(value.replace('Z','+00:00'))
        require(t.tzinfo is not None,'timestamp needs timezone')
        return t
    except ValueError:
        raise Hold('invalid timestamp: '+value) from None

def unique(rows,key):
    d={r[key]:r for r in rows}
    require(len(d)==len(rows) and '' not in d,'duplicate/missing '+key)
    return d

def complete(row,keys):
    require(all(str(row.get(k,'')).strip() not in ('','None',NA,'TBD') for k in keys),'missing field in '+str(row.get('observation_id',row.get('pair_id','record'))))

def write_templates(where):
    p=Path(where);p.mkdir(exist_ok=True,parents=True)
    for k,cols in SCHEMAS.items():
        dest=p/(k+'.csv')
        if dest.exists():
            require(read_rows(dest,cols)==[], 'refusing to overwrite populated template')
        else:
            with dest.open('x',newline='') as h:csv.writer(h).writerow(cols)

def dataset(path):
    return {key:read_rows(Path(path)/(v+'.csv'),SCHEMAS[v]) for key,v in M_KEYS.items()}

def approval(path,pin,data_dir,mode):
    require(path and pin,'independently approved study manifest and pinned SHA-256 required')
    require(sha(path)==pin,'approval fingerprint mismatch')
    a=json.loads(Path(path).read_text())
    complete(a,['study_id','approver','scope_revision','population','signed_authority_ref'])
    require(a.get('source_class') in ({'E1','E2'} if mode=='msa' else {'E1'}) and a.get('status')=='APPROVED','authorized physical provenance required')
    reviews={'analyze':['sampling_approved','stability_reviewed','distribution_reviewed','outliers_investigated','uncertainty_reviewed','metadata_reviewed'],'msa':['metadata_reviewed'],'paired':['metadata_reviewed','uncertainty_reviewed']}[mode]
    for key in reviews:
        require(a.get(key) is True,'open review: '+key)
    base=Path(data_dir).resolve()
    expected={n+'.csv' for n in SCHEMAS}
    require(set(a.get('inputs',{}))==expected,'four input tables must be bound')
    require(not set(a['inputs']).intersection(a.get('evidence_files',{})),'duplicate input and evidence paths')
    for name,h in {**a['inputs'],**a.get('evidence_files',{})}.items():
        target=(base/name).resolve()
        require(target.is_relative_to(base) and target.is_file() and re.fullmatch('[0-9a-f]{64}',h) and sha(target)==h,'missing/altered input: '+name)
    require(a['signed_authority_ref'] in a.get('evidence_files',{}),'external quality authority record missing')
    # The quality owner controls the external pin. A source-record label by itself cannot authorize data.
    source_inventory=json.loads((ROOT/'source_hashes.json').read_text())['sha256']
    a['_known_model_hashes']=set(source_inventory.values())
    return a

def physical_record(ref,a,kind,serial,char):
    evidence_file(ref,a)
    entry=a.get('raw_sources',{}).get(ref,{})
    require(entry.get('evidence_class')==kind and entry.get('acquisition')=='physical instrument' and entry.get('source_system'),'unverified physical acquisition provenance')
    require(serial in entry.get('part_serials',[]) and char in entry.get('characteristics',[]),'raw record does not identify the measured part/characteristic')
    require(a.get('evidence_files',{}).get(ref) not in a.get('_known_model_hashes',set()),'predecessor study file cannot be a new physical instrument record')

def evidence_file(ref,a):
    require(ref in a.get('evidence_files',{}),'missing approved source record: '+ref)

def validate(d,a):
    chars=unique(read_rows(ROOT/'results/characteristic_register.csv'),'characteristic_id')
    meta=unique(d['meta'],'process_record_id')
    for r in meta.values():
        complete(r,r);stamp(r['production_utc']);num(r['temperature_C'])
        for field in ['selection_ref','environment_ref']:evidence_file(r[field],a)
    obs=unique(d['obs'],'observation_id')
    seen=set()
    for r in obs.values():
        complete(r,r)
        require(r['evidence_class'] in EV and r['evidence_class']=='E1','production table requires E1; simulation and laboratory rows ineligible')
        c=chars.get(r['characteristic_id'])
        require(c and c['unit']==r['unit'] and c['component']==r['component'],'unknown characteristic, component or wrong unit')
        require(r['process_record_id'] in meta,'process record missing')
        m=meta[r['process_record_id']]
        require(r['part_serial']==m['part_serial'] and r['component']==m['component'],'component genealogy mismatch')
        require(stamp(r['measurement_utc'])>=stamp(m['production_utc']),'measurement preceding production')
        require(r['instrument_id']==m['measurement_instrument_id'] and r['calibration_id']==m['calibration_id'],'instrument/calibration mismatch')
        require(r['msa_id'] in a.get('systems',{}),'unqualified measurement system')
        q=a['systems'][r['msa_id']]
        complete(q,['certificate_ref','calibration_ref','uncertainty_ref','valid_from','valid_to','calibration_id','instrument_id','frame_id','max_U','max_resolution','unit'])
        for key in ['certificate_ref','calibration_ref','uncertainty_ref']:evidence_file(q[key],a)
        require(q.get('qualified') is True and r['characteristic_id'] in q['characteristics'] and q['unit']==r['unit'],'MSA scope mismatch')
        require(all(q[k]==r[k] for k in ['instrument_id','calibration_id','frame_id']),'MSA equipment or reference frame mismatch')
        require(stamp(q['valid_from'])<=stamp(r['measurement_utc'])<=stamp(q['valid_to']),'outside qualified time window')
        require(0<num(r['resolution'])<=num(q['max_resolution']) and 0<num(r['expanded_U'])<=num(q['max_U']) and num(r['coverage_factor'])>=1,'uncertainty or resolution gate')
        physical_record(r['raw_record_ref'],a,'E1',r['part_serial'],r['characteristic_id'])
        key=(r['characteristic_id'],r['part_serial'])
        require(key not in seen,'duplicate serial for characteristic; put repeats in MSA table')
        seen.add(key);num(r['value'])
    return chars,meta,obs

def _groups(values,ids):
    result=[];seen=set();old=None
    for value,key in zip(values,ids,strict=True):
        if key!=old:
            require(key not in seen,'noncontiguous subgroup')
            seen.add(key);result.append([]);old=key
        result[-1].append(float(value))
    return result

def _charts(groups,kind):
    sizes={len(x) for x in groups}
    require(len(sizes)==1 and len(groups)>=3,'balanced rational groups required')
    n=sizes.pop(); x=np.array(groups,float); means=x.mean(axis=1)
    m=float(means.mean())
    if kind=='I-MR':
        require(n==1,'I-MR needs singletons')
        spread=np.abs(np.diff(means));s=float(spread.mean()/1.128)
        sl=(0,3.267*spread.mean());center=spread.mean()
    elif kind=='Xbar-R':
        constants={2:(1.128,0,3.267),3:(1.693,0,2.574),4:(2.059,0,2.282),5:(2.326,0,2.114),6:(2.534,0,2.004),7:(2.704,.076,1.924),8:(2.847,.136,1.864),9:(2.970,.184,1.816),10:(3.078,.223,1.777)}
        require(n in constants,'Xbar-R group size outside supported 2–10')
        d2,d3,d4=constants[n];spread=np.ptp(x,axis=1);center=spread.mean();s=float(center/d2);sl=(d3*center,d4*center)
    else:
        require(kind=='Xbar-S' and n>=2,'invalid chart or group size')
        c4=math.sqrt(2/(n-1))*math.exp(special.gammaln(n/2)-special.gammaln((n-1)/2))
        spread=x.std(axis=1,ddof=1);center=spread.mean();s=float(center/c4)
        step=3*math.sqrt(max(0,1-c4*c4))/c4;sl=(max(0,1-step)*center,(1+step)*center)
    limits=(m-3*s/math.sqrt(n),m+3*s/math.sqrt(n))
    extreme=np.where((means<limits[0])|(means>limits[1]))[0].tolist()
    ds=np.where((spread<sl[0])|(spread>sl[1]))[0].tolist()
    runs=[i for i in range(7,len(means)) if all(means[i-7:i+1]>m) or all(means[i-7:i+1]<m)]
    return dict(chart=kind,mean_center=m,mean_series=means.tolist(),dispersion_series=spread.tolist(),mean_limits=list(map(float,limits)),dispersion_center=float(center),dispersion_limits=list(map(float,sl)),mean_signals=extreme,dispersion_signals=ds,run_signals=runs,stable_screen=bool(s>0 and not(extreme or ds or runs)),index_origin=0)

def _diagnostics(x):
    x=np.asarray(x,float);require(len(x)>=8 and np.std(x)>0,'insufficient distinct variation for distribution screen')
    order=np.sort(x);n=len(x)
    if 'method' in inspect.signature(stats.anderson).parameters:
        ad=stats.anderson(x,dist='norm',method='interpolate')
        ad_screen=float(ad.pvalue)>=.05
    else:
        ad=stats.anderson(x,dist='norm')
        ad_screen=ad.statistic<ad.critical_values[list(ad.significance_level).index(5.)]
    lag=float(np.corrcoef(x[:-1],x[1:])[0,1]) if n>2 and min(x[:-1].std(),x[1:].std())>0 else 1.
    # Box–Pierce omnibus screen across lags, supplemented by chronological chart review.
    lags=min(10,max(1,n//5));center=x-x.mean();den=float(center@center)
    rho=[float(center[j:]@center[:-j]/den) for j in range(1,lags+1)]
    q=n*(n+2)*sum(v*v/(n-i) for i,v in enumerate(rho,1))
    p=float(stats.chi2.sf(q,lags))
    qq=stats.probplot(x,dist='norm',fit=False)
    q1,q3=np.percentile(x,[25,75]);iqr=q3-q1;freq,edges=np.histogram(x,bins='auto')
    return dict(histogram_counts=freq.tolist(),histogram_edges=edges.tolist(),iqr_review_indices=np.where((x<q1-1.5*iqr)|(x>q3+1.5*iqr))[0].tolist(),n=n,mean=float(x.mean()),s=float(x.std(ddof=1)),minimum=float(order[0]),maximum=float(order[-1]),skewness=float(stats.skew(x,bias=False)),excess_kurtosis=float(stats.kurtosis(x,bias=False)),AD_statistic=float(ad.statistic),AD_test_level=.05,AD_screen=bool(ad_screen),lag1=lag,Ljung_Box_p=p,independence_screen=bool(p>=.05),qq_theoretical=np.asarray(qq[0]).tolist(),qq_observed=np.asarray(qq[1]).tolist())

def _sigma_interval(s,df,tail):
    return (s*math.sqrt(df/stats.chi2.ppf(1-tail,df)),s*math.sqrt(df/stats.chi2.ppf(tail,df)))

def _normal_math(groups,lo,hi,confidence=.95,*,purpose=None):
    """Mathematical kernel for already approved IID normal families with rational groups."""
    require(purpose is _TRUST or purpose==BANNER,'authenticated release gate or explicitly marked mathematical test required')
    require(lo is not None or hi is not None,'at least one approved limit required')
    require(lo is None or hi is None or lo<hi,'unordered limits')
    x=np.concatenate(groups);n=len(x);g=len(groups);df=n-g
    require(df>0 and n>2,'within sigma requires repeat parts per group')
    sw=math.sqrt(sum(sum((np.array(t)-np.mean(t))**2) for t in groups)/df)
    so=float(np.std(x,ddof=1));mu=float(np.mean(x));require(sw>0 and so>0,'zero variance')
    # Bonferroni joint region for mean, within sigma and overall sigma under approved common IID normal model.
    tail=(1-confidence)/6
    delta=float(stats.t.ppf(1-tail,n-1))*so/math.sqrt(n)
    out={}
    for prefix,s,nu in [('C',sw,df),('P',so,n-1)]:
        sl,sh=_sigma_interval(s,nu,tail)
        def record(label,formula,points):
            out[label]={'estimate':float(formula(mu,s)),'lower':float(min(points)),'upper':float(max(points))}
        if lo is not None and hi is not None:
            f=lambda m,t:(hi-lo)/(6*t)
            record(prefix+'p',f,[f(mu,sl),f(mu,sh)])
        dist=lambda m:min(([hi-m] if hi is not None else [])+([m-lo] if lo is not None else []))
        f=lambda m,t:dist(m)/(3*t)
        mm=[mu-delta,mu+delta]
        if lo is not None and hi is not None:
            mm.append(float(np.clip((lo+hi)/2,*mm)))
        suffix='pk' if lo is not None and hi is not None else ('pl' if lo is not None else 'pu')
        record(prefix+suffix,f,[f(m,t) for m in mm for t in (sl,sh)])
    return {'scope':BANNER if purpose==BANNER else 'Approved production study','n':n,'groups':g,'within_df':df,'sigma_within_pooled':sw,'s_overall':so,'confidence':confidence,'indices':out}

def _binomial(k,n,confidence):
    a=(1-confidence)/2
    return [0. if k==0 else float(stats.beta.ppf(a,k,n-k+1)),1. if k==n else float(stats.beta.ppf(1-a,k+1,n-k))]

def analyze(d,a,char):
    """Only public production-index entry. Requires a content-bound independently pinned approval."""
    chars,metadata,_=validate(d,a)
    require(a.get('_authenticated') is _TRUST,'use run() to verify the external approval and file hashes')
    require(char in chars and char not in {'AS-B3-MIN','AS-B3-WITNESS'} and not char.startswith('AS-PAIR-'),'assembled bounds/pair metrics require separate validated studies')
    spec=a.get('specifications',{}).get(char,{})
    require(spec.get('status')=='RELEASED' and spec.get('evidence_class')=='E4' and chars[char]['unit'] in {'mm','mm/mm','rad'} and spec.get('scope')=='SCALAR_MEASURAND' and spec.get('unit')==chars[char]['unit'],'released scalar measurand and legitimate limits required')
    evidence_file(spec.get('release_ref'),a)
    lo,hi=(None if spec.get(k) is None else num(spec[k],k) for k in ['LSL','USL'])
    require(lo is not None or hi is not None,'no approved specification limits')
    require(lo is None or hi is None or lo<hi,'invalid specification interval')
    config=a.get('analysis',{}); require(config.get('characteristic_id')==char,'study scope mismatch')
    require(config.get('iid_review') is True and config.get('stable_baseline_review') is True,'chronology, autocorrelation and stability review required')
    require(config.get('graphical_review') is True and config.get('mixture_excluded') is True,'probability plot and stratified mode review required')
    rows=[r for r in d['obs'] if r['characteristic_id']==char]
    require(rows,'no actual observations')
    rows.sort(key=lambda r:(stamp(metadata[r['process_record_id']]['production_utc']),int(r['sequence'])))
    require(len({int(r['sequence']) for r in rows})==len(rows) and all(int(a['sequence'])<int(b['sequence']) for a,b in zip(rows,rows[1:])),'chronology/sequence conflict')
    keys='operation_id machine_id fixture_id supplier_id site_id material_id drawing_revision process_revision sampling_frame_id'.split()
    require(len({tuple(metadata[r['process_record_id']][k] for k in keys) for r in rows})==1,'mixed processes/revisions; stratify and re-authorize')
    groupkeys=defaultdict(set)
    for r in rows:
        m=metadata[r['process_record_id']]
        groupkeys[r['subgroup_id']].add(tuple(m[k] for k in ['setup_id','operator_id','batch_id','shift_id','tool_id']))
    require(all(len(v)==1 for v in groupkeys.values()),'broken rational subgroup')
    min_groups=int(config['min_groups']);require(min_groups>=3 and len(groupkeys)>=min_groups,'study below approved subgroup count')
    conf=num(config['confidence']);require(0<conf<1,'invalid confidence')
    vals=[num(r['value']) for r in rows];ids=[r['subgroup_id'] for r in rows]
    require(len(vals)>=int(config['min_n']) and int(config['min_n'])>=8,'insufficient approved precision/sample size')
    for r in rows:
        require(num(r['resolution'])<=num(config['allowable_resolution']) and num(r['expanded_U'])<=num(config['allowable_U']),'measurement unsuitable for approved tolerance and decision risk')
    family=config.get('distribution')
    require(family in {'normal','empirical'},'unsupported distribution; freeze and validate a suitable model')
    gr=_groups(vals,ids);diag=_diagnostics(vals);chart=_charts(gr,config['chart'])
    require(chart['stable_screen'] and diag['independence_screen'],'stability/independence signal; hold indices')
    if family=='empirical':
        require(config.get('independent_trials') is True and config.get('tail_sampling_approved') is True,'representative independent tail sample required')
        require(config.get('empirical_chart_validated') is True,'validate the chart limits for the selected non-normal family')
        for row in rows:
            v=num(row['value']);u=num(row['expanded_U'])
            require(not any(v-u<=b<=v+u for b in (lo,hi) if b is not None),'indeterminate physical tail decision; use interval/censored analysis')
        k=sum((lo is not None and x<lo) or (hi is not None and x>hi) for x in vals)
        ci=_binomial(k,len(vals),conf)
        require(0<num(config['max_tail_CI_width'])<=1 and ci[1]-ci[0]<=num(config['max_tail_CI_width']),'tail interval too wide for approved precision')
        return {'method':'empirical out-of-specification fraction; exact binomial interval','evidence':'E1 input / E6 calculation','n':len(vals),'outside':k,'fraction':k/len(vals),'CI':ci,'confidence':conf,'diagnostics':diag,'chart':chart}
    require(diag['AD_screen'],'normality screen failed')
    require(config['chart']!='I-MR','individuals chart available; subgroup-based within-index interval requires rational groups')
    result=_normal_math(gr,lo,hi,conf,purpose=_TRUST)
    require(max(v['upper']-v['lower'] for v in result['indices'].values())<=num(config['max_index_CI_width']),'index interval too wide for approved precision')
    return {'method':'approved stable common IID normal model','evidence':'E1 input / E6 calculation','diagnostics':diag,'chart':chart,**result}

_TRUST=object()

PAIR_OBS={
 'cradle_x_obs':'D-CR-REC-3-X','cradle_y_obs':'D-CR-REC-3-Y','cradle_sx_obs':'D-CR-REC-3-SX','cradle_sy_obs':'D-CR-REC-3-SY',
 'tray_x_obs':'D-TR-BORE-3-X','tray_y_obs':'D-TR-BORE-3-Y','tray_sx_obs':'D-TR-BORE-3-SX','tray_sy_obs':'D-TR-BORE-3-SY',
 'bore_size_obs':'D-TR-BORE-3-DIA','bore_form_obs':'D-TR-BORE-3-FORM','depth_obs':'D-TR-FLG-F-T',
 'shank_obs':'D-BL-ENV-3-DIA','eccentricity_obs':'D-BL-THR-3-ECC'}
SERIALS=('cradle_serial','tray_serial','hardware_serial')
PAIR_REFS='locator_record_ref seat_record_ref transfer_record_ref contour_record_ref reachable_set_ref evaluator_validation_ref certificate_ref'.split()

def _part_links(p,meta,obs):
    for component in ('cradle','tray','hardware','assembly'):
        rec=meta.get(p[component+'_process_id'])
        sid=p['pair_id'] if component=='assembly' else p[component+'_serial']
        require(rec and rec['component']==component and rec['part_serial']==sid,'pair genealogy: '+component)
    for key,char in PAIR_OBS.items():
        r=obs.get(p[key])
        require(r and r['characteristic_id']==char,'wrong paired characteristic: '+key)
        comp=r['component']
        require(r['part_serial']==p[comp+'_serial'] and r['process_record_id']==p[comp+'_process_id'],'cross-pair/operation substitution: '+key)

def _registered_contrast(p,obs,transfer):
    """Intersect each transformed physical working axis with one common z section."""
    require(transfer.get('unit')=='mm' and transfer.get('pair_id')==p['pair_id'],'registration identity/unit')
    require(all(transfer.get(k)==p[k] for k in SERIALS),'registration serial mismatch')
    points=[]
    for comp,prefix in [('cradle','cradle'),('tray','tray')]:
        rec=transfer[comp]
        matrix=np.asarray(rec['to_common'],dtype=float)
        require(matrix.shape==(4,4) and np.isfinite(matrix).all(),'invalid 4x4 transform')
        rot=matrix[:3,:3]
        require(np.allclose(matrix[3],[0,0,0,1],atol=1e-9,rtol=0) and np.allclose(rot.T@rot,np.eye(3),atol=1e-8,rtol=0) and abs(np.linalg.det(rot)-1)<1e-8,'non-rigid or reflected transform')
        rows=[obs[p[prefix+'_'+suffix+'_obs']] for suffix in ('x','y','sx','sy')]
        require(all(r['frame_id']==rec['frame_id'] for r in rows),'axis frame mismatch')
        x,y,sx,sy=(num(r['value']) for r in rows)
        origin=rot@np.array([x,y,num(rec['intercept_z_mm'])])+matrix[:3,3]
        direction=rot@np.array([sx,sy,1.])
        require(abs(direction[2])>1e-10,'axis parallel to section')
        t=(num(transfer['common_z_mm'])-origin[2])/direction[2]
        points.append((origin+t*direction)[:2])
    delta=points[0]-points[1]
    return {'receiver_minus_bore_dx_mm':float(delta[0]),'receiver_minus_bore_dy_mm':float(delta[1]),'reference_pose_distance_mm':float(np.linalg.norm(delta))}

def _service(lower,upper,u,domain,seating,global_proof,reachable):
    """Classify an already qualified pair using outward bounds in mm and expanded U."""
    from decimal import Decimal
    require(num(u,'U')>=0,'negative uncertainty')
    require(domain in {'ALL_REACHABLE_SEATED','CENTER_ONLY','SAMPLED_POSES'} and seating in {'NONEMPTY','EMPTY','UNKNOWN'},'unknown pose or seating state')
    if seating=='EMPTY':return 'SEATING FAILURE — B3 NOT EVALUABLE'
    if seating=='UNKNOWN':return 'INDETERMINATE'
    L=Decimal(str(lower)) if lower is not None and num(lower,'lower') is not None else None
    W=Decimal(str(upper)) if upper is not None and num(upper,'upper') is not None else None
    U=Decimal(str(u));threshold=Decimal('0.20')
    if global_proof and domain=='ALL_REACHABLE_SEATED' and L is not None and reachable and W is not None:
        require(L<=W,'inconsistent global and witness bounds')
    if reachable and W is not None and W+U<threshold:return 'FAIL — REACHABLE WITNESS'
    if global_proof and domain=='ALL_REACHABLE_SEATED' and L is not None and L-U>=threshold:return 'PASS — ALL REACHABLE SEATED POSES'
    return 'INDETERMINATE'

def paired(d,a,base):
    _,meta,obs=validate(d,a)
    require(a.get('_authenticated') is _TRUST,'independent approval required')
    require(d['pair'],'no measured pairs')
    require(a.get('physical_evaluator_qualified') is True and a.get('service_decision_authorized') is True,'physical evaluator/decision rule unqualified')
    rules=a.get('pair_qualification',{})
    require(rules.get('rule')=='F2-B3-0.20-ALL' and num(rules['max_U_mm'])>0,'missing task-specific uncertainty decision')
    out=[]
    for p in unique(d['pair'],'pair_id').values():
        complete(p,[k for k in p if k not in ('lower_mm','witness_upper_mm','witness_ref')])
        require(p['evidence_class']=='E1' and p['service_rule_id']==rules['rule'],'wrong pair provenance/service rule')
        _part_links(p,meta,obs)
        refs=list(PAIR_REFS)
        for k in ('global_certified','witness_reachable'):require(p[k] in ('yes','no'),'invalid certificate flag')
        if p['witness_reachable']=='yes':
            require(p['witness_upper_mm'] and p['witness_ref'],'missing witness');refs.append('witness_ref')
        if p['global_certified']=='yes':require(p['lower_mm'] and p['pose_domain']=='ALL_REACHABLE_SEATED','invalid global certificate')
        for k in refs:evidence_file(p[k],a)
        cert=json.loads((Path(base)/p['certificate_ref']).read_text())
        for k in ['pair_id',*SERIALS,*PAIR_OBS,*[k for k in refs if k!='certificate_ref'],'service_rule_id','pose_domain','seating_state','lower_mm','witness_upper_mm','expanded_U_mm','coverage_factor','global_certified','witness_reachable']:
            require(str(cert.get(k,''))==p[k],'certificate disagrees on '+k)
        require(cert.get('unit')=='mm' and cert.get('numerical_error_enclosed') is True,'numerical envelope or unit missing')
        require(0<num(p['expanded_U_mm'])<=num(rules['max_U_mm']) and num(p['coverage_factor'])>=1,'unsuitable B3 uncertainty')
        transfer=json.loads((Path(base)/p['transfer_record_ref']).read_text())
        contrast=_registered_contrast(p,obs,transfer)
        decision=_service(p['lower_mm'] or None,p['witness_upper_mm'] or None,p['expanded_U_mm'],p['pose_domain'],p['seating_state'],p['global_certified']=='yes',p['witness_reachable']=='yes')
        out.append({k:p[k] for k in ('pair_id',*SERIALS)}|contrast|{'decision':decision,'provenance':'E1 metrology / E6 decision'})
    result={'pairs':out,'counts':dict(Counter(r['decision'] for r in out)),'population_capability':NA}
    scheme=a.get('pair_population',{})
    if scheme.get('approved') is True:
        require(scheme.get('random_representative') is True and scheme.get('independent') is True,'representative independent physical assemblies required')
        for key in SERIALS:require(len({r[key] for r in out})==len(out),'reused component; cluster-aware inference required')
        n=len(out);conf=num(scheme['confidence']);require(0<conf<1 and n>=int(scheme['min_n']),'sample precision or confidence not approved')
        passed=sum(r['decision'].startswith('PASS') for r in out);unknown=sum(r['decision']=='INDETERMINATE' for r in out)
        # Whole installation is the estimand: empty seating is a known installation failure.
        ci=[_binomial(passed,n,conf)[0],_binomial(passed+unknown,n,conf)[1]]
        result['installation_performance']={'denominator':n,'estimand':'seat successfully and meet universal B3 clearance','sample_fraction_identified_set':[passed/n,(passed+unknown)/n],'conservative_population_CI':ci,'confidence':conf}
    return result

def msa_analysis(d,a):
    rows=d['msa'];require(rows,'no MSA readings')
    require(a.get('_authenticated') is _TRUST,'independent MSA study approval required')
    unique(rows,'reading_id');ac=a.get('msa_design',{})
    require(ac.get('approved_design') is True,'unapproved MSA design')
    cells=defaultdict(list);keys_seen=set()
    for r in rows:
        complete(r,[k for k in r if k not in ['reference_value']])
        require(r['evidence_class'] in {'E1','E2'} and r['evidence_class']==a['source_class'],'actual or qualified laboratory MSA readings required')
        require(r['study_id']==a['study_id'] and r['unit']==ac['unit'] and r['characteristic_id']==ac['characteristic_id'],'mixed MSA scope')
        require(r['calibration_id'] in ac['calibrations'] and r['instrument_id'] in ac['instruments'],'calibration/instrument outside MSA design')
        evidence_file(ac['calibrations'][r['calibration_id']],a);physical_record(r['raw_record_ref'],a,r['evidence_class'],r['part_serial'],r['characteristic_id'])
        require(num(r['resolution'])>0,'invalid MSA resolution');stamp(r['timestamp_utc'])
        key=tuple(r[k] for k in ('part_serial','paired_serial','operator_id','setup_id','fixture_id','remount_id','mandrel_id','orientation_id'))
        ident=key+(r['repeat_id'],);require(ident not in keys_seen,'duplicate MSA cell repeat');keys_seen.add(ident)
        cells[key].append(num(r['value']))
    sizes=[len(v) for v in cells.values()];df=sum(s-1 for s in sizes)
    repeat=math.sqrt(sum(sum((np.asarray(v)-np.mean(v))**2) for v in cells.values())/df) if df else NA
    return {'readings':len(rows),'fixed_condition_cells':len(cells),'repeatability_df':df,'pure_repeatability_sd':repeat,
            'unit':ac['unit'],'study_cells':{'|'.join(k):len(v) for k,v in cells.items()},
            'reproducibility_and_full_GRR':NA,'disposition':'Fit the crossed/nested variance model, assess confounding, bias, uncertainty and agreement; quality authority disposition required.'}

def run(mode,base,approval_file=None,pin=None,char=None):
    data=dataset(base)
    if mode=='status':
        return {'framework':'WS-10 Revision 0.1','status':STATUS,'input_rows':{k:len(v) for k,v in data.items()},'Cp':NA,'Cpk':NA,'Pp':NA,'Ppk':NA,'physical_service_status':NA,'gauge_RR':NA}
    a=approval(approval_file,pin,base,mode)
    a['_authenticated']=_TRUST
    if mode=='analyze':return analyze(data,a,char)
    if mode=='paired':return paired(data,a,base)
    if mode=='msa':return msa_analysis(data,a)
    raise Hold('unknown analysis mode')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['status','templates','analyze','paired','msa'],nargs='?',default='status')
    ap.add_argument('--data',type=Path,default=ROOT/'data');ap.add_argument('--approval',type=Path)
    ap.add_argument('--approval-sha256');ap.add_argument('--characteristic');ap.add_argument('--output',type=Path)
    ns=ap.parse_args()
    try:
        if ns.mode=='templates':
            write_templates(ns.data);result={'templates':len(SCHEMAS)}
        else:result=run(ns.mode,ns.data,ns.approval,ns.approval_sha256,ns.characteristic)
        output=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)
        if ns.output:ns.output.write_text(output+'\n',encoding='utf-8')
        else:print(output)
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(json.dumps({'status':'HOLD','reason':str(exc),'production_indices':NA},ensure_ascii=False),file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
