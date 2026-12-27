"""Diagnosis: pattern events changing one input at a time (PR #4 engine, iex). Aggregates only."""
import sys; sys.path.insert(0,".")
import pickle, time, warnings
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import validate_patterns as vp
from src.context.breadth import BREADTH_BASKET, calculate_breadth
A=vp.ASSETS; END="2026-12-26"; SP=("NVDA","AVGO")
def build(base):
    raw,adj=pickle.load(open(base+"/bars.pkl","rb"))
    lines=[]; ext=vp.load_external("2022-01-01",END,{t:raw[t,"1Day"] for t in BREADTH_BASKET},lines); print("\n".join(lines),flush=True)
    b_adj=calculate_breadth({t:adj[t,"1Day"] for t in BREADTH_BASKET})
    jobs=[]
    for sc in ("base","split","breadth","intraday"):
        d={a:(adj if sc=="split" else raw)[a,"1Day"] for a in A}
        w={a:vp.weekly_from_daily(d[a],END) for a in A}
        i=adj if sc=="intraday" else raw
        e={**ext,"breadth":b_adj} if sc=="breadth" else ext
        for a in A:
            if sc=="split" and a not in SP: continue
            for tf in vp.PRIMARY:
                bench=None if a==vp.BENCHMARK else (d[vp.BENCHMARK] if tf=="1Day" else i[vp.BENCHMARK,"4Hour"])
                bars=d[a] if tf=="1Day" else i[a,"4Hour"]
                ctx={"1Week":w[a],"1Hour":i[a,"1Hour"],**({"4Hour":i[a,"4Hour"]} if tf=="1Day" else {"1Day":d[a]})}
                jobs.append((sc,a,tf,bars,bench,ctx,e))
    return jobs
def go(j):
    warnings.simplefilter("ignore"); sc,a,tf,*r=j
    return vp.run_one(a,tf,*r).events.assign(scenario=sc)
if __name__=="__main__":
    t=time.time(); base=sys.argv[1]; jobs=build(base)
    with ProcessPoolExecutor(8) as ex: ev=pd.concat(ex.map(go,jobs),ignore_index=True)
    ev.to_csv(base+"/attrib_events.csv",index=False)
    print(len(jobs),"runs",round(time.time()-t),"s"); print(pd.crosstab([ev.ticker,ev.timeframe],ev.scenario).to_string())
