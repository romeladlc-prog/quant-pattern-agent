import sys; sys.path.insert(0,'/tmp/sci/c33')
import numpy as np,pandas as pd,warnings; warnings.simplefilter('ignore')
from tests.data_fixtures import *
from src.data import market_calendar as mc
from src.data.corporate_actions import adjust_as_of,normalize_actions
from src.viewer.snapshot import dataset_snapshot,SnapshotError
from datetime import date
days=[str(d) for d in mc.sessions(date(2024,3,1),date(2024,7,31))]
raw=daily_raw(days[0],days[-1]); r=raw.copy(); idx=[d>='2024-06-10' for d in days]
for c in('open','high','low','close'): r[c]=np.where(idx,10.,100.)*(1+.01*np.sin(np.arange(len(days))))
r['high']=r[['open','high','low','close']].max(axis=1)*1.001; r['low']=r[['open','high','low','close']].min(axis=1)*.999
ds=dataset(r,'2024-03-01','2024-08-01')
print(ds.meta.symbol,ds.bars.is_complete.all())
sp={"symbol":ds.meta.symbol,"new_rate":10,"old_rate":1,"ex_date":"2024-06-10","process_date":"2024-06-10"}
A=normalize_actions({"forward_splits":[sp]},pd.Timestamp('2026-01-01',tz='UTC'))
def T(name,d,as_of,act):
  try:
    s=dataset_snapshot({'1Day':d},'1Day',as_of=pd.Timestamp(as_of,tz='UTC'),actions=act)
    c=s['bars']['close'];print(name,'-> OK last bar',pd.Timestamp(s['bars']['open_time'][-1],unit='s').date(),'first/last close',round(c[0],1),round(c[-1],1),'price_adjustments',s['price_adjustments'],'max jump',round(float(np.abs(np.diff(np.log(c))).max()),2))
  except SnapshotError as e: print(name,'->',e.code)
pre=adjust_as_of(ds,A,pd.Timestamp('2024-06-07 22:00',tz='UTC')); print(pre.meta.adjustment,pre.meta.adjustment_asof,pre.bars.timestamp.iloc[-1])
T('ajuste previo al split, as_of igual',pre,'2024-06-08',A)
T('ajuste previo al split, as_of posterior',pre,'2024-06-12',A)
post=adjust_as_of(ds,A,pd.Timestamp('2024-07-20',tz='UTC'))
T('ajuste posterior al as_of',post,'2024-06-01',A)
T('ajuste correcto',post,'2024-07-21',A)
T('raw cruza split',ds,'2024-07-21',A)
T('tabla vacía, raw cruza split',ds,'2024-07-21',A.iloc[:0])
# split que el proveedor publica tarde: tabla en la descarga del ajuste vacía
late=adjust_as_of(ds,A.iloc[:0],pd.Timestamp('2024-07-20',tz='UTC'))
T('ajustado con tabla incompleta, visor con tabla completa',late,'2024-07-21',A)
B=A.assign(known_at=pd.Timestamp('2024-07-20 12:00',tz='UTC')); l2=adjust_as_of(ds,B,pd.Timestamp('2024-07-20',tz='UTC'))
T('split conocido después del ajuste y antes de as_of',l2,'2024-07-21',B)
for m in (2.,1.5,.1):
  r2=raw.copy(); base=100*(1+.01*np.sin(np.arange(len(days))))
  for c in('open','high','low','close'): r2[c]=np.where(idx,base/m,base)
  r2['high']=r2['close']*1.001; r2['low']=r2['close']*.999
  d2=dataset(r2,'2024-03-01','2024-08-01'); k='forward_splits' if m>1 else 'reverse_splits'
  A2=normalize_actions({k:[{**sp,'new_rate':m,'old_rate':1}]},pd.Timestamp('2026-01-01',tz='UTC'))
  T(f'ratio {m} bien ajustado',adjust_as_of(d2,A2,pd.Timestamp('2024-07-20',tz='UTC')),'2024-07-21',A2)
  T(f'ratio {m} ajustado sin tabla',adjust_as_of(d2,A2.iloc[:0],pd.Timestamp('2024-07-20',tz='UTC')),'2024-07-21',A2)
s=dataset_snapshot({'1Day':late},'1Day',as_of=pd.Timestamp('2024-07-21',tz='UTC'),actions=A.iloc[:0]); print('sin tabla: avisos',s['data_status'])
