"""Pine Tree Forest loop: respawn at hive, make honey, red cannon, glide in, gather by sight, repeat.
Routes and cannon timing follow Natro Macro (GPL-3.0). Position comes from the picture, not from timed walking."""
import collections,ctypes as c,json,math,re,subprocess,time as _time
from contextlib import contextmanager
from ctypes import wintypes as w
from pathlib import Path
import cv2 as cv,numpy as np
import atlas,beesmas,booster,buffs,creature,feat,fields,flight,hotbar,nn,patterns,quests,rejoin,screen as display,states,tokens
from PIL import Image
class _Clock:
    """The time as the macro counts it: a pause takes none of it, so that no limit, flight or cooldown runs out meanwhile."""
    lost=0.;held=None;sleep=staticmethod(_time.sleep);time=staticmethod(_time.time);strftime=staticmethod(_time.strftime)
    def monotonic(s):return _time.monotonic()-s.lost
    def paused(s):return s.lost+(_time.monotonic()-s.held if s.held else 0.)          # seconds in pauses so far, the present one included
time=_Clock()
u=c.windll.user32
_at=c.WinDLL('user32').WindowFromPoint;_at.argtypes,_at.restype=[w.POINT],w.HWND
here=Path(__file__).resolve().parent
finder=cv.dnn.readNet(str(here/'finder.onnx'))
cannon_text,blue_text,claim_text=[np.asarray(Image.open(here/f).convert('L')).astype('float32')/255 for f in ('cannontext.png','bluetext.png','claimtext.png')]
_key=(np.abs(np.asarray(Image.open(here/'ekey.png').convert('RGB')).astype('int16')-np.array([238,238,242])).max(2)<10).astype('float32')          # the E key of a prompt
WAY={'W':'forward','S':'back','A':'left','D':'right'}
PROMPT={'hive':'your own hive','cannon':'the red cannon','blue':'the blue cannon','honey':'Make Honey','claim':'a free hive','any':'something to use here','talk':'somebody to talk to','fire':'a cannon','no':'a refusal'}
KEYS=dict(esc=0x1B,enter=0x0D,left=0xBC,right=0xBE,up=0x21,zout=0x4F,space=0x20)
class Lost(Exception):pass
class Astray(Lost):
    """In another field than expected, one the macro has a map of."""
    def __init__(s,field):super().__init__(f'Landed in {quests.NAMES[field]}');s.field=field
class Fell(Lost):
    """The character died and stands at the hive."""
class Offline(Exception):
    """Roblox shows its Disconnected box, or the game loads another server. Not a Lost: nothing in the game can help, so it goes straight to run()."""
LEAST=1000          # how wide the game has to be, in its own pixels
AWAY=900          # seconds a field is left alone after a death there: the Mondo Chick on Mountain Top stays for up to 15 minutes
# fields reached over the snow from Pine Tree Forest: {name: (the field before it, None for the forest, where to leave that one, which way, how many tiles, and the same for the way back)}
STEPS={'pumpkin':(None,(1.,13.),'D',14,(26.,7.),'A',14),'cactus':('pumpkin',(16.,2.),'S',7,(18.,15.5),'W',7)}
WORK={'rose':(14.,26.,4.,15.4),'dandelion':(7.5,13.2,8.,27.)}          # the open part of a field, as tiles from the east (min, max) and south: giant roses hide the rest
FOOT=('spider','strawberry','blueflower')          # quest fields with a walk that arrived in the game
def app():
    # The app runs as __main__; importing it again would load everything twice.
    import sys
    m=sys.modules['__main__']
    if hasattr(m,'barready'):return m
    import AmberTrail
    return AmberTrail

# ---- camera geometry: 70 degree view, steepest pitch (80 degrees), zoomed out. Units are tiles of 4 studs.
W,H=640,360
F=180/math.tan(math.radians(35));SIN,COS=math.sin(math.radians(80)),math.cos(math.radians(80));HEIGHT=15.07
def ground(x,y):
    v=180-np.asarray(y,float);t=HEIGHT/(F*SIN-v*COS)
    return (np.asarray(x,float)-320)*t,(F*COS+v*SIN)*t
ME=float(ground(320,180)[1])
def screen(east,north,a,b):
    """Pixel in an a x b game window of a spot on the ground, in tiles from the player. The reverse of ground()."""
    z=north+ME;d=HEIGHT*SIN+z*COS;k=a/640;return a/2+k*F*east/d,b/2-k*F*(z*SIN-HEIGHT*COS)/d
def in_view(east,north,wide=1.,window=None):
    """Whether the token finder sees this spot: it looks at the middle 800 x 600 of a view 1280 wide."""
    if north<-ME-3:return False
    x,y=screen(east,north,W,H);x,y=(x-320)/wide,(y-180)/wide;return abs(x)<190 and abs(y)<140 and not (window and on_hud(window[0]/2+x*window[1]/H,window[1]/2+y*window[1]/H,*window[:2]))
S,SPAN=10,24
_g=(np.arange(2*SPAN*S)+.5)/S-SPAN
_X,_Z=np.meshgrid(_g,ME-_g);_d=HEIGHT*SIN+_Z*COS
_mx=(320+F*_X/_d).astype('float32');_my=(180-F*(_Z*SIN-HEIGHT*COS)/_d).astype('float32')
def flat(im):return cv.remap(im,_mx,_my,cv.INTER_LINEAR,borderValue=0)
def _cover(w,h):
    """Which part of the ground a 640x360 view really shows: the game's own display keeps its size in pixels, so it covers more of a small window."""
    k=H/h;m=np.full((H,W),255,'uint8');X=lambda x:int(np.clip(round(W/2+(x-w/2)*k),0,W));Y=lambda y:int(np.clip(round(y*k),0,H))
    rects=[(w/2-272,h-152,w/2+320,h),(w/2-328,0,w/2+328,72),(0,0,500 if h>1200 else 620,176 if h>1200 else 158),(w-180,h/2-128,w,h/2+80)]
    if h<=1200:rects+=[(w/2+250,h-108,w/2+385,h),(w-370,h-122,w,h),(w/2-250,h-152,w/2-210,h),(w-80,70,w,130)]          # the round badges, the messages and the help button: small in a large window, not in this one
    for x0,y0,x1,y1 in rects:m[Y(y0):Y(y1),X(x0):X(x1)]=0
    return m
_covers={};_seen=None
def window(w,h):
    """Tell the size of the game window. Everything that compares the ground leaves out the display accordingly."""
    global _hud,_seen
    if (w,h) not in _covers:m=_cover(w,h);_covers[w,h]=m,(flat(m)>200).astype('float32')
    _hud,_seen=_covers[w,h]
window(2560,1440)
_py,_px=np.mgrid[-52:53,-52:53];_pr=np.hypot(_px,_py)
_pads=[[(k/k.sum()).astype('float32') for k in (_pr<R-3,(_pr>R+1)&(_pr<R+4),(_pr>R+8)&(_pr<R+13)&(_px<8))] for R in (24,27,30,33)]
def blue_pad(im,ground=True,reach=None,band=None):
    """_blue_pad, and at night a second look: glowing hive pads outshine the marker, so it is judged as dark as it is."""
    clear=im if ground else unveil(cv.resize(im,(960,540),interpolation=cv.INTER_LINEAR));clear=clear if ground else cv.resize(clear,(W,H),interpolation=cv.INTER_AREA)          # a snow storm fades the blue ring
    return _blue_pad(im,ground,None,reach,band) or (None if ground else _blue_pad(clear,ground,None,reach,band)) or (_blue_pad(im,ground,.55,reach,band) if np.median(im)<105 else None)
def _blue_pad(im,ground=True,dark=None,reach=None,band=None):
    """Tiles east and north from the player to pad 16 beside the blue cannon: a white disc with a blue ring on a dark platform. None when it is not in view.
    With ground=False any white disc with a blue ring, all around: pad 25 beside the red cannon."""
    f=flat(im);h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));pale=v[(s<45)&(_seen>0)];light=dark or (min(1.,max(.42,float(np.percentile(pale,97))/255)) if pale.size>500 else 1.)
    parts=((s<60)&(v>170*light),(h>102)&(h<122)&(s>120)&(v>60*light),(s<60)&(v<150*light)&(v>25*light)&(_seen>0));m=S*SPAN;best=(.25,None)
    y0,x0=(m-100,m-40) if ground else (m-125,m-140)          # pad 16 is only ever ahead or to the right
    hidden=None
    for R,ks in zip((24,27,30,33),_pads):
        q=1.
        for part,k in zip(parts[:3 if ground else 2],ks):q=q*cv.filter2D(part.astype('float32'),-1,k,borderType=cv.BORDER_CONSTANT)[y0:m+125,x0:m+140]
        if reach:yy,xx=np.mgrid[:q.shape[0],:q.shape[1]];q=np.where((np.hypot(xx+x0-m,m-yy-y0)<reach*S)&((band is None)|((m-yy-y0)/S>(band or (0,0))[0])&((m-yy-y0)/S<(band or (0,0))[1])),q,0)
        y,x=np.unravel_index(q.argmax(),q.shape)
        if q[y,x]>best[0]:best=float(q[y,x]),(float(x+x0-m)/S,float(m-y-y0)/S)
        elif not ground and best[1] is None and q[y,x]>.1 and _circle(parts[1],x+x0,y+y0,R)>.75:hidden=(float(x+x0-m)/S,float(m-y-y0)/S)          # a crowd covers the disc, but the ring around it is there
    return best[1] or hidden
def _circle(blue,x,y,R):
    """The share of a circle's way around that is blue: 0.58 and more at real pads, however many bees stand on them, 0.32 at most elsewhere."""
    a=np.radians(np.arange(0,360,5));r=np.arange(R-1,R+6);u=(x+np.outer(np.sin(a),r)).round().astype(int).clip(0,blue.shape[1]-1);v=(y-np.outer(np.cos(a),r)).round().astype(int).clip(0,blue.shape[0]-1);return float((blue[v,u].sum(1)>1).mean())
N=512;_e=np.arange(N)+.5-N/2
_win=(np.outer(np.hanning(N),np.hanning(N))*(1-np.exp(-(_e[:,None]**2+_e[None]**2)/(2*34**2)))).astype('float32')
PIXELS=2*F/(HEIGHT*SIN+ME*COS)       # one tile near the player in a 1280 wide frame
def texture(big):
    """Fine ground detail around the player. The window fades the borders and hides the character."""
    h,w=big.shape[:2];r=round(N/2*w/1280);c=big[h//2-r:h//2+r,w//2-r:w//2+r]
    g=cv.cvtColor(cv.resize(c,(N,N),interpolation=cv.INTER_AREA),cv.COLOR_RGB2GRAY).astype('float32')
    g-=cv.GaussianBlur(g,(0,0),6);g/=np.abs(g).mean()+1.5;return np.clip(g,-4,4)*_win
_a,_b=np.arange(164)+.5-82,np.arange(256)+.5-128
_wide=(np.outer(np.hanning(164),np.hanning(256))*(1-np.exp(-(_a[:,None]**2+_b[None]**2)/(2*13**2)))).astype('float32')
def outlook(big):
    """The wide surroundings from above: field edges, trees and walls. Works where the ground itself is plain."""
    m=S*SPAN;g=cv.cvtColor(flat(big if big.shape[1]==W else cv.resize(big,(W,H),interpolation=cv.INTER_AREA)),cv.COLOR_RGB2GRAY).astype('float32')[m-82:m+82,m-128:m+128]
    g-=cv.GaussianBlur(g,(0,0),8);return np.clip(g/(np.abs(g).mean()+1.5),-4,4)*_wide
def step(before,after,ux,uz,dt):
    """Tiles walked along (ux,uz) between two (texture, outlook) pairs. None when nothing usable moved, 0 when all stood still."""
    calm=True;good=[]
    for a,b,px,py in ((before[0],after[0],PIXELS,PIXELS*.92),(before[1],after[1],S,S)):
        (dx,dy),match=cv.phaseCorrelate(a,b);e,z=-dx/px,dy/py;along,across=e*ux+z*uz,abs(e*uz-z*ux)
        calm=calm and math.hypot(e,z)<.07 and match>.2
        if match>.08 and 2<along/dt<19 and across<.25+.3*along:good.append(along)
    return 0. if calm else float(np.mean(good)) if good else None
def look(big):return texture(big),outlook(big)
def shift(before,after):
    """Tiles walked east and north between two overhead frames, and how well they match (0 to 1)."""
    (dx,dy),match=cv.phaseCorrelate(before,after);return -dx/PIXELS,dy/PIXELS/.92,match
_fade=cv.createHanningWindow((256,256),cv.CV_32F)
def rings(big):
    """The view around its centre with distance on a logarithmic scale, so zooming becomes a shift."""
    g=cv.cvtColor(cv.resize(big,(960,540),interpolation=cv.INTER_AREA),cv.COLOR_RGB2GRAY).astype('float32')[40:500,250:710]
    q=cv.warpPolar(g,(256,256),(230,230),230,cv.WARP_POLAR_LOG);q-=cv.GaussianBlur(q,(0,0),9);return np.clip(q/(np.abs(q).mean()+1.5),-4,4)*_fade
_ray=np.hanning(160)[None].astype('float32')
def dial(big):
    """The ground around the player by direction and distance, so turning the camera becomes a shift."""
    m=S*SPAN-.5;g=cv.cvtColor(flat(cv.resize(big,(W,H),interpolation=cv.INTER_AREA)),cv.COLOR_RGB2GRAY).astype('float32');q,ok=(cv.warpPolar(a,(160,360),(m,m),130,cv.WARP_POLAR_LINEAR) for a in (g,_seen))
    q-=cv.GaussianBlur(q,(0,0),7);return np.clip(q/(np.abs(q).mean()+1.5),-4,4)*ok*_ray
def turned(before,after,pressed):
    """45 degree steps to the right between two dial()s after pressing the key that many times, 0 to 4. Presses get lost but never doubled,
    so more than that is a misreading, and fewer only counts when it fits clearly better."""
    a,b=np.fft.fft(before,axis=0),np.fft.fft(after,axis=0);q=np.fft.ifft((a*np.conj(b)).sum(1)).real/math.sqrt(float((before**2).sum()*(after**2).sum())+1e-6)
    v=[max(q[(k*45+j)%360] for j in range(-3,4)) for k in range(pressed+1)];k=int(np.argmax(v));return k if v[k]>.14 and v[k]>2*v[pressed] else pressed
def shrunk(before,after):
    """How many times smaller the picture became between two rings(): 1 is unchanged, one zoom step is about 1.27."""
    (dx,_),_m=cv.phaseCorrelate(before,after);return math.exp(-dx*math.log(230)/256)
def e_key(pane):
    """Is any "E" prompt on the screen? Told by its pale key with the dark letter, whatever the words next to it say."""
    k=(np.abs(pane[:,30:116].astype('int16')-np.array([238,238,242])).max(2)<10).astype('float32');fit=cv.matchTemplate(k,_key,cv.TM_CCOEFF_NORMED)
    return bool(fit.max()>.8)
def refused(pane):
    """The red banner in the place of a prompt: this cannot be used now, because it is not unlocked or still has to refill."""
    if pane.shape[0]<95 or pane.shape[1]<400:return False
    a=pane.astype('int16');red=(a[...,0]>140)&(a[...,1]<100)&(a[...,2]<100);box=red[24:78,46:394]
    return bool(box.mean()>.6 and (a[24:78,46:394].min(2)>200).mean()>.05 and red[84:92,46:394].mean()<.4)
WIDE=(1.,1.1,1.2,1.3)          # some buffs widen the game's field of view, which shrinks everything around the middle of the screen
def closer(im,k):
    """The picture as it would be with the normal field of view."""
    if k==1:return im
    h,w=im.shape[:2];a,b=round(w/k/2),round(h/k/2);return cv.resize(im[h//2-b:h//2+b,w//2-a:w//2+a],(w,h),interpolation=cv.INTER_LINEAR)
def sure(q):
    """A place on the map that cannot be mistaken for another one."""
    return q is not None and (q[0]>.5 and q[1]>.2 or q[0]>.8 and q[1]>.12 or q[0]>.42 and q[1]>.4)
class Position:
    """Tiles from the snow east of the field and from the snow south of it. Negative beyond them."""
    def __init__(s,right=9.4,bottom=20.):s.right,s.bottom,s.seen,s.odd,s.last=right,bottom,time.monotonic(),0,None
    def fix(s,q):
        """Take over what the map says. Near the expected place a rough match is enough, a jump has to be certain and seen three times."""
        if q is None:return False
        far=math.dist((q[2],q[3]),(s.right,s.bottom))>2.5
        if not sure(q) and (far or q[0]<.15 or q[1]<.1):return False
        off=(q[2]-s.right,q[3]-s.bottom);s.odd=0 if not far else s.odd+1 if s.last and math.dist(s.last,off)<5 else 1;s.last=off if far else None          # three times off by about the same way, not three different places. The way, because the character runs on meanwhile
        if far and s.odd<3:return False
        s.right,s.bottom,s.seen,s.odd=q[2],q[3],time.monotonic(),0;return True
    def moved(s,d,n):
        k=n/math.sqrt(max(1,len(d)))
        s.right+=k*(('A' in d)-('D' in d));s.bottom+=k*(('W' in d)-('S' in d))
def bed(im):
    """The flower field nearest to the player: tiles to its (east, west, north, south) edge, each None when it lies outside the view, or None without a field. im is 640x360."""
    f=flat(im);h,l,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));g=((h>38)&(h<88)&(l>70)&(v>45)).astype('float32')*_seen;k=(25,25);n=cv.blur(_seen,k);on=cv.blur(g,k)/np.maximum(n,.05)
    fine=cv.blur(np.abs(cv.Laplacian(g,cv.CV_32F)),k)/np.maximum(n,.05);m=((on>.3)&(on<.93)&(fine>.35)&(n>.3)).astype('uint8')          # grass with something small on it; bushes and roofs are plain
    c,parts,st,_=cv.connectedComponentsWithStats(m);mid=S*SPAN;best=(0,None)
    for i in range(1,c):
        x,y,a,b,size=st[i];d=max(0,x-mid,mid-x-a)**2+max(0,y-mid,mid-y-b)**2
        if size>=3000 and size/(1+d/900)>best[0]:best=size/(1+d/900),i
    if best[1] is None:return None
    q=parts==best[1];out=[]
    for a,ok,step in ((q,_seen,1),(q,_seen,-1),(q.T,_seen.T,-1),(q.T,_seen.T,1)):          # columns to the east and west, rows to the north and south
        on=a.sum(0)>.4*np.maximum(np.percentile(a.sum(0)[a.any(0)],80),1);w=np.flatnonzero(on);e=int(w[-1] if step>0 else w[0]);rows=a[:,max(0,min(e-20*step,e)):max(e-20*step,e)+1].any(1)
        z=e+18*step;out.append((e-mid)*step/S if 0<=z<len(on) and ok[rows,z].mean()>.7 else None)          # the ground behind the edge has to be in view too
    return tuple(out)
def inward(rim,near=6.):
    """The keys that lead away from the sides of the flower bed that are close, for bed()'s (east, west, north, south). Both sides of a pair close says nothing."""
    if rim is None:return ''
    e,w_,n,s_=(99. if v is None else v for v in rim);return ('D' if w_<near<=e else 'A' if e<near<=w_ else '')+('S' if n<near<=s_ else 'W' if s_<near<=n else '')
def open_ground(right,bottom):
    """The same spot, moved out from under the big tree in the north-west: it hides the character and pushes the camera in."""
    return (min(right,10.5),bottom) if bottom>17.5 else (right,bottom)

# ---- token finder
_net={k:v.astype('float32') if v.dtype.kind=='f' else v for k,v in np.load(here/'tokens.npz').items()}
_nets=[{k:_net[k][i] for k in 'mu sd a b c d e f'.split()} for i in range(len(_net['a']))];KINDS=tokens.ORDER;NAMES=tuple(str(n) for n in _net['names'])
group=tokens.group
def on_hud(x,y,w,h):
    """Whether the game's own display lies over this pixel of a window w x h. It keeps its size in pixels, so in a small window it covers much of the field."""
    m=abs(x-w/2);return y<62 and m<310 or y<104 and x<38*buffs.MOST or y<160 and x<350 or y>h-112 and m<272 or y>h-145 and -285<x-w/2<-215 or y>h-104 and w/2+255<x or y>h-130 and x>w-370
def find_tokens(big,least=.35,raw=None):
    """Returns [(score, east, north, x, y, kinds)] in tiles relative to the player; x,y are 640x480 view pixels, kinds how likely each of NAMES is: all low while the coin shows its edge.
    The finder looks for round things, a second look at each of them drops numbers, bees and signs. raw: (width, height, how much wider the view is) of the real window, to leave out the game's display."""
    hh,ww=big.shape[:2];k=ww/1280
    view=cv.resize(big[round(hh/2-300*k):round(hh/2+300*k),round(ww/2-400*k):round(ww/2+400*k)],(640,480),interpolation=cv.INTER_AREA)
    finder.setInput(cv.dnn.blobFromImage(view,1/255));o=finder.forward()[0]
    p=1/(1+np.exp(-o[0]));peak=(p>=cv.dilate(p,np.ones((3,3),'uint8')))&(p>least);spots=[]
    for gy,gx in sorted(zip(*np.where(peak)),key=lambda q:-p[q])[:40]:
        x,y=gx*8+4+8*o[1,gy,gx],gy*8+4+8*o[2,gy,gx]
        if not any(math.dist((x,y),q[1:])<15 for q in spots):spots.append((float(p[gy,gx]),float(x),float(y)))
    if raw:k0=raw[1]/hh/raw[2];spots=[q for q in spots if not on_hud(raw[0]/2+(q[1]-320)*1.25*k*k0,raw[1]/2+(q[2]-240)*1.25*k*k0,*raw[:2])]
    if not spots:return [],view
    b=22*k;cuts=[]
    for _,x,y in spots:
        X,Y=ww/2+(x-320)*1.25*k,hh/2+(y-240)*1.25*k;cuts.append(cv.warpAffine(big,np.float32([[1/k,0,21.5-X/k],[0,1/k,21.5-Y/k]]),(44,44),flags=cv.INTER_AREA if k<=1 else cv.INTER_LINEAR) if k<=1.05 else cv.resize(cv.getRectSubPix(big,(round(2*b),round(2*b)),(X,Y)),(44,44),interpolation=cv.INTER_AREA))
    out=[];feats=feat.feats(cuts);find_tokens.cuts={(x,y):c for (_,x,y),c in zip(spots,cuts)}
    for (score,x,y),q in zip(spots,sum(nn.run(w,feats) for w in _nets)/len(_nets)):
        real=float(q[:-2].sum())          # the last two: signs of the Marks that stand in the field, and everything else
        if real<.22:continue          # below a half it may only go on with a token that is known already, see tokens.Memory
        X,Z=ground(320+(x-320)*.625,180+(y-240)*.625);out.append((real*min(1.,score+.4),float(X),float(Z)-ME,x,y,q[:len(NAMES)]))
    return sorted(out,key=lambda q:-q[0]),view

# ---- gauge
BAR=25
def bag(strip):
    """Fill of the pollen gauge from 0 to 1, or None when it is covered. strip is the HUD crop used by barready()."""
    y=app().barready(strip)
    if y is None:          # the see-through frame gets lost on a two-coloured background, but the bar is always at the same place
        y=BAR;a=strip[y+4:y+25].astype('int16')
        if min(np.abs(a[:,i].mean((0,1))-a[:,k].mean((0,1))).mean() for i,k in ((slice(24,28),slice(33,37)),(slice(253,257),slice(245,249))))<25:return None
    row=strip[y+3:y+6,31:251].astype('int16').mean(0)
    if (row[:,2]-row[:,:2].max(1)>45).mean()>.1:return None          # a blue prompt of the game lies over it, for example next to a planter
    sat=row.max(1)-row.min(1)
    # The bar runs from green over a dull olive (about 58 here, near 70% full) to red. The empty part is grey, tinted a little by what lies behind it.
    gap=np.flatnonzero(np.convolve(sat<=35,np.ones(6),'valid')==6);return float(gap[0]/len(sat)) if len(gap) else 1.

def cut(im):
    """The middle 16:9 part of a picture of the window. The game shows more at the sides of a wider one, never less."""
    h,w=im.shape[:2];n=round(h*16/9);return im if w<=n+2 else im[:,(w-n)//2:(w-n)//2+n]
class Pine:
    """One session. check() must raise to stop; say(text) reports; the window handle must stay in front."""
    def __init__(s,h,check,say,speed=25,percent=95,slots=(),glider=True,pattern=None,reach=None,log=lambda t:None):
        """reach: how far tokens may pull the character off the pattern, in tiles. None collects everywhere in the zone, 0 ignores tokens."""
        s.z=1.;s.h,s.say,s.log=h,say,log          # say: one line per stage, log: every check and move
        s.state=states.Machine(log,lambda:time.monotonic());s.ask=check;s.air=0.;s.care=dict(beat=0.,threads=None);s.own=None;s.known=None;s.read=0.;s.faults=collections.deque(maxlen=60);s.trouble=lambda text:None
        s.speed,s.percent=speed,percent/100
        # slots: dicts with key '1'-'7', when 'arrive', 'field' or 'hive', every (seconds) and picture (66x66 RGB)
        s.slots=[dict(q,next=0,note='') for q in slots];s.stage='';s.level=0.;s.glider=glider
        s.path=patterns.route(pattern or patterns.BUILTIN['Middle loop']);s.reach=reach;s.zone=s.EDGE if pattern else s.ZONE
        s.held=set();s.gone=[];s.since=0.;s.mouse=False;s.tokens=0;s.had=0.;s.clue=None;s.cycles=0;s.lost=0;s.bags=0;s.pos=Position();s.view=None;s.view_at=0.;s.pace=speed*1.1/4;s.hand=None;s.touched=0.;s.turning=0;s.turned=False;s.sight=None;s.landed=False;s.enough=False;s.owned=False;s.home=None;s.slot=None;s.votes=[0]*6;s.wide=1.;s.raw=None;s.events=();s.diary=None;s.got=0;s.sized=0.;s.still=(0.,(0.,0.),0);s.dims=None;s.name='Pine Tree Forest';s.mid=patterns.MIDDLE;s.quests=False;s.givers=tuple(quests.GIVERS.values());s.handed=0;s.later={};s.missed={};s.tasks=[];s.skip=();s.order=KINDS;s.ranked=True;s.unwanted=();s.memory=tokens.Memory(NAMES);s.buffs=buffs.Watch();s.dots=None;s.frozen=False;s.astray=None;s.asked=();s.trip=None;s.records=None;s.off=();s.dodge=True;s.rejoins=False;s.cuts=collections.deque(maxlen=rejoin.MOST);s.flight=flight.Recorder();s.guard=creature.Guard(s.log,lambda im:[q[5] for q in quests.recognise([im])])
    farm=None          # the field to work in, None for Pine Tree Forest. The window may change it during a run
    def check(s):
        """Called all the time: raises when the run has to stop, or when the present state takes far too long."""
        s.ask();late=s.state.overdue()
        if late:raise Lost(late)
    def enter(s,stage,state,why=''):s.stage=stage;s.state.enter(state,why)
    def fault(s,ex,then=''):
        """Remember a problem for the console and the AI Vision page."""
        s.faults.append((_time.time(),s.state.key,f'{ex}'));s.flight.keep(s,f'{ex}',then);s.trouble(f'{states.name(s.state.key)}: {ex}'+(f'. {then}' if then else ''))
    # pause
    def paused(s):return time.paused() if hasattr(time,'paused') else 0.
    def grounded(s):return time.monotonic()>s.air          # not in the middle of a flight or a jump
    def photo(s):return cut(display.grab(*s.area(),s.z))
    def rest(s,stopped,wake,why='F6 goes on'):
        """Stand still until the pause ends. Whoever moved the character or the camera meanwhile makes the macro look where it is."""
        held=set(s.held);s.release();began=time.held=_time.monotonic()
        with s.state.during('paused',why):
            s.log('Paused');_time.sleep(.3)          # not before the character has come to rest
            try:before=outlook(s.photo())
            except (Lost,OSError):before=None          # minimised: nothing to compare with later
            while not stopped() and (s.state.hold.is_set() or not wake()):_time.sleep(.05)          # wake: is the game in front again?
            if not stopped():_time.sleep(.4)
            time.held=None;time.lost+=_time.monotonic()-began
        if stopped():return
        (dx,dy),match=cv.phaseCorrelate(before,outlook(s.photo())) if before is not None else ((0.,0.),1.);moved=match<.08 or math.hypot(dx,dy)/S>1.;s.log('Going on'+(', the place has changed' if moved else ''));s.view=None;s.hand=None
        if moved:
            s.turned=True
            if s.stage!='field':raise Lost('Moved during the pause')
            return
        s.held=held          # the mouse stays up: grip() moves it onto the game first
        if u.GetForegroundWindow()==s.h:
            for k in held:s.key(ord(k),True)
    # input
    def key(s,vk,down):
        if down and u.GetForegroundWindow()!=s.h:return          # never into another window
        u.keybd_event(vk,u.MapVirtualKeyW(vk,0),(1 if vk==0x21 else 0)|(0 if down else 2),0)
    def tap(s,k,n=1,hold=.06,gap=.08):
        vk=KEYS.get(k) or ord(k)
        for _ in range(n):
            s.check();s.air=max(s.air,time.monotonic()+1.5) if k=='space' else s.air;s.key(vk,True)
            try:time.sleep(hold)
            finally:s.key(vk,False)
            time.sleep(gap)
    def steer(s,keys):
        s.check();keys=set(keys);now=time.monotonic()
        if keys!=s.held:s.gone.append((''.join(s.held),now-max(s.since,s.view_at)));s.since=now
        for k in s.held-keys:s.key(ord(k),False)
        for k in keys-s.held:s.key(ord(k),True)
        s.held=keys
    def scoop(s,on):
        if on!=s.mouse:u.mouse_event(2 if on else 4,0,0,0,0);s.mouse=on
    def grip(s,first=False):
        """Keep the tool swinging, also after someone used the mouse: a click by hand ends the hold, and the pointer may be anywhere."""
        now=time.monotonic();pt=w.POINT();u.GetCursorPos(c.byref(pt));spot=(pt.x,pt.y);game=u.GetAncestor(_at(pt),2)==s.h
        if spot!=s.hand and not first:s.hand=spot;s.touched=now
        if u.GetAsyncKeyState(2)&32768:s.turning+=1;s.touched=now          # right button held: the camera is being turned
        else:s.turned=s.turned or s.turning>1;s.turning=0
        down=bool(u.GetAsyncKeyState(1)&32768)
        if not game and s.mouse:s.scoop(False);s.touched=now;s.log('Mouse is on another window, letting go')          # else that window would get no clicks
        if s.mouse and down and not first:return
        if not first and now-s.touched<(1. if game else 3.):return          # still in use by hand
        x,y,a,b=s.area()
        for fx,fy in ((.5,.62),(.3,.62),(.7,.62),(.4,.35),(.2,.5)):          # the first spot no other window covers
            p=w.POINT(x+int(a*fx*s.z),y+int(b*fy*s.z))
            if u.GetAncestor(_at(p),2)==s.h:break
        else:return
        if not first:s.log('Mouse is free again, back to hitting flowers')
        u.SetCursorPos(p.x,p.y);u.GetCursorPos(c.byref(pt));s.hand=(pt.x,pt.y);s.mouse=False;s.scoop(True)
    def regrip(s):
        """The game lets go of every key when it loses the focus. Press the held ones again."""
        for k in tuple(s.held):s.key(ord(k),False);s.key(ord(k),True)
        s.scoop(False)
    def realign(s):
        """The camera was moved, or the place is unknown: find both again instead of giving the trip up."""
        s.steer('')
        if not s.find_field():raise Lost('Field out of sight')
        s.turned=False;s.say('Gathering')
    def release(s):
        for k in s.held:s.key(ord(k),False)
        s.held=set();s.scoop(False)
    def wait(s,t):
        end=time.monotonic()+t
        while (left:=end-time.monotonic())>0:s.check();time.sleep(min(.05,left))
    # sight
    def area(s):
        """Where the inside of the game is on the screen, and its size in the game's own pixels. s.z of them make one screen pixel."""
        q=display.client(s.h);end=time.monotonic()+3
        while (not q or q[2]<LEAST) and s.state.key!='paused' and time.monotonic()<end:          # minimised since the last look, or just coming back: stand still until it is there
            s.check();_time.sleep(.05);q=display.client(s.h)
        if not q or q[2]<LEAST:raise Lost('The Roblox window is too small. Make it larger, or set the display scale of Windows to 100%')
        if q[2]/max(1,q[3])<1.59:raise Lost('The Roblox window is too narrow for its height. Make it full screen, or at least as wide as 16 to 10')
        s.z=q[4];return q[:4]
    def shot(s):
        s.check();im=display.grab(*s.area(),s.z);s.check();s.raw=im
        if cut_off(im):raise Offline if s.rejoins else app().Finished('Stopped because the game was disconnected. Press Reconnect in Roblox, then start again')
        if loading(im):raise Offline          # moved to another server without a box, as after an update of the game
        window(im.shape[1],im.shape[0]);s.flight.see(s,im)
        dots=im[::24,::24].copy();s.frozen=s.dots is not None and np.array_equal(s.dots,dots);s.dots=dots
        return closer(cut(im),s.wide)
    def thaw(s,most=40):
        """A game that hangs shows the very same picture again and again, and drops every key press. Wait until it goes on."""
        end=time.monotonic()+most;told=False;s.shot()
        while time.monotonic()<end:
            s.wait(.15);s.shot()
            if not s.frozen:return
            if not told:told=True;s.steer('');s.log('The game hangs, waiting')
    def prompt(s,name,strip=None):
        a=app()
        pane=(a.hud(s.h) if strip is None else strip)[40:190,:440]
        seen=a.fullprompt(pane,cannon_text) if name=='cannon' else a.fullprompt(pane,blue_text) if name=='blue' else a.fullprompt(pane,claim_text) if name=='claim' else e_key(pane) and not any(a.fullprompt(pane,t) for t in (cannon_text,blue_text,claim_text,a.honey_text)) and s.offer(pane,name) if name in('any','talk','fire') else refused(pane) if name=='no' else a.maskprompt(pane) if name=='honey' else a.maskprompt(pane) or a.empty_prompt(pane)
        s.log(f'Checking for {PROMPT[name]}: {"found" if seen else "not here"}');s.owned=s.owned or name=='hive' and bool(seen);return seen
    def offer(s,pane,name):
        """Read what E would do: next to another player it sends a trade request."""
        try:t=' '.join(q[5] for q in quests.recognise([cv.resize(pane[:,110:],None,fx=2,fy=2,interpolation=cv.INTER_CUBIC)])).lower()
        except (RuntimeError,OSError,subprocess.SubprocessError):return name in('any','fire')
        s.log(f'E would do: {t}');return bool(re.search(r'talk ?t',t)) if name=='talk' else 'cannon' in t if name=='fire' else not re.search('trade|shop|portal|cannon',t)
    def gauge(s,im=None):
        """Fill of the backpack. im is a whole picture of the window that was taken anyway."""
        if im is not None:x=im.shape[1]//2;return bag(im[:124,x+28:x+393])
        return bag(app().hud(s.h)[:124,248:])
    def go(s,d,n,jump=False,until=None):
        """Walk up to n tiles, measured on the ground texture. Stops early at a wall; with jump, tries to hop over it first; with until, as soon as that says yes to a picture.
        Returns (tiles walked, blocked)."""
        k=1/math.sqrt(len(d));ux,uz=k*(('D' in d)-('A' in d)),k*(('W' in d)-('S' in d))
        s.log(f'Moving {" and ".join(WAY[q] for q in d)}, up to {n:g} tiles');old=look(s.shot());done=0;tries=0;stuck=0;hang=0;last=time.monotonic();s.steer(d)
        try:
            while done<n:
                left=n-done
                if left<s.pace*.09 and not until:time.sleep(max(0,left/s.pace-.02));return n,False
                im=s.shot();now=time.monotonic();dt=now-last;last=now
                if until and until(im):return done+min(left,s.pace*dt),False
                new=look(im)
                if dt>1 and not s.frozen:          # a hitch of the computer: how far did it walk meanwhile? The wide view tells, up to 8 tiles
                    (dx,dy),m=cv.phaseCorrelate(old[1],new[1]);done+=max(0.,-dx/S*ux+dy/S*uz) if m>.12 else s.pace*min(dt,3);old=new;continue
                along=step(old,new,ux,uz,dt);old=new
                if along==0:
                    if s.frozen:hang+=dt;s.steer('' if hang>1 else d)
                    if s.frozen:
                        if hang<300:continue
                        raise app().Finished('Stopped because the game hangs')          # a recovery would press keys into it, and a reset could delete the bag once it goes on
                    if hang:hang=0;s.steer(d);continue
                    stuck+=min(.3,dt)
                    if stuck<.6:continue
                    if not jump or tries>=3:s.log(f'Blocked after {done:.1f} tiles');return done,True
                    s.log('Something in the way, jumping');s.tap('space',hold=.15,gap=0);s.wait(.4);tries+=1;stuck=0;old=look(s.shot());last=time.monotonic();continue
                if along is None:done+=s.pace*dt          # no usable match: go by the pace measured so far
                else:
                    s.pace+=.12*(along/dt-s.pace);done+=along
                    if along/dt>.6*s.pace:tries=0
                stuck=max(0,stuck-dt)
            return done,False
        finally:s.steer('')
    def use(s,when):
        """Press the hotbar slots that are due. A slot is only pressed while it still shows the item it was set up with."""
        now=time.monotonic();due=[q for q in s.slots if q['when']==when and now>=q['next']]
        if not due:return
        s.check();x,y,a,b=s.area();seen=hotbar.read(x,y,a,b,s.z)
        for q in due:
            im=seen[int(q['key'])-1]
            if not hotbar.ready(im):s.log(f"Slot {q['key']}: empty or cooling down");q.update(next=now+5,note='empty or cooling down');continue
            if not hotbar.same(im,q['picture']):s.log(f"Slot {q['key']}: a different item, not pressed");q.update(next=now+3,note='different item, not pressed');s.mismatch(q,im);continue
            s.log(f"Slot {q['key']}: item checked, pressing it");s.tap(q['key'],gap=.15);q.update(next=now+(1e9 if when=='arrive' else q['every']),note='used',used=q.get('used',0)+1)
    # travel
    def respawn(s):
        s.enter('hive','respawn','the backpack is empty');s.wide=1.;s.astray=None;s.landed=False;s.release();s.say('Returning to hive')
        for n in range(3):
            s.log('Resetting character')
            for k in ('esc','R','enter'):s.tap(k,hold=.08,gap=.35)
            s.wait(5)
            for _ in range(16):
                if s.prompt('hive'):return
                s.wait(.5)
            s.shot()          # the keys of a reset do nothing behind the Disconnected box
            if n and s.claim():return          # just joined, or moved to another server unseen: there is no hive to return to yet. The first reset can get lost while the game comes to the front
        raise Lost('Hive prompt not found after respawn')
    def overhead(s):
        s.thaw()
        if s.raw is not None and quests.showing(quests.pane(s.raw)):s.log('Closing the quest log');s.list_open(False)
        s.log('Zooming out, camera to top view');s.tap('zout',12,hold=.06,gap=.05);s.tap('up',9,hold=.06,gap=.05);s.wait(.4)
        # The game drops key presses when it stutters, and every distance depends on the zoom: press on until nothing changes.
        old=rings(s.shot())
        for _ in range(12):
            s.thaw();s.tap('zout',hold=.1);s.wait(.25);new=rings(s.shot());z=shrunk(old,new);old=new
            if abs(z-1)<.05:s.log('Checking zoom: fully out');return
            s.log('Checking zoom: not fully out yet')
    def face_hive(s):
        # From above, the hive wall is a yellow mass on one side of the pad. Turn until it is at the top.
        s.astray=None;s.landed=False;s.overhead();s.tap('right');s.wait(.3)          # the first tap also snaps a dragged camera to a 45 degree step
        s.turns=[]
        for _ in range(8):
            turns=hive_side(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))
            s.turns.append(turns);s.log('Checking hive direction: '+('not clear yet' if turns is None else 'facing the hives' if turns==0 else f'turning {"right" if turns>0 else "left"} {abs(turns)*45} degrees'))
            if turns==0:return
            if turns is None:s.tap('zout',6)          # not at full zoom yet
            else:s.tap('right' if turns>0 else 'left',abs(turns))
            s.wait(.4)
        raise Lost(f'Could not find the hive heading {s.turns}')
    def to_cannon(s):
        # Slide right along the hives until the ramp. Works from any hive slot.
        s.enter('cannon','travel','on the way to '+s.name);s.say('Walking to the red cannon');far=s.to_ramp()
        s.learn(far);s.up_ramp()
    PADS=6          # hives in a row; the first is 5 tiles from the ramp of the red cannon, the others 9 tiles further each
    def settle(s,slot):
        """The own hive as a number: 0 is the one beside the red cannon."""
        s.slot=slot
        if slot is None:s.votes=[0]*s.PADS;s.home=None
        else:s.home=s.LANDING-5-9*slot          # the glider always lands at the same spot
    def learn(s,far,sure=1):
        """The way from the hive to the ramp tells which hive it is. Haste can spoil one measurement, so the most common answer counts."""
        k=round((far-5)/9)
        if abs(far-5-9*k)>3.4 or not 0<=k<s.PADS:return
        s.votes[k]+=sure;best=max(range(s.PADS),key=lambda i:s.votes[i])
        if best!=s.slot or s.home is None:s.settle(best);s.log(f'Your hive is number {best+1} from the red cannon')
    def to_ramp(s):
        """Along the hives to the wall of the ramp. Returns the tiles walked to the right."""
        s.go('W',5);s.log('Looking for the ramp');far,wall=s.go('D',75)
        for _ in range(6):          # the gap between two hives can stop the walk too: only the ramp still does so a step further back
            if not wall:raise Lost('Ramp not found')
            # At the foot of the ramp a step can lift the character instead of stopping it, and then it walked on past the cannon.
            if s.slot is not None:
                if far>5+9*s.slot-3.5:return far
            elif (q:=s.pad(False)) and 2<q[0]<14:return far
            s.go('S',2.5);n,wall=s.go('D',75);far+=n
            if n<5:break          # the next hive is 9 tiles on
            s.go('W',5);n,wall=s.go('D',75);far+=n
        s.go('W',2.5);return far
    def up_ramp(s):
        s.steer('D');s.tap('space',hold=.1,gap=0);s.wait(.32);s.steer('');s.go('W',1.5);east=0.          # tiles to the right of the ramp's foot
        for n in range(40):          # by sight to pad 25 beside the cannon: counted steps ran past it
            if s.prompt('cannon'):
                s.wait(.3)
                if s.prompt('cannon'):return
            q=s.pad(False)
            if q is not None and east+q[0]<1:q=None          # the hive pads are on the left and glow at night
            if q is None:back=east>13;east+=(-1 if back else 1)*s.go('A' if back else 'D',5. if back else .9,jump=True)[0]          # the cannon is 11 tiles on: further than that it was missed
            elif math.hypot(*q)<.7:s.go('SDWA'[n%4],1.,jump=True)
            else:
                k=0 if abs(q[0])>=abs(q[1]) else 1;far=s.go('DA'[q[0]<0] if k==0 else 'WS'[q[1]<0],min(3,max(.6,abs(q[k]))),jump=True)[0];east+=0 if k else math.copysign(far,q[0])
            s.wait(.06)
        s.settle(None);raise Lost('Cannon prompt not found')
    def walk_out(s):
        # Natro's Pine Tree route on foot, for players without a glider.
        s.enter('cannon','travel','on the way to '+s.name);s.say('Walking to Pine Tree Forest');s.go('W',5);s.go('D',75);s.mark('ramp')
        for d,n in (('AS',67.5),('S',31),('D',7.8),('W',10),('A',5),('S',1.5),('D',60),('A',3.75),('S',38),('SD',33)):s.go(d,n);s.mark(f'{d}{n:g}')
        s.arrive()
    def follow(s,steps):
        """Walk a route given as data (importnatro.py). Every walked step is measured. Starts on the own hive pad, facing the hives."""
        held=set();shot=None;s.wide=1.          # shot: since when a flight counts; the view widens for a second or two at a time: away from the maps nothing would correct a wide one
        for q in steps:
            k=q[0]
            if k=='ramp':s.to_ramp()
            elif k=='cannon':s.up_ramp()
            elif k=='pad':s.onto_pad(*q[1:])
            elif k=='yellow':s.yellow()
            elif k in('leap','spring'):s.climb(q[1],q[2],k=='spring')
            elif k=='at':s.goto(q[1],q[2],12)          # a spot on the map of the field, in tiles from its east and south edge
            elif k=='go':
                shot=None
                s.go(q[1] or ''.join(held),q[2])
                if held:s.steer(held)
            elif k=='turn':shot=None;s.steer(held);s.tap('right' if q[1]>0 else 'left',abs(q[1]));s.wait(.3)
            elif k=='wait':
                if shot is None:s.wait(q[1])
                else:shot+=q[1];s.until(shot)
            elif k=='tap':shot=None;s.tap(q[1],q[2],hold=.1)
            elif k=='jump':s.steer(q[1]);s.tap('space',hold=.1,gap=0);s.wait(.15+q[2]/s.pace);s.steer('');s.wait(.5)
            elif q[1] in WAY:(held.add if k=='down' else held.discard)(q[1]);s.steer(held)
            elif k=='down' and q[1]=='E':shot=s.fire(held)
            elif k=='down':s.tap(q[1],hold=.1,gap=0)          # space is only ever tapped
        s.steer('')
    def stride(s,n):
        """Wait for n tiles at the speed the game shows, whatever stops the character on the way."""
        a=app();left=4.*n;last=time.monotonic();speed=a.read_speed(s.h,s.speed);look=last
        while left>0:
            s.check();time.sleep(.02);now=time.monotonic();left-=speed*(now-last);last=now
            if now-look>.25:look=now;speed=a.read_speed(s.h,s.speed)
    def climb(s,keys,n,late=False):
        """Up a step as high as a jump: with the keys held from the start, or late, pressed only in the air (Natro's way)."""
        s.log(f'Climbing {" and ".join(WAY[q] for q in keys)}')
        if not late:s.steer(keys)
        s.tap('space',hold=.3 if late else .2,gap=0);s.steer(keys);s.stride(n);s.steer('');s.wait(.25)
    def yellow(s):
        """From the wall north of the yellow cannon to its pad 12, always by sight, and wait for its prompt."""
        for _ in range(10):          # level with the pad, which lies to the south-east
            q=next((q for band in ((-2.5,2.5),(-5,-2.4),(-8,-4.9)) if (q:=s.pad(False,17,band)) and q[0]>7),None)          # pad 10 lies 5 tiles south of it and Science Bear's 11 north: the first one from the north is right
            if q is None:s.go('S',2);s.wait(.4);continue          # the roof over the north end pushes the camera in: step out from under it
            if abs(q[1])<.8:break
            s.go('WS'[q[1]<0],max(.5,min(4,abs(q[1])-.3)));s.wait(.1)
        else:raise Lost('Yellow cannon not in sight')
        for _ in range(4):
            if s.prompt('fire'):return
            s.go('D',12);s.climb('D',3)
            if s.prompt('fire'):return
            q=s.pad(False,6)
            if q is not None:
                for d,n in (('DA'[q[0]<0],abs(q[0])),('WS'[q[1]<0],abs(q[1]))):
                    if n>.5:s.go(d,min(3,n))
        raise Lost('No cannon here')
    def onto_pad(s,reach=None):
        """To the middle of the white pad with the blue ring in sight: from there the next steps are exact."""
        left=None;blind=0
        for n in range(16):
            q=s.pad(False,reach)
            if q is not None:left=list(q)
            elif left is None or max(map(abs,left))>=1.6:          # near it, the character, its bees and other players hide the pad: on by the way that was left
                blind+=1
                if blind>4:raise Lost('Way marker not in sight')
                s.wait(.4);continue
            if max(map(abs,left))<(.7 if n<6 else 1.1):return          # with haste the shortest step carries further than that
            k=0 if abs(left[0])>=abs(left[1]) else 1;v=left[k];far=s.go('DA'[v<0] if k==0 else 'WS'[v<0],min(6,max(.5,abs(v)*(1 if n<6 else .6))))[0];left[k]-=math.copysign(far,v);s.wait(.1)
        raise Lost('Way marker not reached')
    def visits(s,keys=None):
        """Event stops that are due, or the ones a quest asks for. Only with an empty bag: the way back is a reset."""
        for key in s.diary.due(s.events if keys is None else keys) if s.diary else ():
            if s.enough or not s.empty():return
            if key in beesmas.BOOST:s.boost(key);continue
            name,_,rest,loot=beesmas.STOPS[key];soon=1800;s.enter('event','stop',name+' is due');s.say(f'On the way to: {name}')
            try:
                s.face_hive();s.follow(beesmas.way(key));found=False
                for d in ('','W','S','A','D'):          # the prompt may be a step away
                    if d:s.go(d,1.2);s.wait(.1)
                    if s.prompt('any'):found=True;break
                    if s.prompt('no'):
                        left=booster.time_left(app().hud(s.h)[40:190,:440])
                        if left:soon=left+5;break          # the game says how long it still takes
                        raise Lost('not available for you yet')
                s.mark('event '+key)
                if found:s.tap('E',hold=.1);s.wait(rest);s.follow(loot);s.got+=1;s.diary.done(key);s.say(f'Collected: {name}')
                else:s.diary.done(key,soon);s.say(f'{name} is not ready or was not reached, trying again in {max(1,soon//60)} minutes')
            except Lost as ex:s.release();s.diary.done(key,min(beesmas.STOPS[key][1],7200));s.say(f'{name}: {ex}. Trying again later')
            s.respawn()
    def boost(s,key):
        """To a field booster and back by reset. What happened is told by the game's own prompt and countdown, never by the walk alone."""
        name=beesmas.STOPS[key][0];s.enter('event','stop',name+' is due');s.say(f'On the way to: {name}');s.trip=q=booster.Booster(s,s.records);kind,left=q.run();s.mark('event '+key)
        if kind=='used':s.got+=1;s.diary.done(key,left and left+3);s.say(f'Used: {name}')
        elif kind=='cooling':s.diary.done(key,(left or 600)+3);s.say(f'{name} is cooling down'+(f', {left//60+1} minutes left' if left else '')+'. Nothing was pressed')
        else:s.diary.done(key,booster.SOON);s.say(f'{name}: {left}. Trying again in {booster.SOON//60} minutes')
        level=s.gauge()
        if level is not None and level<.06:s.respawn()
        else:s.come_home()
    def now_far(s):return time.monotonic()-s.pos.seen>2.5          # has the place on the map been lost?
    def raw_view(s):return cut(s.raw)
    # quests
    def click(s,x,y,wheel=0,press=True):
        """A click, or turns of the wheel, at a spot of the game window in pixels."""
        s.check();X,Y,_a,_b=s.area();p=w.POINT(int(X+x*s.z),int(Y+y*s.z))
        if u.GetAncestor(_at(p),2)!=s.h:s.log('Another window covers this spot, not clicking');time.sleep(.35);return
        u.SetCursorPos(p.x,p.y);time.sleep(.08);u.mouse_event(1,1,1,0,0);time.sleep(.08)
        for _ in range(abs(wheel)):u.mouse_event(0x800,0,0,(120 if wheel>0 else -120)&0xffffffff,0);time.sleep(.03)
        if press and not wheel:u.mouse_event(2,0,0,0,0);time.sleep(.06);u.mouse_event(4,0,0,0,0)
        time.sleep(.35)
    def questlog(s):
        """All quests in the log of the game, or None when it could not be read to its end."""
        s.log('Reading the quest log')
        for _ in range(3):
            if not s.list_open(True):s.log('The quest log did not open');continue
            s.click(150,360,60);s.wait(.3);panes=[quests.pane(s.shot_raw())];at=[0];end=0;step=quests.turns(panes[0])
            for _ in range(60):
                s.click(150,360,-step)
                for _ in range(5):          # a bee over the text, or the list still moving: look again
                    new=quests.pane(s.shot_raw());far=quests.scrolled(panes[-1],new)
                    if far is not None:break
                    s.wait(.25)
                if far is None:break
                if far:panes.append(new);at.append(at[-1]+far);end=0
                else:
                    end+=1
                    if end==2:break          # twice no further: the end, not a lost turn of the wheel
            q=None
            if end==2:
                try:q=quests.read(panes,at)
                except (RuntimeError,OSError,ValueError,subprocess.SubprocessError) as ex:s.log(f'The quest log could not be read: {ex}')
            else:s.log('The quest log moved in a way that could not be followed')
            if q:break
        else:q=None
        s.list_open(False);return q          # left open it covers the left side of the view, and the macro gets lost
    def list_open(s,want):
        """Open or close the quest log. Its button does either, so look first."""
        for _ in range(4):
            if quests.showing(quests.pane(s.shot_raw()))==want:break
            s.click(82,130);_x,_y,a,b=s.area();s.click(a/2,b/2,0,False);s.wait(.5)          # off the button, or the first swing of the tool presses it again
        else:return False
        return True
    def shot_raw(s):s.shot();return s.raw
    def talk(s):
        """Click through everything a quest giver says."""
        s.tap('E',hold=.1);s.wait(1.5);_x,_y,a,b=s.area()
        for _ in range(60):
            if s.prompt('talk'):return True
            s.click(a/2,b*.8)
        return False
    def visit(s,giver):
        """To a quest giver with an empty bag: hands in what is complete and takes the next quest. The way back is a reset."""
        s.enter('event','stop','a quest bear is due');s.face_hive();r=beesmas.route('gtq-'+giver);s.follow(r.get('walk' if giver in quests.WALK else 'cannon') or r['any'])
        for n in range(14):          # by sight to the pad in front of the bear
            if s.prompt('talk'):break
            q=s.pad(False)
            if q is None or math.hypot(*q)<.7:s.go('WSAD'[n%4],1.2)
            else:k=abs(q[0])<abs(q[1]);s.go('WS'[q[1]<0] if k else 'DA'[q[0]<0],min(1.5,max(.6,abs(q[k]))),jump=True)
            s.wait(.1)
        else:raise Lost('nobody to talk to here')
        s.talk();s.talk()          # the first talk hands in, the second one brings the next quest
    @contextmanager
    def at_field(s,field):
        """Work with the map of a quest field for a while."""
        keep=s.zone,s.path;a,b=s.dims=atlas.use(field);z=s.zone=WORK.get(field,(4.,a-4.,4.,b-4.));s.mid=x0,y0=(z[0]+z[1])/2,(z[2]+z[3])/2;s.name=quests.NAMES[field];s.view=None
        s.path=[(min(z[1],max(z[0],x-patterns.MIDDLE[0]+x0)),min(z[3],max(z[2],y-patterns.MIDDLE[1]+y0))) for x,y in s.path]
        try:yield
        finally:s.release();atlas.use(None);s.dims=None;s.name='Pine Tree Forest';s.mid=patterns.MIDDLE;s.zone,s.path=keep;s.view=None
    def room(s):
        """How much pollen the bag holds, read from its label. None when it cannot be read."""
        im=s.shot_raw();w=im.shape[1]
        try:t=' '.join(q[5] for q in quests.recognise([cv.resize(np.where(im[22:60,w//2:w//2+300].min(2)>200,0,255).astype('uint8'),None,fx=3,fy=3,interpolation=cv.INTER_CUBIC)]))
        except (RuntimeError,OSError,subprocess.SubprocessError):return None
        m=re.search(r'/\s*([\dOoIl][\dOoIl.,]{5,})',quests._digits(t));n=int(re.sub(r'\D','',m[1]) or 0) if m else 0;return n if 10_000<=n<10**12 else None
    cap=1.          # the share of the bag a quest still needs. The level the user chose stays in percent
    def errand(s,field,limit,rest=None):
        """To a quest field, gather there what is still needed, and home again: with pollen on foot or by cannon, without by reset."""
        big=s.room() if rest else None
        if big:s.cap=max(.05,1.1*rest/big+.01);s.log(f'{rest:,} pollen still needed, that is {rest/big:.1f} bags')
        there=False
        try:
            s.name=quests.NAMES[field];s.enter('event','travel','on the way to '+s.name);s.face_hive()
            if field in STEPS:s.name='Pine Tree Forest';s.to_cannon();s.fly();s.cross(field)
            else:r=beesmas.route('gtf-'+field);s.follow(r.get('walk') if field in FOOT else r.get('cannon') or r['any']);s.overhead()
            there=True
            with s.at_field(field):
                s.state.enter('verify','it has arrived')
                if not s.find_field(not s.empty()):raise Lost(f'{s.name} not in sight')
                s.goto(*s.mid,12);s.say(s.gather(limit))
            level=s.gauge()
            if s.empty() or (limit or rest) and level is not None and level<.06 and s.level<.06:return s.respawn()          # quest pollen counts when it is collected: a nearly empty bag is not worth minutes of walking
            s.carry(field)
        except (Astray,Fell):raise
        except (Lost,OSError):
            if there and not s.empty():s.astray=field          # there is pollen, and this field is the best guess for the way home
            raise
        finally:s.cap=1.;s.name='Pine Tree Forest'
    def cross(s,field):
        """From Pine Tree Forest over the snow to a field."""
        before,at,d,n,*_=STEPS[field]
        if before:
            s.cross(before)
            with s.at_field(before):
                if not s.find_field():raise Lost(f'{s.name} not in sight')
                s.goto(*at,12);s.go(d,n,jump=True)
        else:s.goto(*at,12);s.go(d,n,jump=True)
    def back(s,field):
        """The same way back to Pine Tree Forest."""
        while field:
            with s.at_field(field):
                if not s.find_field():raise Lost(f'{s.name} not in sight')
                before,*_,at,d,n=STEPS[field];s.goto(*at,12);s.go(d,n,jump=True)
            field=before
    def elsewhere(s):
        """Not in Pine Tree Forest: which other field is this?"""
        if s.known and s.known.level=='high' and s.known.right is not None and s.known.field in quests.READY and s.known.field!=s.field_key():return s.known.field
        if straight(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))<-.05:s.tap('right');s.wait(.4)          # a diagonal view fits no map well
        im=cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA);best=(0,None)
        try:
            for k in sorted(quests.READY):
                a,b=atlas.use(k);q=atlas.locate(im,(0,2,4,6))
                if sure(q) and q[0]>max(.7,best[0]) and q[1]>.28 and -10<q[2]<a+10 and -10<q[3]<b+10:best=q[0],k
        finally:atlas.use(None)
        return best[1]
    def carry(s,field,tries=3):
        """Home with pollen from a quest field. Several honest tries: a reset would delete it."""
        s.landed=False
        for n in range(tries):
            try:
                with s.at_field(field):
                    s.enter('home','home','there is pollen to bring home');s.say('Bringing the pollen home');s.view=None
                    if (n or tries<3 or time.monotonic()-s.pos.seen>1) and not s.find_field():raise Lost(f'{s.name} not in sight')
                    if field not in STEPS:s.goto(*s.mid,12);s.follow(beesmas.route('wf-'+field)['any'])
                if field in STEPS:s.back(field);s.pos.seen=0;s.come_home()          # from the forest on it is the usual way, with its own tries
                else:s.to_row()
                return
            except Lost as ex:
                if s.prompt('hive'):return
                if n==tries-1:raise
                s.say(f'{ex}. Trying again, the bag still has pollen')
    def seen_quests(s,log):pass          # the window shows them
    def chores(s):
        """Quests before the next normal trip. Starts and ends on the own hive pad with an empty bag."""
        went=None
        for _ in range(12):
            if not s.quests or s.enough or not s.empty():return
            s.visits();log=s.questlog()
            if log is None:s.say('The quest log could not be read, going on without quests');return
            for q in log:          # did the last trip bring anything? If not, it was the wrong place
                for t in q['tasks']:
                    if went and (q['title'],t.get('field'),t['need'])==went[1] and t['done']<=went[2] and t['done']<t['need']:s.later[went[0]]=time.time()+3600;s.say(f'No progress in {quests.NAMES[went[0]]}, leaving it out for an hour')
            went=None;s.tasks=log;s.seen_quests(log);use=[t['use'] for q in log if q['title'] not in s.skip for t in quests.left(q) if 'use' in t and t['use'] not in s.off]
            s.asked=tuple(use)
            if s.diary and s.diary.due(use):s.visits(use);continue          # then the log again: did it count?
            job=quests.plan(log,s.givers,s.later,time.time(),s.skip)
            if job is None:s.log('No quest work right now');return
            kind,what=job[:2];s.say(f'Quest: {job[3]}' if kind=='field' else f'Quest: {job[2]}')
            try:
                if kind=='visit':s.visit(what);s.handed+='complete' in job[2];s.later['visit '+what]=time.time()+(60 if 'complete' in job[2] else 3600);s.respawn()
                else:
                    task=job[4]
                    if 'kill' in task:s.later[f"{task['kill']} {what}"]=time.time()+quests.AGAIN
                    rest=None if 'kill' in task else max(t['need']-t['done'] for q in log if q['title'] not in s.skip for t in quests.left(q) if t is task or t.get('field')==what and 'goo' not in t)
                    s.errand(what,job[2],rest);went=None if 'kill' in task else (what,(job[5],task.get('field'),task['need']),task['done'])
            except Fell as ex:
                s.release();s.flight.keep(s,f'{ex}','That field is left alone for 15 minutes');s.later[what]=time.time()+AWAY;s.lost+=1;s.say(f'Quest: {ex}. Leaving that field alone for {AWAY//60} minutes');s.come_home()
            except Lost as ex:
                s.release();s.flight.keep(s,f'{ex}','It goes home and tries this quest again');k=what if kind=='field' else 'visit '+what;s.missed[k]=n=s.missed.get(k,0)%3+1;s.later[k]=time.time()+(1800 if n==3 else 0);s.lost+=1;s.say(f'Quest: {ex}. Trying this one again '+('in 30 minutes' if n==3 else 'now'))          # a flight lands a little differently every time
                s.come_home()
            s.honey()
    LIFT=.14          # seconds from pressing E to leaving the ground, when the game runs smoothly
    def launch(s,keys=''):
        """Fire a cannon and return the moment the flight counts from. A stutter delays the shot: timed from the key press, the glider then opened too early and came down a field short."""
        small=lambda:cv.resize(s.shot(),(64,36),interpolation=cv.INTER_AREA).astype('int16')
        old=small();s.air=time.monotonic()+9;s.key(ord('E'),True);t=time.monotonic()
        try:
            s.steer(keys)
            while (now:=time.monotonic())-t<3:
                if now-t>.1:s.key(ord('E'),False)
                if np.abs(small()-old).mean()>14:now=time.monotonic();s.log(f'Lift-off after {now-t:.2f} s');return now-s.LIFT
            s.key(ord('E'),False)
            if any(s.prompt(k) for k in ('cannon','blue','fire')):s.air=0.;s.log('The cannon did not fire');return None          # the key press got lost
            return t
        finally:s.key(ord('E'),False)
    def fire(s,keys=''):
        for _ in range(3):
            t=s.launch(keys)
            if t is not None:return t
            s.steer('');s.wait(.4)
        raise Lost('The cannon does not fire')
    def until(s,t):s.wait(max(0,t-time.monotonic()))
    def fly(s):
        s.say('Cannon to Pine Tree Forest');t=s.fire('DS');s.until(t+.925);s.tap('space',2,gap=.05);s.log('Glider open, flying');s.wait(4.5);s.steer('D');s.wait(.5);s.steer('');s.log('Closing the glider, landing');s.tap('space')
        s.wait(1.6);s.arrive()
    def arrive(s):
        s.state.enter('verify','it has landed');s.tap('right',4);s.overhead()
        if not s.find_field():raise Lost('Pine Tree Forest not in sight')
    def walk_home(s):
        # Natro's Pine Tree walking route. Dying empties the backpack, so a bag with pollen must be carried home.
        s.enter('home','home','there is pollen to bring home');s.say('Walking home with the pollen');s.release();s.mark('start')
        s.go('W',31);s.mark('north')
        if not s.go('D',110)[1]:raise Lost('Corner after Pine Tree Forest not found')
        s.mark('east');s.about()
        for d,n in (('W',20),('WA',3),('W',18),('WD',6),('D',6),('W',14),('D',30),('A',2)):s.go(d,n)     # ends in the railing corner
        s.mark('step');s.to_pad()
    def claim(s):
        """Just joined the game: walk to the hives, pass them from the ramp on and take the first free one."""
        s.say('Looking for a free hive');s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)
        blind=0;old=None
        for _ in range(60):
            if s.here(True):s.say('Hive claimed');return True
            to=beam(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA),old)          # several hives can be free: stay with one
            if to is None and old is not None and blind<2:blind+=1;s.go(heading(*old),1.5,jump=True);continue          # the end of the beam is under the character
            if to is None:
                blind+=1;old=None
                if blind>8:break
                s.go('WDSA'[blind%4],2,jump=True);continue          # something hides the beam: look from next to it
            blind=0;old=to[:2];s.log(f'Following a red beam to a free hive, {to[2]:.0f} tiles or more');s.go(heading(*old),max(1.,min(6.,to[2]*.8)),jump=True);s.wait(.15)
        s.log('No free hive found');return False
    def to_row(s):
        """On foot from a quest field: ahead until the hives fill the top of the view, then to the middle of the row, so that no jump leads past its end."""
        stuck=0
        for _ in range(30):
            h,l,v=cv.split(cv.cvtColor(unveil(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA)),cv.COLOR_RGB2HSV));m=((h>14)&(h<31)&(l>150)&(v>45))[40:170];west,east=float(m[:,130:480].any(0).mean()),float(m[:,480:830].any(0).mean())
            if max(west,east)>.7:
                if min(west,east)<.6:s.go('D' if east>west else 'A',10,jump=True)
                return s.to_pad(jump=False)
            stuck=0 if s.go('W',6,jump=True)[0]>4 else stuck+1
            if stuck>5:break          # pushing against a wall: this is not the way
            if stuck:s.go('DA'[stuck%2],3,jump=True)
        raise Lost('Hives not found on the way home')
    def quarter(s,turn=True):
        """Try the next direction: out of a diagonal first, then a quarter turn."""
        odd=straight(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))<-.05
        if odd or turn:s.log('Trying the next direction');s.tap('right',1 if odd else 2);s.wait(.4)
    def here(s,claim=False):
        """Standing on the own pad? With claim, a free one is taken, and also when no own hive was seen in this run: the game only offers one to a player who has none."""
        claim=claim or not s.owned
        if claim and s.prompt('claim'):
            s.wait(.3)
            if s.prompt('claim'):
                s.log('Claiming this hive');s.tap('E',hold=.1)
                for _ in range(12):          # the bees have to move in before it counts as the own hive
                    s.wait(.5)
                    if s.prompt('hive'):break
        if not s.prompt('hive'):return False
        s.wait(.3);return s.prompt('hive')
    def straight_home(s):
        """The glider always lands at the same spot, so the hive found once is always the same way off. False when it is not there."""
        s.log(f'Going straight to the remembered hive, {abs(s.home):.0f} tiles to the {"right" if s.home>0 else "left"}');s.go('S',3.5);at=0.
        for _ in range(2):
            left=s.home-at
            if abs(left)<.7:break
            n,wall=s.go('D' if left>0 else 'A',abs(left));at+=n if left>0 else -n
            if not wall:break
            s.go('S',2.5)          # caught between two hives
        s.go('W',6);s.go('S',4.2)          # the walk can start in a gap between two hives: touch the wall here, then step onto the pads
        for d in 'DDDAAAAAAA ':
            if s.here():s.learn(s.LANDING-at,2);return True
            if d!=' ':n=s.slide(d,1.4)[0];at+=n if d=='D' else -n
        s.log('Not there, looking at every hive');s.settle(None);s.go('W',20);return False
    LANDING=28.7          # tiles from where the glider lands to the ramp
    def slide(s,d,n):
        """A short step sideways, measured from the picture afterwards: with haste it carries up to twice as far as asked. Returns (tiles, blocked)."""
        old=outlook(s.shot());n,wall=s.go(d,n);s.wait(.08);(dx,dy),match=cv.phaseCorrelate(old,outlook(s.shot()));far=dx/S if d=='A' else -dx/S
        return (max(0.,far) if match>.1 and -.5<far<7 and abs(dy/S)<1.5 else 0. if wall else n+.5),wall
    def to_pad(s,jump=True,claim=False):
        """From anywhere in front of the hives: touch the hive wall, then the ramp, then pass every pad from the right."""
        s.log('Looking for the hives')
        for _ in range(4):
            walked=s.go('W',160 if jump else 40,jump=jump)[0]
            if not jump or walked>25:break
            s.go('D',2)          # caught on a fence post before the hives: step aside
        s.mark('hives')
        if s.prompt('hive'):return
        if s.landed and not claim and s.home is not None and s.straight_home():return
        s.go('S',3.5);s.go('D',75);s.mark('side');q=s.pad(False);s.go('A',max(3.,14-q[0]) if q and 0<q[0]<14 else 3.);s.go('W',8);s.go('S',4.2);s.mark('ramp')
        if s.slot and not claim:s.log(f'Going to hive {s.slot+1} from the red cannon');s.go('A',9*s.slot-1.5)
        s.log('Checking the hives one by one');stuck=0
        for _ in range(45):
            if s.here(claim):return          # where it is, is learned on the way to the cannon only: this search may have started anywhere
            n,wall=s.slide('A',1.4);stuck=stuck+1 if wall else 0
            if stuck>2:break          # a wall: past the last hive, or not along the hives at all
        s.settle(None);raise Lost('No free hive here' if claim else 'Own hive not found on the way home')
    def glide_home(s):
        """Blue cannon south of Pine Tree Forest, then the glider to the hives."""
        s.enter('home','home','there is pollen to bring home');s.say('Flying home with the blue cannon');s.release()
        for _ in range(5):
            if time.monotonic()-s.pos.seen>1 and not s.find_field():raise Lost('Field out of sight')
            if s.pos.bottom>0 or abs(s.pos.right-s.PATH)>3:s.log('Lining up at the south edge of the field');s.goto(s.PATH,1.5 if s.pos.bottom>0 else s.pos.bottom,12)
            s.log('Walking to the blue cannon');s.goto(s.PATH,s.BLUE,18)
            if math.dist((s.pos.right,s.pos.bottom),(s.PATH,s.BLUE))<1.5:break
            s.pos.seen=min(s.pos.seen,time.monotonic()-2)          # not there: look again from scratch
        else:raise Lost('Could not get beside the blue cannon pad')
        s.mark('field');s.to_blue()
    def about(s):
        """Turn the camera half around, and look whether it did: the game drops key presses when it stutters."""
        left=4
        for _ in range(4):
            old=dial(s.shot());s.tap('right',left);s.wait(.4);k=turned(old,dial(s.shot()),left);left-=k
            if not left:return s.log('Checking the camera: turned around')
            s.log(f'Camera turned {k*45} degrees, {left*45} to go')
    def square(s):
        """Look for the hives and turn towards them, all the way around if need be. False when none are in view from here."""
        none=0;aimed=False
        for _ in range(16):
            im=cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA);turns=hive_edge(im)
            if turns is None and aimed and straight(im)>.05:turns=0          # just turned to hives seen from the side: from the front other players' things can hide too much of them
            aimed=turns is not None
            s.log('Checking hive direction: '+('no hives in view' if turns is None else 'facing the hives' if turns==0 else f'turning {"right" if turns>0 else "left"} {abs(turns)*45} degrees'))
            if turns==0:return True
            if turns is None:none+=1;turns=1
            s.tap('right' if turns>0 else 'left',abs(turns));s.wait(.4)
            if none==8:break          # once around: back where it started
        return False
    def pad(s,ground=True,reach=None,band=None):return blue_pad(cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA),ground,reach,band)
    def hop(s,d,n):
        """One jump that carries n tiles: the key is let go in the air. Held down until something is measured, haste carried the character across the platform and off its far side."""
        s.log(f'Hopping up, {WAY[d]}');s.steer(d);s.tap('space',hold=.1,gap=0);s.wait(.05+n/s.pace);s.steer('');s.wait(.5)
    PATH,BLUE=6.,-38.6          # the walkway west of the blue cannon, and how far down it pad 16 lies, on the map
    def to_blue(s):
        """From beside pad 16 up onto its platform, and off with the blue cannon. Always by sight of the pad: east of it is a drop."""
        s.log('Stepping up to the blue cannon');s.wide=1.;s.mark('beside');was=None;ring=((0,0),(1,0),(0,1),(1,1),(0,-1),(-1,0));k=blind=0
        def fire():
            if not s.prompt('blue'):return False
            s.wait(.25);return s.prompt('blue')
        for _ in range(45):
            if fire():break
            q=s.pad()
            if q is None:
                blind+=1
                if blind>6:raise Lost('Blue cannon pad out of sight')
                s.wait(.3);continue
            blind=0;e,n=q[0]+ring[k][0],q[1]+ring[k][1]
            if math.hypot(e,n)<.7:k=(k+1)%len(ring);continue
            d,m=('D' if e>0 else 'A',abs(e)) if abs(e)>=abs(n) else ('W' if n>0 else 'S',abs(n));
            still=was is not None and was[0]==d and math.dist(was[1],q)<.4;was=(d,q)          # with haste a short step is over before it can be measured: the pad tells whether it got closer
            if still or s.go(d,min(1.5,max(.5,m)))[1]:s.hop(d,2.2);was=None
            s.wait(.3)
        else:raise Lost('Blue cannon not found')
        s.mark('blue');s.about();s.until(s.fire()+.3);s.tap('space',2,hold=.1,gap=.15)
        s.steer('W');s.log('Glider open, flying to the hives')
        try:s.wait(3.)          # a longer glide ends on the hive roofs
        finally:s.steer('')
        s.tap('space');s.wait(1.2);s.mark('landed');s.landed=True;s.square();s.to_pad(jump=False)
    def mark(s,name):pass       # test hooks
    def mismatch(s,slot,seen):pass
    def honey(s):
        level=s.gauge()
        if level is not None and level<.01 and not s.prompt('honey'):return
        s.enter('honey','convert','the own hive is in reach');s.say('Making honey');start=time.monotonic();pressed=0;clear=0;low=1.;since=start
        while time.monotonic()-start<900:
            s.wait(.5);strip=app().hud(s.h);level=bag(strip[:124,248:]);now=time.monotonic()
            # "Make Honey" is only shown while not converting, so E never cancels a running conversion.
            if s.prompt('honey',strip) and now-pressed>4:s.log('Pressing Make Honey');s.tap('E',hold=.1);pressed=now;s.wait(.3);s.use('hive');continue
            if now-since>150:s.shot();raise Lost('Honey conversion stalled')
            if level is None:s.shot();continue          # no backpack to be seen: disconnected?
            if int(level*20)!=int(s.level*20):s.log(f'Converting pollen, backpack {level*100:.0f}%')
            s.level,s.read=level,_time.monotonic()
            clear=clear+1 if level<.01 else 0
            if clear>=4:s.cycles+=1;return
            if level<low-.004:low,since=level,now
        raise Lost('Honey conversion timed out')
    # gathering
    ZONE=(4.,12.,8.5,19.5)      # default: the middle of the field, in tiles from the snow east (min, max) and south (min, max)
    EDGE=(1.5,14.,1.5,24.)        # with an own pattern: everywhere the position can be read
    def track(s,big=None):
        """Update the position from the next frame: ground motion since the last one, then landmarks. True when a landmark confirmed it."""
        big=s.shot() if big is None else big;now=time.monotonic();small=cv.resize(big,(W,H),interpolation=cv.INTER_AREA);view=outlook(small);dt=now-s.view_at
        if s.view is not None and dt<.8:
            (dx,dy),match=cv.phaseCorrelate(s.view,view)
            if match>.1 and math.hypot(dx,dy)/S<16*dt+.15:s.pos.right+=dx/S;s.pos.bottom+=dy/S
            else:
                for keys,t in (*s.gone,(''.join(s.held),now-max(s.since,s.view_at))):s.pos.moved(keys,s.pace*max(0,t))
        s.view,s.view_at=view,now;s.gone.clear()
        r=fields.near(small,s.field_key(),s.pos.right,s.pos.bottom,min(6.,3+3*(now-s.pos.seen)))          # right 94 to 100 times in 100 on films, where the older map lost the place in every third picture
        if r:
            if (r[0]<.72 or s.wide!=1) and now-s.sized>1.5:r=s.width(r[1],r[2]) or r          # the middle of the view stays right at any width, but not the distances to tokens
            s.pos.right,s.pos.bottom,s.pos.seen,s.pos.odd=r[1],r[2],now,0;return True
        q=atlas.locate(small,(0,))
        if (q is None or q[0]<.6 or s.wide!=1) and now-s.sized>(.5 if q is None or q[0]<.45 else 1.5):q=s.size(q,(0,))
        if s.pos.fix(q):return True
        if s.dims:s.edges(small)
        return False
    def edges(s,im):
        """Between giant flowers and white, gathered ground the map can fail for a while. The rim of the flower bed still tells the place, as long as it fits what is known."""
        b=bed(im)
        if b is None:return
        w,h=s.dims;east,west,north,south=b;p=s.pos
        for name,near,far,size in (('right',east,west,w),('bottom',south,north,h)):
            for v in ([near+.35] if near is not None else [])+([size-far-.1] if far is not None else []):
                if abs(v-getattr(p,name))<2:setattr(p,name,getattr(p,name)*.5+v*.5);p.seen=time.monotonic();break
    def size(s,q,turns):
        """A poor match can mean that the field of view changed: compare the newest picture at every width and keep the best."""
        s.sized=time.monotonic();best=q
        small=cv.resize(cut(s.raw),(W,H),interpolation=cv.INTER_AREA);was=s.wide
        for k in WIDE:
            if k==was:continue
            r=atlas.locate(closer(small,k),turns)
            if r and sure(r) and (best is None or r[0]>best[0]+(.1 if k!=1 else 0)):best,s.wide=r,k          # the normal width needs no lead: a wrong one spoils every distance from there on
        if s.wide!=was:s.log(f'The field of view changed: {s.wide:g} times the normal width');s.view=None
        return best
    def width(s,right,bottom):
        """The widened views again, around a place that is known: the width at which the ground fits best, with the place it gives."""
        s.sized=time.monotonic();small=cv.resize(cut(s.raw),(W,H),interpolation=cv.INTER_AREA);best=None;was=s.wide
        for k in WIDE:
            r=fields.near(closer(small,k),s.field_key(),right,bottom,4.)
            if r and (best is None or r[0]>best[0]+(.1 if best[3]==1 else .03 if best[3]==was else 0)):best=(*r,k)          # a wrong width spoils every distance from there on: the normal one, which is tried first, only gives way to a clear lead
        if best and best[3]!=was:s.wide=best[3];s.view=None;s.log(f'The field of view changed: {s.wide:g} times the normal width')
        return best
    def push(s,keys):
        """The keys to hold now. Walking without getting anywhere: jump first, then step aside for a moment."""
        now=time.monotonic();spot=(s.pos.right,s.pos.bottom);since,at,n=s.still
        if not keys or math.dist(spot,at)>.6:s.still=(now,spot,0);return keys
        if now-since>1+n:
            s.log('Stuck, jumping');s.steer(keys);s.tap('space',hold=.1,gap=0);n+=1;s.still=(since,at,n if n<9 else 0)
        return keys if n<2 or (now-since)%1<.4 else 'WS'[n%2] if keys in('A','D') else 'DA'[n%2]
    def around(s,keys,goal=None):
        """The same way, or the one that keeps clear of hostile creatures. It never leads out of the field."""
        if not s.dodge:return keys
        z=(1.,s.dims[0]-1.,1.,s.dims[1]-1.) if s.dims else (*s.EDGE[:3],17.5);return s.guard.steer(keys,(s.pos.right,s.pos.bottom),s.pace,z,time.monotonic(),goal)          # without the north-west of the forest, where the big tree hides everything
    def gather(s,limit=None):
        s.enter('field','gather',f'the field is confirmed: {s.name}'+(f', {s.known.sure*100:.0f}%' if s.known else ''));s.say('Gathering');s.turned=False;s.clue=None;s.had=0.;s.grip(True);farm=s.farm
        mem=s.memory;mem.clear();way=min(range(len(s.path)),key=lambda i:math.dist(s.path[i],(s.pos.right,s.pos.bottom)));goal=None;full=0;gauge_at=0;placed=False;began=time.monotonic();level=None;waypoint_since=began;last=began;told=None;where=began;idle=(began,-1.,s.tokens);dry=0;threads=s.care['threads'];s.guard.tracks=[];s.guard.state='clear';fought=s.guard.dodges,s.guard.hits
        try:
            while True:
                if s.care['threads'] and s.care['threads']!=threads:threads=s.care['threads'];cv.setNumThreads(threads)          # chosen during the run
                spare=(s.care['beat'] if not s.guard.tracks else 0.)-(time.monotonic()-last)          # with a creature near every look counts
                if spare>0:time.sleep(min(.4,spare))
                big=s.shot();now=time.monotonic();dt=min(.4,now-last);last=now
                s.grip()
                if s.turned:s.log('The camera was moved, lining it up again');s.realign();mem.clear();goal=None;last=waypoint_since=time.monotonic();continue
                sure=s.track(big)
                if s.dodge and s.raw is not None:s.guard.look(cut(s.raw),(s.pos.right,s.pos.bottom),now,s.wide,s.field_key())
                away=now-s.pos.seen
                if away>(2.5 if not s.guard.tracks else 6):s.log('Place unknown, comparing the view with the map');s.realign();mem.clear();goal=None;last=waypoint_since=time.monotonic();continue
                if away>1:s.clue=s.corner() if s.clue is None else s.clue;s.steer(s.push(s.around(heading(s.pos.right-s.mid[0],s.mid[1]-s.pos.bottom))));continue          # something hides the view: on to the middle, which is open
                s.clue=None
                if now>where:where=now+5;s.log(f'Position: {s.pos.right:.1f} tiles from the east edge, {s.pos.bottom:.1f} from the south edge')
                if now>gauge_at:
                    gauge_at=now+.4;level=s.gauge(s.raw);s.log(f'Backpack {level*100:.0f}%') if level is not None and int(level*50)!=int(s.level*50) else None;s.level,s.read=(s.level,s.read) if level is None else (level,_time.monotonic());s.had=level if level is not None and level>.02 else s.had;full=full+1 if level is not None and level>=min(s.percent,s.cap) else 0
                    if full>=3:s.state.enter('full',f'the backpack reached {s.percent*100:.0f}%');return 'Backpack ready'
                    if s.farm!=farm:return 'Another field was chosen'
                    if level is not None and abs(level-idle[1])>.004 or s.tokens!=idle[2] or level is None:idle=now,level if level is not None else idle[1],s.tokens;dry=0
                    elif now-idle[0]>150:          # neither pollen nor tokens: whatever the reason, going on like this is useless
                        s.fault('No pollen for a while','Looking where it is');s.realign();idle=time.monotonic(),level,s.tokens;dry+=1;mem.clear();goal=None;last=waypoint_since=time.monotonic()
                        if dry>=2:return 'No pollen came in here'
                        continue
                    if now-began>600 and s.diary and s.diary.due(s.events if farm else s.asked):return 'Time for a Beesmas stop'          # where tokens turn the pollen into honey, the bag may never get full
                if limit and now-began>limit:return 'Time limit'
                window=(s.raw.shape[1],s.raw.shape[0],s.wide) if s.raw is not None else None;found,view=find_tokens(big,raw=window)
                # remembered in field coordinates, so they survive being hidden for a moment
                here=(s.pos.right,s.pos.bottom);kept=[]
                for f in found:
                    r,q=here[0]-f[1],here[1]+f[2]
                    if s.zone[0]-1<r<s.zone[1]+1 and s.zone[2]-.7<q<s.zone[3]+1 and s.open(r,q)[0]>=r-1:kept.append(f)
                if s.raw is not None:mem.given(s.buffs.look(s.raw,now))
                for t in mem.look(kept,here,now,lambda r,q:in_view(here[0]-r,q-here[1],s.wide,window)):
                    if t['state'] in('confirmed','possible'):s.tokens+=1;s.log(f"{t['kind']} #{t['id']} "+('collected' if t['state']=='confirmed' else 'possibly collected')+f", {s.tokens} tokens")
                for t in mem.items:          # the look at which its picture was clearest
                    if t['hit'] and (c:=getattr(find_tokens,'cuts',{}).get(t.get('at'))) is not None and t['clarity']>t.get('best_pic',0):t.update(pic=c,best_pic=t['clarity'])
                live=[t for t in mem.ready(now) if group(t['kind']) not in s.unwanted and t['kind'] not in s.unwanted and not s.guard.unsafe((t['r'],t['q']),now)]
                if s.reach is not None:live=[t for t in live if s.reach and math.dist((t['r'],t['q']),s.path[way])<=s.reach]
                full_of={n:v[0] for n,v in s.buffs.sure.items()}
                for _ in range(4):          # the best one that can still be reached
                    goal=tokens.choose(live,here,s.pace,s.order if s.ranked else None,told and told['id'],group,full_of,level or 0.)
                    if goal is None or mem.chase(goal,now,here,s.pace):break
                    s.log(f"{goal['kind']} #{goal['id']} does not get closer, leaving it");live=[t for t in live if t is not goal]
                if goal and (told is None or goal['id']!=told['id']):s.log(f"{goal['kind']} #{goal['id']} seen, {math.dist((goal['r'],goal['q']),here):.1f} tiles away")
                told=goal
                if goal:tr,tq=goal['r'],goal['q'];waypoint_since=now
                else:
                    tr,tq=s.path[way]
                    if math.dist(s.open(tr,tq),(s.pos.right,s.pos.bottom))<.9 or now-waypoint_since>4 or s.guard.unsafe(s.path[way],now):way=(way+1)%len(s.path);waypoint_since=now;s.log(f'Following the pattern, point {way+1} of {len(s.path)}')
                if not placed and (math.dist((s.pos.right,s.pos.bottom),s.mid)<3 or now-began>10):
                    for q in s.slots:
                        if q['when']=='arrive':q['next']=0
                    placed=True
                if placed:s.use('arrive');s.use('field')
                tr=min(s.zone[1],max(s.zone[0],tr));tq=min(s.zone[3],max(s.zone[2],tq));tr,tq=s.open(tr,tq)
                keys=s.push(s.around(heading(s.pos.right-tr,tq-s.pos.bottom),(tr,tq)));s.steer(keys)
                s.sight=dict(at=now+getattr(time,'lost',0.),spot=(s.pos.right,s.pos.bottom),keys=keys,pace=s.pace,items=[(t['id'],t['r'],t['q'],t['kind']) for t in live],tokens=[(t['id'],t['r'],t['q'],t['kind'],t['sure'],t['state'],group(t['kind']) in s.order[:3]) for t in mem.items if t['n']>1],ended=[(t['id'],t['r'],t['q'],t['kind'],t['state'],now-t['end']) for t in mem.ended if now-t['end']<1],goal=goal and goal['id'],point=s.path[way],wide=s.wide,**s.guard.shown(now))          # for the markers on the screen
                s.debug(big,view,found,mem.items,goal,level)
        finally:
            s.release();s.sight=None;d,h=s.guard.dodges-fought[0],s.guard.hits-fought[1]
            if d or h:s.log(f'Creatures: stepped aside {d} times, hit {h} times')
    def debug(s,*a):pass
    def calibrate(s):
        """Four short walks in the middle of a field: (studs per second, mean difference between the measured way and the map in tiles)."""
        s.enter('field','locate','measuring');s.overhead();k=s.look_around()
        if k.level!='high' or k.field not in quests.READY and k.field!='pinetree':raise Lost('This place is not recognised as a field with a map. Stand in the middle of one')
        speeds=[];off=[]
        def run():
            if not s.find_field(False):raise Lost('Field out of sight')
            for d in 'WSDAWSDA':
                a=(s.pos.right,s.pos.bottom);t=time.monotonic();n,wall=s.go(d,4);took=time.monotonic()-t;s.wait(.3);q=s.where()
                if q is None or wall or n<2:continue
                b=(q[2],q[3]);off.append(abs(math.dist(a,b)-n));speeds.append(4*n/took);s.pos=Position(*b)
        if k.field=='pinetree':run()
        else:
            with s.at_field(k.field):run()
        if len(speeds)<4:raise Lost('Something was in the way of the walks')
        return float(np.median(speeds)),float(np.mean(off))
    def look_around(s,most=4,views=True):
        """Which field is this? One certain look is enough, a likely one is checked with more pictures, and a doubtful one stays without an answer."""
        seen=fields.Memory(60.);own=s.own.pool() if s.own and views else ();q=None
        for n in range(most):
            s.shot();k=(s.wide,*[v for v in WIDE if v!=s.wide])[n] if q is None or q.level in('low','none') else s.wide          # nothing clear yet: buffs may have widened the view
            look=fields.identify(closer(cv.resize(cut(s.raw),(W,H),interpolation=cv.INTER_AREA),k),own=own)
            if look.level!='none' or q is None:q=seen.add(look)
            if look.level in('high','medium') and k!=s.wide:s.log(f'The field of view changed: {k:g} times the normal width');s.wide=k;s.view=None
            if q.level=='high' or q.level=='none' and n==1:break
            s.wait(.25)
        s.known=q;return q
    def where(s):
        """Place and heading, only when certain: the picture map first, the older colour map as a second opinion."""
        name=s.field_key();k=s.look_around()
        if k.field and k.field!=name and k.right is None and k.level!='none':          # a view saved under the wrong name must not hide the field that is there
            s.log(f'Your own view says {fields.title(k.field)}, checking with the built-in maps');k=s.look_around(views=False)
        if k.level=='high' and k.field==name and k.right is None:s.log(f'{fields.title(name)} recognised by your own view, looking for the place')
        elif k.field==name and k.right is not None and (k.level=='high' or k.sure>.85):          # several likely looks are enough for the field that was expected anyway
            if k.turn==0 and (q:=s.width(k.right,k.bottom)):k=k._replace(fit=q[0],right=q[1],bottom=q[2])
            s.log(f'{fields.title(name)} recognised, {k.sure*100:.0f}% sure: {k.right:.0f} tiles from the east edge, {k.bottom:.0f} from the south edge');return k.fit,k.lead,k.right,k.bottom,k.turn
        elif k.level=='high':s.log(f'This looks like {fields.title(k.field)}, {k.sure*100:.0f}% sure');return None
        q=atlas.locate(cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA))
        if not sure(q) or s.wide!=1:q=s.size(q,(0,))
        if not sure(q):q=s.size(q,range(8))
        ok=sure(q) and (s.dims is None or -10<q[2]<s.dims[0]+10 and -10<q[3]<s.dims[1]+10 and (q[0]>.7 or q[1]>.28 or 0<q[2]<s.dims[0] and 0<q[3]<s.dims[1]))
        s.log(f'Comparing with the map: {q[2]:.0f} tiles from the east edge, {q[3]:.0f} from the south edge' if ok else 'Comparing with the map: nothing certain');return q if ok else None
    def open(s,right,bottom):return (right,bottom) if s.dims else open_ground(right,bottom)
    def field_key(s):return next((k for k,v in fields.NAMES.items() if v==s.name),'pinetree')
    def find_field(s,walk=True):
        with s.state.during('locate','the place is unknown'):return s.search(walk)
    def corner(s):
        """The lower right of the newest picture, where the game writes its messages."""
        h,w=s.raw.shape[:2];return s.raw[int(h*.8):int(h*.98),int(w*.72):].copy()
    def alive(s):
        """After losing the place: raises Fell when the game says that the character died. It is at the hive then, and no search can find the field."""
        s.shot();a=[q for q in (s.clue,s.corner()) if q is not None];s.clue=None
        try:t=' '.join(q[5] for q in quests.recognise([cv.resize(q,None,fx=1.6,fy=1.6,interpolation=cv.INTER_CUBIC) for q in a]))
        except (RuntimeError,OSError,subprocess.SubprocessError):return
        if not re.search(r'you died|must recover',t,re.I):return
        if s.had>.06:s.bags+=1;s.log(f'The bag had {s.had*100:.0f}%, that pollen is lost')
        s.had=0.;raise Fell(f'The character died in {s.name}')
    def search(s,walk):
        """Compare the view with the map from every side until place and heading are known, and face north.
        A wall or a tree can hide everything: walk out from under it, first the way that leads away from both."""
        s.say('Looking for '+s.name);s.release();s.view=None
        if s.stage=='field':s.alive()
        def seen():
            for _ in range(4):
                q=s.where()
                if q is None:return False
                if q[4]==0:s.pos=Position(q[2],q[3]);s.turned=False;return True
                s.log(f'Turning {q[4]*45} degrees to face north');s.tap('left' if q[4]<=4 else 'right',min(q[4],8-q[4]));s.wait(.4)
            return False
        if seen():return True
        s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)          # the first tap also snaps a dragged camera to a 45 degree step
        if seen():return True
        def other():
            if s.dims is not None or not (k:=s.elsewhere()):return False
            if k not in STEPS:raise Astray(k)
            s.say(f'Landed in {quests.NAMES[k]}, walking over');s.back(k);return seen()
        if other():return True
        for _ in range(8 if s.stage=='field' else 0):          # still in the field: where the rim of the flower bed is near, walk away from it, towards the middle. Otherwise wait: a coloured flash hides everything for about ten seconds
            if keys:=inward(bed(cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA))):s.log('The rim of the field is close, walking to its middle');s.go(keys,6)
            else:s.wait(2)
            if seen():return True
        s.log('Nothing to go by here, walking out')
        for n,d in enumerate('DSAW'*3 if walk else 'WDSA'):          # each way until something stops it, so a corner cannot hold the character. With an empty bag only a short look: a new flight is quicker
            s.tap('zout',12,hold=.06,gap=.05)          # under a roof the zoom keys do nothing: out here they do
            for _ in range(1+n//2 if walk else 2):          # an outward spiral: every leg reaches new ground
                _n,wall=s.go(d,4 if walk else 6,jump=n>3 or not walk)
                if seen() or other():return True
                if s.stage=='home' and s.dims is None and s.glider and s.pad():raise Lost('Beside the blue cannon')          # as good as the field: come_home goes on from its pad
                if wall:break
        return False
    def goto(s,right,bottom,most=8):
        """Walk to a spot in the field by sight."""
        end=time.monotonic()+most;s.view=None;on=known=None;ran=0          # running since, last certain spot, seconds run since then
        try:
            while time.monotonic()<end:
                sure=s.track();at=s.view_at
                if time.monotonic()-s.pos.seen>2.5:return
                if sure:
                    # Haste doubles the speed. Braking by the normal one ran five tiles past the blue cannon and down into the Rose Field.
                    if on:ran+=at-on;on=at
                    if known and ran>.1:s.pace=min(20.,max(s.pace,math.dist((s.pos.right,s.pos.bottom),known)/ran))
                    known,ran=(s.pos.right,s.pos.bottom),0
                e,n=s.pos.right-right,0 if bottom is None else bottom-s.pos.bottom;left=math.hypot(e,n);near=left<=max(3,s.pace*(.2+2*(time.monotonic()-at)))
                if on and (near or not sure):          # still running, so the picture is older than the place: stop, and look again before the next step
                    s.steer('');ran+=time.monotonic()-on;on=None;time.sleep(.12);continue
                if left<.8:return
                if not near:s.steer(s.push(heading(e,n)));on=on or time.monotonic();continue
                # Close by: one measured step, then look. At full speed a look takes longer than the rest of the way.
                s.steer(heading(e,n));time.sleep(max(.03,.7*left/s.pace-.05));s.steer('');time.sleep(.12)
        finally:s.steer('')
    def empty(s):
        """Only certain when two looks agree: an empty bag may be reset, and a reset deletes what is in it."""
        for _ in range(2):
            level=s.gauge()
            if level is None or level>=.02:return False
            s.wait(.4)
        return True
    def come_home(s):
        if s.prompt('hive'):return
        if s.empty():s.respawn();return
        for again in range(1,6):          # several honest tries before giving up a bag
            try:
                if s.astray:k,s.astray=s.astray,None;s.carry(k,1);return
                if not s.glider:s.goto(9.3,None if again==1 else s.mid[1],12);s.walk_home()
                elif s.landed:
                    s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)
                    if not s.square():s.quarter()
                    s.to_pad(jump=False)
                elif again>1 and s.pad():s.to_blue()
                else:s.glide_home()
                return
            except Lost as ex:
                s.release()
                if s.prompt('hive'):return
                if s.empty():s.respawn();return
                why=ex
                if again==5:break
                try:
                    if isinstance(ex,Astray):raise ex
                    if not s.landed and not s.pad() and not s.find_field():break
                except Astray as ex:s.astray=ex.field;s.landed=False
                except Lost:pass          # the pad of the blue cannon came into view: the next try starts there
                s.say(f'{why}. Trying again, the bag still has pollen')
        s.say(f'{why}. Looking for a free hive, in case this is another server')
        try:
            if s.claim():s.settle(None);return
        except Lost:s.release()
        s.flight.keep(s,f'{why}','The bag was lost in a reset');s.bags+=1;s.say(f'{why}. Resetting, the pollen in this bag is lost');s.respawn()
    def rejoin(s):
        """Behind the Disconnected box: press Reconnect when that is right, and wait for the game. Ends as a stop when it is not, or does not work."""
        s.enter('hive','reconnect','Roblox closed the connection');s.release();now=time.monotonic();s.cuts.append(now);s.lost+=1;s.flight.keep(s,'The game was disconnected','It goes back into the game and takes a hive');stop=lambda why:app().Finished(f'Stopped because the game was disconnected: {why}')
        if len(s.cuts)==rejoin.MOST and now-s.cuts[0]<3600:raise stop(f'{rejoin.MOST} times within an hour')
        for n,pause in enumerate(rejoin.PAUSES,1):
            s.say(f'The game was disconnected. Reconnecting in {pause} seconds (try {n} of {len(rejoin.PAUSES)})')
            try:
                s.wait(pause);im=display.grab(*s.area(),s.z)
                if cut_off(im):
                    if not s.rejoins:raise stop('press Reconnect in Roblox, then start again')
                    try:code,at,words=rejoin.read(im,quests.recognise)
                    except (RuntimeError,OSError,subprocess.SubprocessError):raise stop('its message could not be read') from None
                    s.log(f'Roblox says: {words[:160]}');why=rejoin.refuse(code,at,words)
                    if why:raise stop(why)
                    s.log(f'Pressing Reconnect, because {rejoin.AGAIN[code]}');s.click(*at)
                if not s.joined():s.log('Not back in the game yet');continue
            except (Lost,OSError) as ex:s.log(f'{ex}');continue          # the window was moved or covered meanwhile
            # another server: another hive, another spot, and the camera as the game starts it
            s.settle(None);s.owned=False;s.astray=None;s.landed=False;s.wide=1.;s.view=s.hand=s.dots=s.known=None;s.turned=False;s.say('Back in the game');return
        raise stop('it did not come back')
    def joined(s,most=180):
        """Wait until the backpack at the top of the game is there again, three looks in a row. False when the box comes back, or nothing comes."""
        end=time.monotonic()+most;seen=0
        while time.monotonic()<end:
            s.wait(1)
            if cut_off(display.grab(*s.area(),s.z)):
                if time.monotonic()>end-most+8:return False          # the old box takes a moment to go away
                seen=0;continue
            seen=seen+1 if s.gauge() is not None else 0
            if seen==3:s.wait(3);return True
        return False
    def run(s,once=False,limit=None):
        while True:
            try:return s.trips(once,limit)
            except Offline:s.rejoin()
    def trips(s,once,limit):
        lost=False;s.state.enter('start','Start was pressed');cv.setNumThreads(s.care['threads'] or cv.getNumThreads())
        for again in (True,False):
            try:
                if not s.prompt('hive') and not s.empty():
                    s.overhead()          # the map only fits a straight view from the top
                    if s.where() is None:
                        if s.known and s.known.level=='high' and s.known.right is not None and s.known.field in quests.READY:raise Astray(s.known.field)          # another field, for certain: its own way home, before anything leads away from it
                        lost=not s.claim() and not s.find_field()          # just joined, with pollen from before: a hive first, never a reset
                break
            except Astray as ex:s.astray=ex.field;lost=False;break          # started in another field: its own way home
            except Lost as ex:
                s.release();s.fault(ex)
                if not again:raise
        if lost:raise Lost('Stand on your own hive pad or in Pine Tree Forest first. Your backpack has pollen and a reset would delete it')
        s.level=s.gauge() or 0.;s.read=_time.monotonic()
        misses=0
        while True:
            try:
                s.come_home();s.honey()
                if s.enough:return          # asked to stop after this trip
                s.visits();s.chores()
                if s.enough:return
                if s.farm and s.later.get(s.farm,0)<=time.time():s.errand(s.farm,limit)
                else:
                    s.face_hive()
                    if s.glider:s.to_cannon();s.fly()
                    else:s.walk_out()
                    s.say(s.gather(limit))
                misses=0
                if once:s.come_home();s.honey();return
            except (Lost,OSError) as ex:          # a screen that cannot be read for a moment is no reason to end the night
                if not isinstance(ex,Lost):s.wait(2);ex=Lost(f'The screen could not be read ({type(ex).__name__})')
                if isinstance(ex,Fell) and s.farm and s.later.get(s.farm,0)<=time.time():s.later[s.farm]=time.time()+AWAY
                misses+=1;s.lost+=1;s.release();s.fault(ex,f'Recovering, {misses} of 12');s.state.enter('recover',str(ex));s.say(f'{ex}. Recovering ({misses} of 12)')
                if misses>=12:raise ex
_yy,_xx=np.mgrid[0:540,0:960];_dx,_dy=_xx-480,_yy-262;_ring=(_dx**2+_dy**2>85**2)&(_dx**2+_dy**2<215**2)
def straight(im):
    """Above 0 when the lines in a 960x540 view run along the screen edges, below 0 when they are diagonal. Hives and pads are square to each other."""
    g=cv.GaussianBlur(cv.cvtColor(im,cv.COLOR_RGB2GRAY),(0,0),1.5).astype('float32')[60:470,130:860];x,y=cv.Sobel(g,5,1,0),cv.Sobel(g,5,0,1)
    m=np.minimum(np.hypot(x,y),60);m[m<12]=0;return float((m*np.cos(4*np.arctan2(y,x))).sum()/max(m.sum(),1))
def loading(im):
    """The game's own blue page while it loads a server. It covers the whole window; in play this blue never fills more than a fiftieth of it."""
    return bool((np.abs(im[::24,::24].astype('int16')-(34,87,167)).max(2)<9).mean()>.7)
def cut_off(im):
    """Roblox's own Disconnected box: always the same grey and the same size in pixels, in the middle of the window, with a white button at the lower right."""
    y,x=im.shape[0]//2,im.shape[1]//2;box=im[y-68:y-42,x-180:x+180];return box.size>0 and box.std((0,1)).max()<3 and abs(box.mean((0,1))-(59,60,62)).max()<4 and im[y+76:y+96,x+18:x+40].min()>225
def unveil(im):
    """Takes the white veil of a snow storm or fog out of a 960x540 view: without one, the darkest colour channel comes close to 0. Clear views reach 72 where the ground is pale, the storm gave 89 to 97."""
    q=float(np.percentile(im[40:480,130:830].min(2),5));return im if q<78 else np.clip((im.astype('float32')-q)*255/(255-q),0,255).astype('uint8')
def hive_side(im):
    """Turns of 45 degrees to the right that bring the hive wall to the top, or None without a clear wall."""
    im=unveil(im);h,s,v=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV));m=(h>14)&(h<31)&(s>150)&(v>45)&_ring
    if m.sum()<9000:return None
    x,y=_dx[m].mean(),_dy[m].mean()
    if math.hypot(x,y)<30:return None
    turn=math.degrees(math.atan2(x,-y))/45;line=straight(im)
    # The yellow mass can sit half a turn off. The lines tell odd turns from even ones, which doubles the margin.
    if abs(line)>.05:turn=2*round(turn/2) if line>0 else 2*round((turn-1)/2)+1
    turn=round(turn);return turn+8 if turn<-4 else turn-8 if turn>4 else turn
def hive_edge(im):
    """The same from farther off, where the glider lands: the screen edge lined with yellow is the hive row. None when no edge clearly is."""
    if straight(im)<.05:return None
    im=unveil(im);h,v,l=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV));m=(h>14)&(h<31)&(v>150)&(l>45)
    q=[float(a.any(k).mean()) for a,k in ((m[40:170,130:830],0),(m[70:470,790:890],1),(m[370:480,130:830],0),(m[70:470,60:160],1))];k=int(np.argmax(q))
    return (0,2,4,-2)[k] if q[k]>.6 and q[k]>1.25*sorted(q)[-2] else None
_angle=np.radians(np.arange(0,360,2));_reach=np.arange(55,235,3)
_bx=(480+_reach[None]*np.sin(_angle)[:,None]).astype('float32');_by=(262-_reach[None]*np.cos(_angle)[:,None]).astype('float32')
def beam(im,old=None):
    """The clearest red beam from the character as (east, north, tiles to its end), or None. After joining the game draws one to every free hive.
    Beams longer than the view count as 7 tiles. With old, a direction, only beams that roughly go on that way. im is 960x540."""
    a=cv.GaussianBlur(im,(0,0),1.2).astype('float32');q=cv.remap(a[...,0]-a[...,1:].mean(2),_bx,_by,cv.INTER_LINEAR,borderValue=0)          # redness along rays around the character
    edge=q-np.maximum(np.roll(q,6,0),np.roll(q,-6,0));way=np.ones(len(q)) if old is None else (np.sin(_angle)*old[0]+np.cos(_angle)*old[1]>.3)
    at=lambda k,far:(float(np.sin(_angle[k])),float(np.cos(_angle[k])),far)
    on=cv.blur((edge>8).astype('float32'),(5,1));run=np.argmin(np.c_[on>.55,np.zeros(len(on))],1);good=run*np.clip(edge,0,40).mean(1)*way;k=int(good.argmax());near=edge[k,:max(1,run[k])]
    if run[k]>=9 and way[k] and np.median(near)>60 and np.percentile(near,15)>40:return at(k,7. if run[k]>=len(_reach)-3 else float(_reach[run[k]])/25.6)          # solid from the character on
    far=edge[:,6:];good=np.median(np.clip(far,-40,40),1)*(far>8).mean(1)*way;k=int(good.argmax())          # faint, and hidden close to the character
    return at(k,7.) if way[k] and (far[k]>8).mean()>.62 and np.median(far[k])>10 else None
def heading(east,north):
    east,north=float(east),float(north);m=max(abs(east),abs(north))
    if m<.35:return ''
    return ('D' if east>0 else 'A')*(abs(east)>.41*m)+('W' if north>0 else 'S')*(abs(north)>.41*m)
