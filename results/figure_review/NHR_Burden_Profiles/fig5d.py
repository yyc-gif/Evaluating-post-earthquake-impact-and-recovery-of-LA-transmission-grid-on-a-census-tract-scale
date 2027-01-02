"""Replace the 5D results layer in the five-page GA-by-crew edition."""
from io import BytesIO
from pathlib import Path
import sys

import fitz
import numpy as np
import pikepdf as pk

from build import INK, Layer, MM, REVIEW, evidence, outline_key

SOURCE = REVIEW / 'NHR_Main_Figures_GA_by_Crew.pdf'
OUTPUT = REVIEW / 'NHR_Main_Figures_Q4_Shares.pdf'
TITLE = 'D  High deficits by community type in Q4'
LEFT, COL, STEP = 116.9, 17.9, 13.85
X = [LEFT + (i + .5)*COL for i in range(3)]
Y = [174.8 + i*STEP for i in range(3)]


def fill(share):
    # One scale for all three rows, using the existing light and dark blues.
    rgb = [np.interp(share, [0, .5, 1], values) for values in
           [(246, 130, 33), (248, 190, 76), (249, 206, 105)]]
    return '#%02x%02x%02x' % tuple(round(c) for c in rgb)


def matrix(page, profiles, counts):
    v = Layer(page)
    outline_key(v, int(counts.loc['Total'].sum()))
    v.text(90, 152.2, TITLE, 9.4, True, align='left', width=81)
    v.text(X[1], 158.7, 'Q4 tracts in the regional top 25%', 8.25, True, width=53)
    v.line(LEFT, 161.4, LEFT+3*COL, 161.4)
    v.text(90, 164.5, 'Deficit', 8.25, True, align='left')
    for x, name, color in zip(X, counts.columns, ['#348b91', '#4e659d', '#ad7196']):
        v.text(x, 164.5, name, 8.4, True, color)
    v.line(90, 167.5, LEFT+3*COL, 167.5)
    for y, (name, row) in zip(Y, counts.iterrows()):
        v.text(90, y, name, 8.05, align='left', width=LEFT-91)
        for x, key in zip(X, counts.columns):
            n, k = int(profiles.at[key, 'n']), int(row[key])
            share = k/n
            ink = '#ffffff' if share > .7 else INK
            v.rect(x-COL/2+.12, y, COL-.24, STEP-.24, fill(share))
            v.text(x, y-2, f'{share:.0%}', 9, True, ink, width=COL-1)
            v.text(x, y+2.3, f'{k}/{n}', 7.85, ink=ink, width=COL-1)
    v.line(90, 210.1, LEFT+3*COL, 210.1)
    for i, label in enumerate(['Median within-tract','range across eight','strategies (h)']):
        v.text(90, 214.7+i*3.55, label, 7.65, True, align='left', width=LEFT-91)
    for x, value in zip(X, profiles['median']):
        v.text(x, 218.25, f'{value:.2f}', 8.6, True)
    v.line(90, 226.4, LEFT+3*COL, 226.4)
    v.place()


def verify(old, new, profiles, counts):
    assert len(new) == len(old) == 5
    for i, page in enumerate(new):
        assert page.rect == old[i].rect and abs(page.rect.width/MM - 174) < .01
        assert all(new.extract_font(font[0])[3] for font in page.get_fonts())
        assert not list(page.annots())
        before, after = [p.get_pixmap(dpi=144) for p in (old[i], page)]
        if i < 4:
            assert before.samples == after.samples
        else:
            a, b = [np.frombuffer(px.samples, np.uint8).reshape(px.height, px.width, 3)
                    for px in (before, after)]
            ys, xs = np.nonzero((a != b).any(axis=2))
            bounds = np.array([xs.min(), ys.min(), xs.max(), ys.max()]) / (2*MM)
            assert fitz.Rect(89, 149, 172, 227).contains(fitz.Rect(*bounds)), bounds
    p = new[4]
    text = p.get_text()
    assert TITLE in text and 'Mean service deficit (h)' not in text
    assert 'Q4 tracts in the top 25% by total deficit (n=94)' in text
    for x, key in zip(X, counts.columns):
        n = int(profiles.at[key, 'n'])
        for y, k in zip(Y, counts[key]):
            cell = p.get_text(clip=fitz.Rect(x-COL/2, y-STEP/2, x+COL/2, y+STEP/2)*MM)
            assert cell.split() == [f'{k/n:.0%}', f'{k}/{n}'], (key, cell)
        footer = p.get_text(clip=fitz.Rect(x-8, 211, x+8, 226)*MM)
        assert footer.strip() == f"{profiles.at[key, 'median']:.2f}"
    boxes = []
    for word in p.get_text('words', clip=fitz.Rect(88, 148, 174, 242)*MM):
        box = fitz.Rect(word[:4])
        assert p.rect.contains(box) and not any(box.intersects(b) for b in boxes), word
        boxes.append(box)
    print('Only 5D changed. Bounds (mm):', bounds.round(2))


def build(source=SOURCE):
    assert source.resolve() != OUTPUT.resolve()
    _, profiles, counts = evidence(with_shares=True)
    print(counts)
    # The outgoing vector form also includes the 5C map key. Reuse its
    # original drawing code; leave the underlying map and pages 1-4 intact.
    buf = BytesIO()
    with pk.open(source) as src, pk.new() as out:
        out.pages.append(src.pages[4])
        page = out.pages[0]
        assert page.Contents[-1].read_bytes().strip() == b'q /fzFrm13 Do Q'
        del page.Contents[-1]
        del page.Resources.XObject['/fzFrm13']
        out.save(buf)
    with fitz.open(source) as old, fitz.open(stream=buf.getvalue(), filetype='pdf') as last, fitz.open() as out:
        assert 'separate GA search' in old[2].get_text()
        matrix(last[0], profiles, counts)
        out.insert_pdf(old, from_page=0, to_page=3)
        out.insert_pdf(last)
        out.set_metadata(old.metadata)
        out.set_toc(old.get_toc())
        result = out.tobytes(garbage=4, deflate=True)
        with fitz.open(stream=result, filetype='pdf') as new:
            verify(old, new, profiles, counts)
    OUTPUT.write_bytes(result)
    print(OUTPUT, len(result))


if __name__ == '__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE)
