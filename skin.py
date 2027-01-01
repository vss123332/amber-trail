"""Drawn parts of the window: icons, honey gradients, the honeycomb backdrop and the graphs. All made here, nothing is loaded."""
import math
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw
def rgb(h):return tuple(int(h[i:i+2],16) for i in (1,3,5))
def hexagon(cx,cy,r,turn=0.):return [(cx+r*math.sin(math.pi*k/3+turn),cy-r*math.cos(math.pi*k/3+turn)) for k in range(6)]
# icons on a 24 x 24 grid, d is a pen: L line, P polygon, C circle, D filled circle, R rounded box, B filled box
ICONS={
 'Dashboard':lambda d:(d.P(hexagon(12,7.2,4.6)),d.P(hexagon(7.6,15,4.6)),d.P(hexagon(16.4,15,4.6))),
 'Fields':lambda d:([d.C(12+4.6*math.sin(k*2*math.pi/5),9.5-4.6*math.cos(k*2*math.pi/5),2.9) for k in range(5)],d.D(12,9.5,1.9),d.L((12,15.8),(12,22))),
 'Vision':lambda d:(d.L(*[(2+20*i/16,12-6.2*math.sin(math.pi*i/16)) for i in range(17)]),d.L(*[(2+20*i/16,12+6.2*math.sin(math.pi*i/16)) for i in range(17)]),d.C(12,12,3.4),d.D(12,12,1.2)),
 'Boosters':lambda d:(d.P([(13.5,2.5),(5,13.5),(11,13.5),(10,21.5),(19,10),(12.8,10)]),),
 'Navigation':lambda d:(d.C(12,12,9),d.F([(16.2,7.8),(13.4,13.4),(7.8,16.2),(10.6,10.6)])),
 'Quests':lambda d:(d.R(5,3,19,21,2),d.L((8.5,8),(15.5,8)),d.L((8.5,12),(15.5,12)),d.L((8.5,16),(13,16))),
 'Tokens':lambda d:(d.C(12,12,8.6),d.P([(12+(5 if k%2==0 else 2.1)*math.sin(math.pi*k/5),12-(5 if k%2==0 else 2.1)*math.cos(math.pi*k/5)) for k in range(10)])),
 'Pattern':lambda d:(d.L((5,19),(5,8),(12,5),(12,16),(19,13),(19,5)),d.D(5,19,2.2),d.D(19,5,2.2)),
 'Slots':lambda d:(d.R(3,8,9.5,16,1.5),d.R(11,8,17.5,16,1.5),d.L((20,9.5),(22,12),(20,14.5))),
 'Statistics':lambda d:(d.B(4,13,7.5,20),d.B(10.2,8,13.7,20),d.B(16.5,4,20,20)),
 'Console':lambda d:(d.R(3,4,21,20,2.5),d.L((7,9),(10,12),(7,15)),d.L((12.5,15.5),(17,15.5))),
 'Discord':lambda d:(d.L((4,5),(20,5),(20,16),(11,16),(7,20),(7,16),(4,16),(4,5)),d.D(9,10.5,1.3),d.D(15,10.5,1.3)),
 'Settings':lambda d:(d.C(12,12,3.1),d.C(12,12,6.6),[d.L((12+6.8*math.sin(k*math.pi/4),12-6.8*math.cos(k*math.pi/4)),(12+9.6*math.sin(k*math.pi/4),12-9.6*math.cos(k*math.pi/4))) for k in range(8)]),
 'Look':lambda d:(d.L(*[(12+6.4*math.sin(a)*(1 if a else 1),14.4-6.4*math.cos(a)) for a in [math.radians(40+280*i/20) for i in range(21)]]),d.L((16.1,9.5),(12,3),(7.9,9.5)),d.L((9,15.5),(10.2,17.8),(12.4,18.4))),
 'play':lambda d:d.F([(8,5),(19,12),(8,19)]),
 'pause':lambda d:(d.B(7,5,10.4,19),d.B(13.6,5,17,19)),
 'stop':lambda d:d.B(6.5,6.5,17.5,17.5),
}
class _Pen:
    def __init__(s,size,color,line):s.k=size*4/24;s.im=Image.new('RGBA',(size*4,size*4));s.d=ImageDraw.Draw(s.im);s.c=color;s.w=max(1,round(line*s.k))
    def at(s,q):return [(x*s.k,y*s.k) for x,y in q]
    def L(s,*q):
        p=s.at(q);s.d.line(p,fill=s.c,width=s.w,joint='curve')
        for x,y in (p[0],p[-1]):s.d.ellipse((x-s.w/2,y-s.w/2,x+s.w/2,y+s.w/2),fill=s.c)
    def P(s,q):s.L(*q,q[0],q[1])
    def F(s,q):s.d.polygon(s.at(q),fill=s.c)
    def C(s,x,y,r):s.d.ellipse([v*s.k for v in (x-r,y-r,x+r,y+r)],outline=s.c,width=s.w)
    def D(s,x,y,r):s.d.ellipse([v*s.k for v in (x-r,y-r,x+r,y+r)],fill=s.c)
    def R(s,a,b,x,y,r):s.d.rounded_rectangle([v*s.k for v in (a,b,x,y)],r*s.k,outline=s.c,width=s.w)
    def B(s,a,b,x,y):s.d.rounded_rectangle([v*s.k for v in (a,b,x,y)],1.1*s.k,fill=s.c)
@lru_cache(300)
def icon(name,size,color,line=1.7):
    p=_Pen(size,rgb(color)+(255,),line);ICONS[name](p);return p.im.resize((size,size),Image.Resampling.LANCZOS)
@lru_cache(200)
def bar(w,h,top,bottom,r,edge=None):
    """A rounded box that fades from one colour to another, with a thin light on its upper rim."""
    k=3;mask=Image.new('L',(w*k,h*k));ImageDraw.Draw(mask).rounded_rectangle((0,0,w*k-1,h*k-1),r*k,fill=255);y=np.linspace(0,1,h*k,dtype='float32')[:,None,None]
    a=np.array(rgb(top),'float32')*(1-y)+np.array(rgb(bottom),'float32')*y;im=Image.fromarray(np.repeat(a,w*k,1).astype('uint8')).convert('RGBA')
    d=ImageDraw.Draw(im,'RGBA');d.rounded_rectangle((k,k,w*k-1-k,h*k-1-k),max(1,r-1)*k,outline=rgb(edge or '#ffffff')+(255 if edge else 70,),width=k*(2 if edge else 1));im.putalpha(mask);return im.resize((w,h),Image.Resampling.LANCZOS)
@lru_cache(8)
def backdrop(w,h,back,line,seed=0):
    """Faint honeycomb that fades out towards the middle of the page."""
    im=Image.new('RGB',(w*2,h*2),back);d=ImageDraw.Draw(im);r=56;a=np.array(rgb(back),float);b=np.array(rgb(line),float);dx,dy=r*math.sqrt(3),r*1.5;row=0;y=0.
    while y<h*2+r:
        x=dx/2*(row%2)
        while x<w*2+r:
            far=min(1.,math.hypot((x/2-w/2)/(w/2),(y/2-h/2)/(h/2)));k=.3*max(0,far-.5)
            if k>.03:d.polygon(hexagon(x,y,r-3),outline=tuple(int(v) for v in a+(b-a)*k),width=2)
            x+=dx
        y+=dy;row+=1
    return im.resize((w,h),Image.Resampling.LANCZOS)
def area(w,h,values,top,color,back,steps=3,line='#444444'):
    """A line over a soft wash. values are the heights in equal steps, None where nothing was measured."""
    k=2;im=Image.new('RGB',(w*k,h*k),back);d=ImageDraw.Draw(im,'RGBA');c=rgb(color)
    for n in range(steps+1):y=round((h-1)*k*(1-n/steps));d.line((0,y,w*k,y),fill=rgb(line)+(110,),width=1)
    n=len(values);Y=lambda v:(h-2)*k*(1-min(1,max(0,v)/max(top,1e-9)))+k;pts=[(i*(w*k-1)/max(1,n-1),Y(v)) if v is not None else None for i,v in enumerate(values)];run=[]
    wash=Image.new('L',im.size);wd=ImageDraw.Draw(wash);strokes=[]
    for p in pts+[None]:
        if p:run.append(p);continue
        if len(run)>1:wd.polygon([(run[0][0],h*k)]+run+[(run[-1][0],h*k)],fill=255);strokes.append(run)
        run=[]
    fade=np.linspace(.42,.03,h*k,dtype='float32')[:,None];m=Image.fromarray((np.asarray(wash)*fade).astype('uint8'));im.paste(Image.new('RGB',im.size,c),(0,0),m);d=ImageDraw.Draw(im)
    for q in strokes:d.line(q,fill=c,width=2*k,joint='curve');x,y=q[-1];d.ellipse((x-7,y-7,x+3,y+3),fill=c)
    return im.resize((w,h),Image.Resampling.LANCZOS)
def nice(top):
    """A round axis end at or above top."""
    if top<=0:return 1.
    e=10**math.floor(math.log10(top));return next(k*e for k in (1,1.5,2,3,4,5,6,8,10) if k*e>=top*.999)
