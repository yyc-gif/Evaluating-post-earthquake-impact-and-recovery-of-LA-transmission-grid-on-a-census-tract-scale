# NHR | From crew availability to community recovery

[Five main figures](../NHR_Main_Clarity/NHR_Main_Figures.pdf). Only Fig. 5D
changed from the edition with [crew-specific GA searches](../NHR_GA_by_Crew/README.md).

**3E and 4A/B motivate 4C together.** Figure 3E varies crew availability and
compares regional deficits. Figure 4A/B holds the roster at 1.0x and compares
the same eight strategies within each tract. The range of population-weighted
regional means is 3.10 h; the largest within-tract range is 24.56 h. For each
strategy the mean over the 1,000 matched cases is taken before computing a
range. Neither statistic estimates the effect of adding crews to a tract.

**4C separates the components of the deficit, not of its range.** The
Unconstrained deficit is common to all strategies in a given tract. The
additional deficit is the mean increase relative to that baseline for the five
priorities used in the existing community profiles: Impact, Hospital, Degree,
Betweenness and Vulnerability. Together they sum to the five-strategy mean
total deficit. The 4C cells report median eight-strategy ranges. Among tracts
in the top quarter for just one component, the medians are 7.12 h for
Unconstrained alone and 12.92 h for additional alone. This is a descriptive
association, not an estimate of achievable savings.

**4D asks which high-burden tracts are in Q4.** Each row uses its own set as
denominator, not all 579 Q4 tracts. Among 2,299 populated tracts, 111 of 575
in the top quarter for each component are in Q4 (different sets); 94 of 575
in the top quarter for total deficit are in Q4. Among the 331 in the top
quarter for BOTH total and additional deficit, 47 are in Q4. This differs
from the intersection of Unconstrained and additional in 4C. The map shows
the total-deficit row. Membership is not a measured benefit of Vulnerability-first.

**5D asks how often Q4 tracts of each type have high deficits.** Rank the
2,299 populated tracts separately for each deficit, using the same regional
upper quartiles as 4C/D. Only then restrict to Q4. The denominator is all Q4
tracts of that type. No reranking within types or population weighting.
The three rows overlap and must not be added.

| Regional top 25% by deficit | C1 in Q4 | C2 in Q4 | C3 in Q4 |
|---|---:|---:|---:|
| Unconstrained | 17/429 | 0/50 | 94/100 |
| Additional | 17/429 | 47/50 | 47/100 |
| Total | 0/429 | 1/50 | 93/100 |

Across each row, the numerators reproduce the corresponding 4D count
(111, 111 and 94). Within Q4, C2 and C3 have similar median eight-strategy
ranges (10.87 and 11.82 h; C1: 2.61 h). But 94% of C2 tracts are in the
top quarter for additional deficit and none for Unconstrained deficit.
For C3, those shares are 47% and 94%, respectively. The bottom row is in
hours and is not part of the percentage scale or a clustering input.

Social vulnerability and both deficit components entered the original fit.
These profiles describe joint patterns, not causal effects or independent validation.
The 94 tracts outlined in 5C correspond to the 4D map, not the 47 in its final row.

## Reproduction

Run `fig5d.py <previous-main-pdf>` in the LA project with the local frozen
archives, Arial and the main-figure Python environment. Use the main PDF at
commit `2a6dd97545158ff9c59dc235853ffda1d80c21bd`. The shared code in `build.py` joins
the frozen policy means, Fig06 tract means and Fig05D membership by tract ID,
checks the reference row against the crew study, and preserves the 5C raster
samples. No refit or new simulations. At 174 mm, MuPDF and Poppler were used
to inspect the result. Pixel comparisons with the input at 144 dpi check
pages 1-4 in full and limit the changes on page 5 to panel D.
