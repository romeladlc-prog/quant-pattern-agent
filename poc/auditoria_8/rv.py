import numpy as np
# independent: iid constant vol returns => no model has skill. ARCH-like oracle gets 19 known; HAR (OLS on RV20 lags) does not.
rng=np.random.default_rng(3); R=[]
for k in range(200):
  r=rng.normal(0,.03,760); v=r**2
  rv=np.sqrt(np.convolve(v,np.ones(20),'valid')); T=600
  rv5=np.array([rv[max(0,i-4):i+1].mean() for i in range(len(rv))]); rv22=np.array([rv[max(0,i-21):i+1].mean() for i in range(len(rv))])
  X=np.c_[np.ones(len(rv)),rv,rv5,rv22][22:-1]; y=rv[23:]; n=T-23
  b=np.linalg.lstsq(X[:n],y[:n],rcond=None)[0]; har=X[n:]@b; act=y[n:]
  i=np.arange(23,len(rv))[n:]  # rv index j -> return idx j+19
  known=np.array([v[j:j+19].sum() for j in i]); const=np.sqrt(known+v[:T].mean()); zero=np.sqrt(known)
  R.append([np.sqrt(np.mean((act-f)**2)) for f in (const,har,zero)]+[np.mean(abs(act-f)) for f in (const,har,zero)]+[np.mean(known/act**2)])
print('RMSE const+known, HAR, zero+known | MAE same | known share'); print(np.mean(R,0).round(5), 'const beats HAR in',np.mean([a[0]<a[1] for a in R]))
