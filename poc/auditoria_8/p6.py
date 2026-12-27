import sys; sys.path.insert(0,'/home/user/wt/pr5')
import numpy as np,pandas as pd
from src.validation.regime_revalidation import *
def F(ll,par,p=None): return Fit({**{k:None for k in FIT_COLUMNS},'status':'converged','final_regime':1,'train_loglik':ll},pd.Series([.1,.9]) if p is None else p,np.array(par))
print('nan params ->',reproducibility_row([F(-1.,[1,2]),F(-1.,[np.nan,2])])['reproducible'])
print('different n params ->',reproducibility_row([F(-1.,[1,2]),F(-1.,[1,2,3])])['reproducible'])
print('nan loglik in 3rd ->',reproducibility_row([F(-1.,[1.]),F(-1.,[1.]),F(np.nan,[1.])])['reproducible'])
print('single repeat ->',reproducibility_row([F(-1.,[1.])])['reproducible'])
