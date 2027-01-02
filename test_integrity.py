"""Failure reproductions using only generated data and temporary files."""

import json
import subprocess
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import openpyxl
import pytest

from benchmark import generate
from experiment import engine
from experiment.design import Design, audit
from experiment.engine import analyze, read
from experiment.server import dispatch


@pytest.fixture
def trial(tmp_path, monkeypatch):
    generate(tmp_path)
    monkeypatch.setenv("EXPERIMENT_ROOT", str(tmp_path))
    return Design.model_validate_json((tmp_path / "A.json").read_text())


def test_no_fixture_overwrite(tmp_path):
    last = tmp_path / "D.csv"
    last.write_text("preserve")
    with pytest.raises(FileExistsError):
        generate(tmp_path)
    assert last.read_text() == "preserve" and not (tmp_path / "A.csv").exists()


@pytest.mark.parametrize("formula", [False, True])
def test_xlsx_stale_dimensions(tmp_path, formula):
    book = openpyxl.Workbook()
    for row in [["id", "y"], ["u", 1], ["v", "=1+1" if formula else 2]]:
        book.active.append(row)
    book.save(tmp_path / "original.xlsx")
    with (
        ZipFile(tmp_path / "original.xlsx") as src,
        ZipFile(tmp_path / "short.xlsx", "w") as dst,
    ):
        for path in src.namelist():
            data = src.read(path)
            if path == "xl/worksheets/sheet1.xml":
                assert b"A1:B3" in data
                data = data.replace(b"A1:B3", b"A1:B2")
            dst.writestr(path, data)
    if formula:
        with pytest.raises(ValueError):
            read(tmp_path, "short.xlsx")
    else:
        assert read(tmp_path, "short.xlsx")[0].id.tolist() == ["u", "v"]


def test_decimal_response_and_features(tmp_path, trial):
    df, _ = read(tmp_path, "A.csv")
    df["mass_g"] = df["source"].map(lambda s: f"0.0000000000000000{int(s[1]) + 1}")
    check, a = audit(df, trial)
    assert check["eligible"], check
    np.testing.assert_allclose(
        a.groupby("trt").y.mean(), [1e-17, 2e-17, 3e-17, 4e-17], rtol=1e-14, atol=0
    )


@pytest.mark.parametrize("value", ["1e-500", "-1e-999"])
def test_underflow_rejected(tmp_path, trial, value):
    df, _ = read(tmp_path, "A.csv")
    df.loc[0, "mass_g"] = value
    assert not audit(df, trial)[0]["eligible"]


def test_nine_complete_blocks_real_r(tmp_path, trial):
    rows = ["seed,unit,group,source,mass_g,batch"]
    for b in range(9):
        for t in range(2):
            rows.append(f"{b}-{t},{b}-{t},{b},P{t},{10 + b + t * (1 + b % 3)},0")
    (tmp_path / "nine.csv").write_text("\n".join(rows))
    d = trial.model_copy(update={"features": [], "subsampling": "none"})
    result = analyze(tmp_path, "nine.csv", d)
    assert "anova" in result, result
    assert result["anova"]["error_df"] == 8
    assert result["anova"]["F"] == pytest.approx(48)
    assert (tmp_path / "runs" / result["run"] / "block_profiles.svg").is_file()
    model = result["model_results"]
    for change in [
        {"F_reference": 99},
        {"p_reference": 0.75},
        {"means": []},
        {"tukey": []},
        {"tukey": model["tukey"] * 2},
        {"tukey": [{**model["tukey"][0], "p.value": None}]},
        {"tukey": [{**model["tukey"][0], "lower.CL": None}]},
        {"tukey": [{**model["tukey"][0], "df": 999}]},
    ]:
        with pytest.raises((ValueError, KeyError)):
            engine.validate_model(model | change, result)


@pytest.mark.parametrize("fault", ["timeout", "missing", "partial", "mismatch"])
def test_backend_failure_is_actionable(tmp_path, trial, monkeypatch, fault):
    def stub(cmd, **kwargs):
        if fault == "timeout":
            raise subprocess.TimeoutExpired(cmd, 1)
        if fault == "missing":
            raise FileNotFoundError("private detail")
        f = 15.036067658198933 if fault == "partial" else 99
        (Path(kwargs["cwd"]) / "r.json").write_text(
            json.dumps({"F_reference": f, "residual_sd": 1.0})
        )
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", stub)
    monkeypatch.setenv("RSCRIPT", str(tmp_path / "Rscript"))
    out = dispatch("run_anova", "A.csv", trial)
    assert out.get("eligible") is False and "anova" not in out, out
    assert "private detail" not in str(out)
    folder = tmp_path / "runs" / out["run"]
    assert json.loads((folder / "failure.json").read_text())["issues"] == out["issues"]
    assert not (folder / "results.json").exists()
