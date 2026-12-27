import sys,importlib; import numpy as np,pandas as pd,time,pickle,warnings; warnings.simplefilter('ignore')
root=sys.argv[1]; sys.path.insert(0,root)
from src.data.bar_contract import build_dataset
from src.data import market_calendar as mc
from datetime import date
out={}
r=np.random.default_rng(5)
import inspect
from tests.data_fixtures import *
for tf in ('1Hour','4Hour','1Day','1Week'):
 for ses in ('regular','extended'):
  if tf in('1Day','1Week') and ses=='extended': continue
  for trial in range(4):
   if tf in('1Day','1Week'):
     d=[str(x) for x in mc.sessions(date(2024,10,25),date(2025,1,20))]; raw=daily_raw(d[0],d[-1])
   else:
     t=pd.DatetimeIndex([]).tz_localize('UTC').append([pd.date_range(f'{x} 04:00',f'{x} 20:00',freq='15min' if ses=='regular' or True else '1h',inclusive='left',tz=mc.NY).tz_convert('UTC') for x in mc.sessions(date(2024,10,25),date(2024,12,31))])
     raw=raw_frame(t,list(100+np.cumsum(r.normal(0,.1,len(t)))))
   keep=r.random(len(raw))>(0,.02,.1,.3)[trial]; raw=raw[keep].copy()
   if trial>1: raw.iloc[r.integers(0,len(raw),4),raw.columns.get_loc('high')]=[np.nan,-1,0.5,np.inf]
   try:
     ds=dataset(raw,'2024-10-25','2025-01-21' if tf in('1Day','1Week') else '2025-01-01',tf,session=ses); out[tf,ses,trial]=(ds.bars,ds.meta.data_version)
   except Exception as e: out[tf,ses,trial]=(repr(e)[:80],None)
pickle.dump(out,open(sys.argv[2],'wb'))
