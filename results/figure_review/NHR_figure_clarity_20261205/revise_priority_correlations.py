"""Relate the Fig. 6A tract differences to total deficit and social vulnerability."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import fitz
from revise_comparisons import INK, RC, WIDTH, archived_tract_deltas, axes, checked_bytes, figure, frozen_csv, put, vector
from revise_cross_group_map import contrasts
from revise_ga_reference import append_spatial_panel, check_spatial_map
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd


BASE_SHA = '8738dda2b86800ce9cf78a4f17225182c1d033dd6fffd8cdb2cdcb5dc2061de5'
OLD_HEADING = 'Tract recovery profiles at similar total deficit'
TITLE = 'Priority differences, total deficit, and social vulnerability'
X = [('mean_total_deficit_h', 'Mean total deficit (h)', (20, 55), [20, 30, 40, 50]),
     ('social_vulnerability', 'Social vulnerability score', (0, 102), [0, 25, 50, 75, 100])]
Y = 'largest_cross_group_difference_h'


def correlations(archive, formal, feature_spec):
    manifest = json.loads((archive.parent/'QA/NHR_FINAL_MANIFEST.json').read_text())['files']
    main = frozen_csv(archive, manifest, 'main_matched_realizations.csv')
    tract, relative = archived_tract_deltas(archive, manifest, formal, main)
    largest, _ = contrasts(relative)
    policies = json.loads(feature_spec.read_text())['policies']
    assert len(policies) == 5 and len(set(policies)) == 5
    total = relative[policies].add(tract['B_hospital-first'], axis=0).mean(axis=1)
    np.testing.assert_allclose(total, tract.MeanTotal5, atol=1e-8, rtol=0)
    data = pd.DataFrame({X[0][0]: total, X[1][0]: tract.SOVI_SCORE,
                         Y: largest.strongest_difference_h.abs()})
    assert len(data) == 2299 and np.isfinite(data).all().all() and data[X[1][0]].between(0, 100).all()
    stat = []
    for key, *_ in X:
        by_rank = data[[key, Y]].rank()
        x_top = data[key].ge(data[key].quantile(.75))
        y_top = data[Y].ge(data[Y].quantile(.75))
        stat.append((key, len(data), by_rank[key].corr(by_rank[Y]), int(x_top.sum()),
                     int(y_top.sum()), int((x_top & y_top).sum())))
    stats = pd.DataFrame(stat, columns=['variable', 'tracts', 'spearman_rho', 'upper_quartile_x',
                                       'upper_quartile_priority_difference', 'overlap']).set_index('variable')
    return data, stats


def draw(data, stats):
    f = figure(78)
    put(f, 92.5, 4, f'B  {TITLE}', 9.5, True)
    for j, (key, xlabel, xlim, xticks) in enumerate(X):
        a = axes(f, 21+89*j, 16, 66, 47)
        a.set(xlim=xlim, ylim=(0, 26.5), xticks=xticks, yticks=[0, 5, 10, 15, 20, 25], xlabel=xlabel)
        if j == 0:
            a.set_ylabel('Largest absolute priority difference (h)')
        assert data[key].between(*xlim).all() and data[Y].between(*a.get_ylim()).all()
        a.grid(color='#e2e7e9', linewidth=.55)
        a.set_axisbelow(True)
        a.scatter(data[key], data[Y], color='#326876', s=7.7, alpha=.34, linewidths=0, rasterized=True)
        rho = f'{stats.loc[key,"spearman_rho"]:.2f}'.replace('-', '\N{MINUS SIGN}')
        a.text(.045, .93, f'Spearman \N{GREEK SMALL LETTER RHO} = {rho}', transform=a.transAxes,
               fontsize=8.2, color=INK, va='top')
    return vector(f, dpi=350)


def main():
    parser = ArgumentParser(description=__doc__)
    for key in ('baseline', 'archive', 'formal', 'feature-spec', 'out'):
        parser.add_argument('--'+key, type=Path, required=True)
    args = parser.parse_args()
    data, stats = correlations(args.archive, args.formal, args.feature_spec)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out/'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Use a new output folder to preserve the baseline.')
    args.out.mkdir(parents=True, exist_ok=True)
    stats.to_csv(args.out/'Fig06_Priority_Difference_Correlations.csv')
    data.to_csv(args.out/'Fig06_Priority_Difference_Plot_Data.csv')
    print(stats.to_string())
    with plt.rc_context(RC), draw(data, stats) as b, fitz.open(stream=raw, filetype='pdf') as old, fitz.open() as new:
        new.insert_pdf(old, from_page=0, to_page=4)
        keep = append_spatial_panel(new, old, b, OLD_HEADING)
        new.insert_pdf(old, from_page=6, to_page=len(old)-1)
        new.set_toc(old.get_toc())
        new.set_metadata(old.metadata)
        new.save(output, garbage=4, deflate=True)
        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in [*range(5), *range(6, 14)]:
                assert old[i].get_pixmap(dpi=144).samples == final[i].get_pixmap(dpi=144).samples, i
            check_spatial_map(old, final, keep)
            text = final[5].get_text()
            assert TITLE in text and text.count('Spearman') == 2 and OLD_HEADING not in text
            scale = 174/WIDTH*150/72
            final[5].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(args.out/'Fig06_174mm.png')
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
