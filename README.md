# first-experiment-mcp

A local stdio server for teaching experimental design with forestry data. MIT licensed, Python 3.11+. The [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x) is locked to 1.30.0 for its FastMCP interface. The engine works without a client.

## Quick start

Install uv and R 4.6.0 with Cairo graphics. From the repository root install the pinned direct R dependencies and check their versions:

On macOS, install XQuartz before running the R dependency check so CRAN R can load its Cairo PDF libraries. The check creates and verifies a temporary PDF.

```sh
Rscript --vanilla scripts/r_dependencies.R --install
```

From this repository run

```sh
uv sync --locked
uv run python demo.py
uv run pytest -q
uv run ruff check .
```

Set RSCRIPT to the absolute executable if Rscript is outside PATH. R_LIBS_USER may point to a compatible package library. The demo creates a fresh synthetic workspace and prints its path. Tests require local asyncio support, including loopback on Windows. R direct dependency versions are pinned in `r-packages.txt` and enforced in CI. Transitive dependencies resolve for each platform and their actual versions are recorded in session.txt; a complete portable transitive lockfile is not yet provided.

Configure your MCP client with absolute paths. Windows accepts forward slashes in JSON.

```json
{"mcpServers":{"first-experiment":{"command":"C:/project/.venv/Scripts/first-experiment-mcp.exe","env":{"EXPERIMENT_ROOT":"C:/project/examples","RSCRIPT":"C:/R/bin/Rscript.exe"}}}}
```

On Unix use /absolute/project/.venv/bin/first-experiment-mcp. Restart the client. Ask it to inspect A.csv, then supply the object in [A.json](examples/A.json) as design to recommend_statistical_model and generate_reproducible_report. Missing metadata produces questions. No session stores design choices. Pass them again on each call.

## Public wheat trial

[Run the Clewer wheat case · 小麦案例](examples/wheat/README.md) with the 12 original plots from agridat 1.27. Run `uv run --locked python examples/wheat/run_case.py` from the repository root for an RCBD report and independent checks.

[Run the Eden–Fisher potato case · 马铃薯真实研究](examples/potato/README.md) to reproduce Table VII of the 1929 article using all 64 plots of its randomized 1926 experiment. Run `uv run --locked python examples/potato/reproduce.py` for a reproducible report and independently calculated ANOVA, effect size, mean intervals and 120 Tukey comparisons.

## What changes the answer?

All four fictional tables contain four provenances × three numbered groups × twenty seeds. Seed 715 fixes the generator. Never use these fixtures as evidence for a real population.

| File | Protocol | Decision |
|---|---|---|
| A | One independently sourced lot per tray, all four provenances randomized within each bench | Fit 12 tray means with fixed bench effects. Treatment df 3, error df 6. |
| B | One pooled lot per provenance split into three groups | Four lots total. Describe the sampled lots only. No replicated provenance test. |
| C | Three independent mothers per provenance | Review tree sampling and a tree intercept nested in provenance. Multilevel inference is blocked. |
| D | Each provenance assigned its own measurement batch | No contrast separates batch from provenance. Cross provenances within batches in a future study. |

## Tool guide

There are 19 entry points. Seven share a design audit and several request the same analysis bundle. The seed arithmetic helpers and the wheat permutation check are local Python code, outside the MCP tool list. The descriptive tool also requires an eligible design, so rejected bulk or observational data need separate descriptive review.

- inspect_dataset returns schema counts. validate_sample_ids takes a column. preview_dataset requires explicit confirm=true and sends five raw rows.
- define_experimental_design, identify_experimental_units, validate_replication, detect_pseudoreplication, detect_confounding, check_randomization_metadata and recommend_statistical_model share a full audit so each decision uses the same evidence.
- run_descriptive_statistics creates an eligible design's unit summaries and raw figures without a test. run_anova and calculate_effect_sizes require fixed effects. run_mixed_model requires a random block.
- check_model_assumptions, run_posthoc_tests, generate_statistical_plots, export_analysis_script and generate_reproducible_report each run the complete eligible model bundle. One call suffices. Look in runs/<id>/report.md.

## Protocol contract

Use a direct UTF-8 CSV or single-sheet XLSX filename, unique headers, literal values and globally unique sample IDs. Maximum 25 MB. Use text cells to retain leading zeros. Blank mapped fields, formulas in XLSX and nonfinite responses block analysis. The reader trims surrounding whitespace. Numeric input accepts decimal and scientific notation. Binary64 rounding applies. Nonzero text underflowing to zero is rejected. Worksheet dimensions are recomputed from stored cells. Excel may already have rounded numeric IDs before import. Declare experimental_unit as the ID column of the independently allocated unit and sampling_unit as a description. Declare block and batch as column names or "-" if absent.

For a CRD use kind CRD, allocation random_units, fixed containing just the treatment, random empty and block "-". Unequal numbers of independent units are allowed, minimum two per treatment. For RCBD specify random_within_blocks and a complete treatment set on every block. Move the block column from fixed to random only if blocks represent a sampled population. Only one unit per cell is supported. Record the actual randomization procedure. Common explicit denials of randomization trigger review. Free-text checks are heuristic. A protocol declaration cannot prove allocation, independence or absence of omitted batches.

Use subsampling none for unique units, biological or technical for equal numbers of measurements averaged within units. A technical measurement never adds replication. Nested, factorial, split_plot, paired, repeated, hierarchical and observational designs stop at review. Mark repeated and paired explicitly. The continuous Gaussian workflow excludes counts, percentages, proportions, binary, ordinal, cumulative and time outcomes. See [seed measurements](SEEDS.md).

## Reading a run

Unit SD describes dispersion. SE is SD divided by the square root of unit count, unadjusted for blocks. CV is 100 SD/mean only for declared nonnegative ratio data with positive mean. T codes map to treatment labels in trt.json. The fixed F test compares equal means after accounting for any fixed blocks. Python uses Type II sums of squares. Its treatment F statistic and p-value are checked against R lm with treatment entered last. The wheat regression test checks sums of squares separately. Partial eta squared expresses conditional variation relative to treatment plus error SS. An omnibus p-value cannot identify a particular pair or measure practical importance.

Check residual spread, QQ shape and unusual points before interpreting tests. A Shapiro statistic alone never determines the method. Independence follows from sampling and allocation. Block profiles show potential nonadditivity, which cannot be isolated from error with one observation per cell. Random block fits use lme4 REML, reject singularity and convergence failures, and use asymptotic inference. With very few blocks treat these intervals and tests as exploratory. emmeans provides pointwise 95% mean intervals and Tukey family adjustments across pairwise differences within one outcome. Plan across-outcome correction separately.

Plot text has partial Chinese localization. Font availability and rendered glyphs depend on the host. Figures use ggplot2, SVG, Cairo PDF and 400 dpi PNG. Raw seed points and optional mean diamonds accompany boxes and violins. Use language zh or en and font set to an installed family with suitable glyphs. Supply 2–12 continuous features for exploratory Pearson and standardized PCA figures on unit means. No automatic stars or letter labels. Use a prespecified family when annotating comparisons.

## Local handling

Use a dedicated private directory. The server executes a fixed R script without a shell. It sends no network requests. Your AI client can process tool arguments and results, including headers, coded treatment counts and summaries. Small groups may disclose sensitive information. Keep sensitive analyses entirely offline via experiment.engine. Never share the runs directory without review. It contains row-level values, figures, protocol details, session logs and code copies. Use trusted files and trusted project code.

From the repository run uv run python /absolute/workspace/runs/ID/replay.py. Replay checks the original SHA-256 and creates a separate run. Input must remain in place. Each successful analysis records parameters, validation, software versions, model, seed, results and warnings. Reviews and rejected requests do not generate full reports. If R times out, fails to launch, rejects a fit or returns inconsistent estimates, the run retains failure.json. Do not interpret partial figures in failed runs. Treatment means and contrast completeness are checked, but the software cannot establish independence or validate a protocol from the data alone.


## Continuous integration

The workflow in .github/workflows/ci.yml runs on pushes, pull requests and manual dispatch. It targets Ubuntu 24.04 with Python 3.11 and 3.14, Windows with Python 3.11, and macOS with Python 3.14. Each job checks the Python lockfile and exact direct R versions, Ruff, wheel contents, synthetic benchmarks, real MCP stdio transport and both public data regressions. It does not upload analysis artifacts. See [AUDIT.md](AUDIT.md) for verification scope and limitations. CI outcomes must be read from the individual runner results.
