"""Makes structure.npz, the picture maps fields.py compares with: py buildrefs.py out.npz [fold]
Views and their fields come from evalfields.json. Places come from the older maps where those are certain, then from the new map itself, round by round.
With fold 0 or 1 the films of that half are left out, to test on them."""
import sys,json,zlib,collections,cv2 as cv,numpy as np
from pathlib import Path
import atlas,pinerun as p,fields
cv.setNumThreads(2)
def small(f):return cv.resize(cv.cvtColor(cv.imread(str(f)),cv.COLOR_BGR2RGB),(640,360),interpolation=cv.INTER_AREA)
LABELS=json.load(open('evalfields.json'));FOLD={}
for k in {q['field'] for q in LABELS}:          # the films of every field in two halves of about the same size
    n=collections.Counter(q['film'] for q in LABELS if q['field']==k);size=[0,0]
    for f,c in sorted(n.items(),key=lambda v:(-v[1],zlib.crc32(v[0].encode()))):i=int(size[1]<size[0]);FOLD[k,f]=i;size[i]+=c
def fold(film,field):return FOLD[field,film]
def views(field,out):
    """Labelled views with the pictures right before and after them in the same film."""
    seen={}
    for q in LABELS:
        if q['field']!=field or (out is not None and fold(q['film'],field)==out) or {'menu','flying','tilted'}&set(q['tags']):continue
        f=Path(q['path']);near=[f]
        if f.suffix=='.jpg' and len(NAMES.setdefault(f.parent,sorted(f.parent.glob('*.jpg'))))>40:i=NAMES[f.parent].index(f);near=NAMES[f.parent][max(0,i-2):i+3]
        for g in near:seen[g]=q['film']
    k=sorted(seen,key=lambda f:zlib.crc32(str(f).encode()))[:300];return {f:seen[f] for f in k}
NAMES={}
class Sum:
    def __init__(s):N=2*fields.SIDE;s.s=np.zeros((N,N,3),'float32');s.w=np.zeros((N,N),'float32')
    def add(s,t,ok,right,bottom,k):
        a,o=fields.spin(t,-k),fields.spin(ok,-k);o=(o>.9).astype('float32');h=fields.SIDE/2-fields.R;M=np.float32([[1,0,(h-right)*2],[0,1,(h-bottom)*2]]);N=2*fields.SIDE
        s.s+=cv.warpAffine(a*o[...,None],M,(N,N));s.w+=(cv.warpAffine(o,M,(N,N))>.5)
    def mean(s):return s.s/np.maximum(s.w,1)[...,None]
def find(m,t,ok):
    shot=fields.Shot(t,ok,range(8));best=sorted((q for k in range(8) for q in fields._tops(fields._search(m,shot,1,k),1,k)),reverse=True)[:3];z=sorted((q for k in {b[3] for b in best} for q in fields._tops(fields._search(m,shot,2,k),2,k)),reverse=True)
    return (z[0],z[0][0]-(z[1][0] if len(z)>1 else 0)) if z else None
def build(field,out):
    seen=views(field,out);have=field=='pinetree' or (Path(__file__).parent/f'field_{field}.npz').exists();data={f:fields.features(small(f)) for f in seen};at={}
    if have:
        atlas.use(None if field=='pinetree' else field)
        for f in seen:
            q=atlas.locate(small(f))
            if p.sure(q) and q[0]>.72:at[f]=q[2:]
    if len(at)<3 and data:          # no older map: the view that most others fit is the start
        F=list(data);best=(-1,None)
        for f in F[::max(1,len(F)//9)]:
            s=Sum();s.add(*data[f],0.,0.,0);m=fields.Map(s.mean(),(s.w>=1).astype('float32'));fits=sum(r is not None and r[0][0]>.55 and r[1]>.05 for r in (find(m,*data[g]) for g in F if g!=f));best=max(best,(fits,str(f)))
        at={Path(best[1]):(0.,0.,0)}
    for turn in range(5):
        s=Sum()
        for f,q in at.items():s.add(*data[f],*q)
        m=fields.Map(s.mean(),(s.w>=(1 if turn<2 else 2)).astype('float32'));new={}
        for f,(t,ok) in data.items():
            r=find(m,t,ok)
            if r and r[0][0]>(.62 if turn<3 else .56) and r[1]>.05:new[f]=r[0][1:]
        if len(new)<len(at)*.5 and len(at)>4:break
        at=new or at
    size=np.load(f'field_{field}.npz')['size'] if have and field!='pinetree' else (22.,28.)
    if not have:          # no older map: the edges of the flower bed set the zero point and the size
        e=[[],[],[],[]]
        for f,(x,y,k) in at.items():
            q=p.bed(small(f)) if k==0 else None
            for i,(v,z,sign) in enumerate(((0,x,-1),(1,x,1),(3,y,-1),(2,y,1))):
                if q and q[v] is not None:e[i].append(z+sign*q[v])
        mid=[max(v,key=lambda a:sum(abs(a-c)<1 for c in v)) if v else None for v in e];print(field,'edges',[None if m is None else round(m,1) for m in mid],[len(v) for v in e])
        x0=mid[0] if mid[0] is not None else (mid[1]-28 if mid[1] is not None else -14.);y0=mid[2] if mid[2] is not None else (mid[3]-22 if mid[3] is not None else -11.);size=((mid[1]-x0) if mid[1] is not None else 28.,(mid[3]-y0) if mid[3] is not None else 22.);at={f:(x-x0,y-y0,k) for f,(x,y,k) in at.items()}
    s=Sum();s.size=size
    for f,q in at.items():s.add(*data[f],*q)
    print(f'{field:12} {len(seen):4} views, {len(at):4} placed, {len(set(seen[f] for f in at)):3} films, {int((s.w>=2).sum())} cells',flush=True);return s,len(at),len(set(seen[f] for f in at))
if __name__=='__main__':
    out=int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2]!='all' else None;only=sys.argv[3].split(',') if len(sys.argv)>3 else fields.ALL;pack={}
    for k in only:
        if not views(k,out):continue
        s,n,films=build(k,out);pack.update({k+'_mean':np.clip(s.mean()*32,-127,127).round().astype('int8'),k+'_seen':np.minimum(s.w,255).astype('uint8'),k+'_views':n,k+'_films':films,k+'_size':np.array(s.size,'float32')})
    np.savez_compressed(sys.argv[1],**pack)
