"""Update only Fig. 6 using all network-versus-community priority pairs."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import fitz
import geopandas as gpd
from revise_comparisons import (IDS, MM, RC, WIDTH, archived_tract_deltas, axes, checked_bytes,
                                figure, frozen_csv, put, vector)
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd


BASE_SHA = 'b5ce5e3bda952a4ef863aefc232c41ce46a8dcb5a3888d7f4507a3bb9df4d5e6'
LABELS = ['Network lower in every pair', 'Direction varies or ties occur', 'Community lower in every pair']
BLUE, ORANGE = '#286795', '#ac502d'
CMAP = LinearSegmentedColormap.from_list('cross_group', [BLUE, '#96bbcd', '#f6f6f4', '#ebb493', ORANGE])


def contrasts(wide):
    pairs = list(product(IDS[:4], IDS[4:7]))
    assert len(pairs) == 12 and not set(IDS[:4]).intersection(IDS[4:7])
    delta = np.column_stack([wide[n] - wide[c] for n, c in pairs])
    low = delta.min(axis=1)
    high = delta.max(axis=1)
    tol = 1e-10
    # The extrema can also be found from the two independent groups.
    np.testing.assert_allclose(low, wide[IDS[:4]].min(axis=1) - wide[IDS[4:7]].max(axis=1), atol=tol, rtol=0)
    np.testing.assert_allclose(high, wide[IDS[:4]].max(axis=1) - wide[IDS[4:7]].min(axis=1), atol=tol, rtol=0)
    at_maximum = np.isclose(np.abs(delta), np.abs(delta).max(axis=1)[:, None], atol=tol, rtol=0)
    opposing_ties = np.any(at_maximum & (delta < -tol), axis=1) & np.any(at_maximum & (delta > tol), axis=1)
    if opposing_ties.any():
        raise ValueError('Equal extreme magnitudes in both directions require a separate map category.')
    sign_and_value = delta[np.arange(len(wide)), np.argmax(np.abs(delta), axis=1)]
    group = np.select([high < -tol, low > tol], [LABELS[0], LABELS[2]], default=LABELS[1])
    result = pd.DataFrame({'strongest_difference_h': sign_and_value, 'min_difference_h': low,
                           'max_difference_h': high, 'direction_across_pairs': group}, index=wide.index)
    result['extreme_pairs'] = ['; '.join(f'{n}/{c}' for (n, c), use in zip(pairs, row) if use)
                               for row in at_maximum]
    counts = result.direction_across_pairs.value_counts().reindex(LABELS, fill_value=0)
    assert counts.sum() == len(wide) == 2299
    return result, pd.DataFrame({'tracts': counts, 'percent': 100*counts/len(wide)})


def draw(delta, summary, geo):
    g = gpd.read_file(geo/'LA_Tracts_With_Population.shp').to_crs(3310)
    g['tract_id'] = g.GEOID.astype(str).str.zfill(11)
    domain = pd.read_csv(geo/'Tracts_Within_Expanded_Area.csv', usecols=['GEOID'], dtype=str)
    g = g[g.tract_id.isin(domain.GEOID)].set_index('tract_id', verify_integrity=True).join(delta)
    assert len(g) == 2315 and g.strongest_difference_h.notna().sum() == len(delta)
    f = figure(154)
    put(f, 92.5, 6, 'A  Largest network–community deficit difference by tract', 9.5, True)
    a = axes(f, 36, 13, 113, 79)
    a.set_rasterization_zorder(1.5)
    limit = 5*np.ceil(g.strongest_difference_h.abs().max()/5)
    norm = TwoSlopeNorm(0, -limit, limit)
    g.plot(ax=a, color='#e9ecee', edgecolor='none', zorder=0)
    g.dropna(subset=['strongest_difference_h']).plot(ax=a, column='strongest_difference_h', cmap=CMAP,
                                                      norm=norm, edgecolor='face', linewidth=.1, zorder=1)
    gpd.GeoSeries([g.geometry.union_all().boundary], crs=g.crs).plot(ax=a, color='#788991', lw=.55, zorder=2)
    xmin, ymin, xmax, ymax = g.total_bounds
    dx, dy = xmax - xmin, ymax - ymin
    a.set(xlim=(xmin-.018*dx, xmax+.018*dx), ylim=(ymin-.018*dy, ymax+.018*dy), aspect='equal')
    a.set_axis_off()
    cax = axes(f, 42, 94, 101, 2.8)
    cb = f.colorbar(plt.cm.ScalarMappable(cmap=CMAP, norm=norm), cax=cax, orientation='horizontal',
                    ticks=np.linspace(-limit, limit, 5))
    cb.set_label('Network priority minus community priority (h)', labelpad=2)
    put(f, 42, 107, 'Lower with network priority', 7.8, align='left')
    put(f, 143, 107, 'Lower with community priority', 7.8, align='right')

    b = axes(f, 64, 124, 106, 19)
    b.set_title('B  Does the same group have lower deficit across all 12 pairs?', fontsize=9.5,
                fontweight='bold', pad=6, x=(92.5-64)/106)
    y = np.arange(2, -1, -1)
    b.barh(y, summary.percent, height=.57, color=[BLUE, '#aab1b5', ORANGE])
    for row, pct in zip(y, summary.percent):
        b.text(pct+1.35, row, f'{pct:.1f}%', va='center', fontsize=8)
    b.set(xlim=(0, 90), xticks=[0, 20, 40, 60, 80], ylim=(-.58, 2.58), yticks=y, yticklabels=LABELS,
          xlabel='Share of populated tracts')
    b.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    b.spines['left'].set_visible(False)
    b.tick_params(axis='y', length=0)
    return vector(f)


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ['baseline', 'archive', 'formal', 'geo', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.archive.parent/'QA/NHR_FINAL_MANIFEST.json').read_text())['files']
    main_results = frozen_csv(args.archive, manifest, 'main_matched_realizations.csv')
    _, wide = archived_tract_deltas(args.archive, manifest, args.formal, main_results)
    delta, summary = contrasts(wide)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out/'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Use a new output folder to preserve the review baseline.')
    args.out.mkdir(parents=True, exist_ok=True)
    delta.to_csv(args.out/'Fig06_Cross_Group_Tract_Extrema.csv')
    summary.to_csv(args.out/'Fig06_Cross_Group_Consistency.csv', index_label='direction')
    with plt.rc_context(RC), draw(delta, summary, args.geo) as fig, fitz.open(stream=raw, filetype='pdf') as old, \
         fitz.open() as new:
        new.insert_pdf(old, from_page=0, to_page=4)
        new.insert_pdf(fig)
        new.insert_pdf(old, from_page=6, to_page=len(old)-1)
        new.set_metadata(old.metadata)
        new.set_toc(old.get_toc())
        new.save(output, garbage=4, deflate=True)
        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in [*range(5), *range(6, 14)]:
                assert old[i].get_pixmap(dpi=144).samples == final[i].get_pixmap(dpi=144).samples, i
            page = final[5]
            assert 'recovery type' not in page.get_text().lower()
            assert '12 pairs' in page.get_text()
            zoom = 174/WIDTH*150/72
            page.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(args.out/'Fig06_174mm.png')
    print(summary.to_string())
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
