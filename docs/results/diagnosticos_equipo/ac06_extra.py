import sys; sys.path.insert(0, "C:/dev/quant/worktrees/pr31-56ada98")
import numpy as np, pandas as pd, validate_forecasts_extended as V
from src.validation.forecast_evaluation import holm
R="C:/dev/quant/results/ac06_2_sip/"
T=pd.read_csv(R+"comparisons.csv"); D=pd.read_csv(R+"decisions.csv")
L=pd.read_csv(R+"forecasts.csv",parse_dates=["origin","label_end"])
x=L[L.target.eq("variance")&L.model.eq("EGARCH")&L.horizon.gt(1)]
print("filas EGARCH h>1",len(x),x.groupby("asset").origin.nunique().to_dict(),x.status.unique(),x.note.unique()[:3], x.origin.min(),x.origin.max())
e=T.model.eq("EGARCH")&T.horizon.gt(1)
print(T[e][["period","scope","horizon","dates","p_value","p_holm","reading"]].to_string(index=False))
K=T[~e].copy(); K["g"]=K.scope.eq("ALL")
K["p2"]=K.groupby(["period","family","g"],group_keys=False).p_value.apply(holm)
print("agregado: max dif p_holm",np.nanmax((K.p2-K.p_holm)[K.g].abs()),"| por activo:",np.nanmax((K.p2-K.p_holm)[~K.g].abs()))
def rd(r): return "insufficient_sample" if r.independent_dates<30 else "lower" if r.p2<.01 and r.mean_diff<0 else "higher" if r.p2<.01 and r.mean_diff>0 else "none"
z=K[~K.g]; z=z.assign(r2=z.apply(rd,axis=1)); print("lecturas por activo sin las filas extra",z.groupby(["period","r2"]).size().to_dict())
# rerun of the pre-set rule without the extra rows, from the saved forecasts
L2=L[~(L.model.eq("EGARCH")&L.horizon.gt(1))]
t2=V.compare(L2,V.CONFIG); d2=V.decide(t2,L2); k=["family","target","horizon","model"]
m=D.merge(d2,on=k,suffixes=("","_2")); print("filas sin extra",len(d2),"candidatos",d2[d2.candidate][k].values.tolist())
num=[c for c in D if c not in k+["reading","candidate"]]
print("max dif numerica",np.nanmax((m[num].to_numpy(float)-m[[c+"_2" for c in num]].to_numpy(float)).__abs__()),"lecturas iguales",(m.reading==m.reading_2).all(),"candidatos iguales",(m.candidate==m.candidate_2).all())
print("\ndecisions_33"); print(d2.to_csv(index=False,float_format="%.4g"))
B=L[L.status.isin(["fallback","fit_failed"])&L.target.eq("variance")]
print(B.groupby(["model","horizon",B.origin.dt.to_period("Q").astype(str)]).size().to_string())
print("por periodo",B.assign(rec=B.label_end>=pd.Timestamp("2023-09-14",tz="UTC")).groupby(["model","horizon","rec"]).size().to_dict())
s=T[T.reading.eq("skewed_indication")]; print(s[["period","scope","model","horizon","mean_diff","skewness"]].to_string())
