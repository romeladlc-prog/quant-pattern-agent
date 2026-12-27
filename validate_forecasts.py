"""Walk-forward evaluation of future volatility and return forecasts (issue #14).

Default mode downloads the Phase 4.1 universe with the Alpaca credentials in
``.env`` (never printed). ``--csv-dir`` reads ``<ASSET>.csv`` files instead and
``--synthetic`` runs offline on simulated series, whose numbers describe the
simulation only. The protocol (configuration, models, losses, data hashes) is
written before any forecast is computed.

No model status is changed, and no PnL or signal is computed. A series that
looks like it has an unadjusted split stops the run.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
import json
from pathlib import Path
import time
import traceback

import pandas as pd

from src.security import redact_secrets
from src.validation.data_freeze import digest, encoded, frame_bytes
from src.validation.forecast_evaluation import (ForecastConfig, add_losses, forecast_records,
                                                paired_comparison, score_table)
from src.validation.forecast_models import (EGARCH_SIMULATIONS, EWMA_LAMBDA, HAR_BARS,
                                            PERSISTENCE_BARS, RETURN_MODELS, VARIANCE_MODELS)
from src.validation.forecast_targets import daily_log_returns
from validate_regime_reproducibility import (ASSETS, common_dates, git_commit, load_csv, load_live,
                                             synthetic_bars, versions)

OUT = Path("forecast_validation")
PROTOCOL = "AC-06/1"
# (target, reference, loss). Persistence is the hurdle, EWMA the cheap alternative.
PRIMARY = (("variance", "persistence", "qlike"), ("return", "zero", "se"))
SECONDARY = (("variance", "EWMA", "qlike"), ("rv20_next", "persistence", "qlike"))


def protocol(cfg: ForecastConfig, data: dict[str, pd.DataFrame], meta: dict) -> dict:
    body = {"protocol": PROTOCOL, "config": cfg.as_dict(), "data": meta,
            "assets": {a: {"rows": len(f), "first": str(f.timestamp.iloc[0]),
                           "last": str(f.timestamp.iloc[-1]), "sha256": digest(frame_bytes(f))}
                       for a, f in data.items()},
            "variance_models": VARIANCE_MODELS, "return_models": RETURN_MODELS,
            "fixed": {"ewma_lambda": EWMA_LAMBDA, "persistence_bars": PERSISTENCE_BARS,
                      "har_bars": HAR_BARS, "egarch_simulations": EGARCH_SIMULATIONS},
            "primary": PRIMARY, "secondary": SECONDARY, "git_commit": git_commit(),
            "versions": {**versions(), "arch": __import__("arch").__version__}}
    return {**body, "protocol_id": digest(encoded(body))}


def table(frame: pd.DataFrame) -> list[str]:
    return ["```text", frame.to_string(index=False, float_format=lambda v: f"{v:.6g}")
            if not frame.empty else "(vacío)", "```", ""]


def write_summary(out: Path, label: str, scores: pd.DataFrame, tests: pd.DataFrame,
                  plan: dict, seconds: float) -> None:
    show = ["target", "horizon", "model", "reference", "dates", "independent_dates", "mean_diff",
            "ci_low", "ci_high", "p_holm", "reading"]
    pooled = tests.loc[tests.scope.eq("ALL")]
    text = [f"# Pronósticos de volatilidad y retorno: {label}", "",
            f"Protocolo {plan['protocol']}, id `{plan['protocol_id'][:16]}`, commit "
            f"{plan['git_commit']}. Cálculo: {seconds:.0f} s.", "",
            "Los umbrales son candidatos sin ratificar. Este informe no cambia el estado de ningún "
            "modelo. `mean_diff` negativo favorece al modelo; `insufficient_sample` significa que "
            "no hay bastantes fechas independientes para concluir.", ""]
    for title, group in (("Comparaciones principales", PRIMARY), ("Comparaciones secundarias", SECONDARY)):
        text += [f"## {title}", ""]
        for target, reference, loss in group:
            part = pooled.loc[pooled.target.eq(target) & pooled.reference.eq(reference)
                              & pooled.loss.eq(loss), show]
            text += [f"{target}, {loss}, frente a {reference}:", "", *table(part)]
    for target, part in scores.groupby("target"):
        text += [f"## Puntuaciones: {target}", "", *table(part.drop(columns="target").dropna(axis=1, how="all"))]
    text += ["RMSE y MAE de volatilidad son secundarias: con h corto premian pronósticos por debajo "
             "de la volatilidad real. En `rv20_next`, `known_part_only` predice cero para el único "
             "retorno desconocido.", ""]
    (out/"summary.md").write_text("\n".join(text), encoding="utf-8")


def run(data: dict[str, pd.DataFrame], cfg: ForecastConfig, out: Path, label: str, meta: dict,
        jobs: int = 1):
    started = time.perf_counter()
    data = common_dates(data)
    for asset, frame in data.items():  # check every series before fitting anything
        try:
            daily_log_returns(frame.set_index("timestamp").close)
        except ValueError as error:
            raise ValueError(f"{asset}: {error}") from None
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol(cfg, data, meta)
    (out/"protocol.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    closes = [frame.set_index("timestamp").close for frame in data.values()]
    if jobs > 1:
        with ProcessPoolExecutor(min(jobs, len(data))) as pool:
            records = list(pool.map(forecast_records, data, closes, [cfg]*len(data)))
    else:
        records = [forecast_records(asset, close, cfg) for asset, close in zip(data, closes)]
    losses = add_losses(pd.concat(records, ignore_index=True))
    scores = score_table(losses)
    tests = pd.concat([paired_comparison(losses, cfg, *spec) for spec in PRIMARY + SECONDARY],
                      ignore_index=True)
    status = losses.loc[losses.target.ne("rv20_next")].groupby(
        ["asset", "target", "model", "status"]).size().rename("rows").reset_index()
    for name, frame in (("forecasts", losses), ("scores", scores), ("comparisons", tests),
                        ("fit_status", status)):
        frame.to_csv(out/f"{name}.csv", index=False)
    seconds = time.perf_counter() - started
    write_summary(out, label, scores, tests, plan, seconds)
    (out/"run_metadata.json").write_text(json.dumps(
        {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "protocol_id": plan["protocol_id"], "seconds": round(seconds, 1)}, indent=2), encoding="utf-8")
    return scores, tests


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--synthetic", action="store_true", help="offline synthetic run")
    source.add_argument("--csv-dir", type=Path, help="read <ASSET>.csv instead of downloading")
    parser.add_argument("--assets", nargs="+", default=list(ASSETS))
    parser.add_argument("--step", type=int, default=5)
    parser.add_argument("--min-train", type=int, default=252)
    parser.add_argument("--evaluation-end", help="labels ending after this date stay unopened")
    parser.add_argument("--synthetic-bars", type=int, default=756)
    parser.add_argument("--jobs", type=int, default=1, help="assets fitted in parallel")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.evaluation_end:
        date.fromisoformat(args.evaluation_end)
    cfg = ForecastConfig(step=args.step, min_train=args.min_train, evaluation_end=args.evaluation_end)
    try:
        if args.synthetic:
            data, meta = synthetic_bars(args.synthetic_bars, args.assets), {"source": "synthetic"}
            out, label = args.out or OUT/"synthetic", "SINTÉTICO (no describe mercados)"
        elif args.csv_dir:
            (data, meta), out, label = load_csv(args.csv_dir, args.assets), args.out or OUT, "CSV locales"
        else:
            data, meta = load_live(args.assets)
            meta["adjustment"] = "raw (API default, not requested)"
            out, label = args.out or OUT, "datos Alpaca"
        _, tests = run(data, cfg, out, label, meta, args.jobs)
    except Exception:
        print("FAIL: " + redact_secrets(traceback.format_exc()))
        raise SystemExit(1) from None
    pooled = tests.loc[tests.scope.eq("ALL")]
    print(pooled.groupby(["target", "reference", "reading"]).size().to_string())
    print(f"DONE: outputs in {out}")


if __name__ == "__main__":
    main()
