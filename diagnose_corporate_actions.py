import json, sys, warnings
from datetime import date, timedelta
sys.path.insert(0, ".")
import numpy as np
import validate_corporate_actions as v
from src.data.corporate_actions import download_actions
out = {}
acts = download_actions(["VIAC", "PARA", "PSKY", "FB", "META", "METV"], v.START, v.LAST_DAY)
out["identity"] = [[r.type, r.symbol, r.new_symbol, str(r.ex_date)] for r in acts.itertuples()
                   if r.type not in ("cash_dividend", "forward_split", "reverse_split")]
def near(a, b):
    c = a.index.intersection(b.index)
    return {"n_a": len(a), "n_b": len(b), "common": len(c), "equal": int(np.isclose(a[c], b[c], rtol=0, atol=1e-9).sum())}
def closes(*a, **k):
    try: return v._closes(v.bars(*a, **k))
    except Exception as e: return type(e).__name__
s, e = date(2022, 1, 18), date(2022, 3, 18)
ref = closes("VIAC", s, e, asof="2022-02-16")
for name, sym, asof in (("PARA_today", "PARA", None), ("PSKY_today", "PSKY", None), ("PARA_asof_2022-03", "PARA", "2022-03-18"),
                        ("PARA_literal", "PARA", "-"), ("VIAC_literal", "VIAC", "-")):
    x = closes(sym, s, e, asof=asof)
    out[name + "_vs_VIAC_asof"] = x if isinstance(x, str) or isinstance(ref, str) else near(x, ref)
s, e = date(2021, 6, 1), date(2022, 7, 29)
m, l, f = closes("META", s, e), closes("META", s, e, asof="-"), closes("FB", s, e, asof="-")
out["META_literal_vs_mapped"], out["FB_literal_vs_mapped"] = near(l, m), near(f, m)
c = l.index.intersection(m.index); same = np.isclose(l[c], m[c], rtol=0, atol=1e-9)
out["META_literal_equal_from"] = str(min((d for d, k in zip(c, same) if k), default=None))
out["META_literal_last_day_different"] = str(max((d for d, k in zip(c, same) if not k), default=None))
d = sorted(l.index); out["META_literal_gaps"] = [[str(a), str(b)] for a, b in zip(d, d[1:]) if (b - a).days > 5]
for sym, ex in (("QQQ", date(2022, 9, 19)), ("SPY", date(2026, 3, 20))):
    s, e = ex - timedelta(days=20), ex + timedelta(days=20)
    raw, prov = v._closes(v.bars(sym, s, e)), v._closes(v.bars(sym, s, e, "dividend"))
    k = prov / raw; step = k[k.index < ex].median() / k[k.index >= ex].median()
    rows = download_actions([sym], s, e); rows = rows[(rows.ex_date == ex) & (rows.type == "cash_dividend")]
    prev = raw[raw.index < ex].iloc[-1]; implied = (1 - step) * prev
    out[f"{sym}_{ex}"] = {"rows": len(rows), "process_dates": [str(x) for x in rows.process_date],
        "amounts_equal": bool(rows.cash.nunique() == 1),
        "implied_over_one": round(float(implied / rows.cash.iloc[0]), 4), "implied_over_sum": round(float(implied / rows.cash.sum()), 4)}
print(json.dumps(out, indent=1))
