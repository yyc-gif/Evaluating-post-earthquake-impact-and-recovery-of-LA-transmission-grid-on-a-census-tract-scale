"""Sync the seven main and seven supplementary figures with the Word working copy."""
from argparse import ArgumentParser
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree


OUT=Path(__file__).resolve().parent
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
CAP=re.compile(r'^Fig\. (S?\d+)\. ')
NEW_CAPTIONS={
    '3': 'Service recovery under parallel repair without crew or travel limits. (A) Time for population-weighted '
         'regional availability to reach 80% across 1,000 realizations of 2%-in-50-year ground motions. '
         '(B) Mean service deficit over 480 h, separated into station damage, threshold and source-path losses for '
         'each scenario; values are rounded independently. (C, D) Mean cumulative deficit and mean time to 80% availability for each of 2,299 populated tracts '
         'under 2%-in-50-year ground motions. (E) Probability that a station is functional and Core-connected, weighted '
         'by population and tract dependencies, with all functional paths available or only the fixed path.',
    '4': 'Restoration priorities at reference resources. (A, B) Population-weighted availability from 10 to 70 h. '
         '(C–F) Mean paired changes relative to Impact-first; whiskers show empirical 5th–95th percentiles. '
         '(G) Mean contributions of station damage, functionality thresholds and source paths to overall service deficit '
         'for all eight scheduled rules, Selected GA, and parallel repair (Unconstrained). G shows absolute levels rather '
         'than pairwise contrasts. (H) Additional probability of being functional and Core-connected when all functional '
         'paths are available instead of the fixed path, in percentage points (pp). Scheduled rules use the same colors '
         'as A and B; no comparable path curve is available for Selected GA. Fig. S7 gives the separate GA evaluation.',
    '5': 'Effects of repair resources on overall and distributional outcomes. (A, B) Overall mean deficit for the eight '
         'scheduled rules. The crew and repair-duration sweeps vary one factor at a time; 1.00 denotes the reference '
         'setting used in Fig. 4. (C–F) Paired effects of Vulnerability-first relative to Hospital-first, Impact-first, '
         'and Degree-first, with 95% bootstrap confidence intervals. Q4 is the most socially vulnerable quartile. '
         'The Q4–Q1 gap is positive when Q4 has greater deficit, and the change in that gap compares the two rules '
         'after calculating it separately for each matched realization.',
    '6': 'Geography of differences between repair priorities. (A) Signed tract comparisons of Impact-first with '
         'Degree-first. Negative values indicate less deficit with Impact-first; dark boundaries mark areas with more '
         'deficit under Impact-first. (B) Within-tract range across the five rules used in Fig. 7, showing the distance '
         'between the highest and lowest means regardless of which rule is better. Values use 1,000 matched '
         'realizations over 480 h for 2,299 populated tracts under the probabilistic scenario at reference resources.',
    'S3':'Sensitivity to model assumptions. Matched deficit changes relative to (A) the 0.03 mapping cutoff, '
         '(B) retaining the source requirement at a functionality threshold of 0.50, and (C) a 0.50 threshold with '
         'source access required. Alternatives are 0 and 0.01 in A and 0.05 and 0.75 in C. Whiskers are empirical 5th–95th percentiles.',
    'S7':'Genetic-algorithm search and separate evaluation. (A, B) Search progress and starting and final deficits in '
         '20 runs using 64 planning simulations. (C, D) Selected GA relative to Impact-first on 2,000 simulations '
         'not used in the search or in Fig. 4. Mean overall deficit was 0.533 h lower, with reductions in 1,741 simulations. '
         'This comparison does not establish global optimality.',
}
PASSAGES=[
    ('To separate the effects of network damage',
     'To separate the effects of network damage and tract dependencies from repair logistics, the Unconstrained '
     'case lets every repair begin in parallel and retains the sampled repair durations. Under 2%-in-50-year ground '
     'motions, the region first reaches 80% population-weighted availability after a median of 43.3 h across 1,000 '
     'realizations (Fig. 3A). The regional mean cumulative deficit is 31.34 equivalent hours of full service loss over '
     '480 h: 26.89 h from substation damage, 0.88 h associated with the functionality threshold, and 3.57 h '
     'associated with the source-path requirement (Fig. 3B). These are terms in the service calculation, not '
     'independently identified causal effects.'),
    ('Even without repair logistics,',
     'The tract maps distinguish the amount of service lost from the time to cross a recovery threshold (Fig. 3C, D). '
     'Even with parallel repairs, mean cumulative deficits range from 20.16 to 42.93 h because tracts depend on '
     'different substations and functional paths. At 24 h, allowing all functional paths rather than one fixed path '
     'raises the modeled joint probability of station functionality and Core-source connection by 16.5 percentage '
     'points (Fig. 3E). Thus unequal recovery can arise before dispatch priorities, crew queues, or travel enter the model.'),
    ('Compared with Impact-first, each of the four network priorities',
     'Figure 4G shows the same deficit components across all rules and both comparison cases. The four network '
     'priorities incur less source-path deficit than Impact-first (2.42 to 2.86 h rather than 4.17 h), but greater '
     'station-damage deficit leaves them with higher overall deficits. Figure 4H shows when alternative paths add '
     'source access during scheduled repairs. The plotted gain is a difference in joint functionality and connectivity '
     'probability, not an estimate of delivered electricity or accumulated deficit.'),
    ('The priority comparison in Fig. 4 holds resources fixed.',
     'Figure 4 compares priorities at fixed resources; Figure 5 tests whether those differences persist when more '
     'crews are available or repairs occupy them longer. Regional mean deficits are more similar across rules at the '
     'higher crew levels (Fig. 5A), while longer repairs increase regional deficits across all rules (Fig. 5B). '
     'These sweeps vary one factor at a time and do not establish that outcomes converge within individual tracts.'),
    ('The priorities also differ across outcomes.',
     'The resource setting also changes the benefit of prioritizing vulnerable communities. Relative to Impact-first, '
     'Vulnerability-first reduces mean Q4 deficit by 2.73 h at the lowest crew level, by 0.71 h at the reference level, '
     'and by 0.02 h at the highest level (Fig. 5C). With longer repairs, that Q4 reduction increases from 0.53 to 1.06 h '
     'over the tested range (Fig. 5D). At the reference setting, Q1 deficit rises by 2.16 h, so the Q4–Q1 gap moves '
     'from −2.60 h under Impact-first to −5.47 h under Vulnerability-first; the Q4 improvement does not narrow the '
     'gap (Fig. 5E, F). Overall and hospital-linked deficits rise by 0.66 h and 0.88 h at that setting (Fig. 4C, E).'),
    ('To see where the regional advantage comes from,',
     'Impact-first reduces the regional population-weighted deficit by 2.11 h relative to Degree-first, but it '
     'raises mean deficit in 947 populated tracts and lowers it in 1,352. The signed tract differences range from '
     '−19.56 to +24.26 h (Fig. 6A). The range across five rules identifies where tract outcomes are most sensitive '
     'to the choice of priority without assuming the same two rules define the extreme values everywhere (Fig. 6B). '
     'Both maps describe the cumulative 480 h service shortfall, not changes in the time when power returns.'),
    ('The three frozen community types distinguish',
     'Under parallel repair, mean tract deficits are 30.06 h in C1 (1,235 tracts), 27.80 h in C2 (428 tracts), '
     'and 37.20 h in C3 (636 tracts). Across the five scheduled priorities at reference resources, the same groups '
     'incur 1.75, 7.10, and 3.97 h of additional deficit, respectively (Fig. 7). C2 has the smallest deficit under '
     'parallel repair but incurs the greatest additional loss when crew and travel limits are imposed. Additional '
     'deficit is the increase over the matched parallel-repair case, not time spent waiting for a crew.'),
]


def prose(s):
    s=s.replace('Fig. S8','Fig. S7').replace('Figure S8','Figure S7')
    s=s.replace('Impact-first minus Degree-first difference','difference between Impact-first and Degree-first')
    s=s.replace('Impact-first minus Degree-first','difference between Impact-first and Degree-first')
    s=s.replace('Q4 minus Q1 deficit','Q4–Q1 deficit').replace('Q4 minus Q1','Q4–Q1')
    s=s.replace('highest minus lowest policy mean','range between the highest and lowest policy means')
    s=re.sub(r'\bBaseline service deficit\b','Service deficit under parallel repair',s)
    s=re.sub(r'\bbaseline deficit\b','deficit under parallel repair',s)
    s=s.replace('baseline and additional deficits','deficits under parallel repair and added deficits')
    return s


def ptext(e): return ''.join(e.xpath('.//w:t/text()',namespaces=NS))


def write(p,s,cap=False):
    ts=p.xpath('./w:r/w:t',namespaces=NS)
    assert ts and ptext(p)==''.join(t.text or '' for t in ts),ptext(p)[:80]
    values=[s]
    if cap and len(ts)>1:
        m=CAP.match(s); values=[m[0].rstrip(),' '+s[m.end():]]
    for i,t in enumerate(ts):
        t.text=values[i] if i<len(values) else ''
        t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')


def rewrite(source,destination,captions,main):
    item='word/document.xml'
    with ZipFile(source) as src:
        tree=etree.fromstring(src.read(item)); ps=tree.xpath('./w:body/w:p',namespaces=NS)
        for p in ps:
            s=ptext(p)
            if m:=CAP.match(s):
                if m[1] in captions: write(p,captions[m[1]],True)
                else: p.getparent().remove(p)
            elif main:
                selected=[v for k,v in PASSAGES if s.startswith(k)]
                assert len(selected)<=1
                if selected: write(p,selected[0])
                elif s.startswith(('On a separate','The Selected GA','The signed Impact-first','The three frozen community',
                                   'Baseline service deficit','Baseline deficit,','These findings address','The recovery profiles',
                                   'Impact-first has','Priorities should','2. Matched strategy','3. Recovery profiles')):
                    n=prose(s)
                    if s!=n: write(p,n)
        if main:
            body=' '.join(ptext(p) for p in ps if not CAP.match(ptext(p)))
            for _,s in PASSAGES: assert s in body
            assert not re.search(r'\bFig(?:ure)?\.?(?:\s+)S(?:8|9|10)\b',body)
            assert 'Fig. S7' in body
        with ZipFile(destination,'w') as dest:
            for record in src.infolist():
                dest.writestr(record,etree.tostring(tree,encoding='UTF-8',xml_declaration=True,standalone=True)
                              if record.filename==item else src.read(record))


def main():
    arg=ArgumentParser(description=__doc__); arg.add_argument('--previous',type=Path,required=True)
    prev=arg.parse_args().previous
    old={m[1]:s for s in (prev/'NHR_Figure_Captions.md').read_text(encoding='utf-8').splitlines() if (m:=CAP.match(s))}
    caps={k:(f'Fig. {k}. {NEW_CAPTIONS[k]}' if k in NEW_CAPTIONS else prose(old[k])) for k in old if k not in ('S8','S9','S10')}
    (OUT/'NHR_Figure_Captions.md').write_text('# NHR figure captions\n\n'+'\n\n'.join(caps.values())+'\n',encoding='utf-8')
    (OUT/'NHR_Manuscript_Passages.md').write_text('# Revised Results paragraphs\n\n'+'\n\n'.join(s for _,s in PASSAGES)+'\n',encoding='utf-8')
    rewrite(prev/'LA_Grid_NHR_Separate_Recovery_Working_Copy.docx',OUT/'LA_Grid_NHR_Recovery_Working_Copy.docx',caps,True)
    rewrite(prev/'NHR_Figure_Captions.docx',OUT/'NHR_Figure_Captions.docx',caps,False)


if __name__=='__main__': main()
