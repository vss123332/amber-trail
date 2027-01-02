"""Offline checks for the cannon run. Run: py test_pinerun.py"""
import math,cv2 as cv,numpy as np,time
import atlas,pinerun as p,AmberTrail as a
L=lambda f:cv.cvtColor(cv.imread('testdata/'+f),cv.COLOR_BGR2RGB)
S=lambda im:cv.resize(im,(640,360),interpolation=cv.INTER_AREA)
# position in the field: day, night and dusk frames with known distances to the snow, from every camera heading
at=lambda f,turns=(0,):atlas.locate(S(L(f)),turns)
for f,r,b in [('day_mid.jpg',9.3,13.9),('day_south.jpg',9.3,4.7),('day_edge.jpg',9.3,.5),('night_south.jpg',9.1,4.5),('dusk.jpg',3.7,5.2),('night_wall.png',11.7,None)]:
    q=at(f,range(8));assert p.sure(q) and q[4]==0 and abs(q[2]-r)<.4 and (b is None or abs(q[3]-b)<.8),(f,q)
assert not p.sure(at('off_field.jpg',range(8))),'a view from elsewhere must not be placed'
# frames of the runs in which 5.4.1 lost the field: bare ground like snow, hard against the rock wall, camera turned, in the pumpkin field
for f,r,b,k in [('lost_bare.jpg',9.7,17,0),('lost_wall.jpg',22.7,16,0),('lost_turned.jpg',2,18.5,7),('lost_pumpkin.jpg',-11.8,20,0),('lost_south.jpg',-5.1,12,2)]:
    q=at(f,range(8));assert p.sure(q) and q[4]==k and math.dist(q[2:4],(r,b))<.9,(f,q)
assert not p.sure(at('lost_blind.jpg',range(8))),'inside the wall nothing is certain'
# measured walking distance: two frames of one session, true step from the snow edges
A,B=L('step_a.jpg'),L('step_b.jpg');qa,qb=at('step_a.jpg'),at('step_b.jpg');e,n,_=p.shift(p.texture(A),p.texture(B));e0,n0=e,n
assert abs(e-(qa[2]-qb[2]))<.35 and abs(n-(qb[3]-qa[3]))<.35 and math.hypot(e,n)>1
e,n,m=p.shift(p.texture(A),p.texture(A));assert math.hypot(e,n)<.01 and m>.9,'standing still must read as still'
d=math.hypot(e0,n0);assert abs(p.step(p.look(A),p.look(B),e0/d,n0/d,.4)-d)<.35 and p.step(p.look(A),p.look(A),1,0,.1)==0
# a wider field of view shrinks the picture: found out by the map, and corrected for everything that follows
class Eye(p.Pine):
    def __init__(s,im):super().__init__(0,lambda:None,lambda t:None);s.im=im
    def shot(s):s.raw=s.im;return p.closer(s.im,s.wide)
for f,r,b,k in [('wide.jpg',8.7,9.5,1.1),('day_south.jpg',9.3,4.7,1.)]:
    e=Eye(L(f));q=e.where();assert q and abs(q[2]-r)<.5 and abs(q[3]-b)<.8 and q[4]==0 and e.wide==k,(f,q,e.wide)
    e.pos=p.Position(q[2],q[3]);e.wide=1.;e.sized=0;assert e.track() and e.wide==k
e.im=L('wide.jpg');e.pos=p.Position(8.7,9.5);e.sized=0;assert e.track() and e.wide==1.1;e.im=L('day_south.jpg');e.pos=p.Position(9.3,4.7);e.sized=0;assert e.track() and e.wide==1.,'back to normal'
big=np.zeros((720,1280,3),'uint8');assert p.closer(big,1.2).shape==big.shape and p.closer(big,1.) is big
# a jump has to be certain and seen three times; near the expected place a rough match will do
pos=p.Position(9,14);assert pos.fix((.2,.15,9.5,14.5,0)) and not pos.fix((.2,.15,15,14,0)) and not pos.fix((.05,.3,9.5,14,0))
assert [pos.fix((.8,.5,15,14,0)) for _ in range(3)]==[False,False,True] and pos.right==15
assert p.open_ground(14,22)==(10.5,22) and p.open_ground(14,12)==(14,12)
# camera turns, measured from the picture
base=S(L('day_mid.jpg'))
for k in range(8):
    f=p.flat(base)          # turned on the ground, seen from above
    v0=cv.warpPolar(cv.cvtColor(f,cv.COLOR_RGB2GRAY),(160,360),(239.5,239.5),130,cv.WARP_POLAR_LINEAR).astype('float32');v1=np.roll(v0,-45*k,0);d=lambda q:q-cv.GaussianBlur(q,(0,0),7)
    assert p.turned(d(v0),d(v1),4)==(k if k<5 else 4),k          # 5 to 7 cannot come from 4 presses
assert p.turned(np.random.default_rng(1).normal(size=(360,160)),np.random.default_rng(2).normal(size=(360,160)),4)==4,'an unclear picture counts as turned'
# where the glider lands the hive row lines the top of the view; anything diagonal or without hives gives no answer
land=cv.resize(L('landed.jpg'),(960,540));assert p.hive_edge(land)==0 and p.hive_edge(cv.rotate(land,cv.ROTATE_180))==4
for f in ('landed_wrong.jpg','day_mid.jpg','pad_beside.jpg'):assert p.hive_edge(cv.resize(L(f),(960,540),interpolation=cv.INTER_AREA)) is None,f
class Turner(p.Pine):
    """Lands with the camera turned k steps to the right."""
    def __init__(s,k,seen=True):super().__init__(0,lambda:None,lambda t:None);s.k,s.seen=k,seen
    def shot(s):return s
    def tap(s,key,n=1,**z):s.k=(s.k+(n if key=='right' else -n))%8
    wait=lambda s,t:None
real=p.hive_edge,cv.resize;cv.resize=lambda im,*q,**z:im if isinstance(im,Turner) else real[1](im,*q,**z)
p.hive_edge=lambda t:None if t.k%2 or not t.seen else {0:0,2:-2,4:4,6:None}[t.k]          # diagonal views give no answer, and one side stays unclear
for k in range(8):t=Turner(k);assert t.square() and t.k==0,k
assert not Turner(3,False).square();p.hive_edge,cv.resize=real
class Crowded(Turner):
    """Filmed 2026-12-30: landed right before the hives, but from the front other players' things hide too much of them."""
    def shot(s):return L(f'crowded{s.k}.jpg')
for k in range(3):t=Crowded(k);assert t.square() and t.k==0,k
# just joined: red beams lead to the free hives
small=lambda f:cv.resize(L(f),(960,540),interpolation=cv.INTER_AREA)
q=p.beam(small('beam_field.jpg'));assert q and p.heading(*q[:2])=='DW' and q[2]==7,q
q=p.beam(small('beam_two.jpg'));assert q and q[1]<-.7 and 3<q[2]<8,q          # the near one, down to the left
for f in ('landed.jpg','hivetop3.jpg','lost_bare.jpg','day_south.jpg','day_mid.jpg','lost_pumpkin.jpg','red_ramp.jpg','dusk.jpg','pumpkin.jpg'):assert p.beam(small(f)) is None,f
# walking on the spot: jump, then step aside
class Bot:
    pos=p.Position(9,14);still=(0.,(0.,0.),0);log=steer=lambda *q:None;taps=0
    def tap(s,*q,**k):Bot.taps+=1
bot=Bot();clock=p.time;p.time=type('T',(),{'now':100.,'monotonic':staticmethod(lambda:p.time.now)})
keys=[];p.Pine.push(bot,'D')
for _ in range(60):p.time.now+=.1;keys.append(p.Pine.push(bot,'D'))
p.time=clock;assert Bot.taps>=2 and set(keys)=={'D','W','S'} or Bot.taps>=2 and len(set(keys))>1,(Bot.taps,set(keys))
# red cannon: pad 25 in view from the ramp on
for f,e,n in [('red_ramp.jpg',11.3,.4),('red_passed.jpg',-2.3,-3.0)]:
    q=p.blue_pad(S(L(f)),False);assert q and math.dist(q,(e,n))<.5,(f,q)
# a pad with a crowd on it: the ring still shows. Nothing of the kind where there is no pad
q=p.blue_pad(S(L('pad_crowd.jpg')),False);assert q and math.dist(q,(1.4,-1.1))<.5,q
for f in ('hivetop3.jpg','day_mid.jpg','day_south.jpg'):assert p.blue_pad(S(L(f)),False) is None,f
# patterns: text round trip, limits, and no code execution
import patterns as pt
for n,q in pt.BUILTIN.items():
    assert pt.from_python(pt.to_python(n,pt.clean(q)))==pt.clean(q);w=pt.route(q);assert all(p.Pine.EDGE[0]<=r<=p.Pine.EDGE[1] and p.Pine.EDGE[2]<=b<=p.Pine.EDGE[3] for r,b in w) and max(math.dist(a_,b_) for a_,b_ in zip(w,w[1:]+w[:1]))<1.8,n
assert pt.clean([(99,99),(-99,-99)])==[(7.5,9),(-5,-12)] and pt.simplify([(0,0),(1,.1),(2,0),(3,.1),(4,0),(4,4)])==[(0,0),(4,0),(4,4)]
for bad in ('pattern=[(1,2)]','pattern=__import__("os").getcwd()','x=1','pattern=[(1,2),(3,"a")]','pattern=[(1,2),(3,1e999)]','((('):
    try:pt.from_python(bad);raise SystemExit('accepted '+bad)
    except ValueError:pass
assert 'import' not in pt.to_python('a\nimport os',pt.BUILTIN['Snake']).replace('# Amber Trail pattern: a import os','')
# steering
assert [p.heading(*v) for v in ((3,0),(-3,3),(.1,.2),(0,-4))]==['D','AW','','S'] and p.heading(np.float64(3),np.float64(2))=='DW'
# gauge
hud=np.asarray(a.Image.open('hud.png').convert('RGB'))
for frac in (0,.1,.5,.96,1):
    s=hud.copy();s[25:54,31:252]=(112,113,116);s[25:54,31:31+int(221*frac)]=(63,250,110) if frac<1 else (247,0,23)
    assert abs(p.bag(s)-frac)<.02,frac
# every colour of the bar, measured in the game from 27% to full; around 70% it is a dull olive
strip0=np.zeros((124,365,3),'uint8');keep=a.barready;a.barready=lambda s:10
for frac,color in ((.27,(76,239,127)),(.45,(99,208,113)),(.65,(134,159,92)),(.7,(144,144,86)),(.74,(155,130,79)),(.88,(191,79,57)),(1,(247,0,23)),(0,(0,0,0))):
    s=strip0.copy();s[:,31:251]=(106,112,102);s[:,31:31+round(220*frac)]=color;assert abs(p.bag(s)-frac)<.01,(frac,p.bag(s))
a.barready=keep
# the see-through bar in front of yellow hive and dark wall
stuck=np.asarray(a.Image.open('testdata/hud_stuck.png').convert('RGB'))[:124,248:];assert a.barready(stuck) is None and p.bag(stuck) is not None and p.bag(stuck)<.02,p.bag(stuck)
assert p.bag(np.full((124,365,3),90,'uint8')) is None,'no bar at all'
for i in range(1,5):assert p.bag(np.asarray(a.Image.open(f'testdata/bar_prompt{i}.png'))) is None,'a blue prompt over the bar read as 53%'
assert abs(p.bag(np.asarray(a.Image.open('testdata/bar_blue_floor.png')))-562983/7550442)<.03
# prompts must not be mistaken for each other
def pane(f):return np.asarray(a.Image.open(f).convert('RGB'))[40:190,:440]
assert a.fullprompt(pane('ramp3.png'),p.cannon_text) and not a.maskprompt(pane('ramp3.png')) and not a.empty_prompt(pane('ramp3.png'))
# hive heading from above, day and night
for i,turns in enumerate([3,2,1,0,-1,-2,-3,4]):
    f=L(f'hivetop{i}.jpg');assert p.hive_side(f)==turns and p.hive_side((f*.5).astype('uint8'))==turns,i
assert p.hive_side(L('hivefog.jpg'))==-1,'the white fog of a snow storm'
# up the ramp at night: the glowing pad of the last hive, 5 tiles to the left, must not call the character back
class Ramp(p.Pine):
    def __init__(s):s.x=0.
    steer=tap=wait=log=lambda s,*a,**k:None
    def go(s,d,n,jump=False):s.x+=n*(('D' in d)-('A' in d));return n,False
    def pad(s,ground=True):return (-5-s.x,0.) if s.x<2 else (7-s.x,.1)
    def prompt(s,kind):return abs(s.x-7)<.7
j=Ramp();j.up_ramp();assert abs(j.x-7)<.7,j.x
# homecoming: a reset deletes the pollen, so it is only allowed with an empty bag or after the walk failed
class Stop(Exception):pass
def job(level,hive=False,walk=None):
    log=[];j=p.Pine(0,lambda:None,lambda t:None);j.gauge=lambda im=None:level[0];j.prompt=lambda n,strip=None:hive;j.goto=lambda *a:None;j.release=lambda:None;j.wait=lambda t:None;j.pad=lambda:None;j.to_blue=lambda:log.append('cannon');j.to_pad=lambda jump=True:log.append('hives')
    def respawn():log.append('reset');level[0]=0
    def walk_home():
        log.append('walk')
        if walk:raise walk
    j.find_field=lambda:False;j.respawn=respawn;j.glide_home=walk_home;j.walk_home=lambda:log.append('on foot')
    for n in ('honey','face_hive','to_cannon','fly'):setattr(j,n,lambda n=n:log.append(n))
    return j,log
for level,hive,walk,want in [([.9],0,None,['walk']),([None],0,None,['walk']),([0],0,None,['reset']),([.9],1,None,[]),([.9],0,p.Lost('x'),['walk','reset'])]:
    j,log=job(level,hive,walk);j.come_home();assert log==want,(level,log)
assert j.bags==1
# with pollen in the bag it tries again: from the field, from the cannon pad, or from the landing spot
j,log=job([.9],walk=p.Lost('x'));j.find_field=lambda:True;j.come_home();assert log==['walk']*5+['reset'],log
j,log=job([.9],walk=p.Lost('x'));pads=iter([(3,1),(3,1)]);j.pad=lambda:next(pads);j.come_home();assert log==['walk','cannon'] and not j.bags,log
j,log=job([.9]);first=[1]
def landing():
    log.append('walk');j.landed=True;raise p.Lost('x')
j.overhead=lambda:None;j.tap=lambda *q,**k:None;j.square=lambda:True;j.glide_home=landing;j.come_home();assert log==['walk','hives'] and not j.bags,log
# one wrong look at the bar must not count as empty
j,log=job([0]);looks=iter([0.,.7]);j.gauge=lambda im=None:next(looks);assert not j.empty()
# pad 16 beside the blue cannon, day and night
for f,want in (('pad_near.jpg',(4.4,-6.7)),('pad_beside.jpg',(4.6,.4)),('pad_none.jpg',None)):
    for dim in (1,.5):q=p.blue_pad((S(L(f))*dim).astype('uint8'));assert q==want if want is None else max(abs(q[0]-want[0]),abs(q[1]-want[1]))<.3,(f,q)
# up to the blue cannon: one missed look at the prompt keeps it circling the pad, never past it to the drop in the east
j=p.Pine(0,lambda:None,lambda t:None);spot=[-4.6,-.4];far=[];looks=[0];
def walk(d,n,jump=False):spot[0]+=n*(('D' in d)-('A' in d));spot[1]+=n*(('W' in d)-('S' in d));far.append(spot[0]);return n,False
def prompt(n):looks[0]+=math.hypot(*spot)<1.8;return math.hypot(*spot)<1.8 and looks[0] not in (2,3,4,5)
class There(Exception):pass
def arrived(n):
    if n=='blue':raise There
j.go,j.prompt,j.pad,j.wait,j.mark=walk,prompt,lambda ground=True:(-spot[0],-spot[1]),lambda t:None,arrived
try:j.to_blue()
except There:pass
assert looks[0]>5 and max(far)<1.8,(looks,far)
j,log=job([.9]);j.glider=False;j.come_home();assert log==['on foot']
j,log=job([.5])
try:j.run();raise SystemExit('must refuse')
except p.Lost:assert log==[]
# the way to the hive: found from the ramp once, then straight there, also when it has moved; a free hive is claimed after joining
class Row(p.Pine):
    """Six pads 9 tiles apart, counted from the ramp at 0 to the left. The character lands at -28."""
    def __init__(s,own,free=()):super().__init__(0,lambda:None,lambda t:None);s.x=-28.;s.own,s.free=own,set(free);s.steps=0;s.landed=True;s.haste=1.2
    def go(s,d,n,jump=False):
        s.steps+=n
        if d in 'WS':return n,False
        real=n*s.haste if n<2 else n;x=min(0,max(-58,s.x+(real if d=='D' else -real)));w=abs(x-s.x);s.x=x;return min(n,w),w<n-.01
    def slide(s,d,n):x=s.x;w=s.go(d,n)[1];return abs(s.x-x),w
    at=lambda s:next((k for k in range(6) if abs(s.x+5+9*k)<2),None)
    pad=lambda s,*a:None
    def prompt(s,n,strip=None):r=s.at() is not None and (s.at()==s.own if n=='hive' else n=='claim' and s.at() in s.free);return r
    def tap(s,k,*q,**z):
        if k=='E' and s.at() in s.free:s.own=s.at();s.free.clear()
    wait=lambda s,t:None
for own in range(6):
    r=Row(own);r.x=-12.;r.to_pad(jump=False);assert r.at()==own and r.home is None,'a search from anywhere says nothing about the landing spot'
    r.x=-28.;r.steps=0;r.to_pad(jump=False);first=r.steps;assert r.at()==own;r.up_ramp=lambda:None;r.to_cannon()
    for _ in range(3):r.x=-28+(_-1)*1.5;r.steps=0;r.to_pad(jump=False);assert r.at()==own and r.steps<first,(own,r.steps,first)          # the landing spot varies a little
    r.haste=1.9;r.x=-28.;r.steps=0;r.to_pad(jump=False);assert r.at()==own and r.steps<first,'haste changes the steps, not the place'
    r.own=(own+3)%6;r.x=-28.;r.to_pad(jump=False);assert r.at()==r.own,'moved to another hive'
# known from the way out: no search on the first trip either
for own in range(6):
    r=Row(own);r.x=-5.-9*own;r.landed=False;r.up_ramp=lambda:None;r.to_cannon();assert r.home is not None;r.landed=True;r.x=-28.;r.steps=0;log=[];r.log=log.append;r.to_pad(jump=False);assert r.at()==own and not any('one by one' in q for q in log),(own,log)
# the own hive as a number: one odd measurement does not change it, a wrong one is forgotten as soon as the hive is not there
r=Row(2);r.settle(None);[r.learn(f) for f in (23.2,22.1,37.6,23.9)];assert r.slot==2 and abs(r.home-5.7)<.01;r.learn(9.4);assert r.slot==2;q=Row(1);q.settle(4);q.to_pad(jump=False);assert q.at()==1 and q.slot is None
# back on foot: straight to the hive number
for own in range(6):r=Row(own);r.landed=False;r.settle(own);r.x=-56.;log=[];r.log=log.append;r.to_pad(jump=False);assert r.at()==own and sum('one by one' in q for q in log)==1 and r.steps<200,(own,r.steps)
# at the foot of the ramp the character can step up instead of being stopped: once the hive is known it must not walk on
class Step(Row):
    def go(s,d,n,jump=False):
        if d=='D' and s.x>-1:s.x+=n;return n,n>50
        return super().go(d,n)
    def pad(s,ground=True):return (11.,0.) if s.x>-2 else None
for slot in (None,2):r=Step(2);r.settle(slot);r.x=-23.;assert abs(r.to_ramp()-23)<1 and r.x<1,(slot,r.x)
r=Row(None,free=(1,4));r.landed=False;r.to_pad(jump=False,claim=True);assert r.at()==r.own==1,'the free hive nearest to the cannon'
r=Row(None);r.landed=False
try:r.to_pad(jump=False,claim=True);raise SystemExit('nothing was free')
except p.Lost:pass
pane=np.asarray(a.Image.open('testdata/claim_hud.png').convert('RGB'))[40:190,:440];assert a.fullprompt(pane,p.claim_text) and not a.maskprompt(pane) and not a.empty_prompt(pane) and not a.fullprompt(np.asarray(a.Image.open('hud.png').convert('RGB'))[40:190,:440],p.claim_text)
# event stops: every route is complete data, only due ones are visited, and only with an empty bag
import beesmas as B,tempfile
from pathlib import Path
for k,(name,secs,rest,loot) in B.STOPS.items():
    if k in B.BOOST:continue          # has a navigator of its own, test_booster.py
    way=B.way(k);assert way[0]==['ramp'] and secs>=1800
    for q in way+loot:assert q[0] in ('ramp','cannon','go','turn','wait','tap','jump','down','up') and (q[0]!='go' or 0<q[2]<120 and set(q[1])<=set('WASD')),(k,q)
f=Path(tempfile.mkdtemp())/'events.json';d=B.Diary(f);assert d.due(list(B.STOPS))==list(B.STOPS) and d.due(['feast'])==['feast']
d.done('wreath');d.done('feast',1800);assert 'wreath' not in B.Diary(f).due(list(B.STOPS)) and 'feast' not in d.due(['feast']);d.at['feast']-=1801;assert d.due(['feast'])==['feast']
f.write_text('{"wreath":9e99,"x":1,"feast":"no"}');assert B.Diary(f).at=={}
# in another field than planned: walk over the snow, or carry the bag home from there; never a reset while a known field is around
j,log=job([.9],walk=p.Astray('rose'));j.carry=lambda k,n:log.append('carry '+k);j.come_home();assert log==['walk','carry rose'] and not j.bags,log
j,log=job([.9],walk=p.Lost('x'));j.find_field=lambda:(_ for _ in ()).throw(p.Astray('strawberry'));j.carry=lambda k,n:log.append('carry '+k);j.come_home();assert log==['walk','carry strawberry'] and not j.bags,log
j=p.Pine(0,lambda:None,lambda t:None);went=[];j.find_field=lambda:True;j.goto=lambda a,b,t=8:went.append(j.name);j.go=lambda d,n,jump=False:went.append(d);j.release=lambda:None;j.cross('cactus');assert went==['Pine Tree Forest','D','Pumpkin Patch','S'],went
went.clear();j.back('cactus');assert went==['Cactus Field','W','Pumpkin Patch','A'] and j.dims is None and j.name=='Pine Tree Forest',went
class Tourist(p.Pine):
    pad=lambda s,*a:None
    def launch(s,k=''):s.keys.append('E');return time.monotonic()
    def __init__(s,ready,bag=0.):super().__init__(0,lambda:None,s.note);s.ready=ready;s.bag=bag;s.told=[];s.walked=[];s.keys=[];s.resets=0;s.events=tuple(k for k in B.STOPS if k not in B.BOOST);s.diary=B.Diary(Path(tempfile.mkdtemp())/'e.json')
    def note(s,t):s.told.append(t)
    def go(s,d,n,jump=False):assert d,'a step needs a direction';s.walked.append((d,n));return (0 if n==75 else n),n==75
    def empty(s):return s.bag==0
    def prompt(s,n,strip=None):return s.ready
    def tap(s,k,*q,**z):s.keys.append(k)
    def respawn(s):s.resets+=1
    steer=wait=lambda s,*q:None
    face_hive=up_ramp=lambda s:None
t=Tourist(True);t.visits();assert t.got==len(t.events)==t.resets and t.keys.count('E')>=len(t.events) and not t.diary.due(t.events),t.told
t=Tourist(False);t.visits();assert t.got==0 and t.resets==len(t.events) and all('30 minutes' in q for q in t.told[1::2]) and not t.diary.due(t.events)
t=Tourist(True,.5);t.visits();assert t.got==t.resets==0 and not t.walked,'never with pollen in the bag'
for f,want in (('refused1.png',True),('refused2.png',True),('claim_hud.png',False),('not_refused.png',False)):q=np.asarray(a.Image.open('testdata/'+f).convert('RGB'))[40:190,:440];assert p.refused(q)==want and not (want and p.e_key(q)),f
_hud,_left=a.hud,p.booster.time_left;a.hud=lambda h:np.zeros((205,613,3),'uint8')
t=Tourist(False);t.prompt=lambda n,strip=None:n=='no';t.visits();assert t.got==0 and not t.diary.due(t.events) and 'not available' in t.told[1]
p.booster.time_left=lambda q:754;t=Tourist(False);t.events=('wreath',);t.prompt=lambda n,strip=None:n=='no';t.visits();assert t.got==0 and abs(B.STOPS['wreath'][1]-(time.time()-t.diary.at['wreath'])-759)<2,'back when the game says it is ready'
a.hud,p.booster.time_left=_hud,_left
# the booster trip: what the game says decides what is noted
class Went:
    def __init__(s,j,home):s.j=j
    def run(s):return s.j.answer
_B=p.booster.Booster;p.booster.Booster=Went
for answer,got,wait,text in ((('used',2697),1,2700,'Used'),(('used',None),1,2700,'Used'),(('cooling',600),0,603,'cooling down'),(('failed','Pad 4 is out of sight'),0,600,'Pad 4 is out of sight')):
    t=Tourist(True);t.answer=answer;t.gauge=lambda im=None:0.;t.visits(('redboost',));assert t.got==got and t.resets==1 and abs(B.STOPS['redboost'][1]-(time.time()-t.diary.at['redboost'])-wait)<2 and text in t.told[1],(answer,t.told)
t=Tourist(True);t.answer=('used',1);t.gauge=lambda im=None:.5;home_=[];t.come_home=lambda:home_.append(1);t.visits(('redboost',));assert home_ and not t.resets,'pollen on the way is carried home'
p.booster.Booster=_B
assert set(B.READY)|set(B.ITEMS)<=set(B.STOPS)
assert p.e_key(pane) and not p.e_key(np.asarray(a.Image.open('testdata/no_prompt.png').convert('RGB'))[40:190,:440]) and not p.e_key(np.full((150,440,3),238,'uint8'))
# hive direction when the yellow mass sits between two turns, and the zoom check
for n in (1,2,3):assert p.hive_side(L(f'hiveside{n}.jpg'))==n,n
full=L('hiveside2.jpg');near=cv.resize(full[540//2-212:540//2+212,480-377:480+377],(960,540));assert abs(p.shrunk(p.rings(near),p.rings(full))-1.27)<.05 and abs(p.shrunk(p.rings(full),p.rings(full))-1)<.01
# token kinds and their order: the first kind on the list goes first even when it is farther away, an unwanted kind is left alone
class Meadow(p.Pine):
    def __init__(s,things,**k):
        super().__init__(0,lambda:None,lambda t:None);s.things=things;s.aims=[];s.pos.right,s.pos.bottom=9.,14.;vars(s).update(k)
    def shot(s):s.pos.seen=time.monotonic();return None
    def track(s,big=None):return True
    def gauge(s,im=None):return .5
    def grip(s,first=False):pass
    def use(s,w):pass
    def push(s,k):return k
    def steer(s,k):pass
    def release(s):pass
    def debug(s,big,view,found,memo,goal,level):s.aims.append(goal and goal['kind'])
old=p.find_tokens;hot=lambda k:np.eye(len(p.NAMES))[p.NAMES.index(k)]
for kw,want in (({},'Token Link'),(dict(unwanted=('Token Link',)),'Honey'),(dict(order=('Honey','Token Link')),'Honey')):
    j=Meadow(None,**kw);p.find_tokens=lambda big,raw=None:([(.9,1.5,0.,0,0,hot('Honey')),(.9,-3.,-3.,0,0,hot('Token Link'))],None);j.gather(.4);assert j.aims[-1]==want and set(j.aims[:2])<={None,want},(kw,j.aims)
p.find_tokens=old
# twelve failures in a row stop the session; a success resets the count; a stop request passes through
j,log=job([0]);j.fly=lambda:(_ for _ in ()).throw(p.Lost('x'))
try:j.run();raise SystemExit('must stop')
except p.Lost:assert j.lost==12
j,log=job([0]);n=[0]
def flaky():
    n[0]+=1
    if n[0]>20:raise Stop
    if n[0]%2:raise p.Lost('x')
j.fly=flaky;j.gather=lambda limit:'Backpack ready'
try:j.run()
except Stop:assert j.lost==10
# hotbar: every slot matches only itself, and only a due, ready, unchanged slot is pressed
import hotbar as hb
P=[np.asarray(a.Image.open(f'testdata/slot{i}.png').convert('RGB')) for i in range(1,8)]
assert [[hb.same(x,y) for y in P] for x in P]==[[i==k for k in range(7)] for i in range(7)] and [hb.ready(x) for x in P]==[True]*5+[False,True]
assert hb.same(P[1],np.asarray(a.Image.open('testdata/slot2_tinted.png').convert('RGB'))),'scenery behind the slot must not matter'
now=list(P);hb.read=lambda *a:now;clock=[100.];real=p.time;pressed=[]
class T:monotonic=staticmethod(lambda:clock[0]);sleep=staticmethod(lambda t:None)
p.time=T
slot=lambda k,when,every:dict(key=str(k),when=when,every=every,picture=P[k-1])
j=p.Pine(0,lambda:None,lambda t:None,slots=[slot(2,'arrive',0),slot(4,'field',60),slot(6,'field',60),slot(5,'hive',0)]);j.area=lambda:(0,0,2560,1440);j.tap=lambda k,**q:pressed.append(k)
j.use('field');assert pressed==['4'];j.use('field');assert pressed==['4'];clock[0]+=61;j.use('field');assert pressed==['4','4'],pressed
now[3]=P[2];clock[0]+=61;j.use('field');assert pressed==['4','4'] and 'different' in j.slots[1]['note'],'a swapped item must not be pressed'
now[1]=None;j.use('arrive');assert pressed==['4','4'];j.use('hive');assert pressed==['4','4','5']
now[1]=P[1];clock[0]+=6;j.use('arrive');clock[0]+=500;j.use('arrive');assert pressed==['4','4','5','2'],'an arrival slot is retried, then pressed once'
p.time=real
# Discord reports, against a small local stand-in for Discord
import report as R,json,threading,email
from http.server import BaseHTTPRequestHandler,HTTPServer
tok='A-b_9'*12
assert R.parse(f' https://discord.com/api/webhooks/12345678/{tok}\n')==R.parse(f'https://ptb.discordapp.com/api/v10/webhooks/12345678/{tok}/')==f'12345678/{tok}'
for bad in ('',f'http://discord.com/api/webhooks/12345678/{tok}',f'https://discord.com.evil.net/api/webhooks/12345678/{tok}',f'https://evil.net/?https://discord.com/api/webhooks/12345678/{tok}',f'https://discord.com/api/webhooks/12345678/{tok}/../../x'):assert R.parse(bad) is None,bad
got=[];answers=[];jpgs=[]
class Fake(BaseHTTPRequestHandler):
    def do_POST(s):
        raw=s.rfile.read(int(s.headers['Content-Length']));kind=s.headers['Content-Type'];jpg=name=None
        if kind!='application/json':          # read the form the way a server does
            m=email.message_from_bytes(b'Content-Type: '+kind.encode()+b'\r\n\r\n'+raw);part={p.get_param('name',header='content-disposition'):p for p in m.get_payload()}
            raw=part['payload_json'].get_payload(decode=True);jpg=part['files[0]'].get_payload(decode=True);name=part['files[0]'].get_filename();assert name==('graphs.png' if jpg[:4]==b'\x89PNG' else 'game.jpg')
        e=json.loads(raw);assert (e['embeds'][0].get('image')=={'url':f'attachment://{name}'} and jpg is not None)==(len(e['attachments'])==1)==(jpg is not None);jpgs.append(jpg);code=answers.pop(0) if answers else 200
        got.append((s.command,s.path,code,e['embeds'][0]['title'],e['embeds'][0].get('description','')));assert e['allowed_mentions']=={'parse':[]}
        s.send_response(code)
        if code==429:s.send_header('Retry-After','0.1')
        s.end_headers();s.wfile.write(json.dumps(dict(id=str(len(got)))).encode())
    do_PATCH=do_POST
    def log_message(s,*a):pass
web=HTTPServer(('127.0.0.1',0),Fake);threading.Thread(target=web.serve_forever,daemon=True).start();real=R.BASE;R.BASE=f'http://127.0.0.1:{web.server_port}/'
def until(ok,t=8):
    end=time.monotonic()+t
    while not ok():
        assert time.monotonic()<end,got
        time.sleep(.02)
class Job:stage='field';level=.42;cycles=tokens=bags=lost=0
R.EVERY=5.2;J=Job();answers[:]=[429];r=R.Reporter('1/x',J,95);until(lambda:len(got)==2)          # told to wait once, then delivered
assert [g[2] for g in got]==[429,200] and got[1][3]=='Trip 1: Gathering' and '42%' in got[1][4]
J.stage='home';until(lambda:len(got)==3);assert got[2][:2]==('PATCH','/1/x/messages/2') and 'Heading home' in got[2][3]
r.note('Gathering');J.lost=1;r.note('Blue cannon not found. Recovering (1 of 5)');r.note('Returning to hive');until(lambda:len(got)==4);assert got[3][3:]==('Problem','Blue cannon not found. Recovering (1 of 5)')
J.tokens=57;J.cycles=1;until(lambda:len(got)==5);assert got[4][0]=='PATCH' and got[4][3]=='Trip 1: honey made' and '57 tokens' in got[4][4]
until(lambda:len(got)==6);assert got[5][0]=='POST' and got[5][3].startswith('Trip 2');answers[:]=[404];until(lambda:len(got)==8,14);assert got[6][0]=='PATCH' and got[7][0]=='POST','a deleted message is posted again'
r.finish('Roblox window too small');r.thread.join(5);assert not r.thread.is_alive() and [g[3] for g in got[8:]]==['Trip 2: not finished','Run stopped by itself']
n=len(got);J.cycles=0;r=R.Reporter('1/x',J,95);until(lambda:len(got)==n+1);J.cycles=1;r.finish('One trip done');r.thread.join(5);assert [g[3] for g in got[n+1:]]==['Trip 1: honey made','Run finished']
assert not any(jpgs);J.cycles=J.lost=0;n=len(got);shots=[b'\xff\xd8 one\r\n--\r\n\xff\xd9',b'\xff\xd8two'];r=R.Reporter('1/x',J,95,lambda:shots.pop(0));until(lambda:len(got)==n+1)
J.lost=1;r.note('Lost');until(lambda:len(got)==n+2);r.finish('Stopped');r.thread.join(5);assert jpgs[n:]==[b'\xff\xd8 one\r\n--\r\n\xff\xd9',b'\xff\xd8two',None,None],'pictures arrive unchanged, and a failed one leaves a plain report'
assert R.picture(0) is None
answers[:]=[404];assert 'does not know' in R.test('1/x');assert 'sent' in R.test('1/x')
answers[:]=[404]*9;n=len(got);r=R.Reporter('1/x',J,95);until(lambda:r.dead);r.finish('Stopped');r.thread.join(5);assert len(got)==n+1 and 'no longer exists' in r.error,'a dead link is not tried again'
web.shutdown();web.server_close();r=R.Reporter('1/x',J,95);until(lambda:r.error);r.finish('Stopped');r.thread.join(9);assert r.error=='no connection' and not r.thread.is_alive();assert 'could not be reached' in R.test('1/x')
# the report with graphs: reading the counter, adding up, and sending
import hourly as Q
B=lambda f:np.asarray(a.Image.open('testdata/'+f).convert('RGB'))[18:66,85:315]
assert Q.honey(B('honey1.png'))==1225370437 and Q.honey(B('honey2.png'))==1225891792 and Q.honey(B('honey1.png')[:,:100]) in (None,1225370,12253) and Q.honey(np.zeros((48,230,3),'uint8')) is None
st=Q.Stats();Z=Job();Z.stage='field'
for k,v in enumerate((1000000,1000500,None,9000000000,1001000,900000,900400,900900)):Z.tokens=k;st.add(k*3.,v,Z)          # a misread, then honey spent in the shop
assert st.earned==1900 and st.honey==900900,(st.earned,st.honey);w1=Q.summary(st,0,99)[1];assert w1['Activity'][0]==('Gathering','0m 21s') and w1['Results'][1][1]=='7' and Q.short(1.152e12)=='1.152T' and Q.short(691.8e9)=='691.8B'
web=HTTPServer(('127.0.0.1',0),Fake);threading.Thread(target=web.serve_forever,daemon=True).start();R.BASE=f'http://127.0.0.1:{web.server_port}/';R.HOUR,R.LEAST,R.SAMPLE=3,1,.5;answers.clear();J.cycles=J.lost=0;n=len(got);v=[5000]
def count():v[0]+=700;return v[0]
r=R.Reporter('1/x',J,95,count=count);until(lambda:any('Hourly report' in g[3] for g in got[n:]));time.sleep(1.5);r.finish('Stopped');r.thread.join(9);assert not r.error,r.error
new=[(g[3].split('] ')[-1],bool(b) and b[:4]==b'\x89PNG') for g,b in zip(got[n:],jpgs[n:])];assert ('Hourly report',True) in new and new[-1]==('Run finished',False) and new[-2]==('Last part of this run',True),new
web.shutdown();R.BASE=real
# markers: a spot on the ground and its pixel belong together
for px,py in ((320,180),(100,60),(500,300)):
    e,n=p.ground(px,py);x,y=p.screen(float(e),float(n)-p.ME,2560,1440);assert abs(x-4*px)<.01 and abs(y-4*py)<.01
# the mouse: a click by hand ends the hold and another window may need the pointer; the macro takes it back once it is left alone
class Hands:
    pos=[0,0];keys=set();ups=downs=0
    def GetCursorPos(s,r):r._obj.x,r._obj.y=s.pos
    def SetCursorPos(s,x,y):s.pos[:]=[x,y]
    def GetAncestor(s,h,k):return h
    def GetAsyncKeyState(s,k):return 32768 if k in s.keys else 0
    def mouse_event(s,f,*a):
        if f==2:s.keys.add(1);s.downs+=1
        else:s.keys.discard(1);s.ups+=1
M=Hands();old=p.u,p._at,p.time;clock[0]=100.;p.u,p.time=M,T;p._at=lambda pt:9 if pt.x>2000 else 7
j=p.Pine(7,lambda:None,lambda t:None);j.area=lambda:(0,0,2560,1440);j.grip(True);assert M.downs==1 and M.pos==[1280,892]
clock[0]+=5;j.grip();assert M.downs==1,'left alone while it holds'
M.keys.discard(1);M.pos[:]=[600,600];j.grip();clock[0]+=.5;j.grip();assert M.downs==1;clock[0]+=.6;j.grip();assert M.downs==2 and M.pos==[1280,892],'clicks again after a click by hand'
M.pos[:]=[2100,300];j.grip();assert 1 not in M.keys,'the other window gets the mouse';clock[0]+=2;j.grip();assert M.downs==2;clock[0]+=1.1;j.grip();assert M.downs==3 and M.pos==[1280,892]
M.keys.add(2);j.grip();j.grip();assert not j.turned;M.keys.discard(2);j.grip();assert j.turned
p.u,p._at,p.time=old
# the console: repeated lines are counted, old ones drop out, and the macro reports its checks
import console as C
g=C.Log();[g.add(t) for t in 'aab'];assert [q[1:3] for q in g.rows]==[['a',2],['b',1]] and C.line(g.rows[0]).endswith('a  x2') and [q[1] for q in g.last(1,1)]==['a'] and g.last(5,2)==[]
for i in range(1500):g.add(str(i))
assert len(g.rows)==1000 and g.rows[-1][1]=='1499'
g=C.Log();j=p.Pine(0,lambda:None,lambda t:None,log=g.add);keep=a.hud,a.fullprompt;a.hud=lambda h:np.zeros((190,500,3),'uint8');a.fullprompt=lambda *q:False;assert j.prompt('cannon') is False and g.rows[-1][1]=='Checking for the red cannon: not here';a.hud,a.fullprompt=keep
import console,tempfile,pathlib
with tempfile.TemporaryDirectory() as d:
    g=console.Log();f=pathlib.Path(d)/'log.txt';g.keep(f);g.add('one');g.keep(f);g.add('two',True);g.file.close();g.add('three')
    assert 'one' in f.with_suffix('.old.txt').read_text() and '> two' in f.read_text() and g.n==3 and g.file is None
# up to the blue cannon with haste: short steps are never reported as blocked, so standing still has to be seen on the pad
class Edge(p.Pine):
    def __init__(s):super().__init__(0,lambda:None,lambda t:None);s.x=3.;s.hops=0
    def pad(s,ground=True):return (s.x,.2)
    def go(s,d,n,jump=False):return n,False          # says it walked, but the edge of the platform holds it
    def hop(s,d,n):s.hops+=1;s.x-=n
    def prompt(s,n,strip=None):return s.x<1
    wait=about=mark=lambda s,*a:None
    def launch(s,k=''):raise p.Lost('fired')
j=Edge()
try:j.to_blue()
except p.Lost as ex:assert str(ex)=='fired' and j.hops==1,(ex,j.hops)
# the yellow cannon: blind under the roof at first, then level with its pad, and never fired without its prompt
class Roof(p.Pine):
    def __init__(s,there=True):super().__init__(0,lambda:None,lambda t:None);s.x,s.y,s.there=0.,7.,there
    def pad(s,ground=True,reach=None,band=None):return next(((11-s.x,y-s.y) for y in (0,-5.3) if band is None or band[0]<y-s.y<band[1]),None) if s.y<4 and s.there else None
    def go(s,d,n,jump=False):s.x=min(8.,s.x+n) if d=='D' else s.x;s.y-=n*(d=='S')-n*(d=='W');return n,s.x==8
    def climb(s,d,n,late=False):s.x=11.
    def prompt(s,n,strip=None):return s.there and s.x>10 and abs(s.y)<1.5
    wait=lambda s,t:None
j=Roof();j.yellow();assert j.prompt('fire') and abs(j.y)<1
try:Roof(False).yellow();raise SystemExit('no cannon, yet it went on')
except p.Lost:pass
# a flight counts from the lift-off, not from the key press: a stutter must not open the glider early
class Shot(p.Pine):
    def __init__(s,lag):super().__init__(0,lambda:None,lambda t:None);s.lag=lag;s.t=50.;s.seen=[]
    def monotonic(s):return s.t
    def sleep(s,x):s.t+=x
    perf_counter=time.perf_counter
    def key(s,k,down):
        if k==ord('E') and down:s.fired=s.t+s.lag
        if k==0x20 and down:s.seen.append(s.t-s.fired)
    def shot(s):s.t+=.04;return np.full((360,640,3),200 if s.t>=getattr(s,'fired',1e9) else 60,'uint8')
    def arrive(s):pass
for lag in (.2,.6,1.5):
    j=Shot(lag);p.time=j
    try:j.fly();a=j.seen[0];j=Shot(lag);p.time=j;j.follow([['down','E'],['down','W'],['wait',.1],['up','E'],['wait',.58],['tap','space',2]]);b=j.seen[0]
    finally:p.time=time
    assert abs(a-(.925-p.Pine.LIFT))<.08 and abs(b-(.68-p.Pine.LIFT))<.08,(lag,a,b)
# the rings over the game stay on their token although the macro's own idea of its place jitters and comes only ten times a second
class Ink:
    """A canvas that only remembers."""
    def __init__(s):s.at={};s.n=0
    def make(s,*q,**k):s.n+=1;s.at[s.n]=q;return s.n
    create_line=create_oval=create_text=make
    def coords(s,i,*q):s.at[i]=q
    def itemconfigure(s,*q,**k):pass
    def delete(s,i):s.at.pop(i)
def ring_error(jitter,seed=2):
    g=np.random.default_rng(seed);m=console.Markers.__new__(console.Markers);m.v=Ink();m.box=(0,0,2560,1440);m.screen=p.screen;m.sight=None;m.here=None;m.last=0.;m.rings={};m.pops=[];m.done={};m.aim=None;m.ok=True;m.line=m.v.make();m.dot=[m.v.make(),m.v.make()];m.name=[m.v.make(),m.v.make()]
    off=[];moved=[];old=None;tok=(7.,16.);k=0
    for i in range(240):          # four seconds at 60 pictures a second, walking east at 9 tiles a second there and back
        t=i/60;x=9+3*math.sin(t*1.5);keys={'D'} if math.cos(t*1.5)<0 else {'A'}
        if i%6==0:m.sight=dict(at=t,spot=(x+g.normal(0,jitter),14+g.normal(0,jitter)),keys=keys,pace=abs(4.5*math.cos(t*1.5)),items=[(1,tok[0]+g.normal(0,jitter),tok[1]+g.normal(0,jitter),'Token Link')],goal=1,point=(9,14),wide=1.)
        m.move(t);a,b,c_,d=m.v.at[m.rings[1]['ink'][1]];X,Y=(a+c_)/2,(b+d)/2;tx,ty=p.screen(x-tok[0],tok[1]-14,2560,1440)
        if i>40:off.append(math.hypot(X-tx,Y-ty))
        if old and i>40:moved.append(math.hypot(X-old[0]-(tx-old[2]),Y-old[1]-(ty-old[3])))
        old=X,Y,tx,ty
    return np.mean(off),np.percentile(moved,99)
off,jump=ring_error(.12);assert off<16 and jump<4,(off,jump)          # pixels in a 2560 wide game, where a ring is 88 across
# quest fields: in the middle of Strawberry Field the map fails, the rim of the bed still tells the place
import glob
j=p.Pine(0,lambda:None,lambda t:None);j.dims=p.atlas.use('strawberry');im=cv.resize(L('strawberry_mid.jpg'),(p.W,p.H),interpolation=cv.INTER_AREA);q=p.atlas.locate(im,(0,));assert not p.sure(q)
j.pos=p.Position(9.2,10.9);j.pos.seen=0;j.edges(im);assert j.pos.seen and abs(j.pos.right-8.9)<.5,j.pos.right;j.pos=p.Position(16.,10.9);j.pos.seen=0;j.edges(im);assert not j.pos.seen,'an edge that does not fit is ignored'
p.atlas.use(None)
# quests: a real log of 14 quests as filmed, and what is done about it
import quests as Q
d=np.load('testdata/questlog.npz');log=Q.read(list(d['panes']),[int(v) for v in d['at']])
assert [(q['title'],q['giver'],len(q['tasks'])) for q in log]==[("Onett's Yard Art on The Lid",'onett',7),("Science Bear's Beesmas Lights",'science',7),("Honey Bee's Honey Wreath?",'honey',9),('Polar Bear: Aromatic Pie','polar',4),("Spirit Bear's Galentine's Shrine",'spirit',10),("Polar Bear's Beesmas Feast",'polar',7),("Dapper Bear's Samovar",'dapper',9),('Capsaicin Collector','black',3),("Panda Bear's Snowbear",'panda',6),('Star Journey 2','onett',12),('Brown Bear: White-Pepp-Pinap','brown',3),('The First Offering','spirit',7),('Liquid Motivation','dapper',5),('Repairing Robo Bear','robo',4)],[(q['title'],q['giver'],len(q['tasks'])) for q in log]
whole=np.zeros((int(d['at'][-1])+1215,300,3),'uint8')          # the same list in lower windows: fewer turns of the wheel, every page seen as open and followed
for at0,im in zip(d['at'],d['panes']):whole[at0:at0+1215]=im
for h in (488,620,794,1215):
    way=100*Q.turns(whole[:h]);at=[*range(0,len(whole)-h,way),len(whole)-h]
    for a0,b0 in zip(at,at[1:]):assert Q.showing(whole[b0:b0+h]) and abs(Q.scrolled(whole[a0:a0+h],whole[b0:b0+h])-(b0-a0))<2,(h,a0)
assert Q.pane(np.zeros((774,1376,3),'uint8')).shape==(488,300,3) and not Q.showing(Q.pane(np.zeros((774,1376,3),'uint8')))
by={q['title']:q for q in log};t=by['Brown Bear: White-Pepp-Pinap']['tasks'];assert [(q['done'],q['need']) for q in t]==[(75898412,120000000),(32216,100000000),(1174124,59000000)] and t[1]['field']=='pepper' and t[0]['colour']=='white'
assert [Q.giver(q) for q in log if Q.giver(q)]==['polar','black','brown','spirit'],'event quests of the same bears are something else'
G=('polar','brown','black');keep=set(Q.READY);Q.READY.clear();Q.READY.update(('rose','pumpkin','pineapple','dandelion','strawberry','spider'));later={};done=[]
for _ in range(20):
    job=Q.plan(log,G,later,0,('Star Journey 2',))
    if not job:break
    done.append(job[1] if job[0]=='field' else 'visit '+job[1])
    if job[0]=='field':job[4]['done']=job[4]['need']
    else:later['visit '+job[1]]=9
assert done==['rose','visit polar','pumpkin','dandelion','pineapple','pumpkin'],done          # what can be finished first, then parts of the others; nothing of a quest that is switched off
q=dict(title='Polar Bear: Ladybug Poppers',giver='polar',event=False,tasks=[Q._task('Defeat 30 Ladybugs. 112/30',.4)]);assert q['tasks'][0]['done']==12 and Q.plan([q],G,{},0)[:3]==('field','strawberry',45),'the length of the bar beats a misread number'
assert Q.plan([q],('polar',),{'ladybugs strawberry':9},0) is None,'a defeated monster needs time';assert Q._digits('Collect 5.OOO Red. IO/2O')=='Collect 5.000 Red. 10/20' and Q._digits('Obtain 1 Oil')=='Obtain 1 Oil'
assert Q._task('Collect 120.000 Pollen from the Pose Field. 416/120.000',.0)['field']=='rose' and Q._task('Talk to Polar Bear',0)['done']==1 and not Q.places(Q._task('Collect 40.000.000 Goo from the Rose Field. 1/2',0))
t=Q._task('Collect 30.000.000 Pollen from the Pumpkin Patch. 15.787.60V30.000.000',.526);assert t['done']==15787601 and t['text'].endswith('Patch.'),t
t=Q._task('Collect 120.000.000 Pollen from the Pepper Patch. 117.336.391/120.000.000',.99);assert t['done']==117336391 and Q.left(dict(tasks=[t])),'nearly done is not done'
assert not Q.left(dict(tasks=[Q._task('Collect 50.000.000 Pollen from the Spider Field. Complete!',1.)])) and Q.left(dict(tasks=[Q._task('Collect 120.000.000 Pollen from the Pepper Patch. 120.000.000/120.000.000',.99)])),'a misread number'
assert Q.plan([],G,{'visit polar':1,'visit brown':1,'visit black':1},0) is None and Q.plan([],G,{},0)[:2]==('visit','polar')
Q.READY.clear();Q.READY.update(keep)
def quests3():
    one=lambda title,giver,*t:dict(title=title,giver=giver,event=False,tasks=[Q._task(*q) for q in t])
    return [one('Polar Bear: Beetle Brew','polar',('Collect 140.000 Pollen from the Pineapple Patch. 0/140.000',0),('Collect 40.000 Pollen from the Dandelion Field. 857/40.000',.02),('Defeat 8 Ladybugs. 4/8',.5)),
     one('Star Journey 2','onett',('Use the Red Portal 10 Times. 0/10',0)),one('Brown Bear: Solo-Spide','brown',('Collect 150.000.000 Pollen from the Spider Field. Complete!',1))]
class Errands(p.Pine):
    """A game with a quest log; the trips themselves are only noted."""
    def __init__(s,log,fail=()):super().__init__(0,lambda:None,lambda t:s.told.append(t));s.told=[];s.done=[];s.book=log;s.fail=set(fail);s.bag=0.;s.quests=True;s.givers=('polar','brown');s.home_=True
    def questlog(s):return s.book
    def empty(s):return s.bag==0
    def prompt(s,n,strip=None):return s.home_
    def respawn(s):s.bag=0.;s.home_=True;s.done.append('reset')
    def honey(s):s.bag=0.;s.done.append('honey')
    def visit(s,g):
        s.done.append('visit '+g);s.home_=False
        if g in s.fail:raise p.Lost('nobody')
        s.book=[q for q in s.book if Q.giver(q)!=g]
    def visits(s):pass
    def come_home(s):
        if not s.home_:s.bags+=not s.empty();s.respawn()
    def errand(s,f,limit,rest=None):
        s.done.append(f)
        if f in s.fail:s.bag=.5;s.home_=False;raise p.Lost('gone')
        for q in s.book:
            for t in q['tasks']:
                if f in Q.places(t):t['done']=t['need']
Q.READY.update(('pineapple','dandelion','spider','strawberry','mushroom','clover'))
# a machine that a quest wants used: once per cooldown, only while it is asked for, and not for a quest that is switched off
class Booster(Errands):
    def __init__(s,log,counts=True):super().__init__(log);s.diary=p.beesmas.Diary(Path(tempfile.mkdtemp())/'e.json');s.events=();s.counts=counts
    def visits(s,keys=None):
        for k in s.diary.due(keys or ()):
            s.done.append(k);s.diary.done(k)
            if s.counts:t=s.book[-1]['tasks'][0];t['done']+=1
boost=lambda n:dict(title='Star Journey 2',giver='onett',event=False,tasks=[Q._task(f'Use the Red Field Booster 5 Times. {n}/5',n/5)])
t=boost(1);assert t['tasks'][0]['use']=='redboost' and t['tasks'][0]['done']==1 and Q.left(t) and Q.able(t)==2 and not Q.able(dict(t,tasks=[Q._task('Use the Red Portal 10 Times. 0/10',0)]))
j=Booster([boost(1)]);j.givers=();j.chores();assert j.done==['redboost'] and j.book[0]['tasks'][0]['done']==2,j.done
j.chores();assert j.done==['redboost'],'not again before 45 minutes';j.diary.at['redboost']-=2701;j.chores();assert j.done==['redboost']*2
j=Booster([boost(1)],False);j.givers=();j.chores();assert j.done==['redboost'],'an unread count does not send it there again and again'
j=Booster([dict(boost(1),tasks=[Q._task('Use the Red Field Booster 5 Times. Complete!',1.)])]);j.givers=();j.chores();assert not j.done;j=Booster([boost(1)]);j.givers=();j.skip=('Star Journey 2',);j.chores();assert not j.done
_r=Q.recognise
for said,good in (('Open Shop',False),('Use the Red Field Booster',True),('se he e le booster',True),('Trade with somebody',False),('Enter the Portal',False)):
    Q.recognise=lambda ims,said=said:[(0,0,0,0,0,said)]
    assert p.Pine.offer(type('O',(),{'log':lambda s,t:None})(),np.zeros((150,440,3),'uint8'),'any')==good,said
Q.recognise=_r
assert 'redboost' not in p.beesmas.READY and p.beesmas.BOOST==('redboost',)
j=Errands(quests3());j.chores();assert [q for q in j.done if q not in('honey','reset')]==['visit brown','dandelion','pineapple','strawberry','visit polar'] and j.handed==2 and not j.bags,j.done
j=Errands(quests3(),('brown','pineapple'));j.chores();assert j.done[0]=='visit brown' and j.done.count('pineapple')==3 and j.done.count('visit brown')==3 and 'dandelion' in j.done and j.bags==3 and j.handed==0,'three tries, then a pause'
j=Errands(quests3());j.bag=.5;j.chores();assert not j.done,'never with pollen in the bag';j=Errands(None);j.chores();assert not j.done and 'without quests' in j.told[0]
j=Errands(quests3());j.quests=False;j.chores();assert not j.done
# a chosen field: every trip goes there, one lost flight is tried again, and nothing of Pine Tree Forest happens
class Farm(Errands):
    n=0
    def errand(s,f,limit,rest=None):
        s.n+=1;s.done.append(f)
        if s.n==1:raise p.Lost('gone')
        s.enough=s.n==3
    def fly(s):raise SystemExit('wrong field')
    gauge=lambda s,im=None:s.bag
    to_cannon=walk_out=face_hive=fly
j=Farm([]);j.quests=False;j.farm='strawberry';j.run();assert [q for q in j.done if q!='honey']==['strawberry']*3 and j.lost==1,j.done
# a flash hides the field for a few looks: it waits in place. Outside the field it walks out at once
class Flash(p.Pine):
    looks=0
    def __init__(s,stage):super().__init__(0,lambda:None,lambda t:None);s.stage=stage;s.moved=0
    def where(s):s.looks+=1;return (1.,.5,10.,9.,0) if s.looks>5 else None
    def go(s,*a,**k):s.moved+=1;return 1,False
    overhead=tap=wait=release=lambda s,*a,**k:None
    alive=elsewhere=lambda s:None;pad=lambda s,*a:None;shot=lambda s:np.zeros((360,640,3),'uint8')
_bed=p.bed;p.bed=lambda im:(None,0.,2.,None);j=Flash('field');assert j.find_field() and j.moved==4,'at the rim it walks back in';p.bed=_bed
j=Flash('field');assert j.find_field() and not j.moved;j=Flash('home');assert j.find_field() and j.moved
# the character died in a field: no search from the hive, and the field gets a pause. A search for it once lasted 150 seconds, three times in a row
class Dead(Flash):
    def __init__(s,text):super().__init__('field');s.raw=np.zeros((900,1600,3),'uint8');s.text=text;s.had=.42;s.alive=lambda:p.Pine.alive(s)
    def shot(s):return s.raw
recognise=Q.recognise
try:
    Q.recognise=lambda a:[(0,0,0,0,0,j.text)]
    for text in ("You died' Your bees must recover at the hive",'You died! Your bees rnurt recover the hive'):
        j=Dead(text)
        try:j.find_field();raise SystemExit('died, and it did not notice')
        except p.Fell as ex:assert 'Pine Tree' in str(ex) and j.bags==1 and not j.looks and not j.moved
    j=Dead("Ninja Bee is out of energy! It's going to sleep");assert j.find_field() and not j.bags
finally:Q.recognise=recognise
class Killed(Errands):
    def errand(s,f,limit,rest=None):
        s.done.append(f)
        if f=='pineapple':s.home_=False;raise p.Fell('The character died in Pineapple Patch')
        super().errand(f,limit,rest)
j=Killed(quests3());j.chores();assert j.done.count('pineapple')==1 and 'dandelion' in j.done and 800<j.later['pineapple']-p.time.time()<=p.AWAY,'other quests go on, the field waits'
class Boss(Farm):
    """Dies in the chosen field: Pine Tree Forest until the boss is gone."""
    def errand(s,f,limit,rest=None):s.done.append(f);raise p.Fell('The character died in Mountain Top Field')
    to_cannon=face_hive=lambda s:None
    def fly(s):s.done.append('pine')
    def gather(s,limit=None):s.enough=s.done.count('pine')==2;return 'Backpack ready'
j=Boss([]);j.quests=False;j.farm='mountaintop';j.run();assert [q for q in j.done if q!='honey']==['mountaintop','pine','pine'],j.done
# a view saved under the wrong name must not hide the field the map shows: a Mountain Top view saved as Pine Tree Forest cost four trips
class Taught(p.Pine):
    def __init__(s,right):super().__init__(0,lambda:None,lambda t:None);s.name='Mountain Top Field';s.right=right;s.raw=np.zeros((360,640,3),'uint8');s.dims=(23.2,27.2)
    def look_around(s,most=4,views=True):s.known=p.fields.Look('pinetree',.99,'high',s.right,s.right,0,[],[],0,.7,.5) if views else p.fields.Look('mountaintop',.9,'medium',11.4,8.,0,[],[],0,.4,.1);return s.known
    def width(s,right,bottom):return None
    def shot(s):return s.raw
    def size(s,q,turns):return q
assert Taught(None).where()[2:4]==(11.4,8.) and Taught(9.).where() is None
# Mountain Top is laid out differently on every server: the ground around the bed has to be enough
import json
from PIL import Image
for f,(a,b) in json.load(open('testdata/mountaintop.json')).items():
    v=np.asarray(Image.open('testdata/'+f).convert('RGB'));q=p.fields.near(v,'mountaintop',a+1,b-1);k=p.fields.identify(v);assert math.dist(q[1:],(a,b))<.5 and k.field=='mountaintop' and k.sure>.6,(f,q,k)
# started in another field with pollen: that field's way home, never a reset
class Stray(Farm):
    def overhead(s):s.top=True
    def where(s):assert s.top,'compared with the map before the camera looked straight down'
    def claim(s):pass
    def prompt(s,n,strip=None):return False
    def empty(s):return False
    def find_field(s,walk=True):raise p.Astray('strawberry')
    def come_home(s):assert s.astray=='strawberry';s.enough=True
    def respawn(s):raise SystemExit('pollen deleted')
j=Stray([]);j.run();assert j.done==['honey']
j=Errands(quests3(),());j.errand=lambda f,limit,rest:j.done.append(f);j.chores();assert j.done.count('pineapple')==1 and any('No progress in Pineapple Patch' in t for t in j.told),'a trip to the wrong place is not repeated'
Q.READY.clear();Q.READY.update(keep)
# Roblox's own Disconnected box stops the macro: once it "gathered" behind it for 15 minutes
box=np.full((1440,2560,3),(90,150,130),'uint8');assert not p.cut_off(box);box[596:844,1080:1480]=(59,60,62);assert not p.cut_off(box),'a grey wall';box[788:825,1290:1465]=255;assert p.cut_off(box)
j=p.Pine.__new__(p.Pine);j.wide=1.2;j.steer=lambda *a:None;j.follow([]);assert j.wide==1,'a wide view must not be taken along on a route'
# the walk to the blue cannon must stop beside it at any speed: 5 tiles further is a ladder down to the Rose Field, where two full bags were lost
class Runner(p.Pine):
    """A character on the map of a pretend game: walks on while a picture is being worked on, as the real one does."""
    def __init__(s,real,lag):super().__init__(0,lambda:None,lambda t:None);s.real=real;s.lag=lag;s.spot=[6.,1.5];s.t=1000.;s.down=set();s.low=0.;s.pos.right,s.pos.bottom=6.,1.5
    def monotonic(s):return s.t
    def sleep(s,t):
        s.t+=t;k=s.real*t/math.sqrt(max(1,len(s.down)));s.spot[0]+=k*(('A' in s.down)-('D' in s.down));s.spot[1]+=k*(('W' in s.down)-('S' in s.down));s.low=min(s.low,s.spot[1])
    def key(s,k,down):(s.down.add if down else s.down.discard)(chr(k))
    def push(s,k):return k
    def shot(s):return np.zeros((p.H,p.W,3),'uint8')
    def size(s,q,turns):return q
    def locate(s,im,turns=None):
        q=(.3,.26) if -40<s.spot[1]<-28 else (.8,.6);q=(*q,*s.spot,0);s.sleep(s.lag);return q
for real in (5,7,9,12,14,16):
    for lag in (.06,.15,.25,.35):
        j=Runner(real,lag);p.time=j;p.atlas=j
        try:j.pos.seen=j.t;j.goto(j.PATH,j.BLUE,18)
        finally:p.time,p.atlas=time,atlas
        assert math.dist(j.spot,(j.PATH,j.BLUE))<1.5 and j.low>j.BLUE-2,(real,lag,j.spot,j.low)
assert {'rose','pumpkin','cactus','sunflower','mountaintop','spider','strawberry','dandelion','pineapple','blueflower'}<=Q.READY
# ---- 6.0
# the place gets lost while gathering with pollen: that field's own way home is tried, and nothing of it is left behind by a reset
class Away(p.Pine):
    def __init__(s,lose):super().__init__(0,lambda:None,lambda t:None);s.lose=lose;s.level=.5;s.did=[]
    face_hive=overhead=tap=wait=release=goto=lambda s,*a,**k:None
    def follow(s,r):s.did.append('walk')
    def find_field(s,walk=True):return True
    def gather(s,limit=None):
        assert s.name=='Strawberry Field' and s.state.key=='verify'
        if s.lose:raise p.Lost('Field out of sight')
        return 'Backpack ready'
    def empty(s):return s.level==0
    def gauge(s,im=None):return s.level
    def carry(s,k,tries=3):s.did.append('carry '+k)
    def prompt(s,n,strip=None):return False
j=Away(True)
try:j.errand('strawberry',None);raise SystemExit('must report it')
except p.Lost:pass
assert j.astray=='strawberry' and j.cap==1 and j.name=='Pine Tree Forest';j.come_home();assert j.did[-1]=='carry strawberry' and j.astray is None and not j.bags
j=Away(True);j.level=0.
try:j.errand('strawberry',None)
except p.Lost:pass
assert j.astray is None,'an empty bag needs no way home'
j=Away(False);j.percent=.8;j.room=lambda:1_000_000;j.carry=lambda k:setattr(j,'percent',.6);j.errand('strawberry',None,100_000);assert j.percent==.6 and j.cap==1,'a level chosen during the trip stays'
# stop after this bag, asked during the quests: no further trip
j=Farm([]);j.quests=False;j.farm='strawberry';j.chores=lambda:setattr(j,'enough',True);j.run();assert j.n==0
# a screen that cannot be read once is a problem like any other, not the end of the night
j=Farm([]);j.quests=False;j.farm='strawberry';first=[1];home=j.come_home
def bad():
    if first:first.pop();raise OSError('screen')
    home()
j.come_home=bad;j.run();assert j.n==3 and any('could not be read' in f[2] for f in j.faults)
# a lost key press at the cannon is seen, pressed again, and given up with a reason
class Gun(p.Pine):
    def __init__(s,after):super().__init__(0,lambda:None,lambda t:None);s.after=after;s.shots=0;s.t=0.
    def shot(s):time_.now+=.05;return np.full((90,160,3),200 if s.shots>s.after else 0,'uint8')
    def key(s,k,down):s.shots+=k==ord('E') and down
    def prompt(s,n,strip=None):return n=='blue' and s.shots<=s.after
    steer=wait=lambda s,*a:None
time_=type('T',(),dict(now=0.,monotonic=staticmethod(lambda:time_.now),sleep=staticmethod(lambda t:None),time=staticmethod(lambda:0.)));keep=p.time;p.time=time_
g=Gun(0);assert g.fire() is not None and g.shots==1
class Late(Gun):
    def shot(s):time_.now+=.05;return np.full((90,160,3),200 if s.shots>1 and time_.now>s.t else 0,'uint8')
    def key(s,k,down):
        s.shots+=k==ord('E') and down
        if s.shots==2:s.t=time_.now+.1
    def prompt(s,n,strip=None):return n=='blue'
g=Late(0);assert g.fire() is not None and g.shots==2,'pressed again'
g=Gun(99)
try:g.fire();raise SystemExit('a cannon that never fires')
except p.Lost as ex:assert 'does not fire' in str(ex)
p.time=keep
# a hitch while walking: the way of the gap is read from the ground, neither guessed from the time nor forgotten
class Walk(p.Pine):
    """Walks north over a made-up ground at 4 tiles a second; the fourth picture comes late."""
    def __init__(s,gap,stands=False):super().__init__(0,lambda:None,lambda t:None);s.gap,s.stands=gap,stands;s.n=0;s.y=0.;s.pace=4.
    def shot(s):
        s.n+=1;d=s.gap if s.n==4 else .1;time_.now+=d;s.y+=0 if s.stands and s.n==4 else 4*d;return s.y
    steer=lambda s,*a:None
G=cv.GaussianBlur(np.random.default_rng(5).normal(0,1,(900,300)).astype('float32'),(0,0),4)
look_,step_=p.look,p.step;p.look=lambda y:(0,(lambda v:cv.warpAffine(G,np.float32([[1,0,-20],[0,1,-400+y*p.S]]),(256,164))*p._wide*50)(0));p.step=lambda a,b,ux,uz,dt:4*dt;p.time=time_
for gap,stands,far in ((.1,False,3),(1.5,False,6.4),(30.,True,3.4)):
    time_.now=0.;w=Walk(gap,stands);n,_=w.go('W',9 if gap>1 else 3)
    if stands:assert w.n>20,('a 30 s hang is not a walk',w.n)
    elif gap>1:assert abs(w.y-9)<1.3,('overshot',w.y)
    else:assert n==3
p.look,p.step,p.time=look_,step_,keep
# the pad hidden by the crowd: the way that was still left is walked, on both axes
class Pad(p.Pine):
    def __init__(s,at,hidden):super().__init__(0,lambda:None,lambda t:None);s.off=list(at);s.hidden=hidden;s.n=0
    def pad(s,*a,**k):s.n+=1;return None if s.n>s.hidden else tuple(s.off)
    def go(s,d,n,jump=False):k='DA'.find(d)>=0;s.off[0 if k else 1]-=n*(1 if d in 'DW' else -1);return n,False
    wait=lambda s,t:None
for at,hidden in (((1.5,1.45),1),((-5.,-1.),2),((.3,.2),1),((4.,-3.),99)):q=Pad(at,hidden);q.onto_pad();assert max(map(abs,q.off))<.75,(at,q.off)
q=Pad((5.,5.),0)
try:q.onto_pad();raise SystemExit('never seen')
except p.Lost:pass
# an unreadable screen after the flight home does not make it forget where it landed
class Landed(Farm):
    n_=0
    def prompt(s,n,strip=None):return s.n_>2
    def empty(s):return False
    def come_home(s):return p.Pine.come_home(s)
    def glide_home(s):raise SystemExit('back to the field from the hives')
    def overhead(s):s.n_+=1
    def to_pad(s,jump=True,claim=False):
        s.enough=True
    square=lambda s:True
    tap=wait=release=lambda s,*a,**k:None
j=Landed([]);j.landed=True;j.come_home();assert j.enough and j.landed
# a player without a hive: the first free pad on the way home is taken, also with the bag from another field. With a hive seen in this run nothing is ever claimed
class Free(p.Pine):
    def __init__(s,owned):super().__init__(0,lambda:None,lambda t:None);s.owned=owned;s.took=False
    def prompt(s,n,strip=None):return n=='claim' and not s.took or n=='hive' and s.took
    def tap(s,k,*a,**q):s.took=s.took or k=='E'
    wait=lambda s,t:None
assert Free(False).here() and not Free(True).here()
# started in another field that is recognised for certain: straight to its own way home, not off to look for a hive
class Known(Farm):
    def prompt(s,n,strip=None):return False
    def empty(s):return False
    overhead=lambda s:None
    def where(s):s.known=p.fields.Look('sunflower',.98,'high',8.,11.,0,[],[],1.,.8,.3)
    def claim(s):raise SystemExit('walked away from a known field')
    def come_home(s):assert s.astray=='sunflower';s.enough=True
j=Known([]);keep_=set(Q.READY);Q.READY.add('sunflower');j.run();Q.READY.clear();Q.READY.update(keep_)
# the first look around fails once: it tries again before it stops
class Joined(Farm):
    tries=0
    def prompt(s,n,strip=None):return False
    def empty(s):return False
    def overhead(s):
        s.tries+=1
        if s.tries==1:raise p.Lost('Initializing took longer than 10 min')
    where=lambda s:(1,)
    def come_home(s):s.enough=True
j=Joined([]);j.run();assert j.tries==2 and len(j.faults)==1
# a pause: keys up, the clock of the macro stands still, keys down again, and a moved character is noticed
import time as real
class Hold(p.Pine):
    def __init__(s,moved):super().__init__(0,lambda:None,lambda t:None);s.moved=moved;s.sent=[];s.taken=0
    def key(s,k,down):s.sent.append((chr(k),down))
    def scoop(s,on):s.mouse=on
    def photo(s):s.taken+=1;return np.roll(BIG,(0,80) if s.moved and s.taken>1 else (0,0),(0,1))
win=p.u;BIG=cv.resize(cv.cvtColor(cv.imread('testdata/landed.jpg'),cv.COLOR_BGR2RGB),(1280,720));p.time=p._Clock()
import threading
for moved in (False,True):
    j=Hold(moved);j.h=5;p.u=type('U',(),dict(GetForegroundWindow=staticmethod(lambda:5)))();j.state.enter('start');j.state.enter('gather');j.stage='field';j.held={'W'};j.mouse=True;j.state.hold.set();a,b=real.monotonic(),p.time.monotonic();seen=[];threading.Timer(.5,lambda:(seen.append((j.state.key,set(j.held),j.mouse)),j.state.hold.clear())).start();j.rest(lambda:False,lambda:True);p.u=win
    assert seen==[('paused',set(),False)] and j.state.key=='gather' and real.monotonic()-a>.8 and p.time.monotonic()-b<.1,(seen,p.time.monotonic()-b);assert j.turned==moved and j.held==(set() if moved else {'W'}) and not j.mouse,'the mouse is only taken again over the game'
j=Hold(True);j.state.enter('start');j.state.enter('home');j.stage='home';j.state.hold.set();threading.Timer(.1,j.state.hold.clear).start()
try:j.rest(lambda:False,lambda:True);raise SystemExit('moved on the way home and not noticed')
except p.Lost:pass
# resumed while another window is in front: it waits for the game, as part of the pause, and presses nothing meanwhile
j=Hold(False);j.h=5;j.state.enter('start');j.state.enter('gather');j.stage='field';j.held={'W'};back=[];p.u=type('U',(),dict(GetForegroundWindow=staticmethod(lambda:5 if back else 9)))();threading.Timer(.8,lambda:back.append(1)).start();a,b=real.monotonic(),p.time.monotonic();j.rest(lambda:False,lambda:bool(back));p.u=win;assert real.monotonic()-a>1.1 and p.time.monotonic()-b<.1 and j.sent==[('W',False),('W',True)],j.sent
j=Hold(False);p.time.lost=0.;assert j.grounded();j.air=p.time.monotonic()+5;assert not j.grounded(),'never in the air'
# a state that takes far too long ends in a problem with a reason, once
j=p.Pine(0,lambda:None,lambda t:None);j.state.enter('start');j.state.enter('travel');j.state.since-=1000
try:j.check();raise SystemExit('no limit')
except p.Lost as ex:assert 'Traveling to field took longer' in str(ex)
j.check()
# window shapes: the middle 16:9 part of a wide one, nothing changed otherwise
j=p.Pine(0,lambda:None,lambda t:None);assert p.cut(np.zeros((1440,3440,3),'uint8')).shape==(1440,2560,3) and p.cut(np.zeros((1440,2560,3),'uint8')).shape==(1440,2560,3) and p.cut(np.zeros((1200,1920,3),'uint8')).shape==(1200,1920,3)
# every stage ends in a state the machine knows, and no fake run above took a step that is not in its table
assert all(k in p.states.STATES for k in ('respawn','travel','stop','home','convert','gather','verify','locate','full','recover'))
print('all checks passed')
