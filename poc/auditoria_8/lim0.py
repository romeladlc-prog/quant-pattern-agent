import sys; sys.path.insert(0,'/home/user/wt/c34')
import pandas as pd
from datetime import date
from unittest.mock import patch
from alpaca.data.historical.corporate_actions import CorporateActionsClient as C
from alpaca.data.requests import CorporateActionsRequest as Q
import src.data.corporate_actions as m, src.data.alpaca_client as ac
# servidor falso con paginación: 1500 dividendos y después 1 split
def item(i): return dict(id=str(__import__('uuid').UUID(int=i)),symbol='T',cusip='x',rate=.1,special=False,foreign=False,process_date='2020-01-02',ex_date='2020-01-02')
div=[item(i) for i in range(1500)]; sp=dict(id=str(__import__('uuid').UUID(int=9999)),symbol='T',cusip='x',new_rate=3,old_rate=1,process_date='2024-02-26',ex_date='2024-02-26')
calls=[]
def get(self,path,data):
  a=int(data.get('page_token') or 0); k=int(data['limit']); calls.append(k); allv=[('cash_dividends',d) for d in div]+[('forward_splits',sp)]
  out={}
  for g,x in allv[a:a+k]: out.setdefault(g,[]).append(x)
  return {'corporate_actions':out,'next_page_token':str(a+k) if a+k<len(allv) else None}
with patch.object(C,'get',get), patch.object(ac,'_settings',lambda:('k','s')), patch.object(ac,'throttled',lambda c:c):
  a=m.download_actions(['T'],date(2016,1,4),date(2026,9,19)); print('download_actions actual:',len(a),a.type.value_counts().to_dict())
  with patch('alpaca.data.requests.CorporateActionsRequest',lambda **k:Q(**k,limit=None)):
    a=m.download_actions(['T'],date(2016,1,4),date(2026,9,19)); print('con limit=None:',len(a),a.type.value_counts().to_dict())
