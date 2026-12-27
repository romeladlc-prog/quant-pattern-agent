import sys; sys.path.insert(0,sys.argv[1])
import pandas as pd
from src.patterns.evidence import build_evidence,attach_timeframe
from tests.data_fixtures import *
days=pd.bdate_range("2025-03-03","2025-03-14").strftime("%Y-%m-%d")
def hrs(d):
    s=pd.date_range(f"{d} 04:00",f"{d} 20:00",freq="h",inclusive="left",tz=mc.NY).tz_convert("UTC"); return raw_frame(s,100+np.arange(len(s)))
h=dataset(pd.concat([hrs(d) for d in days]),"2025-03-03","2025-03-15","4Hour",session="extended").bars
d=dataset(daily_raw("2025-03-03","2025-03-14"),"2025-03-03","2025-03-15").bars
for label,x in (("extended 4H",h),("regular 1H",dataset(pd.concat([quarter_hours(q) for q in days]),"2025-03-03","2025-03-15","1Hour").bars)):
    p=build_evidence(x,"4Hour" if '4H' in label else "1Hour").frame
    j=attach_timeframe(p,build_evidence(d,"1Day",light=True).frame,"1Day").dropna(subset=["d1_close_time"])
    print(label,"filas",len(p),"horas cierre",sorted(set(p.close_time.dt.tz_convert(mc.NY).dt.strftime('%H:%M'))),"usa diaria del mismo dia:",int((j.d1_close_time.dt.date==j.close_time.dt.date).sum()))
