"""One complete published field trial with independent balanced-block arithmetic."""

import hashlib
import json
import tempfile
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import f, studentized_range, t

from experiment.design import Design
from experiment.engine import analyze

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "eden.potato.txt"
SHA256 = "fbcb84a79e8324a0290f6f2163f14719181badb15213b6137130116be4343db4"


def source():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Source differs from agridat 1.27")
    data = pd.read_csv(SOURCE, sep="\t")
    trial = data.loc[data.year == "1926b"].copy()
    trial["plot"] = "R" + trial.row.astype(str) + "C" + trial.col.astype(str)
    if len(trial) != 64 or not trial["plot"].is_unique:
        raise ValueError("Expected 64 unique field plots")
    return trial


def prepare(root):
    source().to_csv(root / "potato.csv", index=False, mode="x")
    return Design.model_validate_json((HERE / "design.json").read_text(encoding="utf8"))


def reference():
    matrix = source().pivot(index="block", columns="trt", values="yield")
    n, k = matrix.shape
    if (n, k) != (4, 16) or matrix.isna().any().any():
        raise ValueError("Expected one plot per treatment in each complete block")
    values = matrix.to_numpy()
    means = values.mean(axis=0)
    grand = values.mean()
    residuals = values - means - values.mean(axis=1)[:, None] + grand
    ss = float(n * np.square(means - grand).sum())
    block_ss = float(k * np.square(values.mean(axis=1) - grand).sum())
    error_ss = float(np.square(residuals).sum())
    df, error_df = k - 1, (k - 1) * (n - 1)
    mse = error_ss / error_df
    statistic = ss / df / mse
    scale = np.sqrt(mse / n)
    mean_width = t.ppf(0.975, error_df) * scale
    pair_width = studentized_range.ppf(0.95, k, error_df) * scale
    codes = [f"T{i + 1}" for i in range(k)]
    return {
        "df": df,
        "error_df": error_df,
        "treatment_ss": ss,
        "block_ss": block_ss,
        "error_ss": error_ss,
        "F": statistic,
        "p": float(f.sf(statistic, df, error_df)),
        "partial_eta_squared": ss / (ss + error_ss),
        "residual_sd": float(np.sqrt(mse)),
        "means": {
            code: [float(v), float(v - mean_width), float(v + mean_width)]
            for code, v in zip(codes, means)
        },
        "tukey": {
            f"{codes[i]} - {codes[j]}": [
                float(means[i] - means[j]),
                float(means[i] - means[j] - pair_width),
                float(means[i] - means[j] + pair_width),
                float(
                    studentized_range.sf(abs(means[i] - means[j]) / scale, k, error_df)
                ),
            ]
            for i, j in combinations(range(k), 2)
        },
    }


def main():
    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=runs))
    result = analyze(root, "potato.csv", prepare(root))
    if "anova" not in result:
        raise RuntimeError(result)
    folder = root / "runs" / result["run"]
    (folder / "independent.json").write_text(
        json.dumps(reference(), indent=2), encoding="utf8"
    )
    print(folder / "report.md")


if __name__ == "__main__":
    main()
