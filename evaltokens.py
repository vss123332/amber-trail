"""How well tokens are told apart, on recordings that were never trained on: py evaltokens.py [per name] [epochs] [networks]."""
import sys,time
import numpy as np
import feat,nn,traintokens as T
def scores(P,cl,y,real=.5,sure=.0):
    """P: how likely every class is. Token or not, and the name where one can be read."""
    cl=np.array(cl);no=np.isin(cl,('N','MK'));tok=1-P[:,no].sum(1);truth=~np.isin(y,('N','MK'));named=truth&(y!='E');Q=P.copy();Q[:,no]=0;Q[:,cl=='E']=0;k=Q.argmax(1);say=(tok>real)&(Q.max(1)>sure)
    hit=cl[k]==y;return dict(tokens=int(truth.sum()),others=int((~truth).sum()),found=round(float((tok>real)[truth].mean()),3),wrong=round(float((tok>real)[~truth].mean()),3),right=round(float(((tok>real)&truth).sum()/max(1,(tok>real).sum())),3),named=round(float(say[named].mean()),3),name_right=round(float(hit[named&say].mean()),3)),k,say,named
if __name__=='__main__':
    per,ep,many=(int(v) for v in (sys.argv[1:]+['340','16','1'][len(sys.argv)-1:]));d=np.load('data/tok3/named.npz');C,Y,S=d['C'],d['Y'],d['S'];ok=Y!='U';C,Y,S=C[ok],Y[ok],S[ok];Y=np.where(Y=='BU','WX',np.where(Y=='RO','RX',np.where(Y=='IT','E',Y)));out=np.array([T.held(s) for s in S]);print('recordings',len(set(S[~out])),'for training,',len(set(S[out])),'for the test')
    t=time.time();cl,X,y=T.sets(C[~out],Y[~out],np.random.default_rng(1),per,per//2);X=feat.feats(X);P=0;XT=feat.feats([c[6:50,6:50].copy() for c in C[out]])
    for s in range(many):P=P+nn.run(nn.fit(X,y,len(cl),h=(160,80),epochs=ep,seed=s),XT)/many
    r,k,say,named=scores(P,cl,Y[out]);print('new:',r,round(time.time()-t),'s')
    for c in (.4,.6,.8):q=scores(P,cl,Y[out],sure=c)[0];print('  name only when surer than',c,q['named'],q['name_right'])
    yt=Y[out];print('by name (test pictures, named right):',{c:(int((yt==c).sum()),round(float((np.array(cl)[k]==yt)[(yt==c)&say].mean()),2) if ((yt==c)&say).any() else None) for c in cl if (yt==c).sum() and c not in('N','MK','E')})
    w=np.load('tokens.npz' if len(np.load('tokens.npz')['names'])==18 else 'old630/tokens.npz');w={a:w[a].astype('float32') for a in w.files if a!='names'};q=nn.run(w,XT)[:,-1]<.5;tr=~np.isin(yt,('N','MK'));print('today: found',round(float(q[tr].mean()),3),'wrong',round(float(q[~tr].mean()),3),'right',round(float((q&tr).sum()/q.sum()),3))
