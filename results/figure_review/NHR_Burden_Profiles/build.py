"""NHR main figures: link the reference roster to tract ranges, burden and Q4."""
from io import BytesIO
from pathlib import Path
import sys

import fitz
import numpy as np
import pandas as pd
import pikepdf as pk
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVIEW = ROOT / 'output/pdf/NHR_Review'
SOURCE = REVIEW / 'NHR_Main_Figures_GA_Crew.pdf'
DEST = REVIEW / 'NHR_Main_Figures_Q4_Key.pdf'
MM = 72 / 25.4
INK, MUTED, LINE = '#202b32', '#235976', '#acbfc8'
EIGHT = ['centrality-first', 'degree-first', 'betweenness-first', 'closeness-first',
         'impact-first', 'hospital-first', 'vulnerability-first', 'ga-selected']
FIVE = ['impact-first', 'hospital-first', 'degree-first', 'betweenness-first',
        'vulnerability-first']
for name, font in [('Regular', 'arial'), ('Bold', 'arialbd')]:
    pdfmetrics.registerFont(TTFont(name, 'C:/Windows/Fonts/' + font + '.ttf'))


def read(path):
    return pd.read_csv(path, dtype={'tract_id': str}).set_index('tract_id', verify_integrity=True)


def evidence(*, with_shares=False):
    frozen = (Path('\\\\?\\' + str(ROOT)) / '_fd13/docs/data_research' /
              'stage7_fig7d_policy_robustness_and_final_integration_gate_20261013')
    raw = read(frozen / 'FROZEN_POLICY_TRACT_MEANS_2315.csv')
    t = read(ROOT / 'results/NHR_strategy_pairs_and_overlap_20261216/checks/Fig05D_tracts.csv')
    saved = read(ROOT / 'results/NHR_manuscript_review_20261206/Fig06_Tract_Strategy_Means.csv')
    assert len(raw) == 2315 and len(t) == len(saved) == raw.Population.gt(0).sum() == 2299
    r = raw[raw.Population.gt(0)].loc[t.index]
    means = saved.loc[t.index, EIGHT]
    assert np.isfinite(means).all().all()
    np.testing.assert_equal(t.Population.values, r.Population.values)
    np.testing.assert_equal(t.Population.values, saved.loc[t.index, 'Population'].values)
    assert r.frozen_SOVI_quartile.equals(t.frozen_quartile)
    q4 = r.frozen_SOVI_quartile.eq('Q4')
    assert q4.equals(t.q4) and q4.sum() == 579

    # 3E at the reference roster -> 4A/B: same 8 strategy means, different spatial unit.
    crew = pd.read_csv(HERE.parent / 'NHR_GA_Crew/crew_means.csv')
    reg = crew.loc[crew.nominal.eq(1)].iloc[0]
    regional = np.average(means, weights=r.Population, axis=0)
    np.testing.assert_allclose(regional, reg[EIGHT].to_numpy(float), rtol=1e-8)
    regional_range = np.ptp(regional)
    np.testing.assert_allclose(regional_range, reg.range_eight_h)
    spread = means.max(axis=1) - means.min(axis=1)
    np.testing.assert_allclose(spread, t.tract_range_h, atol=1e-10)
    np.testing.assert_allclose(spread, saved.loc[t.index, 'tract_range_h'], atol=1e-10)
    key = [regional_range, spread.median(), spread.quantile(.95), spread.max()]
    assert np.round(key, 2).tolist() == [3.10, 6.84, 16.47, 24.56]
    assert round(spread.gt(regional_range).mean()*100, 1) == 67.2

    # Only the burden is decomposed. The five strategies match the fitted features.
    u = r.B_unconstrained
    np.testing.assert_allclose(u, t.B_Unconstrained)
    np.testing.assert_allclose(means[FIVE], r[['B_' + k for k in FIVE]])
    total = means[FIVE].mean(axis=1)
    added = total - u
    for x, y in [(total, r.MeanTotal5), (total, t.five_policy_mean_total_h),
                 (added, r.MeanDelta5), (added, t.MeanDelta)]:
        np.testing.assert_allclose(x, y, atol=1e-10)
    high_u, high_a, high_t = [s.ge(s.quantile(.75)) for s in (u, added, total)]
    assert high_t.equals(t.high_total) and (q4 & high_t).equals(t.fig5_outlined)
    assert set(t.index[q4 & high_t]) == set(read(frozen / 'inputs/ORIGINAL_COOCCURRENCE_TRACTS.csv').index)
    assert t.loc[q4 & high_t, 'community_id'].value_counts().to_dict() == {'C3': 93, 'C2': 1}
    combos = [high_u & high_a, high_u & ~high_a, ~high_u & high_a, ~high_u & ~high_a]
    assert [(int(s.sum()), round(spread[s].median(), 2)) for s in combos] == [
        (214, 12.97), (361, 7.12), (361, 12.92), (1363, 3.32)]

    # Denominator for 4D is each high-burden set, NOT the entire Q4 population.
    coverage = [(label, int(flag.sum()), int((flag & q4).sum()))
                for label, flag in [('Unconstrained', high_u), ('Additional', high_a),
                                    ('Total', high_t), ('Both total and additional', high_t & high_a)]]
    assert [(n, k) for _, n, k in coverage] == [(575, 111), (575, 111), (575, 94), (331, 47)]
    # The full-class medians in 5B must not be used for the Q4 subset in 5D.
    assert spread.groupby(t.community_id).median().round(2).tolist() == [2.59, 12.31, 11.32]
    data = pd.DataFrame(dict(group=t.community_id, u=u, added=added, total=total, spread=spread))
    profiles = data[q4].groupby('group').agg(n=('total', 'size'), u=('u', 'mean'),
        added=('added', 'mean'), total=('total', 'mean'), median=('spread', 'median'))
    assert profiles.index.tolist() == ['C1', 'C2', 'C3'] and profiles.n.tolist() == [429, 50, 100]
    np.testing.assert_allclose(profiles.u + profiles.added, profiles.total)
    print('3E and 4A/B:', np.round(key, 4), '\n4D:', coverage, '\n5D:\n', profiles)
    if with_shares:
        # Use the same region-wide thresholds as 4D before restricting to Q4.
        high = pd.DataFrame({'Unconstrained': high_u, 'Additional': high_a, 'Total': high_t})
        counts = high.loc[q4].groupby(t.community_id).sum().T
        assert counts.columns.equals(profiles.index)
        assert counts.sum(axis=1).tolist() == [k for _, _, k in coverage[:3]]
        assert counts.le(profiles.n, axis=1).all().all()
        return coverage, profiles, counts
    return coverage, profiles


class Layer:
    def __init__(self, page):
        self.page = page
        self.h = page.rect.height
        self.buffer = BytesIO()
        self.c = Canvas(self.buffer, pagesize=tuple(page.rect)[2:], invariant=1, initialFontName='Regular')

    def text(self, x, y, s, pt=8, bold=False, ink=INK, align='center', width=None):
        face = 'Bold' if bold else 'Regular'
        if width:
            assert pdfmetrics.stringWidth(s, face, pt) <= width*MM, s
        self.c.setFont(face, pt)
        self.c.setFillColor(HexColor(ink))
        draw = {'center': self.c.drawCentredString, 'left': self.c.drawString,
                'right': self.c.drawRightString}[align]
        draw(x*MM, self.h-y*MM-.34*pt, s)

    def rect(self, left, y, w, height, ink):
        self.c.setFillColor(HexColor(ink))
        self.c.rect(left*MM, self.h-(y+height/2)*MM, w*MM, height*MM, stroke=0, fill=1)

    def line(self, x1, y1, x2, y2, ink=LINE, pt=.4):
        self.c.setStrokeColor(HexColor(ink))
        self.c.setLineWidth(pt)
        self.c.line(x1*MM, self.h-y1*MM, x2*MM, self.h-y2*MM)

    def place(self):
        self.c.showPage()
        self.c.save()
        with fitz.open(stream=self.buffer.getvalue(), filetype='pdf') as d:
            self.page.show_pdf_page(self.page.rect, d, 0)


def templates(source):
    """Keep approved map layers and delete the superseded objects, not their visibility."""
    buf = BytesIO()
    with pk.open(source) as original, pk.new() as out:
        out.pages.extend(original.pages[3:5])
        four, five = out.pages
        assert len(four.Contents) == 2 and b'/fzFrm1 Do' in four.Contents[1].read_bytes()
        del four.Resources.XObject['/fzFrm1']
        four.Contents = four.Contents[0]
        commands = pk.parse_content_stream(four)
        remove = set()
        old = {'Deficit range across seven priority rules and the selected GA sequence',
               'Additional deficit', 'Q4 and high deficit', 'High deficit only'}
        for i, (args, op) in enumerate(commands):
            if str(op) != 'TJ':
                continue
            text = ''.join(bytes(a).decode('utf-16be') for a in args[0] if isinstance(a, pk.String))
            if text in old:
                assert [str(q[1]) for q in commands[i-5:i+3]] == ['q','cm','BT','Tf','Td','TJ','ET','Q']
                remove.update(range(i-5, i+3))
                old.remove(text)
        assert not old
        four.Contents = out.make_stream(pk.unparse_content_stream(
            [cmd for j, cmd in enumerate(commands) if j not in remove]))

        # C and the old D were a single lossless 600-dpi image. Retain the source
        # columns belonging to C (including its heading and key) at their native scale.
        layer = five.Resources.XObject.fzImg0
        w, h = int(layer.Width), int(layer.Height)
        assert (w, h) == (4111, 2244)
        pixels = np.frombuffer(layer.read_bytes(), np.uint8).reshape(h, w, 3)
        split = w//2
        assert pixels[:, split-4:split+4].min() == 255
        layer.write(pixels[:, :split].tobytes())
        layer.Width = split
        img = five.Contents[1]
        assert b'/fzImg0 Do' in img.read_bytes()
        # The old shared outline key belongs to a separate form.
        assert five.Contents[-1].read_bytes().strip() == b'q /fzFrm13 Do Q'
        del five.Contents[-1]
        del five.Resources.XObject['/fzFrm13']
        inst = pk.parse_content_stream(five)
        i, = [j for j, (args, op) in enumerate(inst) if str(op)=='Do' and str(args[0])=='/fzImg0']
        assert str(inst[i-1][1]) == 'cm'
        matrix = list(inst[i-1][0])
        matrix[0] = float(matrix[0])*split/w
        inst[i-1] = (matrix, pk.Operator('cm'))
        five.Contents = out.make_stream(pk.unparse_content_stream(inst))
        out.save(buf)
    return fitz.open(stream=buf.getvalue(), filetype='pdf')


def figure4(page, coverage):
    v = Layer(page)
    v.text(87, 4.8, 'Deficit range across seven priority rules and the selected GA sequence at 1.0\u00d7 crew availability',
           9.65, True, width=167)
    v.text(136, 96.9, 'Additional deficit (five-strategy mean)', 8.6, True, width=65)
    # Use the same keys as the four existing matrix cells, in row order.
    cells = sorted((item for item in page.get_drawings() if item['type'] == 'f'
                    and 107 < item['rect'].y0/MM < 124 and item['rect'].width/MM > 30),
                   key=lambda item: (item['rect'].y0, item['rect'].x0))
    colors = ['#%02x%02x%02x' % tuple(round(c*255) for c in cell['fill']) for cell in cells]
    assert colors == ['#214c69', '#82bece', '#e39b57', '#e6e9eb']
    keys = ['Both in top 25%', 'Unconstrained only', 'Additional only', 'Neither']
    for i, (color, key) in enumerate(zip(colors, keys)):
        x, y = 6+38*(i%2), 145.7+4.25*(i//2)
        v.rect(x, y, 3.25, 2.16, color)
        v.text(x+4.7, y-.06, key, 7.75, align='left', width=25)
    v.text(87, 155.8, 'D  Share of high-deficit tracts in the highest vulnerability quartile (Q4)',
           9.6, True, width=166)
    v.text(38.5, 161, 'Top 25% by total deficit', 8.5, True)
    v.text(10.7, 215.94, 'Q4 and high total deficit', 7.75, align='left', width=32)
    v.text(10.7, 220.18, 'High total deficit only', 7.75, align='left', width=32)
    v.text(76.8, 170.5, 'Top 25% by deficit', 8.1, True, align='left')
    v.text(115.3, 170.5, 'Tracts', 8.1, True)
    v.text(134, 170.5, 'Q4 tracts', 8.1, True)
    v.text(156.4, 170.5, 'Q4 share', 8.1, True)
    for i, (name, n, k) in enumerate(coverage):
        y = 181.55 + i*9.95
        v.text(76.8, y, name, 7.85, align='left', width=31.5)
        v.text(115.3, y, str(n), 8.2)
        v.text(134, y, str(k), 8.2)
        v.text(156.4, y, f'{k/n:.1%}', 8.2)
    v.place()


def outline_key(v, outlined):
    key = f'Q4 tracts in the top 25% by total deficit (n={outlined})'
    start = 43.5 - (7 + pdfmetrics.stringWidth(key, 'Regular', 8.15)/MM)/2
    v.line(start, 234.5, start+5.4, 234.5, INK, .85)
    v.text(start+7, 234.5, key, 8.15, align='left', width=74)


def figure5(page, profiles, outlined):
    v = Layer(page)
    outline_key(v, outlined)
    v.text(90, 152.2, 'D  Recovery by community type in Q4',
           9.4, True, align='left', width=81)
    light = '#86bcc9'
    for x, color, label in [(91, light, 'Unconstrained'), (121.3, MUTED, 'Additional')]:
        v.rect(x, 161, 4, 2.6, color)
        v.text(x+5.4, 161, label, 7.9, align='left')
    for i, label in enumerate(['Median within-tract', 'range across eight', 'strategies (h)']):
        v.text(158.45, 157.2+3.35*i, label, 7.65, True, width=25.3)
    left, width = 103.5, 41.5
    scale = width/50
    def x(value):
        return left + value*scale
    for tick in range(0, 51, 10):
        v.line(x(tick), 167, x(tick), 214, '#dde6ea')
        v.text(x(tick), 217.1, str(tick), 7.5)
    v.line(146.2, 166.6, 170.7, 166.6)
    v.line(left, 214, x(50), 214, INK, .55)
    for i, (key, r) in enumerate(profiles.iterrows()):
        y = 174 + i*16
        v.text(95.6, y-1.8, key, 8.35, True)
        v.text(95.6, y+1.9, f'(n={int(r.n)})', 7.45)
        v.rect(left, y, r.u*scale, 7.1, light)
        v.rect(x(r.u), y, r.added*scale, 7.1, MUTED)
        v.text(x(r.u/2), y, f'{r.u:.2f}', 8.15, True)
        v.text(x(r.total)+.9, y, f'{r.added:.2f}', 8.05, True, MUTED, 'left', 149-x(r.total)-.9)
        v.text(158.45, y, f'{r["median"]:.2f}', 8.6, True)
    v.text(left+width/2, 222.4, 'Mean service deficit (h)', 8.1)
    v.place()


def verify(source, dest, coverage, profiles):
    with fitz.open(source) as old, fitz.open(stream=dest, filetype='pdf') as new:
        assert len(new) == len(old) == 5
        for i, page in enumerate(new):
            assert page.rect == old[i].rect and abs(page.rect.width/MM - 174) < .01
            assert all(new.extract_font(font[0])[3] for font in page.get_fonts())
            assert not list(page.annots())
            if i < 3:
                assert old[i].get_pixmap(dpi=144).samples == page.get_pixmap(dpi=144).samples
        # 4A/B, 4C data cells, all three map areas and 5A/B.
        for i, box in [(3,(0,9,174,82)), (3,(0,92,74,144)), (3,(75,101,174,147)),
                       (3,(0,163,74,213)), (4,(0,0,174,147))]:
            clip = fitz.Rect(*box)*MM
            assert new[i].get_pixmap(clip=clip,dpi=150).samples == old[i].get_pixmap(clip=clip,dpi=150).samples
        img, = new[4].get_images()
        master, = old[4].get_images()
        assert new.xref_stream(img[0]) == np.frombuffer(old.xref_stream(master[0]), np.uint8).reshape(
            master[3],master[2],3)[:,:img[2]].tobytes()
        for i, top in [(3,141), (4,149)]:
            p = new[i]
            boxes = [(fitz.Rect(s['bbox']), s['text']) for b in p.get_text('dict',flags=0)['blocks']
                     for line in b['lines'] for s in line['spans'] if s['bbox'][1] > top*MM]
            for j,(box,text) in enumerate(boxes):
                assert p.rect.contains(box), text
                for other, label in boxes[:j]:
                    assert (box & other).get_area() < .02*min(box.get_area(),other.get_area()), (text,label)
        text4, text5 = new[3].get_text(), new[4].get_text()
        assert '93 in C3' not in text5 and text5.count('Q4 tracts in the top 25% by total deficit (n=94)') == 1
        assert text4.count('Neither') == 2 and 'Unconstrained only' in text4
        assert not any(item['type']=='f' and item['rect'].x0/MM>140 and item['rect'].y0/MM>170
                       for item in new[3].get_drawings())
        assert 'Median range (h)' not in text5 and text5.count('Median within-tract') == 2
        assert '1.0\u00d7 crew availability' in text4 and '% of all' not in text4
        assert all(f'{k/n:.1%}' in text4 for _, n, k in coverage)
        assert all(f'{v:.2f}' in text5 for v in profiles[['u','added','median']].values.flat)
        print('174 mm; retained pages, maps, results, margins, fonts and text verified.')


def build(source=SOURCE):
    assert source.resolve() != DEST.resolve()
    coverage, profiles = evidence()
    with fitz.open(source) as original, templates(source) as revised, fitz.open() as out:
        figure4(revised[0], coverage)
        figure5(revised[1], profiles, next(k for name, _, k in coverage if name == 'Total'))
        out.insert_pdf(original, from_page=0, to_page=2)
        out.insert_pdf(revised)
        out.set_metadata(original.metadata)
        out.set_toc(original.get_toc())
        pdf = out.tobytes(garbage=4, deflate=True)
    verify(source, pdf, coverage, profiles)
    DEST.write_bytes(pdf)
    print(DEST, len(pdf))


if __name__ == '__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE)
