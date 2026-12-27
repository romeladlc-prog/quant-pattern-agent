import sys, re, io, contextlib
sys.argv=["compare.py", r"C:/Users/PC/AppData/Local/Temp/claude/s/030367751169/scratchpad"]
g={}
with contextlib.redirect_stdout(io.StringIO()): exec(open(sys.argv[1]+"/compare.py",encoding="utf-8").read(),g)
pd,np,KEY,SPLIT=g["pd"],g["np"],g["KEY"],g["SPLIT"]
def cols(m,label):
    m=m[m.result.eq("cambia_score_o_evidencia")].copy(); out={}
    base=[c[:-2] for c in m if c.endswith("_a")]
    for c in base:
        x,y=m[c+"_a"],m[c+"_b"]
        if pd.api.types.is_numeric_dtype(x) and not pd.api.types.is_bool_dtype(x): d=~np.isclose(x.astype(float),y.astype(float),rtol=1e-9,atol=1e-9,equal_nan=True)
        else: d=~((x==y)|(x.isna()&y.isna()))
        m["d_"+c]=d; out[c]=int(d.sum())
    print("\n",label,"n",len(m),{k:v for k,v in out.items() if v})
    sc=[c for c in m if c.startswith("d_score")]; m["puntua"]=m[sc].any(axis=1); return m
main=g["main"]
m=cols(main[main.timeframe.eq("1Day")&main.ticker.isin(SPLIT)],"NVDA/AVGO 1Day")
pre=m.first_detected_at<pd.to_datetime(m.ticker.map(SPLIT),utc=True)
print("cambia alguna puntuacion: antes",int((pre&m.puntua).sum()),"de",int(pre.sum()),"| despues",int((~pre&m.puntua).sum()),"de",int((~pre).sum()))
txt=lambda v:re.sub(r"-?\d+(\.\d+)?(e[-+]?\d+)?","#",str(v))
only=m[pre&~m.puntua]; t=[c for c in ("key_evidence_for","key_evidence_against","final_evidence_for","final_evidence_against","details","regime","volatility")]
print("antes, sin cambio de puntuacion: columnas",{c:int(only["d_"+c].sum()) for c in t},"| iguales al quitar numeros",int(sum(all(txt(r[c+"_a"])==txt(r[c+"_b"]) for c in t) for _,r in only.iterrows())),"de",len(only))
def dd(a,b): return (pd.crosstab([a.ticker],a.result))
o=main[~(main.timeframe.eq("1Day")&main.ticker.isin(SPLIT))]; k=cols(o,"resto"); print(k.groupby(["ticker","timeframe"]).puntua.agg(["sum","size"]).to_string())
z=cols(g["compare"](g["iex"],g["sip"]),"iex->sip"); print("puntuacion distinta",int(z.puntua.sum()),"de",len(z), "max",float((z.score_max_a-z.score_max_b).abs().max()),"mediana",float((z.score_max_a-z.score_max_b).abs().median()))
for w in ("m",): print("NVDA/AVGO |score_max| dif mediana/max despues",float((m[~pre].score_max_a-m[~pre].score_max_b).abs().median()),float((m[~pre].score_max_a-m[~pre].score_max_b).abs().max()))
r=lambda f:pd.read_csv(f).groupby("ticker").size().to_dict()
