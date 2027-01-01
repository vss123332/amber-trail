"""The map: finds the place and the camera heading from one top view, wherever that is around Pine Tree Forest."""
import math,cv2 as cv,numpy as np
from pathlib import Path
_home=Path(__file__).resolve().parent
Q=2            # map cells per tile
SIDE=128       # map size in tiles
CH=8;_f=None;_kept={};_lift=0.
RIGHT,BOTTOM=64.,64.          # map tile of the south-east corner of the field, from the west and the south
R=20           # how far a view reaches, in tiles
def corner(right,bottom):
    """Map row and column of the top left cell of a view taken at this place."""
    return (SIDE-BOTTOM-bottom-R)*Q,(RIGHT-right-R)*Q
def chart(im):
    """What covers the ground around the player, as shares of 8 surfaces per cell, and which cells are visible. im is 640x360."""
    import pinerun as p
    f=p.flat(im);h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));pale=v[(s<45)&(v>0)]
    k=min(1.,max(.42,float(np.percentile(pale,90))/255)) if pale.size>2000 else 1.;v=v/k          # night halves every colour
    grass=(h>45)&(h<85)&(s>85)&(v>98);blue=(h>100)&(h<128)&(s>110)&(v>60)
    parts=(grass,(s<45)&(v>215),blue,((h<7)|(h>172))&(s>140)&(v>80),(h>8)&(h<22)&(s>150)&(v>130),(h>45)&(h<95)&(s>70)&(v<=98),(s<60)&(v<=215)&(v>125),(s<75)&(v<=125)&(v>15))
    m=p.S*p.SPAN;a=slice(m-R*p.S,m+R*p.S);n=2*R*Q
    ok=cv.resize(p._seen[a,a],(n,n),interpolation=cv.INTER_AREA);t=np.stack([cv.resize((q*p._seen)[a,a].astype('float32'),(n,n),interpolation=cv.INTER_AREA) for q in parts],-1)/np.maximum(ok,.01)[...,None]
    ok=(ok>.9).astype('float32');y,x=np.mgrid[:n,:n]-n/2+.5;ok[np.hypot(x,y)<1.7*Q]=0;return t*ok[...,None],ok          # without the player
_N=Q*(SIDE+0)
def load(mean,var,seen):
    global _f
    have=(seen>=3).astype('float32');w=(have[...,None]/(var+.03)).astype('float32');mean=mean.astype('float32');base=(w*mean).sum((0,1))/w.sum((0,1))
    F=lambda a:cv.dft(np.ascontiguousarray(a,'float32'));P=lambda a:[F(a[...,i]) for i in range(CH)];_f=dict(w=P(w),wm=P(w*mean),wmm=F((w*mean*mean).sum(-1)),B=F((w*(mean-base)**2).sum(-1)),have=F(have))
def use(name):
    """Change to the map of a quest field, or with None back to Pine Tree Forest. Returns the size of the flower bed, in tiles from west to east and from south to north."""
    global _f,_lift
    if name not in _kept:
        d=np.load(_home/(f'field_{name}.npz' if name else 'area.npz'));v=(d['var']/510.)**2
        if name:w,h=d['size'];x,y=int(RIGHT*Q),int((SIDE-BOTTOM)*Q);z=slice(y-int(Q*h),y),slice(x-int(Q*w),x);v[z]=np.maximum(v[z],.4)          # gathered flowers turn white: what lies around the bed counts more
        load(d['mean']/255.,v,d['seen'].astype('float32'));_kept[name]=_f,tuple(map(float,d['size'])) if name else None
    _f,size=_kept[name];_lift=.35 if name else 0.;return size          # field maps come from one short film: the fit is lower there, but the best place still stands out
def ready():
    if _f is None:use(None)
def _spin(a,k):return a if k==0 else cv.warpAffine(a,cv.getRotationMatrix2D((a.shape[1]/2-.5,a.shape[0]/2-.5),45*k,1),(a.shape[1],a.shape[0]),flags=cv.INTER_LINEAR)
def scores(t,ok):
    """Fit of a view at every place on the map: 1 is perfect, 0 no better than the average colours."""
    def F(a):b=np.zeros((_N,_N),'float32');b[:a.shape[0],:a.shape[1]]=a;return cv.dft(b)
    mul=lambda a,b:cv.mulSpectrums(a,b,0,conjB=True);back=lambda f:cv.dft(f,flags=cv.DFT_INVERSE|cv.DFT_SCALE|cv.DFT_REAL_OUTPUT);M=F(ok);s=mul(_f['wmm'],M)
    for i in range(CH):a=t[...,i];s+=mul(_f['w'][i],F(a*a))-2*mul(_f['wm'][i],F(a))
    miss=back(s);full=back(mul(_f['B'],M));seen=back(mul(_f['have'],M))/max(1,ok.sum())
    n=_N-t.shape[0];g=1-miss/np.maximum(full,1e-3);g[(seen<.6)|(full<.15*np.median(full[seen>.6]) if (seen>.6).any() else True)]=-1;return g[:n,:n]
def _peak(r,i):
    if not 0<i<len(r)-1 or min(r[i-1],r[i+1])<=-1:return 0.
    d=r[i-1]-2*r[i]+r[i+1];return float(.5*(r[i-1]-r[i+1])/d) if d<0 else 0.
def locate(im,turns=range(8)):
    """(fit, lead over the next best place, tiles to the east edge, tiles to the south edge, 45 degree turns to the right that face north), or None."""
    q=_locate(im,turns)
    if (q is None or q[0]<.6) and np.median(im)<105:          # night, with something bright at the side: the ground alone has to be judged brighter
        z=_locate(np.minimum(im.astype('uint16')*11//5,255).astype('uint8'),turns)
        if z and (q is None or z[0]>q[0]):return z
    return q
def _locate(im,turns):
    ready();t,ok=chart(im);best=[]
    if ok.sum()<100:return None
    for k in turns:
        a,m=_spin(t,-k),_spin(ok,-k);m=(m>.9).astype('float32');a=a*m[...,None];g=scores(a,m)
        for _ in range(2):
            y,x=np.unravel_index(g.argmax(),g.shape);v=float(g[y,x])
            if v<=-1:break
            best.append((v,RIGHT-R-(int(x)+_peak(g[y],x))/Q,SIDE-BOTTOM-R-(int(y)+_peak(g[:,x],y))/Q,k));g[max(0,y-3*Q):y+3*Q+1,max(0,x-3*Q):x+3*Q+1]=-1
    if not best:return None
    best.sort(reverse=True);b=best[0];return b[0]+_lift,b[0]-(best[1][0] if len(best)>1 else 0.),b[1],b[2],b[3]
