"""Published RCBD example checked against independent arithmetic and real R."""

import json
from itertools import combinations

import numpy as np
import pytest
from run_case import prepare, reference
from scipy.stats import f, studentized_range, t

from experiment.server import dispatch


@pytest.fixture(scope="module")
def baseline():
    return reference()


def test_published_table_and_exact_randomization(baseline):
    assert baseline["means"] == pytest.approx([6.5, 7.6, 6.6, 8.3])
    assert [
        baseline[k] for k in ("block_ss", "variety_ss", "error_ss")
    ] == pytest.approx([9.78, 6.63, 2.40])
    assert (baseline["exact_tail"], baseline["exact_total"]) == (648, 13824)
    assert baseline["exact_p"] == 0.046875
    assert baseline["unblocked_teaching_only_p"] == pytest.approx(0.29868899633325846)


@pytest.fixture(scope="module")
def analysis(tmp_path_factory):
    root = tmp_path_factory.mktemp("wheat")
    design = prepare(root)
    with pytest.MonkeyPatch.context() as env:
        env.setenv("EXPERIMENT_ROOT", str(root))
        audit = dispatch("recommend_statistical_model", "wheat.csv", design)
        assert (
            audit["eligible"]
            and audit["counts"]["units"] == 12
            and audit["counts"]["blocks"] == 3
        )
        result = dispatch("generate_reproducible_report", "wheat.csv", design)
    assert "anova" in result, result
    directory = root / "runs" / result["run"]
    assert (directory / "report.md").is_file()
    assert json.loads((directory / "trt.json").read_text()) == {
        f"V{i}": f"T{i}" for i in range(1, 5)
    }
    return result


def test_fixed_blocks_python_and_r(analysis, baseline):
    v = analysis["anova"]
    assert (v["df"], v["error_df"]) == (3, 6)
    expected = (baseline["variety_ss"] / 3) / (baseline["error_ss"] / 6)
    assert expected == pytest.approx(5.525)
    assert v["F"] == pytest.approx(expected)
    assert analysis["model_results"]["F_reference"] == pytest.approx(expected)
    assert v["p"] == pytest.approx(f.sf(5.525, 3, 6), abs=1e-12)
    assert v["partial_eta_squared"] == pytest.approx(6.63 / (6.63 + 2.4))


def test_emmeans_and_all_tukey_pairs(analysis, baseline):
    r = analysis["model_results"]
    means = {f"T{i}": m for i, m in enumerate(baseline["means"], 1)}
    assert {m["trt"]: m["emmean"] for m in r["means"]} == pytest.approx(means)
    pairs = {p["contrast"]: p for p in r["tukey"]}
    assert len(pairs) == len(r["tukey"]) == 6
    scale = np.sqrt(baseline["error_ss"] / 6 / 3)
    mean_width = t.ppf(0.975, 6) * scale
    pair_width = studentized_range.ppf(0.95, 4, 6) * scale
    for row in r["means"]:
        mean = means[row["trt"]]
        assert row["df"] == 6
        assert [row["lower.CL"], row["upper.CL"]] == pytest.approx(
            [mean - mean_width, mean + mean_width]
        )
    for a, b in combinations(means, 2):
        row = pairs[f"{a} - {b}"]
        delta = means[a] - means[b]
        assert row["estimate"] == pytest.approx(delta)
        assert row["df"] == 6
        assert [row["lower.CL"], row["upper.CL"]] == pytest.approx(
            [delta - pair_width, delta + pair_width]
        )
        assert row["p.value"] == pytest.approx(
            studentized_range.sf(abs(delta) / scale, 4, 6), abs=1e-6
        )
