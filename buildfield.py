"""Makes the small map of a quest field that atlas.py finds places on: py buildfield.py field width height folder from to [folder from to ...]
A width or height of 0 is measured.
The folders hold filmed walks (data/quest). Places come from the movement between pictures first, then from the map itself; the flower bed's edges set the zero point."""
import glob,math,os,sys,cv2 as cv,numpy as np,pinerun as p,atlas,buildmap as b
if os.getenv('LOG'):p._hud[:,:82]=0;p._seen[:]=p.flat(p._hud)>200          # the quest log was open while filming
from pinerun import S,SPAN,_seen,bed,flat
def film(folder,a,z):return [f for f in sorted(glob.glob(f'data/quest/{folder}/[0-9]*.jpg')) if a<b.t(f)<z]
def near(v):
    """The most common value, within half a tile."""
    v=np.array(v)
    if len(v)<3:return None
    k=v[np.argmax([(abs(v-x)<.5).sum() for x in v])];return float(np.median(v[abs(v-k)<.5])),int((abs(v-k)<.5).sum())
def middle(v):v=np.array(v);k=v[np.argmax([(abs(v-x)<.6).sum() for x in v])];return float(np.median(v[abs(v-k)<.6]))
def ground(im,e,W):
    """The bed alone, as grey differences, and where it is in view: walls stand higher and seem to move faster than the ground."""
    a=cv.cvtColor(flat(im),cv.COLOR_RGB2GRAY).astype('float32');mid=S*SPAN;ok=_seen.astype('float32').copy();east,west=(e[0],e[1]) if e else (None,None)
    if east is None and west is not None:east=W-west
    if west is None and east is not None:west=W-east
    if east is not None:ok[:,:max(0,int(mid-(west-.5)*S))]=0;ok[:,max(0,int(mid+(east-.5)*S)):]=0
    ok[int(mid-2*S):int(mid+2*S),int(mid-2*S):int(mid+2*S)]=0;return (a-cv.blur(a,(31,31)))*ok,ok          # the character and the bees stay in the middle
def moved(p1,p2,far=2.7):
    """Tiles walked to the (east, north) between two pictures in a row, and how sure that is. The flowers repeat, so longer steps would be guesses."""
    (a,o1),(c,o2)=p1,p2;n=2*len(a);F=lambda x:np.fft.rfft2(x,(n,n));back=lambda x:np.fft.irfft2(x,(n,n))
    q=back(F(a)*np.conj(F(c)))/np.sqrt(np.maximum(back(F(a*a)*np.conj(F(o2)))*back(F(o1)*np.conj(F(c*c))),1));y,x=np.meshgrid(*[np.fft.fftfreq(n,1/n)]*2,indexing='ij');q[np.hypot(x,y)>far*S]=-1
    k=np.unravel_index(q.argmax(),q.shape);return x[k]/S,-y[k]/S,float(q[k])
def make(films,W=None,H=None):
    """Places of the pictures and the size of the bed. Its edges are exact but seldom all in view: between them the movement from picture to picture counts."""
    runs=[[(f,bed(b.I(f))) for f in film(*q)] for q in films];both=[q[0]+q[1] for r in runs for _,q in r if q and None not in q[:2] and q[0]+q[1]>12];W=W or (middle(both) if len(both)>2 else None)
    if W is None:raise SystemExit('both sides are never in view together')
    tracks=[]
    for r in runs:          # parts without a gap, as [picture, bed, east, north]
        at=None
        for f,e in r:
            g=ground(b.I(f),e,W);q=moved(old,g) if at else None
            if not q or q[2]<.35:at=[0.,0.];tracks.append([])
            else:at=[at[0]+q[0],at[1]+q[1]]
            tracks[-1].append((f,e,*at));old=g
    known=[n+o for r in runs for _,q in r if q and None not in q[2:] for n,o in [q[2:]] if n+o>12]
    for t in tracks:known+=[p1[1][2]+p2[1][3]+p1[3]-p2[3] for p1 in t for p2 in t if p1[1] and p2[1] and p1[1][2] is not None and p2[1][3] is not None]
    H=H or (middle(known) if len(known)>3 else None)
    if H is None:raise SystemExit('the north and south edge are never in one stretch of film')
    rows=[]
    for t in tracks:
        east=[(i,(W-e[0] if e[0] is not None else e[1])-x) for i,(f,e,x,y) in enumerate(t) if e and (e[0] is not None or e[1] is not None)];north=[(i,(H-e[2] if e[2] is not None else e[3])-y) for i,(f,e,x,y) in enumerate(t) if e and (e[2] is not None or e[3] is not None)]
        if not east or not north:continue          # nothing to tie it to
        for i,(f,e,x,y) in enumerate(t):rows.append((f,W-x-np.interp(i,*zip(*east)),y+np.interp(i,*zip(*north))))
    print('width %.1f height %.1f, %d of %d pictures placed by their movement'%(W,H,len(rows),sum(map(len,runs))),flush=True)
    side={f:e[0] if e[0] is not None else W-e[1] for r in runs for f,e in r if e and (e[0] is not None or e[1] is not None)}          # a stretch no edge ties down: the map and the bed's side have to agree
    for turn in range(4):
        atlas.load(*b.build([(*q,0) for q in rows]));at={q[0]:q[1:3] for q in rows};new=[]
        for f in [f for r in runs for f,_ in r]:
            q=atlas.locate(b.I(f),(0,))
            if q and (q[0]>.5 and q[1]>.1 or turn and f in side and q[0]>.3 and q[1]>.09 and abs(q[2]-side[f])<.8) and (f not in at or math.dist(at[f],q[2:4])<1.5):new.append((f,q[2],q[3],q[0]))
        rows=[q[:3] for q in new]+[(f,*q) for f,q in at.items() if f not in {n[0] for n in new}];print(f'round {turn}: {len(new)} placed, fit {np.median([q[3] for q in new]):.2f}',flush=True)
    return rows,(W,H)
SOFT=.15          # harvested flowers, bees and tokens change the bed all the time: its surroundings count more
def save(name,rows,size):
    m=b.build([(*q,0) for q in rows]);x,y=int(atlas.RIGHT*2),int((atlas.SIDE-atlas.BOTTOM)*2);z=slice(y-int(2*size[1]),y),slice(x-int(2*size[0]),x);v=m[1]+.02;v[z]=np.maximum(v[z],SOFT)
    np.savez_compressed(f'field_{name}.npz',mean=(m[0]*255).round().astype('uint8'),var=(np.sqrt(v)*510).clip(0,255).round().astype('uint8'),seen=np.minimum(m[2],255).astype('uint8'),size=np.array(size))
def paint(name):
    """The map as a picture, to look at."""
    d=np.load(f'field_{name}.npz');c=np.array([(60,150,60),(255,255,255),(60,80,220),(210,40,40),(240,180,40),(20,80,20),(170,170,170),(70,70,70)],'float32');v=(d['mean']/255.)@c;v[d['seen']<3]=0;a=v.astype('uint8').copy();w,h=d['size']
    x1,y1=atlas.RIGHT*2,(atlas.SIDE-atlas.BOTTOM)*2;cv.rectangle(a,(int(x1-2*w),int(y1-2*h)),(int(x1),int(y1)),(255,0,255),1);return cv.resize(a,None,fx=3,fy=3,interpolation=cv.INTER_NEAREST)
if __name__=='__main__':
    v=sys.argv[4:];rows,size=make([(v[i],float(v[i+1]),float(v[i+2])) for i in range(0,len(v),3)],float(sys.argv[2]),float(sys.argv[3]));save(sys.argv[1],rows,size);cv.imwrite(f'data/quest/map_{sys.argv[1]}.png',cv.cvtColor(paint(sys.argv[1]),cv.COLOR_RGB2BGR))
