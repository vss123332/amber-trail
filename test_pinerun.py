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
# prompts must not be mistaken for each other
def pane(f):return np.asarray(a.Image.open(f).convert('RGB'))[40:190,:440]
assert a.fullprompt(pane('ramp3.png'),p.cannon_text) and not a.maskprompt(pane('ramp3.png')) and not a.empty_prompt(pane('ramp3.png'))
# hive heading from above, day and night
for i,turns in enumerate([3,2,1,0,-1,-2,-3,4]):
    f=L(f'hivetop{i}.jpg');assert p.hive_side(f)==turns and p.hive_side((f*.5).astype('uint8'))==turns,i
# homecoming: a reset deletes the pollen, so it is only allowed with an empty bag or after the walk failed
class Stop(Exception):pass
def job(level,hive=False,walk=None):
    log=[];j=p.Pine(0,lambda:None,lambda t:None);j.gauge=lambda:level[0];j.prompt=lambda n:hive;j.goto=lambda *a:None;j.release=lambda:None;j.wait=lambda t:None;j.pad=lambda:None;j.to_blue=lambda:log.append('cannon');j.to_pad=lambda jump=True:log.append('hives')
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
j,log=job([0]);looks=iter([0.,.7]);j.gauge=lambda:next(looks);assert not j.empty()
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
    def prompt(s,n):r=s.at() is not None and (s.at()==s.own if n=='hive' else n=='claim' and s.at() in s.free);return r
    def tap(s,k,*q,**z):
        if k=='E' and s.at() in s.free:s.own=s.at();s.free.clear()
    wait=lambda s,t:None
for own in range(6):
    r=Row(own);r.to_pad(jump=False);first=r.steps;assert r.at()==own and r.home is not None
    for _ in range(3):r.x=-28+(_-1)*1.5;r.steps=0;r.to_pad(jump=False);assert r.at()==own and r.steps<first,(own,r.steps,first)          # the landing spot varies a little
    r.haste=1.9;r.x=-28.;r.steps=0;r.to_pad(jump=False);assert r.at()==own and r.steps<first,'haste changes the steps, not the place'
    r.own=(own+3)%6;r.x=-28.;r.to_pad(jump=False);assert r.at()==r.own,'moved to another hive'
# known from the way out: no search on the first trip either
for own in range(6):
    r=Row(own);r.x=-5.-9*own;r.landed=False;r.up_ramp=lambda:None;r.to_cannon();assert r.home is not None;r.landed=True;r.x=-28.;r.steps=0;log=[];r.log=log.append;r.to_pad(jump=False);assert r.at()==own and not any('one by one' in q for q in log),(own,log)
r=Row(None,free=(1,4));r.landed=False;r.to_pad(jump=False,claim=True);assert r.at()==r.own==1,'the free hive nearest to the cannon'
r=Row(None);r.landed=False
try:r.to_pad(jump=False,claim=True);raise SystemExit('nothing was free')
except p.Lost:pass
pane=np.asarray(a.Image.open('testdata/claim_hud.png').convert('RGB'))[40:190,:440];assert a.fullprompt(pane,p.claim_text) and not a.maskprompt(pane) and not a.empty_prompt(pane) and not a.fullprompt(np.asarray(a.Image.open('hud.png').convert('RGB'))[40:190,:440],p.claim_text)
# event stops: every route is complete data, only due ones are visited, and only with an empty bag
import beesmas as B,tempfile
from pathlib import Path
for k,(name,secs,rest,loot) in B.STOPS.items():
    way=B.way(k);assert way[0]==['ramp'] and secs>=1800
    for q in way+loot:assert q[0] in ('ramp','cannon','go','turn','wait','tap','jump','down','up') and (q[0]!='go' or 0<q[2]<120 and set(q[1])<=set('WASD')),(k,q)
f=Path(tempfile.mkdtemp())/'events.json';d=B.Diary(f);assert d.due(list(B.STOPS))==list(B.STOPS) and d.due(['feast'])==['feast']
d.done('wreath');d.done('feast',1800);assert 'wreath' not in B.Diary(f).due(list(B.STOPS)) and 'feast' not in d.due(['feast']);d.at['feast']-=1801;assert d.due(['feast'])==['feast']
f.write_text('{"wreath":9e99,"x":1,"feast":"no"}');assert B.Diary(f).at=={}
class Tourist(p.Pine):
    def __init__(s,ready,bag=0.):super().__init__(0,lambda:None,s.note);s.ready=ready;s.bag=bag;s.told=[];s.walked=[];s.keys=[];s.resets=0;s.events=tuple(B.STOPS);s.diary=B.Diary(Path(tempfile.mkdtemp())/'e.json')
    def note(s,t):s.told.append(t)
    def go(s,d,n,jump=False):assert d,'a step needs a direction';s.walked.append((d,n));return n,False
    def empty(s):return s.bag==0
    def prompt(s,n):return s.ready
    def tap(s,k,*q,**z):s.keys.append(k)
    def respawn(s):s.resets+=1
    steer=wait=lambda s,*q:None
    face_hive=up_ramp=lambda s:None
t=Tourist(True);t.visits();assert t.got==len(B.STOPS)==t.resets and t.keys.count('E')>=len(B.STOPS) and not t.diary.due(t.events),t.told
t=Tourist(False);t.visits();assert t.got==0 and t.resets==len(B.STOPS) and all('30 minutes' in q for q in t.told[1::2]) and not t.diary.due(t.events)
t=Tourist(True,.5);t.visits();assert t.got==t.resets==0 and not t.walked,'never with pollen in the bag'
for f,want in (('refused1.png',True),('refused2.png',True),('claim_hud.png',False),('not_refused.png',False)):q=np.asarray(a.Image.open('testdata/'+f).convert('RGB'))[40:190,:440];assert p.refused(q)==want and not (want and p.e_key(q)),f
t=Tourist(False);t.prompt=lambda n:n=='no';t.visits();assert t.got==0 and not t.diary.due(t.events) and 'not available' in t.told[1]
assert set(B.READY)|set(B.ITEMS)<=set(B.STOPS)
assert p.e_key(pane) and not p.e_key(np.asarray(a.Image.open('testdata/no_prompt.png').convert('RGB'))[40:190,:440]) and not p.e_key(np.full((150,440,3),238,'uint8'))
# hive direction when the yellow mass sits between two turns, and the zoom check
for n in (1,2,3):assert p.hive_side(L(f'hiveside{n}.jpg'))==n,n
full=L('hiveside2.jpg');near=cv.resize(full[540//2-212:540//2+212,480-377:480+377],(960,540));assert abs(p.shrunk(p.rings(near),p.rings(full))-1.27)<.05 and abs(p.shrunk(p.rings(full),p.rings(full))-1)<.01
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
print('all checks passed')
