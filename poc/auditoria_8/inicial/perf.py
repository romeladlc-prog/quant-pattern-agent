import sys; sys.path.insert(0,sys.argv[1])
import time,numpy as np,pandas as pd
from tests.data_fixtures import *
ds=mc.sessions(pd.Timestamp('2022-01-03').date(),pd.Timestamp('2025-01-02').date())
st=np.concatenate([pd.date_range(f'{d} 04:00',f'{d} 20:00',freq='15min',inclusive='left',tz=mc.NY).tz_convert('UTC').values for d in ds])
r=raw_frame(pd.DatetimeIndex(st).tz_localize('UTC'),100+np.arange(len(st))*.001)
for tf in('15Min','4Hour'):
    t=time.perf_counter(); d=dataset(r,'2022-01-03','2025-01-03',tf); print(tf,len(d.bars),round(time.perf_counter()-t,1),'s')
