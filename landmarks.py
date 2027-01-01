"""The numbered pads of the map as way marks: white discs with a coloured ring and a coloured sign. Each has its own profile (ink, shape of its sign), so that one is never taken for another."""
import math
from pathlib import Path
import cv2 as cv,numpy as np
INK={'red':((0,9),(171,180)),'teal':((84,99),),'green':((60,83),),'blue':((102,124),)}          # hues, 0 to 180
RADIUS=2.2          # tiles, without the ring: walks past pads 4, 5 and 15 at a known speed agree on it
SEEN=.84          # how well a sign has to fit its profile. Real ones 0.87 to 1.0, everything else 0.76 at most
_signs=None
def _ink(h,s,v,name,light):
    m=np.zeros(h.shape,bool)
    for a,b in INK[name]:m|=(h>=a)&(h<=b)
    return m&(s>95)&(v>45*light)
def discs(im):
    """[(east, north, size, ink, share, sign)] of every disc in a 640x360 view from above: tiles from the player as they look at full zoom, how large it looks against its true size (the camera comes closer near walls; true tiles are the first two divided by it), the colour of its sign, and the sign itself as a 32x32 mask."""
    import pinerun as p
    f=p.flat(im);h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));mid=p.S*p.SPAN;pale=v[(s<45)&(p._seen>0)];light=min(1.,max(.3,float(np.percentile(pale,97))/255)) if pale.size>300 else 1.;out=[]
    for least,pure in ((150,66),(115,66),(85,66),(150,26)):          # a pad can lie half in the shadow of a building, or on pale ground that only counts as white at first sight
        white=((s<pure)&(v>least*light)&(p._seen>0)).astype('uint8');white=cv.morphologyEx(white,cv.MORPH_OPEN,np.ones((3,3),'uint8'))
        for c in cv.findContours(white,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)[0]:
            if len(c)<60:continue
            (x,y),r=cv.minEnclosingCircle(c);fit=cv.contourArea(cv.convexHull(c))/(math.pi*r*r)
            if not 17<r<130 or fit<.74:continue
            a,b=max(0,int(x-r)),max(0,int(y-r));z=slice(b,int(y+r)+1),slice(a,int(x+r)+1);part=white[z];yy,xx=np.mgrid[b:b+part.shape[0],a:a+part.shape[1]];core=np.hypot(xx-x,yy-y)<.74*r
            if part[core].mean()<.42:continue
            inks={k:_ink(h[z],s[z],v[z],k,light)&core for k in INK};k=max(inks,key=lambda q:inks[q].sum());share=float(inks[k].sum()/max(1,core.sum()))
            if not .03<share<.42:continue
            e,n=(x+.5-mid)/p.S,(mid-y-.5)/p.S;q=16/(.74*r);m=cv.warpAffine(inks[k].astype('float32'),np.float32([[q,0,16-q*(x-a)],[0,q,16-q*(y-b)]]),(32,32),flags=cv.INTER_AREA);same=next((i for i,o in enumerate(out) if math.dist((e,n),o[0][:2])<2),None)
            if same is None:out.append(((e,n,r/p.S/RADIUS,k,share,m),fit))
            elif fit>out[same][1]:out[same]=((e,n,r/p.S/RADIUS,k,share,m),fit)
    return [q for q,_ in out]
def turned(m,k):
    """A square mask turned k times 45 degrees to the left."""
    return m if k%8==0 else cv.warpAffine(m,cv.getRotationMatrix2D((15.5,15.5),45*k,1),(32,32))
def alike(a,b):
    a,b=(cv.GaussianBlur(q.astype('float32'),(0,0),1.1) for q in (a,b));a,b=a-a.mean(),b-b.mean();return float((a*b).sum()/math.sqrt(float((a*a).sum()*(b*b).sum())+1e-6))
# name: (ink, when the camera is turned right this often from the Rose Field map's north, the sign stands upright)
PADS={'4':('red',2),'3':('red',2),'8':('teal',0),'25':('blue',0)}
def signs():
    global _signs
    if _signs is None:d=np.load(Path(__file__).resolve().parent/'signs.npz');_signs={k:d[k].astype('float32')/255 for k in d.files}
    return _signs
def pads(im,heading):
    """{name: (east, north, size, fit)} of the known pads in view, with the camera turned right heading times from north."""
    out={}
    for e,n,size,ink,_,m in discs(im):
        for k,(want,up) in PADS.items():
            if ink!=want:continue
            fit=alike(m,turned(signs()[k],heading-up))
            if fit>SEEN and fit>out.get(k,(0,0,0,0))[3]:out[k]=(e,n,size,fit)
    return out
def find(im):
    """(how often the camera is turned right from north, name of the pad) of the clearest sign in view, or None. An 8 looks the same upside down, so it counts as facing north or east."""
    best=(SEEN,None)
    for _e,_n,_z,ink,_,m in discs(im):
        for k,(want,up) in PADS.items():
            if ink!=want:continue
            for h in range(8):
                fit=alike(m,turned(signs()[k],h-up))-(.02*(h>=4) if k=='8' else 0)
                if fit>best[0]:best=(fit,(h,k))
    return best[1]
