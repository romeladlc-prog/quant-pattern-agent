import sys; sys.path[:0]=['/home/user/wt/int','/home/user/wt/int/tests']
import numpy as np, pandas as pd
from datetime import date
from src.data import market_calendar as mc
from src.data.bar_contract import *
from src.data.corporate_actions import *
from src.patterns import run_pattern_engine
def daily(a,b,sp=None,seed=0,ing='2024-12-01T00:00Z'):
  ds=mc.sessions(a,b);ts=[pd.Timestamp(d,tz=mc.NY).tz_convert('UTC') for d in ds]
  r=np.random.default_rng(seed);c=100*np.exp(np.cumsum(r.normal(0,.015,len(ds))));k=np.array([10. if sp and d<sp else 1. for d in ds])
  f=pd.DataFrame({'open':c*k,'high':c*k*1.01,'low':c*k*.99,'close':c*k,'volume':1e6/k},index=pd.MultiIndex.from_product([['T'],ts],names=['symbol','timestamp']))
  return build_dataset(f,symbol='T',start=pd.Timestamp(a,tz='UTC'),end=pd.Timestamp(b,tz='UTC')+pd.Timedelta(days=1),timeframe='1Day',feed='sip',adjustment='raw',ingested_at=ing)
D=daily(date(2023,3,1),date(2024,8,30),date(2024,6,10))
A=normalize_actions({'forward_splits':[{'symbol':'T','ex_date':'2024-06-10','process_date':'2024-06-10','new_rate':10,'old_rate':1}]},'2024-12-01T00:00Z')
# missing integration test: empty context + available_at
d=adjust_as_of(D,A,'2024-12-01T00:00Z'); empty=weekly_from_daily(d).bars.iloc[:0]
try:
  r=run_pattern_engine('T','1Day',d.bars,context_bars={'1Week':empty}); print('empty ctx + available_at OK', [c for c in r.evidence if c.startswith('w1')][:3])
except Exception as e: print('empty ctx FAIL',type(e).__name__,e)
from src.viewer.snapshot import dataset_snapshot
asof=pd.Timestamp('2024-06-07T12:00Z')
early=adjust_as_of(D,A,asof)
s=dataset_snapshot({'1Day':d,'1Week':weekly_from_daily(d)},'1Day',as_of=asof); s2=dataset_snapshot({'1Day':early},'1Day',as_of=asof)
print('pre-split as_of, last close shown:',s['bars']['close'][-1],'vs as known then',s2['bars']['close'][-1],'| adjustment label',s['context']['adjustment'])
mix=dataset_snapshot({'1Day':d,'1Week':weekly_from_daily(early)},'1Day',as_of=asof); print('mixed adjustment_asof accepted')
raw=dataset_snapshot({'1Day':D},'1Day',as_of=pd.Timestamp('2024-08-01T00:00Z')); print('raw split accepted; min log_return',min(v for v in raw['series']['log_return']['values'] if v is not None),raw['warnings'][:2])
from src.models.model_status import model_status
for m in ('garch','egarch','gjr_garch','hmm2','markov2','har_rv'): print(m,model_status(m).as_dict())
