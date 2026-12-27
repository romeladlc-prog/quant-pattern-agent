import sys; sys.path.insert(0,'/home/user/wt/v36')
import pandas as pd
from src.viewer.market import may_have_changed as m
from src.data import market_calendar as mc
from src.data.alpaca_client import SIP_DELAY
NY="America/New_York"; t=lambda s: pd.Timestamp(s,tz=NY).tz_convert('UTC')
print(SIP_DELAY)
for a,b in [("2024-08-10 10:00","2024-08-10 11:00"),("2024-08-09 23:50","2024-08-10 00:10"),("2024-08-09 20:15:30","2024-08-09 20:40"),("2024-08-09 20:16:01","2024-08-09 20:40"),("2024-08-08 20:20","2024-08-09 03:59"),("2024-08-08 20:20","2024-08-09 04:01"),("2024-11-01 20:20","2024-11-04 03:59"),("2026-12-26 21:20","2026-12-28 03:00"),("2026-12-26 21:20","2026-12-28 05:00")]:
    try: print(a,b,m(t(a),t(b)))
    except Exception as e: print(a,b,repr(e))
# fuerza bruta frente a definicion independiente
import random; random.seed(1); bad=0
b=[mc.session_bounds(d,"extended") for d in mc.sessions(pd.Timestamp('2024-06-20').date(),pd.Timestamp('2024-12-31').date())]
for _ in range(3000):
    s=t('2024-07-01')+pd.Timedelta(minutes=random.randrange(150*1440)); n=s+pd.Timedelta(minutes=random.randrange(1,5000))
    exp=any(o<n and s<c+SIP_DELAY+pd.Timedelta(minutes=1) for o,c in b)
    bad+= exp!=m(s,n)
print('diferencias',bad,'de 3000')
