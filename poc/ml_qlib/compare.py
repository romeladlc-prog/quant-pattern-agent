"""Compare the engines: parity, repeatability and cost.

    python compare.py --native-python <venv>/bin/python --qlib-python <venv>/bin/python

Three runs: scikit-learn in each environment and Qlib in its own, so that a
difference between engines is not confused with one between library versions.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TOLERANCE = 1e-12


def code_lines(name: str) -> int:
    """Lines with code: no blanks, comments or docstrings."""
    import ast

    source = (HERE / name).read_text(encoding="utf-8")
    skipped = set()
    for node in ast.walk(ast.parse(source)):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            skipped.update(range(body[0].lineno, body[0].end_lineno + 1))
    lines = enumerate(source.splitlines(), 1)
    return sum(1 for n, text in lines if text.strip() and not text.strip().startswith("#") and n not in skipped)


def difference(a: Path, b: Path) -> float:
    left, right = (pd.read_parquet(p)["score"] for p in (a, b))
    if not left.index.equals(right.index) or not left.isna().equals(right.isna()):
        return float("inf")
    return float((left - right).abs().max())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--native-python", required=True)
    parser.add_argument("--qlib-python", required=True)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "comparison.json")
    args = parser.parse_args()

    runs = {
        "native": (args.native_python, "native"),
        "native_in_qlib_env": (args.qlib_python, "native"),
        "qlib": (args.qlib_python, "qlib"),
    }
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        reports = {}
        for name, (python, engine) in runs.items():
            subprocess.run([python, str(HERE / "run_engine.py"), engine, str(folder / name)], check=True, cwd=tmp)
            reports[name] = json.loads((folder / name / "report.json").read_text(encoding="utf-8"))
        parity = {}
        for panel in ("clean", "adverse"):
            inputs = {
                (r["panels"][panel]["features_sha256"], r["panels"][panel]["label_sha256"],
                 (folder / name / f"folds_{panel}.json").read_text(encoding="utf-8"))
                for name, r in reports.items()
            }
            parity[panel] = {
                "same_input_and_folds": len(inputs) == 1,
                "qlib_vs_native_same_env": difference(
                    folder / "qlib" / f"prediction_{panel}.parquet",
                    folder / "native_in_qlib_env" / f"prediction_{panel}.parquet"),
                "native_across_envs": difference(
                    folder / "native" / f"prediction_{panel}.parquet",
                    folder / "native_in_qlib_env" / f"prediction_{panel}.parquet"),
            }
    repeatable = all(len(p["prediction_sha256"]) == 1 for r in reports.values() for p in r["panels"].values())
    passed = repeatable and all(
        p["same_input_and_folds"] and max(p["qlib_vs_native_same_env"], p["native_across_envs"]) <= TOLERANCE
        for p in parity.values()
    )
    result = {
        "data": "synthetic",
        "tolerance": TOLERANCE,
        "passed": passed,
        "repeatable": repeatable,
        "parity_max_abs_difference": parity,
        "adapter_code_lines": {n: code_lines(n) for n in ("native_engine.py", "qlib_engine.py")},
        "runs": reports,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "runs"}, indent=1))
    for name, r in reports.items():
        print(name, "import", r["import_s"], "s | fit_predict", {k: v["fit_predict_s"] for k, v in r["panels"].items()},
              "| RSS", r["peak_rss_mib"], "MiB |", r["environment"]["packages"], "packages",
              r["environment"]["site_packages_mib"], "MiB")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
