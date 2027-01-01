"""A small neural network in plain numpy: trains and runs without extra packages."""
import numpy as np
def run(w,x,last='soft'):
    x=(x-w['mu'])/w['sd'];h=np.maximum(0,x@w['a']+w['b']);h=np.maximum(0,h@w['c']+w['d']);z=h@w['e']+w['f'];z-=z.max(1,keepdims=True);z=np.exp(z);return z/z.sum(1,keepdims=True)
def fit(x,y,n,h=(96,48),epochs=40,rate=2e-3,drop=.25,decay=2e-4,weight=None,seed=0,every=0):
    g=np.random.default_rng(seed);mu,sd=x.mean(0),x.std(0)+.05;X=((x-mu)/sd).astype('float32');s=(X.shape[1],*h,n);W=[(g.normal(0,np.sqrt(2/s[i]),(s[i],s[i+1])).astype('float32')) for i in range(3)];B=[np.zeros(k,'float32') for k in s[1:]];P=[W[0],B[0],W[1],B[1],W[2],B[2]];M=[np.zeros_like(p) for p in P];V=[np.zeros_like(p) for p in P];t=0
    weight=np.ones(len(X),'float32') if weight is None else weight.astype('float32');N=len(X);bs=256
    for ep in range(epochs):
        o=g.permutation(N);lr=rate*(1-ep/epochs)+1e-5
        for k in range(0,N-bs+1,bs):
            i=o[k:k+bs];q=X[i]+g.normal(0,.08,(bs,X.shape[1])).astype('float32');a=np.maximum(0,q@P[0]+P[1]);ma=(g.random(a.shape)>drop)/(1-drop);a=a*ma;b=np.maximum(0,a@P[2]+P[3]);z=b@P[4]+P[5];z-=z.max(1,keepdims=True);z=np.exp(z);z/=z.sum(1,keepdims=True)
            d=z;d[np.arange(bs),y[i]]-=1;d*=weight[i][:,None]/bs;db=(d@P[4].T)*(b>0);da=(db@P[2].T)*(a>0)*ma;G=[q.T@da,da.sum(0),a.T@db,db.sum(0),b.T@d,d.sum(0)];t+=1
            for j,(p,gr) in enumerate(zip(P,G)):
                gr=gr.astype('float32')
                M[j]=.9*M[j]+.1*gr;V[j]=.999*V[j]+.001*gr*gr;p-=lr*(M[j]/(1-.9**t)/(np.sqrt(V[j]/(1-.999**t))+1e-8)+(decay*p if p.ndim==2 else 0)).astype('float32')
    return dict(mu=mu.astype('float32'),sd=sd.astype('float32'),a=P[0],b=P[1],c=P[2],d=P[3],e=P[4],f=P[5])
