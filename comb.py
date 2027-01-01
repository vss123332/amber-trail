"""The backpack as a honeycomb: seven glass cells that fill with honey. Everything that moves follows the measured level: drops only fall while pollen comes in,
and the honey covers exactly the measured share of the glass."""
import math,random
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
SIZE=300
def _hexagon(cx,cy,r):return [(cx+r*math.sin(math.pi*k/3),cy-r*math.cos(math.pi*k/3)) for k in range(6)]
def _cells(size,gap=5.):
    r=size/2/(math.sqrt(3)*1.5+.09);w=math.sqrt(3)*r;c=size/2
    return [(c,c)]+[(c+w*math.cos(math.pi*k/3),c+w*math.sin(math.pi*k/3)) for k in range(6)],r-gap/2
def _mask(size,grow=0.,k=4):
    im=Image.new('L',(size*k,size*k));d=ImageDraw.Draw(im);cells,r=_cells(size)
    for x,y in cells:d.polygon([(a*k,b*k) for a,b in _hexagon(x,y,r+grow)],fill=255)
    return np.asarray(im.resize((size,size),Image.Resampling.LANCZOS),'float32')/255
def _rgb(h):return np.array([int(h[i:i+2],16) for i in (1,3,5)],'float32')
class Comb:
    def __init__(s,size=SIZE,back='#17130c',rim='#c8921f',seed=None):
        s.size,s.rng=size,random.Random(seed);s.shown=s.goal=s.rate=s.t=s.wave=0.;s.drops=[];s.bubbles=[];s.drain=False
        s.x=np.arange(size,dtype='float32');s.y=np.arange(size,dtype='float32')[:,None];s.inside=_mask(size,-3.5);s.edge=np.clip(_mask(size)-s.inside,0,1)[...,None];s.paint(back,rim)
        rows=s.inside.sum(1)[::-1];s.fill=np.concatenate([[0.],np.cumsum(rows)/rows.sum()])          # share of the glass below each height
        wall=np.flatnonzero(s.inside.max(1)>.5);s.top,s.bottom=int(wall[0]),int(wall[-1])
    def paint(s,back,rim):
        """The parts that stand still: glass, wax rim and shine, on the colour of the panel."""
        n=s.size;back,rim=_rgb(back),_rgb(rim);y=(s.y/n)[...,None];inner=s.inside[...,None]
        glow=np.asarray(Image.fromarray(((s.inside+s.edge[...,0]).clip(0,1)*255).astype('uint8')).filter(ImageFilter.GaussianBlur(7)),'float32')[...,None]/255*.16
        im=back*(1-glow)+rim*glow;im=im*(1-inner)+(back*.62+rim*.07)*inner;s.still=im*(1-s.edge)+rim*(1.18-.5*y)*s.edge
        shine=Image.new('L',(n,n));d=ImageDraw.Draw(shine);cells,r=_cells(n)
        for cx,cy in cells:p=_hexagon(cx,cy,r-9);d.line([p[5],p[0]],fill=120,width=3);d.line([p[4],p[5]],fill=60,width=2)
        s.shine=np.asarray(shine.filter(ImageFilter.GaussianBlur(1.2)),'float32')[...,None]/255*.55;s.ready=np.clip(s.still+(255-s.still)*s.shine,0,255);s.cover=inner*.95;s.rim=(np.array([255,232,160],'float32')-s.still)*s.edge
    def height(s,level):
        """Pixels of honey above the bottom of the picture that fill this share of the glass."""
        return float(np.interp(level,s.fill,np.arange(len(s.fill))))
    def set(s,level,draining=False):s.goal=min(1.,max(0.,level));s.drain=draining
    def step(s,dt):
        """Let time pass. The level glides to the measured one; drops and bubbles are born from what really changes."""
        dt=min(.1,dt);s.t+=dt;old=s.shown;s.shown+=(s.goal-s.shown)*(1-math.exp(-dt*2.2))
        if abs(s.goal-s.shown)<.0004:s.shown=s.goal
        s.rate+=((s.shown-old)/max(dt,1e-3)-s.rate)*min(1,dt*3);n=s.size;floor=min(n-s.height(s.shown),s.bottom)
        if s.goal-s.shown>.0008 and len(s.drops)<4 and s.rng.random()<dt*5:s.drops.append([n/2+s.rng.uniform(-9,9),s.top-12.,20.,s.rng.uniform(3.,5.2)])
        for q in s.drops:q[2]+=620*dt;q[1]+=q[2]*dt
        hit=sum(q[1]>=floor for q in s.drops);s.drops=[q for q in s.drops if q[1]<floor];s.wave=min(5.,s.wave*math.exp(-dt*1.7)+1.7*hit)
        if s.drain and s.rate<-.0005:s.wave=max(s.wave,1.2)
        if s.shown>.12 and len(s.bubbles)<5 and s.rng.random()<dt*.55:s.bubbles.append([s.rng.uniform(.2,.8)*n,s.bottom-6.,s.rng.uniform(1.6,3.6),s.rng.uniform(0,6)])
        for q in s.bubbles:q[1]-=(16+7*q[2])*dt
        s.bubbles=[q for q in s.bubbles if q[1]>floor+5]
    def frame(s,still=False):
        """The picture right now, as an RGB image. still leaves out everything that moves."""
        n=s.size;t=s.t;im=s.ready.copy();level=s.goal if still else s.shown;light=np.array([255,240,190],'float32')
        if level>.0005:
            a=0. if still or level>=.999 else .8+s.wave;top=n-s.height(level);line=top+a*.8*(np.sin(s.x*.055+t*2.3)+.55*np.sin(s.x*.118-t*3.1));y0=int(max(0,top-2*a-6));y1=int(min(n,top+2*a+9))
            k=np.clip((s.y[y0:]-top)/(n*.75),0,1);pale,gold,deep=np.array([[232,190,92],[255,184,28],[196,108,6]],'float32')
            rows=((pale+(gold-pale)*min(1.,level*1.15))*(1-k)+deep*k)[:,None];honey=np.repeat(rows,n,1);b=y1-y0;depth=s.y[y0:y1]-line          # richer the fuller it is
            honey[:b]+=(light-honey[:b])*(.6*np.exp(-((depth-1.5)/2.2)**2))[...,None]          # a bright surface
            for x,y,r,p in () if still else s.bubbles:
                x+=2.5*math.sin(t*2+p);z=slice(int(max(y0,y-r-3)),int(y+r+4)),slice(int(max(0,x-r-3)),int(x+r+4));ring=np.clip(1.4-np.abs(np.hypot(s.x[z[1]]-x,s.y[z[0]]-y)-r),0,1)*.5;h=honey[slice(z[0].start-y0,z[0].stop-y0),z[1]];h+=(light-h)*ring[...,None]
            honey+=(255-honey)*s.shine[y0:];c=s.cover[y0:].copy();c[:b]*=np.clip(depth+.5,0,1)[...,None];honey-=im[y0:];honey*=c;im[y0:]+=honey
        for x,y,_v,r in () if still else s.drops:
            z=slice(int(max(0,y-r*2.4-2)),int(max(0,y+r+3))),slice(int(x-r-2),int(x+r+3));q=s.y[z[0]]-y;c=np.clip(r-np.hypot(s.x[z[1]]-x,np.where(q<0,q*.5,q))+.5,0,1)[...,None];im[z]=im[z]*(1-c)+np.array([255,196,54],'float32')*c
        if level>=.9:          # from 90% a calm pulse along the rim, when full a quicker and brighter one
            full=level>=.995;im+=s.rim*((1. if still else .55+.45*math.sin(t*(5.2 if full else 3.2)))*(.85 if full else .5));np.minimum(im,255,out=im)
        return Image.fromarray(im.astype('uint8'))
