# Rothamsted potato fertilizer trial, 1926

Eden, T. and Fisher, R. A. (1929). Studies in crop variation: VI. Experiments on the response of the potato to potash and nitrogen. *Journal of Agricultural Science*, 19, 201–213. [DOI](https://doi.org/10.1017/S0021859600011254), [open original scan](https://digital.library.adelaide.edu.au/items/841529b0-e1c0-4c29-8f59-09610bd77f92).

## Design and scope

Figure 3 (p. 207) reports every plot's treatment and yield in pounds. The experiment allocated all 16 combinations of four ammonium-sulphate and four potassium-sulphate rates within each of four blocks. The authors explicitly describe random allocation in 1926 on p. 207, contrasting it with their nonrandom 1925 layout on p. 206. The unit is the harvested field plot, not a plant or a treatment mean. The design has 64 plots, four observations per treatment. Inference is conditional on those four blocks. The random-number generation algorithm and seed are unavailable.

We reproduce one complete trial, the 1926 quantitative experiment, and its omnibus treatment ANOVA (Table VII). The 16 combinations form one categorical treatment factor. This is equivalent for the omnibus treatment test to a saturated two-factor factorial model with the interaction; it does not separately test the nitrogen and potassium main effects or interaction. No data rows within 1926b are removed. We do not use the 1925 or 1927 trials in this analysis.

## Data and provenance

`eden.potato.txt` is the byte-for-byte file from agridat 1.27, SHA-256 `fbcb84a79e8324a0290f6f2163f14719181badb15213b6137130116be4343db4`. The [package's documentation](https://kwstat.github.io/agridat/reference/eden.potato.html) links the data to the original article. The source archive SHA-256 is `572e6dc3da36c08d70c10eed6e117b5b5fc42eaa2e3810e7bcdc591d3ebc6017`. The package MIT notice is in LICENSE. All 64 treatment codes and yield observations in 1926b were visually compared with Figure 3. The plot identifier is formed from the source row and column; the original publication has an 8×8 layout. No field notebooks are available.

## Run and compare

```sh
uv run --locked python examples/potato/reproduce.py
uv run --locked python -m pytest -v examples/potato/test_potato.py
```

The generated report records results, diagnostics, figures and provenance; `independent.json` contains balanced-block calculations independent of statsmodels and emmeans. Unit means, pointwise t intervals, 120 all-pair Tukey simultaneous intervals and adjusted p-values are checked against those arithmetic references in the regression test.

| Source | DF | Published SS | Recomputed SS | Recomputed MS |
|---|---:|---:|---:|---:|
| Treatment | 15 | 261497 | 261497.3125 | 17433.1542 |
| Position (block) | 3 | 11303 | 11302.96875 | 3767.65625 |
| Parallels (residual) | 45 | 97361 | 97361.15625 | 2163.58125 |
| Total | 63 | 370161 | 370161.4375 | |

Table VII reports integer SS and MS without F or p. The differences are rounding, with the underlying treatment, block and residual df matching exactly. The F ratio computed from the printed mean squares is 17433/2164 = 8.0559; the unrounded data give F(15,45) = 8.0575454084, p = 2.2426185542e-8, partial eta squared = 0.7286920479. The effect size, p-value and Tukey inference are additional calculations rather than values reported in Table VII. For Q vs A, the mean difference is 203 lb/plot, Tukey-adjusted p = 0.00001870948, simultaneous 95% CI [83.7608, 322.2392]. Pointwise 95% mean intervals have half-width 46.8423 lb/plot; the family-wise contrast interval half-width is 119.2392 lb/plot.

The authors discuss high residual variability and local soil heterogeneity on p. 208; a fixed block model alone cannot account for all spatial dependence. Review residual and Q-Q plots, and do not generalize this site-year to other fields. Tests establish computation under the stated Gaussian additive model, not universal validity of those assumptions.
