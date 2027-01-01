"""Offline public example from agridat 1.27. Run from the project root with uv."""

import hashlib
import json
import tempfile
from itertools import permutations, product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import f_oneway

from experiment.design import Design
from experiment.engine import analyze

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "clewer.wheat.txt"
SHA256 = "29d464daefa8aa19a9604a07f8c0fa4dfe28be2dbf015be6cacee8c7e760107e"


def prepare(root):
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Public source differs from agridat 1.27")
    df = pd.read_csv(SOURCE, sep="\t")
    df["plot"] = "R" + df.row.astype(str) + "C" + df.col.astype(str)
    df.to_csv(root / "wheat.csv", index=False, mode="x")
    return Design.model_validate_json((HERE / "design.json").read_text(encoding="utf8"))


def score(rows):
    # With fixed block totals and equal replication this orders layouts by variety SS.
    return int(np.sum(np.sum(rows, axis=0) ** 2))


def reference():
    df = pd.read_csv(SOURCE, sep="\t")
    m = df.pivot(index="block", columns="gen", values="yield").to_numpy()
    residual = m - m.mean(0) - m.mean(1)[:, None] + m.mean()
    # Original yields have one decimal place. Use integers to count ties exactly.
    scaled = np.rint(10 * m).astype(int)
    observed = score(scaled)
    total = tail = 0
    for rows in product(*(permutations(b) for b in scaled)):
        total += 1
        tail += score(rows) >= observed
    naive = f_oneway(*m.T)
    return {
        "means": m.mean(0).tolist(),
        "block_ss": float(4 * ((m.mean(1) - m.mean()) ** 2).sum()),
        "variety_ss": float(3 * ((m.mean(0) - m.mean()) ** 2).sum()),
        "error_ss": float((residual**2).sum()),
        "exact_tail": tail,
        "exact_total": total,
        "exact_p": tail / total,
        "unblocked_teaching_only_p": float(naive.pvalue),
    }


def main():
    base = HERE / "runs"
    base.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=base))
    design = prepare(root)
    result = analyze(root, "wheat.csv", design)
    if "anova" not in result:
        raise RuntimeError(result.get("issues", "Analysis failed"))
    folder = root / "runs" / result["run"]
    checks = reference()
    (folder / "checks.json").write_text(json.dumps(checks, indent=2), encoding="utf8")
    print(folder / "report.md")
    print(result["anova"], checks)


if __name__ == "__main__":
    main()
