"""The game inside the dashboard, with a real window of another process in the place of Roblox. Run it with hidden.py: nothing of it shows, and no key leaves it."""
import AmberTrail as a,ui,dock,tkinter as tk,tempfile,json,time,sys,subprocess,ctypes as c
from ctypes import wintypes as w_
from pathlib import Path
import numpy as np
from PIL import ImageGrab
OUT=sys.argv[1] if len(sys.argv)>1 else None
real=a.u;home=Path(tempfile.mkdtemp());a.home=home;(home/'run.json').write_text(json.dumps(dict(volume=0,theme='Honey',percent=90,hive=2)))
import pinerun as p,hourly,cv2 as cv
# ---- the stand-in: 1200 x 700 at 40, 50, and then "full screen" without a title bar, as Roblox does it
game=subprocess.Popen([sys.executable,'-c','''import tkinter as t,ctypes as c
c.windll.user32.SetProcessDPIAware();r=t.Tk();r.title("stand-in");r.geometry("1200x700+40+50");from PIL import Image,ImageTk
k=t.Canvas(r,bg="#123456",highlightthickness=0);k.pack(fill="both",expand=1);im=Image.open("testdata/way_02_4at2.jpg");hold=[None]
def fill(e):hold[0]=ImageTk.PhotoImage(im.resize((max(2,e.width),max(2,e.height))));k.delete("all");k.create_image(0,0,image=hold[0],anchor="nw")
k.bind("<Configure>",fill);r.after(90000,r.destroy);r.mainloop()'''])
G=[0]
@c.WINFUNCTYPE(w_.BOOL,w_.HWND,w_.LPARAM)
def find(h,_):
    b=c.create_unicode_buffer(60);real.GetWindowTextW(h,b,60)
    if b.value=='stand-in':G[0]=h
    return True
end=time.time()+20
while not G[0] and time.time()<end:real.EnumDesktopWindows(None,find,0);time.sleep(.2)
assert G[0];GAME=G[0];time.sleep(1);style=real.GetWindowLongW(GAME,-16);was=dock.Dock(real).client(GAME);front=[GAME];keys=[]
def full(on):
    real.SetWindowLongW(GAME,-16,style&~dock.CAPTION&~0x40000 if on else style);real.SetWindowPos(GAME,None,0 if on else 32,0 if on else 19,real.GetSystemMetrics(0) if on else 1216,real.GetSystemMetrics(1) if on else 739,0x34)
class User:
    def __getattr__(s,k):return getattr(real,k)
    GetForegroundWindow=staticmethod(lambda:front[0]);SetForegroundWindow=staticmethod(lambda h:front.__setitem__(0,h) or 1);GetAsyncKeyState=staticmethod(lambda k:0);mouse_event=staticmethod(lambda *q:None)
    @staticmethod
    def keybd_event(k,_s,up,_x):
        keys.append((front[0],k,up))
        if k==0x7A and up==0:full(not d0.fullscreen(GAME))          # F11
d0=dock.Dock(real);a.u=p.u=User();a.available_players=lambda:[GAME];a.player=lambda:GAME if front[0]==GAME else None;count=[2_000_000];hourly.read=lambda h:count.__setitem__(0,count[0]+5000) or count[0]
class Fake(p.Pine):
    sizes=[]
    def photo(s):return np.zeros((720,1280,3),'uint8')+np.arange(1280,dtype='uint8')[None,:,None]
    def run(s,once=False,limit=None):
        s.state.enter('start');s.enter('cannon','travel');s.state.enter('verify');s.enter('field','gather','the field is confirmed: test');s.held={'W'}
        while True:s.check();s.sizes.append(s.area());s.level=min(1,s.level+.01);s.tokens+=1;time.sleep(.03)
p.Pine=Fake
full(True);r=tk.Tk();w=ui.Window(r,a);w.others=lambda:[];SW,SH=w.screen();print('screen',SW,SH)
def turn(until,most=12,why=''):
    end=time.monotonic()+most
    while not until():r.update();time.sleep(.01);assert time.monotonic()<end,('timed out',why,w.message,w.job and w.job.state.key,w.log.text()[-500:])
def rect(h):q=w_.RECT();real.GetWindowRect(h,c.byref(q));return q.left,q.top,q.right-q.left,q.bottom-q.top
def through(x,y):q=w_.POINT(x,y);f=real.WindowFromPoint;f.argtypes,f.restype=[w_.POINT],w_.HWND;return real.GetAncestor(f(q),2)
n=[0]
def shot(name):
    if OUT:
        for _ in range(8):r.update();time.sleep(.03)
        ImageGrab.grab(window=w.frame()).convert('RGB').save(f'{OUT}/dock_{name}.png')
def press(name):
    for v,areas in ((w.v,w.areas),(w.deck.v,w.deck.areas),(w.foot.v,w.foot.areas),(w.low.v,w.low.areas)):
        q=next((q for q in areas if q[0]==name),None)
        if q:v.event_generate('<Button-1>',x=int(q[1]+q[3]//2),y=int(q[2]+q[4]//2));r.update();return
    raise AssertionError(name)
try:
    r.update()
    if SW<dock.NAV+2*dock.GAP+dock.LEAST:assert not w.docked;print('the screen here is too small to go on');raise SystemExit
    assert w.docked and rect(w.frame())[2:]==(SW,SH);shot('idle')
    w.start();turn(lambda:w.running() and w.job.state.key=='gather',20,'start');turn(lambda:w.holed,8,'placed');box=w.spread[0];got=d0.client(GAME);j=w.job
    assert got==box==w.holed,(got,box);assert not d0.fullscreen(GAME) and [k for _,k,u in keys if u==0]==[0x7A] and j.sizes[-1]==box and box[2]>=1000 and abs(box[2]/box[3]-16/9)<.01
    assert r.state()!='iconic' and real.IsWindowVisible(w.frame()),'never minimised'
    for h in (GAME,w.frame()):real.SetWindowPos(h,None,0,0,0,0,0x13)
    r.update();print('at the middle of the game:',through(box[0]+box[2]//2,box[1]+box[3]//2),'game',GAME,'dashboard',w.frame());assert through(box[0]+box[2]//2,box[1]+box[3]//2)==GAME,'the game shows through, also with the dashboard on top';assert through(60,200)==w.frame()
    assert real.GetWindowLongW(w.frame(),-20)&0x8000000,'clicks do not take the focus';w.draw();shot('run')
    # another size while it runs: it stands still meanwhile, and then counts with the new one
    k=len(j.sizes);press('dock-');assert w.cfg['view']==.9;turn(lambda:w.move is None and j.state.key=='gather',15,'resized');new=w.spread[0];assert d0.client(GAME)==new==w.holed!=box;turn(lambda:j.sizes[-1]==new);assert set(j.sizes[k:])<={box,new},'never a half-way size';assert not j.state.hold.is_set()
    press('dockbig');turn(lambda:w.move is None and j.state.key=='gather' and w.holed==w.spread[0],15,'large');assert w.holed[2]>new[2] and w.spread[3];assert not w.v.winfo_ismapped();shot('big');w.go('Fields');w.draw();r.update();x,y,_a,_b=w.spread[1];assert w.v.winfo_ismapped() and through(x+300,y+300)==w.frame() and through(w.holed[0]+40,w.holed[1]+200)==GAME;shot('over');w.go('Run');w.draw();r.update();assert through(x+300,y+300)==GAME
    w.pause();turn(lambda:j.state.key=='paused');press('dockbig');turn(lambda:w.move is None,8);r.update();assert j.state.hold.is_set() and d0.client(GAME)==w.holed,'a pause of the user stays a pause';w.pause();turn(lambda:j.state.key=='gather')
    # somebody uses the dashboard: keys are let go, nothing is sent, and a moment later the game is in front again
    mine=w.frame();keys.clear();w.touched=time.monotonic();front[0]=mine;turn(lambda:j.state.key=='paused');assert not j.held;t=j.tokens;time.sleep(.4);r.update();assert j.tokens==t and front[0]==mine;turn(lambda:j.state.key=='gather',8);assert front[0]==GAME and j.tokens>=t and all(f==GAME for f,_k,u in keys if u==0),keys
    # another program: it is left in front for as long as it takes
    front[0]=777;turn(lambda:j.state.key=='paused');time.sleep(2);r.update();assert front[0]==777 and 'another window' in w.message;front[0]=GAME;turn(lambda:j.state.key=='gather')
    # minimised during the run: nothing is pressed, and it comes back into its place by itself. Not when that is switched off
    keys.clear();real.ShowWindow(GAME,6);front[0]=777;turn(lambda:j.state.key=='paused',8,'minimised');assert not j.held;turn(lambda:j.state.key=='gather' and not real.IsIconic(GAME),15,'back');assert d0.client(GAME)==w.spread[0]==w.holed and front[0]==GAME and w.running()
    w.cfg['back']=False;real.ShowWindow(GAME,6);front[0]=777;turn(lambda:j.state.key=='paused',8);time.sleep(2.5);r.update();assert real.IsIconic(GAME) and w.running();real.ShowWindow(GAME,9);front[0]=GAME;turn(lambda:j.state.key=='gather',12);w.cfg['back']=True
    for q in ('Boosters','Navigation'):w.go(q);w.draw();r.update();shot(q.lower())
    # a booster trip that is going on, as the page for navigation shows it
    import booster
    q=j.trip=booster.Booster(j);q.step,q.at,q.done,q.spot,q.sure,q.back=('pad4','pad3',['hive','pad25','pad3'],(-1.5,8.),.97,1);q.seen={'8':(-3.1,2.,.97),'4':(1.,-5.,.99)};q.blocked=['Pad 8, teal: blocked 4.2 tiles back'];q.recs=['Pad 8 did not come into view'];j.state.enter('stop','the booster is due');w.go('Navigation');w.draw();assert w.goal()[:2]==('Red Field Booster','Navigating') and w.confidence()==.97;shot('trip');j.trip=None;j.state.enter('travel');j.state.enter('verify');j.state.enter('gather')
    w.go('Boosters');w.draw();press('boost always');assert 'redboost' in j.events;press('boost off');assert j.off==('redboost',) and 'redboost' not in j.events;press('boost quest');assert not j.off
    w.halt();turn(lambda:not w.running());turn(lambda:w.game is None,10);assert not real.GetWindowLongW(w.frame(),-20)&0x8000000 and w.docked
    # the same without the dashboard: a window of its own, out of the taskbar at the chosen size, and another size in the middle of the run
    w.undock();assert not w.docked;w.cfg['window']='1280 x 720';real.ShowWindow(GAME,6);front[0]=777;w.start();turn(lambda:w.running() and w.job.state.key=='gather',20,'start in its own window');j=w.job;assert d0.client(GAME)[2:]==(1280,720),d0.client(GAME)
    real.ShowWindow(GAME,6);front[0]=777;turn(lambda:j.state.key=='paused',8);turn(lambda:j.state.key=='gather' and not real.IsIconic(GAME),15,'back in its own window');assert d0.client(GAME)[2:]==(1280,720) and w.running()
    w.set_size('1600 x 900');turn(lambda:d0.client(GAME)[2:]==(1600,900) and j.state.key=='gather',15,'another size');turn(lambda:j.sizes[-1][2:]==(1600,900));w.go('Settings');w.tab_set='Window';w.draw();r.update();shot('window');w.halt();turn(lambda:not w.running());turn(lambda:w.game is None,10)
    w.close();assert d0.fullscreen(GAME),'full screen again, as it was'
    print('the game fits into the dashboard and is put back')
finally:game.kill()
