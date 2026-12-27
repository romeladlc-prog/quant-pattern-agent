import sys,warnings,hashlib; sys.path.insert(0,'/home/user/wt/pr5'); warnings.simplefilter('ignore')
exec(open('/tmp/sci/p5.py').read().split("rows=[]")[0].replace("part=int(sys.argv[1]); ",""))
h=[]
for k in (0,3):
  f=calculate_statistical_features(series(k))
  for cut in cut_plan(f.index,cfg)[::3]:
    for m in('HMM','Markov'):
      a=fit_once('s',m,2,f,cut,42,'b'); h.append('none' if a.p_high is None else hashlib.sha256(a.p_high.to_numpy().tobytes()).hexdigest()[:10])
print(len(h),h.count('none'),hashlib.sha256(''.join(h).encode()).hexdigest()[:16])
