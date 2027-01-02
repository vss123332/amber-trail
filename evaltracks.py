"""Plays recordings through the token memory: numbers that stay, pickups, proof. py evaltracks.py <recording> <field> [network] [from] [to]"""
import collections,glob,math,os,sys,time
import cv2 as cv,numpy as np
import pinerun as p,fields,tokens,buffs
film,field=sys.argv[1:3]
if len(sys.argv)>3 and sys.argv[3]!='-':
    w=np.load(sys.argv[3]);p._nets=[{k:w[k][i].astype('float32') for k in 'mu sd a b c d e f'.split()} for i in range(len(w['a']))]
f=sorted(glob.glob(f'data/quest/{film}/*.jpg'));a,b=(int(v) for v in (sys.argv[4:]+['0','999999'][len(sys.argv[4:]):]));f=f[a:b]
def clock(x):n=os.path.basename(x)[:-4];return float(n) if '.' in n else int(n[:2])*3600+int(n[2:4])*60+int(n[4:6])+int(n[6:] or 0)/10**len(n[6:] or '0')
m=tokens.Memory(p.NAMES);B=buffs.Watch();here=None;lost=gone=0;ends=[];born={};switch=0;cost=[];size=fields.size(field) if hasattr(fields,'size') else None;given=collections.Counter();last=0
for x in f:
    im=cv.cvtColor(cv.imread(x),cv.COLOR_BGR2RGB);t=clock(x);small=cv.resize(im,(640,360),interpolation=cv.INTER_AREA)
    if t-last>2 or not here:
        k=fields.identify(small);here=(k.right,k.bottom) if k.field==field and k.right is not None else None
        if not here:lost+=1;last=t;m.clear();continue
    r=fields.near(small,field,*here,6.)
    if t-last>2:m.clear()
    last=t
    if not r:
        lost+=1;gone=gone+1
        if gone>6:here=None
        continue
    gone=0
    here=r[1],r[2];q=time.perf_counter();found,_=p.find_tokens(im);cost.append(time.perf_counter()-q)
    g=B.look(cv.resize(im,(im.shape[1]*2,im.shape[0]*2),interpolation=cv.INTER_LINEAR),t);m.given(g);given.update(n for n,_ in g if n in tokens.BUFFS)
    old={k['id'] for k in m.items};e=m.look([k for k in found if -1<here[0]-k[1]<29 and -1<here[1]+k[2]<23],here,t,lambda r_,q_:p.in_view(here[0]-r_,q_-here[1]));ends+=e
    for k in m.items:
        if k['id'] not in old and any(math.dist((k['r'],k['q']),(o['r'],o['q']))<1.3 and t-o['end']<1.5 and o['state'] in('expired','lost') for o in list(m.ended)[-12:]):switch+=1
print(film,len(f),'pictures, place lost in',lost,'| ms for one look',round(1e3*float(np.median(cost)),1),'| tokens',len(ends),'numbers changed',switch);r=m.report();print({k:v for k,v in r.items() if k!='names'});print(r['names']);print('buffs given',dict(given))
