"""The booster trip: recognition on real pictures (testdata/way_*.jpg, not public) and the state machine in a small copy of the real place: walls, door frame, the ledge, the shop beside the booster."""
import collections,math,random,sys,tempfile,json
from pathlib import Path
import cv2 as cv,numpy as np
import pinerun as p,booster as B,landmarks as L
# ---- pictures: which pad, which way the camera looks, and nothing where there is none
def im(f):return cv.resize(cv.cvtColor(cv.imread(str(f)),cv.COLOR_BGR2RGB),(640,360),interpolation=cv.INTER_AREA)
pics=sorted(Path('testdata').glob('way_*.jpg'));assert len(pics)>=14
for f in pics:
    want=f.stem.split('_')[2];got=L.find(im(f));assert (f'{got[1]}at{got[0]}' if got else 'none')==want,(f.name,got)
    dark=L.find((im(f)*.55).astype('uint8'));assert dark is None or got and dark[0]==got[0] and dark[1] in L.pads(im(f),got[0]),('at night',f.name,dark)
# ---- what the prompts mean, with the misreadings seen in the recordings
for text,red,want in (('open shop',0,('shop',None)),('shop',0,('shop',None)),('leave shop',0,('leave',None)),('use the red field booster',0,('booster',None)),('use the red held booster',0,('booster',None)),('se he e le booster',0,('booster',None)),
    ('use the red field booster 45 00)',1,('cooling',2700)),('use the red field booster (44:57)',1,('cooling',2697)),('use the red field booster',1,('cooling',None)),('admire the honey wreath',0,('other',None)),('admire the honey wreath (12:34)',1,('closed',754)),('send trade request to somebody',0,('other',None)),('',0,('none',None))):
    assert B.meaning(text,bool(red))==want,(text,B.meaning(text,bool(red)))
# ---- the place, in tiles east and north of pad 4
def free(x,y,was=None,jump=False):
    if 4.6<=x<12.4 and -6<y<10.7:return True          # the HQ
    if y>30:return -42<x<14 and y<40
    shelf=-5<x<2.9 and 5.4<y<17.3          # with pad 8 on it, above a ledge: down, not up
    if shelf:return was is None or -5<was[0]<2.9 and 5.4<was[1]<17.3
    if y>17.3:return -14<x<2.9          # the pit before it
    if x<-7:return x>-14 and (y>3 or x>-30) and y>-25          # beside the ledge, past pad 3, to the Sunflower Field
    if was and was[0]<=-7 and not jump:return False          # the edge of the red platform
    if y>5.4:return x<-5
    if -7<x<3 and y>-8:return True
    if 3<=x<4.6:return abs(y)<1.9          # the door frame
    return -2.9<x<0 and -30<y<=-8          # out of the Rose Field
SHOP,BOOST=((9.,-.5),4.6),((10.5,8.3),2.5)
class World(p.Pine):
    """The character in that place. It walks with errors, gets knocked about, and turns of the camera get lost."""
    def __init__(s,seed,at=(-40.,36.),ready=True,knock=.0,lose=0.,flat=True,cool=0,short=True):
        s.log_=[];super().__init__(0,lambda:None,s.log_.append,log=s.log_.append);s.r=random.Random(seed);s.x,s.y=at;s.head=0;s.t=0.;s.state.clock=lambda:s.t;s.ready=ready;s.cool=cool;s.knock,s.lose=knock,lose;s.pressed=[];s.resets=0;s.short=short;s.shop=False;s.raw=np.zeros((360,640,3),'uint8');s.fields_=None;s.longs=0
    def shot(s):s.t+=.05;return s.raw
    def wait(s,t):s.t+=t
    def release(s):pass
    def empty(s):return True
    def tap(s,k,n=1,**q):
        s.t+=.15*n
        if k in('left','right'):
            for _ in range(n):
                if s.r.random()>=s.lose:s.head=(s.head+(1 if k=='right' else -1))%8
        if k=='E':
            k=s.offers();s.pressed.append(k)
            if s.shop:s.shop=False
            elif k=='shop':s.shop=True
            elif k=='booster' and s.ready:s.cool=2700
    def offers(s):
        if s.shop:return 'leave'
        if math.dist((s.x,s.y),BOOST[0])<BOOST[1] and s.x>4.6:return 'cooling' if s.cool else 'booster'
        return 'shop' if math.dist((s.x,s.y),SHOP[0])<SHOP[1] and s.x>4 else 'none'
    def prompt(s,kind,strip=None):return kind=='hive' and math.dist((s.x,s.y),(-40.,36.))<3 or kind=='cannon' and math.dist((s.x,s.y),(-6.9,33.6))<2
    def face_hive(s):s.head=0;s.t+=5
    def to_ramp(s):s.x,s.y=-18.,36.;s.t+=8
    def to_cannon(s):raise p.Lost('Cannon prompt not found')          # the long way is not in this copy
    def up_ramp(s):
        if not s.short:raise p.Lost('Cannon prompt not found')
        s.x,s.y=-6.9+s.r.uniform(-1.4,1.4),33.6+s.r.uniform(-1.4,1.4);s.t+=4
    def respawn(s):s.x,s.y=-40.,36.;s.resets+=1;s.t+=12;s.head=s.r.choice((0,0,2));s.shop=False
    def go(s,d,n,jump=False,until=None):
        a=s.head*math.pi/4;k=1/math.sqrt(len(d));e,m=k*(('D' in d)-('A' in d)),k*(('W' in d)-('S' in d));ux,uy=e*math.cos(a)+m*math.sin(a),-e*math.sin(a)+m*math.cos(a);done=0;stuck=0;s.shot()
        while done<n:
            s.t+=.05;step=.31;nx,ny=s.x+ux*step,s.y+uy*step
            if s.r.random()<s.knock:nx,ny=nx+s.r.uniform(-3,3),ny+s.r.uniform(-3,3)
            if free(nx,ny,(s.x,s.y),jump):s.x,s.y=nx,ny;stuck=0
            elif free(nx,s.y,(s.x,s.y),jump) and abs(ux)>.3 and abs(uy)>.3:s.x=nx
            else:
                stuck+=.05
                if stuck>=.6:return done,True
                if not(3<=s.x<5.5):continue          # in the door the picture jumps, and standing still passes for walking
            done+=step*s.r.uniform(.92,1.08)
            if until and until(s.shot()):return done,False
        return done,False
    def look_around(s,**k):return type('K',(),dict(level='none',field=None,right=None))()
def world_pads(w,heading):
    out={}
    if w.shop:return out
    for k in ('4','3','8','25'):
        x,y=B.STEPS['pad'+k][3];e,n=x-w.x,y-w.y;a=-w.head*math.pi/4;e,n=e*math.cos(a)+n*math.sin(a),-e*math.sin(a)+n*math.cos(a)
        if abs(e)<11 and -5.5<n<7 and not(w.x>3.5) and (w.head-heading)%8==0 and w.r.random()>.08:out[k]=(e+w.r.uniform(-.2,.2),n+w.r.uniform(-.2,.2),1.,.97)
    return out
now=[None]
L.pads=lambda im,h:world_pads(now[0],h);L.find=lambda im:next(((h,k) for h in range(8) for k in world_pads(now[0],h)),None)
B.Booster.prompt=lambda s:(lambda k:(k,now[0].cool-3 if k=='cooling' else None))(now[0].offers());B.Booster.inside=lambda s,im:now[0].x>4.6 and now[0].r.random()>.1
def trip(seed,home=None,**k):
    w=now[0]=World(seed,**k);q=B.Booster(w,home);w.trip=q;kind,left=q.run();return w,q,kind,left
def many(name,n,least,**k):
    ok=0;resets=0;took=[];why=collections.Counter()
    for i in range(n):
        w,q,kind,left=trip(i,**({a:(v(random.Random(i)) if callable(v) else v) for a,v in k.items()}));ok+=kind=='used';resets+=w.resets;took.append(w.t);assert 'shop' not in w.pressed,'E was pressed at the shop';assert w.pressed.count('booster')<=1,'pressed twice'
        if kind!='used':why[left]+=1
    print(f'{name:34} {ok}/{n} used, {resets} extra starts, {np.median(took):.0f} s in the middle',dict(why) or '');assert ok>=least*n,name
N=int(sys.argv[1]) if len(sys.argv)>1 else 40
many('from the hive',N,1.)
many('with keys of the camera getting lost',N,.95,lose=.12)
many('knocked about by creatures',N,.9,knock=.004)
for name,at in (('from the red platform',(-4.,2.)),('from its far corner',(-6.,-7.)),('from beside the door',(2.5,4.8)),('from inside, at the shop',(8.,-3.)),('from inside, far corner',(11.5,-5.)),('from pad 8',(-6.,13.)),('from before the ledge',(-5.,20.)),('from the Sunflower Field',(-11.,-3.)),('from pad 25',(-5.,35.)),('from the corridor to the Rose Field',(-1.5,-12.)) ):many(name,N//3,.95,at=at)
many('anywhere on the platform and inside',N,.95,at=lambda r:next(q for q in iter(lambda:(r.uniform(-7,12),r.uniform(-7,10)),None) if free(*q)))
# the booster cools down: nothing is pressed, and the time is the game's
w,q,kind,left=trip(1,cool=754);assert (kind,left)==('cooling',751) and not w.pressed and not w.resets
# E without an effect is not a use
w,q,kind,left=trip(2,ready=False);assert kind=='failed' and w.pressed and 'no countdown' in left,(kind,left)
# no way to the cannon: three starts, then it gives up, with a record to look at
home=Path(tempfile.mkdtemp());w,q,kind,left=trip(3,home=home,short=False);assert kind=='failed' and w.resets==2 and not w.pressed;d=next(home.iterdir());r=json.loads((d/'trace.json').read_text());assert r['reason'] and len(r['rows'])>5 and list(d.glob('*.jpg'))
i=q.info();assert i['state']=='failed' and i['back']>=3 and len(i['route'])==6 and i['recoveries']
print('booster trips work')
