"""Apply the NHR panel corrections without changing the frozen model or signed map."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

import fitz
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


OUT=Path(__file__).resolve().parent
MM=72/25.4
W=185
INK='#212b31'
ARIAL='C:/Windows/Fonts/arial.ttf'
BOLD='C:/Windows/Fonts/arialbd.ttf'
PALETTE=['#768b97','#c2d3d8','#a65b3a']
RULES=['centrality-first','degree-first','betweenness-first','closeness-first','impact-first',
       'hospital-first','vulnerability-first','random']
COLOR=['#e41a1c','#4daf4a','#b59a00','#377eb8','#ff7f00','#555555','#a65628','#999999']
MARK=['D','^','P','v','s','o','D','X']
REFS=['hospital-first','impact-first','degree-first']
REFCOL=['#555555','#ba652e','#337456']
REFMARK=['o','s','^']
REFSTYLE=['--','-','-.']
LEVELS=[(['C29_D1','C57_D1','C86_D1','C114_D1'],[29/57,1,86/57,2]),
        (['C57_D075','C57_D1','C57_D125','C57_D150'],[.75,1,1.25,1.5])]


def open_revision(repo,rev,folder,expected):
    rel=f'results/figure_review/{folder}/NHR_All_Figures.pdf'
    raw=subprocess.check_output(['git','-C',str(repo),'show',f'{rev}:{rel}'])
    assert sha256(raw).hexdigest()==expected
    return fitz.open(stream=raw,filetype='pdf')


def fig(h): return plt.figure(figsize=(W/25.4,h/25.4))


def ax(f,x,y,w,h):
    fh=f.get_figheight()*25.4
    a=f.add_axes((x/W,1-(y+h)/fh,w/W,h/fh)); a.spines[['top','right']].set_visible(False)
    a.tick_params(length=2.3,pad=2)
    return a


def title(a,s): a.set_title(s,fontweight='bold',fontsize=9.5,pad=5)


def head(f,x,y,s,size=9.5,bold=True):
    f.text(x/W,1-y/(f.get_figheight()*25.4),s,ha='center',va='top',fontsize=size,fontweight='bold' if bold else 'normal')


def grid(a):
    a.set_axisbelow(True); a.grid(axis='y',color='#dfe5e7',lw=.5)


def vector(f):
    f.canvas.draw(); r=f.canvas.get_renderer()
    for item in [*f.texts,*f.legends,*[a.get_tightbbox(r) for a in f.axes if a.axison]]:
        b=item.get_window_extent(r) if hasattr(item,'get_window_extent') else item
        assert f.bbox.contains(*b.p0) and f.bbox.contains(*b.p1),b
    s=BytesIO(); f.savefig(s,format='pdf',metadata={'CreationDate':None,'ModDate':None}); plt.close(f)
    return fitz.open(stream=s.getvalue(),filetype='pdf')


def region(page,x0,y0,x1,y1):
    return fitz.Rect(x0*MM,y0*MM,x1*MM,y1*MM)&page.rect


def place(p,d,i,clip,x,y):
    at=fitz.Rect(x,y,x+clip.width,y+clip.height)
    assert p.rect.contains(at),(p.rect,at)
    p.show_pdf_page(at,d,i,clip=clip)


def norm(s): return ' '.join(s.replace('\u00ad','-').split())


def word(page,x,y,string,size=9.5,bold=True):
    file=BOLD if bold else ARIAL; font=fitz.Font(fontfile=file)
    w=font.text_length(string,fontsize=size)
    assert 3<x-w/2 and x+w/2<page.rect.width-3,(string,x,w)
    page.insert_text((x-w/2,y),string,fontname='HeadingArial' if bold else 'AxisArial',fontfile=file,
                     fontsize=size,color=(.13,.17,.19))


def replace_vector(book,source,i,spec):
    """Keep old page coordinates; clip the selected label strips rather than rewriting PDF transforms."""
    old=source[i]
    spans=[s for b in old.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']
           for line in b['lines'] for s in line['spans']]
    p=book.new_page(width=old.rect.width,height=old.rect.height); rows=[]
    for before,after in spec.items():
        [s]=[x for x in spans if norm(x['text'])==before]
        b=fitz.Rect(s['bbox']); rows.append((b,s,after))
    # Each strip contains only the specified heading or axis label, not a plotted layer.
    bands={}
    for b,s,after in rows:
        t=round(b.y0-.5,1); u=round(b.y1+.5,1); bands.setdefault((t,u),[]).append((b,s,after))
    y=0.
    for (t,u),values in sorted(bands.items()):
        assert t >= y
        if t>y: place(p,source,i,fitz.Rect(0,y,p.rect.width,t),0,y)
        x=0.
        for b,s,after in sorted(values,key=lambda v:v[0].x0):
            l,r=b.x0-1,b.x1+1
            assert l>x
            place(p,source,i,fitz.Rect(x,t,l,u),x,t); x=r
        if x<p.rect.width: place(p,source,i,fitz.Rect(x,t,p.rect.width,u),x,t)
        y=u
    if y<p.rect.height: place(p,source,i,fitz.Rect(0,y,p.rect.width,p.rect.height),0,y)
    for b,s,after in rows:
        if after: word(p,(b.x0+b.x1)/2,s['origin'][1],after,s['size'],'bold' in s['font'].lower())


def parallel_top(d):
    mean=pd.read_csv(d/'unconstrained_components.csv').set_index('hazard').loc[['LongBeach','SanFernando','Northridge','2pc50']]
    cols=['self_mean_hr','threshold_mean_hr','source_mean_hr']
    np.testing.assert_allclose(mean[cols].sum(axis=1),mean.total_mean_hr,atol=1e-10,rtol=0)
    f=fig(80)
    a=ax(f,14,14,70,47); title(a,'A  Time to 80% regional availability')
    h=pd.read_csv(d/'population_T80_2pc50.csv').population_T80_hr
    assert h.size==1000
    a.hist(h,bins=np.arange(34,55),color='#668598',edgecolor='white',linewidth=.35)
    a.axvline(h.median(),color='#263d4c',lw=.7,ls='--')
    a.text(.94,.88,f'Median {h.median():.1f} h',transform=a.transAxes,ha='right',fontsize=8)
    a.set(xlabel='Time after earthquake (h)',ylabel='Simulations',xticks=[35,40,45,50])
    b=ax(f,119,14,58,34); title(b,'B  Components of cumulative deficit')
    ys=np.arange(4)[::-1]; left=np.zeros(4)
    labels=['Long Beach','San Fernando','Northridge','Probabilistic']
    for j,k in enumerate(cols):
        b.barh(ys,mean[k],left=left,height=.56,color=PALETTE[j]); left+=mean[k].to_numpy()
    for y,s,t in zip(ys,left,mean.total_mean_hr): b.text(s+.35,y,f'{t:.2f}',va='center',fontsize=7.6)
    b.set(yticks=ys,yticklabels=labels,xlim=(0,36.6),ylim=(-.59,3.59),xlabel='Population-weighted deficit (h)',xticks=[0,10,20,30]); b.tick_params(axis='y',length=0)
    c=ax(f,97,61,83,17); c.set_axis_off()
    xs=[0,.42,.65,.875]
    for j,k in enumerate(['Scenario','Damage','Threshold','Source path']):
        c.text(xs[j],.91,k,transform=c.transAxes,ha='left' if not j else 'center',fontsize=7.4,fontweight='bold',
               color=['#212b31','#4a6470','#415961','#8b472a'][j])
    for i,(scenario,values) in enumerate(zip(labels,mean[cols].to_numpy())):
        y=.70-.19*i; c.plot([0,1],[y+.12]*2,transform=c.transAxes,color='#dfe5e7',lw=.5)
        c.text(0,y,scenario,transform=c.transAxes,fontsize=7.5)
        for j,val in enumerate(values,1): c.text(xs[j],y,f'{val:.2f}',ha='center',transform=c.transAxes,fontsize=7.5)
    return vector(f)


def recover_paths(curves):
    c=pd.read_csv(curves); c.columns=['strategy','time','full','fixed','gain']
    np.testing.assert_allclose(c.full-c.fixed,c.gain,atol=1e-10,rtol=0)
    f=fig(101)
    head(f,51,4,'G  Functional and connected to a Core source')
    head(f,141,4,'H  Gain from alternative paths')
    pair=[Line2D([],[],color=INK,lw=.9,label='All functional paths'),Line2D([],[],color=INK,ls='--',lw=.9,label='One fixed path')]
    f.legend(handles=pair,loc='upper center',bbox_to_anchor=(51/W,1-10/101),frameon=False,ncol=2,
             fontsize=7.5,handlelength=1.5)
    for i,group in enumerate((range(4),range(4,8))):
        head(f,51,19+37*i,['Network priorities','Community priorities and Random'][i],8.4)
        head(f,141,19+37*i,['Network priorities','Community priorities and Random'][i],8.4)
        for j in range(2):
            a=ax(f,17+90*j,25+37*i,69,25)
            for k in group:
                r=c[c.strategy.eq(RULES[k])]; assert len(r)==7
                if j==0:
                    a.plot(r.time,r.full,c=COLOR[k],marker=MARK[k],ms=2.5,lw=.9)
                    a.plot(r.time,r.fixed,c=COLOR[k],ls='--',lw=.77)
                else: a.plot(r.time,100*r.gain,c=COLOR[k],marker=MARK[k],ms=2.7,lw=.9)
            a.set(xlim=(0,120),xticks=[0,30,60,90,120],ylim=(0,1.04) if j==0 else (0,23),
                  yticks=[0,.5,1] if j==0 else [0,10,20],ylabel='Joint probability' if j==0 else 'Gain (pp)')
            a.tick_params(labelbottom=i==1)
            if i: a.set_xlabel('Time after earthquake (h)')
            grid(a)
    return vector(f)


def resources(d):
    p=pd.read_csv(d/'PAIRED_RESOURCE_EFFECTS.csv'); assert p.n_realizations.eq(1000).all()
    f=fig(145); head(f,92.5,3,'Vulnerability-first relative to the indicated reference')
    for j,(cases,xs) in enumerate(LEVELS):
        head(f,51+88*j,13,['Relative crew availability','Repair-duration multiplier'][j],8.4)
        for i,(metric,name) in enumerate([('burden_Q4_hr','Q4 deficit'),('signed_Q4_minus_Q1_hr','Q4–Q1 deficit gap'),
                                         ('hospital_mean_normalized_burden_hr','Hospital-linked deficit')]):
            a=ax(f,17+88*j,24+36*i,71,25)
            group=p[p.metric.eq(metric)]
            lo=min(0,group.bootstrap_ci_low.min(),group.paired_mean_difference.min())
            hi=max(0,group.bootstrap_ci_high.max(),group.paired_mean_difference.max())
            for k,c,m,s in zip(REFS,REFCOL,REFMARK,REFSTYLE):
                r=group[group.reference_strategy.eq(k)].set_index('resource_scenario').loc[cases]
                y=r.paired_mean_difference.to_numpy(); x=np.asarray(xs); have=r.interval_available.to_numpy()
                assert have.all() or (metric.startswith('hospital') and k=='degree-first' and not have.any())
                a.plot(x,y,ls=s,marker=m,color=c,lw=.9,ms=3.3)
                if have.any(): a.errorbar(x[have],y[have],yerr=[y[have]-r.bootstrap_ci_low[have],r.bootstrap_ci_high[have]-y[have]],
                                          fmt='none',color=c,lw=.85,capsize=1.4)
            a.axhline(0,color='#7f8c90',ls='--',lw=.65,zorder=0)
            a.set(ylim=(lo-.09*(hi-lo),hi+.14*(hi-lo)),xticks=xs,xticklabels=[f'{x:.2f}' for x in xs],
                  ylabel='Difference (h)' if not j else None)
            title(a,chr(67+2*i+j)+'  '+name); grid(a)
    refs=[Line2D([],[],color=c,marker=m,ls=s,ms=3.3,label=k.capitalize()) for k,c,m,s in zip(REFS,REFCOL,REFMARK,REFSTYLE)]
    f.legend(handles=refs,ncol=3,loc='upper center',bbox_to_anchor=(.5,1-135/145),frameon=False,fontsize=7.8)
    return vector(f)


def quartiles(d):
    t=pd.read_csv(d/'tract_metrics.csv').query('Population > 0').copy()
    assert len(t)==2299 and set(t.frozen_SOVI_quartile)=={'Q1','Q2','Q3','Q4'}
    t['lower']=t['B_impact-first'].lt(t['B_degree-first'])
    g=t.groupby('frozen_SOVI_quartile').lower.agg(['sum','size','mean'])
    assert g['sum'].sum()==1352 and g['size'].sum()==2299
    f=fig(49); a=ax(f,21,12,139,23); ys=np.arange(4)[::-1]
    a.barh(ys,g['mean']*100,color='#668598',height=.59)
    a.axvline(50,color='#586c77',lw=.7,ls='--')
    for y,pct in zip(ys,g['mean']*100): a.text(pct+1.2,y,f'{pct:.1f}%',fontsize=8,va='center')
    a.set(ylim=(-.55,3.55),xlim=(0,100),xticks=[0,25,50,75,100],yticks=ys,yticklabels=g.index,
          xlabel='Tracts with lower deficit under Impact-first (%)')
    a.spines['left'].set_visible(False); a.tick_params(axis='y',length=0)
    title(a,'B  Share of tracts with lower deficit, by vulnerability quartile')
    g.to_csv(OUT/'Fig6_Quartile_Shares.csv',float_format='%.8f')
    return vector(f)


def main():
    parser=ArgumentParser(description=__doc__)
    for k in ['repo','data','curves']: parser.add_argument('--'+k,type=Path,required=True)
    a=parser.parse_args()
    with open_revision(a.repo,'df8167aff5ae799ca8c9c3435314957438d522e9','NHR_recovery_sequence_20261205','d4e4cf4a0fa02378450bfea8585066b4f967c65275056e26cd1948a346b0e931') as src, \
         open_revision(a.repo,'230ba9003813c19bb15323d66b511706b887f52d','NHR_separate_recovery_20261205','3a2e7c670c3f1f9f456fd3a3b10bc5ff96c746cb94e056648500d0b28ae6c9fc') as old, \
         open_revision(a.repo,'6f694084fb598afb9fd69af5c5422a434112629a','NHR_policy_narrative_20261205','fd011559d7635f1850d2b0425b1cef336fe22c43b8c39e2336e3ef6a4591f32b') as clean, \
         fitz.open() as book,plt.rc_context({'font.family':'Arial','font.size':8,'axes.labelsize':8,'axes.linewidth':.65,
                                            'pdf.fonttype':42,'text.color':INK,'axes.labelcolor':INK}):
        book.insert_pdf(src,from_page=0,to_page=0)
        replace_vector(book,src,1,{'Pre-repair source access':'','E Reachability to a Core source':'E  Core-source reachability',
                                  'Given that the target station is functional':'','F Gain from alternative paths':'F  Gain from alternate paths',
                                  'All functional paths compared with one fixed path':''})
        with parallel_top(a.data) as top:
            # Reuse only the deficit map; do not reuse the timing map or connectivity curve.
            p=book.new_page(width=W*MM,height=163*MM); p.show_pdf_page(fitz.Rect(0,0,p.rect.width,top[0].rect.height),top,0)
            m=region(src[2],0,65.3,91,148)
            place(p,src,2,m,47*MM,80*MM)
        with recover_paths(a.curves) as lower:
            p=book.new_page(width=src[3].rect.width,height=282*MM)
            place(p,src,3,region(src[3],0,0,186,77),0,0)
            place(p,src,3,region(src[3],0,95,186,187),0,85*MM)
            word(p,p.rect.width/2,83*MM,'Paired differences relative to Impact-first')
            p.show_pdf_page(fitz.Rect(0,181*MM,p.rect.width,p.rect.height),lower,0)
        with resources(a.data) as lower:
            p=book.new_page(width=src[4].rect.width,height=226*MM)
            place(p,src,4,region(src[4],0,0,186,81),0,0)
            p.show_pdf_page(fitz.Rect(0,81*MM,p.rect.width,p.rect.height),lower,0)
        with quartiles(a.data) as lower:
            original=old[5]; h=original.rect.height
            p=book.new_page(width=original.rect.width,height=h+lower[0].rect.height)
            place(p,old,5,original.rect,0,0)
            spans=[s for b in original.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks'] for line in b['lines'] for s in line['spans']]
            [s]=[s for s in spans if norm(s['text'])=='Mean tract service deficit difference']
            word(p,s['bbox'][0]-8,s['origin'][1],'A')
            p.show_pdf_page(fitz.Rect(0,h,p.rect.width,p.rect.height),lower,0)
        book.insert_pdf(src,from_page=6,to_page=8)
        replace_vector(book,clean,9,{'Deficit change: source requirement off minus on (h)':'Difference with source requirement off (h)'})
        book.insert_pdf(src,from_page=10,to_page=13)
        assert len(book)==14
        book.set_toc([[1,f'Fig. {i}' if i<=7 else f'Fig. S{i-7}',i] for i in range(1,15)])
        book.set_metadata({'title':'NHR all figures','subject':'Revised figure panels'})
        output=OUT/'NHR_All_Figures.pdf'; book.save(output,garbage=4,deflate=True)
        qa=OUT/'Visual'; qa.mkdir(exist_ok=True)
        with fitz.open(output) as done:
            for i in [0,6,7,8,10,11,12,13]:
                assert done[i].get_pixmap(dpi=110).samples==src[i].get_pixmap(dpi=110).samples,i
            for i,page in enumerate(done,1): page.get_pixmap(matrix=fitz.Matrix(940/page.rect.width,940/page.rect.width),alpha=False).save(qa/f'{i:02}.png')
            assert 'realizations)' not in norm(done[3].get_text())
            assert 'Pre-repair source access' not in norm(done[1].get_text())
            mid=[b for b in done[9].get_text('blocks') if 65<b[1]/MM<75 and 'Impact-first' in b[4]]
            assert len(mid)==1 and mid[0][0]/MM<40,mid
    print(output.stat().st_size,sha256(output.read_bytes()).hexdigest())


if __name__=='__main__': main()
