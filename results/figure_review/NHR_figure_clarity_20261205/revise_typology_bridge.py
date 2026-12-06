"""Show the tract-level recovery features in Fig. 6 before the Fig. 7 typology."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import fitz
from revise_comparisons import INK, RC, WIDTH, axes, checked_bytes, figure, frozen_csv, put, vector
from revise_ga_reference import append_spatial_panel, check_spatial_map
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
import numpy as np


BASE_SHA = '86211373dff1224ec4967f5af88164854a37fba3183f59e60111eeffea763214'
FIELDS = ['B_Unconstrained', 'MeanDelta', 'SOVI_SCORE']


def tract_profiles(archive, spec_path):
    spec = json.loads(spec_path.read_text())
    assert set(FIELDS).issubset(spec['features']) and spec['cohort_rule'] == 'Frozen formal Population > 0'
    assert spec['frozen_setup'] == ['2pc50', 'C57_D1', 'M1_UTILITY_003', 'G1_BASELINE_050', '480 h',
                                   '1000 matched realizations']
    manifest = json.loads((archive.parent/'QA/NHR_FINAL_MANIFEST.json').read_text())['files']
    t = frozen_csv(archive, manifest, 'tract_metrics.csv', dtype={'tract_id': str})
    t = t.set_index('tract_id', verify_integrity=True).query('Population > 0')
    fields = ['B_' + k for k in spec['policies']]
    assert len(fields) == 5 and len(t) == 2299 and np.isfinite(t[FIELDS]).all().all()
    assert t.SOVI_SCORE.between(0, 100).all()
    np.testing.assert_allclose(t[fields].mean(axis=1), t.MeanTotal5, atol=1e-10, rtol=0)
    np.testing.assert_allclose(t.B_Unconstrained + t.MeanDelta, t.MeanTotal5, atol=1e-10, rtol=0)
    total = int(round(t.MeanTotal5.median()))
    near = t.loc[t.MeanTotal5.round(1).eq(total)].sort_values('B_Unconstrained')
    assert len(near) > 2
    return t[FIELDS], near.iloc[[0, -1]][[*FIELDS, 'MeanTotal5']], total


def draw_profiles(t, examples, total):
    height = 81
    f = figure(height)
    put(f, 92.5, 4, 'B  Tract recovery profiles at similar total deficit', 9.5, True)
    a = axes(f, 23, 16, 132, 53)
    a.set(xlim=(19, 45), ylim=(0, 21), xticks=[20, 25, 30, 35, 40, 45], yticks=[0, 5, 10, 15, 20],
          xlabel='Unconstrained deficit (h)', ylabel='Additional deficit (h)')
    assert t.B_Unconstrained.between(*a.get_xlim()).all() and t.MeanDelta.between(*a.get_ylim()).all()
    a.grid(color='#e2e7e9', linewidth=.55)
    a.set_axisbelow(True)
    cmap = LinearSegmentedColormap.from_list('vulnerability', plt.colormaps['viridis'](np.linspace(.06, .93, 256)))
    norm = Normalize(0, 100)
    rng = np.random.default_rng(42)
    ordered = t.iloc[rng.permutation(len(t))]
    a.scatter(ordered.B_Unconstrained, ordered.MeanDelta, c=ordered.SOVI_SCORE, cmap=cmap, norm=norm,
              s=7, alpha=.7, linewidths=0, rasterized=True, zorder=2)
    line = np.array([a.get_xlim()[0], total])
    a.plot(line, total-line, color='#4b5a61', lw=.9, ls='--', zorder=3)
    a.annotate(f'{total} h total deficit', (21.1, total-21.1), xytext=(20.2, 16.6), fontsize=7.8,
               arrowprops={'arrowstyle': '-', 'color': '#4b5a61', 'lw': .65})
    a.scatter(examples.B_Unconstrained, examples.MeanDelta, marker='o', s=31, facecolors='white',
              edgecolors=INK, linewidths=1.05, zorder=5)
    for row, xytext in zip(examples.itertuples(), [(22.8, 9.4), (35.3, 3.0)]):
        a.annotate(f'{row.B_Unconstrained:.1f} + {row.MeanDelta:.1f} h',
                   (row.B_Unconstrained, row.MeanDelta), xytext=xytext, fontsize=8, zorder=6,
                   bbox={'facecolor': 'white', 'edgecolor': 'none', 'pad': 1.25},
                   arrowprops={'arrowstyle': '-', 'color': INK, 'lw': .65})

    cax = axes(f, 160, 22, 2.9, 38)
    cb = f.colorbar(plt.cm.ScalarMappable(cmap=cmap, norm=norm), cax=cax, ticks=[0, 25, 50, 75, 100])
    cb.set_label('Social vulnerability score', labelpad=3)
    return vector(f, dpi=350)


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ['baseline', 'archive', 'feature-spec', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    t, examples, total = tract_profiles(args.archive, args.feature_spec)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out/'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Use a new output folder to preserve the baseline.')
    args.out.mkdir(parents=True, exist_ok=True)
    examples.to_csv(args.out/'Fig06_Example_Tract_Profiles.csv')
    print(examples.to_string())
    print(f'Baseline/additional Pearson r: {t.B_Unconstrained.corr(t.MeanDelta):.6f}')
    with plt.rc_context(RC), draw_profiles(t, examples, total) as b, fitz.open(stream=raw, filetype='pdf') as old, \
         fitz.open() as new:
        new.insert_pdf(old, from_page=0, to_page=4)
        keep = append_spatial_panel(new, old, b, 'Baseline and additional deficit by social-vulnerability quartile')
        new.insert_pdf(old, from_page=6, to_page=len(old)-1)
        new.set_metadata(old.metadata)
        new.set_toc(old.get_toc())
        new.save(output, garbage=4, deflate=True)
        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in [*range(5), *range(6, 14)]:
                assert old[i].get_pixmap(dpi=144).samples == final[i].get_pixmap(dpi=144).samples, i
            check_spatial_map(old, final, keep)
            s = final[5].get_text()
            assert 'Baseline and additional deficit by social-vulnerability quartile' not in s
            assert 'Social vulnerability score' in s and f'{total} h total deficit' in s
            scale = 174/WIDTH*150/72
            final[5].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(args.out/'Fig06_174mm.png')
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
