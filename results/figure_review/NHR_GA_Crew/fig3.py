"""Recompose only NHR Fig. 3E from the fixed-order evaluation, preserving the rest."""
from pathlib import Path
from io import BytesIO
import hashlib
import json
import sys
import fitz
import numpy as np
import pandas as pd
import pikepdf as pk
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

HERE=Path(__file__).resolve().parent
REVIEW=HERE.parents[2]/'output/pdf/NHR_Review'
SOURCE=REVIEW/'NHR_Main_Figures_Deficit_Quartile.pdf'
DEST=REVIEW/'NHR_Main_Figures_GA_Crew.pdf'
MM=72/25.4
NAMES={'centrality-first':'Spectral-connectivity-first','degree-first':'Degree-first',
       'betweenness-first':'Betweenness-first','closeness-first':'Closeness-first',
       'impact-first':'Impact-first','hospital-first':'Hospital-first',
       'vulnerability-first':'Vulnerability-first'}
for k,ttf in [('Regular','arial'),('Bold','arialbd')]:
    pdfmetrics.registerFont(TTFont(k,'C:/Windows/Fonts/'+ttf+'.ttf'))


def means():
    meta=json.loads((HERE/'verification.json').read_text())
    path=HERE/'crew_means.csv'
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==meta['summary_sha256']
    data=pd.read_csv(BytesIO(raw),float_precision='round_trip').sort_values('nominal')
    assert data.nominal.tolist()==[.5,1.,1.5,2.]
    rules=data[list(NAMES)]
    all_eight=data[[*NAMES,'ga-selected']]
    np.testing.assert_allclose(np.ptp(all_eight.to_numpy(),axis=1),data.range_eight_h)
    np.testing.assert_allclose(np.ptp(rules.to_numpy(),axis=1),data.range_seven_h)
    assert (rules.idxmin(axis=1)==data.lowest_rule).all()
    assert (rules.idxmax(axis=1)==data.highest).all()
    assert (all_eight.idxmin(axis=1)==data.lowest).all()
    assert meta['fixed_order'] and meta['optimizer_calls']==0 and meta['physical_cases']==1000
    return data


def table_layer(rect,data):
    buf=BytesIO()
    c=Canvas(buf,pagesize=(rect.width,rect.height),initialFontName='Regular',invariant=1)
    def label(x,y,s,pt=7.85,weight='Regular',align='center'):
        c.setFillColor(HexColor('#202b32'))
        c.setFont(weight,pt)
        fn={'center':c.drawCentredString,'left':c.drawString,'right':c.drawRightString}[align]
        fn(x*MM,rect.height-y*MM-.34*pt,s)
    label(5,200,'E  Regional mean service deficit by crew availability',
          9.4,'Bold','left')
    for x,s in [(60,'Highest of 7 rules (h)'),(99.6,'Lowest of 7 rules (h)'),
                (128,'Selected GA (h)'),(155,'8-strategy range (h)')]:
        label(x,206.6,s,7.9,'Bold')
    for j,(_,r) in enumerate(data.iterrows()):
        y=212.25+5.45*j
        for anchor,num,rule in [(38.4,81.2,r.highest),(84.9,114.4,r.lowest_rule)]:
            label(anchor,y,NAMES[rule],7.8,'Regular','left')
            label(num,y,f'{r[rule]:.2f}',7.95,'Regular','right')
        label(128,y,f"{r['ga-selected']:.2f}",7.95)
        c.setFillColor(HexColor('#7897a8'))
        c.rect(141*MM,rect.height-(y+1.2)*MM,17.4*MM*r.range_eight_h/data.range_eight_h.max(),2.4*MM,stroke=0,fill=1)
        label(168.4,y,f'{r.range_eight_h:.2f}',8,'Regular','right')
    c.showPage()
    c.save()
    return fitz.open(stream=buf.getvalue(),filetype='pdf')


def template(source):
    # Reuse the approved vector axes, rules and crew labels. Drop the old four
    # bars and the seven-rule text objects, including their PDF text content.
    buf=BytesIO()
    with pk.open(source) as src,pk.new() as out:
        out.pages.append(src.pages[2])
        p=out.pages[0]
        inst=pk.parse_content_stream(p)
        omit=set()
        old=[]
        bars=[]
        for i,(args,op) in enumerate(inst):
            if str(op)=='TJ' and float(inst[i-4][0][-1])<110:
                text=''.join(bytes(s).decode('utf-16be') for s in args[0] if isinstance(s,pk.String))
                assert [str(q[1]) for q in inst[i-5:i+3]]==['q','cm','BT','Tf','Td','TJ','ET','Q']
                old.append(text)
                omit.update(range(i-5,i+3))
            if str(op)=='m' and abs(float(args[0])/MM-133)<.001 and float(args[1])<75:
                assert [str(q[1]) for q in inst[i:i+6]]==['m','l','l','l','h','f']
                omit.update(range(i,i+6))
                bars.append(float(args[1]))
        assert len(bars)==4 and len(old)==16 and old[0].startswith('E  Regional deficit range across the seven')
        p.Contents=out.make_stream(pk.unparse_content_stream([a for idx,a in enumerate(inst) if idx not in omit]))
        out.save(buf)
    return fitz.open(stream=buf.getvalue(),filetype='pdf')


def build(source=SOURCE):
    data=means()
    with fitz.open(source) as orig,template(source) as page,fitz.open() as out:
        assert len(orig)==5
        with table_layer(page[0].rect,data) as table:
            page[0].show_pdf_page(page[0].rect,table,0)
        out.insert_pdf(orig,from_page=0,to_page=1)
        out.insert_pdf(page)
        out.insert_pdf(orig,from_page=3)
        out.set_metadata(orig.metadata)
        out.set_toc(orig.get_toc())
        DEST.parent.mkdir(parents=True,exist_ok=True)
        assert DEST.resolve()!=source.resolve()
        out.save(DEST,garbage=4,deflate=True)
        with fitz.open(DEST) as d:
            for i,p in enumerate(d):
                assert abs(p.rect.width/MM-174)<.01
                clip=fitz.Rect(0,0,p.rect.width,194.5*MM) if i==2 else p.rect
                assert orig[i].get_pixmap(dpi=144,clip=clip).samples==p.get_pixmap(dpi=144,clip=clip).samples,i
                assert all(d.extract_font(font[0])[3] for font in p.get_fonts())
            p=d[2]
            boxes=[(fitz.Rect(s['bbox']),s['text']) for b in p.get_text('dict',flags=0)['blocks']
                   for l in b.get('lines',[]) for s in l.get('spans',[]) if s['bbox'][1]>195*MM and s['text'].strip()]
            for i,(b,s) in enumerate(boxes):
                assert p.rect.contains(b)
                for other,t in boxes[:i]:
                    assert (b & other).get_area() < .05*min(b.get_area(),other.get_area()),(s,t)
            words=p.get_text(clip=fitz.Rect(0,195*MM,p.rect.width,p.rect.height))
            assert '2.53' not in words and '3.10' in words and 'Selected GA (h)' in words
            for row in data.to_dict('records'):
                for k in ('ga-selected','range_eight_h',row['highest'],row['lowest_rule']):
                    assert f'{row[k]:.2f}' in words
            print('Only Fig. 3E differs. All four GA values and eight-strategy ranges verified.')
            print(DEST,DEST.stat().st_size)


if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE)
