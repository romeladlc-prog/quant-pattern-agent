# independent prefix test: many cuts incl. refit boundaries, 4 threads
import sys,warnings,time; sys.path[:0]=['/home/user/wt/pr5','/home/user/wt/pr5/tests']
warnings.simplefilter('ignore')
import numpy as np,pandas as pd
from src.patterns.quant_context import *
seed=int(sys.argv[1]); mode=sys.argv[2]
r=np.random.default_rng(seed);n=420
v=np.where((np.arange(n)//70)%2==0,.011,.027);c=100*np.exp(np.cumsum(v*r.standard_t(4,n)/1.41));o=c*np.exp(.004*r.standard_normal(n));s=abs(.01*r.standard_normal(n))*c
b=pd.DataFrame({'timestamp':pd.bdate_range('2024-01-01',periods=n).tz_localize('America/New_York').tz_convert('UTC'),'open':o,'high':np.maximum(o,c)+s,'low':np.minimum(o,c)-s,'close':c,'volume':r.uniform(5e5,2e6,n)})
cfg=QuantContextConfig(min_train=150,refit_every=42,change_points=False,complexity=False)
full=build_quant_context(b,cfg); R=full.attrs['refit_positions']
cuts=sorted({x+d for x in R[1:] for d in (0,1,2)}|set(map(int,r.integers(200,n-1,10))))
bad={}
for k in cuts:
  p=build_quant_context(b.iloc[:k],cfg)
  for col in QUANT_COLUMNS:
    a,f=p[col].to_numpy(),full[col].to_numpy()[:k]
    try: a=a.astype(float);f=f.astype(float)
    except Exception: continue
    d=np.nanmax(np.abs(a-f)) if np.isfinite(a).any() else 0
    if d>0 or (np.isnan(a)!=np.isnan(f)).any(): bad.setdefault(col,[]).append((k,float(d)))
print('seed',seed,'cuts',len(cuts),'nonexact',{k:(len(v),max(x[1] for x in v)) for k,v in bad.items()} or 'none')
