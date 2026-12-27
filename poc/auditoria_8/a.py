import sys; sys.path.insert(0,'/home/user/wt/pr31b')
import numpy as np, pandas as pd
from src.validation.forecast_evaluation import *
from src.validation.forecast_evaluation import mean_test
from src.validation.point_in_time_splits import purged_splits
from src.validation.decision_snapshots import *
# B: size
rng=np.random.default_rng(1)
for q in (1,2,4):
  for kind in ('normal','lognormal-skew','AR.5'):
    rej=0;N=4000
    for _ in range(N):
      e=rng.standard_normal(101+q-1+50)
      if kind=='lognormal-skew': e=np.exp(e)-np.exp(.5)
      if kind=='AR.5':
        for i in range(1,len(e)): e[i]+=.5*e[i-1]
        e=e[50:]
      x=np.convolve(e,np.ones(q),'valid')[:101]
      rej+=mean_test(x)['p_value']<.05
    print('size',q,kind,rej/N)
# E: fuzz splits
bad=0;tot=0
for s in range(600):
  r=np.random.default_rng(s);n=80;d=list(map(int,np.cumsum(r.integers(1,10,n))))
  a=[None if r.random()<.05 else int(x+r.integers(0,60)) for x in d]
  ex=bool(r.integers(2))
  for f in purged_splits(d,a,train_size=15,validation_size=5,test_size=6,expanding=ex):
    tot+=1
    ok=all(a[i] is not None and a[i]<d[f.validation[0]] for i in f.train) and all(a[i] is not None and a[i]<d[f.test[0]] for i in f.validation)
    bad+=not ok
print('folds',tot,'leaky',bad)
# A: future mutation
from validate_regime_reproducibility import synthetic_bars
b=synthetic_bars(420,['ARM'])['SYN_ARM'].set_index('timestamp').close
cfg=ForecastConfig(step=40)
r1=forecast_records('x',b,cfg)
cut=b.index[330]; b2=b.copy(); k=b2.index>cut
b2[k]=b2[k]*np.exp(np.cumsum(np.random.default_rng(9).normal(0,.05,k.sum())))
r2=forecast_records('x',b2,cfg)
m=r1.origin<=cut; m2=r2.origin<=cut
print('future mutation: rows',m.sum(),'max diff',(r1[m].forecast.values-r2[m2].forecast.values).__abs__().max() if m.sum()==m2.sum() else 'n/a')
# evaluation_end
ts=b.index[300]; day=str(ts.tz_convert('America/New_York').date())
r3=forecast_records('x',b,ForecastConfig(step=1,horizons=(1,),evaluation_end=day),returns_too=False) if 0 else None
print('bar day',day,'timestamp',ts,'included with evaluation_end=day?', ts<=pd.Timestamp(day,tz=ts.tz))
# C: labels already elapsed
idx=pd.date_range('2025-03-11 13:30',periods=26,freq='15min',tz='UTC')
avail=pd.Series(idx+pd.Timedelta(minutes=31),index=idx)
close=pd.Series(np.exp(np.cumsum(np.random.default_rng(0).normal(0,.001,26)))*100,index=idx)
snap=pd.DataFrame({'snapshot_id':['a'],'ticker':'X','timeframe':'15Min','bar_timestamp':[idx[4]],'decision_at':[avail.iloc[4]]})
for h in (1,2):
  print(snapshot_labels(snap,close,avail,h,pd.Timestamp('2026-01-01',tz='UTC')).T.to_string()); print('label window market end',idx[4+h]+pd.Timedelta(minutes=15))
# late decision (revised bar)
snap.decision_at=pd.Timestamp('2025-06-01',tz='UTC')
print('late',snapshot_labels(snap,close,avail,1,pd.Timestamp('2026-01-01',tz='UTC')).iloc[0].to_dict())
