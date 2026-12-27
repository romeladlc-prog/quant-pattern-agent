"""Diagnosis only: which dates fall in the HMM2 high-volatility regime (last cut)."""
import sys
sys.path.insert(0, ".")
import inspect
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import src.validation.regime_revalidation as rr
import src.features.statistical_features as sf
from src.data.alpaca_client import download_historical_bars

src = inspect.getsource(rr.revalidate_asset)
name = next(n for n in dir(sf) if n in src or n in ("calculate_features", "calculate_statistical_features", "build_features"))
make = getattr(sf, name)
print("features:", name)

def go(a):
    bars = download_historical_bars(a, "2023-09-14", date.today().isoformat(), "1Day", "regular")
    f = make(bars)
    if "timestamp" in f: f = f.set_index("timestamp")
    cfg = rr.RevalidationConfig()
    cut = [c for c in rr.cut_plan(f.index, cfg) if c["cut"] == "legacy_last_cut"][0]
    fit = rr.fit_once(a, "HMM", 2, f, cut, cfg.random_state, "diag")
    hi = fit.p_high[fit.p_high >= .5].index.tz_convert("America/New_York").date
    return f"{a}: {fit.row['obs_per_regime']} high-vol days={len(hi)} first={hi[0]} last={hi[-1]}"
for a in ("NVDA", "AVGO"):
    print(go(a))
