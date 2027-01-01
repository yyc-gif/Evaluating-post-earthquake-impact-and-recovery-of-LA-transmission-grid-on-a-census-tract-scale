"""Score the fixed Selected GA order on the other three existing crew rosters."""
from pathlib import Path
import hashlib
import sys
import os
import time
import tempfile
_tmp=tempfile.gettempdir()
if os.name=='nt' and not _tmp.startswith('\\\\?\\'):
    _tmp='\\\\?\\'+_tmp
_cache=tempfile.TemporaryDirectory(prefix='nhr_',dir=_tmp)
os.environ['NUMBA_CACHE_DIR']=_cache.name
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[key]='1'

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
RESULTS=HERE.parents[1]
OLD=RESULTS/'NHR_revision_20261202_final'
sys.path.insert(0,str(OLD/'src'))
import evaluate_matched_ga as archive
from la_grid.revision import r1_equity_amendment_execute as amend

V=archive.v
FORMAL=archive.EXTERNAL/'Formal_Experiment_20260923'
DATA=OLD/'Data'
RULES=['centrality-first','degree-first','betweenness-first','closeness-first',
       'impact-first','hospital-first','vulnerability-first']
GA='ga-selected'
POP=V.PRIMARY
CHECK=[*archive.MEASURES,'burden_Q1_hr','signed_Q4_minus_Q1_hr','makespan_hr','total_travel_hr']
CASES=sorted([case for case in amend.CASES if case[2]==1],key=lambda t:t[1])
REF='C57_D1'
SAMPLE=[0,125,333,500,777,999]


def list_sha(values):
    return hashlib.sha256(('\n'.join(values)+'\n').encode()).hexdigest()


def verify_model():
    pre=V.read(OLD/'QA/GA_Matched_Preflight.json')
    freeze=V.read(archive.ARCHIVE/'EXECUTION_FREEZE.json')
    candidate=archive.ARCHIVE/'FINAL_RANDOM_GA_CANDIDATE.json'
    selected=V.read(candidate)
    assert V.runtime()==freeze['runtime']==pre['runtime']
    assert freeze['horizon_hr']==V.H==480 and freeze['gate_threshold']==.5
    assert pre['status']=='PASS' and V.sha(candidate)==pre['candidate_receipt_sha256']
    manifest={**freeze['input_sha256'],**freeze['code_sha256']}
    assert manifest==pre['formal_freeze_and_evaluator_hashes']
    for name,digest in manifest.items():
        if name!=V.PHYSICAL:  # V.load_model validates the physical bank itself.
            assert V.sha(archive.MODEL_ROOT/name)==digest,name
    policies={r['strategy']:r for r in freeze['strategies']}
    ga,imp=policies['GA-pure-random'],policies['Impact-first']
    assert selected['sequence']==ga['sequence']
    assert V.identity(ga['sequence'])==ga['sequence_sha256']==pre['candidate_order_sha256']
    assert V.identity(imp['sequence'])==imp['sequence_sha256']==pre['formal_impact_order_sha256']
    model=V.load_model()
    assert model['frozen']['files_sha256']['2pc50']==manifest[V.PHYSICAL]
    assert set(ga['sequence'])==set(model['ids']) and len(ga['sequence'])==92
    ds,hr=model['banks']['evaluation']
    ids=pd.Index([f'2pc50__evaluation_{i:04d}' for i in range(len(ds))],name='realization_id')
    hashes=[V.physical_hash(model['ids'],a,b) for a,b in zip(ds,hr)]
    assert len(set(hashes))==pre['formal_cases']==1000
    assert list_sha(hashes)==pre['formal_case_list_sha256']
    assert hashes==[model['frozen']['sample_hashes'][rid] for rid in ids]
    planning=[V.physical_hash(model['ids'],a,b) for a,b in zip(*model['banks']['planning'])]
    assert len(planning)==64 and set(planning).isdisjoint(hashes)
    assert planning==V.read(archive.ARCHIVE/'PRODUCTION64_QA_REUSED.json')['planning_sample_hashes']
    anchor=DATA/'GA_FORMAL_MATCHED_OUTCOMES.csv'
    receipt=V.read(OLD/'QA/GA_Matched_Final.json')
    assert V.sha(anchor)==receipt['file_sha256'][anchor.name]
    g=pd.read_csv(anchor).set_index('realization_id',verify_integrity=True).sort_index()
    assert g.index.equals(ids) and g.physical_sha256.tolist()==hashes
    assert g.strategy_id.eq(GA).all() and g.horizon_hr.eq(480).all()
    meta=dict(sequence_sha256=ga['sequence_sha256'],case_list_sha256=list_sha(hashes),
        candidate_file=str(candidate.relative_to(archive.ROOT)),candidate_sha256=pre['candidate_receipt_sha256'],
        physical_bank_sha256=manifest[V.PHYSICAL],formal_root=str(FORMAL),
        evaluator_manifest='results/NHR_revision_20261202_final/QA/GA_Matched_Preflight.json',
        fixed_order=True,planning_cases=64,planning_evaluation_overlap=0,draws=0,optimizer_calls=0,
        physical_cases=len(ds),anchor_file_sha256=receipt['file_sha256'][anchor.name],
        new_fixed_order_scores=3000,realization_id_order='2pc50__evaluation_0000 to 0999',
        horizon_hr=V.H,mapping='M1_UTILITY_003',gate='G1_BASELINE_050',runtime=V.runtime())
    return model,ga,imp,g,meta


def comparators(g,meta):
    base=FORMAL/'Formal_Results/PRIMARY_REALIZATION_STRATEGY_SUMMARY.parquet'
    add=FORMAL/'Equity_Amendment/VULNERABILITY_PRIMARY_SUMMARY.parquet'
    digests={base:V.read(base.parent/'FORMAL_RESULTS_INDEX.json')['sha256']['primary'],
        add:V.read(add.parent/'VULNERABILITY_RESULTS_INDEX.json')['result_sha256'][add.name]}
    for f,sha in digests.items():
        assert V.sha(f)==sha
    meta['formal_summaries_sha256']={f.name:h for f,h in digests.items()}
    cols=['resource_scenario','strategy_id','realization_id','horizon_hr',*CHECK]
    filters=[('hazard','==','2pc50'),('mapping','==','M1_UTILITY_003'),('gate','==','G1_BASELINE_050'),
             ('resource_scenario','in',[k for k,_,_ in CASES]),('strategy_id','in',RULES)]
    six=pd.read_parquet(base,columns=cols,filters=filters)
    vip=pd.read_parquet(add,columns=cols+['physical_sample_hash'],filters=filters)
    assert len(six)==24000 and len(vip)==4000
    assert vip.physical_sample_hash.eq(vip.realization_id.map(g.physical_sha256)).all()
    allrules=pd.concat([six,vip[cols]],ignore_index=True)
    assert allrules.horizon_hr.eq(480).all()
    original=pd.read_csv(DATA/'ALL_STRATEGY_RESOURCE_LEVELS.csv')
    reported=original[original.metric.eq(POP)].pivot(index='resource_scenario',columns='strategy_id',values='mean')
    data={}
    for case,_,_ in CASES:
        frame=allrules[allrules.resource_scenario.eq(case)]
        x=frame.pivot(index='realization_id',columns='strategy_id',values=POP)[RULES]
        assert x.index.equals(g.index) and not x.isna().any().any()
        np.testing.assert_allclose(x.mean(),reported.loc[case,RULES],atol=1e-10,rtol=0)
        data[case]=(x,frame[frame.strategy_id.eq('impact-first')].set_index('realization_id').sort_index())
    return data


def prepare(model,case,scale,imp,g,meta):
    ctx=model['ctx']
    origins=ctx['origins'] if scale==1 else amend._scale_sensitivity_crew_origins(ctx['origins'],scale)
    assert case==f'C{len(origins)}_D1'
    roster=list_sha(origins)
    for k in RULES[:-1]:
        ident=V.read(FORMAL/'Formal_Schedule_Prepass'/f'2pc50__{case}__{k}.json')['identity']
        assert ident['crew_roster_sha256']==roster and ident['crew_scale']==scale
        assert ident['duration_scale']==1 and ident['physical_hashes_sha256']==meta['case_list_sha256']
        assert ident['hazard']=='2pc50' and ident['strategy']==k and ident['resource_case']==case
        if k=='impact-first':
            assert ident['sequence_sha256']==imp['sequence_sha256']
    rid=g.index[0]
    flag=V.read(FORMAL/'Equity_Amendment/T/2pc50'/case/(rid+'.json'))['identity']
    assert flag['crew_roster_hash']==roster and flag['physical_sample_hash']==g.physical_sha256.iloc[0]
    mod=dict(model,ctx=dict(ctx,origins=origins),origins=model['decoder'].origins(origins))
    return mod,dict(crew_roster_sha256=roster,crew_scale=scale,crew_count=len(origins))


def score(mod,order,g,i,check_trace=False):
    rid=g.index[i]
    ds,hr=mod['banks']['evaluation']
    s,_,times,arr,*_=V.evaluate(mod,order,ds[i],hr[i],rid)
    assert s['physical_sha256']==g.physical_sha256.iloc[i] and s['horizon_hr']==480
    assert s['independent_kernel_abs_error_hr']<1e-8
    assert np.isfinite([s[k] for k in CHECK]).all()
    assert abs(s['burden_Q4_hr']-s['burden_Q1_hr']-s['signed_Q4_minus_Q1_hr'])<1e-9
    if check_trace:
        case=f"C{len(mod['ctx']['origins'])}_D1"
        stem=FORMAL/'Formal_Trajectories/2pc50'/case/'impact-first'/rid
        side=V.read(stem.with_suffix('.json'))
        assert side['identity']['physical_sample_hash']==s['physical_sha256']
        assert side['identity']['crew_roster_hash']==list_sha(mod['ctx']['origins'])
        with np.load(V.long_path(stem.with_suffix('.npz')),allow_pickle=False) as z:
            np.testing.assert_allclose(times,z['event_time_hr'],atol=1e-10,rtol=0)
            np.testing.assert_allclose(arr['e'],z['e'],atol=1e-12,rtol=0)
    return {k:s[k] for k in ['realization_id','physical_sha256',*CHECK,'independent_kernel_abs_error_hr']}


def run():
    assert __debug__
    start=time.monotonic()
    model,ga,imp,g,meta=verify_model()
    comp=comparators(g,meta)
    meta['scenarios']={}
    prepared={}
    for case,scale,_ in CASES:
        mod,record=prepare(model,case,scale,imp,g,meta)
        prepared[case]=mod
        meta['scenarios'][case]=record
        checks=[(imp,comp[case][1])]
        if case==REF:
            checks.append((ga,g))
        for order,ref in checks:
            playback=pd.DataFrame([score(mod,order,g,i,order is imp) for i in SAMPLE])
            err=np.abs(playback[CHECK].to_numpy()-ref.iloc[SAMPLE][CHECK].to_numpy()).max()
            assert err<1e-9,(case,err)
            record[order['strategy']+'_replay']=dict(cases=SAMPLE,max_error=float(err))
    print('All four rosters, seven rule cohorts, 24 Impact-first traces and six GA anchor cases verified.',flush=True)
    if '--check' in sys.argv:
        return
    rows=[]
    for case,scale,_ in CASES:
        x=comp[case][0].copy()
        if case==REF:
            result=g
        else:
            file=HERE/(case+'_GA.csv')
            if not file.exists():
                result=pd.DataFrame([score(prepared[case],ga,g,i) for i in range(len(g))])
                result.insert(0,'resource_scenario',case)
                result.insert(1,'candidate_order_sha256',meta['sequence_sha256'])
                result.insert(2,'roster_sha256',meta['scenarios'][case]['crew_roster_sha256'])
                result.to_csv(file,index=False)
            result=pd.read_csv(file,float_precision='round_trip').set_index('realization_id',verify_integrity=True)
            assert result.resource_scenario.eq(case).all() and result.index.equals(g.index)
            assert result.physical_sha256.equals(g.physical_sha256)
            assert result.roster_sha256.eq(meta['scenarios'][case]['crew_roster_sha256']).all()
            assert result.candidate_order_sha256.eq(meta['sequence_sha256']).all()
            assert result.independent_kernel_abs_error_hr.max()<1e-8
            meta['scenarios'][case].update(result_sha256=V.sha(file),kernel_max_err_h=float(result.independent_kernel_abs_error_hr.max()))
        x[GA]=result[POP]
        assert x.shape==(1000,8) and np.isfinite(x).all().all()
        means=x.mean()
        best=means[RULES].idxmin()
        delta=x[GA]-x[best]
        rows.append(dict(resource=case,nominal=scale,actual=meta['scenarios'][case]['crew_count']/57,
                         **means.to_dict(),highest=means.idxmax(),lowest=means.idxmin(),
                         range_eight_h=means.max()-means.min(),range_seven_h=np.ptp(means[RULES]),
                         lowest_rule=best,GA_vs_lowest_rule_h=delta.mean(),
                         GA_lower=int((delta< -1e-9).sum()),GA_equal=int((delta.abs()<=1e-9).sum()),
                         GA_higher=int((delta>1e-9).sum())))
        print(case,means.idxmax(),means.idxmin(),means[GA],rows[-1]['range_eight_h'],round(time.monotonic()-start,1),flush=True)
    df=pd.DataFrame(rows)
    df.to_csv(HERE/'crew_means.csv',index=False)
    meta['summary_sha256']=V.sha(HERE/'crew_means.csv')
    meta['difference_tolerance_h']=1e-9
    V.write(HERE/'verification.json',meta)


if __name__=='__main__':
    run()
