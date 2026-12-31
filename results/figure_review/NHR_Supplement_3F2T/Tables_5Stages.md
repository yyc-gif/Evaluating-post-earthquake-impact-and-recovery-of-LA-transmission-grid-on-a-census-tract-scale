## Table S1. Regional service deficit under alternative model assumptions

### Paired differences in population-weighted deficit (h)

| Setting vs. reference | Priority rule | Mean | 5th percentile | 95th percentile |
|---|---|---:|---:|---:|
| Mapping cutoff: 0% vs. 3% | Degree-first | +0.093 | −0.366 | +0.578 |
|  | Impact-first | +0.705 | +0.227 | +1.203 |
|  | Hospital-first | +0.543 | +0.066 | +1.062 |
|  | Vulnerability-first | +0.496 | +0.014 | +1.019 |
| Mapping cutoff: 1% vs. 3% | Degree-first | +0.038 | −0.220 | +0.298 |
|  | Impact-first | +0.237 | −0.014 | +0.503 |
|  | Hospital-first | +0.153 | −0.104 | +0.416 |
|  | Vulnerability-first | +0.144 | −0.122 | +0.413 |
| Source connection: off vs. on | Degree-first | −2.418 | −4.514 | −0.933 |
|  | Impact-first | −4.168 | −6.702 | −2.247 |
|  | Hospital-first | −4.065 | −6.673 | −2.183 |
|  | Vulnerability-first | −3.917 | −6.240 | −2.093 |
| Functionality: 0.05 vs. 0.50 | Degree-first | −0.032 | −0.093 | 0.000 |
|  | Impact-first | −0.039 | −0.160 | 0.000 |
|  | Hospital-first | −0.027 | −0.106 | 0.000 |
|  | Vulnerability-first | −0.024 | −0.061 | 0.000 |
| Functionality: 0.75 vs. 0.50 | Degree-first | +0.012 | 0.000 | +0.045 |
|  | Impact-first | +0.006 | 0.000 | +0.018 |
|  | Hospital-first | +0.004 | 0.000 | +0.019 |
|  | Vulnerability-first | +0.006 | 0.000 | +0.012 |

Each difference compares the alternative setting with the reference, with other assumptions held fixed. Positive values indicate greater deficit under the alternative. The connection test removes the requirement for a path to an active source. The functionality tests retain this requirement and vary the station threshold. Percentiles describe paired differences across 1,000 simulations, not confidence intervals for the means.

## Table S2. Genetic algorithm (GA) search and evaluation

### A  Best mean regional deficit across 20 runs (64 planning simulations)

| Orders evaluated per run | Minimum (h) | Median (h) | Maximum (h) |
|---|---:|---:|---:|
| 100 | 35.239 | 36.440 | 36.866 |
| 1,000 | 34.733 | 35.385 | 35.669 |
| 10,000 | 33.133 | 33.253 | 33.627 |
| 50,000 | 32.997 | 33.000 | 33.007 |
| 100,000 | 32.996 | 32.999 | 33.004 |

### B  Regional deficit difference (h): selected GA relative to Impact-first

| Evaluation set | Simulations | Mean | 5th percentile | 95th percentile | Lower deficit with GA |
|---|---:|---:|---:|---:|---:|
| Matched (Fig. 3D) | 1,000 | −0.566 | −1.793 | +0.182 | 884 (88.40%) |
| Independent | 2,000 | −0.533 | −1.638 | +0.189 | 1,741 (87.05%) |

Each run started with 100 random orders and stopped after 100,000 distinct orders. Tournament size: 3; ordered crossover: 0.80; swap mutation: 0.10; one elite retained per generation. The order with the lowest population-weighted mean planning deficit was selected. A global optimum is not guaranteed. Negative differences favor GA. Percentiles describe paired differences across simulations.
