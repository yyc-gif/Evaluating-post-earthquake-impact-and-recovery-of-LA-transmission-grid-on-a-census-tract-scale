"""Apply the targeted NHR narrative and caption changes to copies of the Word originals."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree


HERE=Path(__file__).resolve().parent
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}
XML_SPACE='{http://www.w3.org/XML/1998/namespace}space'
CAPTION=re.compile(r'^Fig\. (S?\d+)\. ')


def captions(base):
    content={CAPTION.match(s)[1]:s for s in base.read_text(encoding='utf-8').splitlines() if CAPTION.match(s)}
    assert list(content)==[str(i) for i in range(1,8)]+[f'S{i}' for i in range(1,10)]
    originals=dict(content)
    content['5']=originals['6'].replace('Fig. 6.','Fig. 5.',1)
    content['6']=(
        'Fig. 6. Spatial redistribution under Impact-first versus Degree-first. (A) Mean tract deficit under Impact-first '
        'minus Degree-first for the 2%-in-50-year scenario at reference resources. Negative values favor Impact-first; '
        'dark outlines mark areas of greater deficit under Impact-first. (B) Cumulative distribution of the same 2,299 '
        'positive-population tract differences. The dashed line is the population-weighted regional mean (−2.11 h); '
        'the solid line marks zero. Tract values average 1,000 matched realizations over the 480 h deficit window.')
    content['7']=(
        'Fig. 7. Tract recovery types, policy sensitivity, and social vulnerability. (A) Tract distributions for the '
        'three frozen types. Mean additional deficit is the difference from matched Unconstrained recovery, averaged '
        'equally across Impact-first, Hospital-first, Degree-first, Betweenness-first and Vulnerability-first. The '
        'five-policy range is the highest minus lowest mean for each tract, not a measure of uncertainty. Dots mark '
        'medians. (B) Standardized clustering features. Spectral network impact is dependency-weighted substation '
        'spectral-connectivity impact, not the Impact-first priority score. (C, D) Recovery types and mean total '
        'deficit with SoVI. Outlines mark Q4 tracts with mean total deficits of at least 38.4 h, the rounded tract '
        'upper-quartile cutoff. SoVI, baseline deficit and mean additional deficit were clustering inputs. '
        'The outlines show descriptive overlap, not statistical significance.')
    content['S9']=originals['S9'].replace('Fig. 6 shows','Fig. 5 shows')
    content['S10']=(
        'Fig. S10. Largest tract differences among eight scheduled restoration rules, including Random. (A) Highest '
        'minus lowest mean deficit for each of 2,299 positive-population tracts across all 28 pairs at reference resources. '
        '(B) Numbers of tracts by the lower-deficit rule (rows) and higher-deficit rule (columns) of the extreme '
        'pair. The 17 tracts with ties are shown in A but not counted in B. Unlike Fig. 6, this figure shows the '
        'magnitude of differences across all eight rules, not the sign of one shared comparison.')
    return content


def text(p):
    return ''.join(p.xpath('.//w:t/text()',namespaces=NS))


def change(p,new,split_label=False):
    spans=p.xpath('./w:r/w:t',namespaces=NS)
    assert spans and text(p)==''.join(t.text or '' for t in spans),text(p)[:70]
    and_then=[new]
    if split_label and len(spans)>1:
        match=CAPTION.match(new)
        and_then=[match[0].rstrip(), ' '+new[match.end():]]
    for i,t in enumerate(spans):
        t.text=and_then[i] if i<len(and_then) else ''
        t.set(XML_SPACE,'preserve')


def replace_gallery(doc,caps):
    old=[p for p in doc.xpath('./w:body/w:p',namespaces=NS) if CAPTION.match(text(p))]
    assert len(old)==21 and CAPTION.match(text(old[0]))[1]=='1'
    for p,s in zip(old,caps.values()): change(p,s,split_label=True)
    for p in old[len(caps):]: p.getparent().remove(p)


def integrate(doc,passages):
    p=doc.xpath('./w:body/w:p',namespaces=NS)
    heads={}
    for number,title,body in re.findall(r'^## (4\.[345]) ([^\n]+)\n\n(.*?)(?=^## |\Z)',passages,flags=re.M|re.S):
        heads[number]=(f'{number} {title}',body.strip().split('\n\n'))
    assert [len(heads[k][1]) for k in ['4.3','4.4','4.5']]==[1,3,4]
    assert text(p[203]).startswith('The network-oriented rules') and text(p[204]).startswith('4.4 ')
    assert text(p[208]).startswith('4.5 ') and text(p[211]).startswith('5.Conclusion')
    for i in [195,196,198,199,202]:
        v=text(p[i])
        for old,new in [('2(a, b)','2A, B'),('2(c, d)','2C, D'),('3(a)','3A'),('3(b)','3B'),('3(c, d)','3C, D'),('4c–f','4C–F')]:
            v=v.replace(old,new)
        if i==199:
            v=v.replace('Mean deficits vary across tracts even without finite-crew dispatch',
                        'Mean deficits range from 20.16 to 42.93 h across populated tracts even without finite-crew dispatch')
        change(p[i],v)
    change(p[203],heads['4.3'][1][0]); change(p[204],heads['4.4'][0]); change(p[208],heads['4.5'][0])
    for i,v in zip([205,206,207,209,210],heads['4.4'][1]+heads['4.5'][1][:2]): change(p[i],v)
    for v in heads['4.5'][1][2:]:
        cloned=deepcopy(p[210])
        for name in list(cloned.attrib):
            if name.endswith(('paraId','textId')): del cloned.attrib[name]
        change(cloned,v); p[211].addprevious(cloned)
    body='\n'.join(text(o) for o in doc.xpath('./w:body/w:p',namespaces=NS) if not CAPTION.match(text(o)))
    assert not re.search(r'Fig\. S1[1-4]\b',body)
    assert body.index('Fig. 5A, C')<body.index('across 2,299 populated tracts (Fig. 6)')<body.index('signed Impact-first minus Degree-first difference')


def rewrite(in_path,out_path,fn):
    name='word/document.xml'
    with ZipFile(in_path) as z:
        doc=etree.fromstring(z.read(name))
        fn(doc)
        with ZipFile(out_path,'w') as out:
            for member in z.infolist():
                out.writestr(member,etree.tostring(doc,encoding='UTF-8',xml_declaration=True,standalone=True)
                             if member.filename==name else z.read(member))
    with ZipFile(out_path) as readback:
        assert readback.testzip() is None


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--manuscript',type=Path,required=True)
    parser.add_argument('--caption-template',type=Path,required=True)
    parser.add_argument('--caption-base',type=Path,required=True)
    opt=parser.parse_args()
    caps=captions(opt.caption_base)
    (HERE/'NHR_Figure_Captions.md').write_text('# NHR figure captions\n\n'+'\n\n'.join(caps.values())+'\n',encoding='utf-8')
    passages=(HERE/'NHR_Manuscript_Passages.md').read_text(encoding='utf-8')

    def update(doc):
        integrate(doc,passages); replace_gallery(doc,caps)

    rewrite(opt.manuscript,HERE/'LA_Grid_NHR_Policy_Narrative_Working_Copy.docx',update)
    rewrite(opt.caption_template,HERE/'NHR_Figure_Captions.docx',lambda d: replace_gallery(d,caps))


if __name__=='__main__':
    main()
