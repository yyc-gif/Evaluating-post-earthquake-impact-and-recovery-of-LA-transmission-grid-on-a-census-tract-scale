# Main and supplementary figure scope

Fig. 2 ends before repair. The four scenario panels are unchanged; the static source-access maps move from S1 to Fig. 2E, F. Fig. 3 uses parallel repair without crew or travel limits to show how damaged stations, functionality thresholds, source paths, tract dependencies and sampled repair durations can produce uneven baseline burden. No dispatch priorities are evaluated in Fig. 3.

Fig. 4 holds resources fixed and compares dispatch priorities. G uses the same Impact-first reference as C–F and replaces the four-column matrix with paired points and empirical realization ranges on one scale. The Hospital-first contrasts remain in the frozen comparison table. Fig. 5 then tests whether priority differences depend on crew availability or repair duration; its headings state what is held fixed. Fig. 6 contains only the signed tract map. The removed cumulative curve summarized the same map values; the manuscript reports the regional contrast, tract counts and limits without repeating the map in a chart. Fig. 7 is unchanged.

| Supplement | Retained independent evidence |
| --- | --- |
| S1 | Utility-compatible assignment and external SCE comparison. Static source-access panels now appear only in Fig. 2. |
| S2 | Geographic initial service availability; repeated station damage summary removed because Fig. 2C covers it. |
| S3 | Paired sensitivity to mapping, the source requirement and functionality thresholds. |
| S4 | Comparison to a capacity proxy, not shown in the main figures. |
| S5 | Actual modeled crew-origin and travel-time inputs, not repeated restoration outcomes. |
| S6 | Geography and first-five station ranks under three dispatch orders. |
| S7 | Tract and realization-level time-to-80% distributions, not the 480 h baseline deficit in Fig. 3. |
| S8 | GA search and a separate, 2,000-realization evaluation; Fig. 4 uses the 1,000-realization matched comparison. |
| S9 | Group-specific paired resource outcomes and bootstrap intervals. Overall resource curves are shown in Fig. 5, so the supplementary overall row was removed. |
| S10 | Dynamic full-network versus fixed-path connection. The separate static conditional probabilities are shown in Fig. 2, and the integrated deficit comparisons in Fig. 4. The prior eight-strategy extreme-gap graphic remains in the previous review branch, not alongside the main tract maps. |

The handoff contains one compact PDF. `revise_figures.py` uses `--repo` for the Git checkout and `--frozen` for the verified December 2 data directory containing `MATCHED_NETWORK_CONTRASTS.csv`. `revise_text.py --previous <previous review folder>` updates the detached captions and manuscript copies. No simulated result or clustering changed.
