import sys; sys.path.insert(0,'/home/user/wt/pr29b'); sys.path.insert(0,'/home/user/wt/pr29b/tests')
import numpy as np, pandas as pd
from datetime import date
from src.data import market_calendar as mc
from src.data.bar_contract import *
from src.data.corporate_actions import *
ds=mc.sessions(date(2024,5,1),date(2024,8,30))
ts=[pd.Timestamp(d,tz=mc.NY).tz_convert('UTC') for d in ds]
rng=np.random.default_rng(0); true=100*np.exp(np.cumsum(rng.normal(0,.02,len(ds))))
sp=date(2024,6,10); dv=date(2024,7,15)
raw=np.array([p*10 if d<sp else p for d,p in zip(ds,true)])
f=pd.DataFrame({'open':raw,'high':raw,'low':raw,'close':raw,'volume':1.},index=pd.MultiIndex.from_product([['T'],ts],names=['symbol','timestamp']))
D=build_dataset(f,symbol='T',start='2024-05-01T00:00Z',end='2024-08-31T00:00Z',timeframe='1Day',feed='sip',adjustment='raw',ingested_at='2024-12-01T00:00Z')
A=normalize_actions({'forward_splits':[{'symbol':'T','ex_date':'2024-06-10','process_date':'2024-06-10','new_rate':10,'old_rate':1}],'cash_dividends':[{'symbol':'T','ex_date':'2024-07-15','process_date':'2024-07-30','rate':1.0}]},'2024-12-01T00:00Z')
full=adjust_as_of(D,A,'2024-12-01T00:00Z'); print('split adj vs truth',abs(full.bars.close/true-1).max())
pre=adjust_as_of(D,A,pd.Timestamp('2024-06-08',tz='UTC')); print('pre-split snapshot untouched',(pre.bars.close.values==raw[:len(pre.bars)]).all())
tr=total_return_index(D,A,'2024-12-01T00:00Z'); g=true[1:]/true[:-1]; i=ds.index(dv); g[i-1]=(true[i]+1)/true[i-1]
print('TR',abs(tr.values[1:]/np.cumprod(g)-1).max())
# usable_at brute
bad=0
for d in pd.date_range('2024-06-01','2024-06-30',freq='7h',tz='UTC'):
  u=usable_at(D,d); bad+= not (u.available_at<=d).all()
print('usable bad',bad)
# as-of history: revisions
F2=f.copy(); F2.iloc[10,3]*=1.01; F2.iloc[10,1]*=1.01
D1=build_dataset(f,symbol='T',start='2024-05-01T00:00Z',end='2024-08-31T00:00Z',timeframe='1Day',feed='sip',adjustment='raw',ingested_at='2024-09-15T00:00Z')
D2=build_dataset(F2,symbol='T',start='2024-05-01T00:00Z',end='2024-08-31T00:00Z',timeframe='1Day',feed='sip',adjustment='raw',ingested_at='2024-12-01T00:00Z')
H=revision_history([D1,D2]); a=revisions_as_of(H,'2024-10-01T00:00Z'); b=revisions_as_of(H,'2024-12-02T00:00Z'); print('revision hidden/visible',a.close[10]==raw[10],b.close[10]==raw[10]*1.01)
# split announced: known_at only at ex-date, observed action before
