"""Use the approved five-page PDF and replace only the 3E results layer."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys

import fitz
import numpy as np
import pandas as pd
import pikepdf as pk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from NHR_Burden_Profiles.build import Layer, MM, REVIEW, EIGHT
from NHR_GA_Crew.fig3 import NAMES

SOURCE = REVIEW/'NHR_Main_Figures_Q4_Key.pdf'
OUTPUT = REVIEW/'NHR_Main_Figures_GA_by_Crew.pdf'


def validated():
    meta = json.loads((HERE/'validation.json').read_text())
    assert meta['physical_cases'] == 1000 and not meta['planning_evaluation_overlap']
    raw = (HERE/'crew_comparison.csv').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta['sha256']['crew_comparison.csv']
    data = pd.read_csv(BytesIO(raw), float_precision='round_trip').sort_values('nominal')
    assert data.nominal.tolist() == [.5, 1., 1.5, 2.]
    rules = data[list(NAMES)]
    assert rules.idxmin(axis=1).equals(data.lowest_rule)
    assert rules.idxmax(axis=1).equals(data.highest_rule)
    eight = rules.assign(**{EIGHT[-1]:data.ga_by_crew})
    np.testing.assert_allclose(np.ptp(eight.to_numpy(), axis=1), data.range_eight_h)
    ref = data[data.nominal == 1].iloc[0]
    assert ref.ga_by_crew == ref.ga_fixed and round(ref.range_eight_h, 2) == 3.10
    return data


def layer(page, data):
    draw = Layer(page)
    draw.text(5, 200, 'E  Regional mean service deficit with a separate GA search at each crew level',
              9.4, True, align='left', width=164)
    for x, label, width in [(60,'Highest of 7 rules (h)',42), (99.6,'Lowest of 7 rules (h)',31),
                            (128,'Selected GA (h)',22), (155,'8-strategy range (h)',29)]:
        draw.text(x, 206.6, label, 7.9, True, width=width)
    for j,r in enumerate(data.to_dict('records')):
        y = 212.25+5.45*j
        for left,right,key in [(38.4,81.2,'highest_rule'),(84.0,114.4,'lowest_rule')]:
            strategy = r[key]
            draw.text(left, y, NAMES[strategy], 7.8, align='left')
            draw.text(right, y, f'{r[strategy]:.2f}', 7.95, align='right')
        draw.text(128, y, f"{r['ga_by_crew']:.2f}", 7.95)
        draw.rect(141, y, 17.4*r['range_eight_h']/data.range_eight_h.max(), 2.4, '#7897a8')
        draw.text(168.4, y, f"{r['range_eight_h']:.2f}", 8, align='right')
    draw.place()


def build(source):
    data = validated()
    assert source.resolve() != OUTPUT.resolve()
    buf = BytesIO()
    with pk.open(source) as src, pk.new() as out:
        out.pages.append(src.pages[2])
        p = out.pages[0]
        assert p.Contents[-1].read_bytes().strip() == b'q /fzFrm1 Do Q'
        del p.Contents[-1]
        del p.Resources.XObject['/fzFrm1']
        out.save(buf)
    with fitz.open(source) as old, fitz.open(stream=buf.getvalue(),filetype='pdf') as page, fitz.open() as out:
        assert len(old) == 5
        region = fitz.Rect(0,195*MM,page[0].rect.width,page[0].rect.height)
        assert 'Selected GA' not in page[0].get_text(clip=region)
        assert 'Crew availability' in page[0].get_text(clip=region)
        layer(page[0], data)
        out.insert_pdf(old,from_page=0,to_page=1)
        out.insert_pdf(page)
        out.insert_pdf(old,from_page=3)
        out.set_metadata(old.metadata)
        out.set_toc(old.get_toc())
        payload = out.tobytes(garbage=4, deflate=True)
        with fitz.open(stream=payload,filetype='pdf') as new:
            for i, p in enumerate(new):
                assert old[i].rect == p.rect and abs(p.rect.width/MM-174) < .01
                assert all(new.extract_font(font[0])[3] for font in p.get_fonts())
                clip = fitz.Rect(0,0,p.rect.width,195*MM) if i == 2 else p.rect
                assert old[i].get_pixmap(dpi=144,clip=clip).samples == p.get_pixmap(dpi=144,clip=clip).samples
            p = new[2]
            boxes = [(fitz.Rect(s['bbox']), s['text']) for b in p.get_text('dict',clip=region,flags=0)['blocks']
                     for ln in b['lines'] for s in ln['spans'] if s['text'].strip()]
            for j,(box,text) in enumerate(boxes):
                assert p.rect.contains(box)
                for other, label in boxes[:j]:
                    assert (box & other).get_area() < .02*min(box.get_area(),other.get_area()), (text,label)
            for j,r in enumerate(data.to_dict('records')):
                y = 212.25+5.45*j
                row = p.get_text(clip=fitz.Rect(3,y-2.6,171,y+2.6)*MM)
                for key in [r['lowest_rule'], r['highest_rule'], 'ga_by_crew','range_eight_h']:
                    assert f'{r[key]:.2f}' in row, (row,key)
    OUTPUT.write_bytes(payload)
    print(OUTPUT, len(payload))


if __name__ == '__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE)
