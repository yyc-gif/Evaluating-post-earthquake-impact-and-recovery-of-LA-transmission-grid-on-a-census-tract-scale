"""NHR supplement. Reuse the project figures and frozen means; never run the model."""
from pathlib import Path
from io import BytesIO
import sys
import os

import fitz
import numpy as np
import pandas as pd
import pypdfium2 as pdfium
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from NHR_Supplement_3F2T import build as old
from NHR_Supplement_3F3T.build import (
    fig, ax, title, text, line, save, pages, checks, MM, W, meta, same, archived,
    keys, names, pop, imp, vip, ga, color, marker, style, blue, ink, grid, hair,
    ROOT, qa
)
from matplotlib.ticker import FixedLocator, NullLocator

sys.path.insert(0, str(qa.parent / "src"))
from prepare import csv_input

OUT = ROOT / "output/pdf/NHR_Review"
PREV = old.OUT / "NHR_Supplement_5Stages.pdf"
Q1, Q4, HOSP = old.Q[0], old.Q[3], old.HOSP
RULES = old.RULES
MAIN = HERE.parent / "NHR_Local_Deficit_P95/NHR_Main_Figures.pdf"
HEAD = [
    ("Fig. S1   Linking census tracts to substations", "Main Fig. 1"),
    ("Fig. S2   Assumed substation capacity limits and local deficits", "Main Figs. 2 and 3"),
    ("Fig. S3   Repair priorities and community service deficits", "Main Fig. 3D–E"),
    ("Fig. S4   Repair order selected by the genetic algorithm (GA)", "Main Fig. 3D"),
]
TOP = 13
DPI = 144


def groups():
    # Keep the original study population and identify the same physical cases by ID.
    m = archived("main_matched_realizations")
    m = m[m.strategy_id.isin(keys[:-1])]
    g = archived("GA_FORMAL_MATCHED_OUTCOMES")
    assert set(m.hazard) == {"2pc50"} and set(m.resource_scenario) == {"C57_D1"}
    assert set(m.mapping) == {"M1_UTILITY_003"} and set(m.gate) == {"G1_BASELINE_050"}
    assert set(g.strategy_id) == {ga}
    fingerprints = m.pivot(index="realization_id", columns="strategy_id", values="physical_sample_hash")
    bank = g.set_index("realization_id").physical_sha256.loc[fingerprints.index]
    assert len(bank) == bank.nunique() == 1000 and fingerprints[vip].equals(bank)
    assert (fingerprints.isna() | fingerprints.eq(bank,axis=0)).all().all()
    data = pd.concat([m,g],ignore_index=True)
    assert data.horizon_hr.eq(480).all() and data.represented_population.nunique() == 1
    same(data[Q4] - data[Q1], data[old.GAP])
    by_case = data.pivot(index="realization_id",columns="strategy_id",values=[pop,Q1,Q4,HOSP])
    assert by_case.shape == (1000,32) and np.isfinite(by_case.values).all()
    means = by_case.mean().unstack().T.loc[keys]
    r = archived("ALL_STRATEGY_RESOURCE_LEVELS")
    r = r[r.resource_scenario.isin([f"C{n}_D1" for n in old.CREWS]) & r.strategy_id.isin(RULES)]
    assert r.n.eq(1000).all()
    levels = r.set_index(["metric","strategy_id","resource_scenario"],verify_integrity=True)["mean"]
    contrasts = archived("PAIRED_RESOURCE_EFFECTS")
    for metric in (Q4,HOSP):
        for k in RULES:
            same(levels.loc[metric,k,"C57_D1"],means.loc[k,metric])
            if k == vip:
                continue
            for n in old.CREWS:
                setting = f"C{n}_D1"
                row = contrasts[(contrasts.metric==metric) & (contrasts.reference_strategy==k)
                                & (contrasts.resource_scenario==setting)]
                assert len(row) == 1 and row.iloc[0].strategy_id == vip
                same(levels.loc[metric,vip,setting]-levels.loc[metric,k,setting],
                     row.iloc[0].paired_mean_difference)
    return means, by_case[pop], levels


def mapping(means):
    # The archived contrasts were calculated as setting - main, on the same
    # 1,000 trajectories (verify_remaining_science.py:sensitivity). The mean
    # is additive. No percentile or uncertainty interval is reconstructed.
    audit = archived("S03_Offline_Contrast_Audit")
    assert len(audit)==20 and audit.n.eq(1000).all()
    delta = audit.pivot(index="case",columns="strategy",values="mean")[RULES]
    base = means.loc[RULES,pop]
    settings = [
        ("Main analysis", None),
        ("No minimum weight", "A: M1_UTILITY_NO_CUTOFF minus 3%"),
        ("Minimum weight: 1%", "A: M1_UTILITY_001 minus 3%"),
        ("Source path not required", "B: source gate off minus on"),
        ("Functionality threshold: 0.05", "C: G2_RELAXED_005 minus 0.50"),
        ("Functionality threshold: 0.75", "C: G3_STRICT_075 minus 0.50"),
    ]
    assert set(delta.index)=={case for _,case in settings[1:]}
    f=fig(177)
    title(f,6,"A  Utility service areas")
    text(f,87,6,"B  Agreement with SCE records for 337 tracts",9.5,True)
    with fitz.open(PREV) as source:
        xref, = source[0].get_image_info(xrefs=True)
        pic = fitz.Pixmap(source,xref["xref"])
        assert abs(xref["bbox"][1]/MM - 11)<.01 and W*pic.height/pic.width<81
    title(f,99,"Table S1   Mean regional deficit under different model assumptions (h)")
    text(f,169,99,"Main Fig. 3D",8.5,False,"right")
    text(f,5,107,"Main model: 3% minimum tract–substation weight, source path required, functionality threshold of 0.50.",8.4)
    line(f,5,112,169,c=hair)
    text(f,5,118,"Setting varied",8.5,True)
    columns=[68,94,121,153]
    for x,k in zip(columns,RULES):
        text(f,x,118,names[k],8.25,True,"center")
    line(f,5,122,169)
    table = []
    for i,(label,case) in enumerate(settings):
        y=127+i*8.6
        vals=base if case is None else base+delta.loc[case]
        table.append([label]+[f"{v:.2f}" for v in vals])
        assert vals.between(0,480).all()
        text(f,5,y,label,8.35,i==0)
        for x,v in zip(columns,vals):
            text(f,x,y,f"{v:.2f}",8.6,i==0,"center")
        if i in (0,2,3): line(f,5,y+4.3,169,c=grid,lw=.5)
    line(f,5,174,169)
    save(f,"S1",(pic,11))
    return table


def capacity():
    stations, binding, tracts, means=old.capacity()
    f=fig(179)
    old.region_map(f,tracts,binding)
    old.loading(f,stations,binding)
    for t in f.texts:
        if t.get_text().startswith("No increase"):
            t.set_text(f"Other SCE tracts ({int(tracts.strict_sce_supported.sum()-tracts.local_olinda_binding.sum())})")
        elif t.get_text().startswith("Olinda-affected"):
            t.set_text(f"Linked to Olinda ({int(tracts.local_olinda_binding.sum())})")
    for x,c,label in [(47,"#a4b4bd","Without capacity limits"),(94,blue,"With capacity limits")]:
        line(f,x,94,x+7,c=c,lw=4)
        text(f,x+9,94,label,8.5)
    for j,(domain,label) in enumerate(zip(old.DOMAINS,["C  All 676 SCE tracts with data","D  25 tracts linked to Olinda"])):
        left=35+69*j
        text(f,left+31.5,105,label,9.3,True,"center")
        a=ax(f,left,111,63,52)
        a.set(xlim=(0,57),ylim=(3.55,-.55),xticks=[0,10,20,30,40,50],yticks=range(4),
              yticklabels=[names[k] for k in RULES] if not j else [],xlabel="Mean service deficit (h)")
        a.tick_params(axis="y",length=0,pad=4,labelsize=8.15)
        a.set_axisbelow(True)
        a.grid(axis="x",lw=.4,color=grid)
        for i,k in enumerate(RULES):
            v=means.loc[domain,k]
            for dy,val,c in [(-.16,v.baseline_service_loss_hr,"#a4b4bd"),
                             (.16,v.capacity_bounded_service_loss_hr,blue)]:
                a.barh(i+dy,val,height=.26,color=c)
                a.text(val+1.1,i+dy,f"{val:.2f}",fontsize=8.05,va="center")
    save(f,"S2")
    return means


def by_group(means,levels):
    f=fig(177)
    title(f,6,"A  Mean service deficit at 1.00× crew availability (h)")
    labels=["Least vulnerable (Q1)","Most vulnerable (Q4)","Hospital-linked tracts"]
    for j,(metric,label) in enumerate(zip((Q1,Q4,HOSP),labels)):
        left=44+42.2*j
        text(f,left+18,16,label,8.75,True,"center")
        a=ax(f,left,22,32,63)
        a.set(xlim=(30,39),ylim=(7.5,-.5),xticks=[30,33,36,39],yticks=[])
        a.spines["left"].set_visible(False)
        a.grid(axis="x",lw=.45,color=grid)
        for i,k in enumerate(keys):
            y=22+(i+.5)*63/8
            if j==0:
                text(f,39.5,y,names[k],8.35,False,"right")
            value=means.loc[k,metric]
            assert 30 < value < 39
            a.plot(value,i,marker[k],ms=4.5,mew=.6,color=color[k])
            text(f,left+40.5,y,f"{value:.2f}",8.45,False,"right")
    for y in [22,22+4*63/8,22+7*63/8]:
        line(f,5,y,169,c=hair,lw=.48)
    for j,(metric,head) in enumerate(zip([Q4,HOSP],["B  Most vulnerable tracts (Q4)","C  Hospital-linked tracts"])):
        left=16+84*j
        text(f,left+32.5,102,head,9.4,True,"center")
        a=ax(f,left,110,65,43)
        x=np.array(old.CREWS)/old.BASE
        a.set(xlim=(.435,2.073),ylim=(29,56),xticks=x,xticklabels=[f"{v:.2f}" for v in x],
              yticks=[30,35,40,45,50,55],xlabel="Relative crew availability",ylabel="Mean service deficit (h)")
        a.grid(axis="y",lw=.45,color=grid)
        for k in RULES:
            y=[levels.loc[metric,k,f"C{n}_D1"] for n in old.CREWS]
            assert min(y)>29 and max(y)<56
            a.plot(x,y,marker=marker[k],ms=4.1,mew=.6,color=color[k],lw=1,ls=style[k])
    for x,k in zip([16,52,89,127],RULES):
        line(f,x,171,x+8,c=color[k],lw=1,ls=style[k])
        line(f,x+4,171,x+4,c=color[k],marker=marker[k],ms=4,markeredgewidth=.55)
        text(f,x+10,171,names[k],8.2)
    save(f,"S3")


def ga_evidence(regional):
    root=ROOT/"_ger14/results/diagnostics"
    trials=root/"ga_random_initialization_isolation_20261011"
    selected=root/"pure_random_ga_final_20261011"
    info=meta(trials/"EXPERIMENT_DESIGN_AND_SEEDS.json")
    config=info["fixed_ga"]
    winner=meta(selected/"FINAL_RANDOM_GA_CANDIDATE.json")
    assert winner["sequence_sha256"]==meta(qa/"GA_Matched_Preflight.json")["candidate_order_sha256"]
    assert winner["sequence_sha256"]==meta(qa/"GA_Reconciliation.json")["selected_order_sha256"]
    design=meta(selected/"PRODUCTION64_QA_REUSED.json")
    nplan=len(set(design["planning_sample_hashes"]))
    budget=winner["distinct_budget"]
    assert nplan==64 and budget==info["main_budget"]==100000
    runs=[r for r in meta(trials/"MAIN_EXECUTION.json")["final_rows"] if r["mode"]=="PURE_RANDOM_GA"]
    assert len({r["seed"] for r in runs})==len(runs)==20
    assert min(runs,key=lambda r:r["loss_hr"])["seed"]==winner["seed"]
    cuts=np.array([config["population"],1000,10000,50000,budget])
    # Step changes occur only when an archived run improved, not at interpolated budgets.
    traces=[]
    for run in runs:
        file=trials/"runs"/f"PURE_RANDOM_GA_{run['seed']}"/"STRICT_IMPROVEMENTS.json"
        if os.name=="nt": file=Path("\\\\?\\"+str(file))
        # Some logs also include the later extended search, outside Fig. 3D.
        rows=[r for r in meta(file) if r["distinct_evaluations"]<=budget]
        x=np.array([r["distinct_evaluations"] for r in rows])
        y=np.array([r["service_loss_hr"] for r in rows])
        assert x[-1]<=budget and (np.diff(x)>0).all() and (np.diff(y)<=0).all()
        same(y[-1],run["loss_hr"])
        traces.append((x,y))
    xx=np.unique(np.concatenate([cuts]+[x[x>=cuts[0]] for x,y in traces]))
    yy=np.vstack([y[np.searchsorted(x,xx,side="right")-1] for x,y in traces])
    same(yy[:,-1].min(),winner["planning_objective_hr"])
    oldcheck=meta(old.OUT/"checks.json")["search"]
    same(cuts,oldcheck["checkpoints"])
    same(yy[:,np.searchsorted(xx,cuts)],oldcheck["best_so_far_h"])
    validation=csv_input(selected/"REALIZATION_OUTCOMES.csv")
    assert validation.groupby("realization_id").physical_sha256.nunique().eq(1).all()
    indep=validation.pivot(index="realization_id",columns="strategy",values=pop)
    indep=indep.rename(columns={"GA-pure-random":ga,"Impact-first":imp})
    assert not len(indep.index.intersection(regional.index))
    assert len(indep)==2000 and len(regional)==1000
    evidence=[]
    for frame,file in [(regional,"GA_FORMAL_MATCHED_PAIRS"),(indep,"ga_separate_cohort_paired")]:
        expected=archived(file).set_index("realization_id",verify_integrity=True)[pop]
        diff=frame[ga]-frame[imp]
        same(diff.loc[expected.index],expected)
        assert len(diff)==len(expected) and diff.ne(0).all()
        evidence.append((len(frame),frame[ga].mean(),frame[imp].mean(),int((diff<0).sum())))
    return config,nplan,cuts,xx,yy,evidence


def ga_page(regional):
    config,nplan,cuts,xx,yy,ev=ga_evidence(regional)
    f=fig(160)
    title(f,6,f"A  Search for the lowest regional deficit ({nplan} planning simulations)")
    med=np.median(yy,axis=0)
    a=ax(f,18,16,146,52)
    a.set_xscale("log")
    a.set(xlim=(83,128000),ylim=(32.6,37.52),yticks=range(33,38),
          xlabel="Distinct repair orders evaluated per run",ylabel="Lowest mean deficit (h)")
    a.xaxis.set_major_locator(FixedLocator(cuts))
    a.set_xticklabels([f"{n:,}" for n in cuts])
    a.xaxis.set_minor_locator(NullLocator())
    for trace in yy:
        a.step(xx,trace,where="post",color="#acc4d0",lw=.55)
    a.step(xx,med,where="post",color=blue,lw=1.35)
    pts=med[np.searchsorted(xx,cuts)]
    a.plot(cuts,pts,"o",ms=4,color=blue)
    for j,(n,v) in enumerate(zip(cuts,pts)):
        a.annotate(f"{v:.2f}",(n,v),xytext=[(6,16),(7,18),(3,15),(0,8),(0,8)][j],
                   textcoords="offset points",ha="left" if j<3 else "center",fontsize=8.4,
                   color=blue,weight="bold")
    for x,label,c in [(100,f"{len(yy)} GA runs","#acc4d0"),(136,"Median",blue)]:
        line(f,x,21,x+8,c=c,lw=1.15)
        text(f,x+10,21,label,8.35)
    line(f,5,85,169,c=hair)
    assert config["mutation_operator"]=="swap" and config["crossover_operator"]=="ordered"
    for x,label,value in [
        (19,"Population size",config["population"]),
        (51,"Tournament size",config["tournament"]),
        (86,"Ordered crossover",f"{config['crossover']:.0%}"),
        (122,"Swap mutation",f"{config['mutation']:.0%}"),
        (155,"Elites retained",config["elites"])]:
        text(f,x,90,label,8.35,True,"center")
        text(f,x,96,str(value),8.55,False,"center")
    line(f,5,101,169,c=hair)
    title(f,111,"B  Selected GA order and Impact-first")
    text(f,62,120,"Mean regional deficit (h)",8.55,True,"center")
    text(f,130,120,"Simulations with lower regional deficit",8.55,True,"center")
    text(f,5,127,"Evaluation",8.35,True)
    for x,k in [(51,ga),(74,imp)]:
        text(f,x,127,names[k],8.3,True,"center")
    for x,k in [(101,ga),(135,imp)]:
        line(f,x,127,x+5,c=color[k],lw=4)
        text(f,x+7.5,127,names[k],8.25)
    line(f,5,131,169,c=hair)
    for j,(n,mga,mimp,wins) in enumerate(ev):
        y=138+13*j
        text(f,5,y,[f"Fig. 3D ({n:,})",f"Independent ({n:,})"][j],8.2)
        text(f,51,y,f"{mga:.2f}",8.6,False,"center")
        text(f,74,y,f"{mimp:.2f}",8.6,False,"center")
        split=92+76*wins/n
        line(f,92,y,split,c=color[ga],lw=20,solid_capstyle="butt")
        line(f,split,y,168,c=color[imp],lw=20,solid_capstyle="butt")
        text(f,(92+split)/2,y,f"{wins:,}",8.6,True,"center",c="white")
        text(f,(split+168)/2,y,f"{n-wins:,}",8.25,True,"center",c="#202020")
    save(f,"S4")
    return ev,pts


def assemble():
    for face,file in [("Arial","arial.ttf"),("Arial-Bold","arialbd.ttf")]:
        pdfmetrics.registerFont(TTFont(face,str(Path(os.environ["WINDIR"])/"Fonts"/file)))
    stream=BytesIO()
    doc=Canvas(stream,invariant=1,pageCompression=1,initialFontName="Arial")
    doc.setTitle("NHR supplementary figures and table")
    for (heading,ref),pdf in zip(HEAD,pages,strict=True):
        w,h=pdf[0].rect.width,pdf[0].rect.height+TOP*MM
        doc.setPageSize((w,h))
        doc.setFont("Arial-Bold",10.5)
        doc.setFillColor(HexColor(ink))
        doc.drawString(5*MM,h-8*MM,heading)
        doc.setFont("Arial",8.5)
        doc.drawRightString(169*MM,h-8*MM,ref)
        assert pdfmetrics.stringWidth(heading,"Arial-Bold",10.5)+pdfmetrics.stringWidth(ref,"Arial",8.5)<157*MM
        doc.setLineWidth(.55)
        doc.setStrokeColor(HexColor(hair))
        doc.line(5*MM,h-11*MM,169*MM,h-11*MM)
        doc.showPage()
    doc.save()
    with fitz.open(stream=stream.getvalue(),filetype="pdf") as out:
        for i,page in enumerate(out):
            page.show_pdf_page(fitz.Rect(0,TOP*MM,page.rect.width,page.rect.height),pages[i],0)
        out.set_toc([[1,s,i+1] for i,(s,_) in enumerate(HEAD)])
        out.set_page_labels([dict(startpage=0,prefix="S",style="D",firstpagenum=1)])
        return out.tobytes(garbage=4,deflate=True)


def descriptions(table,ev):
    head = ["Setting"]+[names[k] for k in RULES]
    lines = ["# NHR supplementary figures", "",
        "**Fig. S1. Substation assignments (Fig. 1).** A shows utility territories. B compares assigned substations with candidates listed by Southern California Edison (SCE) for 337 tracts. Agreement does not establish which feeder serves each tract.", "",
        "**Table S1. Regional service deficit (Fig. 3D).** Each row changes one assumption while retaining the same repair schedules. The main model requires a path to an active source, a minimum tract–substation weight of 3%, and a station functionality threshold of 0.50.", "",
        "Mean population-weighted deficit (h)", "",
        "| "+" | ".join(head)+" |","|---|---:|---:|---:|---:|",
        *["| "+" | ".join(row)+" |" for row in table],"",
        "**Fig. S2. Capacity limits (Figs. 2 and 3).** Only Olinda had a planning load above capacity. The test capped its modeled availability at capacity divided by planning load. C and D compare population-weighted deficits for all 676 SCE tracts with data and the 25 of those tracts linked to Olinda.", "",
        "**Fig. S3. Community service deficits (Fig. 3D–E).** A compares eight repair orders at the reference crew level. Quartile means use population weights; hospital-linked tracts receive equal weight. B and C vary the number of crews with repair durations held fixed.", "",
        "**Fig. S4. Genetic algorithm (Fig. 3D).** A tracks the lowest regional mean deficit found in each run on the same 64 planning simulations. The order with the lowest final mean was tested against Impact-first, the lowest-deficit priority rule in Fig. 3D. B counts which order gave a lower deficit in each simulation.", "",
        "Table S1, Figs. S2–S3 and the first row of S4B use 1,000 matched simulations for the ground motion with a 2% probability of exceedance in 50 years. S4B also reports 2,000 independent simulations. Deficit is the integral of one minus modeled service availability over 480 h.", ""]
    assert [row[0] for row in ev]==[1000,2000]
    return "\n".join(lines)


def validate(raw,means,table,cap,ev):
    with fitz.open(stream=raw,filetype="pdf") as pdf, pdfium.PdfDocument(raw) as second:
        assert len(pdf)==len(second)==4
        for i,page in enumerate(pdf):
            w,h=page.rect.width/MM,page.rect.height/MM
            same(w,W,.001)
            assert all("Arial" in font[3] and pdf.extract_font(font[0])[3] for font in page.get_fonts())
            assert not page.get_links() and not list(page.annots())
            assert not checks[f"S{i+1}"]["overlap_flags"],checks[f"S{i+1}"]
            content=page.get_text()
            assert not any(term in content.lower() for term in
                ("proxy","reference strategy","paired difference","pairwise","latent","policy","percentile","bootstrap","best loss"))
            assert all(page.rect.contains(fitz.Rect(wd[:4])) for wd in page.get_text("words"))
            pix=page.get_pixmap(dpi=DPI)
            one=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
            two=np.asarray(second[i].render(scale=DPI/72).to_pil().convert("RGB"))
            assert one.shape==two.shape
            error=np.abs(one.astype(float)-two).mean()
            y,x=np.where(one.min(axis=2)<195)
            margin=np.array([x.min(),one.shape[1]-1-x.max(),y.min(),one.shape[0]-1-y.max()])/(2*MM)
            assert error<5 and min(margin)>1.5,(i,margin,error)
            print(f"S{i+1} {w:.0f} x {h:.1f} mm, margins {margin.round(1)}, render difference {error:.2f}")
        def verify_cells(num,strings):
            printed=[w[4] for w in pdf[num].get_text("words")]
            for value in strings:
                printed.remove(value)
        verify_cells(0,[v for row in table for v in row[1:]])
        verify_cells(1,[f"{val:.2f}" for col in ["baseline_service_loss_hr","capacity_bounded_service_loss_hr"] for val in cap[col]])
        verify_cells(2,[f"{v:.2f}" for v in means[[Q1,Q4,HOSP]].values.ravel()])
        verify_cells(3,[v for n,g,h,w in ev for v in [f"{g:.2f}",f"{h:.2f}",f"{w:,}",f"{n-w:,}"]])
        with fitz.open(MAIN) as main:
            page=main[2].get_text()
            assert all(f"{m:.2f}" in page for m in means[pop])
            assert len(main)==5 and "67.2%" in main[3].get_text()


if __name__=="__main__":
    means,regional,levels=groups()
    table=mapping(means)
    cap=capacity()
    by_group(means,levels)
    ev,pts=ga_page(regional)
    raw=assemble()
    validate(raw,means,table,cap,ev)
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/"NHR_Supplement.pdf").write_bytes(raw)
    (OUT/"Supplement.md").write_text(descriptions(table,ev),encoding="utf-8")
    print("GA scores:",ev,"Median:",pts)
    print("Bytes",len(raw))
