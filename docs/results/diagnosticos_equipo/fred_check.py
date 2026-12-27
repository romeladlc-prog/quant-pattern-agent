import sys; sys.path.insert(0,".")
import os, time
import pandas as pd
from dotenv import dotenv_values, load_dotenv
v=dotenv_values(".env"); key=(v.get("FRED_API_KEY") or "").strip()
print("FRED_API_KEY definida y no vacia:",bool(key),"| feed:",v.get("ALPACA_DATA_FEED"))
if not key: sys.exit(2)
load_dotenv(".env")
from src.context.liquidity import fetch_fred_series
bad=False
for s in ("fed_assets","tga","rrp"):
    t=time.time()
    try: d=fetch_fred_series(s,"2022-01-01")
    except Exception as e:
        m=str(e).replace(key,"***"); print(s,"ERROR",type(e).__name__,m[:600]); bad=True; continue
    if d.empty: print(s,"VACIA"); bad=True; continue
    lag=(d.available_at-d.observation_date).dt.days
    print(f"{s}: filas={len(d)} fechas_obs={d.observation_date.nunique()} obs={d.observation_date.min().date()}..{d.observation_date.max().date()} disponible={d.available_at.min().date()}..{d.available_at.max().date()} asof_safe={d.asof_safe.value_counts().to_dict()} available<obs={int((d.available_at<d.observation_date).sum())} desfase_dias min/mediana/max={lag.min()}/{lag.median()}/{lag.max()} revisiones={int(d.duplicated('observation_date').sum())} seg={time.time()-t:.1f}")
sys.exit(1 if bad else 0)
