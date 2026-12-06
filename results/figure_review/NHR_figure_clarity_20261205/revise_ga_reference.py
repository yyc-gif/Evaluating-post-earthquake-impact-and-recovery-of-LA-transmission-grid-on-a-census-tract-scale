"""Add the verified GA reference and a tract burden comparison without clustering."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import fitz
from revise_comparisons import (IDS, METRICS, MM, RC, WIDTH, archived_tract_deltas, axes, checked_bytes,
                                draw_resource, figure, frozen_csv, put, vector, verified_levels)
from revise_cross_group_map import BLUE, ORANGE
from matplotlib import pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd


BASE_SHA = 'bee81bdf2b4a31e0c7eab432c645a8d5c018120c3b0823e7dc49a84bc5697457'
BASELINE_COLOR = '#768b97'


def ga_reference(archive, manifest, main, independent):
    qa = archive.parent/'QA'
    receipt = json.loads((qa/'GA_Matched_Preflight.json').read_text())
    matched = json.loads((qa/'GA_Matched_Final.json').read_text())
    assert receipt['status'] == matched['status'] == 'PASS'
    ga = frozen_csv(archive, manifest, 'GA_FORMAL_MATCHED_OUTCOMES.csv').set_index('realization_id', verify_integrity=True)
    key = {'hazard': '2pc50', 'resource_scenario': 'C57_D1', 'mapping': 'M1_UTILITY_003',
           'gate': 'G1_BASELINE_050', 'horizon_hr': 480}
    assert all(main[k].eq(v).all() for k, v in key.items())
    vuln = main.query("strategy_id == 'vulnerability-first'").set_index('realization_id', verify_integrity=True)
    assert set(ga.index) == set(vuln.index) and len(ga) == matched['n'] == receipt['formal_cases'] == 1000
    assert ga.strategy_id.eq('ga-selected').all() and ga.horizon_hr.eq(480).all()
    assert ga.physical_sha256.reindex(vuln.index).equals(vuln.physical_sample_hash)
    sequence = '\n'.join(ga.physical_sha256.sort_index()) + '\n'
    assert sha256(sequence.encode()).hexdigest() == receipt['formal_case_list_sha256']
    holdout = pd.read_csv(independent, usecols=['physical_sha256'])
    assert holdout.physical_sha256.nunique() == 2000 and not set(holdout.physical_sha256).intersection(ga.physical_sha256)
    np.testing.assert_allclose(ga.burden_Q4_hr-ga.burden_Q1_hr, ga.signed_Q4_minus_Q1_hr, atol=1e-10, rtol=0)
    impact = main.query("strategy_id == 'impact-first'").set_index('realization_id', verify_integrity=True)
    for metric, record in matched['statistics'].items():
        delta = ga[metric] - impact[metric]
        np.testing.assert_allclose([delta.mean(), delta.quantile(.05), delta.quantile(.95)],
                                   [record[k] for k in ['mean_difference', 'p05', 'p95']], atol=1e-10, rtol=0)
    return ga[METRICS].mean(), receipt['candidate_order_sha256']


def quartile_components(archive, manifest, formal, main):
    t, delta = archived_tract_deltas(archive, manifest, formal, main)
    absolute = delta.add(t['B_hospital-first'], axis=0)
    baseline = t.B_Unconstrained
    columns = pd.DataFrame({'Unconstrained': baseline,
                            'Network priorities': absolute[IDS[:4]].mean(axis=1) - baseline,
                            'Community priorities': absolute[IDS[4:7]].mean(axis=1) - baseline})
    np.testing.assert_allclose(absolute[list(t.filter(regex=r'^B_.*-first$').columns.str[2:])],
                               t.filter(regex=r'^B_.*-first$'), atol=1e-8, rtol=0)
    records = {}
    for q, part in t.groupby('frozen_SOVI_quartile'):
        weights = part.Population
        avg = np.average(columns.loc[part.index], axis=0, weights=weights)
        records[q] = [*avg, len(part), weights.sum()]
        reg = main.groupby('strategy_id')['burden_' + q + '_hr'].mean()
        np.testing.assert_allclose([avg[0], avg[0]+avg[1], avg[0]+avg[2]],
                                   [reg.unconstrained, reg[IDS[:4]].mean(), reg[IDS[4:7]].mean()],
                                   atol=1e-8, rtol=0)
    assert set(records) == {'Q1', 'Q2', 'Q3', 'Q4'}
    return pd.DataFrame.from_dict(records, orient='index', columns=[*columns.columns, 'tracts', 'population'])


def draw_components(q):
    height = 64
    f = figure(height)
    put(f, 92.5, 3, 'B  Baseline and additional deficit by social-vulnerability quartile', 9.5, True)
    ys = np.arange(3, -1, -1)
    baseline = axes(f, 19, 21, 67, 26)
    baseline.barh(ys, q['Unconstrained'], color=BASELINE_COLOR, height=.55)
    baseline.set_title('Unconstrained', fontsize=8.7, fontweight='bold', pad=5)
    baseline.set(xlim=(0, 39), xticks=[0, 10, 20, 30], yticks=ys, yticklabels=q.index,
                 ylabel='Vulnerability quartile', xlabel='Mean baseline deficit (h)')
    baseline.tick_params(axis='y', length=0)
    for y, value in zip(ys, q['Unconstrained']):
        baseline.text(value+1, y, f'{value:.1f}', va='center', fontsize=8)

    added = axes(f, 103, 21, 70, 26)
    added.set_title('Additional deficit with finite crews', fontsize=8.7, fontweight='bold', pad=5)
    added.set(xlim=(0, 6.1), xticks=[0, 2, 4, 6], yticks=ys, yticklabels=[],
              xlabel='Mean difference from Unconstrained (h)')
    added.tick_params(axis='y', length=0)
    for name, offset, color in [('Network priorities', .18, BLUE), ('Community priorities', -.18, ORANGE)]:
        added.barh(ys+offset, q[name], color=color, height=.30)
        for y, value in zip(ys+offset, q[name]):
            added.text(value+.1, y, f'{value:.1f}', va='center', fontsize=7.5)
    for a in [baseline, added]:
        a.set_ylim(-.6, 3.6)
        a.spines['left'].set_visible(False)
        a.grid(axis='x', color='#dfe5e7', lw=.5)
        a.set_axisbelow(True)
    f.legend(handles=[Patch(facecolor=BLUE, label='Network priorities'),
                      Patch(facecolor=ORANGE, label='Community priorities')],
             loc='upper center', bbox_to_anchor=(138/WIDTH, 1-57/height),
             fontsize=7.6, frameon=False, ncol=2, borderaxespad=0, borderpad=0, handlelength=1.1)
    return vector(f, groups=True)


def append_spatial_panel(book, source, panel, obsolete_label):
    with fitz.open() as map_only, fitz.open() as combined:
        map_only.insert_pdf(source, from_page=5, to_page=5)
        p = map_only[0]
        # The cut falls below the map sign labels but above the former B heading.
        keep = fitz.Rect(0, 0, p.rect.width, 112*MM)
        p.add_redact_annot(fitz.Rect(0, keep.y1, p.rect.width, p.rect.height), fill=False, cross_out=False)
        p.apply_redactions(images=0, graphics=2, text=0)
        assert obsolete_label not in p.get_text()
        p.set_cropbox(keep)
        f = combined.new_page(width=keep.width, height=keep.height + panel[0].rect.height)
        f.show_pdf_page(keep, map_only, 0)
        f.show_pdf_page(fitz.Rect(0, keep.y1, f.rect.width, f.rect.height), panel, 0)
        book.insert_pdf(combined)
    return keep


def check_spatial_map(old, final, keep):
    # Verify the underlying map images separately from subpixel PDF rendering changes.
    original_images, placed_images = ([i for i in d[5].get_image_info(hashes=True) if i['bbox'][3] < keep.y1]
                                      for d in (old, final))
    assert len(original_images) == len(placed_images) == 2
    for original, placed in zip(original_images, placed_images):
        assert original['digest'] == placed['digest']
        np.testing.assert_allclose(original['bbox'], placed['bbox'], atol=.001, rtol=0)
    a, z = (d[5].get_pixmap(dpi=144, clip=keep) for d in (old, final))
    assert (a.width, a.height) == (z.width, z.height)
    x, y = (np.frombuffer(pix.samples, np.uint8).astype(np.int16) for pix in (a, z))
    assert np.abs(x-y).max() <= 6 and np.abs(x-y).mean() < .1


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ['baseline', 'archive', 'formal', 'sources', 'independent', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.archive.parent/'QA/NHR_FINAL_MANIFEST.json').read_text())['files']
    main_rows = frozen_csv(args.archive, manifest, 'main_matched_realizations.csv')
    ga, order = ga_reference(args.archive, manifest, main_rows, args.independent)
    levels = verified_levels(args.archive, args.sources)
    assert 'ga-selected' not in levels.columns
    by_quartile = quartile_components(args.archive, manifest, args.formal, main_rows)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out/'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Use a new output folder to preserve the baseline.')
    args.out.mkdir(parents=True, exist_ok=True)
    by_quartile.to_csv(args.out/'Fig06_Baseline_Additional_By_Quartile.csv', index_label='quartile')
    ga.rename_axis('metric').rename('mean_at_reference_resources').to_csv(args.out/'Fig05_Selected_GA_Reference.csv')
    print(f'GA order: {order}; reference condition only.')
    print(ga.to_string())
    print(by_quartile.to_string())
    with plt.rc_context(RC), draw_resource(levels, ga) as r, draw_components(by_quartile) as b, \
         fitz.open(stream=raw, filetype='pdf') as old, fitz.open() as new:
        new.insert_pdf(old, from_page=0, to_page=3)
        new.insert_pdf(r)
        keep = append_spatial_panel(new, old, b, 'ties occur')
        new.insert_pdf(old, from_page=6, to_page=len(old)-1)
        new.set_metadata(old.metadata)
        new.set_toc(old.get_toc())
        new.save(output, garbage=4, deflate=True)
        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in [*range(4),*range(6,14)]:
                assert old[i].get_pixmap(dpi=144).samples == final[i].get_pixmap(dpi=144).samples, i
            check_spatial_map(old, final, keep)
            s = final[5].get_text()
            assert 'social-vulnerability quartile' in s and 'ties occur' not in s and 'recovery type' not in s.lower()
            assert 'reference setting only' in final[4].get_text()
            for i in [4, 5]:
                scale = 174/WIDTH*150/72
                final[i].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(args.out/f'Fig{i+1:02}_174mm.png')
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
