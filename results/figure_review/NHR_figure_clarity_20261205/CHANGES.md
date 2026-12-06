# Targeted figure corrections

- **Figure 2:** Removed the extra heading and subtitles around E/F, which now follow A–D. Their conditional, pre-repair meaning is defined in the caption.
- **Figure 3:** Retained regional threshold timing, restored a stacked graphical breakdown with the numerical values, and kept the cumulative-deficit map. Removed the tract timing map and the stand-alone connection curve.
- **Figure 4:** Removed the duplicate deficit breakdown and the sample count from the panel heading. G shows the full-network and fixed-path probabilities used to derive H. Both use the same eight scheduled rules and checkpoint times; the selected GA has no comparable source diagnostic.
- **Figure 5:** Retained A/B for regional deficit and the paired Q4 and Q4–Q1 results. Added hospital-linked outcomes alongside those, with Degree-first means shown without unverified intervals.
- **Figure 6:** Restored the signed Impact-first/Degree-first map, colorbar, boundaries, and extents from `230ba900`. Added the letter A and a separate quartile comparison beneath it. B counts tracts whose matched mean deficit is lower under Impact-first; the denominator is all populated tracts in that SoVI quartile. No distribution curve or replacement map.
- **Supplementary Figure S3:** Recovered the intact left-hand strategy labels from `6f694084` and edited the horizontal label separately. All sensitivity data are as previously released. S1–S7 stay in research order.

`revise.py` uses the pinned Git artwork as its visual inputs, the December 2 final frozen `Data` directory, and the archived `S8_dynamic_plotted_values.csv`. `update_text.py --previous` takes the previous review folder to update the editable manuscript and detached captions. No simulations, model inputs, or classifications were changed.
