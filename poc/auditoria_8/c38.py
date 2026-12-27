import sys; sys.path[:0]=['/home/user/wt/v38','/home/user/wt/v38/tests']
import numpy as np,warnings; warnings.simplefilter('ignore')
from datetime import date
import validate_corporate_actions as k
from src.data.corporate_actions import adjust_as_of,normalize_actions
from src.data import market_calendar as mc
from test_validate_corporate_actions import provider
from tests.data_fixtures import LATE,daily_raw,dataset
# Sensibilidad con precios simulados: el proveedor omite UN dividendo o yerra un 2 %
S='2023-01-03';E='2024-12-31'; D=mc.sessions(date(2023,1,3),date(2024,12,31)); n=len(D); r=np.random.default_rng(0)
def ser(p0,p1,vol): return np.round(np.exp(np.linspace(np.log(p0),np.log(p1),n)+np.r_[0,np.cumsum(r.normal(0,vol,n-1))]*.3),2)
ex=[date(2023,3,7),date(2023,6,7),date(2023,9,6),date(2023,12,5),date(2024,3,5),date(2024,6,11),date(2024,9,12),date(2024,12,5)]
def acts(d,split=None):
    a={"cash_dividends":[{"symbol":"T","ex_date":str(x),"process_date":str(x),"rate":float(v)} for x,v in zip(ex,d)]}
    if split: a["forward_splits"]=[{"symbol":"T","ex_date":"2024-06-10","process_date":"2024-06-10","new_rate":split,"old_rate":1}]
    return normalize_actions(a,LATE)
for name,p0,p1,div,sp in(('tipo NVDA',145,1300,.04,10),('tipo KO',60,65,.47,None),('tipo SPY',380,590,1.7,None)):
    c=ser(p0,p1,.012); dv=[div]*8
    if sp:
        cut=next(i for i,x in enumerate(D) if x>=date(2024,6,10)); c=c.copy(); c[cut:]=np.round(c[cut:]/sp,2); dv=[div]*5+[div/4]*3
    raw=dataset(daily_raw(S,E,close=c),S,'2025-01-01'); ours=adjust_as_of(raw,acts(dv,sp),LATE,dividends=True)
    det={'omitido':0,'2%':0}; days=sorted(set(ex)|({date(2024,6,10)} if sp else set()))
    for i in range(8):
        for lab,f in(('omitido',0),('2%',1.02)):
            q=list(dv); q[i]*=f
            a=acts(q,sp); a=a.loc[~(a.type.eq('cash_dividend')&a.cash.eq(0))]
            res=k.compare_adjustment(raw,provider(adjust_as_of(raw,a,LATE,dividends=True)),ours,days); det[lab]+=str(ex[i]) in res['ex_dates_outside_rounding']
    base=k.compare_adjustment(raw,provider(ours),ours,days)
    print(name,'detecta de 8:',det,{a:b for a,b in base.items()})
