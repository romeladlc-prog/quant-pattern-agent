import sys; sys.path.insert(0,'/home/user/wt/pr31b')
import pandas as pd, tempfile, pathlib
from src.validation.data_freeze import *
i=dict(source='a',feed='iex',adjustment='raw',timeframe='1Day'); t=pathlib.Path(tempfile.mkdtemp())
x=pd.DataFrame({'close':[1.,2.]},index=pd.to_datetime(['2024-01-01','2024-01-02'],utc=True)); y=x.set_axis(pd.to_datetime(['2025-02-01','2025-02-02'],utc=True))
print('same id for different dates:',write_freeze(t,{'a':x},i)==write_freeze(t,{'a':y},i))
