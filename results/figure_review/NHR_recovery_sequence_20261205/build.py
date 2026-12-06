"""Build the compact NHR packet from accepted artwork and frozen results."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

import fitz
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import Normalize,TwoSlopeNorm
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from PIL import Image


OUT=Path(__file__).resolve().parent
BASE='230ba9003813c19bb15323d66b511706b887f52d'
REL='results/figure_review/NHR_separate_recovery_20261205/NHR_All_Figures.pdf'
MM=72/25.4
W=185
INK='#212b31'
COMP=['#768b97','#c2d3d8','#a65b3a']
RULES=['centrality-first','degree-first','betweenness-first','closeness-first','impact-first',
       'hospital-first','vulnerability-first','ga-selected','random','unconstrained']
NAMES=['Spectral-connectivity-first','Degree-first','Betweenness-first','Closeness-first','Impact-first',
       'Hospital-first','Vulnerability-first','Selected GA','Random','Unconstrained']
NET_COLORS=['#e41a1c','#4daf4a','#b59a00','#377eb8','#ff7f00','#555555','#a65628','#24565f','#999999','#171717']
MARK=['D','^','P','v','s','o','D','d','X','o']
RES=[(['C29_D1','C57_D1','C86_D1','C114_D1'],[29/57,1,86/57,2]),
     (['C57_D075','C57_D1','C57_D125','C57_D150'],[.75,1,1.25,1.5])]
REFS=['hospital-first','impact-first','degree-first']
R_COLOR=['#555555','#ba652e','#337456']
R_MARK=['o','s','^']
R_STYLE=['--','-','-.']
FONT='C:/Windows/Fonts/arialbd.ttf'
RC={'font.family':'Arial','font.size':8,'axes.labelsize':8.2,'axes.linewidth':.65,
    'pdf.fonttype':42,'text.color':INK,'axes.labelcolor':INK}


def fig(h): return plt.figure(figsize=(W/25.4,h/25.4))


def ax(f,x,y,w,h):
    H=f.get_figheight()*25.4
    a=f.add_axes((x/W,1-(y+h)/H,w/W,h/H)); a.spines[['top','right']].set_visible(False)
    a.tick_params(length=2.3,pad=2)
    return a


def title(a,s): a.set_title(s,fontweight='bold',fontsize=9.5,pad=5)


def text(f,x,y,s,fs=8,bold=False):
    f.text(x/W,1-y/(f.get_figheight()*25.4),s,ha='center',va='top',fontsize=fs,fontweight='bold' if bold else 'normal')


def grid(a):
    a.set_axisbelow(True); a.grid(axis='y',color='#dfe5e7',lw=.5)


def vector(f):
    f.canvas.draw(); r=f.canvas.get_renderer()
    for a in f.axes:
        if a.axison:
            b=a.get_tightbbox(r)
            assert f.bbox.contains(*b.p0) and f.bbox.contains(*b.p1),(a.get_title(),b)
    s=BytesIO(); f.savefig(s,format='pdf',dpi=300,metadata={'CreationDate':None,'ModDate':None}); plt.close(f)
    return fitz.open(stream=s.getvalue(),filetype='pdf')


def data(d,geo,curves):
    t=pd.read_csv(d/'tract_metrics.csv',dtype={'tract_id':str}).set_index('tract_id',verify_integrity=True)
    x=pd.read_csv(d/'initial_service_and_tract_T80.csv',dtype={'tract_id':str}).query("hazard == '2pc50'").set_index('tract_id',verify_integrity=True)
    h=pd.read_csv(d/'population_T80_2pc50.csv').set_index('realization_id',verify_integrity=True)
    assert len(t)==len(x)==2315 and len(h)==1000 and x.fraction_T80_reached.eq(1).all()
    t=t.join(x[['mean_T80_hr_when_reached']],validate='one_to_one')
    five=t[['B_'+k for k in RULES[1:3]+RULES[4:7]]]
    t['contrast']=t['B_impact-first']-t['B_degree-first']
    t['range_h']=five.max(axis=1)-five.min(axis=1)
    g=gpd.read_file(geo/'LA_Tracts_With_Population.shp').to_crs(3310)
    g['tract_id']=g.GEOID.astype(str).str.zfill(11)
    g=g[g.tract_id.isin(t.index)].set_index('tract_id',verify_integrity=True).join(t)
    assert len(g)==2315 and g.Population.gt(0).sum()==2299
    z=pd.read_csv(d/'unconstrained_components.csv').set_index('hazard').loc[['LongBeach','SanFernando','Northridge','2pc50']]
    old=['self_mean_hr','threshold_mean_hr','source_mean_hr','total_mean_hr']
    np.testing.assert_allclose(z[old[:3]].sum(axis=1),z[old[3]],atol=1e-10,rtol=0)
    main=pd.read_csv(d/'main_matched_realizations.csv'); ga=pd.read_csv(d/'GA_FORMAL_MATCHED_OUTCOMES.csv')
    mask=main.strategy_id.eq('unconstrained'); u=main[mask].set_index('realization_id',verify_integrity=True)
    np.testing.assert_allclose(u.loc[h.index,'population_T80_hr'],h.population_T80_hr,atol=1e-10,rtol=0)
    assert main.resource_scenario.eq('C57_D1').all() and main.hazard.eq('2pc50').all()
    identity=main[main.strategy_id.eq('vulnerability-first')].set_index('realization_id',verify_integrity=True)
    assert ga.set_index('realization_id').physical_sha256.loc[identity.index].equals(identity.physical_sample_hash)
    m=pd.concat([main,ga]); assert m.groupby('strategy_id').size().eq(1000).all()
    assert m.horizon_hr.eq(480).all()
    fields=['L_'+s+'_population_mass_weighted_hr' for s in ['self','threshold','source','total']]
    np.testing.assert_allclose(m[fields[:3]].sum(axis=1),m.population_weighted_normalized_burden_hr,atol=1e-10,rtol=0)
    comps=m.groupby('strategy_id')[fields].mean().loc[RULES]
    np.testing.assert_allclose(comps.loc['unconstrained'],z.loc['2pc50',old].to_numpy(float),atol=1e-10,rtol=0)
    comps.columns=['station_damage_h','threshold_h','source_path_h','total_h']
    comps.to_csv(OUT/'Strategy_Deficit_Components.csv',float_format='%.8f')
    c=pd.read_csv(curves); new=['strategy','time_hr','full','fixed','additional']
    assert c.shape[1]==len(new); c.columns=new
    np.testing.assert_allclose(c.full-c.fixed,c.additional,atol=1e-10,rtol=0)
    p=pd.read_csv(d/'PAIRED_RESOURCE_EFFECTS.csv'); assert p.n_realizations.eq(1000).all()
    np.testing.assert_allclose(p.loc[p.interval_available,'bootstrap_ci_high']>=p.loc[p.interval_available,'bootstrap_ci_low'],True)
    return g,h,z[old],comps,c,p


def mapped(a,g,key,cmap,norm):
    g.plot(ax=a,color='#efefef',edgecolor='none',zorder=1)
    g[g.Population.gt(0)].plot(ax=a,column=key,norm=norm,cmap=cmap,edgecolor='face',linewidth=.10,zorder=1)
    a.set_rasterization_zorder(1.5)
    gpd.GeoSeries([g.geometry.union_all().boundary],crs=g.crs).plot(ax=a,color='#788991',linewidth=.55,zorder=2)
    x0,y0,x1,y1=g.total_bounds; dx=x1-x0; dy=y1-y0
    a.set(xlim=(x0-.018*dx,x1+.018*dx),ylim=(y0-.018*dy,y1+.018*dy),aspect='equal'); a.set_axis_off()


def bar(f,x,y,w,cmap,norm,ticks,label):
    c=f.colorbar(plt.cm.ScalarMappable(cmap=cmap,norm=norm),cax=ax(f,x,y,w,2.5),orientation='horizontal',ticks=ticks)
    c.set_label(label,labelpad=2)


def parallel(g,h,parts,curves):
    f=fig(202)
    a=ax(f,15,14,71,38); title(a,'A  Time to 80% regional availability')
    h=h.population_T80_hr
    a.hist(h,bins=np.arange(34,55,1),color='#668598',edgecolor='white',linewidth=.35)
    a.axvline(h.median(),color='#263d4c',lw=.7,ls='--')
    a.text(.96,.92,f'Median {h.median():.1f} h',transform=a.transAxes,ha='right',va='top',fontsize=8)
    a.set(xlabel='Hours after earthquake',ylabel='Simulations',xticks=[35,40,45,50])
    text(f,138.5,8,'B  Components of service deficit',9.5,True)
    b=ax(f,98,16,81,34); b.set_axis_off()
    xs=[0,.35,.55,.765,.98]
    for j,name in enumerate(['Scenario','Damage','Threshold','Source path','Total']):
        b.text(xs[j],.91,name,transform=b.transAxes,ha='left' if j==0 else 'center',fontsize=7.6,
               color=INK if j not in (1,2,3) else ['#4a6470','#415961','#8b472a'][j-1],fontweight='bold')
    for i,(label,vals) in enumerate(zip(['Long Beach','San Fernando','Northridge','Probabilistic'],parts.to_numpy())):
        yy=.72-.19*i; b.plot([0,1],[yy+.12]*2,transform=b.transAxes,color='#dfe5e7',lw=.5)
        b.text(0,yy,label,transform=b.transAxes,ha='left',fontsize=7.7)
        for j,k in enumerate(vals,1): b.text(xs[j],yy,f'{k:.2f}',transform=b.transAxes,ha='center',fontsize=7.7)
    text(f,138.5,51,'Population-weighted service deficit (h)',8)
    bounds=g[g.Population.gt(0)]
    cmap='cividis'
    for j,(letter,key,heading,label) in enumerate([
            ('C','B_Unconstrained','Service deficit by tract','Cumulative deficit (h)'),
            ('D','mean_T80_hr_when_reached','Time to 80% service by tract','Mean recovery time (h)')]):
        x=5+91*j; a=ax(f,x,71,83,65)
        norm=Normalize(bounds[key].min(),bounds[key].max())
        mapped(a,g,key,cmap,norm); title(a,f'{letter}  {heading}')
        bar(f,x+10,137,63,cmap,norm,[25,30,35,40] if j==0 else [25,30,35,40,45],label)
    a=ax(f,20,160,150,27)
    r=curves[curves.strategy.eq('unconstrained')]; assert len(r)==7
    a.plot(r.time_hr,r.full,color='#285b76',marker='o',ms=3.5,lw=1.1,label='All functional paths')
    a.plot(r.time_hr,r.fixed,color='#285b76',marker='o',mfc='white',ls='--',ms=3.5,lw=1.0,label='One fixed path')
    title(a,'E  Source connectivity during parallel repair')
    a.set(xlim=(0,120),ylim=(0,1.05),xlabel='Hours after earthquake',ylabel='Joint probability',xticks=[0,24,48,72,120],yticks=[0,.5,1]); grid(a)
    a.legend(loc='lower right',frameon=False,ncol=2,fontsize=7.7)
    return vector(f)


def mechanisms(comps,curves):
    f=fig(69); a=ax(f,44,20,62,36); y=np.arange(len(RULES))[::-1]; left=np.zeros(len(y))
    for j,key in enumerate(comps.columns[:3]):
        a.barh(y,comps[key],left=left,height=.62,color=COMP[j]); left+=comps[key].to_numpy()
    for yy,value in zip(y,left): a.text(value+.45,yy,f'{value:.1f}',va='center',fontsize=7.4)
    a.spines['left'].set_visible(False); a.tick_params(axis='y',length=0,labelsize=7.4)
    a.set(xlim=(0,44),ylim=(-.6,9.6),xticks=[0,10,20,30,40],yticks=y,yticklabels=NAMES,xlabel='Mean overall deficit (h)')
    for yy in (5.5,2.5,1.5): a.axhline(yy,color='#dfe5e7',lw=.45,zorder=0)
    text(f,56,4,'G  Components of service deficit',9.5,True)
    handles=[Line2D([],[],lw=4,color=c,label=l) for c,l in zip(COMP,['Station damage','Threshold','Source path'])]
    f.legend(handles=handles,ncol=3,loc='upper center',bbox_to_anchor=(56/W,1-10/69),frameon=False,
             fontsize=7.3,handlelength=1.1,columnspacing=.8)
    b=ax(f,124,20,55,36)
    text(f,151.5,4,'H  Gain from alternative paths',9.5,True)
    for k in [i for i in range(len(RULES)) if i not in (7,9)]:
        r=curves[curves.strategy.eq(RULES[k])]; assert len(r)==7
        b.plot(r.time_hr,100*r.additional,color=NET_COLORS[k],marker=MARK[k],ls=':' if k==8 else '-',lw=.85,ms=2.8)
    b.set(xlim=(0,120),xticks=[0,30,60,90,120],ylim=(0,23),yticks=[0,5,10,15,20],ylabel='Gain (pp)',xlabel='Hours after earthquake')
    grid(b); text(f,151.5,11,'Strategy colors as in A and B',7.5)
    return vector(f)


def vulnerability(p):
    f=fig(109); text(f,92.5,3,'Vulnerability-first relative to the indicated reference',9.5,True)
    for j,(cases,xs) in enumerate(RES):
        for i,(metric,name) in enumerate([('burden_Q4_hr','Q4 deficit'),('signed_Q4_minus_Q1_hr','Q4–Q1 deficit gap')]):
            a=ax(f,17+88*j,24+37*i,71,26)
            d=p[p.metric.eq(metric)]; assert d.interval_available.all()
            lo=min(d.bootstrap_ci_low.min(),0); hi=max(d.bootstrap_ci_high.max(),0)
            for k,c,m,ls in zip(REFS,R_COLOR,R_MARK,R_STYLE):
                r=d[d.reference_strategy.eq(k)].set_index('resource_scenario').loc[cases]
                y=r.paired_mean_difference.to_numpy()
                a.errorbar(xs,y,yerr=[y-r.bootstrap_ci_low,r.bootstrap_ci_high-y],fmt=m,ls=ls,color=c,lw=.9,ms=3.3,capsize=1.4)
            a.axhline(0,color='#7f8c90',ls='--',lw=.68)
            a.set(ylim=(lo-.07*(hi-lo),hi+.14*(hi-lo)),xticks=xs,xticklabels=[f'{v:.2f}' for v in xs],
                  ylabel='Difference (h)' if j==0 else None)
            title(a,chr(67+2*i+j)+'  '+name); grid(a)
        text(f,52.5+88*j,13,['Relative crew availability','Repair-duration multiplier'][j],8.4,True)
    refs=[Line2D([],[],color=c,marker=m,ls=s,ms=3.3,label=k.capitalize()) for k,c,m,s in zip(REFS,R_COLOR,R_MARK,R_STYLE)]
    f.legend(handles=refs,ncol=3,loc='upper center',bbox_to_anchor=(.5,1-99/109),frameon=False,fontsize=7.8)
    return vector(f)


def spatial(g):
    f=fig(127)
    m=float(g[g.Population.gt(0)].contrast.abs().max())
    v=float(g[g.Population.gt(0)].range_h.max())
    specs=[('contrast','RdBu_r',TwoSlopeNorm(0,-m,m),'A  Impact-first compared with Degree-first',[-20,-10,0,10,20],
            'Signed difference in mean tract deficit (h)'),
           ('range_h','Blues',Normalize(0,v),'B  Variation across five repair priorities',[0,5,10,15,20],
            'Range of mean tract deficits (h)')]
    for j,(key,cm,norm,heading,ticks,label) in enumerate(specs):
        x=5+91*j; a=ax(f,x,17,84,78); mapped(a,g,key,cm,norm)
        if not j:
            pos=g[g.Population.gt(0)&g.contrast.gt(0)].geometry.union_all()
            gpd.GeoSeries([pos.boundary],crs=g.crs).plot(ax=a,color='#252525',linewidth=.27,zorder=2)
        title(a,heading); bar(f,x+5,101,74,cm,norm,ticks,label)
    text(f,47,116,'Negative: less deficit with Impact-first',7.8)
    return vector(f)


def clean(s): return ' '.join(s.replace('\u00ad','-').split())


def labels(doc,i,fixes):
    page=doc[i]; font=fitz.Font(fontfile=FONT); locations=[]
    spans=[s for b in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks'] for l in b['lines'] for s in l['spans']]
    for before,after in fixes.items():
        [s]=[s for s in spans if clean(s['text'])==before]; b=fitz.Rect(s['bbox'])
        locations.append((b,s,after)); page.add_redact_annot(b,fill=False,cross_out=False)
    page.apply_redactions(images=0,graphics=0,text=0)
    for b,s,after in locations:
        file=FONT if 'bold' in s['font'].lower() else 'C:/Windows/Fonts/arial.ttf'
        font=fitz.Font(fontfile=file); w=font.text_length(after,fontsize=s['size'])
        x=(b.x0+b.x1-w)/2
        assert x>=2 and x+w<page.rect.width-2,(after,x,w)
        page.insert_text((x,s['origin'][1]),after,fontsize=s['size'],fontname='RevisedB' if file==FONT else 'RevisedR',fontfile=file,color=(.13,.17,.19))


def append_bottom(book,base,i,cut,lower):
    w=base[i].rect.width; h=cut*MM; height=lower[0].rect.height
    a=book.new_page(width=w,height=h+height)
    a.show_pdf_page(fitz.Rect(0,0,w,h),base,i,clip=fitz.Rect(0,0,w,h))
    a.show_pdf_page(fitz.Rect(0,h,w,h+height),lower,0)


def ga_art(base):
    # The old labels are baked into a single archived raster, while the titles are live text.
    d=fitz.open(); d.insert_pdf(base,from_page=14,to_page=14); p=d[0]
    [layer]=p.get_image_info(xrefs=True); xref=layer['xref']
    img=Image.open(BytesIO(d.extract_image(xref)['image'])).convert('RGB')
    factor=img.width/930; points=p.rect.width/930
    regions=[(135,610,286,631,'Relative to Impact-first',False),
             (199,780,394,805,'Difference from Impact-first (h)',True),
             (703,780,906,805,'Difference from Impact-first (h)',True)]
    fontfile='C:/Windows/Fonts/arial.ttf'; font=fitz.Font(fontfile=fontfile)
    drawing=[]
    for l,t,r,b,s,center in regions:
        box=tuple(round(v*factor) for v in (l,t,r,b))
        a=np.asarray(img.crop(box)); yy,xx=np.where(a.max(axis=2)<143)
        assert len(xx)>100 and xx.min()>0 and xx.max()+1 < img.crop(box).width,(s,xx.min(),xx.max())
        assert yy.min()>0 and yy.max()+1<a.shape[0]
        img.paste((255,255,255),box)
        fs=8.0 if center else 7.6
        px=(l+r)/2*points-font.text_length(s,fontsize=fs)/2 if center else (l+2)*points
        assert px+font.text_length(s,fontsize=fs)<p.rect.width-5,s
        drawing.append((px,(t+yy.max()/factor)*points,s,fs))
    buf=BytesIO(); img.save(buf,'JPEG',quality=95,subsampling=0,optimize=True)
    p.replace_image(xref,stream=buf.getvalue())
    for x,y,s,size in drawing:
        p.insert_text((x,y),s,fontname='GaArial',fontfile=fontfile,fontsize=size,color=(.13,.17,.19))
    return d


def main():
    parser=ArgumentParser(description=__doc__)
    for k in ['repo','data','geometry','curves']: parser.add_argument('--'+k,type=Path,required=True)
    a=parser.parse_args()
    raw=subprocess.check_output(['git','-C',str(a.repo),'show',f'{BASE}:{REL}'])
    assert sha256(raw).hexdigest()=='3a2e7c670c3f1f9f456fd3a3b10bc5ff96c746cb94e056648500d0b28ae6c9fc'
    g,h,z,m,c,p=data(a.data,a.geometry,a.curves)
    out=OUT/'NHR_All_Figures.pdf'
    with fitz.open(stream=raw,filetype='pdf') as base,fitz.open() as book,plt.rc_context(RC):
        labels(base,1,{'Full functional network minus one fixed path':'All functional paths compared with one fixed path'})
        labels(base,6,{'Impact-first minus Degree-first':'Impact-first compared with Degree-first',
                       'Highest minus lowest (h)':'Range of mean deficits (h)'})
        labels(base,9,{'Deficit change: source requirement off minus on (h)':'Deficit change with source requirement off (h)'})
        book.insert_pdf(base,from_page=0,to_page=1)
        with parallel(g,h,z,c) as d: book.insert_pdf(d)
        with mechanisms(m,c) as d: append_bottom(book,base,3,199,d)
        with vulnerability(p) as d: append_bottom(book,base,4,81,d)
        with spatial(g) as d: book.insert_pdf(d)
        book.insert_pdf(base,from_page=6,to_page=12)
        # S7 now follows the crew inputs and priority maps; its independent GA evaluation is unchanged.
        with ga_art(base) as ga: book.insert_pdf(ga)
        assert len(book)==14
        book.set_toc([[1,f'Fig. {i}' if i<=7 else f'Fig. S{i-7}',i] for i in range(1,15)])
        book.set_metadata({'title':'NHR all figures','subject':'Parallel repair, priorities, resources, and tract outcomes'})
        book.save(out,garbage=4,deflate=True)
    proof=OUT/'Visual'; proof.mkdir(exist_ok=True)
    with fitz.open(out) as f:
        for i,page in enumerate(f,1): page.get_pixmap(matrix=fitz.Matrix(930/page.rect.width,930/page.rect.width),alpha=False).save(proof/f'{i:02}.png')
        for i in range(1,7): assert 'minus' not in f[i].get_text().lower(),(i,f[i].get_text())
    print(out.stat().st_size,sha256(out.read_bytes()).hexdigest())


if __name__=='__main__': main()
