"""Makes area.npz, the map of Pine Tree Forest and its surroundings that pinerun.py finds its place on. Run: py buildmap.py
Frames come from recorded sessions; their positions from the tracker first, then from the map itself."""
import glob,math,multiprocessing,os,cv2 as cv,numpy as np,pinerun as p,atlas
from pinerun import S,SPAN,flat,_seen
def masks(im):
    # Night halves every colour, so thresholds follow the brightness of the snow (255 by day, 129 at night).
    h,s,v=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV))
    pale=v[(s<45)&(v>0)]
    light=min(1.,max(.42,float(np.percentile(pale,75))/255)) if pale.size>2000 else 1.
    grass=((h>45)&(h<130)&(s>85)&(v>98*light)).astype('float32')
    return grass,((s<45)&(v>222*light)).astype('float32')
# The strip east of the field: snow, the pumpkin field from 5.6 to 21.7 tiles north of our south edge, snow, the cactus field.
SPOTS=np.arange(0,28.01,.1);_rows=np.arange(S*SPAN-125,S*SPAN+92);_y=SPOTS[:,None]+((S*SPAN-_rows-.5)/S)[None]
_strip=((_y>3.2)&(_y<5.6)|(_y>21.7)).astype('float32')
def strip(g,sn,right):
    """How badly each north-south position in SPOTS fits the strip, or None when too little of it is visible."""
    a=S*SPAN+int((right+7.2)*S);b=min(2*S*SPAN,a+42)
    if b-a<10:return None
    q=slice(_rows[0],_rows[-1]+1);ok=_seen[q,a:b];G,N=(g[q,a:b]*ok).sum(1),(sn[q,a:b]*ok).sum(1);t=G*1.6+N;w=((ok.sum(1)>7)&(t>.25*ok.sum(1))).astype('float32')
    return (np.abs(_strip-N/np.maximum(t,1))*w).sum(1)/w.sum() if w.sum()>=90 else None
_gy,_gx=np.mgrid[-S*SPAN:S*SPAN,-S*SPAN:S*SPAN]/S;_near=(np.hypot(_gx,_gy)>2.5)&(np.hypot(_gx,_gy)<8)&(_seen>0)
def red_share(f):
    """Red among the red and blue flowers around the player. Pine Tree Forest has no red ones (0.00), the pumpkin field next door about 0.3."""
    h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));r=(((h<7)|(h>172))&(s>150)&(v>70)&_near).sum();b=((h>105)&(h<128)&(s>110)&(v>50)&_near).sum()
    return float(r/max(r+b,1)),int(b)
def place(im):
    """Tiles from the player to the snow east (right) and south (bottom), and to the end of grass west and north."""
    f=flat(im);g,sn=masks(f);mid=S*SPAN
    def profile(m,axis,band):
        ok=_seen[band] if axis==0 else _seen[:,band]
        val=m[band] if axis==0 else m[:,band]
        n=ok.sum(axis);return np.where(n>20,(val*ok).sum(axis)/np.maximum(n,1),np.nan)
    def border(gp,sp,step,snowy,run=22):
        i=mid
        while run<=i<len(gp)-run:
            seg=slice(i,i+run) if step>0 else slice(i-run+1,i+1)
            if np.isnan(gp[seg]).any():return None
            if gp[seg].mean()<.035 and (not snowy or sp[seg].mean()>.82):return abs(i-mid)/S
            i+=step
    def south(gp,sp):
        # Snow all the way to the end of the view. A harvested patch looks like snow too, but has grass behind it.
        seen=np.flatnonzero(~np.isnan(gp[mid:]));end=mid+(seen.max()+1 if seen.size else 0);i=end
        while i>mid and gp[i-1]<.06:i-=1
        return float(i-mid)/S if end-i>=9 and sp[i:end].mean()>.8 else None
    rows=slice(mid-60,mid+40);gx,sx=profile(g,0,rows),profile(sn,0,rows)
    right=border(gx,sx,1,True,38)          # harvested patches look like snow too, but only the real strip is this wide
    cols=slice(mid-60,mid+max(10,min(60,int((9 if right is None else right)*S)-6)))
    gy,sy=profile(g,1,cols),profile(sn,1,cols)
    slant=99
    if right is not None:          # columns between full grass and none at the east edge
        c=mid+int(right*S);inside=np.nanmean(gx[max(0,c-60):max(1,c-15)]);low=np.flatnonzero(gx[c-60:c]>.75*inside) if c>=60 else [];slant=60-int(low[-1]) if len(low) else 60
    left=border(gx,sx,-1,False);wall=False
    if left is not None:          # the rock wall in the west is much darker than the snow on the other sides
        i=int(mid-left*S);v=f[rows,max(0,i-40):max(1,i-6)].max(2);ok=_seen[rows,max(0,i-40):max(1,i-6)]>0;pale=f.max(2)[(sn>0)&(_seen>0)]
        wall=ok.sum()>200 and pale.size>200 and .25<np.median(v[ok])/np.percentile(pale,97)<.75
    return dict(right=right,slant=slant,left=left,wall=wall,bottom=south(gy,sy),top=border(gy,sy,-1,False),strip=None if right is None else strip(g,sn,right),**dict(zip(('red','blue'),red_share(f))))
def field_fit(q):
    """How clearly a view shows Pine Tree Forest at the right heading: (score, right, bottom), or None. A turned view has slanted edges."""
    e=q['strip']
    if q['wall'] and q['right'] is not None and abs(q['right']+q['left']-22.1)<.8 and q['slant']<=5:          # snow on the right and rock on the left, one field apart
        return 1.,float(q['right']),q['bottom'] if q['bottom'] is not None else None if q['top'] is None else 28.2-q['top']
    if e is None or q['right']>=14 or q['red']>.11 or q['slant']>5 or (q['bottom']==0 and q['top']==0):return None
    k=e.argmin();clear=float(e[np.abs(SPOTS-SPOTS[k])>1.5].min()-e[k])
    if e[k]>.15 or clear<.03:return None
    return clear-float(e[k])-.03*q['slant'],float(q['right']),float(SPOTS[k] if q['bottom'] is None or abs(q['bottom']-SPOTS[k])>2 else q['bottom'])
I=lambda f:cv.cvtColor(cv.resize(cv.imread(f),(p.W,p.H),interpolation=cv.INTER_AREA),cv.COLOR_BGR2RGB)
t=lambda f:float(os.path.basename(f)[:-4])
def session(files):
    """(chart, right, bottom) of frames in which the field edges are certain."""
    out=[]
    for f in files:
        q=place(I(f));k=field_fit(q)
        if k and k[2] is not None and q['bottom'] is not None and abs(q['bottom']-k[2])<.1:out.append((f,k[1],k[2],0))
    return out
def part(a):
    fs,m=a;atlas.load(*m);cv.setNumThreads(1);return [(f,atlas.locate(I(f),turns=k)) for f,k in fs]
def empty():n=atlas.Q*atlas.SIDE;return np.zeros((n,n)),np.zeros((n,n,atlas.CH)),np.zeros((n,n,atlas.CH))
def add(sums,f,r,s,k,weight=1):
    w,a,b=sums;n=len(w);v,ok=atlas.chart(I(f));v,ok=atlas._spin(v,-k),(atlas._spin(ok,-k)>.9).astype('float32')*weight;y,x=atlas.corner(r,s);y,x=round(y),round(x);h=len(ok)
    if y<0 or x<0 or y+h>n or x+h>n:return
    z=slice(y,y+h),slice(x,x+h);w[z]+=ok;a[z]+=v*ok[...,None];b[z]+=v*v*ok[...,None]
def result(sums):
    w,a,b=sums;k=np.maximum(w,1)[...,None];m=a/k;return m.astype('float32'),(b/k-m*m).clip(0).astype('float32'),w.astype('float32')
def build(rows):
    sums=empty()
    for q in rows:add(sums,*q)
    return result(sums)
if __name__=='__main__':
    own=sorted(sum([glob.glob(f'data/{k}[0-9]*.jpg') for k in 'cd'],[]));rows=session(own[::2]);print(len(rows),'certain frames')
    pick=lambda d,a,z,n,k=(0,):[(f,k) for f in sorted(glob.glob(f'data/{d}/[0-9]*.jpg')) if a<t(f)<z][::n]
    pool=[(f,(0,)) for f in own[::4]]+pick('live',57,118,3)+pick('live',255,541,6)+pick('trip',0,283,3)+pick('live2',36,104,3)
    turned=pick('live',572,600,3,range(8))+pick('live2',104,134,3,range(8))
    wall=[(f,22.6,15.95,0) for f,_ in pick('live',120.5,130.5,2)]          # hard against the rock wall, measured by hand
    for f in glob.glob('data/survey/t_*.png'):          # under the trees and along the wall: right, bottom and blind time are in the name
        r,s,z=map(float,os.path.basename(f)[2:-4].split('_'))
        if z==0 and r<23.1 and s<31:wall+=[(f,r,s,0)]*2
    P=multiprocessing.Pool(4)
    for turn in range(4):
        m=build(rows+wall);rows=[];S=[];now=pool+turned*(turn>1)
        for f,q in sum(P.map(part,[(now[i::4],m) for i in range(4)]),[]):
            if q and q[0]>.55 and q[1]>.15:rows.append((f,q[2],q[3],q[4]));S.append(q[0])
        print('round',turn,len(rows),'of',len(now),'placed, score',np.round(np.percentile(S,[5,50]),2) if S else None,flush=True)
    # The way south to the blue cannon was filmed in one go: each frame is placed on the map so far and extends it for the next.
    sums=empty();here=(5.9,1.5);far=[]
    for q in rows+wall:add(sums,*q)
    for f in sorted(glob.glob('data/south/*.png'))[:112]:
        atlas.load(*result(sums));q=atlas.locate(I(f),turns=(0,))
        if q and q[0]>.45 and q[1]>.1 and math.dist(q[2:4],here)<3:here=q[2:4];add(sums,f,*here,0,3);far.append((os.path.basename(f)[:-4],round(q[0],2),*np.round(here,1).tolist()))
        else:print('skipped',os.path.basename(f),q and np.round(q,2).tolist())
    print(len(far),far[::6]);m=result(sums);np.savez_compressed('area.npz',mean=(m[0]*255).round().astype('uint8'),var=(np.sqrt(m[1])*510).clip(0,255).round().astype('uint8'),seen=np.minimum(m[2],255).astype('uint8'));print(os.path.getsize('area.npz')//1024,'KB')
