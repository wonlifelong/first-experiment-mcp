"""Cross-check every interval and adjusted p-value on the published trial."""

import pytest
from reproduce import prepare, reference

from experiment.server import dispatch


@pytest.fixture(scope="module")
def expected():
    return reference()


def test_independent_arithmetic(expected):
    assert (expected["df"], expected["error_df"]) == (15, 45)
    assert expected["block_ss"] == pytest.approx(11302.96875)
    assert expected["treatment_ss"] == pytest.approx(261497.3125)
    assert expected["error_ss"] == pytest.approx(97361.15625)
    assert expected["F"] == pytest.approx(8.057545408413327)
    assert expected["partial_eta_squared"] == pytest.approx(0.7286920479008481)
    assert len(expected["tukey"]) == 120


def test_mcp_report(tmp_path, monkeypatch, expected):
    design = prepare(tmp_path)
    monkeypatch.setenv("EXPERIMENT_ROOT", str(tmp_path))
    audit = dispatch("recommend_statistical_model", "potato.csv", design)
    assert audit["eligible"] and audit["counts"]["units"] == 64
    assert audit["counts"]["blocks"] == 4
    assert audit["model"] == "y ~ trt + block"
    result = dispatch("generate_reproducible_report", "potato.csv", design)
    assert "anova" in result, result
    for key in ("df", "error_df", "F", "p", "partial_eta_squared"):
        assert result["anova"][key] == pytest.approx(expected[key], abs=1e-12)
    r = result["model_results"]
    assert r["F_reference"] == pytest.approx(expected["F"])
    assert r["residual_sd"] == pytest.approx(expected["residual_sd"])
    assert len(r["means"]) == 16
    for row in r["means"]:
        assert [row[k] for k in ("emmean", "lower.CL", "upper.CL")] == pytest.approx(
            expected["means"][row["trt"]]
        )
        assert row["df"] == 45
    assert len(r["tukey"]) == 120
    for row in r["tukey"]:
        ref = expected["tukey"][row["contrast"]]
        assert [row[k] for k in ("estimate", "lower.CL", "upper.CL")] == pytest.approx(
            ref[:3]
        )
        assert row["p.value"] == pytest.approx(ref[3], abs=2e-6)
        assert row["df"] == 45
    assert (tmp_path / "runs" / result["run"] / "report.md").is_file()
