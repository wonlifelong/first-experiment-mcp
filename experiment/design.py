import re
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field


class Design(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    kind: (
        Literal[
            "CRD",
            "RCBD",
            "factorial",
            "nested",
            "split_plot",
            "repeated",
            "paired",
            "observational",
            "hierarchical",
        ]
        | None
    ) = None
    treatment: str | None = None
    response: str | None = None
    response_type: (
        Literal[
            "continuous",
            "count",
            "proportion",
            "percentage",
            "binary",
            "cumulative",
            "time",
            "ordinal",
        ]
        | None
    ) = None
    sample_id: str | None = None
    experimental_unit: str | None = None
    sampling_unit: str | None = None
    allocation: (
        Literal["random_units", "random_within_blocks", "bulk_split", "observational"]
        | None
    ) = None
    randomization: str | None = None
    independent: bool | None = None
    block: str | None = None
    batch: str | None = None
    subsampling: Literal["none", "biological", "technical", "nested"] | None = None
    repeated: bool | None = None
    paired: bool | None = None
    fixed: list[str] | None = None
    random: list[str] | None = None
    ratio_scale: bool = False
    font: str = Field(default="sans", pattern=r"^[\w .-]{1,60}$")
    language: Literal["en", "zh"] = "en"
    diamond: bool = True
    features: list[str] = Field(default_factory=list, max_length=12)


def numeric(values):
    """Parse decimal literals as binary64. Flag nonzero literals rounded to zero."""

    def parse(value):
        literal = str(value)
        if not re.fullmatch(
            r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", literal
        ):
            return np.nan
        number = float(literal)
        if number == 0 and re.search("[1-9]", literal.lower().split("e")[0]):
            return np.nan
        return number

    return values.map(parse).astype(float)


def audit(df, d):
    q = {
        k: f"Specify {k} from the protocol."
        for k in Design.model_fields
        if getattr(d, k) is None or getattr(d, k) == ""
    }
    q.update(
        {
            k: f"Which column records {k}? Enter '-' only if absent."
            for k in ["block", "batch"]
            if k in q
        }
    )
    issues = []
    counts = {"rows": len(df)}
    result = {
        "questions": q,
        "issues": issues,
        "counts": counts,
        "eligible": False,
        "recommendation": "Clarify protocol before inference",
    }
    if q:
        return result, None
    t, y, i, u, b, h = (
        d.treatment,
        d.response,
        d.sample_id,
        d.experimental_unit,
        d.block,
        d.batch,
    )
    cols = [t, y, i] + ([] if i == u else [u]) + [k for k in (b, h) if k != "-"]
    if (
        len(set(cols)) != len(cols)
        or set(cols + d.features) - set(df.columns)
        or not len(df)
    ):
        issues.append(
            "Check column mapping: distinct roles required except sample and unit IDs."
        )
        return result, None
    if df[cols].isna().any().any() or df[i].duplicated().any():
        issues.append(
            "Missing mapped values or duplicate sample IDs. Resolve at source."
        )
        return result, None
    f = df.copy()
    f[y] = numeric(f[y])
    if f[y].isna().any() or not np.isfinite(f[y]).all():
        issues.append("Nonfinite, underflowing or nonnumeric response")
    g = f.groupby(u)
    counts.update(
        units=len(g),
        units_per_treatment=f.groupby(t)[u].nunique().to_dict(),
        rows_per_treatment=f[t].value_counts().to_dict(),
        rows_per_unit_range=[int(g.size().min()), int(g.size().max())],
    )
    if any(g[c].nunique().max() > 1 for c in cols if c not in (y, i, u)):
        issues.append(
            "Unit crosses treatment, block or batch. Check pairing and unique IDs."
        )
    if (
        len(counts["units_per_treatment"]) < 2
        or min(counts["units_per_treatment"].values()) < 2
        or not d.independent
    ):
        issues.append("Insufficient confirmed independent units")
    if d.subsampling == "none" and len(g) != len(f):
        issues.append("Repeated unit IDs: possible pseudoreplication")
    if d.subsampling != "none" and (g.size().min() < 2 or g.size().nunique() != 1):
        issues.append("Require equal subsample counts >=2 for unit means")
    if d.repeated or d.paired or d.subsampling == "nested":
        issues.append("Repeated, paired or multilevel dependence unsupported")
    if d.response_type != "continuous":
        issues.append(
            "Gaussian model blocked. Review denominator, distribution and time dependence."
        )
    if d.kind not in ("CRD", "RCBD"):
        issues.append("Unsupported complex or observational design")
    if (
        (d.randomization.isascii() and len(d.randomization) < 6)
        or d.randomization.lower()
        in (
            "-",
            "no",
            "none",
            "unknown",
            "false",
            "n/a",
            "not randomized",
            "无",
        )
        or re.search(
            r"\b(?:not|never|no|without|non)[\s-]*(?:\w+\s+){0,2}random|\b(?:unknown|unrandomi[sz]ed|undocumented|unsure|arbitrary|unverified)\b|未随机|没有随机|非随机|未进行随机|不清楚|不确定",
            d.randomization,
            re.IGNORECASE,
        )
    ):
        issues.append("Document actual randomization method")
    mixed = d.random != []
    if d.kind == "RCBD":
        if b == "-" or d.allocation != "random_within_blocks":
            issues.append("Require documented within-block random allocation")
        else:
            counts["blocks"] = f[b].nunique()
            cells = f.drop_duplicates(u).groupby([b, t]).size().unstack(fill_value=0)
            if len(cells) < 2 or not (cells == 1).all().all():
                issues.append("Require one unit per treatment per complete block")
    elif b != "-" or d.allocation != "random_units" or mixed:
        issues.append("CRD requires unrestricted random unit allocation and no blocks")
    if len(set(d.fixed)) != len(d.fixed):
        issues.append("Duplicate fixed effects")
    if set(d.fixed) != ({t, b} if d.kind == "RCBD" and not mixed else {t}) or (
        mixed and d.random != [b]
    ):
        issues.append("Effects disagree with design")
    rec = "Review design and data"
    if d.kind in ("nested", "hierarchical"):
        rec = "Review tree-level sampling and random intercepts for maternal trees; seeds are nested"
    if d.allocation == "bulk_split":
        rec = "Describe bulk lots only. Post-collection groups cannot replicate provenance."
    if h != "-" and f[h].nunique() > 1:
        counts["batches"] = f[h].nunique()
        if f.groupby(h)[t].nunique().max() == 1:
            rec = "Provenance and batch effects cannot be separately identified."
            issues.append(rec)
        elif b == "-" or not (
            f.groupby(h)[b].nunique().max() == f.groupby(b)[h].nunique().max() == 1
        ):
            issues.append("Additional batch structure requires review")
    if d.features:
        if (
            len(set(d.features)) != len(d.features)
            or len(d.features) < 2
            or set(d.features) & {u, i, t, b, h}
        ):
            issues.append(
                "Supply at least two distinct numeric features excluding design IDs"
            )
        else:
            x = df[d.features].apply(numeric)
            if (
                x.isna().any().any()
                or not np.isfinite(x).all().all()
                or (x.groupby(df[u]).mean().nunique() < 2).any()
            ):
                issues.append(
                    "PCA requires finite features varying across units. Correct features or omit them."
                )
    if issues:
        result.update(
            recommendation=rec,
            questions={str(j): "Please resolve: " + v for j, v in enumerate(issues)},
        )
        return result, None
    a = pd.DataFrame(
        {
            "y": g[y].mean(),
            "trt": g[t].first(),
            "block": g[b].first() if b != "-" else "all",
        }
    ).reset_index(drop=True)
    model = "y ~ trt" + (" + (1|block)" if mixed else " + block" if b != "-" else "")
    result.update(
        eligible=True,
        recommendation=model + " on equally weighted independent unit means",
        model=model,
        mixed=mixed,
    )
    return result, a
