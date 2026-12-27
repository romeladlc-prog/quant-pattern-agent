
import sys,multiprocessing as mp,pathlib
sys.path.insert(0,"/tmp/qa/pr31")
if __name__=="__main__":
    mp.set_start_method("spawn")
    import validate_forecasts as v, numpy as np
    from validate_regime_reproducibility import synthetic_bars
    from src.validation.forecast_evaluation import ForecastConfig
    d=synthetic_bars(300,["A","B"]); s,t=v.run(d,ForecastConfig(step=20),pathlib.Path("/tmp/qa/sp"),"x",{"source":"synthetic"},2); print("spawn ok",len(s))
    d["SYN_A"].loc[200:,["open","high","low","close"]]/=10
    try: v.run(d,ForecastConfig(step=20),pathlib.Path("/tmp/qa/sp2"),"x",{"source":"s"},1)
    except ValueError as e: print("split 10:1 ->",e)
