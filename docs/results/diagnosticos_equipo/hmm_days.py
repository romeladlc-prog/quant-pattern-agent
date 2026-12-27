"""Diagnosis only: HMM2 high-volatility days (filtered p>=0.5) in the last cut."""
import sys
sys.path.insert(0, ".")
from pathlib import Path
import src.validation.regime_revalidation as rr
from src.features.statistical_features import calculate_statistical_features
from validate_regime_reproducibility import ASSETS, common_dates, load_csv
cfg = rr.RevalidationConfig()
for feed in ("iex", "sip"):
    data, _ = load_csv(Path(f"C:/dev/quant/data/adj_{feed}"), ASSETS)
    for a, bars in common_dates(data).items():
        f = calculate_statistical_features(bars.reset_index(drop=True))
        cut = [c for c in rr.cut_plan(f.index, cfg) if c["cut"] == "legacy_last_cut"][0]
        fit = rr.fit_once(a, "HMM", 2, f, cut, cfg.random_state, "diag")
        hi = fit.p_high >= .5
        print(f"{feed} {a}: train low;high={fit.row['obs_per_regime']} status={fit.row['status']} "
              f"filtered high={int(hi.sum())}/{len(hi)} blocks={int((hi & ~hi.shift(fill_value=False)).sum())} "
              f"first={hi[hi].index[0].date()} last={hi[hi].index[-1].date()}", flush=True)
