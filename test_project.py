import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from scipy.stats import f_oneway

from benchmark import generate
from experiment.design import Design, audit
from experiment.engine import analyze, read
from experiment.server import dispatch


@pytest.fixture
def data(tmp_path, monkeypatch):
    generate(tmp_path)
    monkeypatch.setenv("EXPERIMENT_ROOT", str(tmp_path))
    return tmp_path


def design(root, case="A", **kw):
    return Design(**(json.loads((root / f"{case}.json").read_text()) | kw))


@pytest.mark.parametrize(
    "case,word",
    list(zip("ABCD", ["block", "bulk", "tree", "cannot be separately identified"])),
)
def test_history(data, case, word):
    r = dispatch("recommend_statistical_model", case + ".csv", design(data, case))
    assert r["eligible"] == (case == "A") and word in r["recommendation"]
    assert r["counts"]["rows"] == 240
    if case != "A":
        assert not dispatch("run_anova", case + ".csv", design(data, case))["eligible"]


@pytest.mark.parametrize(
    "change",
    [
        {"randomization": None},
        {"independent": False},
        {"allocation": "bulk_split"},
        {"subsampling": "none"},
        {"paired": True},
        {"repeated": True},
        {"response_type": "cumulative"},
        {"kind": "factorial"},
        {"response_type": "percentage"},
        {"block": "-"},
        {"response_type": "count"},
    ],
)
def test_invalid(data, change):
    assert not analyze(data, "A.csv", design(data, **change))["eligible"]


def test_missing_balance(data):
    df, _ = read(data, "A.csv")
    d = design(data)
    for x in [
        df.iloc[1:],
        df.iloc[20:],
        df.replace({df.seed.iloc[0]: pd.NA}),
        pd.concat([df, df]),
    ]:
        assert not audit(x, d)[0]["eligible"]
    df["mass_g"] = "1"
    df.to_csv(data / "zero.csv", index=False)
    assert not analyze(data, "zero.csv", d)["eligible"]


def test_privacy(data):
    assert "preview" not in dispatch("preview_dataset", "A.csv")
    assert len(dispatch("preview_dataset", "A.csv", confirm=True)["preview"]) == 5
    assert dispatch("validate_sample_ids", "A.csv", column="seed")["valid"]
    for path in ["../A.csv", "C:/private.csv", "x.R", "A.csv:ads.csv"]:
        assert "blocked" in dispatch("inspect_dataset", path)
    df, _ = read(data, "A.csv")
    df.to_excel(data / "A.xlsx", index=False)
    assert dispatch("inspect_dataset", "A.xlsx")["rows"] == 240


def test_stdio(data):
    import asyncio
    import os

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run():
        opts = StdioServerParameters(
            command=sys.executable,
            args=["-m", "experiment.server"],
            env={
                k: os.environ[k]
                for k in ("EXPERIMENT_ROOT", "RSCRIPT", "R_LIBS_USER")
                if k in os.environ
            },
        )
        async with (
            asyncio.timeout(120),
            stdio_client(opts) as (r, w),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            assert len((await session.list_tools()).tools) == 19
            for case, tool, expected in [
                ("D", "detect_confounding", "cannot be separately identified"),
                ("A", "run_anova", "partial_eta_squared"),
            ]:
                result = await session.call_tool(
                    tool,
                    {"path": case + ".csv", "design": design(data, case).model_dump()},
                )
                assert not result.isError and expected in result.content[0].text


def test_non_numeric(data):
    df, _ = read(data, "A.csv")
    df.loc[1, "mass_g"] = "bad"
    assert not audit(df, design(data))[0]["eligible"]


def test_descriptive(data):
    r = analyze(
        data, "A.csv", design(data, subsampling="technical", features=[]), "describe"
    )
    assert not any("Tukey" in w for w in r["warnings"])
    assert "anova" not in r and r["unit_descriptives"]["T1"]["n"] == 3


def test_rcbd(data):
    r = analyze(data, "A.csv", design(data))
    df = pd.read_csv(data / "A.csv")
    m = df.pivot_table(index="group", columns="source", values="mass_g").to_numpy()
    ss = 3 * ((m.mean(axis=0) - m.mean()) ** 2).sum()
    residual = m - m.mean(axis=0) - m.mean(axis=1)[:, None] + m.mean()
    assert r["anova"]["F"] == pytest.approx(ss / 3 / ((residual**2).sum() / 6))
    assert r["anova"]["error_df"] == 6 and len(r["model_results"]["tukey"]) == 6
    folder = data / "runs" / r["run"]
    for ext in ["png", "svg", "pdf"]:
        assert (folder / f"pca.{ext}").stat().st_size > 500
    subprocess.run([sys.executable, str(folder / "replay.py")], check=True)
    runs = list((data / "runs").iterdir())
    assert len(runs) == 2
    replay = next(p for p in runs if p != folder)
    assert (
        json.loads((replay / "results.json").read_text(encoding="utf8"))["anova"]
        == r["anova"]
    )
    with pytest.raises(ValueError, match="Input changed"):
        analyze(data, "A.csv", design(data), expected="wrong")


def test_crd(data):
    df = pd.read_csv(data / "D.csv")
    df["batch"] = 0
    df = df.iloc[20:]
    df.to_csv(data / "crd.csv", index=False)
    r = analyze(data, "crd.csv", design(data, "D", features=[]))
    vals = [x.groupby("unit").mass_g.mean() for _, x in df.groupby("source")]
    assert r["anova"]["F"] == pytest.approx(f_oneway(*vals).statistic)
    assert r["anova"]["error_df"] == 7


def test_random(data):
    d = design(data, random=["group"], fixed=["source"], features=[])
    r = analyze(data, "A.csv", d, "mixed")
    assert "variance" in r["model_results"]
    df = pd.read_csv(data / "A.csv")
    # Balanced orthogonal random-intercept REML has an interior ANOVA solution.
    m = df.pivot_table(index="group", columns="source", values="mass_g").to_numpy()
    err = m - m.mean(axis=0) - m.mean(axis=1)[:, None] + m.mean()
    mse = np.sum(err**2) / 6
    ms_block = 4 * np.var(m.mean(axis=1), ddof=1)
    variances = {row["grp"]: row["vcov"] for row in r["model_results"]["variance"]}
    assert variances["Residual"] == pytest.approx(mse, rel=1e-4)
    assert variances["block"] == pytest.approx((ms_block - mse) / 4, rel=1e-4)
    for pair in r["model_results"]["tukey"]:
        assert pair["SE"] == pytest.approx(np.sqrt(2 * mse / 3), rel=1e-4)
    df["mass_g"] = np.repeat([2, 4, 6, 8, 3, 5, 7, 5, 4, 3, 8, 5], 20)
    df.to_csv(data / "s.csv", index=False)
    assert "Singular" in analyze(data, "s.csv", d, "mixed")["issues"][0]


@pytest.mark.parametrize(
    "statement",
    [
        "yes",
        "not randomized at all",
        "No random allocation",
        "Non-randomized groups",
        "未进行随机分配",
        "allocation unknown",
    ],
)
def test_randomization_conflicts(data, statement):
    assert not analyze(data, "A.csv", design(data, randomization=statement))["eligible"]


@pytest.mark.parametrize(
    "features",
    [["mass_g"], ["mass_g", "mass_g"], ["mass_g", "unit"], ["mass_g", "batch"]],
)
def test_feature_gate(data, features):
    r = analyze(data, "A.csv", design(data, features=features))
    assert not r["eligible"] and not (data / "runs").exists()


def test_mislabeled_treatment_privacy(data):
    f, _ = read(data, "A.csv")
    f["wrong"] = f.seed
    f["blank"] = ""
    f.to_csv(data / "wrong.csv", index=False)
    r = dispatch(
        "detect_pseudoreplication", "wrong.csv", design(data, treatment="wrong")
    )
    assert not r["eligible"] and f.seed.iloc[0] not in json.dumps(r)
    assert "blank" not in dispatch("inspect_dataset", "wrong.csv")["numeric"]
    assert "preview" not in dispatch("preview_dataset", "A.csv", confirm="false")


def test_invalid_mode(data):
    with pytest.raises(ValueError, match="Unknown analysis mode"):
        analyze(data, "A.csv", design(data), mode="typo")


def test_fixed_effect_duplicates(data):
    assert not analyze(data, "A.csv", design(data, fixed=["source", "group", "group"]))[
        "eligible"
    ]
