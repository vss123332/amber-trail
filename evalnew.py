"""Tests the new recognition on films its maps were made without: py evalnew.py raw part parts | py evalnew.py report. Writes confidence.json with report."""
import sys,json,os,time,zlib,collections,cv2 as cv,numpy as np
import fields,buildrefs as b
cv.setNumThreads(1);T=os.environ['TEMP']+'/refs/'
SIZE={k:tuple(map(float,np.load(f'field_{k}.npz')['size'])) for k in fields.ALL if os.path.exists(f'field_{k}.npz')};SIZE['pinetree']=(22.,28.)
def maps(fold):
    d=np.load(f'{T}fold{fold}.npz');return {k:fields.Map(d[k+'_mean'].astype('float32')/32,(d[k+'_seen']>=2).astype('float32'),tuple(map(float,d[k+'_size'])) if k+'_size' in d else SIZE.get(k)) for k in fields.ALL if k+'_mean' in d}
def raw(part,parts):
    M=[maps(0),maps(1)];out=[]
    for i,q in enumerate(b.LABELS):
        if i%parts!=part:continue
        im=b.small(q['path']);m=M[b.fold(q['film'],q['field'])];t=time.perf_counter();rows,seen=fields.rank(im,maps=m);ms=(time.perf_counter()-t)*1e3
        out.append(dict(i=i,rows=rows,seen=seen,ms=ms,zoom=[(z,*fields.rank(im,maps=m,zoom=z)) for z in (1.27,1.61,2.05)] if 'zoomed' in q['tags'] else []))
    json.dump(out,open(f'{T}raw{part}.json','w'))
def glob_raw():
    import glob
    return glob.glob(T+'raw*.json')
def table(rows,p):
    """rows: [(label, rows, seen, tags)] with confidences p. A field counts as named from the high level on."""
    n=collections.defaultdict(lambda:[0,0,0,0])
    for (q,r,_s),v in zip(rows,p):
        k=q['field'];a=n[k];a[0]+=1;top=r[0][1] if r else None
        if v>=fields.CAL['high']:a[1 if top==k else 2]+=1
        else:a[3]+=1
    return n
def logit(X,Y,hold=1.):
    """Logistic regression by Newton steps, slightly held back. Returns weights and offset for the plain numbers."""
    X,Y=np.asarray(X,float),np.asarray(Y,float);m,s=X.mean(0),X.std(0)+1e-6;A=np.c_[(X-m)/s,np.ones(len(X))];w=np.zeros(A.shape[1]);L=np.diag([hold]*(A.shape[1]-1)+[0.])
    for _ in range(40):p=1/(1+np.exp(-np.clip(A@w,-30,30)));w-=np.linalg.solve((A.T*(p*(1-p)))@A+L+1e-6*np.eye(len(w)),A.T@(p-Y)+L@w)
    return w[:-1]/s,float(w[-1]-(w[:-1]*m/s).sum())
def train(R):
    """The two steps of fields.py: which candidate is best, then how sure that is."""
    C=[([r[0],r[6],min(r[7],12.)],r[1]==q['field']) for q,rows,_ in R if q['field']!='none' for r in rows];w,_=logit([c[0] for c in C],[c[1] for c in C]);cal=dict(pick=[float(v) for v in w]);E=[];Y=[]
    for q,rows,seen in R:z=fields.order(rows,cal);E.append(fields.evidence(z,seen));Y.append(bool(z) and z[0][1][1]==q['field'])
    w,c=logit(E,Y);return dict(cal,w=[float(v) for v in w],b=c)
def report(write=True):
    import glob
    D=[d for f in sorted(glob.glob(T+'raw*.json')) for d in json.load(open(f))];R=[(b.LABELS[d['i']],d['rows'],d['seen']) for d in D];G=[b.fold(q['film'],q['field']) for q,_,_ in R]
    P=np.zeros(len(R));Y=np.zeros(len(R),bool);Z=[None]*len(R)
    for g in (0,1):          # every confidence comes from the other half, and so do the maps it was measured with
        cal=train([r for r,h in zip(R,G) if h!=g])
        for i,(q,rows,seen) in enumerate(R):
            if G[i]==g:Z[i]=fields.order(rows,cal);P[i]=fields.confidence(Z[i],seen,cal);Y[i]=bool(Z[i]) and Z[i][0][1][1]==q['field']
    F=np.array([q['field']!='none' for q,_,_ in R]);print('frames',len(R),'best answer right on field frames %.1f%%'%(100*Y[F].mean()),'median ms',round(float(np.median([d['ms'] for d in D]))))
    for t in (.5,.6,.8,.9,.95,.97,.99):m=P>=t;print(f'  from {t:.2f}: {100*(m&F&Y).sum()/F.sum():.1f}% of field frames named right, {int((m&F&~Y).sum())} of {int(F.sum())} named wrong, false field on {int((m&~F).sum())} of {int((~F).sum())} others')
    print('calibration (said, was, frames):',[(round(float(P[m].mean()),2),round(float(Y[m].mean()),2),int(m.sum())) for lo,hi in zip((0,.1,.3,.5,.7,.9,.97),(.1,.3,.5,.7,.9,.97,1.01)) if (m:=(P>=lo)&(P<hi)).any()])
    cal=train(R);print('weights',{k:np.round(v,2).tolist() for k,v in cal.items()});n=collections.defaultdict(lambda:[0]*5)
    if write:json.dump({**{k:[round(x,4) for x in v] if isinstance(v,list) else round(v,4) for k,v in cal.items()},'high':.95,'medium':.6},open('confidence.json','w'))
    for (q,_,_),p,y in zip(R,P,Y):a=n[q['field']];a[0]+=1;a[1]+=p>=.95 and y;a[2]+=p>=.95 and not y;a[3]+=y;a[4]+=p>=.6 and y
    print('field          frames  high+right  high+wrong  best answer right  medium or high right');[print(f'{k:14} {a[0]:5} {a[1]:9} {a[2]:10} {a[3]:14} {a[4]:14}') for k,a in sorted(n.items())]
    for tag in sorted({t for q,_,_ in R for t in q['tags']}):
        i=[j for j,(q,_,_) in enumerate(R) if tag in q['tags'] and q['field']!='none']
        if i:print(f'{tag:9} {len(i):4} field frames: high+right {sum(P[j]>=.95 and Y[j] for j in i)}, high+wrong {sum(P[j]>=.95 and not Y[j] for j in i)}, best answer right {sum(Y[j] for j in i)}')
    z=[(d,b.LABELS[d['i']]) for d in D if d['zoom'] and b.LABELS[d['i']]['field']!='none'];ok=bad=0
    for d,q in z:
        best=max(((fields.confidence(o:=fields.order(r,cal),s,cal),o) for _,r,s in [(1,d['rows'],d['seen'])]+d['zoom']),key=lambda v:v[0]);ok+=best[0]>=.95 and best[1][0][1][1]==q['field'];bad+=best[0]>=.95 and best[1][0][1][1]!=q['field']
    print(f'closer cameras, trying four zooms: {ok} of {len(z)} named right, {bad} wrong')
    json.dump([(q['path'],q['field'],z[0][1][1] if z else None,round(float(p),3)) for (q,_,_),z,p,y in zip(R,Z,P,Y) if p>=.9 and not y],open(T+'wrong.json','w'),indent=0)
if __name__=='__main__' and sys.argv[1]=='report':report()
if __name__=='__main__' and sys.argv[1]=='raw':raw(int(sys.argv[2]),int(sys.argv[3]))
