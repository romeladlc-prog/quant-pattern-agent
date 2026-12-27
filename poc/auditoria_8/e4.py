import sys,warnings; sys.path[:0]=['/home/user/wt/pr5','/home/user/wt/pr5/tests']; warnings.simplefilter('ignore')
import numpy as np,pandas as pd
from tests.test_prefix_regression import *
seed=int(sys.argv[1]); bars=daily(300,seed,4); ctx=late_context(bars); r=np.random.default_rng(seed)
d=pd.date_range('2023-01-04',bars.timestamp.iloc[-1].strftime('%Y-%m-%d'),freq='W-WED',tz='UTC')
rows=[]
for name in('fed_assets','tga','rrp'):
  v=1000+np.cumsum(r.normal(0,5,len(d)))
  for rev,lag in((0,1),(1,30)):   # vintage + later revision
    rows.append(pd.DataFrame({'series':name,'observation_date':d,'release_date':d,'available_at':d+pd.Timedelta(days=lag,hours=21),'value':v+rev*r.normal(0,20,len(d)),'unit':'x','source':name,'asof_safe':True}))
macro=pd.concat(rows,ignore_index=True)
full=run_pattern_engine('S','1Day',bars,context_bars=ctx,external_inputs={'macro_observations':macro},use_quant=False)
F=normalized(full.results); cuts=sorted(set(map(int,r.integers(30,299,25)))); bad=0;n=0
for k in cuts:
  close=full.evidence.close_time.iloc[k]
  p=run_pattern_engine('S','1Day',truncate(bars,close,'1Day'),context_bars={t:truncate(f,close,t) for t,f in ctx.items()},external_inputs={'macro_observations':macro[macro.available_at<=close]},use_quant=False)
  P=normalized(p.results); n+=len(P); bad+=sum(repr(P[x])!=repr(F[x]) for x in P)
print('seed',seed,'cuts',len(cuts),'compared',n,'different',bad,'macro',pd.Series([x.external_context.get('macro_status') for x in full.results]).value_counts().to_dict())
