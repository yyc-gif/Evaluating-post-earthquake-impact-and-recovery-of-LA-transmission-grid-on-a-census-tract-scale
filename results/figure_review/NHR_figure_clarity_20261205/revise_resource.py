"""Replace only Fig. 5C-H with the archived per-strategy mean outcomes."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import fitz
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd


MM = 72 / 25.4
WIDTH, HEIGHT, TOP = 185, 226, 81
INK = '#212b31'
RULES = (
    ('centrality-first', '#8e372f', '-', 'D'),
    ('degree-first', '#337456', '--', '^'),
    ('betweenness-first', '#94742c', '-.', 'P'),
    ('closeness-first', '#34669e', ':', 'v'),
    ('impact-first', '#bd632a', '-', 's'),
    ('hospital-first', '#4b4b4b', '--', 'o'),
    ('vulnerability-first', '#754e78', '-.', 'X'),
    ('random', '#6e767b', ':', 'x'),
)
PANELS = (
    ('burden_Q4_hr', 'Q4 deficit', 'Mean deficit (h)'),
    ('signed_Q4_minus_Q1_hr', 'Q4\N{MINUS SIGN}Q1 deficit difference', 'Mean difference (h)'),
    ('hospital_mean_normalized_burden_hr', 'Hospital-linked deficit', 'Mean deficit (h)'),
)
SWEEPS = (
    ('Relative crew availability', ['C29_D1', 'C57_D1', 'C86_D1', 'C114_D1'], [29/57, 1, 86/57, 2]),
    ('Repair-duration multiplier', ['C57_D075', 'C57_D1', 'C57_D125', 'C57_D150'], [.75, 1, 1.25, 1.5]),
)
METRICS = ['population_weighted_normalized_burden_hr', *(p[0] for p in PANELS)]
BASE_SHA = '28893cc936005e0a03e14eab0c36389aa0699a31c5e0fc72973f8ab17cdc3dd2'
ARCHIVE = {
    'ALL_STRATEGY_RESOURCE_LEVELS.csv': '07ccd54337b5556805224f6fb801ebf04debadabec3514796fd1d11211589b62',
    'PAIRED_RESOURCE_EFFECTS.csv': '673fc27e810a619f5e7a836b32550905314d35938a16459b271799b44408c096',
}


def checked_bytes(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f'Unexpected SHA-256: {path}')
    return raw


def verified_levels(archive, sources):
    levels, paired = [pd.read_csv(BytesIO(checked_bytes(archive / name, expected)))
                      for name, expected in ARCHIVE.items()]
    strategy_ids = [rule[0] for rule in RULES]
    cases = sorted(set(case for _, group, _ in SWEEPS for case in group))
    keys = ['resource_scenario', 'strategy_id']
    expected = pd.MultiIndex.from_product([cases, strategy_ids, METRICS], names=[*keys, 'metric'])
    levels = levels.set_index([*keys, 'metric'], verify_integrity=True)
    assert set(levels.index) == set(expected) and levels.n.eq(1000).all()
    assert np.isfinite(levels.to_numpy()).all()

    data = pd.concat([pd.read_parquet(sources / name) for name in (
        'PRIMARY_REALIZATION_STRATEGY_SUMMARY.parquet', 'VULNERABILITY_PRIMARY_SUMMARY.parquet',
    )], ignore_index=True)
    use = (data.hazard.eq('2pc50') & data.mapping.eq('M1_UTILITY_003') &
           data.gate.eq('G1_BASELINE_050') & data.strategy_id.isin(strategy_ids) &
           data.resource_scenario.isin(cases))
    saved = data.loc[use]
    assert saved.horizon_hr.eq(480).all()
    assert not saved.duplicated([*keys, 'realization_id']).any()
    np.testing.assert_allclose(saved.burden_Q4_hr - saved.burden_Q1_hr,
                               saved.signed_Q4_minus_Q1_hr, atol=1e-10, rtol=0)
    groups = saved.groupby(keys)
    assert groups.size().eq(1000).all() and len(groups) == len(cases) * len(strategy_ids)
    for field, derived in [('mean', groups[METRICS].mean()),
                           ('p05', groups[METRICS].quantile(.05)),
                           ('p95', groups[METRICS].quantile(.95))]:
        np.testing.assert_allclose(derived.stack().loc[levels.index], levels[field], atol=1e-10, rtol=0)

    assert paired.hazard.eq('2pc50').all() and paired.n_realizations.eq(1000).all()
    reconstructed = [levels.loc[(r.resource_scenario, r.strategy_id, r.metric), 'mean'] -
                     levels.loc[(r.resource_scenario, r.reference_strategy, r.metric), 'mean']
                     for r in paired.itertuples()]
    np.testing.assert_allclose(reconstructed, paired.paired_mean_difference, atol=1e-10, rtol=0)
    print(f'Verified {len(levels)} strategy/scenario/outcome rows and {len(paired)} archived paired means.')
    return levels['mean'].unstack('strategy_id')


def lower_panels(values):
    height = HEIGHT - TOP
    rc = {'font.family': 'Arial', 'font.size': 8, 'axes.labelsize': 8, 'axes.linewidth': .65,
          'pdf.fonttype': 42, 'text.color': INK, 'axes.labelcolor': INK}
    with plt.rc_context(rc):
        fig = plt.figure(figsize=(WIDTH / 25.4, height / 25.4))
        for j, (xlabel, cases, xs) in enumerate(SWEEPS):
            x = 17 + 88*j
            fig.text((x + 35.5)/WIDTH, 1 - 7/height, xlabel, ha='center', va='top',
                     fontsize=8.4, fontweight='bold')
            for i, (metric, title, ylabel) in enumerate(PANELS):
                top, plot_height = 20 + 41*i, 30
                ax = fig.add_axes((x/WIDTH, 1 - (top + plot_height)/height, 71/WIDTH, plot_height/height))
                ax.spines[['top', 'right']].set_visible(False)
                ax.tick_params(length=2.3, pad=2)
                ax.set_axisbelow(True)
                ax.grid(axis='y', color='#dfe5e7', linewidth=.5)
                outcome = values.xs(metric, level='metric')
                lo, hi = outcome.min().min(), outcome.max().max()
                pad = .09 * (hi - lo)
                ax.set(ylim=(lo - pad, hi + pad), xticks=xs, xticklabels=[f'{k:.2f}' for k in xs],
                       ylabel=ylabel if j == 0 else '')
                ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
                if metric.startswith('signed_'):
                    ax.axhline(0, color='#7f8c90', ls='--', lw=.65, zorder=1)
                for rule, color, style, marker in RULES:
                    ax.plot(xs, outcome.loc[cases, rule], color=color, ls=style, marker=marker,
                            markersize=3.3, linewidth=.9)
                ax.set_title(f'{chr(67 + 2*i + j)}  {title}', fontweight='bold', fontsize=9.5, pad=5)

        fig.canvas.draw()
        render = fig.canvas.get_renderer()
        bounds = [artist.get_window_extent(render) for artist in fig.texts]
        bounds += [ax.get_tightbbox(render) for ax in fig.axes]
        for k, box in enumerate(bounds):
            assert fig.bbox.contains(*box.p0) and fig.bbox.contains(*box.p1), box
            assert not any(box.overlaps(other) for other in bounds[:k]), box
        raw = BytesIO()
        fig.savefig(raw, format='pdf', metadata={'CreationDate': None, 'ModDate': None})
        plt.close(fig)
    return fitz.open(stream=raw.getvalue(), filetype='pdf')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['baseline', 'archive', 'sources', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    values = verified_levels(args.archive, args.sources)
    raw = checked_bytes(args.baseline, BASE_SHA)
    output = args.out / 'NHR_All_Figures.pdf'
    if output.resolve() == args.baseline.resolve():
        raise ValueError('Use a new output folder to preserve the baseline.')
    args.out.mkdir(parents=True, exist_ok=True)
    with fitz.open(stream=raw, filetype='pdf') as old, lower_panels(values) as lower, fitz.open() as new:
        new.insert_pdf(old, from_page=0, to_page=3)
        p = new.new_page(width=old[4].rect.width, height=old[4].rect.height)
        top = fitz.Rect(0, 0, p.rect.width, TOP * MM)
        p.show_pdf_page(top, old, 4, clip=top)
        p.show_pdf_page(fitz.Rect(0, top.y1, p.rect.width, p.rect.height), lower, 0)
        new.insert_pdf(old, from_page=5, to_page=len(old)-1)
        new.set_toc(old.get_toc())
        new.set_metadata(old.metadata)
        new.save(output, garbage=4, deflate=True)

        with fitz.open(output) as final:
            assert len(final) == len(old) == 14 and final.get_toc() == old.get_toc()
            for i in range(len(old)):
                assert final[i].rect == old[i].rect
                clip = top if i == 4 else None
                assert final[i].get_pixmap(dpi=144, clip=clip).samples == old[i].get_pixmap(dpi=144, clip=clip).samples, i
            text = final[4].get_text()
            assert 'relative to the indicated reference' not in text and 'Vulnerability-first' in text
            scale = 174 / WIDTH * 150 / 72
            final[4].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(args.out / 'Fig05_174mm.png')
    print(f'{output}: {output.stat().st_size:,} bytes; SHA-256 {sha256(output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
