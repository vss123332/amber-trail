"""Checks for reconnecting and the flight recorder. Needs no game and no recordings. Run: py test_rejoin.py"""
import json,tempfile,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import flight,pinerun as p,quests,rejoin
def box(size,lines,buttons=('Leave','Reconnect')):
    """A game window with Roblox's message as it looks there: 400 by 248 in the middle, grey, the white button at the lower right."""
    a,b=size;im=Image.new('RGB',size,(90,150,130));d=ImageDraw.Draw(im);x,y=a//2-200,b//2-124;f=lambda n,k='segoeui':ImageFont.truetype(f'C:/Windows/Fonts/{k}.ttf',n);d.rectangle((x,y,x+399,y+247),fill=(59,60,62));d.text((a//2,y+26),'Disconnected',(255,255,255),f(20,'seguisb'),'mm')
    for i,t in enumerate(lines):d.text((a//2,y+96+i*22),t,(200,200,200),f(16),'mm')
    if len(buttons)==2:d.rounded_rectangle((x+20,y+192,x+194,y+229),8,outline=(200,200,200));d.text((x+107,y+210),buttons[0],(255,255,255),f(16),'mm');left=x+206
    else:left=x+20
    d.rounded_rectangle((left,y+192,x+380,y+229),8,fill=(255,255,255));d.text(((left+x+380)/2,y+210),buttons[-1],(57,59,61),f(16),'mm');return np.asarray(im),((left,y+192),(x+380,y+229))
LOST=['Lost connection to the game server, please','reconnect','(Error Code: 277)'];OTHER=['Same account launched game from different device.','Reconnect if you prefer to use this device.','(Error Code: 273)']
shots={}
for size in ((1376,774),(2560,1440),(1920,1080)):
    im,(lo,hi)=box(size,LOST);assert p.cut_off(im),size;code,at,words=rejoin.read(im,quests.recognise);assert code=='277' and at and lo[0]<at[0]<hi[0] and lo[1]<at[1]<hi[1],(size,code,at,lo,hi,words);assert rejoin.refuse(code,at,words) is None;shots[size]=im
q=rejoin.read(box((1376,774),OTHER)[0],quests.recognise);assert q[0]=='273' and 'another device' in rejoin.refuse(*q),q          # the player is on another device: never push them off
assert 'another device' in rejoin.refuse('277',(1,1),'Same account launched game from different device');assert rejoin.refuse('267',(1,1),'You were kicked');assert rejoin.refuse(None,(1,1),'');assert rejoin.refuse('277',None,'')
# the run: a game that is cut off, comes back after some clicks, and gives another hive
class Clock:
    def __init__(s):s.t=100.
    def monotonic(s):return s.t
    def sleep(s,t):s.t+=t
    def time(s):return 1e9+s.t
    def strftime(s,*a):return time.strftime(*a)
real=p.time,p.display,p.quests.recognise;plain=np.zeros((774,1376,3),'uint8');plain[::7]=90
class Cut(p.Pine):
    def __init__(s,lines=LOST,clicks=1,load=20):
        s.told=[];super().__init__(0,lambda:None,s.told.append);s.rejoins=True;s.need=clicks;s.load=load;s.on=False;s.pressed=[];s.ready=0;s.trip_no=0;s.im=box((1376,774),lines)[0];s.settle(3);s.owned=True
    def area(s):return 0,0,1376,774
    def release(s):pass
    def grab(s,*a):return s.im if s.on else plain
    def click(s,x,y,*a):
        s.pressed.append((x,y))
        if len(s.pressed)>=s.need:s.on=False;s.ready=p.time.monotonic()+s.load
    def gauge(s,im=None):return None if s.on or p.time.monotonic()<s.ready else .4
    def trips(s,once,limit):
        s.trip_no+=1;s.state.enter('start');s.state.enter('travel')
        if s.trip_no==1:s.on=True;s.shot()
        return 'done'
def play(j):
    p.time=Clock();p.display=j;p.quests.recognise=lambda q,f=real[2]:cache.setdefault(q[0].tobytes(),None) or cache.update({q[0].tobytes():f(q)}) or cache[q[0].tobytes()]
    try:return j.run()
    except p.app().Finished as ex:return str(ex)
    finally:p.time,p.display,p.quests.recognise=real
cache={}
j=Cut();assert play(j)=='done' and len(j.pressed)==1 and j.trip_no==2 and j.slot is None and not j.owned and j.lost==1 and j.told[-1]=='Back in the game' and not j.state.odd,(j.told,j.state.odd)
j=Cut(clicks=3);assert play(j)=='done' and len(j.pressed)==3,j.told
j=Cut(clicks=99);r=play(j);assert 'did not come back' in r and len(j.pressed)==6,r
j=Cut(OTHER);r=play(j);assert 'another device' in r and not j.pressed,r
j=Cut();j.rejoins=False;r=play(j);assert 'Press Reconnect in Roblox' in r and not j.pressed,r
class Often(Cut):
    def trips(s,once,limit):s.trip_no=0;s.need=len(s.pressed)+1;return super().trips(once,limit)
j=Often();r=play(j);assert '6 times within an hour' in r and len(j.pressed)==5,(r,len(j.pressed))
# moved to another server: only the game's blue page shows, no box. Nothing is pressed, also when reconnecting is switched off, and the old hive is forgotten
page=np.zeros((774,1376,3),'uint8');page[:]=(34,87,167);page[340:430,510:870]=(51,132,255);assert p.loading(page) and not p.cut_off(page) and not p.loading(plain) and not any(p.loading(q) for q in shots.values())
for on in (True,False):
    j=Cut();j.im=page;j.rejoins=on;n=[0]
    def grab(*a,j=j,n=n):
        n[0]+=j.on
        if n[0]>6:j.on=False
        return page if j.on else plain
    j.grab=grab;j.slot=3;r=play(j);assert r=='done' and not j.pressed and j.trip_no==2 and not j.owned and j.slot is None and j.told[-1]=='Back in the game',(r,j.told)
# a move nobody saw: after a reset without the own hive, and before a full bag is thrown away, a free hive is taken
class Moved(Cut):
    def __init__(s,free):super().__init__();s.free=free;s.did=[];s.log=s.did.append
    def prompt(s,name,strip=None):return False
    def tap(s,*a,**k):s.did.append(a[0])
    def claim(s):s.did.append('claim');return s.free
    def empty(s):return False
    def glide_home(s):raise p.Lost('Own hive not found on the way home')
    def pad(s,*a):return None
    def find_field(s):return False
    def where(s,*a):return None
def ask(j,what):
    p.time=Clock();p.display=j
    try:return what()
    except p.Lost as ex:return str(ex)
    finally:p.time,p.display=real[:2]
j=Moved(True);assert ask(j,j.respawn) is None and j.did.count('R')==2 and j.did.count('claim')==1,j.did
j=Moved(False);assert 'not found after respawn' in ask(j,j.respawn) and j.did.count('R')==3,j.did
j=Moved(True);ask(j,j.come_home);assert 'R' not in j.did and 'claim' in j.did and not j.bags,(j.did,j.told)
j=Moved(False);ask(j,j.come_home);assert 'R' in j.did and j.bags==1,(j.did,j.told)
# the flight recorder: the last minute, once per problem, and how long the way back to work took
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp)/'problems';now=[0.];q=flight.Recorder(home,lambda:now[0]);j=Cut();j.flight=q;j.name='Rose Field';j.state.enter('start');j.state.enter('travel','on the way')
    for i in range(200):now[0]=i*.5;q.see(j,plain)
    assert len(q.rows)==30
    d=q.keep(j,'Own hive not found on the way home','The bag was lost');assert d and len(list(d.glob('*.jpg')))==30 and q.keep(j,'Own hive not found on the way home') is None
    r=json.loads((d/'report.json').read_text());assert r['going']=='Rose Field' and r['state']=='travel' and r['recovered'] is None and 'hive prompt' in r['means'] and len(r['steps'])==30 and sum(f.stat().st_size for f in d.iterdir())<3e6
    now[0]+=42;j.state.enter('gather');q.see(j,plain);assert flight.load(home)[0][1]['recovered'] in (42,43)
    (home/'my own folder').mkdir();(home/'2020-01-01 00.00.00').mkdir()          # not made by the recorder: stays
    for i in range(flight.KEEP+4):
        e=home/f'2021-01-01 00.00.{i:02}';e.mkdir();(e/'report.json').write_text('{"problem":"x"}')
    now[0]+=99;time.sleep(1.1);q.keep(j,'Ramp not found');assert len(flight.folders(home))==flight.KEEP and (home/'my own folder').is_dir() and (home/'2020-01-01 00.00.00').is_dir() and flight.load(home)[0][1]['problem']=='Ramp not found'
    (home/'2021-01-01 00.00.33'/'report.json').write_text('{broken');assert len(flight.load(home))==flight.KEEP-1
assert flight.Recorder(None).keep(Cut(),'x') is None and flight.load(Path('Z:/nothing'))==[]
# a real box, filmed at half its size: Roblox's sentence holds the word Reconnect too, and the button is the one below it
import cv2 as _cv,quests as _q
real=np.full((1440,2560,3),90,'uint8');b=_cv.resize(_cv.cvtColor(_cv.imread('testdata/disconnected.png'),_cv.COLOR_BGR2RGB),(408,256),interpolation=_cv.INTER_CUBIC);real[592:848,1076:1484]=b
code,at,words=rejoin.read(real,_q.recognise);assert abs(at[0]-1372)<50 and abs(at[1]-806)<15,at;assert rejoin.refuse(code,at,words)=='your account joined from another device',(code,words)
print('reconnect and flight recorder: all good')
