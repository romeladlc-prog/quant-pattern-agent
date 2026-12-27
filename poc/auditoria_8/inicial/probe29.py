import sys,time,tempfile,pathlib
sys.path.insert(0,'/tmp/qa/pr29')
import numpy as np,pandas as pd
from src.data import market_calendar as mc, alpaca_client as ac
from src.data.bar_contract import *
from src.data.raw_store import save_raw,load_raw
from tests.data_fixtures import *
t=time.perf_counter(); mc._schedule(); print('schedule',round(time.perf_counter()-t,2))
def big(first,last,freq='15min',a='04:00',b='20:00'):
    ds=mc.sessions(pd.Timestamp(first).date(),pd.Timestamp(last).date())
    st=np.concatenate([pd.date_range(f'{d} {a}',f'{d} {b}',freq=freq,inclusive='left',tz=mc.NY).tz_convert('UTC').values for d in ds])
    return raw_frame(pd.DatetimeIndex(st).tz_localize('UTC'),100+np.arange(len(st))*.001)
r=big('2022-01-03','2025-01-02'); 
for tf in('15Min','1Hour','4Hour'):
    t=time.perf_counter(); d=dataset(r,'2022-01-03','2025-01-03',tf); print(tf,len(r),len(d.bars),'s',round(time.perf_counter()-t,2))
dr=daily_raw('2016-01-04','2025-12-31')
t=time.perf_counter(); d=dataset(dr,'2016-01-04','2026-01-01'); print('1Day 10a',len(d.bars),round(time.perf_counter()-t,2))
t=time.perf_counter(); w=dataset(dr,'2016-01-04','2026-01-01','1Week'); print('1Week',round(time.perf_counter()-t,2))
t=time.perf_counter(); h=revision_history([d]*5); print('rev x5 daily',round(time.perf_counter()-t,2))
# empty SDK response
from alpaca.data.models import BarSet
e=BarSet({}).df; print('empty idx',e.index.names,list(e.columns))
try: print('empty ds',len(dataset(e,'2025-01-02','2025-01-10').bars), 'attrs ok')
except Exception as x: print('EMPTY ERR',repr(x))
try: print('empty normalize', len(ac.normalize_bars(e,'2025-01-02','2025-01-10')))
except Exception as x: print('EMPTY norm ERR',repr(x))
# raw store
root=pathlib.Path(tempfile.mkdtemp()); req=dict(symbol='T',timeframe='1Day',feed='sip',adjustment='raw',start='a',end='b',ingested_at='1')
m=save_raw(dr,req,root); f,_=load_raw(m); print('roundtrip',f.equals(dr), f.index.equals(dr.index))
m2=save_raw(dr,{**req,'ingested_at':'2'},root); print('same content, 2 files:',len(list(root.rglob('*.parquet'))))
m3=save_raw(e,{**req,'ingested_at':'3'},root); print('empty saved',load_raw(m3)[0].shape)
import json; p=json.loads(m.read_text()); p['request']['feed']='iex'; m.write_text(json.dumps(p)); print('manifest tamper undetected feed=',load_raw(m)[1]['feed'])
# extra-session bar
sat=daily_raw('2025-01-02','2025-01-10'); 
print('mixed end naive', end:='')
try: print(ac._as_utc(None,'x'))
except Exception as x: print(repr(x))
try: print(ac.data_feed(' SIP '))
except Exception as x: print(repr(x))
# symbols with class share
