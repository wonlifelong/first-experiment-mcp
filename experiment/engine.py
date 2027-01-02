import csv
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import statsmodels.formula.api as sm
from scipy import stats
from statsmodels.stats.anova import anova_lm

from .design import audit, numeric


def save(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8"
    )


def read(root, name):
    if (
        not name
        or any(c in name for c in "/\\:")
        or Path(name).suffix.lower() not in (".csv", ".xlsx")
    ):
        raise ValueError
    p = (root / name).resolve(strict=True)
    if p.parent != root or not p.is_file() or p.stat().st_size > 25000000:
        raise ValueError
    data = p.read_bytes()
    if name.lower().endswith(".csv"):
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True))
        if not rows or any(len(r) != len(rows[0]) for r in rows):
            raise ValueError
        df = pd.DataFrame(rows)
    else:
        import zipfile

        import openpyxl

        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(x.file_size for x in z.infolist()) > 100000000:
                raise ValueError
        book = openpyxl.load_workbook(
            io.BytesIO(data), read_only=True, keep_links=False
        )
        try:
            if len(book.sheetnames) != 1 or len(book.worksheets) != 1:
                raise ValueError
            sheet = book.worksheets[0]
            # Some exporters leave stale dimension metadata. Scan the actual rows.
            sheet.reset_dimensions()
            rows = []
            for row in sheet:
                if any(c.data_type in ("f", "e") for c in row):
                    raise ValueError
                rows.append([c.value for c in row])
        finally:
            book.close()
        df = pd.DataFrame(rows)
    df = df.astype("string").apply(lambda c: c.str.strip()).replace("", pd.NA)
    if len(df) < 2 or df.iloc[0].isna().any() or df.iloc[0].duplicated().any():
        raise ValueError
    df.columns = df.iloc[0].tolist()
    return df.iloc[1:].reset_index(drop=True), hashlib.sha256(data).hexdigest()


def validate_model(model, result):
    """Reject incomplete R output before exposing an inferential result."""
    from itertools import combinations

    def number(v):
        if type(v) not in (int, float) or not np.isfinite(v):
            raise ValueError
        return v

    if number(model["residual_sd"]) <= 0:
        raise ValueError
    fixed = "anova" in result
    if fixed:
        for key in ("F", "p"):
            if not np.isclose(
                result["anova"][key],
                number(model[key + "_reference"]),
                rtol=1e-7,
                atol=1e-12,
            ):
                raise ValueError
    else:
        variance = {v["grp"]: number(v["vcov"]) for v in model["variance"]}
        if not (variance["block"] > 0 and variance["Residual"] > 0):
            raise ValueError

    means = result["unit_descriptives"]
    if len(model["means"]) != len(means) or {v["trt"] for v in model["means"]} != set(
        means
    ):
        raise ValueError
    for v in model["means"]:
        # For complete blocks or one-way CRD the EMM is the treatment mean.
        estimate = number(v["emmean"])
        if not np.isclose(estimate, means[v["trt"]]["mean"], rtol=1e-7, atol=1e-12):
            raise ValueError
        if number(v["SE"]) <= 0 or not number(v["lower.CL"]) <= estimate <= number(
            v["upper.CL"]
        ):
            raise ValueError
        if fixed and number(v["df"]) != result["anova"]["error_df"]:
            raise ValueError
    pending = {frozenset(pair) for pair in combinations(means, 2)}
    for row in model["tukey"]:
        a, b = row["contrast"].split(" - ")
        key = frozenset((a, b))
        if key not in pending:
            raise ValueError
        pending.remove(key)
        if not 0 <= number(row["p.value"]) <= 1 or number(row["SE"]) <= 0:
            raise ValueError
        estimate = number(row["estimate"])
        if not np.isclose(
            estimate,
            means[a]["mean"] - means[b]["mean"],
            rtol=1e-7,
            atol=1e-12,
        ):
            raise ValueError
        lower, upper = ("lower.CL", "upper.CL") if fixed else ("asymp.LCL", "asymp.UCL")
        if not number(row[lower]) <= estimate <= number(row[upper]):
            raise ValueError
        if fixed and number(row["df"]) != result["anova"]["error_df"]:
            raise ValueError
    if pending:
        raise ValueError


def analyze(root, name, d, mode="fit", expected=None):
    if mode not in {"fit", "mixed", "anova", "effect", "describe"}:
        raise ValueError("Unknown analysis mode")
    df, digest = read(root, name)
    if expected and digest != expected:
        raise ValueError("Input changed")
    check, a = audit(df, d)
    if not check["eligible"]:
        return check
    mixed = check["mixed"]
    if mode == "mixed" and not mixed or mode in ("anova", "effect") and mixed:
        return {
            "eligible": False,
            "issues": ["Requested test incompatible with declared effects"],
        }
    warnings = [
        "Review residual spread and Q-Q plots. Small samples limit diagnostics. Independence requires protocol evidence. No outliers removed.",
        "Tukey adjustment covers all treatment pairs for one endpoint only. Plan multiplicity across endpoints separately.",
    ]
    if mode == "describe":
        warnings.clear()
    if d.subsampling != "none":
        warnings.append(
            "Subsamples averaged within units. Technical repeats add no independent replication."
        )
    if mixed and mode != "describe":
        warnings.append(
            "Random block REML. Asymptotic Wald intervals and Tukey tests may be unreliable with few blocks. Check random effect assumptions."
        )
    result = {"audit": check, "warnings": warnings, "unit_descriptives": {}}
    groups = a.groupby("trt").y
    for j, (_, v) in enumerate(groups):
        n = len(v)
        m = float(v.mean())
        sd = float(v.std())
        if sd == 0:
            warnings.append(
                "Zero within-treatment variance; review measurement resolution."
            )
        result["unit_descriptives"][f"T{j + 1}"] = {
            "n": n,
            "mean": m,
            "sd": sd,
            "se": sd / n**0.5,
            "cv_percent": 100 * sd / m
            if d.ratio_scale and m > 0 and min(v) >= 0
            else None,
        }
    if mode != "describe":
        fit = sm.ols(
            "y ~ C(trt)" + (" + C(block)" if d.kind == "RCBD" else ""), a
        ).fit()
        if fit.df_resid <= 0 or np.linalg.norm(fit.resid) <= 1e-12 * np.linalg.norm(
            a.y
        ):
            return {
                "eligible": False,
                "issues": ["Zero or numerically negligible residual variance"],
            }
        if not mixed:
            table = anova_lm(fit, typ=2)
            row = table.loc["C(trt)"]
            result["anova"] = {
                "F": row.F,
                "df": row.df,
                "error_df": fit.df_resid,
                "p": row["PR(>F)"],
                "partial_eta_squared": row.sum_sq / (row.sum_sq + fit.ssr),
            }
            result["diagnostics"] = {
                "residual_sd": float(np.sqrt(fit.mse_resid)),
                "max_abs_studentized": float(
                    abs(fit.get_influence().resid_studentized_internal).max()
                ),
                "shapiro_W": float(stats.shapiro(fit.resid).statistic)
                if len(a) <= 5000
                else None,
            }
            if result["diagnostics"]["max_abs_studentized"] > 2:
                warnings.append("Inspect large studentized residuals; all retained.")
    out = root / "runs"
    if out.resolve().parent != root or out.is_symlink() or out.resolve() != out:
        raise ValueError
    out.mkdir(exist_ok=True)
    folder = out / uuid4().hex
    folder.mkdir()
    params = {
        "name": name,
        "sha256": digest,
        "design": d.model_dump(),
        "audit": check,
        "mode": mode,
        "seed": 715,
        "python": sys.version,
        "platform": platform.platform(),
        "versions": {
            k: version(k)
            for k in [
                "mcp",
                "numpy",
                "scipy",
                "statsmodels",
                "pandas",
                "openpyxl",
                "pydantic",
            ]
        },
    }
    save(folder / "params.json", params)
    raw = pd.DataFrame({"y": numeric(df[d.response]), "trt": df[d.treatment]})
    for key in ["trt", "block"]:
        labels = sorted(a[key].unique())
        mapping = {v: key[0].upper() + str(j + 1) for j, v in enumerate(labels)}
        save(folder / (key + ".json"), mapping)
        a[key] = a[key].map(mapping)
        if key == "trt":
            raw[key] = raw[key].map(mapping)
    if d.features:
        # audit already validated the feature set and its unit-level variation.
        x = df[d.features].apply(numeric).groupby(df[d.experimental_unit]).mean()
        x.to_csv(folder / "features.csv", index=False)
        warnings.append(
            "Exploratory Pearson correlations and standardized PCA on unit means, pooled across treatments."
        )
    a.to_csv(folder / "units.csv", index=False)
    raw.to_csv(folder / "points.csv", index=False)
    shutil.copyfile(Path(__file__).with_name("fit.R"), folder / "fit.R")
    shutil.copytree(
        Path(__file__).parent,
        folder / "experiment",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    (folder / "replay.py").write_text("""import json
from pathlib import Path
from experiment.design import Design
from experiment.engine import analyze
here=Path(__file__).resolve().parent
p=json.loads((here/'params.json').read_text(encoding='utf8'))
result=analyze(here.parents[1],p['name'],Design(**p['design']),p['mode'],p['sha256'])
if "issues" in result or "run" not in result:
    raise SystemExit("Replay blocked. Review input and local R.log.")
print("Created runs/"+result["run"])
""")

    def fail(reason):
        failure = {"eligible": False, "issues": [reason], "run": folder.name}
        save(folder / "failure.json", failure)
        return failure

    exe = os.environ.get("RSCRIPT") or shutil.which("Rscript")
    if not exe or not Path(exe).is_absolute():
        return fail("Configure an absolute RSCRIPT or put Rscript on PATH.")
    try:
        proc = subprocess.run(
            [exe, "--vanilla", "fit.R"],
            cwd=folder,
            check=False,
            capture_output=True,
            timeout=150,
        )
    except subprocess.TimeoutExpired as exc:
        (folder / "R.log").write_bytes((exc.stdout or b"") + (exc.stderr or b""))
        return fail("R timed out after 150 seconds. Check local R.log.")
    except OSError:
        return fail("Cannot start Rscript. Check executable and permissions.")
    (folder / "R.log").write_bytes(proc.stdout + proc.stderr)
    if proc.returncode:
        return fail(
            "Singular or unstable fit"
            if b"singular_or_unstable" in proc.stderr
            else "R execution failed. Check local R.log"
        )
    if proc.stderr:
        warnings.append("See R.log for package startup messages and warnings.")
    if mode != "describe":
        try:
            r = json.loads((folder / "r.json").read_text(encoding="utf8"))
            validate_model(r, result)
        except (
            OSError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            OverflowError,
        ):
            return fail(
                "R results missing, malformed or inconsistent with unit estimates or ANOVA. Inspect local r.json and R.log."
            )
        result["model_results"] = r
        result["interpretation"] = (
            "Treatment differences conditional on the stated design. Intervals for means are pointwise 95%. Contrasts use Tukey-adjusted p-values. No inference beyond sampled populations."
        )
    else:
        result["interpretation"] = (
            "Descriptive only. SE uses observed unit spread, without block adjustment. No hypothesis tested."
        )
    result["run"] = folder.name
    save(folder / "results.json", result)
    report = [
        "# Experiment report",
        check["recommendation"]
        if mode != "describe"
        else "Observed unit summaries only",
        result["interpretation"],
        "Assumes independent units, additive effects, homogeneous Gaussian errors."
        if mode != "describe"
        else "No Gaussian model was fitted.",
        "Points show original observations. Diamonds, when enabled, represent arithmetic means. T codes follow trt.json. No significance stars.",
        *warnings,
    ]
    if "anova" in result:
        v = result["anova"]
        report.append(
            f"Equal treatment means test F({v['df']:g}, {v['error_df']:g}) = {v['F']:.4g}, p = {v['p']:.4g}. Partial eta squared = {v['partial_eta_squared']:.4g} (treatment SS divided by treatment plus residual SS)."
        )
    report.extend(f"![{p.stem}]({p.name})" for p in sorted(folder.glob("*.svg")))
    report.append(
        "```json\n" + (folder / "results.json").read_text(encoding="utf8") + "\n```"
    )
    (folder / "report.md").write_text("\n\n".join(report), encoding="utf8")
    return result
