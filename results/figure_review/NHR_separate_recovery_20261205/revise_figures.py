"""Separate initial network evidence, parallel repair, and finite-resource restoration."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

import fitz
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
BASE = '6f694084fb598afb9fd69af5c5422a434112629a'
REL = 'results/figure_review/NHR_policy_narrative_20261205/NHR_All_Figures.pdf'
BASE_HASH = 'fd011559d7635f1850d2b0425b1cef336fe22c43b8c39e2336e3ef6a4591f32b'
MM = 72/25.4
FONTFILE = 'C:/Windows/Fonts/arialbd.ttf'
INK = (33/255, 43/255, 49/255)


def only_page(source, i):
    doc = fitz.open()
    doc.insert_pdf(source,from_page=i,to_page=i)
    return doc


def normalized(s):
    return ' '.join(s.replace('\u00ad','-').split())


def rename(doc, changes):
    page = doc[0]
    spans = [s for block in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']
             for line in block['lines'] for s in line['spans'] if 'Bold' in s['font']]
    font = fitz.Font(fontfile=FONTFILE)
    layout=[]
    for old,new in changes.items():
        [s] = [a for a in spans if normalized(a['text'])==old]
        region=fitz.Rect(s['bbox'])
        layout.append((region,new,s['origin'][1],s['size']))
        page.add_redact_annot(region,fill=False,cross_out=False)
    page.apply_redactions(images=0,graphics=0,text=0)
    for region,new,y,size in layout:
        width=font.text_length(new,fontsize=size)
        x=(region.x0+region.x1-width)/2
        assert 5 < x and x+width < page.rect.width-5, (new,x,width)
        page.insert_text((x,y),new,fontname='RecoveryArial',fontfile=FONTFILE,fontsize=size,color=INK)


def box(d, y0, y1):
    return d[0].rect & fitz.Rect(0,y0*MM,d[0].rect.width,y1*MM)


def placed(page,source,clip,x,y):
    at=fitz.Rect(x*MM,y*MM,x*MM+clip.width,y*MM+clip.height)
    assert page.rect.contains(at), (at,page.rect)
    page.show_pdf_page(at,source,0,clip=clip)


def slice_page(book,source,from_mm,to_mm):
    crop=box(source,from_mm,to_mm)
    page=book.new_page(width=crop.width,height=crop.height)
    page.show_pdf_page(page.rect,source,0,clip=crop)


def strategy_panel(frozen):
    d=pd.read_csv(frozen/'MATCHED_NETWORK_CONTRASTS.csv')
    assert len(d)==16 and d.n.eq(1000).all()
    source=d.set_index(['reference','policy','metric'],verify_integrity=True).loc['impact-first']
    rules=['centrality-first','degree-first','betweenness-first','closeness-first']
    titles=['Spectral-connectivity-first','Degree-first','Betweenness-first','Closeness-first']
    fig=plt.figure(figsize=(185/25.4,62/25.4))
    a=fig.add_axes([.267,.245,.693,.53]); a.spines[['top','right','left']].set_visible(False)
    a.tick_params(axis='y',length=0,pad=5); a.tick_params(axis='x',length=2.3,pad=2.2)
    y=np.arange(4)[::-1]
    for metric,label,marker,color,offset in [
            ('source_path','Source-path component','o','#236277',.12),
            ('total_deficit','Total service deficit','s','#a5492b',-.12)]:
        values=source.xs(metric,level='metric').loc[rules]
        a.errorbar(values['mean'],y+offset,
                   xerr=np.vstack((values['mean']-values.p05,values.p95-values['mean'])),
                   fmt=marker,color=color,markersize=4,lw=1,capsize=2,zorder=3,label=label)
    a.axvline(0,color='#7f8c90',lw=.8,ls='--',zorder=1)
    a.set(xlim=(-4.4,4.7),xticks=[-4,-2,0,2,4],ylim=(-.52,3.52),yticks=y,yticklabels=titles,
          xlabel='Network priority minus Impact-first (h)')
    a.grid(axis='y',linewidth=.45,color='#dfe5e7'); a.set_axisbelow(True)
    handles,labels=a.get_legend_handles_labels()
    fig.legend(handles,labels,loc='center',bbox_to_anchor=(.61,.835),ncol=2,frameon=False,
               fontsize=7.6,handlelength=1.6)
    fig.text(.5,.963,'G  Source-path and total service deficit',ha='center',va='top',
             fontsize=9.5,fontweight='bold')
    b=BytesIO(); fig.savefig(b,format='pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(fig)
    return fitz.open(stream=b.getvalue(),filetype='pdf')


def build(base,frozen,out):
    assert len(base)==17
    with fitz.open() as book:
        book.insert_pdf(base,from_page=0,to_page=0)
        with only_page(base,1) as initial, only_page(base,7) as maps:
            rename(maps,{'Conditional source-access diagnostics':'Pre-repair source access',
                         'C Reachability to a Core source':'E  Reachability to a Core source',
                         'D Gain from alternative paths':'F  Gain from alternative paths'})
            h=maps[0].rect.height/MM
            page=book.new_page(width=initial[0].rect.width,height=(149+h-98)*MM)
            placed(page,initial,box(initial,0,149),0,0)
            placed(page,maps,maps[0].rect & box(maps,98,h),(page.rect.width-maps[0].rect.width)/(2*MM),149)
        with only_page(base,2) as ideal:
            rename(ideal,{'A Recovery without crew limits':'A  Parallel repair without crew or travel limits',
                          'C Mean tract deficit':'C  Baseline service deficit by tract'})
            book.insert_pdf(ideal)
        with only_page(base,3) as performance, strategy_panel(frozen) as panel:
            page=book.new_page(width=performance[0].rect.width,height=199*MM+panel[0].rect.height)
            placed(page,performance,box(performance,0,199),0,0)
            # The accepted panel and replacement both use 185 mm width, to PDF rounding precision.
            placed(page,panel,panel[0].rect,0,199)
        with only_page(base,4) as resources:
            rename(resources,{'A Relative crew availability':'A  Varying crews at fixed repair durations',
                               'B Repair-duration multiplier':'B  Varying repair duration at fixed crews'})
            book.insert_pdf(resources)
        with only_page(base,5) as spatial:
            rename(spatial,{'A Mean service deficit: Impact-first minus Degree-first':'Mean tract service deficit difference'})
            slice_page(book,spatial,0,132)
        book.insert_pdf(base,from_page=6,to_page=6)
        with only_page(base,7) as mapping:
            slice_page(book,mapping,0,97)
        with only_page(base,8) as damage:
            rename(damage,{'B Initial modeled tract service availability':'Initial modeled tract service availability'})
            slice_page(book,damage,61.5,damage[0].rect.height/MM)
        book.insert_pdf(base,from_page=9,to_page=14)
        with only_page(base,15) as groups:
            rename(groups,{k+' '+title: new+'  '+title for k,new,title in [
                ('C','A','Q4 deficit'),('D','B','Q4 deficit'),('E','C','Q4 minus Q1 deficit'),
                ('F','D','Q4 minus Q1 deficit'),('G','E','Hospital-linked deficit'),('H','F','Hospital-linked deficit')]})
            h=groups[0].rect.height/MM
            page=book.new_page(width=groups[0].rect.width,height=(h-39)*MM)
            placed(page,groups,box(groups,0,20),0,0)
            placed(page,groups,box(groups,59,h),0,20)
        with only_page(base,1) as dynamic:
            rename(dynamic,{'E Source connection: network priorities':'A  Source connection: network priorities',
                            'F Source connection: community priorities':'B  Source connection: community priorities',
                            'G Alternative-path gain: network priorities':'C  Alternative-path gain: network priorities',
                            'H Alternative-path gain: community priorities':'D  Alternative-path gain: community priorities'})
            slice_page(book,dynamic,149,dynamic[0].rect.height/MM)
        assert len(book)==17
        book.set_toc([[1,f'Fig. {i}' if i<=7 else f'Fig. S{i-7}',i] for i in range(1,18)])
        book.set_metadata({'title':'NHR all figures','subject':'Initial impacts, parallel repair and finite resources'})
        book.save(out,garbage=4,deflate=True)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True); parser.add_argument('--frozen',type=Path,required=True)
    args=parser.parse_args()
    src=subprocess.check_output(['git','-C',str(args.repo),'show',f'{BASE}:{REL}'])
    assert sha256(src).hexdigest()==BASE_HASH
    out=HERE/'NHR_All_Figures.pdf'
    with fitz.open(stream=src,filetype='pdf') as base, plt.rc_context({
        'font.family':'Arial','font.size':8.1,'axes.labelsize':8.2,'axes.linewidth':.65,'pdf.fonttype':42,
        'text.color':'#212b31','axes.labelcolor':'#212b31'}):
        build(base,args.frozen,out)
        proofs=HERE/'Visual'; proofs.mkdir(exist_ok=True)
        with fitz.open(out) as final:
            assert len(final)==17
            for i in [0,6,*range(9,15)]:
                assert final[i].get_pixmap(dpi=110).samples==base[i].get_pixmap(dpi=110).samples,i
            text=lambda i: normalized(final[i].get_text())
            for i,forbidden in [(1,'Alternative-path gain: network priorities'),(3,'Network priority minus community reference'),
                                (5,'Distribution of the same tract differences'),(7,'Reachability to a Core source'),
                                (8,'Distribution of substation damage severity'),(15,'Overall deficit')]:
                assert forbidden not in text(i),(i,forbidden)
            for i,p in enumerate(final,1):
                p.get_pixmap(matrix=fitz.Matrix(900/p.rect.width,900/p.rect.width),alpha=False).save(proofs/f'{i:02}.png')
    print(out.name,out.stat().st_size,sha256(out.read_bytes()).hexdigest())


if __name__=='__main__':
    main()
