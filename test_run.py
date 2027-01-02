"""The window and the macro together, with a stand-in for the game: start, pause, resume, settings during a run, stop, a crash, the saved session. Run it with hidden.py."""
import AmberTrail as a,ui,tkinter as tk,tempfile,json,time,sys
from pathlib import Path
import numpy as np,cv2 as cv
home=Path(tempfile.mkdtemp());a.home=home;(home/'run.json').write_text(json.dumps(dict(volume=0,mode='Balanced',theme='Honey',percent=90,dock=False)))
import pinerun as p,hourly
real=a.u;GAME=4242;front=[GAME];alive=[1]
class User:
    """Windows, except for what concerns the game window and the keys."""
    def __getattr__(s,k):return getattr(real,k)
    GetForegroundWindow=staticmethod(lambda:front[0]);SetForegroundWindow=staticmethod(lambda h:front.__setitem__(0,h) or 1);IsIconic=staticmethod(lambda h:0);IsWindow=staticmethod(lambda h:bool(alive));GetAsyncKeyState=staticmethod(lambda k:0);keybd_event=mouse_event=staticmethod(lambda *q:None)
a.u=p.u=User();a.available_players=lambda:[GAME];a.player=lambda:GAME if front[0]==GAME else None
BIG=cv.resize(cv.cvtColor(cv.imread('testdata/landed.jpg'),cv.COLOR_BGR2RGB),(1280,720));count=[2_000_000];hourly.read=lambda h:count.__setitem__(0,count[0]+5000) or count[0]
class Fake(p.Pine):
    crash=False
    def area(s):return 0,0,1280,720
    def photo(s):return BIG
    def run(s,once=False,limit=None):
        s.state.enter('start');s.enter('cannon','travel');s.wait(.1);s.state.enter('verify');s.enter('field','gather','the field is confirmed: test');s.held={'W'}
        while True:
            s.check();s.level=min(1,s.level+.01);s.raw=BIG;s.tokens+=1;time.sleep(.02)
            if s.crash:raise ZeroDivisionError('on purpose')
p.Pine=Fake
r=tk.Tk();w=ui.Window(r,a);w.others=lambda:[];w.client=lambda h:(0,0,1280,720);w.dock.adapt=lambda h,size='auto':(0,0,1280,720);w.cfg['overlay']=w.cfg['markers']=False
def turn(until,most=6):
    end=time.monotonic()+most
    while not until():
        r.update();time.sleep(.01);assert time.monotonic()<end,('timed out',w.message,w.job and w.job.state.key,w.log.text()[-600:])
w.start();turn(lambda:w.running() and w.job.state.key=='gather');j=w.job;assert j.percent==.9 and j.care is ui.vision.MODES['Balanced']
w.pause();turn(lambda:j.state.key=='paused');n=j.tokens;assert not j.held;front[0]=777;time.sleep(.3);r.update();assert j.tokens==n and w.running(),'another window in front does not end a paused run'
stubborn=[1];User.SetForegroundWindow=staticmethod(lambda h:0 if stubborn else front.__setitem__(0,h) or 1);User.ShowWindow=staticmethod(lambda *q:1)
w.pause();time.sleep(.8);turn(lambda:'Click the game' in w.message);assert w.running() and j.state.key=='paused','it waits for the click instead of ending the run'
stubborn.clear();front[0]=GAME;turn(lambda:j.state.key=='gather' and j.held=={'W'});assert w.worked()<time.monotonic()-w.started-1,'a pause is not work';turn(lambda:j.tokens>n)
w.step('percent',-5,5,100);assert j.percent==.85 and w.rep.percent==85;w.flip('beesmas');assert j.events;w.flip('beesmas');assert not j.events;w.set_mode('High');assert j.care['beat']==0;w.farm('rose');assert j.farm=='rose'
w.start();r.update();assert w.job is j,'never two runs'
turn(lambda:w.rep.stats.honey is not None and w.rep.stats.earned>0,12);w.started-=100;w.halt();turn(lambda:not w.running());turn(lambda:w.session is None);assert j.state.key=='idle' and w.key_of()=='idle' and w.message.startswith('Stopped')
s=json.loads((home/'sessions.json').read_text());assert len(s)==1 and s[0]['honey']>0 and s[0]['tokens']==j.tokens and s[0]['seconds']>=100,s
# another program in front: every key is let go and nothing is sent until the game is in front again. The other window is not pushed aside
w.start();turn(lambda:w.running() and w.job.state.key=='gather');sent=[];User.keybd_event=staticmethod(lambda *q:sent.append((front[0],q)));front[0]=777;turn(lambda:w.job.state.key=='paused');assert not w.job.held;n=w.job.tokens;sent.clear();time.sleep(.5);r.update();assert w.running() and w.job.tokens==n and not sent and front[0]==777 and 'another window' in w.message,(sent,w.message)
j=w.job;p.Pine.key(j,87,True);assert not sent,'no key for another window';front[0]=GAME;turn(lambda:j.state.key=='gather' and j.tokens>n);turn(lambda:'another window' not in w.message);assert all(f==GAME for f,_ in sent) and j.held=={'W'}
User.keybd_event=staticmethod(lambda *q:None);alive.clear();front[0]=777;turn(lambda:not w.running());alive.append(1);front[0]=GAME          # the game was closed
# a bug in the macro: error state, red line in the console, the details in the file, and the window lives on
Fake.crash=True;w.start();turn(lambda:w.job.state.key=='error');turn(lambda:not w.running());turn(lambda:'ZeroDivisionError' in w.message);assert w.key_of()=='error' and len(w.log.faults)==1 and 'Traceback' in (home/'log.txt').read_text(encoding='utf8');Fake.crash=False
w.start();turn(lambda:w.running() and w.job.state.key=='gather');assert w.key_of()=='gather'
# a pause that is ended by Stop
w.pause();turn(lambda:w.job.state.key=='paused');w.halt();turn(lambda:not w.running())
# settings that were damaged cost only themselves, and an unreadable file is kept
(home/'run.json').write_text(json.dumps(dict(mode='Low',percent='many',theme='Pine',slots=[{'when':'field'}],speed=30,field='rose')));q=ui.Window.__new__(ui.Window);q.a=a;q.file=home/'run.json';q.cfg=dict(w.cfg,percent=95,field='pinetree',slots=[dict(when='off',every=60) for _ in range(7)]);q.load();assert q.damaged and q.cfg['percent']==95 and q.cfg['theme']=='Pine' and q.cfg['speed']==30 and q.cfg['field']=='rose' and q.cfg['mode']=='Low'
(home/'run.json').write_text('{"hook":"123');q.damaged=False;q.load();assert q.damaged and (home/'run.bad.json').read_text()=='{"hook":"123'
# closing during a run keeps the session, with the reason
w.start();turn(lambda:w.running() and w.job.state.key=='gather');turn(lambda:w.rep.stats.rows);w.started-=40;rows=len(w.past.rows);w.close();s=json.loads((home/'sessions.json').read_text());assert len(s)==rows+1 and s[-1]['end'],s[-1]['end']
print('window and macro work together')
