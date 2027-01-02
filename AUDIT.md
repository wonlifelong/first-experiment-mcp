# Scientific software review

Baseline [96e393e](https://github.com/wonlifelong/first-experiment-mcp/tree/96e393eee0f3f3571300026e0e518457c6a9c083), [baseline CI](https://github.com/wonlifelong/first-experiment-mcp/actions/runs/53159803438). This review covers the repository and controlled inputs. It does not establish field provenance or certify arbitrary data.

## Reproducing the findings

In a disposable checkout of the baseline, copy only test_integrity.py from this change into the root. Use the documented R packages and run `uv sync --locked` and `uv run python -m pytest -q test_integrity.py`. Before repairs, 10 of 11 initial checks failed on Windows. The representable small-decimal control passed. The final nine-block test adds result-corruption checks after the original failing backend call. Use `uv run python -m pytest -q` on the revised tree for the full suite.

| Severity | Observation at baseline | Treatment and regression evidence |
|---|---|---|
| High | An XLSX with stored rows beyond the declared worksheet range silently lost its last record. A formula there escaped rejection. | Ignore cached dimensions and close workbooks on failure. Two tests use the same shortened range with literal and formula cells. |
| High | The fixture writer replaced existing named files. | Preflight every target and use exclusive writes. CLI uses a fresh directory. A collision on D.csv must leave the whole set untouched. |
| High | A simulated successful process returning only the correct F statistic passed as a complete result. | Verify F and p, residual scale, treatment means, SEs, intervals for means and exactly one valid comparison per unordered pair. Reject mismatched or partial output. |
| Medium | Nonzero decimal input below binary64 range became zero. | Use one parser for response, raw figures and PCA inputs. Reject underflow and retain a representable control. No guarantee of arbitrary precision. |
| Medium | Two treatments and nine complete blocks failed in ggplot2 because the block profile used an eight-color treatment palette. | Select scale by the plotted factor. A real R run checks the profile and F(1,8) = 48. Set a common jitter seed across devices. |
| Medium | R timeouts, launch errors and disagreements surfaced as a generic input error. | Controlled failures carry a run ID, local failure.json and a bounded message. Faults are injected in tests. R model tests remain real. |

## Interpretation and limits

- The 19 names include three inspection tools, seven views of one protocol audit and nine analysis requests reusing the same pipeline. Several calls recompute everything. There is no automatic recovery of allocation history or model discovery. The README now distinguishes these surfaces.
- Fixed inference uses statsmodels and R lm. The tests check unbalanced one-way CRD with SciPy, balanced complete blocks by hand and a public wheat table. For an interior balanced random-intercept REML fit the residual mean square estimates residual variance and (block MS minus error MS) divided by treatment count estimates block variance. The revised mixed test also checks each contrast SE against sqrt(2 MSE / blocks). A single balanced fixture cannot establish small-sample calibration. The asymptotic approximation remains exploratory with few blocks.
- The public table matches data/clewer.wheat.txt in the downloaded agridat 1.27 source archive byte for byte. The archive digest, attribution, source discrepancy and exact permutation assumptions are documented in [the case](examples/wheat/README.md). Published tables and manual arithmetic check computation. No independent field logs were available. The exact calculation belongs to the case script only.
- Original work primarily consists of explicit unit and design gates, local orchestration, replay, and cross-checks. Estimators, contrasts, rendering and transport come from the libraries named in the README and pyproject. The project MIT license and the agridat notice are separate. The dependencies retain their own licenses. This review did not audit the full transitive license tree.
- Ubuntu CI exercises Python 3.11 and 3.14 with distribution R packages. The wheel check in CI verifies file inclusion only. R packages, OS graphics and fonts are not locked. macOS, intermediate Python versions, arbitrary client UIs, Chinese glyph coverage, large datasets and hostile input handling remain outside this validation. CI does not test every alias via stdio.
- The generic transport fallback still suppresses unexpected errors for privacy. Protocol text checks are heuristic. Non-Gaussian, repeated, paired and multilevel inference remain blocked. Output figures require human inspection. No claim of general-purpose statistical validation follows from passing these fixtures.

**Assessment.** A useful narrowly scoped teaching and reproducibility tool. Independent protocol review, diagnostics and further model-specific validation remain necessary before substantive research use.
