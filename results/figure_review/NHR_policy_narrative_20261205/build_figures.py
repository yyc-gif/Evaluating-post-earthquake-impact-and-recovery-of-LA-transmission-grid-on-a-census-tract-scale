"""Reproduce the policy-narrative artwork from frozen inputs and the pinned NHR PDF."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

import fitz
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.ticker import FormatStrFormatter
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw


HERE = Path(__file__).resolve().parent
ACCEPTED = '144b2b035d8e32473caaba8e918fbe9ab0c82c49'
EVIDENCE = 'bd276097103425540052cdb4c99c1cec79bb8a8d'
ACCEPTED_PDF = 'results/figure_review/NHR_20261205/NHR_All_Figures.pdf'
EV_DIR = 'results/exploratory/tract_burden_20261121'
MM = 72 / 25.4
INK, BLUE = '#212b31', '#285b76'
CLUSTERS = ['C1', 'C2', 'C3']
POLICIES = ['impact-first', 'hospital-first', 'degree-first', 'betweenness-first', 'vulnerability-first']
# Proposed palette and line styles of figure7_final_presentation_20261016.py.
COLORS, STYLES = ['#3C9198', '#52699E', '#C69EBA'], ['-', '--', ':']
RC = {'font.family': 'Arial', 'font.size': 8, 'axes.labelsize': 8.2, 'axes.linewidth': .65,
      'legend.fontsize': 8, 'text.color': INK, 'axes.labelcolor': INK, 'pdf.fonttype': 42}


def blob(repo, rev, path):
    return subprocess.check_output(['git', '-C', str(repo), 'show', f'{rev}:{path}'])


def verify(repo, frozen, out):
    raw = blob(repo, EVIDENCE, f'{EV_DIR}/tract_metrics.csv')
    assert raw == (frozen/'tract_metrics.csv').read_bytes(), 'Tract source differs from accepted Figure 7 input'
    t = pd.read_csv(BytesIO(raw), dtype={'tract_id': str}).set_index('tract_id', verify_integrity=True).sort_index()
    t = t.loc[t.Population.gt(0)].copy()
    five = t[['B_'+k for k in POLICIES]]
    t['contrast'] = t['B_impact-first'] - t['B_degree-first']
    t['spread'] = five.max(axis=1) - five.min(axis=1)
    np.testing.assert_allclose(five.mean(axis=1), t.MeanTotal5, rtol=0, atol=1e-10)
    np.testing.assert_allclose(t.MeanTotal5-t.B_Unconstrained, t.MeanDelta, rtol=0, atol=1e-10)
    for k in POLICIES:
        np.testing.assert_allclose(t['B_'+k]-t.B_Unconstrained,t['Delta_'+k],rtol=0,atol=1e-10)
    archived_map = pd.read_csv(frozen/'Fig05_tract_changes.csv',dtype={'tract_id': str}).set_index('tract_id')
    assert set(archived_map.index) == set(t.index)
    np.testing.assert_allclose(t.contrast,archived_map.loc[t.index,'change'],rtol=0,atol=1e-10)
    assert not t.community_id.isna().any() and set(t.community_id) == set(CLUSTERS)
    stats = pd.DataFrame([{'cluster': k, 'tracts': len(g), 'baseline_mean_h': g.B_Unconstrained.mean(),
                          'additional_mean_h':g.MeanDelta.mean(), 'contrast_mean_h':g.contrast.mean(),
                          'contrast_median_h':g.contrast.median(), 'impact_lower_percent':100*g.contrast.lt(0).mean(),
                          'abs_contrast_gt_5h_percent':100*g.contrast.abs().gt(5).mean(), 'five_policy_range_mean_h':g.spread.mean()}
                         for k,g in t.groupby('community_id')]).set_index('cluster').loc[CLUSTERS]
    expected = [[1235,30.06,1.75,-.4753,.0396,46.8,10.0,3.0488],
                [428,27.80,7.10,-.7297,.4224,49.5,56.3,11.5818],
                [636,37.20,3.97,-6.6343,-7.7681,88.4,60.5,7.5923]]
    np.testing.assert_array_equal(stats.round(dict(zip(stats.columns,[0,2,2,4,4,1,1,4]))),expected)
    groups = pd.read_csv(BytesIO(blob(repo, EVIDENCE, f'{EV_DIR}/group_distributions.csv')))
    groups = groups.query("cohort == 'positive_2299' and grouping == 'frozen_community_type'").set_index(['group','field'])
    for field,key in [('B_Unconstrained','baseline_mean_h'),('MeanDelta','additional_mean_h')]:
        rows=groups.xs(field,level='field').loc[CLUSTERS]
        np.testing.assert_array_equal(rows.n,stats.tracts)
        np.testing.assert_allclose(rows.mean_h,stats[key],atol=1e-12,rtol=0)
    np.testing.assert_allclose([t.contrast.min(),t.contrast.max()],[-19.5628,24.2629],atol=.00006,rtol=0)
    n = (len(t)+3)//4
    top = lambda key: t[key].sort_values(ascending=False,kind='stable').index[:n]
    archive = pd.read_csv(BytesIO(blob(repo,EVIDENCE,f'{EV_DIR}/marta_20261123/screening_coverage.csv')))
    archive = archive.query("cohort == 'positive_2299' and percentile == 75").set_index(['target','screen'])
    screens = [('MeanDelta','baseline','B_Unconstrained'),('MeanDelta','matched_total','MeanTotal5')]
    screens += [('Delta_'+k,'baseline','B_Unconstrained') for k in POLICIES]
    rows=[]
    for field,label,score in screens:
        target,screen=top(field),top(score)
        matched=target.intersection(screen)
        row={'target':field,'screen':label,'screen_size':n,'covered_tracts':len(matched),
             'coverage_percent':100*len(matched)/n,'missed_tracts':n-len(matched),
             'missed_residents':int(t.loc[target.difference(screen),'Population'].sum())}
        ref=archive.loc[field,label]
        assert all(row[k]==ref[k] for k in ('screen_size','covered_tracts','missed_tracts','missed_residents'))
        rows.append(row)
    screen=pd.DataFrame(rows)
    assert n == 575 and screen.covered_tracts.iloc[:2].tolist() == [214,331] and screen.missed_residents.iloc[0]==1436831
    association = pd.read_csv(BytesIO(blob(repo,EVIDENCE,f'{EV_DIR}/associations.csv')))
    corr=float(t.B_Unconstrained.corr(t.MeanDelta))
    np.testing.assert_allclose(corr,association.query("cohort == 'positive_2299' and added_field == 'MeanDelta'").pearson.item(),atol=1e-12)
    q = json.loads(blob(repo,EVIDENCE,f'{EV_DIR}/marta_20261123/quantitative_qa.json'))
    assert q['status']=='PASS' and q['frozen_source_commit']=='1887bca4872f24d6d547637440db5619a4423452'
    assert all(v['lfs_sha256']==v['observed_sha256'] for v in q['source_lfs_inputs'].values())
    regional=float(np.average(t.contrast,weights=t.Population))
    stats.to_csv(out/'Cluster_Policy_Summary.csv',float_format='%.8f')
    screen.to_csv(out/'Screening_Summary.csv',index=False,float_format='%.8f')
    info={'snapshot':EVIDENCE,'tract_file_sha256':sha256(raw).hexdigest(),'tracts':len(t),
          'contrast_min_h':float(t.contrast.min()),'contrast_max_h':float(t.contrast.max()),
          'regional_contrast_h':regional,'negative_tracts':int(t.contrast.lt(0).sum()),
          'positive_tracts':int(t.contrast.gt(0).sum()),'correlation':corr}
    return t,info


def place(f, x,y,w,h):
    fw,fh=f.get_size_inches()*25.4
    a=f.add_axes((x/fw,1-(y+h)/fh,w/fw,h/fh))
    a.spines[['top','right']].set_visible(False)
    a.tick_params(length=2.3,pad=2.2)
    return a


def pdf(f):
    f.canvas.draw()
    renderer=f.canvas.get_renderer()
    for a in f.axes:
        if a.axison:
            assert f.bbox.contains(*a.get_tightbbox(renderer).p0) and f.bbox.contains(*a.get_tightbbox(renderer).p1)
    stream=BytesIO()
    f.savefig(stream,format='pdf',dpi=300,metadata={'CreationDate':None,'ModDate':None})
    plt.close(f)
    return fitz.open(stream=stream.getvalue(),filetype='pdf')


def heading(a,text,pad=5):
    a.set_title(text,fontsize=9.5,fontweight='bold',loc='center',pad=pad)


def ecdf(a, vals, color, lw, ls='-', percent=False):
    x=np.sort(np.asarray(vals)); y=np.arange(1,x.size+1)/x.size
    a.step(x,y*(100 if percent else 1),where='post',color=color,lw=lw,ls=ls)


def spatial(t, info, geo_dir, rect):
    g=gpd.read_file(geo_dir/'LA_Tracts_With_Population.shp').to_crs(3310)
    g['tract_id']=g.GEOID.astype(str).str.zfill(11)
    domain=pd.read_csv(geo_dir/'Tracts_Within_Expanded_Area.csv',usecols=['GEOID'],dtype=str)
    g=g[g.tract_id.isin(domain.GEOID)].set_index('tract_id',verify_integrity=True).join(t[['contrast']])
    s=g[g.contrast.notna()]
    assert len(g)==2315 and len(s)==len(t)==2299
    f=plt.figure(figsize=(rect.width/72,rect.height/72))
    a=place(f,29,13,127,92)
    g.plot(ax=a,color='#efefef',edgecolor='none',zorder=1)
    m=float(t.contrast.abs().max()); norm=TwoSlopeNorm(0,-m,m)
    s.plot(ax=a,column='contrast',cmap='RdBu_r',norm=norm,edgecolor='face',linewidth=.12,zorder=1)
    a.set_rasterization_zorder(1.5)
    higher=s[s.contrast.gt(0)].geometry.union_all()
    gpd.GeoSeries([higher.boundary],crs=g.crs).plot(ax=a,color='#252525',linewidth=.30,zorder=2)
    gpd.GeoSeries([g.geometry.union_all().boundary],crs=g.crs).plot(ax=a,color='#788991',linewidth=.65,zorder=2)
    x0,y0,x1,y1=g.total_bounds; dx=x1-x0; dy=y1-y0
    a.set(xlim=(x0-.018*dx,x1+.018*dx),ylim=(y0-.018*dy,y1+.018*dy),aspect='equal'); a.set_axis_off()
    heading(a,'A  Mean service deficit: Impact-first minus Degree-first')
    bar=place(f,38,108,109,2.6)
    cb=f.colorbar(plt.cm.ScalarMappable(norm=norm,cmap='RdBu_r'),cax=bar,orientation='horizontal',ticks=[-20,-10,0,10,20])
    cb.set_label('Impact-first minus Degree-first (h)',labelpad=2)
    f.text(.21,1-124/190,'Less deficit with Impact-first',ha='left',va='top',fontsize=8)
    f.text(.79,1-124/190,'Less deficit with Degree-first',ha='right',va='top',fontsize=8)
    b=place(f,25,144,142,31)
    ecdf(b,t.contrast,BLUE,1.35,percent=True)
    b.axvline(0,color='#81898d',lw=.75); b.axvline(info['regional_contrast_h'],color=INK,ls='--',lw=.9)
    b.set(xlim=(-m*1.045,m*1.045),ylim=(-1,101),xlabel='Impact-first minus Degree-first (h)',
          ylabel='Cumulative tracts (%)',yticks=[0,25,50,75,100],xticks=[-20,-10,0,10,20])
    b.grid(axis='y',color='#dfe5e7',lw=.5); b.set_axisbelow(True)
    heading(b,'B  Distribution of the same tract differences')
    b.text(.97,.13,f"Dashed: regional mean ({info['regional_contrast_h']:.2f} h)",ha='right',fontsize=8,transform=b.transAxes)
    return pdf(f)


def typology(t, baseline):
    # Use the existing panel grid and retained artwork; only the header and first two ECDF rows change.
    r=baseline[6].rect
    f=plt.figure(figsize=(r.width/72,r.height/72))
    f.text(.5,1-5.1/249.11,'A  Service deficit and policy sensitivity by recovery type',
           ha='center',va='top',fontsize=9.5,fontweight='bold')
    h=[]
    for color,ls,c in zip(COLORS,STYLES,CLUSTERS):
        h.append(plt.Line2D([],[],color=color,ls=ls,lw=1.1,label=f'{c} (n={t.community_id.eq(c).sum():,})'))
    f.legend(handles=h,loc='upper center',bbox_to_anchor=(.51,1-11.5/249.11),
             ncol=3,frameon=False,borderaxespad=0,handlelength=2.3,columnspacing=1.4)
    specs=[('B_Unconstrained','Unconstrained service deficit','Equivalent deficit hours',[20,25,30,35,40],(19.5,43.3)),
           ('MeanDelta','Mean additional deficit across five policies','Equivalent deficit hours',[0,2.5,5,7.5,10,12.5,15,17.5],(-.4,19.9)),
           ('contrast','Impact-first minus Degree-first','Deficit difference (h)',[-20,-10,0,10,20],(-20.3,25.2)),
           ('spread','Deficit range across five policies','Highest minus lowest (h)',[0,5,10,15,20,25],(-.25,25.2))]
    for i,(field,label,xlabel,ticks,limits) in enumerate(specs):
        a=place(f,(16,97)[i%2],(21.7,48.1)[i//2],73,13.35)
        a.spines[['left','bottom']].set_color('#8E8E8E'); a.spines[['left','bottom']].set_linewidth(.55)
        assert t[field].between(*limits).all(), field
        for k,color,ls in zip(CLUSTERS,COLORS,STYLES):
            vals=t.loc[t.community_id.eq(k),field]
            ecdf(a,vals,color,1.05,ls)
            a.plot(vals.median(),.5,'o',color=color,ms=3.0)
        a.axhline(.5,c='#9A9A9A',lw=.45,zorder=0)
        if field=='contrast': a.axvline(0,color='#747e83',ls='--',lw=.65,zorder=0)
        a.set(xlim=limits,ylim=(0,1.02),xticks=ticks,yticks=[0,.5,1],xlabel=xlabel)
        a.xaxis.set_major_formatter(FormatStrFormatter('%g')); a.yaxis.set_major_formatter(FormatStrFormatter('%g'))
        a.xaxis.labelpad=0; a.tick_params(length=2.1,pad=1.5)
        a.set_title(label,fontsize=8.5,fontweight='bold',pad=3)
    added=pdf(f)
    with added:
        d=fitz.open(); d.insert_pdf(baseline,from_page=6,to_page=6); p=d[0]
        # Keep the accepted page and image transform. Clip only the two replaced rows and header.
        cut=69.5*MM; margin=9*MM; strip=fitz.Rect(margin,0,r.width,cut)
        [old_title]=p.search_for('A Feature distributions by recovery type')
        p.add_redact_annot(old_title,fill=False,cross_out=False)
        p.apply_redactions(images=0,graphics=0,text=0)
        frame=(f'q\n0 0 {r.width:.8f} {r.height:.8f} re\n'
               f'{margin:.8f} {r.height-cut:.8f} {r.width-margin:.8f} {cut:.8f} re W* n\n').encode('ascii')
        contents=p.read_contents()
        xref=d.get_new_xref(); d.update_object(xref,'<<>>'); d.update_stream(xref,frame+contents+b'\nQ\n')
        p.set_contents(xref)
        p.show_pdf_page(strip,added,0,clip=strip)
    return d


def render(page,path,dpi=165):
    pix=page.get_pixmap(dpi=dpi,alpha=False)
    pix.save(path)
    return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)


def main():
    opt=ArgumentParser(description=__doc__)
    opt.add_argument('--repo',type=Path,required=True)
    opt.add_argument('--frozen',type=Path,required=True)
    opt.add_argument('--geometry',type=Path,required=True)
    opt.add_argument('--out',type=Path,default=HERE)
    args=opt.parse_args(); out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    qa=out/'Visual'; qa.mkdir(exist_ok=True)
    raw=blob(args.repo,ACCEPTED,ACCEPTED_PDF)
    assert sha256(raw).hexdigest()=='a82ee47a7f00ae440c79a38315550a9c3a564b8655d45f796f754c578b6dd0a8'
    t,info=verify(args.repo,args.frozen,out)
    with fitz.open(stream=raw,filetype='pdf') as old, fitz.open() as new, plt.rc_context(RC):
        assert len(old)==16
        render(old[4],qa/'Fig05_Previous.png'); render(old[6],qa/'Fig07_Original.png')
        with spatial(t,info,args.geometry,old[4].rect) as f6, typology(t,old) as f7:
            new.insert_pdf(old,from_page=0,to_page=3)
            new.insert_pdf(old,from_page=5,to_page=5)
            new.insert_pdf(f6); new.insert_pdf(f7)
            new.insert_pdf(old,from_page=7,to_page=15)
            new.insert_pdf(old,from_page=4,to_page=4)
            assert len(new)==17
            new.set_toc([[1,f'Fig. {i}' if i<=7 else f'Fig. S{i-7}',i] for i in range(1,18)])
            new.set_metadata({'title':'NHR all figures','subject':'Caption-free compact review'})
            new.save(out/'NHR_All_Figures.pdf',garbage=4,deflate=True)
        with fitz.open(out/'NHR_All_Figures.pdf') as final:
            mapping={0:0,1:1,2:2,3:3,4:5,**{i:i for i in range(7,16)},16:4}
            for i,j in mapping.items():
                a,b=final[i],old[j]
                assert a.rect==b.rect and a.get_pixmap(dpi=110).samples==b.get_pixmap(dpi=110).samples,(i,j)
            src, dst = (p.get_pixmap(dpi=165,alpha=False) for p in (old[6],final[6]))
            lower_row = round(70 / 25.4 * 165)
            assert src.samples[lower_row*src.stride:] == dst.samples[lower_row*dst.stride:]
            for i,j,stem in [(5,4,'Spatial'),(6,6,'Typology')]:
                assert np.allclose(final[i].rect,old[j].rect,atol=.001,rtol=0)
                left,right=[render(page,qa/f'{stem}_{name}.png') for page,name in [(old[j],'Original'),(final[i],'Revised')]]
                sheet=Image.new('RGB',(left.width+right.width+40,max(left.height,right.height)+34),'white')
                sheet.paste(left,(0,32)); sheet.paste(right,(left.width+40,32))
                draw=ImageDraw.Draw(sheet)
                draw.text((15,8),f'Original Fig. {j+1}',fill='black'); draw.text((left.width+55,8),f'Revised Fig. {i+1}',fill='black')
                sheet.save(out/f'{stem}_Comparison.png',optimize=True)
    print(json.dumps(info,indent=2))


if __name__=='__main__':
    main()
