"""Diagnostic (outside the repo): 4Hour/1Hour SIP bars twice, base and short_block accepted."""
import json, shutil, sys
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, ".")
from src.security import redact_secrets
D = Path("C:/dev/quant/data")
COLS = ["timestamp", "open", "high", "low", "close", "volume", "is_complete"]

def one(asset, tf):
    from src.data.alpaca_client import download_dataset
    from src.data.corporate_actions import adjust_as_of, download_actions
    ref = json.loads((D/"pat_sip"/tf/"metadata.json").read_text(encoding="utf-8"))[asset]
    start, end = ref["meta"]["start"][:10], ref["meta"]["end"][:10]
    ds = download_dataset(asset, start, end, tf, feed="sip")
    act = download_actions([asset], date.fromisoformat(start), date.fromisoformat(end))
    assert len(act) < 900, "corporate actions may be cut"
    adj = adjust_as_of(ds, act.loc[act.type.ne("cash_dividend")], ds.bars.available_at.iloc[-1])
    largest = float(np.log(adj.bars.close).diff().abs().max())
    assert largest <= 0.64, "unadjusted split"
    return asset, tf, adj.bars, dict(start=start, end=end, bars=len(adj.bars), same_raw_hash=ds.meta.content_hash == ref["raw_hash"],
        same_content_hash=adj.meta.content_hash == ref["meta"]["content_hash"], flags=adj.bars.quality_flag.value_counts().to_dict())

if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(a, t) for t in ("4Hour", "1Hour") for a in ("ARM", "NVDA", "AMD", "AVGO", "QQQ")]
    outs = {n: D/n for n in ("blocks_base", "blocks_short", "blocks_flags")}
    assert not any(p.exists() for p in outs.values()), "output exists"
    try:
        with ThreadPoolExecutor(3) as ex: res = list(ex.map(lambda j: one(*j), jobs))
    except Exception as e:
        raise SystemExit("FAIL: " + redact_secrets(f"{type(e).__name__}: {e}")) from None
    for n in ("blocks_base", "blocks_short"): shutil.copytree(D/"pat_sip"/"1Day", outs[n]/"1Day")
    info = {}
    for a, t, b, m in res:
        for p in outs.values(): (p/t).mkdir(parents=True, exist_ok=True)
        b[COLS].to_csv(outs["blocks_base"]/t/f"{a}.csv", index=False)
        s = b[COLS].copy(); s["is_complete"] = b.is_complete | b.quality_flag.eq("short_block")
        s.to_csv(outs["blocks_short"]/t/f"{a}.csv", index=False)
        b[["timestamp", "open_time", "close_time", "quality_flag"]].to_csv(outs["blocks_flags"]/t/f"{a}.csv", index=False)
        old = (D/"pat_sip"/t/f"{a}.csv").read_bytes(); new = (outs["blocks_base"]/t/f"{a}.csv").read_bytes()
        m.update(identical_to_pat_sip=old == new, complete_base=int(b.is_complete.sum()), complete_short=int(s.is_complete.sum()))
        info[f"{t}/{a}"] = m; print(t, a, m)
    (outs["blocks_flags"]/"info.json").write_text(json.dumps(info, indent=1))
