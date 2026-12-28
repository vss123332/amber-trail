# Renders spinning token coins onto real field frames. Net input: 640x480 = the 800x600 area around the player in a 1280x720 frame.
import numpy as np,cv2 as cv,glob
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
files=sorted((ROOT/'icons').glob('*.webp'))
names=[f.stem.split('_Token')[0].replace('_',' ') for f in files]
icons=[np.asarray(Image.open(f).convert('RGBA').resize((64,64),Image.Resampling.LANCZOS)).astype('float32') for f in files]
def roi(f):
    im=cv.cvtColor(cv.imread(str(f)),cv.COLOR_BGR2RGB)
    return cv.resize(im[60:660,240:1040],(640,480),interpolation=cv.INTER_AREA)
def frames():
    out=[]
    for tag,lo,hi in (('a',0,18),('b',0,58),('c',0,999),('d',0,999)):
        out+=[f for f in sorted((ROOT/'data').glob(tag+'[0-9]*.jpg')) if lo<=int(f.stem[1:])<hi]
    return out+sorted((ROOT/'data').glob('map[0-5].png'))+sorted((ROOT/'data').glob('night*.png'))
def coin(rng,k,radius,big=False):
    # returns RGBA patch; tilt 0 = facing the camera, 90 = edge on
    ic=icons[k];pad=2*int(radius)+12;c=pad/2
    tilt=rng.uniform(0,.4) if big else np.arccos(rng.uniform(0,.55))   # upright coins seen from above are slivers; collected ones pop up face-on
    ang=rng.uniform(0,2*np.pi);spin=rng.uniform(0,2*np.pi);flip=-1 if rng.random()<.5 else 1
    minor=max(.06,np.cos(tilt));thick=radius*rng.uniform(.18,.36)*np.sin(tilt)
    ax=np.array([np.cos(ang),np.sin(ang)]);ay=np.array([-ax[1],ax[0]])
    R=np.array([[np.cos(spin),-np.sin(spin)],[np.sin(spin),np.cos(spin)]])@np.diag([flip,1])
    A=(np.outer(ax,[1,0])*radius/32+np.outer(ay,[0,1])*radius*minor/32)@R
    def warp(im,shift):
        t=np.array([c,c])+ay*shift-A@np.array([31.5,31.5])
        return cv.warpAffine(im,np.c_[A,t].astype('float32'),(pad,pad),flags=cv.INTER_LINEAR)
    pre=ic.copy();pre[...,:3]*=pre[...,3:]/255
    ring=ic[(ic[...,3]>200)];edge=ring[:,:3].mean(0)*rng.uniform(.35,1.05)
    if rng.random()<.35:edge=ring[rng.integers(len(ring)),:3]*rng.uniform(.5,1.)
    side=np.zeros_like(ic);side[...,3]=ic[...,3];side[...,:3]=edge*side[...,3:]/255
    can=np.zeros((pad,pad,4),'float32')
    for s in np.linspace(thick/2,-thick/2,5):
        lay=warp(side,s);can=lay+can*(1-lay[...,3:]/255)
    lay=warp(pre,-thick/2);lay[...,:3]*=rng.uniform(.75,1.1)
    return lay+can*(1-lay[...,3:]/255)
def paste(rng,im,patch,x,y,alpha):
    p=patch.shape[0];x0,y0=int(round(x-p/2)),int(round(y-p/2));a,b=max(0,x0),max(0,y0);A,B=min(im.shape[1],x0+p),min(im.shape[0],y0+p)
    if A<=a or B<=b:return
    q=patch[b-y0:B-y0,a-x0:A-x0]*alpha;im[b:B,a:A]=q[...,:3]+im[b:B,a:A]*(1-q[...,3:]/255)
def sample(rng,bg,size=320,most=9):
    h,w=bg.shape[:2];x=rng.integers(0,w-size+1);y=rng.integers(0,h-size+1)
    im=bg[y:y+size,x:x+size].astype('float32').copy();pts=[]
    if rng.random()<.5:im=im[:,::-1].copy()
    mirrored=False
    for _ in range(rng.integers(0,most+1)):
        k=rng.integers(len(icons));r=rng.uniform(12.5,17.5);cx,cy=rng.uniform(4,size-4,2)
        if any((cx-a)**2+(cy-b)**2<20**2 for a,b,_ in pts):continue
        paste(rng,im,coin(rng,k,r),cx,cy,rng.uniform(.55,1.) if rng.random()<.35 else 1.);pts.append((cx,cy,k))
    im=im*rng.uniform(.5,1.12) if rng.random()<.4 else im
    if rng.random()<.3:im=cv.GaussianBlur(im,(3,3),rng.uniform(.3,.9))
    return np.clip(im+rng.normal(0,rng.uniform(0,4),im.shape),0,255).astype('uint8'),pts,(x,y)
if __name__=='__main__':
    rng=np.random.default_rng(1);fs=frames();print(len(fs),'frames')
    v=[sample(rng,roi(fs[i]),320,14)[0] for i in rng.integers(0,len(fs),8)]
    Image.fromarray(np.vstack([np.hstack(v[:4]),np.hstack(v[4:])])).save(ROOT/'coins.png')
