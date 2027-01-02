"""Evaluate only the three frozen roster-specific sequences, using unchanged NHR cases."""
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import sys
import time

from search import HERE, FIXED, ARCHIVE, study, save
sys.path.insert(0, str(FIXED))
import evaluate as e
import numpy as np
import pandas as pd


def selection(case, design):
    files = [HERE/'seeds'/f'{case}_{s}.json' for s in design['seeds']]
    deadline = time.monotonic()+3600
    while not all(p.is_file() for p in files):
        if time.monotonic() > deadline:
            raise TimeoutError(case)
        time.sleep(20)
    rows = [study.read(path) for path in files]
    assert len(rows) == 20 and all(r['budget'] == 100000 and r['case']==case for r in rows)
    assert [r['seed'] for r in rows] == design['seeds']
    best = min(r['planning_hr'] for r in rows)
    winner = min((r for r in rows if r['planning_hr'] <= best+1e-9),key=lambda r:r['seed'])
    ledger = []
    for r in rows:
        assert study.identity(r['sequence']) == r['sequence_sha256']
        ledger.append({**{k:r[k] for k in ('case','seed','budget','attempts','generations',
                       'initial_pool_sha256','sequence_sha256','planning_hr')}, 'selected':r == winner})
    return winner, ledger


def score_batch(task):
    # Resolve each schedule with the production evaluator and its independent loss check.
    case, model, order, start, end = task
    result = []
    for i in range(start, end):
        ds, hours = model['banks']['evaluation']
        rid = f'2pc50__evaluation_{i:04d}'
        s = e.V.evaluate(model, order, ds[i], hours[i], rid)[0]
        assert s['horizon_hr'] == e.V.H == 480
        assert s['independent_kernel_abs_error_hr'] < 1e-8
        assert abs(s['burden_Q4_hr'] - s['burden_Q1_hr'] - s['signed_Q4_minus_Q1_hr']) < 1e-9
        result.append(dict(resource=case, sequence_sha256=order['sequence_sha256'],
            **{k:s[k] for k in ['realization_id','physical_sha256',*e.CHECK,
                                'independent_kernel_abs_error_hr']}))
    return result


def audit_plan(mod, candidate, horizon):
    from la_grid.diagnostics.standalone_ils_analysis_20261010 import production
    ds, hours = mod['banks']['planning']
    mass = mod['mapping'].weight.T @ mod['mapping'].population
    k = SimpleNamespace(ids=mod['ids'], damage=ds, duration=hours, horizon=horizon,
                        station_mass=mass, total_mass=mass.sum())
    values = np.array([production(k, mod['ctx'], candidate['sequence'], i) for i in range(64)])
    err = abs(values.mean()-candidate['planning_hr'])
    assert err < 1e-8, (err, values.mean())
    return float(err)


def write_csv(name, df):
    path = HERE / name
    payload = df.to_csv(index=False, lineterminator='\n').encode()
    if path.exists():
        assert path.read_bytes() == payload
    else:
        path.write_bytes(payload)


def main():
    assert __debug__
    design = study.read(HERE/'design.json')
    assert design['code_sha256'] == study.digest(HERE/'search.py')
    assert design['protocol_sha256'] == study.digest(ARCHIVE/'FINAL_GA_EXECUTION_PROTOCOL.json')
    winners, ledger = {}, []
    model, base, imp, anchor, meta = e.verify_model()
    fixed_meta = study.read(FIXED/'verification.json')
    assert meta['case_list_sha256'] == fixed_meta['case_list_sha256']
    assert meta['sequence_sha256'] == design['reference_sequence_sha256']
    comp = e.comparators(anchor, meta)
    assert meta['formal_summaries_sha256'] == fixed_meta['formal_summaries_sha256']
    summary = pd.read_csv(FIXED/'crew_means.csv',index_col='resource')
    previous, outcomes, files = {}, {}, []
    audit = dict(cases={}, evaluation_horizon_hr=e.V.H, planning_horizon_hr=design['horizon'],
                 evaluator_sha256=study.digest(__file__),
                 physical_cases=meta['physical_cases'], case_list_sha256=meta['case_list_sha256'],
                 planning_evaluation_overlap=meta['planning_evaluation_overlap'],
                 new_damage_draws=0, new_orders=3, fixed_reference_sha256=meta['sequence_sha256'])
    for case, scale, _ in e.CASES:
        mod, receipt = e.prepare(model, case, scale, imp, anchor, meta)
        assert receipt['crew_roster_sha256'] == design['cases'][case]['roster_sha256']
        audit['cases'][case] = receipt
        if case == e.REF:
            previous[case] = anchor
            continue
        # A roster can be evaluated once its entire seed block has finished.
        # The optimizer never imports this module or reads validation outcomes.
        candidate, scores = selection(case,design)
        winners[case] = candidate
        ledger.extend(scores)
        assert sorted(candidate['sequence']) == sorted(mod['ids'])
        receipt['planning_replay_error_hr'] = audit_plan(mod, candidate, design['horizon'])
        order = dict(candidate, strategy='GA-by-crew')
        small = {k:mod[k] for k in ('ids','ctx','mapping','banks')}
        tasks = [(case,small,order,j,j+125) for j in range(0,1000,125)]
        prev_file = FIXED / (case+'_GA.csv')
        assert study.digest(prev_file) == fixed_meta['scenarios'][case]['result_sha256']
        prev = pd.read_csv(prev_file, index_col='realization_id',float_precision='round_trip')
        assert prev.candidate_order_sha256.eq(meta['sequence_sha256']).all()
        assert prev.roster_sha256.eq(receipt['crew_roster_sha256']).all()
        assert prev.physical_sha256.equals(anchor.physical_sha256)
        previous[case] = prev
        print(case,'production replay passed for the 64 planning cases; selected seed',candidate['seed'],flush=True)
        output = HERE / f'{case}_matched.csv'
        if output.exists():
            results = pd.read_csv(output, float_precision='round_trip')
        else:
            with ProcessPoolExecutor(max_workers=4) as pool:
                results = pd.DataFrame([row for batch in pool.map(score_batch, tasks) for row in batch])
        assert len(results) == 1000 and np.isfinite(results[e.CHECK]).all().all()
        assert results.resource.eq(case).all() and results.sequence_sha256.eq(candidate['sequence_sha256']).all()
        current = results.set_index('realization_id',verify_integrity=True)
        assert current.physical_sha256.equals(anchor.physical_sha256)
        if not output.exists():
            write_csv(output.name,results)
        outcomes[case] = current
        files.append(output.name)
        print(case,'independent mean:',current[e.POP].mean(),'fixed mean:',prev[e.POP].mean(),
              'vs Impact:',(current[e.POP]-comp[case][0]['impact-first']).mean(),flush=True)
    assert winners == study.read(HERE/'selected.json')
    audit['selection_sha256'] = study.digest(HERE/'selected.json')
    rows = []
    for case, scale, _ in e.CASES:
        x = comp[case][0]
        fixed = previous[case][e.POP]
        if case == e.REF:
            current = anchor
        else:
            current = outcomes[case]
            assert current.sequence_sha256.eq(winners[case]['sequence_sha256']).all()
            assert current.physical_sha256.equals(anchor.physical_sha256)
        assert current.index.equals(x.index) and len(x) == 1000
        assert current.independent_kernel_abs_error_hr.max() < 1e-8
        audit['cases'][case]['max_check_error_hr'] = float(current.independent_kernel_abs_error_hr.max())
        means = x.mean()
        np.testing.assert_allclose(means, summary.loc[case, e.RULES].to_numpy(float), rtol=0, atol=1e-10)
        assert abs(fixed.mean()-summary.at[case,e.GA]) < 1e-9
        ga = current[e.POP]
        best = means.idxmin()
        all_eight = pd.concat([means,pd.Series({'ga-selected':ga.mean()})])
        diff = ga - x[best]
        assert np.isfinite(diff).all()
        row = dict(resource=case, nominal=scale, actual=summary.at[case,'actual'], **means.to_dict(),
                   highest_rule=means.idxmax(),lowest_rule=best,ga_fixed=fixed.mean(),
                   ga_by_crew=ga.mean(), lowest=all_eight.idxmin(),highest=all_eight.idxmax(),
                   range_seven_h=np.ptp(means.to_numpy()),range_fixed_h=summary.at[case,'range_eight_h'],
                   range_eight_h=np.ptp(all_eight.to_numpy()),ga_vs_fixed_h=(ga-fixed).mean(),
                   ga_vs_impact_h=(ga-x['impact-first']).mean(),ga_vs_best_rule_h=diff.mean(),
                   ga_lower_cases=int(diff.lt(-1e-9).sum()),ga_higher_cases=int(diff.gt(1e-9).sum()),
                   ga_equal_cases=int(diff.abs().le(1e-9).sum()),
                   paired_p05_h=diff.quantile(.05),paired_p95_h=diff.quantile(.95))
        rows.append(row)
    table = pd.DataFrame(rows)
    write_csv('seed_scores.csv', pd.DataFrame(ledger))
    write_csv('crew_comparison.csv', table)
    audit['sha256'] = {name:study.digest(HERE/name) for name in ['seed_scores.csv',*files,'crew_comparison.csv']}
    save('validation.json', audit)
    print(table[['nominal','lowest_rule','ga_fixed','ga_by_crew','ga_vs_best_rule_h',
                 'ga_lower_cases','range_eight_h']].to_string(index=False))


if __name__ == '__main__':
    main()
