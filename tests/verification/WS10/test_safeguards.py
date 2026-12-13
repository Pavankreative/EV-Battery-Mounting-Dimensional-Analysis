"""Software tests only. Mathematical fixtures are neither production data nor capability evidence."""
import copy,csv,hashlib,json,math,statistics,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
from scipy import stats
import WS10_Process_Capability as c

class Safeguards(unittest.TestCase):
    def test_empty_issue(self):
        status=c.run('status',c.ROOT/'data')
        self.assertEqual(sum(status['input_rows'].values()),0)
        self.assertTrue(all(status[k]==c.NA for k in ['Cp','Cpk','Pp','Ppk','gauge_RR']))
        for method in ['analyze','paired','msa']:
            with self.assertRaises(c.Hold):c.run(method,c.ROOT/'data')

    def test_template_header_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            c.write_templates(tmp);c.write_templates(tmp)
            p=Path(tmp)/'production_measurement_template.csv';p.write_text('bad,bad\n')
            with self.assertRaises(c.Hold):c.write_templates(tmp)

    def test_unknown_synthetic_and_lab_evidence(self):
        for label in ['E5','E2','MEASURED','', 'E10']:
            row=dict.fromkeys(c.SCHEMAS[c.M_KEYS['obs']],'software-test');row['evidence_class']=label
            with self.assertRaises(c.Hold):c.validate({'meta':[],'obs':[row]},{})

    def test_mislabeled_raw_and_sealed_synthetic_input(self):
        ref='analytical-fixture';a={'evidence_files':{ref:'f'*64},'raw_sources':{ref:{'evidence_class':'E5','acquisition':'simulation','source_system':'STS-01','part_serials':['fixture'],'characteristics':['scalar']}}}
        with self.assertRaises(c.Hold):c.physical_record(ref,a,'E1','fixture','scalar')
        a['raw_sources'][ref].update(evidence_class='E1',acquisition='physical instrument')
        a['_known_model_hashes']={'f'*64}
        with self.assertRaises(c.Hold):c.physical_record(ref,a,'E1','fixture','scalar')

    def test_identity_schema_units_and_timestamp(self):
        with self.assertRaises(c.Hold):c.unique([{'id':'A'},{'id':'A'}],'id')
        with self.assertRaises(c.Hold):c.stamp('2026-01-01')
        for v in ['nan','inf','',None]:
            with self.assertRaises(c.Hold):c.num(v)
        r=dict.fromkeys(c.SCHEMAS[c.M_KEYS['obs']],'software-test');r.update(characteristic_id='D-TR-BORE-3-DIA',component='tray',unit='inch',evidence_class='E1')
        with self.assertRaisesRegex(c.Hold,'wrong unit'):c.validate({'meta':[],'obs':[r]},{})
        with self.assertRaises(c.Hold):c._groups([0,0,0],['a','b','a'])

    def test_unqualified_msa(self):
        m=dict.fromkeys(c.SCHEMAS[c.M_KEYS['meta']],'placeholder');m.update(component='tray',production_utc='2000-01-01T01:00:00Z',temperature_C='1')
        r=dict.fromkeys(c.SCHEMAS[c.M_KEYS['obs']],'placeholder');r.update(component='tray',characteristic_id='D-TR-BORE-3-DIA',unit='mm',evidence_class='E1',measurement_utc=m['production_utc'])
        with self.assertRaisesRegex(c.Hold,'unqualified measurement system'):c.validate({'meta':[m],'obs':[r]}, {'evidence_files':{'placeholder':'symbolic'}})
        self.assertRaises(c.Hold,c.msa_analysis,{'msa':[]},{})

    def test_approval_fingerprint_and_changed_table(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td);c.write_templates(base);signed=base/'quality.txt';signed.write_text('unit test of invalidation only')
            a={'study_id':'test','approver':'fixture','population':'math','scope_revision':'0','signed_authority_ref':'quality.txt','source_class':'E2','status':'APPROVED','metadata_reviewed':True,
               'inputs':{p.name:c.sha(p) for p in base.glob('*.csv')},'evidence_files':{'quality.txt':c.sha(signed)}}
            f=base/'receipt.json';f.write_text(json.dumps(a));pin=c.sha(f)
            with self.assertRaisesRegex(c.Hold,'fingerprint mismatch'):c.approval(f,'0'*64,base,'msa')
            with self.assertRaisesRegex(c.Hold,'physical provenance'):c.approval(f,pin,base,'analyze')
            t=base/'process_metadata_template.csv';t.write_bytes(t.read_bytes()+b'\n')
            with self.assertRaisesRegex(c.Hold,'altered input'):c.approval(f,pin,base,'msa')

    def test_no_release_or_proposed_zone_as_scalar_limit(self):
        row={'unit':'mm'};ch='D-TR-BORE-3-X'
        with patch.object(c,'validate',return_value=({ch:row},{},{})):
            with self.assertRaisesRegex(c.Hold,'independent|run\\('):c.analyze({}, {},ch)
            auth={'_authenticated':c._TRUST,'specifications':{ch:{'status':'PROPOSED','unit':'mm','scope':'CIRCULAR_ZONE'}}}
            with self.assertRaisesRegex(c.Hold,'released scalar'):c.analyze({},auth,ch)
            auth['specifications'][ch]={'status':'RELEASED','evidence_class':'E4','unit':'mm','scope':'SCALAR_MEASURAND','release_ref':'ref'}
            auth['evidence_files']={'ref':'paper'}
            with self.assertRaisesRegex(c.Hold,'no approved specification'):c.analyze({},auth,ch)
        with self.assertRaises(c.Hold):c._normal_math([[1.,2.],[0.,1.]],0,2)

    def test_zero_variance_and_invalid_limit(self):
        for groups,lo,hi in [([[0,0],[0,0]],0,1),([[0,1],[1,0]],None,None),([[0,1],[1,0]],2,1)]:
            with self.assertRaises(c.Hold):c._normal_math(groups,lo,hi,purpose=c.BANNER)

    def test_independent_pooled_and_overall(self):
        a=[[1.,2.,3.],[6.,7.,8.],[9.,10.,11.]]
        y=c._normal_math(a,0,15,purpose=c.BANNER);v=sum(a,[]);m=statistics.mean(v);s=statistics.stdev(v)
        self.assertEqual(y['scope'],c.BANNER);self.assertAlmostEqual(y['sigma_within_pooled'],1)
        self.assertAlmostEqual(y['s_overall'],s);self.assertEqual(y['within_df'],6)
        for k,value in {'Cp':15/6,'Pp':15/(6*s),'Cpk':min(m,15-m)/3,'Ppk':min(m,15-m)/(3*s)}.items():
            got=y['indices'][k];self.assertAlmostEqual(got['estimate'],value);self.assertLessEqual(got['lower'],value);self.assertGreaterEqual(got['upper'],value)

    def test_one_sided_and_negative_confidence(self):
        for limits,labels in [((13,None),{'Cpl','Ppl'}),((None,-5),{'Cpu','Ppu'})]:
            v=c._normal_math([[1.,3.],[2.,4.],[3.,2.]],*limits,purpose=c.BANNER)['indices']
            self.assertEqual(set(v),labels)
            for a in v.values():self.assertLess(a['estimate'],0);self.assertLessEqual(a['lower'],a['estimate']);self.assertGreaterEqual(a['upper'],a['estimate'])

    def test_chart_rules_and_screening(self):
        base=[[-1.,1.] for _ in range(24)];base[-1]=[15.,17.]
        for kind in ['Xbar-R','Xbar-S']:
            chart=c._charts(base,kind);self.assertFalse(chart['stable_screen']);self.assertIn(23,chart['mean_signals'])
        spread=c._charts([[0,1]]*23+[[-99,100]],'Xbar-R')
        self.assertFalse(spread['stable_screen']);self.assertIn(23,spread['dispersion_signals'])
        self.assertEqual(c._charts([[0.],[1.],[-1.],[1.],[-1.],[0.]],'I-MR')['chart'],'I-MR')
        diag=c._diagnostics([0.1,0.1,0.1,0.1,0.1,0.1,0.1,20.,100.])
        self.assertFalse(diag['AD_screen']);self.assertTrue(diag['iqr_review_indices'])

    def test_unstable_pipeline_emits_no_indices(self):
        # Isolate the downstream statistical gate. These are symbolic unit-test fixtures.
        cid='TEST';rows=[];meta={}
        for i in range(48):
            t='2000-01-01T00:00:00Z';mid='m'+str(i)
            meta[mid]=dict.fromkeys('operation_id machine_id fixture_id supplier_id site_id material_id drawing_revision process_revision sampling_frame_id setup_id operator_id batch_id shift_id tool_id'.split(),'fixture')
            meta[mid]['production_utc']=t
            rows.append(dict(characteristic_id=cid,process_record_id=mid,sequence=i+1,subgroup_id=str(i//2),value=(i%2)+100*(i>=46),resolution='.01',expanded_U='.01'))
        auth={'_authenticated':c._TRUST,'specifications':{cid:{'status':'RELEASED','evidence_class':'E4','scope':'SCALAR_MEASURAND','unit':'mm','LSL':-4,'USL':4,'release_ref':'fixture'}},'evidence_files':{'fixture':'symbolic'},
              'analysis':dict(characteristic_id=cid,iid_review=True,stable_baseline_review=True,graphical_review=True,mixture_excluded=True,min_groups=12,min_n=24,confidence=.95,distribution='normal',chart='Xbar-R',allowable_resolution=1,allowable_U=1)}
        with patch.object(c,'validate',return_value=({cid:{'unit':'mm'}},meta,{})),patch.object(c,'_normal_math',side_effect=AssertionError('ineligible indices reached')):
            with self.assertRaisesRegex(c.Hold,'stability'):c.analyze({'obs':rows},auth,cid)

    def test_exact_tail_interval(self):
        self.assertAlmostEqual(c._binomial(0,30,.95)[1],1-(.025)**(1/30))
        l,u=c._binomial(30,30,.95);self.assertEqual(u,1);self.assertAlmostEqual(l,.025**(1/30))

    def test_service_threshold_and_domain(self):
        def rule(l,w,u,dom='ALL_REACHABLE_SEATED',seat='NONEMPTY',g=True,r=True):return c._service(l,w,u,dom,seat,g,r)
        self.assertTrue(rule('.204','.3','.004').startswith('PASS'))
        self.assertEqual(rule('.204','.3','.00401'),'INDETERMINATE')
        self.assertTrue(rule(None,'.190','.009','CENTER_ONLY',g=False).startswith('FAIL'))
        self.assertEqual(rule(None,'.190','.010','CENTER_ONLY',g=False),'INDETERMINATE')
        self.assertEqual(rule('.5',None,'.001','CENTER_ONLY',r=False),'INDETERMINATE')
        self.assertEqual(rule(None,'.1','.01','SAMPLED_POSES',g=False,r=False),'INDETERMINATE')
        self.assertTrue(rule(None,None,'.001',seat='EMPTY').startswith('SEATING FAILURE'))
        self.assertEqual(rule('.5',None,'.001',seat='UNKNOWN',r=False),'INDETERMINATE')
        with self.assertRaises(c.Hold):rule('.4','.2','.001')
        with self.assertRaises(c.Hold):rule('.2','.4','-.001')

    def test_pair_integrity_and_registration(self):
        p={'pair_id':'p','cradle_serial':'c','tray_serial':'t','hardware_serial':'h'}
        meta={};obs={}
        for k in ['cradle','tray','hardware','assembly']:
            mid=k+'_p';p[k+'_process_id']=mid;meta[mid]=dict(component=k,part_serial=p[k+'_serial'] if k!='assembly' else 'p')
        for k,char in c.PAIR_OBS.items():
            component='cradle' if char.startswith('D-CR') else 'hardware' if char.startswith('D-BL') else 'tray'
            p[k]=k;obs[k]=dict(characteristic_id=char,component=component,part_serial=p[component+'_serial'],process_record_id=p[component+'_process_id'],value=0,frame_id=component)
        c._part_links(p,meta,obs)
        transfer={k:p[k] for k in ('pair_id',*c.SERIALS)}|dict(unit='mm',common_z_mm=2)
        for k in ['cradle','tray']:transfer[k]=dict(frame_id=k,to_common=np.eye(4).tolist(),intercept_z_mm=0)
        transfer['cradle']['to_common'][0][3]=4;obs['tray_sx_obs']['value']=.25
        out=c._registered_contrast(p,obs,transfer);self.assertAlmostEqual(out['receiver_minus_bore_dx_mm'],3.5)
        obs['tray_x_obs']['part_serial']='other'
        with self.assertRaisesRegex(c.Hold,'substitution'):c._part_links(p,meta,obs)
        transfer['tray']['to_common'][2][2]=-1
        with self.assertRaisesRegex(c.Hold,'non-rigid'):c._registered_contrast(p,obs,transfer)

if __name__=='__main__':
    print(c.BANNER);unittest.main()
