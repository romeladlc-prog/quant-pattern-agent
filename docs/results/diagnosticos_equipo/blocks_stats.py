"""Steps 5 and 6: aggregates by block type, and history before the first fit."""
import sys
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from src.features.statistical_features import calculate_statistical_features
from src.patterns.evidence import complete_bars
from src.patterns.quant_context import REGIME_INPUTS, QuantContextConfig, refit_positions
D = "C:/dev/quant/data/"; A = ("ARM", "NVDA", "AMD", "AVGO", "QQQ"); cfg = QuantContextConfig()
pd.set_option("display.width", 220, "display.max_columns", 30)
rd = lambda p: pd.read_csv(p, parse_dates=["timestamp"])
rows, fits = [], []
for t in ("4Hour", "1Hour"):
    for a in A:
        b = rd(f"{D}blocks_base/{t}/{a}.csv"); f = pd.read_csv(f"{D}blocks_flags/{t}/{a}.csv")
        b["flag"] = f.quality_flag; ny = b.timestamp.dt.tz_convert("America/New_York")
        first = ny.dt.date.ne(ny.dt.date.shift()); b["r"] = np.log(b.close).diff(); b["oc"] = np.log(b.close/b.open)
        b["rng"] = (b.high-b.low)/b.close; b["vol"] = b.volume/b.volume.mean(); b["ses1"] = first
        for k, g in b.groupby("flag"):
            rows.append(dict(marco=t, activo=a, bloque=k, n=len(g), sd_ret=g.r.std(), sd_apertura_cierre=g.oc.std(), rango=g.rng.mean(), volumen_rel=g.vol.mean(), primeras_del_dia=int(g.ses1.sum())))
        for n in ("base", "short"):
            c = complete_bars(rd(f"{D}blocks_{n}/{t}/{a}.csv")); x = calculate_statistical_features(c).reset_index(drop=True)
            v = x[REGIME_INPUTS].notna().all(axis=1).to_numpy(); r = refit_positions(v, cfg.min_train, cfg.refit_every)
            fits.append(dict(marco=t, activo=a, opcion=n, barras=len(c), validas=int(v.sum()), primer_ajuste=r[0] if r else None, ajustes=len(r), barras_con_modelo=len(c)-r[0] if r else 0, fecha=str(c.timestamp[r[0]].date()) if r else None))
print("config", cfg.min_train, cfg.refit_every); print(pd.DataFrame(rows).round(5).to_string(index=False)); print(pd.DataFrame(fits).to_string(index=False))
