"""Diagnosis only: Markov2 on QQQ, folds 1-4: label swap or different regimes? No prices printed."""
import sys; sys.path.insert(0,".")
import warnings; warnings.simplefilter("ignore")
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
import src.validation.regime_revalidation as rr
from src.features.statistical_features import calculate_statistical_features
from src.models.regime_models import fit_markov_regimes
from validate_regime_reproducibility import ASSETS, common_dates, load_csv
def prep(feed):
    data,_=load_csv(Path(f"C:/dev/quant/data/adj_{feed}"),ASSETS)
    f=calculate_statistical_features(common_dates(data)["QQQ"].reset_index(drop=True))
    return f,[c for c in rr.cut_plan(f.index,rr.RevalidationConfig()) if c["cut"]=="walk_forward"]
def one(a):
    feed,k,seed=a; f,cuts=prep(feed); c=cuts[k]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r=fit_markov_regimes(f.iloc[:c["train_stop"]],f.iloc[:cuts[min(k+1,len(cuts)-1)]["scope_stop"]],n_states=2,random_state=seed)
    res=r["result"]; p=dict(zip(res.model.param_names,map(float,res.params))); s=r["stats"]
    hv=int(max((0,1),key=lambda i:p[f"sigma2[{i}]"])); lab=int(s.volatility.idxmax())
    P=np.asarray(res.regime_transition[:,:,0]).T
    st=[{"mean":p[f"const[{i}]"],"sigma":p[f"sigma2[{i}]"]**.5,"stay":P[i,i],"rv20":float(s.loc[i,"volatility"]),"n":int(s.loc[i,"observations"])} for i in (0,1)]
    prob=r["probabilities"]
    return dict(feed=feed,fold=k,seed=seed,ll=float(res.llf),conv=r["converged"],hv=hv,lab=lab,st=st,params=np.asarray(res.params),p_lab=prob[f"state_{lab}"],p_sig=prob[f"state_{hv}"],end=f.index[c["train_stop"]-1],stop=c["train_stop"])
if __name__=="__main__":
    jobs=[(fd,k,sd) for fd in ("iex","sip") for k in (1,2,3,4) for sd in (42,45,1,2,3,4,5,6)]
    with ProcessPoolExecutor(6) as ex: R={(r["feed"],r["fold"],r["seed"]):r for r in ex.map(one,jobs)}
    for fd in ("iex","sip"):
        print("\n=====",fd)
        for k in (1,2,3,4):
            r=R[fd,k,42]; print(f"fold {k} fin_train={r['end'].date()} ll={r['ll']:.3f} conv={r['conv']} estado_sigma_alta={r['hv']} estado_etiquetado_alto={r['lab']} {'COINCIDE' if r['hv']==r['lab'] else 'ETIQUETA CRUZADA'}")
            for nm,i in (("sigma baja",1-r["hv"]),("sigma alta",r["hv"])):
                s=r["st"][i]; print(f"   {nm}: media%={s['mean']:.4f} sigma%={s['sigma']:.4f} permanencia={s['stay']:.4f} rv20_media={s['rv20']:.5f} n={s['n']}{' <- etiquetado alto' if i==r['lab'] else ''}")
            print("   semillas ll:",{sd:(round(R[fd,k,sd]['ll'],2),"ok" if R[fd,k,sd]['hv']==R[fd,k,sd]['lab'] else "cruz") for sd in (42,45,1,2,3,4,5,6)})
        f,cuts=prep(fd)
        from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
        for a,b in ((1,2),(2,3),(3,4)):
            x,y=R[fd,a,42],R[fd,b,42]; n=min(len(x["p_lab"]),cuts[a]["scope_stop"]); idx=x["p_lab"].index.intersection(y["p_lab"].index); idx=idx[idx<=f.index[cuts[a]["scope_stop"]-1]]
            def m(u,v):
                u,v=u.loc[idx],v.loc[idx]; return f"acuerdo={((u>=.5)==(v>=.5)).mean():.3f} kappa={rr.cohen_kappa(u,v):.3f} corr={u.corr(v):.3f} spearman={u.corr(v,method='spearman'):.3f}"
            print(f"folds {a}->{b} n={len(idx)}\n   etiqueta actual: {m(x['p_lab'],y['p_lab'])}\n   invirtiendo uno: {m(1-x['p_lab'],y['p_lab'])}\n   por sigma del modelo: {m(x['p_sig'],y['p_sig'])}")
            for tr,own,oth in ((a,x,y),(b,y,x)):
                t=f.iloc[:cuts[tr]["train_stop"]]["log_return"].dropna()*100
                print(f"   ll en datos del fold {tr}: propios {own['ll']:.2f}, con parametros del otro {MarkovRegression(t,k_regimes=2,trend='c',switching_variance=True).loglike(oth['params']):.2f}")
