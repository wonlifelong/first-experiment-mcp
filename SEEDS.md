# Seed measurements

Use experiment.seed for within-unit summaries. Record provenance, mother or pool, tray, test date, batch, storage, moisture basis and measurement protocol. A random tray allocation cannot establish replication of a single maternal source.

| Trait | Definition and denominator |
|---|---|
| Length, width | mm per seed, calibrated longest axis and perpendicular width |
| Seed mass | g per seed after tare, identify fresh or dry basis |
| Hundred-seed mass | hundred_seed_g returns 100 × net g / n seeds. Label estimates from other sample sizes. |
| Moisture | moisture_wet_percent returns 100 × (fresh − dry) / fresh using net g from the same sample. State drying conditions. |
| Final germination | g germinated of N tested by a specified deadline and germination criterion. Proportion g/N, percent 100g/N. Retain N and record exclusions. |
| Mean germination time | Σ day × newly germinated / Σ newly germinated, days among germinants. Undefined at zero germination. |
| Seedling height, root length | cm per seedling at fixed age, define landmarks and whether primary or total root |
| Dry biomass | g per plant or pooled net dry g / contributing plants, constant-mass protocol |
| Physiological trait | specify assay, tissue, time, calibration and normalization, e.g. net CO₂ assimilation in µmol m⁻² s⁻¹ per leaf area |

```python
from experiment.seed import germination

print(germination(20, [1, 2, 4], [2, 3, 7], cumulative=True))
```

This yields 7/20, 35% and 20/7 days. Cumulative counts are differenced once inside a tray. Do not stack them as independent trials. End-point binomial analyses require successes and totals per unit, with review of clustering and overdispersion. Percent summaries alone can lose denominator information. Event-time models require event or censoring times and observation intervals. Ungerminated seeds at the deadline may be right censored. Mean germination time describes only germinants. None of these outcomes automatically enters Gaussian ANOVA.
