"""Synchronize the detached captions and manuscript with the revised figures."""
from argparse import ArgumentParser
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree


OUT=Path(__file__).resolve().parent
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
CAP=re.compile(r'^Fig\. (S?\d+)\. ')
NEW={
    '3':'Recovery under parallel repair, without crew or travel limits. (A) Time for regional population-weighted '
        'availability to reach 80% under 2%-in-50-year ground motions. (B) The stacked bars show how station damage, '
        'the functionality threshold, and source paths contribute to the mean 480 h deficit. The numbers below the bars '
        'give the component means for each scenario in hours; values are rounded independently. (C) Mean cumulative '
        'service deficit by populated tract under 2%-in-50-year ground motions.',
    '4':'Restoration priorities at reference resources. (A, B) Population-weighted service availability from 10 to 70 h. '
        '(C–F) Paired differences relative to Impact-first; points are means and whiskers are empirical 5th–95th percentiles '
        'across the same 1,000 realizations. (G) Probability that a station is both functional and connected to a Core '
        'source using all functional paths (solid) or one fixed path (dashed), weighted by population and tract dependencies. '
        '(H) Gain in that same probability from allowing all functional paths, in percentage points. G and H use the '
        'same eight scheduled rules and times. Comparable source-path curves are not available for Selected GA.',
    '5':'Crew availability and repair duration. (A, B) Overall mean service deficit across eight scheduled rules. '
        '(C–H) Paired differences for Vulnerability-first relative to Hospital-first, Impact-first, and Degree-first, '
        'for Q4, the Q4–Q1 gap, and hospital-linked tracts. Each sweep changes one resource; 1.00 is the reference '
        'setting. Whiskers are 95% bootstrap confidence intervals where available. Hospital-linked differences relative '
        'to Degree-first were retained as means only. A positive Q4–Q1 gap means greater deficit in Q4.',
    '6':'Tract service deficit under Impact-first and Degree-first. (A) Signed difference in mean deficit by tract; '
        'negative values indicate less deficit under Impact-first. (B) Percentage of populated tracts in each SoVI '
        'quartile with lower mean deficit under Impact-first. Tracts receive equal weight within each quartile. Values '
        'use 1,000 matched realizations with reference repair resources and a 480 h deficit window.',
}
RESULTS={
    'The tract maps distinguish':
        'Even when all repairs can start in parallel, mean cumulative service deficit ranges from 20.16 to 42.93 h '
        'across populated tracts (Fig. 3C). Tracts depend on different substations and paths to Core sources. '
        'The disparity therefore exists before the model imposes travel, crew queues, or any dispatch priority.',
    'Figure 4G shows the same deficit components':
        'The four network priorities have higher overall deficits than Impact-first at reference resources (Fig. 4C). '
        'Figures 4G and 4H address a different question: how much source access does the model gain from alternative '
        'functional paths during scheduled repairs? The difference between the two curves in G gives the gain in H '
        'for the same rule and time. This is a joint probability of station functionality and source connection, '
        'not a measure of delivered electricity or cumulative service deficit.',
    'The resource setting also changes':
        'Relative to Impact-first, Vulnerability-first reduces mean Q4 deficit by 2.73 h at the lowest crew level, '
        '0.71 h at the reference level, and 0.02 h at the highest level (Fig. 5C). With longer repairs, the reduction '
        'in Q4 deficit increases from 0.53 to 1.06 h over the tested range (Fig. 5D). At reference resources Q1 deficit '
        'rises by 2.16 h, so the Q4–Q1 gap moves from −2.60 to −5.47 h. The reduction in Q4 deficit does not narrow '
        'the gap (Fig. 5E, F). Overall deficit rises by 0.66 h (Fig. 5A, B), and the mean deficit across '
        'hospital-linked tracts rises by 0.88 h (Fig. 5G, H), at that reference setting.',
    'Impact-first reduces the regional population-weighted deficit':
        'Population-weighted regional deficit is 2.11 h lower under Impact-first than under Degree-first. The '
        'map shows where the two rules differ: Impact-first reduces mean deficit in 1,352 populated tracts and '
        'raises it in 947 (Fig. 6A). Tract differences range from −19.56 to +24.26 h. The proportion of tracts with '
        'lower deficit under Impact-first is 58.0% in Q1, 62.4% in Q2, 52.3% in Q3 and 62.7% in Q4 (Fig. 6B). '
        'These are equal-tract shares, not population shares or measurements of the time when power returns.',
}


def content(p): return ''.join(p.xpath('.//w:t/text()',namespaces=NS))


def put(p,value,caption=False):
    nodes=p.xpath('./w:r/w:t',namespaces=NS)
    assert nodes and content(p)==''.join(t.text or '' for t in nodes)
    values=[value]
    if caption and len(nodes)>1:
        m=CAP.match(value); values=[m[0].rstrip(),' '+value[m.end():]]
    for i,t in enumerate(nodes):
        t.text=values[i] if i<len(values) else ''
        t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')


def rewrite(src,dst,captions,body):
    item='word/document.xml'
    with ZipFile(src) as z:
        root=etree.fromstring(z.read(item))
        found=set(); labels=[]
        for p in root.xpath('./w:body/w:p',namespaces=NS):
            s=content(p)
            if m:=CAP.match(s):
                labels.append(m[1]); put(p,captions[m[1]],True)
            elif body:
                for k,v in RESULTS.items():
                    if s.startswith(k):
                        assert k not in found; put(p,v); found.add(k)
                        break
        assert labels==list(captions) and (not body or found==set(RESULTS))
        with ZipFile(dst,'w') as d:
            for r in z.infolist():
                d.writestr(r,etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True) if r.filename==item else z.read(r))


def main():
    parser=ArgumentParser(description=__doc__); parser.add_argument('--previous',type=Path,required=True)
    prev=parser.parse_args().previous
    caps={m[1]:(f'Fig. {m[1]}. {NEW[m[1]]}' if m[1] in NEW else s)
          for s in (prev/'NHR_Figure_Captions.md').read_text(encoding='utf-8').splitlines() if (m:=CAP.match(s))}
    (OUT/'NHR_Figure_Captions.md').write_text('# NHR figure captions\n\n'+'\n\n'.join(caps.values())+'\n',encoding='utf-8')
    (OUT/'NHR_Manuscript_Passages.md').write_text('# Revised Results passages\n\n'+'\n\n'.join(RESULTS.values())+'\n',encoding='utf-8')
    rewrite(prev/'LA_Grid_NHR_Recovery_Working_Copy.docx',OUT/'LA_Grid_NHR_Figure_Clarity_Working_Copy.docx',caps,True)
    rewrite(prev/'NHR_Figure_Captions.docx',OUT/'NHR_Figure_Captions.docx',caps,False)


if __name__=='__main__': main()
