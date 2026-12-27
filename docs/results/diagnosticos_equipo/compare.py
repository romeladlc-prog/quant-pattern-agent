"""Compare pattern events of the first run with the adjusted runs. Aggregates only."""
import sys

import numpy as np
import pandas as pd

BASE = sys.argv[1]
KEY = ["ticker", "timeframe", "pattern", "direction", "subtype", "first_detected_at"]
SPLIT = {"NVDA": "2024-06-10", "AVGO": "2024-07-15"}
pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 300)


def load(path):
    d = pd.read_csv(path)
    for c in ("first_detected_at", "confirmed_at", "invalidated_at", "expired_at", "level_asof_timestamp"):
        d[c] = pd.to_datetime(d[c], utc=True, format="mixed")
    d["subtype"] = d.subtype.fillna("")
    assert not d.duplicated(KEY).any(), path
    return d


def compare(a, b):
    m = a.merge(b, on=KEY, how="outer", suffixes=("_a", "_b"), indicator=True)
    both = m._merge.eq("both")
    core, detail = pd.Series(False, m.index), pd.Series(False, m.index)
    for c in [c for c in a.columns if c not in KEY and c != "scenario"]:
        x, y = m[c + "_a"], m[c + "_b"]
        if pd.api.types.is_bool_dtype(a[c]) or not pd.api.types.is_numeric_dtype(a[c]):
            d = ~((x == y) | (x.isna() & y.isna()))
        else:
            d = ~pd.Series(np.isclose(x.astype(float), y.astype(float), rtol=1e-9, atol=1e-9, equal_nan=True), m.index)
        if c in ("state", "confirmed_at", "invalidated_at", "expired_at", "bars_active", "is_open", "reached_developing"):
            core |= d
        else:
            detail |= d
    m["result"] = np.where(m._merge.eq("left_only"), "desaparece", np.where(m._merge.eq("right_only"), "aparece",
                  np.where(core, "cambia_trayectoria", np.where(detail, "cambia_score_o_evidencia", "igual"))))
    assert (both | ~m.result.str.startswith("cambia")).all()
    return m


def show(name, m):
    t = pd.crosstab([m.ticker, m.timeframe], m.result, margins=True, margins_name="TOTAL")
    print(f"\n== {name}\n{t.to_string()}")


first = load("C:/dev/quant/worktrees/pr4-875b66b/phase7_results/pattern_events.csv")
iex = load("C:/dev/quant/results/patterns_iex/pattern_events.csv")
sip = load("C:/dev/quant/results/patterns_sip/pattern_events.csv")
att = pd.read_csv(BASE + "/attrib_events.csv")
att.to_csv(BASE + "/_tmp.csv", index=False)
att = load_att = pd.read_csv(BASE + "/_tmp.csv")
for n, d in (("primera", first), ("iex", iex), ("sip", sip)):
    print(n, len(d), "abiertos", int(d.is_open.sum()), d.groupby(["timeframe"]).size().to_dict())
main = compare(first, iex)
show("primera (iex sin ajustar) -> iex ajustado", main)
flags = {}
for sc in ("base", "split", "breadth", "intraday"):
    part = att[att.scenario.eq(sc)]
    part.drop(columns="scenario").to_csv(BASE + f"/_{sc}.csv", index=False)
    d = load(BASE + f"/_{sc}.csv")
    runs = set(zip(d.ticker, d.timeframe))
    ref = first[[k in runs for k in zip(first.ticker, first.timeframe)]]
    c = compare(ref, d)
    show(f"primera -> solo {sc}", c)
    flags[sc] = set(map(tuple, c.loc[c.result.ne("igual"), KEY].astype(str).values))
changed = main[main.result.ne("igual")].copy()
keys = [tuple(k) for k in changed[KEY].astype(str).values]
changed["causa"] = ["+".join(s for s in ("split", "breadth", "intraday") if k in flags[s]) or "sin_atribuir" for k in keys]
print("\n== causa que por si sola cambia el mismo evento")
print(pd.crosstab([changed.ticker, changed.timeframe, changed.result], changed.causa, margins=True).to_string())
print("\n== NVDA/AVGO 1Day: posicion respecto al split (dias naturales)")
z = main[main.timeframe.eq("1Day") & main.ticker.isin(SPLIT)].copy()
gap = (z.first_detected_at - z.ticker.map(SPLIT).pipe(pd.to_datetime, utc=True)).dt.days
z["zona"] = pd.cut(gap, [-9999, -31, -1, 30, 90, 365, 9999],
                   labels=["antes >30d", "30d antes", "0-30d", "31-90d", "91-365d", ">365d"])
print(pd.crosstab([z.ticker, z.zona], z.result, margins=True).to_string())
print("\n== patron, cambios en NVDA/AVGO 1Day")
print(pd.crosstab(z.pattern, z.result).to_string())
print("\n== fechas de cambios fuera de NVDA/AVGO 1Day")
o = changed[~(changed.timeframe.eq("1Day") & changed.ticker.isin(SPLIT))]
print(o.groupby(["ticker", "timeframe", "result", "causa"]).first_detected_at.agg(["size", "min", "max"]).to_string())
show("iex ajustado -> sip ajustado", compare(iex, sip))
