"""Summarize the sealed refinement records on the original 10,000 assembly identities."""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.stats import beta
import WS08_B3_Refinement as r
import csv

def write(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def interval(k,n):
    return (float(beta.ppf(.025,k,n-k+1)) if k else 0., float(beta.ppf(.975,k+1,n-k)) if k<n else 1.)
def run(root):
    pairs=list(r.readrows(root/'pair_bounds.csv'));trans=list(r.readrows(root/'classification_transitions.csv'))
    if len(pairs)!=2505 or len(trans)!=10000:raise ValueError('The complete record is required')
    n=len(trans);summ=[]
    for stage in ('WS07','WS08'):
        c=Counter(p[stage+'_state'] for p in trans);P,F,U=[c[k] for k in ('PASS','FAIL','UNRESOLVED')];assert P+F+U==n
        l=interval(P,n);h=interval(P+U,n)
        summ.append(dict(stage=stage,N=n,P=P,F=F,U=U,pass_lower=P/n,pass_upper=(P+U)/n,unresolved_fraction=U/n,
            lower_ci_low=l[0],lower_ci_high=l[1],upper_ci_low=h[0],upper_ci_high=h[1],envelope_low=l[0],envelope_high=h[1]))
    write(root/'summary.csv',summ)
    by_id={p['trial']:p for p in pairs};cf=list(r.readrows(root/'counterfactuals.csv'))
    imp=[]
    for name in r.TARGETS:
        for group in ('ALL','FAIL','PASS','UNRESOLVED'):
            subset=[c for c in cf if c['case']==name and (group=='ALL' or by_id[c['trial']]['WS08_state']==group)]
            if not subset:continue
            a=np.array([float(c['delta_U_mm']) for c in subset]);a0=np.abs(a)
            imp.append(dict(case=name,group=group,N=len(a),mean_delta_mm=float(a.mean()),median_delta_mm=float(np.median(a)),
                mean_abs_delta_mm=float(a0.mean()),p05_delta_mm=float(np.quantile(a,.05)),p95_delta_mm=float(np.quantile(a,.95)),
                min_delta_mm=float(a.min()),max_delta_mm=float(a.max()),panel_U_above_reserve=sum(float(c['cf_panel_U_mm'])>=.2 for c in subset)))
    write(root/'sensitivity.csv',imp)
    ids=[int(x['trial']) for x in pairs]
    pilot=[ids[j*len(ids)//100] for j in range(100)]
    stage=[]
    for name,g in [('smoke',pilot[::4]),('pilot',pilot),('main',ids)]:
        v=[by_id[str(i)] for i in g];c=Counter(a['WS08_state'] for a in v)
        stage.append(dict(stage=name,cumulative=len(v),P=c['PASS'],F=c['FAIL'],U=c['UNRESOLVED'],slices=sum(int(p['slices']) for p in v),
            candidate_records=sum(int(p['candidates']) for p in v),solver_errors=sum(int(p['solver_error']) for p in v)))
    write(root/'stages.csv',stage)
    stats=[]
    for group in ('ALL','PASS','FAIL','UNRESOLVED'):
        seq=[p for p in pairs if group=='ALL' or p['WS08_state']==group]
        if not seq:continue
        for key,values in {'old_width':[float(p['U0_mm'])-float(p['L0_mm']) for p in seq],
            'new_width':[float(p['width_mm']) for p in seq],'lower_gain':[float(p['L_gain_mm']) for p in seq],
            'upper_gain':[float(p['U_gain_mm']) for p in seq],'anchor_to_best':[float(p['anchor_B3_hi'])-float(p['U_mm']) for p in seq]}.items():
            stats.append(dict(group=group,measure=key,N=len(values),min_mm=min(values),p05_mm=float(np.quantile(values,.05)),
                median_mm=float(np.median(values)),p95_mm=float(np.quantile(values,.95)),max_mm=max(values)))
    write(root/'bracket_statistics.csv',stats)
    print(summ[-1])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--results',type=Path,default=Path('results'));run(a.parse_args().results)
