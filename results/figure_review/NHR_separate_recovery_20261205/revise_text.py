"""Update the manuscript and detached captions without altering unrelated Word content."""
from argparse import ArgumentParser
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree


HERE=Path(__file__).resolve().parent
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}
CAP=re.compile(r'^Fig\. (S?\d+)\. ')
CAPTIONS={
    '2': 'Transmission network and initial impacts before repair. (A, B) Physical and reduced networks. '
         '(C, D) Mean station damage states and initial modeled tract availability for four scenarios. '
         '(E, F) Pre-repair probability of reaching a Core source conditional on the target station being functional, '
         'and the probability gain over its fixed path. Station states were sampled independently under 2%-in-50-year ground motions.',
    '3': 'Modeled recovery before logistics are imposed. (A) Regional availability under Unconstrained parallel repair '
         'for the 2%-in-50-year scenario. Repairs retain their sampled durations but face no crew or travel limits. '
         '(B) Ordered accounting for damage, functionality thresholds and source paths for all four scenarios. '
         '(C, D) Baseline deficit by tract and its cumulative distribution across 2,299 populated tracts. '
         'The dashed line is the population-weighted regional mean. Deficit integrates one minus availability over 480 h. '
         'See Fig. S7 for time to 80% availability.',
    '4': 'Modeled recovery under finite-crew restoration at reference resources. (A, B) Population-weighted '
         'availability through the rising portion of the curves (10–70 h); the Unconstrained baseline is repeated for comparison. '
         '(C–F) Paired changes from Impact-first in overall deficit, Q4 deficit, hospital-linked deficit and population-weighted Gini. '
         '(G) Source-path contribution and total service deficit for each network priority minus Impact-first. '
         'Points are means and whiskers are empirical 5th–95th percentiles across 1,000 matched realizations. '
         'Figure S8 evaluates the same GA ordering on a separate 2,000 realizations.',
    '5': 'Sensitivity of restoration priorities to repair resources. (A) Varies crew availability at fixed repair durations; '
         '(B) varies repair duration at fixed crew availability. A multiplier of 1.00 denotes the reference setting '
         'used in Fig. 4. (C, D) Highest minus lowest regional mean deficit, compared across seven directed rules '
         'and all eight rules including Random. The two sweeps vary one input at a time. Figure S9 reports group-level responses.',
    '6': 'Spatial redistribution under Impact-first versus Degree-first. Mean tract deficit under Impact-first minus '
         'Degree-first at reference resources for the 2%-in-50-year scenario. Negative values indicate less deficit '
         'with Impact-first; dark outlines mark areas of greater deficit under Impact-first. Values are means over '
         '1,000 matched realizations for 2,299 populated tracts, with deficits integrated over 480 h.',
    'S1': 'Utility-compatible assignment validation. (A) Utility-compatible tract assignments. (B) Agreement with public '
          'Southern California Edison candidate-assignment records for comparable tracts.',
    'S2': 'Geography of initial service disruption. Mean initial modeled tract availability for the four scenarios '
          'on a common 0–1 scale. Probabilistic denotes 2%-in-50-year ground motions. The maps show where the initial '
          'availability levels summarized in Fig. 2D occur.',
    'S9': 'Resource sensitivity of group-level outcomes for Vulnerability-first minus Hospital-first, Impact-first or '
          'Degree-first. The left column varies crew availability and the right varies repair duration. (A, B) Q4 deficit; '
          '(C, D) the Q4 minus Q1 deficit difference; (E, F) mean deficit across hospital-linked tracts. '
          'The Q4 minus Q1 difference is formed within each strategy and matched realization before subtraction. '
          'Intervals are 95% bootstrap confidence intervals for paired means; hospital-linked comparisons to Degree-first show means only.',
    'S10': 'Source access during restoration under alternative path assumptions. (A, B) Population- and tract-dependency-weighted '
           'joint probability of station functionality and Core-source connection under the full functional network '
           '(solid) or the fixed precomputed path (dashed). (C, D) Full minus fixed probability in percentage points. '
           'These recovery curves differ from the conditional, pre-repair probabilities in Fig. 2E, F.',
}
PASSAGES=[
    ('Across the four hazard scenarios,',
     'Across the four hazard scenarios, station damage and the resulting initial modeled tract availability differ '
     'before any repair occurs (Fig. 2C, D; Fig. S2). Under 2%-in-50-year ground motions, a functional station can '
     'remain disconnected from a Core source, and alternate functional routes can increase its modeled chance '
     'of reaching one (Fig. 2E, F). These probabilities describe source access in damaged network states before repair, '
     'not a recovery trajectory.'),
    ('Allowing repairs to proceed in parallel',
     'To separate the effects of network damage and service dependencies from repair logistics, the Unconstrained '
     'baseline allows repairs to proceed in parallel with their sampled durations, without crew queues or travel limits. '
     'Under the 2%-in-50-year scenario the regional population-weighted deficit is 31.34 equivalent hours of full service '
     'loss over 480 h (Fig. 3A). Station damage, the functionality threshold, and the loss of paths to Core sources are '
     'accounted for in sequence (Fig. 3B). These terms identify where loss enters the service calculation; they do not '
     'isolate separate causal effects.'),
    ('Mean deficits range from 20.16',
     'Even without repair logistics, mean deficits range from 20.16 to 42.93 h across populated tracts (Fig. 3C, D). '
     'Tracts depend on different substations, whose damage and repair durations differ and whose service also depends on '
     'having a functional path to a Core source. The resulting baseline disparities precede any choice of dispatch rule. '
     'Figure S7 separately reports recovery timing; the median regional time to reach 80% availability is 43.3 h.'),
    ('Figure 4 compares the evaluated rules',
     'The scheduled cases then impose finite crews and travel between repair tasks. Because some repairs must wait, '
     'a priority rule determines which jobs can be started first. Figure 4 compares rules on the same 1,000 realizations '
     'with the same reference crew availability and repair durations, so that differences reflect the rule rather than '
     'a change in resources. The equal-rule mean overall deficit is 35.72 h across four network priorities and 34.05 h '
     'across three community priorities. Impact-first has the lowest mean among the eight scheduled rules shown.'),
    ('At reference resources, all eight comparisons',
     'Compared with Impact-first, each of the four network priorities has a smaller mean source-path contribution '
     'to deficit but a larger mean total service deficit (Fig. 4G). Thus improving source-path availability alone '
     'need not reduce the service deficit across tracts. Figure S10 compares source connection during recovery under '
     'full-network and fixed-path assumptions; it measures joint functionality and connectivity rather than accumulated deficit.'),
    ('The choice of restoration priority matters most',
     'The priority comparison in Fig. 4 holds resources fixed. Figure 5 asks whether its conclusions depend on how '
     'many crews are available and how long repairs occupy them. More crews allow more tasks to proceed at once; longer repairs '
     'keep crews occupied and delay reassignment. In separate sweeps, the difference between the highest and lowest '
     'regional means across seven directed rules falls from 11.71 to 0.065 h as relative crew availability rises from '
     '0.51 to 2.00 (Fig. 5A, C). Including Random increases the low-crew spread to 19.78 h. At fixed crew availability, '
     'the directed-rule spread increases from 1.91 to 3.77 h as the duration multiplier rises from 0.75 to 1.50 (Fig. 5B, D). '
     'A narrower spread of regional averages does not establish smaller tract differences.'),
    ('At the reference resource setting, a regional gain',
     'To see where the regional advantage comes from, Fig. 6 maps Impact-first minus Degree-first at reference '
     'resources. Impact-first reduces the population-weighted regional mean deficit by 2.11 h, but mean tract differences '
     'range from −19.56 to +24.26 h: 1,352 populated tracts have less deficit and 947 have more. The same rule can '
     'therefore improve the regional mean and increase the modeled deficit in particular places. These are differences '
     'in the cumulative 480 h service shortfall, not changes in the time when power returns.'),
]


def text(p):
    return ''.join(p.xpath('.//w:t/text()',namespaces=NS))


def write(p,s,caption=False):
    runs=p.xpath('./w:r/w:t',namespaces=NS)
    assert runs and text(p)==''.join(t.text or '' for t in runs)
    values=[s]
    if caption and len(runs)>1:
        match=CAP.match(s)
        values=[match[0].rstrip(),' '+s[match.end():]]
    for j,t in enumerate(runs):
        t.text=values[j] if j<len(values) else ''
        t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')


def update(src,dst,caps,integrate):
    with ZipFile(src) as old:
        name='word/document.xml'
        root=etree.fromstring(old.read(name))
        ps=root.xpath('./w:body/w:p',namespaces=NS)
        for p in ps:
            if m:=CAP.match(text(p)): write(p,caps[m[1]],caption=True)
        if integrate:
            for prefix,replacement in PASSAGES:
                [p]=[p for p in ps if text(p).startswith(prefix)]
                write(p,replacement)
        assert [m[1] for p in ps if (m:=CAP.match(text(p)))]==list(caps)
        with ZipFile(dst,'w') as new:
            for record in old.infolist():
                new.writestr(record,etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
                             if record.filename==name else old.read(record))


def main():
    cmd=ArgumentParser(description=__doc__)
    cmd.add_argument('--previous',type=Path,required=True)
    p=cmd.parse_args().previous
    caps={m[1]:line for line in (p/'NHR_Figure_Captions.md').read_text(encoding='utf-8').splitlines()
          if (m:=CAP.match(line))}
    for key,s in CAPTIONS.items(): caps[key]=f'Fig. {key}. {s}'
    (HERE/'NHR_Figure_Captions.md').write_text('# NHR figure captions\n\n'+'\n\n'.join(caps.values())+'\n',encoding='utf-8')
    (HERE/'NHR_Manuscript_Passages.md').write_text('# Revised Results and Discussion passages\n\n'+
        '\n\n'.join(s for _,s in PASSAGES)+'\n',encoding='utf-8')
    update(p/'LA_Grid_NHR_Policy_Narrative_Working_Copy.docx',HERE/'LA_Grid_NHR_Separate_Recovery_Working_Copy.docx',caps,True)
    update(p/'NHR_Figure_Captions.docx',HERE/'NHR_Figure_Captions.docx',caps,False)


if __name__=='__main__':
    main()
