# NHR figure sequence

1. Modeling framework.
2. Physical and reduced networks, damage and pre-repair service access. No recovery curves.
3. Parallel repair with no crew or travel restrictions. The old S7 regional threshold histogram and tract timing map become A and D; B gives the mean numerical contribution of each deficit component, C keeps the geographic deficit, and E uses the Unconstrained full-network and fixed-path curves.
4. Restoration priorities at fixed resources. G gives absolute component values for eight scheduled rules, Selected GA, and Unconstrained, without a subtraction reference. H places the scheduled-rule alternative-path gain curves in the main strategy figure; no matched Selected GA path curve is available.
5. Resource sensitivity. A/B retain the overall mean curves, while C–F now give paired Q4 and signed Q4–Q1 responses to changing crews and repair duration. The former C/D simply summarized the same regional outcomes as A/B and have been removed.
6. Tract differences. One map establishes the direction of the Impact-first/Degree-first comparison, and a second map gives the range across five rules, irrespective of direction. The cumulative distribution remains removed.
7. Community types. The same frozen memberships, cluster colors, heatmap, and maps are retained. One comparison label and one range label were clarified.

## Supplement in research order

| Figure | Evidence not supplied by the main figures |
| --- | --- |
| S1 | Tract assignment and the SCE comparison |
| S2 | Initial disruption maps, complementing the region-wide distributions in Fig. 2 |
| S3 | Sensitivity to mapping, station functionality and the source requirement |
| S4 | Capacity-proxy sensitivity |
| S5 | Crew locations and directed travel times |
| S6 | Geography of the repair orders |
| S7 | GA search and its separate evaluation cohort (formerly S8) |

Recovery-time results now appear in Fig. 3, alternative-path recovery in Figs. 3 and 4, and the vulnerability resource results in Fig. 5. They are not repeated as supplementary figures. The detailed hospital-linked resource comparisons remain available in the frozen `PAIRED_RESOURCE_EFFECTS.csv`; Fig. 4E still compares hospital-linked deficit at reference resources. Other archived fixed-path and full-network probabilities remain available in `S8_dynamic_plotted_values.csv`. No simulations or clustering were rerun.

To reproduce the packet, run `build.py` with `--repo` for the checked-out Git repository, `--data` for the December 2 final `Data` directory, `--geometry` for the tract shapefile directory, and `--curves` for the frozen `S8_dynamic_plotted_values.csv`. Run `update_text.py --previous` with the preceding review folder to produce revised captions and the manuscript working copy.
