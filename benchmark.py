"""Generate fictional data only."""

import csv
import json
import random
from pathlib import Path


def generate(root):
    root.mkdir(exist_ok=True)
    for case in "ABCD":
        for extension in ("csv", "json"):
            dest = root / f"{case}.{extension}"
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
    for case in "ABCD":
        rng = random.Random(715)
        d = {
            "kind": {
                "A": "RCBD",
                "B": "observational",
                "C": "hierarchical",
                "D": "CRD",
            }[case],
            "treatment": "source",
            "response": "mass_g",
            "response_type": "continuous",
            "sample_id": "seed",
            "experimental_unit": "unit",
            "sampling_unit": "seed",
            "allocation": {
                "A": "random_within_blocks",
                "B": "bulk_split",
                "C": "observational",
                "D": "random_units",
            }[case],
            "randomization": {
                "A": "Independent seed lots shuffled to tray positions within each bench using RNG 715",
                "B": "none",
                "C": "Independent random maternal tree sampling",
                "D": "Independent lots shuffled across 12 trays RNG 715",
            }[case],
            "independent": case != "B",
            "block": "group" if case == "A" else "-",
            "batch": "batch",
            "subsampling": "nested" if case == "C" else "biological",
            "repeated": False,
            "paired": False,
            "fixed": ["source", "group"] if case == "A" else ["source"],
            "random": ["unit"] if case == "C" else [],
            "ratio_scale": True,
            "features": ["mass_g", "width_mm", "length_mm"],
        }
        with (root / f"{case}.json").open("x", encoding="utf8") as metadata:
            json.dump(d, metadata, indent=2)
        with (root / f"{case}.csv").open("x", newline="") as out:
            w = csv.writer(out)
            w.writerow(
                [
                    "seed",
                    "source",
                    "group",
                    "unit",
                    "batch",
                    "mass_g",
                    "width_mm",
                    "length_mm",
                ]
            )
            trays = list(range(12))
            if case == "D":
                rng.shuffle(trays)
            for j in range(3):
                order = list(range(4))
                rng.shuffle(order)
                for k, p in enumerate(order):
                    unit = {
                        "A": f"tray{4 * j + k}",
                        "B": f"bulk{p}",
                        "C": f"tree{p}-{j}",
                        "D": f"tray{trays[4 * j + k]}",
                    }[case]
                    mu = 3 + p * 0.17 + j * 0.28 + rng.gauss(0, 0.12)
                    for s in range(20):
                        w.writerow(
                            [
                                f"S{p}{j}-{s}",
                                f"P{p}",
                                j + 1,
                                unit,
                                p if case == "D" else 0,
                                round(rng.gauss(mu, 0.24), 4),
                                round(rng.gauss(12, 0.7), 3),
                                round(rng.gauss(21, 1), 3),
                            ]
                        )


if __name__ == "__main__":
    from tempfile import mkdtemp

    target = Path(mkdtemp(prefix="synthetic-", dir=Path.cwd()))
    generate(target)
    print(target)
