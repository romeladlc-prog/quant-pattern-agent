"""Read-only report over results/ac06_2_sip; writes tables only to logs/ac06_2_report."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "C:/dev/quant/worktrees/pr31-56ada98")
import validate_forecasts_extended as V
R = Path(sys.argv[1]); O = Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 250, "display.max_columns", 50, "display.max_rows", 500)
g = lambda x: f"{x:.4g}"
p = json.loads((R/"protocol.json").read_text()); m = json.loads((R/"run_metadata.json").read_text())
print("protocol_id", p["protocol_id"], m["protocol_id"] == p["protocol_id"], "seg", m["seconds"], "commit", p["git_commit"])
print("usados", len(p["assets"]), list(p["assets"]), "excluidos", p["excluded"])
print("sesiones", {(a["rows"], a["first"], a["last"]) for a in p["assets"].values()})
L = pd.read_csv(R/"forecasts.csv", parse_dates=["origin", "label_end"])
print("filas", len(L), "label_end max", L.label_end.max(), "posteriores", int((L.label_end >= pd.Timestamp("2026-09-19", tz="UTC")).sum()),
      "origen", L.origin.min(), L.origin.max())
D = pd.read_csv(R/"decisions.csv"); print("\nDECISIONS", len(D), "candidatos", int(D.candidate.sum())); print(D.to_csv(index=False, float_format="%.5g"))
T = pd.read_csv(R/"comparisons.csv"); A = T[T.scope.eq("ALL")]
print("FECHAS"); print(A.groupby(["period", "target", "horizon"])[["dates", "independent_dates", "cells"]].agg(["min", "max"]).to_string())
ic = A[["period", "family", "horizon", "model", "mean_diff", "ci_low", "ci_high", "p_value", "p_holm", "skewness", "reading"]]
ic.to_csv(O/"ic99_agregado.csv", index=False)
print("\nIC99", len(ic)); print(ic.to_csv(index=False, float_format="%.4g"))
print("lecturas agregadas"); print(A.groupby(["period", "reading"]).size())
print("lecturas por activo"); print(T[T.scope.ne("ALL")].groupby(["period", "reading"]).size())
S = pd.read_csv(R/"scores.csv"); print("\nSCORES"); print(S[S.target.ne("return")][["target", "horizon", "model", "common_cells", "flagged", "qlike", "rmse_vol", "mae_vol", "actual_over_forecast"]].to_csv(index=False, float_format="%.5g"))
print(S[S.target.eq("return")][["horizon", "model", "common_cells", "flagged", "rmse", "mae", "bias"]].to_csv(index=False, float_format="%.5g"))
print("ESTADOS"); print(L.groupby(["target", "status"]).size())
B = L[L.status.isin(["fallback", "fit_failed"])]
f = B.groupby(["target", "model", "horizon", "status", "asset"]).size().rename("n").reset_index(); f.to_csv(O/"fallback_por_activo.csv", index=False)
print("\nFALLBACK modelo/horizonte"); print(f.groupby(["target", "model", "horizon", "status"]).n.agg(["sum", "count"]).to_string())
for k, x in B.groupby(["target", "model", "horizon"]):
    print(k, "| activos", x.asset.value_counts().to_dict(), "| fechas", x.origin.dt.date.astype(str).value_counts().head(5).to_dict(), "| años", x.origin.dt.year.value_counts().sort_index().to_dict())
nf = L[L.forecast.isna()]; print("sin pronostico", nf.groupby(["target", "model", "horizon"]).size().to_dict())
# dates behind the skewness
sk = T[T.reading.eq("skewed_indication")]
print("\nSKEWED total", len(sk)); print(sk.groupby([sk.scope.eq("ALL").map({True: "agregado", False: "activo"}), "period", "family"]).size())
rec = pd.Timestamp(V.RECENT, tz="UTC"); a, b = (pd.Timestamp(d, tz="UTC") for d in V.STRESS)
P = {"unseen": L[L.label_end < rec], "recent": L[L.origin >= rec]}; c = P["unseen"]
P["unseen_without_stress"] = c[(c.label_end < a) | (c.origin >= b + pd.Timedelta(days=1))]
rows = []
for r in sk.itertuples():
    t, ref, loss, _ = V.FAMILIES[r.family]; x = P[r.period]; x = x[x.target.eq(t) & x.horizon.eq(r.horizon) & x.model.isin([r.model, ref])]
    w = x.pivot(index=["origin", "asset"], columns="model", values=loss); d = (w[r.model]-w[ref]).dropna().unstack("asset")
    s = d.dropna().mean(axis=1) if r.scope == "ALL" else d[r.scope].dropna()
    assert np.isclose(s.mean(), r.mean_diff, rtol=1e-6, atol=1e-12)
    z = (s-s.mean())**3; top = z.abs().nlargest(3).index
    rows.append(dict(period=r.period, family=r.family, scope=r.scope, model=r.model, horizon=r.horizon, mean_diff=r.mean_diff, skewness=r.skewness,
        skew_sin_3=float(s.drop(top).skew()), fechas=" ".join(str(i.date()) for i in top), cuota=float(z[top].abs().sum()/z.abs().sum())))
K = pd.DataFrame(rows); K.to_csv(O/"skewed_fechas.csv", index=False)
if len(K):
    print(K[K.scope.eq("ALL")].to_csv(index=False, float_format="%.3g"))
    print("fechas mas repetidas", K.fechas.str.split().explode().value_counts().head(20).to_dict())
    print(K[K.scope.ne("ALL")].groupby(["period", "family", "model", "horizon"]).scope.agg(["count", " ".join]).to_string())
