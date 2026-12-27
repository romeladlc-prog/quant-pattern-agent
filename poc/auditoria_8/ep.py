import sys,warnings; root=sys.argv[1]; sys.path.insert(0,root); warnings.simplefilter('ignore')
import numpy as np,pandas as pd
src=open('/tmp/sci/p5.py').read(); s=src[src.index('def series'):src.index('rows=[]')]; exec(s)
from src.patterns.engine import run_pattern_engine,episode_table
T=pd.concat([episode_table(run_pattern_engine('S%d'%k,'1Day',series(k,420)).results) for k in range(2)]); T.to_pickle(sys.argv[2]); print(root,len(T),T.get('crosses_refit',pd.Series(dtype=float)).sum())
