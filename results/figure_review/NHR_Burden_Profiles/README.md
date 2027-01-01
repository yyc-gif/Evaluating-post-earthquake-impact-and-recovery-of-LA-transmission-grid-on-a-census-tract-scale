# NHR | From crew availability to community recovery

[Five main figures](../NHR_Main_Clarity/NHR_Main_Figures.pdf). Figures 1-3 are unchanged.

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

**5D compares recovery within Q4, not all tracts as in 5B.**
The stacked bars show equal-tract means, with unrounded values used throughout.
The right column is the median of tract-level ranges, not a clustering input.

| Q4 subset | Tracts | Unconstrained (h) | Additional (h) | Total (h) | Median range (h) |
|---|---:|---:|---:|---:|---:|
| C1 | 429 | 29.90 | 2.07 | 31.96 | 2.61 |
| C2 | 50 | 25.38 | 7.21 | 32.59 | 10.87 |
| C3 | 100 | 38.09 | 4.89 | 42.98 | 11.82 |

Social vulnerability and both deficit components entered the original fit.
These profiles describe joint patterns, not causal effects or independent validation.
The 94 tracts outlined in 5C correspond to the 4D map, not the 47 in its final row.

## Reproduction

Run `build.py <previous-main-pdf>` from the LA project with the local frozen
archives, Arial and the main-figure Python environment. The input is the main
PDF at commit `9cbeed51207bd783c8dcbaee1e19fb8437719942`. The generator joins
the frozen policy means, Fig06 tract means and Fig05D membership by tract ID,
checks the reference row against the crew study, and preserves the 5C raster
samples. No refit or new simulations. The 174 mm output was inspected with
Poppler; MuPDF was used for geometry, text, font and unchanged-region checks.
