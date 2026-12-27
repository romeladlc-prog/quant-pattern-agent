import sys,tempfile,pathlib
sys.path.insert(0,'/tmp/qa/pr31')
import pandas as pd
from src.validation.data_freeze import *
root=pathlib.Path(tempfile.mkdtemp()); info=dict(source='s',feed='sip',adjustment='raw',timeframe='1Day')
ix=pd.date_range('2025-01-02',periods=3,tz='UTC',name='timestamp')
a=pd.DataFrame({'close':[1.,2,3]},index=ix); b=pd.DataFrame({'close':[1.,2,3]},index=ix+pd.Timedelta(days=400))
i,j=write_freeze(root,{'A':a},info),write_freeze(root,{'A':b},info)
print('index frames -> same id?',i==j, read_freeze(root,i)[0]['A'].columns.tolist())
f=write_freeze(root,{'A':a.reset_index()},{**info,'ingested_at':'x'}); (root/f/'acquisition.json').write_bytes(b'{}'); read_freeze(root,f); print('acquisition tamper undetected')
s=pd.DataFrame({'symbol':['NA','T'],'n':['001','2']}); k=write_freeze(root,{'s':s},info); print(read_freeze(root,k)[0]['s'].to_dict('list'))
