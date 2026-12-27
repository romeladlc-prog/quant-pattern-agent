import sys; sys.path[:0]=['/home/user/wt/v31']
import numpy as np,pandas as pd
from scipy import stats
import validate_forecasts_extended as v
from src.validation.forecast_evaluation import holm
# 1) p de Holm reconstruidos desde diferencia e IC publicados
days=pd.bdate_range('2016-01-04',periods=2693); 
orig=[i for i in range(504,2693,5) if days[min(i+20,2692)]<pd.Timestamp('2023-09-14')]; n=len(orig); terms=max(2,int(.4*n**(2/3))); q=stats.t.ppf(.995,terms); print('fechas aprox',n,'gl',terms)
def p(d,a,b): return 2*stats.t.sf(abs(d)/((b-a)/2/q),terms)
T={'GARCH1':(-.016,-.072,.040),'EGARCH1':(-.021,-.074,.031),'GARCH5':(-.043,-.098,.013),'GJR5':(-.038,-.099,.023),'GARCH10':(-.055,-.128,.018),'GJR10':(-.049,-.124,.026),'GARCH20':(-.091,-.232,.051),'GJR20':(-.078,-.199,.042)}
s=pd.Series({k:p(*x) for k,x in T.items()})
for m in(13,16):
    z=pd.concat([s,pd.Series(1.,index=[f'x{i}' for i in range(m-8)])]); print('familia',m,holm(z)[s.index].round(2).to_dict())
E=pd.Series({1:p(-.056,-.111,-.002),5:p(-.066,-.105,-.027),10:p(-.072,-.117,-.028),20:p(-.065,-.158,.028)}); print('EWMA',holm(E).round(4).to_dict())
# 2) filas sobrantes: 14 casos en dos activos
r=np.random.default_rng(1); A=[f'a{i}' for i in range(6)]; O=days[504::5].tz_localize('UTC'); R=[]
for h in(1,5,10,20):
  for m in('EWMA','HAR','GARCH','GJR-GARCH','EGARCH'):
    if m=='EGARCH' and h>1: continue
    x=pd.MultiIndex.from_product([O,A],names=['origin','asset']).to_frame(index=False); x['qlike']=r.gamma(1,1,len(x))-(.12 if m=='GARCH' else 0); R.append(x.assign(horizon=h,model=m))
L=pd.concat(R); L['target']='variance'; L['label_end']=L.origin+pd.to_timedelta(L.horizon*1.5,'D'); L['se']=0.; L['status']='ok'
extra=[]
for h in(5,10,20):
  for a,ix in(('a0',range(40,47)),('a1',range(40,47))):  # 7 fechas comunes: el peor caso posible con 14
    for i in ix: extra.append(dict(origin=O[i],asset=a,qlike=r.gamma(1,1),horizon=h,model='EGARCH',target='variance',label_end=O[i]+pd.Timedelta(days=30),se=0.,status='fallback'))
v.FAMILIES={'variance_vs_ewma':v.FAMILIES['variance_vs_ewma']}
d=[v.decide(v.compare(x,v.CONFIG),x).set_index(['horizon','model']) for x in(L,pd.concat([L,pd.DataFrame(extra)]))]
print(len(d[0]),len(d[1])); c=d[1].loc[d[0].index]; print('identicas:',c.equals(d[0])); print(d[1].drop(d[0].index)[['p_holm','reading','candidate']])
