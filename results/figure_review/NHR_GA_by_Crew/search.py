"""Repeat the frozen random-only GA separately for three alternative crew rosters."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODEL = ROOT / '_gaf12'
DIAG = MODEL / 'results/diagnostics'
ARCHIVE = DIAG / 'pure_random_ga_final_20261011'
FIXED = HERE.parent / 'NHR_GA_Crew'
sys.path.insert(0, str(DIAG / 'ga_random_initialization_isolation_20261011'))
for name in ['OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS']:
    os.environ[name] = '1'
import study


def save(path, data):
    dest = HERE / path
    content = json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n'
    if dest.exists():
        assert json.loads(content) == study.read(dest), dest
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.partial')
    tmp.write_text(content, encoding='utf-8', newline='\n')
    tmp.replace(dest)


def configure():
    import numpy as np
    from la_grid.revision import r1_equity_amendment_execute as amend
    from la_grid.diagnostics.standalone_ils_analysis_20261010 import production
    from la_grid.diagnostics.ga_search_budget_sensitivity import per_sample
    p = study.read(ARCHIVE / 'FINAL_GA_EXECUTION_PROTOCOL.json')
    selected = study.read(ARCHIVE / 'FINAL_RANDOM_GA_CANDIDATE.json')
    fixed = study.read(FIXED / 'verification.json')
    assert __debug__ and study.digest(study.__file__) == p['implementation_sha256']
    assert study.digest(MODEL/'src/la_grid/diagnostics/ga_variant_engine.py') == p['engine_sha256']
    assert p['run_seeds'] == study.MAIN and p['distinct_budget_per_run'] == 100000
    k, impact, identity = study.load_model()
    normalized = []
    for path, digest in identity['files_sha256'].items():
        expected = p['model_identity']['files_sha256'][path]
        if digest != expected:
            assert path.endswith(('.py', '.json'))
            raw = study.lp(MODEL/path).read_bytes()
            assert hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest() == expected
            normalized.append(path)
    assert {**identity, 'files_sha256': p['model_identity']['files_sha256']} == p['model_identity']
    assert study.identity(selected['sequence']) == fixed['sequence_sha256']
    assert abs(-k.score(selected['sequence']) - selected['planning_objective_hr']) < 1e-9
    ctx, _, _ = amend.execution_context(k.ids)
    lookup = {str(s): i for i, s in enumerate(ctx['base'].index)}
    kernels, audit = {}, {}
    for case, scale, duration in sorted(amend.CASES, key=lambda x:x[1]):
        if duration != 1:
            continue
        roster = ctx['origins'] if scale == 1 else amend._scale_sensitivity_crew_origins(ctx['origins'], scale)
        roster_digest = study.identity(roster)
        assert fixed['scenarios'][case]['crew_roster_sha256'] == roster_digest
        kk = copy.copy(k)
        kk.origin_index = np.array([lookup[str(x)] for x in roster], dtype=np.int64)
        if scale == 1:
            np.testing.assert_array_equal(kk.origin_index, k.origin_index)
        else:
            kernels[case] = kk
        vals = per_sample(kk, impact)
        assert abs(np.mean(vals) + kk.score(impact)) < 1e-9
        err = max(abs(vals[i] - production(kk, dict(ctx, origins=roster), impact, i))
                  for i in [0, 15, 63])
        assert err < 1e-8
        audit[case] = dict(roster_sha256=roster_digest, nominal=scale, crew_count=len(roster),
                           impact_replay_error_hr=err, impact_planning_hr=float(np.mean(vals)),
                           fixed_planning_hr=-kk.score(selected['sequence']))
    assert set(kernels) == {'C29_D1', 'C86_D1', 'C114_D1'}
    data = dict(protocol_sha256=study.digest(ARCHIVE/'FINAL_GA_EXECUTION_PROTOCOL.json'),
                code_sha256=study.digest(__file__), normalized_CRLF=normalized, cases=audit,
                seeds=p['run_seeds'], budget=p['distinct_budget_per_run'], horizon=k.horizon,
                planning_samples=len(k.damage), reference_sequence_sha256=fixed['sequence_sha256'],
                selection='Within each roster, lowest mean loss over the original 64 planning cases; '
                          'within 1e-9 h choose lowest seed. No use of validation data.',
                reference='C57_D1 retained as originally selected, not searched again')
    save('design.json', data)
    return kernels, data


def initialize(kernels):
    import psutil
    global local_kernels
    local_kernels = kernels
    if os.name == 'nt':
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)


def run_one(case, seed, budget):
    k = local_kernels[case]
    captured = {}
    ga = study.engine('PURE_RANDOM_GA', None, captured)
    result = ga.run_search(items=k.ids, incumbents={}, objective=k.score, seed=seed,
                           config=study.config(), max_evaluations=budget, folder=None,
                           quality=None, checkpoints=(20000, 50000, budget))
    state = result['state']
    assert captured['initial_sequences'] == captured['common_random_pool']
    assert len(set(captured['initial_hashes'])) == 100 and not captured['archive_before_first_evaluation']
    assert state['lookup_calls'] == state['restart_count'] == 0
    assert len(result['cache']) == state['expensive_calls'] == budget
    best = result['best_sequence']
    assert result['best_fitness'] == max(result['cache'].values())
    return dict(case=case, seed=seed, sequence=list(best), sequence_sha256=study.identity(best),
                initial_pool_sha256=study.identity(captured['initial_hashes']),
                budget=budget, attempts=state['attempts'], generations=state['generation'],
                checkpoints_hr=[row['best_service_loss_hr'] for row in result['budget_rows']],
                planning_hr=-result['best_fitness'])


def main(workers):
    start = time.monotonic()
    kernels, design = configure()
    print('Planning inputs, four rosters, production parity and original GA verified.', flush=True)
    records, pending = {}, []
    for case in kernels:
        for seed in design['seeds']:
            path = HERE / 'seeds' / f'{case}_{seed}.json'
            if path.exists():
                records[case,seed] = study.read(path)
            else:
                pending.append((case,seed,path))
    if pending:
        print(f'{len(pending)} searches; {workers} workers; reference roster reused', flush=True)
        with ProcessPoolExecutor(max_workers=workers, initializer=initialize, initargs=(kernels,)) as pool:
            jobs = {pool.submit(run_one, c, seed, design['budget']):(c,seed,path)
                    for c,seed,path in pending}
            for f in as_completed(jobs):
                case,seed,path = jobs[f]
                rec = f.result()
                save(path, rec)
                records[case,seed] = rec
                print(f'{len(records)}/60 {case} {seed}: {rec["planning_hr"]:.7f} h '
                      f'({time.monotonic()-start:.0f} s)', flush=True)
    selected = {}
    for seed in design['seeds']:
        assert len({records[c,seed]['initial_pool_sha256'] for c in kernels}) == 1
    for case,k in kernels.items():
        candidates = [records[case,seed] for seed in design['seeds']]
        for seed,r in zip(design['seeds'],candidates):
            assert r['seed'] == seed and r['case'] == case and r['budget'] == design['budget']
            assert study.identity(r['sequence']) == r['sequence_sha256']
            assert abs(-k.score(r['sequence']) - r['planning_hr']) < 1e-9
        minimum = min(r['planning_hr'] for r in candidates)
        selected[case] = min((r for r in candidates if r['planning_hr'] <= minimum + 1e-9),
                             key=lambda r:r['seed'])
    save('selected.json', selected)
    print('Selected and frozen:', [(c,r['seed'],r['planning_hr']) for c,r in selected.items()])


if __name__ == '__main__':
    import psutil
    n = min(20, psutil.cpu_count(logical=False)-3, int(psutil.virtual_memory().available/700e6))
    assert 0 < n <= 20
    with TemporaryDirectory(prefix='nhr_crew_') as cache:
        os.environ['NUMBA_CACHE_DIR'] = cache
        main(n)
