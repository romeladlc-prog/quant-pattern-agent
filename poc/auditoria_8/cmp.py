import sys;sys.path.insert(0,'/home/user/wt/n29')
import pickle
a,b=(pickle.load(open(f'/tmp/sci/o{i}.pkl','rb')) for i in (1,2))
for k in a:
  x,y=a[k],b[k]
  if isinstance(x[0],str) or isinstance(y[0],str): print(k,x[0] if isinstance(x[0],str) else 'df',y[0] if isinstance(y[0],str) else 'df'); continue
  print(k,len(x[0]),x[0].quality_flag.value_counts().to_dict(),'equal',x[1]==y[1] and x[0].reset_index(drop=True).equals(y[0].reset_index(drop=True)))
