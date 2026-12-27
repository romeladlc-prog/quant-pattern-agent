"""Diagnosis: PR #4 client (re-download, iex, same dates) vs exported adjusted bars. No prices printed."""
import sys; sys.path.insert(0,".")
from concurrent.futures import ThreadPoolExecutor
import pickle, numpy as np, pandas as pd
from src.data.alpaca_client import download_historical_bars as dl
from src.context.breadth import BREADTH_BASKET, calculate_breadth
A=("ARM","NVDA","AMD","AVGO","QQQ"); END="2026-12-26"
S={"1Day":"2022-01-01","4Hour":"2025-11-21","1Hour":"2026-09-27"}
jobs=[(a,tf) for tf in S for a in A]+[(a,"1Day") for a in BREADTH_BASKET if a not in A]
with ThreadPoolExecutor(4) as ex: raw=dict(zip(jobs,ex.map(lambda j:dl(j[0],S[j[1]],END,j[1],"regular",feed="iex"),jobs)))
def rd(f,a,tf):
    x=pd.read_csv(f"C:/dev/quant/data/pat_{f}/{tf}/{a}.csv"); x["timestamp"]=pd.to_datetime(x.timestamp,utc=True); return x
adj={j:rd("iex",*j) for j in jobs}
pickle.dump((raw,adj),open(sys.argv[1],"wb"))
ny=lambda t:t.tz_convert("America/New_York").strftime("%Y-%m-%d %H:%M %a")
for (a,tf) in jobs:
    r,x=raw[a,tf],adj[a,tf]; o=sorted(set(r.timestamp)-set(x.timestamp)); n=sorted(set(x.timestamp)-set(r.timestamp))
    m=r.merge(x,on="timestamp",suffixes=("_r","_a"))
    diff={c:int((~np.isclose(m[c+"_r"],m[c+"_a"],rtol=1e-9)).sum()) for c in ("open","high","low","close","volume")}
    comp=""
    if "is_complete" in r: 
        k=m[m.is_complete_r.astype(bool)!=m.is_complete_a.astype(bool)]
        comp=f" complete {int(r.is_complete.sum())}->{int(x.is_complete.sum())} cambia={[ny(t)+f' {p}->{q}' for t,p,q in zip(k.timestamp,k.is_complete_r,k.is_complete_a)][:12]}"
    print(f"{a} {tf}: n {len(r)}->{len(x)} solo_original={[ny(t) for t in o]} solo_nuevo={[ny(t) for t in n]} valores_distintos={diff}{comp}")
b0=calculate_breadth({t:raw[t,"1Day"] for t in BREADTH_BASKET}); b1=calculate_breadth({t:adj[t,"1Day"] for t in BREADTH_BASKET})
print("--- amplitud: fechas",len(b0),len(b1))
j=b0.index.intersection(b1.index)
for c in b0.columns:
    if c=="available_at": continue
    p,q=b0.loc[j,c].astype(float),b1.loc[j,c].astype(float); d=~(np.isclose(p,q,equal_nan=True))
    if d.any(): print(c,"filas distintas",int(d.sum()),"de",len(j),"desde",j[d][0].date(),"hasta",j[d][-1].date())
