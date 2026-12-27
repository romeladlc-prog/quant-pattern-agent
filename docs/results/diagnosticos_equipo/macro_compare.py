"""Compare macro / control / previous pattern events. Aggregates only."""
import contextlib, io, sys
from pathlib import Path
BASE = "C:/Users/PC/AppData/Local/Temp/claude/s/030367751169/scratchpad"
src = open(BASE + "/compare.py", encoding="utf-8").read().split("\nfirst = load(")[0]
sys.argv = ["x", BASE]
g = {}
exec(src, g)
pd, np, load, compare, show, KEY = (g[k] for k in ("pd", "np", "load", "compare", "show", "KEY"))
R = "C:/dev/quant/results/"
for d in ("patterns_sip_macro_fred", "patterns_sip_control_536bdd5"):
    print("\n=====", d)
    print((Path(R) / d / "validation.log").read_text(encoding="utf-8", errors="replace")[-6000:])
prev = load(R + "patterns_sip/pattern_events.csv")
mac = load(R + "patterns_sip_macro_fred/pattern_events.csv")
ctl = load(R + "patterns_sip_control_536bdd5/pattern_events.csv")
print("totales prev/control/macro", len(prev), len(ctl), len(mac), "columnas nuevas", set(ctl) - set(prev), "perdidas", set(prev) - set(ctl))
c = ctl.drop(columns="crosses_refit")
print("control identico a patterns_sip salvo crosses_refit:", prev.sort_values(KEY).reset_index(drop=True).equals(c[prev.columns].sort_values(KEY).reset_index(drop=True)))
show("patterns_sip -> control sin macro", compare(prev, c))
m = compare(ctl, mac)
show("control -> con macro", m)
print(pd.crosstab([m.pattern], m.result).to_string())
base = [x[:-2] for x in m if x.endswith("_a")]
b = m[m._merge.eq("both")]
cnt = {}
for k in base:
    x, y = b[k + "_a"], b[k + "_b"]
    if pd.api.types.is_numeric_dtype(x) and not pd.api.types.is_bool_dtype(x):
        d = ~np.isclose(x.astype(float), y.astype(float), rtol=1e-9, atol=1e-9, equal_nan=True)
    else:
        d = ~((x == y) | (x.isna() & y.isna()))
    if d.any(): cnt[k] = int(d.sum())
print("columnas que cambian", cnt)
d = (b.score_max_a - b.score_max_b).abs(); print("score_max distinta", int((d > 1e-9).sum()), "mediana", float(d[d > 1e-9].median()), "max", float(d.max()))
for n, e in (("control", ctl), ("macro", mac)):
    e["conf"] = e.confirmed_at.notna()
    print(f"\n== crosses_refit {n}: todos {int(e.crosses_refit.sum())}/{len(e)}")
    t = e[e.pattern.str.contains("regime_transition") & e.conf]
    print(t.groupby(["ticker", "timeframe", "pattern"]).crosses_refit.agg(["sum", "size"]).unstack(fill_value=0).to_string()); print("transiciones confirmadas", int(t.crosses_refit.sum()), "de", len(t))
from dotenv import dotenv_values
v = dotenv_values("C:/dev/quant/quant-pattern-agent/.env")
keys = {n: (v.get(n) or "").strip() for n in ("FRED_API_KEY", "ALPACA_API_KEY", "ALPACA_SECRET_KEY")}
n, hits = 0, []
for root in ("C:/dev/quant/logs", "C:/dev/quant/results"):
    for p in Path(root).rglob("*"):
        if p.is_file():
            n += 1; raw = p.read_bytes()
            hits += [(k, str(p)) for k, x in keys.items() if x and (x.encode() in raw or x.encode("utf-16-le") in raw)]
print("\narchivos revisados", n, "claves encontradas", hits)
