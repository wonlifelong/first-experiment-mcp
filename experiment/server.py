import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .design import Design, audit
from .engine import analyze, read

notice = (
    "Returned content may be processed by your AI client. Preview reveals raw data."
)
mcp = FastMCP("first-experiment-mcp", instructions=notice)
checks = [
    "define_experimental_design",
    "identify_experimental_units",
    "validate_replication",
    "detect_pseudoreplication",
    "detect_confounding",
    "check_randomization_metadata",
    "recommend_statistical_model",
]
modes = {
    "run_anova": "anova",
    "run_mixed_model": "mixed",
    "run_descriptive_statistics": "describe",
    "calculate_effect_sizes": "effect",
    "check_model_assumptions": "fit",
    "run_posthoc_tests": "fit",
    "generate_statistical_plots": "fit",
    "export_analysis_script": "fit",
    "generate_reproducible_report": "fit",
}


def dispatch(tool, path, design=None, confirm=False, column=None):
    try:
        root = Path(os.environ["EXPERIMENT_ROOT"])
        if not root.is_absolute() or not root.is_dir():
            raise ValueError
        root = root.resolve()
        d = design or Design()
        if tool in modes:
            r = analyze(root, path, d, modes[tool])
            if "run" in r and "issues" not in r:
                r["artifacts"] = (
                    "runs/"
                    + r["run"]
                    + "/ (report.md, replay.py, results.json, params.json, session.txt, figures)"
                )
                if tool == "calculate_effect_sizes":
                    r["effect"] = (
                        "Partial eta squared, adjusted for fixed blocks where present."
                    )
                if tool == "run_posthoc_tests":
                    r["method"] = (
                        "All pairwise EMM differences, Tukey family-wise adjustment."
                    )
        else:
            f, _ = read(root, path)
            if tool == "inspect_dataset":
                r = {
                    "rows": len(f),
                    "missing": f.isna().sum().to_dict(),
                    "unique": f.nunique().to_dict(),
                    "numeric": [
                        c
                        for c in f
                        if f[c].notna().any()
                        and f[c]
                        .dropna()
                        .str.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?")
                        .all()
                    ],
                }
            elif tool == "preview_dataset":
                r = (
                    {"preview": f.head(5).fillna("").to_dict("records")}
                    if confirm is True
                    else {"blocked": "Explicit raw preview consent required"}
                )
            elif tool == "validate_sample_ids":
                s = f[column]
                r = {
                    "valid": bool(s.notna().all() and s.is_unique),
                    "missing": int(s.isna().sum()),
                    "duplicate_rows": int(s.dropna().duplicated(keep=False).sum()),
                }
            else:
                r, _ = audit(f, d)
                r.update(
                    focus=tool,
                    experimental_unit=d.experimental_unit,
                    sampling_unit=d.sampling_unit,
                    allocation=d.allocation,
                    subsampling=d.subsampling,
                    randomization_status="User declaration only; verify against allocation log",
                )
        # Avoid echoing values from a misidentified treatment column.
        counts = r.get("audit", r).get("counts", {})
        for key in ("rows_per_treatment", "units_per_treatment"):
            if key in counts:
                counts[key] = {
                    f"T{j}": v
                    for j, (_, v) in enumerate(sorted(counts[key].items()), 1)
                }
        return {"privacy": notice, **r}
    except Exception:  # noqa: BLE001 - suppress data-bearing errors at transport boundary
        return {
            "privacy": notice,
            "blocked": "Check EXPERIMENT_ROOT, direct CSV/XLSX filename, data, feature selection, Rscript and packages. No inference returned.",
        }


@mcp.tool()
def inspect_dataset(path: str) -> dict:
    """Summarize headers, missingness and cardinality without example rows."""
    return dispatch("inspect_dataset", path)


@mcp.tool()
def preview_dataset(path: str, confirm: bool = False) -> dict:
    """Only after explicit user permission, return five raw rows to AI client."""
    return dispatch("preview_dataset", path, confirm=confirm)


@mcp.tool()
def validate_sample_ids(path: str, column: str) -> dict:
    """Count duplicate and missing sample IDs without returning IDs."""
    return dispatch("validate_sample_ids", path, column=column)


def register(name):
    def run(path: str, design: Design | None = None) -> dict:
        return dispatch(name, path, design)

    desc = (
        "Run the full design audit including counts and clarification questions."
        if name in checks
        else "Create a new local analysis bundle. "
        + (
            "Descriptive only."
            if modes[name] == "describe"
            else "Includes model, diagnostics, EMM and Tukey comparisons when eligible."
        )
    )
    mcp.tool(
        name=name,
        description=name.replace("_", " ")
        + ". "
        + desc
        + " Supply protocol metadata; '-' means absent block or batch. "
        + notice,
    )(run)


for name in [*checks, *modes]:
    register(name)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
