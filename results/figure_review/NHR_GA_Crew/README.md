# NHR Fig. 3E: crew availability and the selected GA order

RQ2 asks how repair resources affect the consequences of priority choices. The comparison holds all eight orders fixed, including the GA order selected using the reference roster. Optimizing a new sequence at each crew level would answer a different question.

For each roster, first average each strategy's regional population-weighted deficit over the same 1,000 earthquake cases (2% in 50 years, 480 h). The range is the largest of the eight means less the smallest, before rounding. It is not the average of 1,000 ranges. Random and Unconstrained are not in the eight.

| Crew availability | Lowest of seven rules (h) | Selected GA (h) | Range of eight means (h) |
| --- | --- | ---: | ---: |
| 0.5x | Impact-first 44.85 | 50.42 | 11.71 |
| 1.0x | Impact-first 33.59 | 33.03 | 3.10 |
| 1.5x | Vulnerability-first 31.68 | 31.70 | 0.16 |
| 2.0x | Vulnerability-first 31.68 | 31.72 | 0.07 |

At 0.5x the selected sequence had a larger deficit than Impact-first in 992 of 1,000 matched cases (mean difference +5.57 h). At 1.0x it had a smaller deficit in 884 cases (mean difference -0.57 h). The selected sequence is not a resource-independent optimum. The small regional ranges at higher availability do not establish tract-level equivalence.

The reference case reuses the archived GA outcomes. Three other rosters were evaluated with the existing scheduling and service model and the same frozen damage, durations, depot scaling and travel data. No new damage draws or GA optimization. The independent 2,000-case evaluation is not pooled. Labels use nominal factors; crew_means.csv includes the implemented ratios. The lowest rule is identified separately by scenario using unrounded means. At 1.5x the two lowest rule means differ by less than 0.001 h.

- evaluate.py uses the local archived LA project and the original evaluation environment. It checks all four rosters, seven rule cohorts, 24 Impact-first event and service replays and six reference GA replays. The three case-level result files are retained locally.
- verification.json identifies the candidate, sample bank, crew rosters, replay errors and result digests. crew_means.csv contains the eight means, both range definitions and paired counts.
- fig3.py takes the prior five-page main PDF as its argument (commit bffaf6897be42bb088c6c43a286ff8e957583ddf, results/figure_review/NHR_Main_Clarity/NHR_Main_Figures.pdf). It needs the local Arial fonts, crew_means.csv and verification.json. Only panel 3E changes.
