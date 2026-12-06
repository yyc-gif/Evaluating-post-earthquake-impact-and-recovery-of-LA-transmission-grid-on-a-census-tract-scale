"""Revise NHR Figures 4-6 using matched results and the current artwork."""

import argparse
from hashlib import sha256
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path

import fitz
import geopandas as gpd
from revise_resource import INK, METRICS, MM, PANELS, RULES, SWEEPS, WIDTH, checked_bytes, verified_levels
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, MultipleLocator
import numpy as np
import pandas as pd

BASE_SHA = '46c13378b70b0ebadaf1cec77af9de6bb6f1670bcc744d37df1b9fe6e1c2d8bd'
IDS = [r[0] for r in RULES]
NAMES = dict(zip(IDS, ('Spectral-connectivity-first', 'Degree-first', 'Betweenness-first',
                       'Closeness-first', 'Impact-first', 'Hospital-first', 'Vulnerability-first', 'Random')))
COMPONENTS = {'source_path': 'L_source_population_mass_weighted_hr', 'total_deficit': METRICS[0]}
TYPE_COLORS = {'C1': '#a1c8c4', 'C2': '#397aa0', 'C3': '#653b60'}
MATRIX_COLOR = LinearSegmentedColormap.from_list('contrast', ['#83afbf', '#f7f7f7', '#ce947b'])
MAP_COLOR = LinearSegmentedColormap.from_list('spread', ['#f5f4e9', '#91b6ca', '#235673', '#132a43'])
RC = {'font.family': 'Arial', 'font.size': 8, 'axes.labelsize': 8, 'axes.linewidth': .65,
      'pdf.fonttype': 42, 'text.color': INK, 'axes.labelcolor': INK}


def matching_matrix(archive, manifest):
    main = frozen_csv(archive, manifest, 'main_matched_realizations.csv')
    keys = ['hazard', 'resource_scenario', 'mapping', 'gate', 'horizon_hr']
    assert main[keys].drop_duplicates().values.tolist() == [
        ['2pc50', 'C57_D1', 'M1_UTILITY_003', 'G1_BASELINE_050', 480.0]]
    wide = main.pivot(index='realization_id', columns='strategy_id', values=list(COMPONENTS.values()))
    assert len(wide) == 1000 and wide.notna().all().all()
    rows = []
    for rule in IDS[:4]:
        for ref in IDS[4:7]:
            for metric, field in COMPONENTS.items():
                delta = wide[field][rule] - wide[field][ref]
                rows.append((rule, ref, metric, delta.mean(), delta.quantile(.05), delta.quantile(.95), len(delta)))
    result = pd.DataFrame(rows, columns=['policy', 'reference', 'metric', 'mean', 'p05', 'p95', 'n'])
    keys = ['policy', 'reference', 'metric']
    old = frozen_csv(archive, manifest, 'MATCHED_NETWORK_CONTRASTS.csv').set_index(keys, verify_integrity=True)
    assert len(old) == 16
    np.testing.assert_allclose(result.set_index(keys).loc[old.index, old.columns], old, atol=1e-10, rtol=0)
    return result, main


def frozen_csv(archive, manifest, name, **kwargs):
    return pd.read_csv(BytesIO(checked_bytes(archive / name, manifest['Data/' + name]['sha256'])), **kwargs)


def archived_tract_deltas(archive, manifest, formal, main):
    t = frozen_csv(archive, manifest, 'tract_metrics.csv', dtype={'tract_id': str})
    t = t.set_index('tract_id', verify_integrity=True)
    t = t.loc[t.Population.gt(0)].copy()
    a = formal / 'Formal_Results/TRACT_PAIRED_EFFECTS.parquet'
    v = formal / 'Equity_Amendment/VULNERABILITY_TRACT_EFFECTS.parquet'
    hashes = (json.loads(a.with_name('FORMAL_RESULTS_INDEX.json').read_text())['sha256']['tract'],
              json.loads(v.with_name('VULNERABILITY_RESULTS_INDEX.json').read_text())['result_sha256'][v.name])
    archive_pairs = pd.read_parquet(BytesIO(checked_bytes(a, hashes[0]))).query(
        "hazard == '2pc50' and resource_scenario == 'C57_D1' and reference_strategy == 'hospital-first'")
    vuln = pd.read_parquet(BytesIO(checked_bytes(v, hashes[1]))).query(
        "hazard == '2pc50' and reference_strategy == 'hospital-first'")
    assert archive_pairs.valid_paired_realizations.eq(1000).all() and vuln.valid_realizations.eq(1000).all()
    wide = archive_pairs.pivot(index='tract_id', columns='strategy_id', values='paired_mean_delta_burden_hr').loc[t.index]
    np.testing.assert_allclose(wide['direct-community'], wide['impact-first'], atol=1e-8, rtol=0)
    wide['hospital-first'] = 0.
    wide['vulnerability-first'] = vuln.set_index('tract_id', verify_integrity=True).loc[t.index, 'mean_paired_delta_burden_hr']
    wide = wide[IDS]
    assert wide.notna().all().all() and len(wide) == 2299
    for k in ['impact-first', 'vulnerability-first', 'degree-first', 'betweenness-first']:
        np.testing.assert_allclose(wide[k], t['B_' + k] - t['B_hospital-first'], atol=1e-8, rtol=0)
    regional = main.groupby('strategy_id')[METRICS[0]].mean()
    np.testing.assert_allclose(np.average(wide, weights=t.Population, axis=0),
                               regional.loc[IDS] - regional['hospital-first'], atol=1e-8, rtol=0)
    return t, wide


def all_tract_pairs(archive, manifest, formal, membership, main):
    t, wide = archived_tract_deltas(archive, manifest, formal, main)
    c = pd.read_csv(membership, dtype={'tract_id': str}).query("model == 'P2_K3'")
    c = c.set_index('tract_id', verify_integrity=True)
    assert set(t.index) == set(c.index) and t.community_id.equals(c.class_id.reindex(t.index))

    pairs = list(combinations(IDS, 2))
    signed = np.column_stack([wide[x] - wide[y] for x, y in pairs])
    magnitudes = abs(signed)
    t['spread_h'] = magnitudes.max(axis=1)
    np.testing.assert_allclose(t.spread_h, wide.max(axis=1) - wide.min(axis=1), atol=1e-10, rtol=0)
    assert len(pairs) == 28
    t['number_of_extreme_pairs'] = np.isclose(magnitudes, t.spread_h.to_numpy()[:, None], atol=1e-10, rtol=0).sum(axis=1)
    t['lower_deficit_rules'] = (wide.sub(wide.min(axis=1), axis=0).abs() < 1e-10).apply(
        lambda r: ';'.join(r.index[r]), axis=1)
    t['higher_deficit_rules'] = (wide.sub(wide.max(axis=1), axis=0).abs() < 1e-10).apply(
        lambda r: ';'.join(r.index[r]), axis=1)
    threshold = t.spread_h.quantile(.75)
    t['upper_quarter'] = t.spread_h.ge(threshold)
    by_type = t.groupby('community_id').upper_quarter.agg(['size', 'sum', 'mean'])
    assert by_type['size'].to_dict() == {'C1': 1235, 'C2': 428, 'C3': 636}
    return t, by_type, threshold


def figure(height):
    return plt.figure(figsize=(WIDTH/25.4, height/25.4))


def put(f, x, y, text, size=8, bold=False, align='center'):
    return f.text(x/WIDTH, 1-y/(f.get_figheight()*25.4), text, fontsize=size,
                  ha=align, va='top', fontweight='bold' if bold else 'normal')


def axes(f, x, y, w, h):
    height = f.get_figheight()*25.4
    a = f.add_axes((x/WIDTH, 1-(y+h)/height, w/WIDTH, h/height))
    a.spines[['top', 'right']].set_visible(False)
    a.tick_params(length=2.3, pad=2)
    return a


def vector(f, groups=None, dpi=300):
    f.canvas.draw()
    renderer = f.canvas.get_renderer()
    boxes = [p.get_window_extent(renderer) for p in [*f.texts, *f.legends]]
    boxes.extend(a.get_tightbbox(renderer) for a in f.axes if a.axison)
    for box in boxes:
        assert f.bbox.contains(*box.p0) and f.bbox.contains(*box.p1), box
    if groups:
        for k, box in enumerate(boxes):
            assert not any(box.overlaps(p) for p in boxes[:k]), box
    raw = BytesIO()
    f.savefig(raw, format='pdf', dpi=dpi, metadata={'CreationDate': None, 'ModDate': None})
    plt.close(f)
    return fitz.open(stream=raw.getvalue(), filetype='pdf')


def draw_matrix(result):
    f = figure(49)
    put(f, 92.5, 2, 'I  Network priorities compared with community priorities', 9.5, True)
    put(f, 92.5, 8, 'Mean paired deficit difference (h): row relative to column')
    wide = result.pivot(index='policy', columns=['metric', 'reference'], values='mean')
    order = pd.MultiIndex.from_product([list(COMPONENTS), IDS[4:7]])
    z = wide.loc[IDS[:4], order].to_numpy()
    limit = np.ceil(np.abs(z).max())
    norm = TwoSlopeNorm(0, -limit, limit)
    for j, metric in enumerate(['Source-path deficit', 'Overall service deficit']):
        x = 44 + 70*j
        put(f, x + 33.5, 14, metric, 8.5, True)
        a = axes(f, x, 25, 67, 21)
        a.imshow(z[:, j*3:j*3+3], aspect='auto', cmap=MATRIX_COLOR, norm=norm, interpolation='none')
        a.set_xticks(range(3), ['Impact-first', 'Hospital-first', 'Vulnerability-first'], fontsize=7.2)
        a.tick_params(axis='x', labeltop=True, labelbottom=False, length=0, pad=2)
        a.set_yticks(range(4), [NAMES[k] for k in IDS[:4]] if j == 0 else ['']*4, fontsize=7.7)
        a.tick_params(axis='y', length=0, pad=3)
        a.set_xticks(np.arange(-.5, 3), minor=True)
        a.set_yticks(np.arange(-.5, 4), minor=True)
        a.tick_params(which='minor', length=0)
        a.grid(which='minor', color='white', linewidth=.75)
        a.spines[:].set_visible(False)
        for row, col in np.ndindex(4, 3):
            s = f'{z[row, 3*j+col]:+.2f}'.replace('-', '\N{MINUS SIGN}')
            a.text(col, row, s, ha='center', va='center', fontsize=8.6)
    return vector(f, groups=True)


def draw_resource(values, ga=None):
    height = 225 if ga is not None else 218
    f = figure(height)
    rows = [(METRICS[0], 'Overall deficit', 'Mean deficit (h)'), *PANELS]
    deficits = values.loc[values.index.get_level_values('metric').isin([METRICS[i] for i in (0, 1, 3)])]
    for j, (xlabel, cases, xs) in enumerate(SWEEPS):
        x = 17 + 88*j
        put(f, x+35.5, 6, xlabel, 9, True)
        for i, (metric, heading, ylabel) in enumerate(rows):
            a = axes(f, x, 20+44*i, 71, 30)
            wide = values.xs(metric, level='metric')
            difference = metric.startswith('signed_')
            scale = wide if difference else deficits
            low, high = scale.min().min(), scale.max().max()
            pad = .08 * (high - low)
            a.set(ylim=(low-pad, high+pad), xticks=xs, xticklabels=[f'{v:.2f}' for v in xs],
                  ylabel=ylabel if not j else '')
            a.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True) if difference else MultipleLocator(10))
            a.set_axisbelow(True)
            a.grid(axis='y', color='#dfe5e7', lw=.5)
            if difference:
                a.axhline(0, color='#7f8c90', ls='--', lw=.65)
            for k, color, style, marker in RULES:
                a.plot(xs, wide.loc[cases,k], color=color, ls=style, marker=marker, lw=.9, ms=3.3)
            if ga is not None:
                assert 1 in xs and low-pad < ga[metric] < high+pad
                a.plot([1], [ga[metric]], marker='d', markersize=5.4, markerfacecolor='none',
                       markeredgecolor='#24565f', markeredgewidth=1.1, linestyle='none', zorder=6)
            a.set_title(f'{chr(65 + 2*i + j)}  {heading}', fontsize=9.5, fontweight='bold', pad=5)
    groups = [(48, 'Network priorities', RULES[:4], 2), (128, 'Community priorities', RULES[4:7], 2),
              (171, 'Baseline', RULES[7:], 1)]
    for x, label, rules, cols in groups:
        put(f, x, 195, label, 8.5, True)
        handles = [Line2D([], [], color=c, ls=s, marker=m, lw=.9, ms=3.3, label=NAMES[k])
                   for k, c, s, m in rules]
        f.legend(handles=handles, loc='upper center', bbox_to_anchor=(x/WIDTH, 1-202/height),
                 ncol=cols, frameon=False, borderaxespad=0, borderpad=0, handlelength=1.55,
                 handletextpad=.45, columnspacing=.85, fontsize=7.6, labelspacing=.31)
    if ga is not None:
        handle = Line2D([], [], marker='d', markersize=5.4, markerfacecolor='none',
                        markeredgecolor='#24565f', markeredgewidth=1.1, linestyle='none')
        f.legend(handles=[handle], labels=['Selected GA (reference setting only)'], loc='upper center',
                 bbox_to_anchor=(.5, 1-215/height), frameon=False, borderaxespad=0, borderpad=0,
                 handlelength=1.55, handletextpad=.45, fontsize=7.6)
    return vector(f, groups=True)


def draw_spatial(t, by_type, threshold, geo):
    g = gpd.read_file(geo / 'LA_Tracts_With_Population.shp').to_crs(3310)
    g['tract_id'] = g.GEOID.astype(str).str.zfill(11)
    domain = pd.read_csv(geo / 'Tracts_Within_Expanded_Area.csv', usecols=['GEOID'], dtype=str)
    g = g[g.tract_id.isin(domain.GEOID)].set_index('tract_id', verify_integrity=True).join(t[['spread_h']])
    assert len(g) == 2315 and g.spread_h.notna().sum() == 2299
    f = figure(146)
    put(f, 92.5, 6, 'A  Largest difference in mean service deficit by tract', 9.5, True)
    a = axes(f, 36, 13, 113, 79)
    a.set_rasterization_zorder(1.5)
    norm = Normalize(0, 25)
    assert g.spread_h.max() < norm.vmax
    g.plot(ax=a, color='#e9ecee', edgecolor='none', zorder=0)
    g.dropna(subset=['spread_h']).plot(ax=a, column='spread_h', cmap=MAP_COLOR, norm=norm,
                                     edgecolor='face', linewidth=.1, zorder=1)
    gpd.GeoSeries([g.geometry.union_all().boundary], crs=g.crs).plot(ax=a, color='#788991', lw=.55, zorder=2)
    xmin, ymin, xmax, ymax = g.total_bounds
    dx, dy = xmax-xmin, ymax-ymin
    a.set(xlim=(xmin-.018*dx, xmax+.018*dx), ylim=(ymin-.018*dy, ymax+.018*dy), aspect='equal')
    a.set_axis_off()
    cax = axes(f, 44, 93, 97, 2.8)
    cb = f.colorbar(plt.cm.ScalarMappable(cmap=MAP_COLOR, norm=norm), cax=cax, orientation='horizontal')
    cb.set_ticks([0, 5, threshold, 20, 25], labels=['0', '5', f'{threshold:.2f}', '20', '25'])
    cax.axvline(threshold, color=INK, lw=1.0)
    cb.set_label('Highest minus lowest mean deficit across eight rules (h)', labelpad=2)

    b = axes(f, 27, 116, 133, 19)
    b.set_title('B  Tracts in the highest quarter of mapped differences, by recovery type',
                fontsize=9.5, fontweight='bold', pad=6)
    positions = np.arange(2, -1, -1)
    percentages = by_type['mean']*100
    b.barh(positions, percentages, height=.57, color=[TYPE_COLORS[k] for k in by_type.index], zorder=2)
    for y, pct in zip(positions, percentages):
        b.text(pct + 1, y, f'{pct:.1f}%', va='center', fontsize=8)
    b.set(xlim=(0, 60), xticks=[0, 10, 20, 30, 40, 50, 60], ylim=(-.58, 2.58),
          yticks=positions, yticklabels=by_type.index, xlabel='Share of tracts within each recovery type (%)')
    b.spines['left'].set_visible(False)
    b.tick_params(axis='y', length=0)
    return vector(f)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['baseline', 'archive', 'sources', 'formal', 'membership', 'geo', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.archive.parent / 'QA/NHR_FINAL_MANIFEST.json').read_text())['files']
    matrix, main_results = matching_matrix(args.archive, manifest)
    t, by_type, threshold = all_tract_pairs(args.archive, manifest, args.formal, args.membership, main_results)
    levels = verified_levels(args.archive, args.sources)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out/'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Preserve the baseline by exporting in a new folder.')
    args.out.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(args.out/'Fig04_Network_Community_Matrix.csv', index=False)
    by_type.to_csv(args.out/'Fig06_Highest_Quarter_by_Recovery_Type.csv')
    t[['Population','community_id','spread_h','upper_quarter','number_of_extreme_pairs',
       'lower_deficit_rules','higher_deficit_rules']].to_csv(args.out/'Fig06_All_Pair_Extrema.csv')

    with plt.rc_context(RC), fitz.open(stream=raw, filetype='pdf') as old, fitz.open() as new, \
         draw_matrix(matrix) as m, draw_resource(levels) as r, draw_spatial(t, by_type, threshold, args.geo) as s:
        new.insert_pdf(old, from_page=0, to_page=3)
        p = new[3]
        media = p.mediabox
        media.y0 -= 43*MM
        p.set_mediabox(media)
        saved = fitz.Rect(0, 0, p.rect.width, 277*MM)
        p.show_pdf_page(fitz.Rect(0, saved.y1, p.rect.width, p.rect.height), m, 0)
        new.insert_pdf(r)
        new.insert_pdf(s)
        new.insert_pdf(old, from_page=6, to_page=len(old)-1)
        new.set_metadata(old.metadata)
        new.set_toc(old.get_toc())
        new.save(output, garbage=4, deflate=True)
        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in [0, 1, 2, 3, *range(6, 14)]:
                clip = saved if i == 3 else None
                assert final[i].get_pixmap(dpi=144, clip=clip).samples == old[i].get_pixmap(dpi=144, clip=clip).samples, i
            for i in [3, 4, 5]:
                zoom = 174/WIDTH*150/72
                final[i].get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(args.out/f'Fig{i+1:02}_174mm.png')
    print(f'Upper-quartile cutoff: {threshold:.8f} h; pooled fraction: {t.upper_quarter.mean():.8f}')
    print(by_type.to_string())
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
