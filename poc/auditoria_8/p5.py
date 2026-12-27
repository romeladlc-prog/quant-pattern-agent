import sys,warnings,logging; sys.path.insert(0,'/home/user/wt/pr5'); warnings.simplefilter('ignore')
import numpy as np,pandas as pd
from src.features.statistical_features import calculate_statistical_features
from src.validation.regime_revalidation import *
from src.validation.regime_revalidation import _max_abs
from validate_regime_reproducibility import synthetic_bars
part=int(sys.argv[1]); cfg=RevalidationConfig()
def series(k,n=700):
  r=np.random.default_rng(9000+k);v=np.where((np.arange(n)//90)%2==0,.012,.024)*np.exp(.35*np.convolve(r.standard_normal(n+9),np.ones(10)/3.16,'valid'))
  c=100*np.exp(np.cumsum(v*r.standard_t(4,n)/1.41));return pd.DataFrame({'timestamp':pd.bdate_range('2023-09-14',periods=n).tz_localize('America/New_York').tz_convert('UTC'),'open':c,'high':c*1.01,'low':c*.99,'close':c,'volume':1e6})
rows=[]
for k in range(part*4,part*4+4):
  f=calculate_statistical_features(series(k))
  for cut in cut_plan(f.index,cfg):
    base=fit_once('s','HMM',2,f,cut,42,'b')
    if base.p_high is None: continue
    out=[]
    for off in (1,3,6,9):
      a=fit_once('s','HMM',2,f,cut,42+off,'a'); out.append((a.p_high is not None and np.array_equal(a.p_high.to_numpy(),base.p_high.to_numpy()),agreement(base.p_high,a.p_high)[0]))
    rows.append([k,cut['fold']]+[x for t in out for x in t])
d=pd.DataFrame(rows,columns=['k','fold','same1','agr1','same3','agr3','same6','agr6','same9','agr9']);d.to_csv(f'/tmp/sci/p5_{part}.csv',index=False)
