# NHR Fig. 3E | Separate GA searches by crew availability

[Main figures](../NHR_Main_Clarity/NHR_Main_Figures.pdf) | [Regional means and matched differences](crew_comparison.csv) | [Search scores](seed_scores.csv) | [Selected orders](selected.json)

The [fixed-order analysis](../NHR_GA_Crew/README.md) tests how a sequence
selected at 1.0x transfers to another crew roster. This analysis instead
selects one sequence for each roster before scoring it on the evaluation
cases. It does not choose a new order after seeing each earthquake.

At 0.5x, the newly selected order reduces mean regional deficit from 50.42
to 42.71 h. It has lower deficit than the transferred order in all 1,000
cases and lower deficit than Impact-first in 967. Mean time to complete all
repairs changes much less (117.16 to 117.00 h). Deficit is integrated loss
of modeled availability, not time until the last task finishes.

| Crew availability | GA order from 1.0x (h) | GA order for this roster (h) | Lowest of seven rules (h) | New eight-strategy range (h) |
|---|---:|---:|---:|---:|
| 0.5x | 50.42 | 42.71 | 44.85 | 13.85 |
| 1.0x | 33.03 | 33.03 | 33.59 | 3.10 |
| 1.5x | 31.70 | 31.56 | 31.68 | 0.28 |
| 2.0x | 31.72 | 31.59 | 31.68 | 0.15 |

The lowest-mean rule is Impact-first in the first two rows and
Vulnerability-first in the last two. The 0.03 h difference between the
last two GA means compares different sequences, not the effect of adding
crews to an unchanged plan.

## What is compared

- Each 3E row compares the seven unchanged priority rules and the GA sequence
  selected for that row. The range is the maximum less minimum of the eight
  unrounded regional means. Neither the old GA sequence nor Random is a ninth
  strategy. The two rule columns exclude GA.
- The previous 1.0x result is reused unchanged. This keeps Figs. 3D and 4
  aligned with the same reference row. The independent 2,000-case study is
  not part of this comparison.
- In the CSV, ga_vs_fixed_h compares the new GA order with the one transferred
  from 1.0x. ga_vs_best_rule_h compares it with the lowest-mean rule in the row,
  not a different rule in each realization. Negative means less deficit with
  the new order. Counts and empirical 5th/95th percentiles refer to the latter
  comparison. They are not confidence intervals.

## Search and evaluation

The [design](design.json) fixes the same 20 seeds, random initialization,
100 members, ordered crossover (0.8), swap mutation (0.1), tournament size 3,
one elite and 100,000 distinct orders per run. Each new roster has 20 independent
searches with fresh caches. Seeds are matched across rosters. Rank candidates
by their mean population-weighted deficit over the same 64 planning states;
within 1e-9 h of the minimum use the lowest seed. No reference order or
heuristic is injected. The results are best observed, not a proof of global
optimality. The original, longer planning horizon is not the reporting horizon.

Selection for each roster uses only the completed planning block. Its winner
is replayed through the original scheduling and source gate for all 64 cases.
The [validation record](validation.json) identifies the original 1,000 matched
2%-in-50-year earthquake cases and 480 h window. These cases are separate
from planning but have been used for previous comparisons; they are not a
newly sampled test set. No new damage or repair durations are drawn.

## Reproduce locally

Use the frozen LA project and the original evaluation environment. Run
`search.py`, then `validate.py`, then `fig3e.py`. Use the prior main PDF from
commit `6c6352aa549832935b3feeeaa2c28731384ad376` as the figure input.
The original random-only GA implementation and inputs remain under
`_gaf12`. The 60 per-run receipts and three 1,000-row outcome files are
retained locally. The small score ledger, selected sequences, checks and
comparison table accompany the updated main PDF in Git.
