"""Hostile creatures: finds them by the name plate the game shows above each one, follows them on the ground, and says where to step.
The plate is drawn over everything at a fixed size and in fixed colours, by day and night, so one check covers every kind of creature, also ones without a profile."""
import collections,difflib,itertools,math,re,threading
from pathlib import Path
import cv2 as cv,numpy as np
_hp=cv.imread(str(Path(__file__).resolve().parent/'hp.png'),0)          # the lettering "HP:" on a plate brought to 192x28
Plate=collections.namedtuple('Plate','x y w h health fit')          # the health bar in a 1280 wide view: middle, size, share of health left, how sure
def view(im):
    """The picture as 1280x720, the size all measures here are for."""
    return im if im.shape[1]==1280 else cv.resize(im,(1280,720),interpolation=cv.INTER_AREA if im.shape[1]>1280 else cv.INTER_LINEAR)
def plates(im):
    """All creature plates in a 1280x720 view."""
    r,g,b=cv.split(im);green=((g>150)&(cv.subtract(g,r)>95)&(cv.subtract(g,b)>85)).astype('uint8');green[:46,:520]=0;green[655:,480:830]=0          # buffs and item slots
    if cv.countNonZero(green)<40:return []
    whole=cv.morphologyEx(green,cv.MORPH_CLOSE,np.ones((5,11),'uint8'));_,_l,st,_c=cv.connectedComponentsWithStats(whole);out=[]
    for x,y,w,h,n in st[1:].tolist():
        if not(10<=h<=19 and 4<=w<=112 and n>.72*w*h):continue
        a=im[y+2:y+h-2,x+w:x+112].astype('int16');lost=0
        if a.size:
            red=((a[...,0]>55)&(a[...,0]<175)&(a[...,1]<75)&(a[...,2]<80)&(a[...,0]-a[...,1]>38)).mean(0);gap=np.flatnonzero(np.convolve(red<.35,np.ones(5),'valid')==5);lost=int(gap[0]) if len(gap) else len(red)          # the lost part of the bar is dark red
        W=w+lost
        if not 74<=W<=112:
            if 74<=w<=112:W=w
            else:continue
        strip=cv.resize(im[y:y+h,x:x+W].min(2),(192,28),interpolation=cv.INTER_CUBIC);fit=float(cv.matchTemplate(strip[:,36:126],_hp,cv.TM_CCOEFF_NORMED).max())
        if fit>.55:out.append(Plate(x+W/2,y+h/2,W,h,w/W if lost>2 else 1.,fit))
    return out
def timed(im,q):
    """Bosses that leave after a while have a brown bar with the time left above the one for health."""
    x0,y0=int(q.x-q.w/2)+3,int(q.y-q.h/2-q.h*1.25);a=im[max(0,y0):max(0,y0)+8,max(0,x0):x0+max(8,int(q.w*.2))].astype('int16')
    return bool(a.size and ((a[...,0]-a[...,2]>35)&(a[...,0]>95)&(a[...,0]<190)&(a[...,1]<150)).mean()>.6)
def lettering(im,q):
    """The line with the name, brought to one size and freed from what lies behind it. None at the edge of the view."""
    k=q.w/96;y=q.y-(37 if timed(im,q) else 17)*k;x0,y0=q.x-60*k,y-11*k
    if y0<0 or x0<0 or q.x+60*k>1279:return None
    a=cv.warpAffine(im,np.float32([[1/k,0,-x0/k],[0,1/k,-y0/k]]),(120,22),flags=cv.INTER_LINEAR);a=a.min(2).astype('float32')
    e=cv.Laplacian(cv.GaussianBlur(a,(0,0),.7),cv.CV_32F);return np.clip(e/(np.abs(e).mean()*2+4),-2.5,2.5)
def health(im):
    """The player's own health from 0 to 1, read off the bar in the upper right corner. None while the game hides it, which it does at full health."""
    a=im[8:12,1212:1272].astype('int16');row=((a.max(2)-a.min(2)>120)&(a.max(2)>150)).mean(0)>.7;rim=im[4:6,1222:1262].max(2).mean()
    if not row[3:6].all():return None
    n=int(np.flatnonzero(~row[3:])[0])+3 if not row[3:].all() else 60;c=a[:,3:max(6,n-3)];return n/60 if c.std((0,1)).max()<20 and rim<c.max(2).mean()-50 else None          # one plain colour inside a dark rim
def glow(im,x,y,far=130):
    """The red light on the ground that some creatures give off just before they strike: the share of the surroundings that is plain red."""
    a=im[max(0,int(y)-far):max(0,int(y)+far),max(0,int(x)-far):max(0,int(x)+far)]
    if a.size<3000:return 0.
    a=cv.blur(cv.resize(a,None,fx=.25,fy=.25,interpolation=cv.INTER_AREA),(5,5));return float(((a[...,0]>200)&(a[...,1]<45)&(a[...,2]<50)).mean())

# ---- what is known about each kind. high: tiles from the ground to the plate, reach: tiles at which it hurts, its own body included, pace: tiles a second when it hunts
Kind=collections.namedtuple('Kind','high reach pace seen note')
KINDS={'Mondo Chick':Kind(4.5,3.9,5.,True,'Boss of Mountain Top Field, stays for up to 15 minutes'),'Spider':Kind(1.6,2.6,4.5,True,'Glows red before it strikes'),'Scorpion':Kind(1.4,2.6,4.5,True,'Rose Field'),'Mantis':Kind(1.4,2.4,4.5,True,'Pine Tree Forest and Pineapple Patch'),'Werewolf':Kind(1.8,2.8,5.,True,'Fast'),
 'Rhino Beetle':Kind(1.2,2.1,4.,True,'Slow'),'Ladybug':Kind(1.2,2.1,4.,True,'Slow'),'Vicious Bee':Kind(1.6,3.2,5.,True,'Also strikes with thorns out of the ground, which are not recognised'),
 'Snowbear':Kind(3.5,5.,4.,False,'Beesmas boss. Throws snowballs from afar, which are not recognised'),
 'Tunnel Bear':Kind(3.,3.6,5.,False,'Tunnel'),'King Beetle':Kind(2.5,3.6,5.,False,'Lair'),'Coconut Crab':Kind(4.,4.5,4.5,False,'Coconut Field'),'Stump Snail':Kind(3.,3.6,2.,False,'Stump Field')}
OTHER=Kind(1.6,2.8,5.,False,'No profile: kept at a careful distance')
_names=dict(np.load(Path(__file__).resolve().parent/'creatures.npz'))
def named(e):
    """How well the lettering fits each name there is a picture of."""
    q=cv.copyMakeBorder(e,1,1,2,2,cv.BORDER_CONSTANT);return {n:float(cv.matchTemplate(q,t[2:-2,4:-4],cv.TM_CCOEFF_NORMED).max()) for n,t in _names.items()}
def closest(text):
    """The kind a line read off a plate means, or None."""
    t=re.split(r'[(\[]',text)[0].strip().lower();best=max(KINDS,key=lambda n:difflib.SequenceMatcher(None,n.lower(),t).ratio());return best if difflib.SequenceMatcher(None,best.lower(),t).ratio()>.72 else None
def spot(x,y,high):
    """Tiles east and north of the player of the ground below a plate seen at a pixel of a 1280x720 view."""
    import pinerun as p
    v=180-y/2;t=(p.HEIGHT-high)/(p.F*p.SIN-v*p.COS);return (x/2-320)*t,(p.F*p.COS+v*p.SIN)*t-p.ME

class Track:
    """One creature: a Kalman filter for place and speed, in tiles from the east and the south edge of the field, so that the moving camera does not matter."""
    ids=itertools.count(1)
    def __init__(s,at,now,plate):
        s.id=next(s.ids);s.x=np.array([*at,0.,0.]);s.P=np.diag([.5,.5,25.,25.]);s.seen=s.at=now;s.n=1;s.votes=collections.Counter();s.name=None;s.asked=False;s.hunts=1.;s.health=plate.health;s.plate=plate;s.angry=0.;s.path=collections.deque(maxlen=30);s.path.append((now,*at))
    @property
    def kind(s):return KINDS.get(s.name,OTHER)
    def ahead(s,t):return s.x[:2]+s.x[2:]*t
    def step(s,now,me=None):
        t=min(1.,max(0.,now-s.at));s.at=now
        if not t:return
        A=np.eye(4);A[0,2]=A[1,3]=t;q=14.;s.x=A@s.x;s.P=A@s.P@A.T+q*np.kron(np.array([[t**3/3,t*t/2],[t*t/2,t]]),np.eye(2))          # creatures turn at any moment: the speed may change by about 4 tiles a second within a second
        if now-s.seen>.25 and me is not None:          # out of sight: the cautious guess is that it goes on hunting
            to=np.array(me)-s.x[:2];s.x[2:]+=min(1.,3*t)*(to/max(1.,math.hypot(*to))*s.kind.pace*s.hunts-s.x[2:])
    def meet(s,at,now,plate,me=None):
        S=s.P[:2,:2]+np.eye(2)*.12;K=s.P[:,:2]@np.linalg.inv(S);s.x=s.x+K@(np.array(at)-s.x[:2]);s.P=(np.eye(4)-K@np.eye(2,4))@s.P;v=math.hypot(*s.x[2:]);s.x[2:]*=min(1.,9/max(v,1e-6));s.seen=now;s.n+=1;s.health=plate.health;s.plate=plate;s.path.append((now,*at))
        if me is not None and v>1.5:to=np.array(me)-s.x[:2];s.hunts+=.12*((float(to@s.x[2:])/v/max(1.,math.hypot(*to))>.5)-s.hunts)          # does it come this way?
    def spread(s):return math.sqrt(max(s.P[0,0],s.P[1,1]))
    def sure(s,now):
        """0 to 1: how far to trust that it is there, and where."""
        return float(min(1.,.45+.2*(s.n-1))*math.exp(-max(0.,now-s.seen-.3)/1.2))
    def reach(s,now):return s.kind.reach*(1.25 if now<s.angry else 1.)+min(1.5,.6*max(0.,s.spread()-.35))          # the less certain its place, the wider the berth
KEYS={'':(0,0),'W':(0,1),'S':(0,-1),'A':(1,0),'D':(-1,0),'WA':(1,1),'WD':(-1,1),'SA':(1,-1),'SD':(-1,-1)}
_d=np.array([np.array(v)/max(1.,math.hypot(*v)) for v in KEYS.values()],float);_k=list(KEYS)
_ring=[_k.index(q) for q in ('W','WD','D','SD','S','SA','A','WA')]
def _plans(n,first,turn):
    """Directions step by step: every pair of two legs, and running around the creature either way, a new direction every few steps."""
    a=[[i]*first+[j]*(n-first) for i in range(9) for j in range(9)]+[[_ring[(q+way*(k//turn))%8] for k in range(n)] for q in range(8) for way in (1,-1)];return np.array(a)
class Guard:
    """All creatures in view, and the way around them."""
    LOST=2.5          # seconds a creature that is out of sight still counts
    AHEAD=2.4;DT=.12          # how far a plan looks ahead, in seconds
    PLANS=_plans(20,5,5)
    def __init__(s,log=lambda t:None,read=None):s.tracks=[];s.log=log;s.read=read;s.busy=False;s.state='clear';s.last='';s.dodges=0;s.since=0.;s.path=None;s.gap=None;s.life=1.;s.hits=0;s.lost=0.
    def look(s,im,here,now,wide=1.,field=None):
        """Take in the next picture. here: the player as tiles from the east and south edge."""
        im=view(im);life=health(im);new=1. if life is None else life
        if life is not None and new<s.life-.08 and s.tracks:
            s.hits+=1;s.lost+=s.life-new;s.log(f'Hit: health down to {new*100:.0f}%')
        s.life=new;found=plates(im)
        for t in s.tracks:t.step(now,here)
        free=list(s.tracks);todo=[]
        for q in found:
            boss=timed(im,q);x,y=640+(q.x-640)*wide,360+(q.y-360)*wide;best=None
            for t in free:
                e,n=spot(x,y,t.kind.high);d=math.dist((here[0]-e,here[1]+n),t.x[:2])
                if d<1.6+3*t.spread() and d<6 and (best is None or d<best[0]):best=d,t,(here[0]-e,here[1]+n)
            if best:_,t,at=best;free.remove(t);t.meet(at,now,q,here)
            else:
                name='Mondo Chick' if boss and field=='mountaintop' else None;e,n=spot(x,y,KINDS.get(name,OTHER).high)
                if name:s.tracks=[o for o in s.tracks if o.name!=name];free=[o for o in free if o.name!=name]          # there is only one: it moved further than expected
                t=Track((here[0]-e,here[1]+n),now,q);t.name=name;s.tracks.append(t)
            if t.name is None:s.call(im,t,q,here,(x,y))
            if t.n%2 and glow(im,q.x,q.y)>.04:t.angry=now+.8
        s.tracks=[t for t in s.tracks if now-t.seen<(s.LOST if t.n>2 else .7)]
    def call(s,im,t,q,here,pix):
        """Give it a name: from the pictures of names, over several looks, or else once by reading the plate in the background."""
        e=lettering(im,q)
        if e is None:return
        for n,v in named(e).items():t.votes[n]+=v
        t.votes['']+=1;k=t.votes[''];(a,va),(_,vb)=[r for r in t.votes.most_common() if r[0]][:2]
        if va/k>.3 and va/k-vb/k>(.1 if k<3 else .06):s.rename(t,a,here,pix)
        elif k>=3 and not t.asked and not s.busy and s.read:
            t.asked=s.busy=True;c=im[max(0,int(q.y-52)):int(q.y-6),max(0,int(q.x-80)):int(q.x+80)].copy()
            def ask():
                try:
                    for text in s.read(cv.resize(c,None,fx=3,fy=3,interpolation=cv.INTER_CUBIC)):
                        if n:=closest(text):t.name=n;s.log(f'{n} recognised by its name');break
                except Exception:pass          # without a name it still counts as a creature
                finally:s.busy=False
            threading.Thread(target=ask,daemon=True).start()
    def rename(s,t,name,here,pix):t.name=name;e,n=spot(*pix,t.kind.high);t.x[:2]=here[0]-e,here[1]+n;s.log(f'{name} seen, {math.hypot(e,n):.1f} tiles away')
    def nearest(s,here):return min(s.tracks,key=lambda t:math.dist(t.x[:2],here)-t.kind.reach,default=None)
    def unsafe(s,at,now):return any(math.dist(t.ahead(.4),at)<t.reach(now)+.6 for t in s.tracks)
    def steer(s,keys,here,pace,zone,now,goal=None):
        """The keys to hold: the wanted ones as long as they lead past every creature, otherwise the best way out. Looks at 97 plans of up to four legs, against creatures that go on as they do and against creatures that hunt."""
        if not s.tracks:s.path=None;s.state='clear';s.gap=None;return keys
        n=s.PLANS.shape[1];m=len(s.PLANS);half=5;i=s.PLANS[:,0];legs=_d[s.PLANS];lo,hi=np.array([zone[0],zone[2]]),np.array([zone[1],zone[3]]);me=np.array(here,float);P=np.repeat(me[None],m,0);way=np.zeros((m,n,2))
        inner=lo.copy(),hi.copy();lo,hi=np.minimum(lo,me),np.maximum(hi,me)
        for k in range(n):P=np.clip(P+legs[:,k]*pace*s.DT,lo,hi);way[:,k]=P
        care=.5+(.8 if s.life<.5 else 0.);gap=np.full(m,99.);cost=np.zeros(m);fade=np.linspace(1.2,.5,n)
        for t in s.tracks:
            R=t.reach(now)+.12*pace;v=max(t.kind.pace,min(9.,math.hypot(*t.x[2:])));C=np.repeat(t.x[None,:2],m,0);trust=.35+.65*t.sure(now)
            for k in range(n):
                to=way[:,k]-C;d=np.maximum(np.linalg.norm(to,axis=1),1e-6);C=C+to/d[:,None]*np.minimum(d,v*(.4+.6*t.hunts)*s.DT)[:,None];hunt=np.linalg.norm(way[:,k]-C,axis=1);go=np.linalg.norm(way[:,k]-t.ahead(min(1.,(k+1)*s.DT)),axis=1);d=np.minimum(hunt,go)-R;gap=np.minimum(gap,d);cost+=trust*fade[k]*(np.maximum(0,care-d)**2+4*(d<0))
        want=_k.index(keys if keys in KEYS else ''.join(sorted(keys,key='WSAD'.index)) if ''.join(sorted(keys,key='WSAD'.index)) in KEYS else '');mine=(i==want)
        first=way[:,half-1]-(me+_d[want]*pace*s.DT*half);cost+=.25*np.linalg.norm(first,axis=1)+.15*(np.linalg.norm(way[:,-1]-way[:,0],axis=1)<.3)
        if goal is not None:cost+=.1*np.linalg.norm(way[:,-1]-np.array(goal),axis=1)          # of two safe ways the one that leads on
        if s.state=='dodging' and s.last in KEYS:cost+=.6*(i!=_k.index(s.last))          # no dithering between two ways that are as good
        room=np.minimum(way[:,-1]-inner[0],inner[1]-way[:,-1]);wide=np.minimum(6.,(inner[1]-inner[0])/2);shut=np.clip(1-room/wide,0,1.3)**2;cost+=1.2*shut.sum(1)+3*shut.prod(1)          # the edge leaves fewer ways out, a corner is a trap
        near=s.nearest(here);s.gap=math.dist(near.x[:2],here)-near.reach(now);calm=care+(.5 if s.state=='dodging' else 0.)
        if gap[mine].max()>=min(calm,s.gap) and s.gap>.2:          # the wanted way stays clear of everything
            if s.state=='dodging':s.log('Clear again, back to gathering')
            s.state='watching';s.path=None;s.last=keys;return keys
        b=int(cost.argmin());near_edge=pace*.2;out=''.join(q for q in _k[i[b]] if not any(e>0 and v+near_edge>h or e<0 and v-near_edge<l for v,e,l,h in zip(me,KEYS[q],inner[0],inner[1])))          # at the edge of the field: along it, not over it
        if s.state!='dodging':s.dodges+=1;s.since=now;s.log(f"{near.name or 'A creature'} is {max(0.,s.gap):.1f} tiles from hurting, stepping aside")
        s.state='dodging';s.last=out;s.path=way[b][:9:4];return out
    def shown(s,now):
        """For the AI Vision page: what is seen, what is only worked out, and what is done about it."""
        return dict(creatures=[dict(name=t.name or 'Creature',at=tuple(t.x[:2]),seen=now-t.seen<.35,sure=t.sure(now),reach=t.reach(now),body=t.kind.reach*.75,high=t.kind.high,path=[tuple(t.ahead(k*.3)) for k in range(6)],health=t.health,angry=now<t.angry) for t in s.tracks],escape=None if s.path is None else [tuple(q) for q in s.path],guard=s.state,life=s.life)
