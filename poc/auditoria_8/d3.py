import sys,warnings; sys.path[:0]=['/home/user/wt/n31']; warnings.simplefilter('ignore')
import numpy as np,pandas as pd
exec('\n'.join(open('/tmp/sci/p5.py').read().split('def series')[1].split('rows=[]')[0].join(['def series','']).splitlines()))
from src.patterns.quant_context import *
from src.patterns.engine import run_pattern_engine
cfg=QuantContextConfig(change_points=False,complexity=False); L=cfg.lag_bars
k=int(sys.argv[1]); b=series(k,700); q=build_quant_context(b,cfg); R=q.attrs['refit_positions']; fl={'hmm':0,'markov':0}; n=0
for x in R[1:]:
  n+=1
  for m in fl:
    # same bar (x-1), old parameters vs new parameters: lag at x-1+L is filtered with the new set
    i=x-1+L
    if i<len(b):
      a,c=q[f'{m}_p_high'].iloc[x-1],q[f'{m}_p_high_lag'].iloc[i]
      if np.isfinite(a) and np.isfinite(c): fl[m]+=int((a>=.5)!=(c>=.5))
run=run_pattern_engine('S','1Day',b,quant_config=cfg)
ev=[]
for r in run.results:
  if 'regime_transition' in r.pattern_name and r.state in('confirmed','invalidated') and r.first_detected_at is not None:
    s=r.confirmed_at if r.state=='confirmed' else r.invalidated_at
    if s!=r.timestamp: continue
    d=int(run.evidence.timestamp.searchsorted(r.first_detected_at)); ev.append((r.state,any(d<x<=r.bar_index for x in R)))
e=pd.Series(ev).value_counts().to_dict() if ev else {}
print('serie',k,'reajustes',n,'cambio de etiqueta de la misma barra',fl,'episodios (estado, cruza reajuste)',e)
