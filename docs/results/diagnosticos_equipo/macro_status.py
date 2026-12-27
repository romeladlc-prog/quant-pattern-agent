import sys; sys.path.insert(0,".")
import pandas as pd
from dotenv import load_dotenv; load_dotenv(".env")
from concurrent.futures import ProcessPoolExecutor
from src.context.liquidity import fetch_fred_series
from src.context.sentiment import fetch_vix
from src.patterns.evidence import bar_close_times, complete_bars
from src.patterns.external_context import build_external_context
def go(j):
    a,tf,m=j
    x=pd.read_csv(f"C:/dev/quant/data/pat_sip/{tf}/{a}.csv"); x["timestamp"]=pd.to_datetime(x.timestamp,utc=True)
    b=complete_bars(x); c=bar_close_times(b,tf); e=build_external_context(c,a,macro_observations=m)
    ok=e.macro_status.eq("asof_safe"); first=pd.Series(pd.to_datetime(c,utc=True)).reset_index(drop=True)[ok]
    return dict(activo=a,marco=tf,barras=len(b),**e.macro_status.value_counts().to_dict(),primera_util=str(first.min())[:16],**{"estado_"+str(k):v for k,v in e.macro_liquidity_state[ok].value_counts().to_dict().items()})
if __name__=="__main__":
    m=pd.concat([fetch_fred_series(n,"2022-01-01") for n in ("fed_assets","tga","rrp")],ignore_index=True)
    with ProcessPoolExecutor(5) as ex: r=pd.DataFrame(ex.map(go,[(a,tf,m) for tf in ("1Day","4Hour") for a in ("ARM","NVDA","AMD","AVGO","QQQ")])).fillna(0)
    pd.set_option("display.width",220,"display.max_columns",30); print(r.to_string(index=False))
    v=fetch_vix(); v.to_pickle(sys.argv[1]+"/vix_now.pkl"); print("VIX filas",len(v),"ultima",v.iloc[-1].astype(str).to_dict().get("available_at"))
