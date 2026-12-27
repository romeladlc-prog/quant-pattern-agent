import sys; sys.path[:0]=['/home/user/wt/v36','/home/user/wt/v36/tests']
import warnings; warnings.simplefilter('ignore')
import pandas as pd,numpy as np
from src.viewer import market; import test_viewer_market as t; from test_viewer_snapshot import known_by
from src.data.corporate_actions import normalize_actions
market.HISTORY.update({'1Day':700,'4Hour':130,'1Hour':60}); market.download_raw_bars=t.answer
if __name__=='__main__':
  ticker=sys.argv[1]
  market.download_actions=lambda s,a,b: normalize_actions({"forward_splits":[{"symbol":"NVDA","ex_date":str(t.EX_DATE),"new_rate":10,"old_rate":1}],"capital_gains_distributions":[{"symbol":"SPY","ex_date":"2024-06-21","rate":1.7}]},t.NOW)
  d=market.download(ticker,'sip',t.NOW)
  for tf in('1Day','1Week','4Hour'):
    full=market.market_snapshot(d,tf)
    for when in('2024-08-01 12:00','2024-07-10 20:20'):
      s=pd.Timestamp(when,tz='America/New_York').tz_convert('UTC'); i=int(s.timestamp())
      try: a,b=known_by(full,i),known_by(market.market_snapshot(d,tf,s),i); print(ticker,tf,when,'igual' if a==b else {k:a[k]==b[k] for k in a})
      except Exception as e: print(ticker,tf,when,type(e).__name__,getattr(e,'code',e))
