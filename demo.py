import json
from pathlib import Path
from tempfile import mkdtemp

from benchmark import generate
from experiment.design import Design, audit
from experiment.engine import analyze, read

if __name__ == "__main__":
    root = Path(mkdtemp(prefix="synthetic-", dir=Path.cwd())).resolve()
    print(root)
    generate(root)
    for case in "ABCD":
        d = Design(**json.loads((root / f"{case}.json").read_text()))
        name = f"{case}.csv"
        check, _ = audit(read(root, name)[0], d)
        print(case, check["recommendation"])
        if check["eligible"]:
            result = analyze(root, name, d)
            if "issues" in result:
                raise RuntimeError(result["issues"])
            print(result["anova"], root / "runs" / result["run"] / "report.md")
