"""Run one engine in a fresh process and report predictions, metrics and cost."""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from importlib import metadata
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"

import pandas as pd  # noqa: E402

from contract import frame_hash, make_folds, make_panel, score, write_fold_manifest  # noqa: E402


def _peak_mib() -> float | None:
    """Peak resident memory of this process; not available on Windows."""
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["native", "qlib"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    if args.engine == "native":
        import native_engine as engine
    else:
        import qlib_engine as engine
    import_s = time.perf_counter() - start

    report: dict = {"engine": args.engine, "import_s": round(import_s, 3), "panels": {}}
    for name in ("clean", "adverse"):
        panel = make_panel(adverse=name == "adverse")
        folds = make_folds(panel)
        write_fold_manifest(args.out / f"folds_{name}.json", panel, folds)
        elapsed, hashes = [], set()
        for _ in range(args.repeats):
            start = time.perf_counter()
            prediction = pd.concat([engine.fit_predict(panel, fold) for fold in folds])
            elapsed.append(time.perf_counter() - start)
            hashes.add(frame_hash(prediction))
        prediction.to_frame().to_parquet(args.out / f"prediction_{name}.parquet")
        report["panels"][name] = {
            "folds": len(folds),
            "features_sha256": frame_hash(panel.features),
            "label_sha256": frame_hash(panel.label),
            "prediction_sha256": sorted(hashes),
            "fit_predict_s": round(statistics.median(elapsed), 4),
            "metrics": score(prediction, panel.label),
        }
        if args.engine == "native":
            mean = pd.concat([engine.fit_predict_mean(panel, fold) for fold in folds])
            report["panels"][name]["reference_mean_metrics"] = score(mean.where(prediction.notna()), panel.label)

    distributions = {d.metadata["Name"].lower(): d.version for d in metadata.distributions()}
    site = Path(pd.__file__).resolve().parents[1]
    report["peak_rss_mib"] = _peak_mib()
    report["environment"] = {
        "python": sys.version.split()[0],
        "packages": len(distributions),
        "site_packages_mib": round(sum(f.stat().st_size for f in site.rglob("*") if f.is_file()) / 2**20),
        "versions": {
            n: distributions.get(n) for n in ("numpy", "pandas", "scipy", "scikit-learn", "pyarrow", "mlflow", "pyqlib")
        },
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
