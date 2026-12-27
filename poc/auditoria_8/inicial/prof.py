import sys; sys.argv=['x']; exec(open('/tmp/qa/probe29.py').read().split("t=time.perf_counter(); mc._schedule()")[0])
import cProfile,pstats
mc._schedule(); dr=daily_raw('2016-01-04','2025-12-31')
p=cProfile.Profile(); p.enable(); dataset(dr,'2016-01-04','2026-01-01'); p.disable(); pstats.Stats(p).sort_stats('cumtime').print_stats('bar_contract|market_calendar')
