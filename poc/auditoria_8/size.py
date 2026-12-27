import numpy as np
from scipy import stats
r=np.random.default_rng(1); n=286; K=int(.4*n**(2/3)); ph=np.pi*np.outer(np.arange(1,K+1),np.arange(n)+.5)/n; C=(np.sqrt(2/n)*np.cos(ph)).T
def go(gen,name,R=60000):
  tl=[]
  for _ in range(R//5000):
    d=gen((5000,n)); m=d.mean(1); se=np.sqrt(((d-m[:,None])@C)**2 @ np.ones(K)/K/n); tl.append(m/se)
  t=np.concatenate(tl); p=2*stats.t.sf(abs(t),K)
  out=[f'{name:28s}']
  for a,l in((.05,'5%'),(.01,'1%'),(.01/13,'1%/13'),(.01/16,'1%/16')): out.append(f'{l}: ambos {np.mean(p<a):.4f} (x{np.mean(p<a)/a:.1f}) izq {np.mean((p<a)&(t<0)):.4f}')
  print(' | '.join(out),'cota familia13 izq',round(13*np.mean((p<.01/13)&(t<0)),3))
ln=lambda s:(lambda z:np.exp(s*r.standard_normal(z))-np.exp(s*s/2))
def g2(gen,name,R=60000):
  T=[];S=[]
  for _ in range(R//5000):
    d=gen((5000,n)); m=d.mean(1);c=d-m[:,None]; se=np.sqrt((c@C)**2 @ np.ones(K)/K/n); T.append(m/se); S.append((c**3).mean(1)/(c**2).mean(1)**1.5)
  t=np.concatenate(T);s=np.concatenate(S);rej=(2*stats.t.sf(abs(t),K)<.01/13)&(t<0)
  print(f'{name:22s} skew muestral mediana {np.median(s):.1f} cota13: sin filtro {13*rej.mean():.3f}',*[f'skew<={k}: {13*(rej&(s<=k)).mean():.3f}' for k in(2,3,4)], 'nominal .001/13:',round(13*np.mean((2*stats.t.sf(abs(t),K)<.001/13)&(t<0)),3))
g2(lambda z:r.gamma(1,1,z)-1,'exponencial');g2(lambda z:r.gamma(.25,1,z)-.25,'gamma .25');g2(ln(1),'lognormal 1');g2(ln(1.5),'lognormal 1.5')
