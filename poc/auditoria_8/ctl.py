# Control: recuentos en datos simulados. (a) cuanto varia la relacion solo por azar; (b) si el metodo ve figuras plantadas
import sys; sys.path[:0]=['/home/user/wt/v37/poc/chart_patterns','/home/user/wt/v37']
import numpy as np,pandas as pd,warnings; warnings.simplefilter('ignore')
from concurrent.futures import ProcessPoolExecutor
from run_real import shuffled
from synth import random_walk,shaped,TEMPLATES
from causal_geometry import scan
from evaluate import episodes
def cnt(b): return len(episodes([(f.family,f.start,f.closed,f.closed) for f in scan(b) if f.state=='confirmed']))
def rw(s):
    r=np.random.default_rng(s); b=random_walk(r,1006).bars; return cnt(b),[cnt(shuffled(b,r)) for _ in range(3)]
def planted(s):
    r=np.random.default_rng(s); out=[]; last=100.
    # 10 figuras seguidas, unas 1300 barras
    for k in r.permutation(list(TEMPLATES))[:10]:
        b=shaped(k,r).bars.copy(); m=last/b.open.iloc[0]
        for c in('open','high','low','close'): b[c]*=m
        last=b.close.iloc[-1]; out.append(b)
    b=pd.concat(out,ignore_index=True); return cnt(b),[cnt(shuffled(b,r)) for _ in range(3)]
if __name__=='__main__':
  with ProcessPoolExecutor(4) as p:
    for n,f,N in(('paseo',rw,48),('plantadas',planted,12)):
        R=list(p.map(f,range(N))); a=np.array([x for x,_ in R]); s=np.array([np.mean(y) for _,y in R])
        rt=[a[i:i+12].sum()/s[i:i+12].sum() for i in range(0,N,12)]
        g=np.random.default_rng(0); bs=[(lambda i:a[i].sum()/s[i].sum())(g.integers(0,N,12)) for _ in range(2000)]
        print(n,'relacion por grupos de 12',np.round(rt,2),'IC95 con 12 activos',np.round(np.percentile(bs,[2.5,97.5]),2),flush=True)
