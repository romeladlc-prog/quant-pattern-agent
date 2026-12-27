import sys; sys.path.insert(0,'/home/user/wt/n31')
import pandas as pd,numpy as np,tempfile,pathlib
from src.validation.data_freeze import *
f=pd.DataFrame({'close':[1.,2.],'s':['NA','001'],'e':['','x'],'n':[None,'a']})
for i in (pd.date_range('2024',periods=2),pd.Index([1,2]),pd.RangeIndex(2,name='x')):
  try: write_freeze(pathlib.Path(tempfile.mkdtemp()),{'a':f.set_index(i)},{'source':'t','feed':'t','adjustment':'t','timeframe':'t'}); print('ACCEPTED',i)
  except FreezeError as e: print('refused',e)
d=pathlib.Path(tempfile.mkdtemp()); k=write_freeze(d,{'a':f},{'source':'t','feed':'t','adjustment':'t','timeframe':'t'}); print(read_freeze(d,k)[0]['a'].to_dict('list'))
