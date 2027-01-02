"""The macro on other screens: a real window of another process in the place of Roblox, at many sizes and display scales. Run it with hidden.py: nothing of it shows, and no key leaves it."""
import AmberTrail as a,ui,dock,screen,hotbar,hourly,synth,tkinter as tk,tempfile,json,time,sys,subprocess,ctypes as c,os
from ctypes import wintypes as w_
from pathlib import Path
import numpy as np,cv2 as cv,pinerun as p
real=a.u;tmp=Path(tempfile.mkdtemp());film=sorted(Path('data/quest/live640b').glob('*.jpg'))[::24]
if not film:print('needs the recordings');raise SystemExit
im=next(q for q in (cv.imread(str(f)) for f in film) if hourly.honey(q[18:66,443:673,::-1]))
# ---- the stand-in shows shot.png, whatever its size
game=subprocess.Popen([sys.executable,'-c',f'''import tkinter as t,ctypes as c,os
c.windll.user32.SetProcessDpiAwarenessContext(c.c_void_p(-4));r=t.Tk();r.title("stand-in");r.geometry("900x500+40+50");from PIL import Image,ImageTk
k=t.Canvas(r,bg="#123456",highlightthickness=0);k.pack(fill="both",expand=1);hold=[None,0];f=r"{tmp/'shot.png'}"
def look():
    try:
        if os.path.getmtime(f)!=hold[1]:hold[1]=os.path.getmtime(f);hold[0]=ImageTk.PhotoImage(Image.open(f));k.delete("all");k.create_image(0,0,image=hold[0],anchor="nw")
    except (OSError,SyntaxError):hold[1]=0
    r.after(60,look)
look();r.after(100000,r.destroy);r.mainloop()'''])
G=[0]
@c.WINFUNCTYPE(w_.BOOL,w_.HWND,w_.LPARAM)
def find(h,_):
    b=c.create_unicode_buffer(60);real.GetWindowTextW(h,b,60)
    if b.value=='stand-in':G[0]=h
    return True
end=time.time()+20
while not G[0] and time.time()<end:real.EnumDesktopWindows(None,find,0);time.sleep(.2)
t0=time.time();print('window there',flush=True);GAME=G[0];assert GAME;time.sleep(.5);d=dock.Dock(real);rgb=cv.cvtColor(im,cv.COLOR_BGR2RGB)
def look(x,y,a,b):
    """A hidden desktop cannot be read like a screen: the window draws itself instead."""
    from PIL import ImageGrab
    r,q=w_.RECT(),w_.POINT();real.GetClientRect(GAME,c.byref(r));real.ClientToScreen(GAME,c.byref(q));o=w_.RECT();real.GetWindowRect(GAME,c.byref(o));im=np.asarray(ImageGrab.grab(window=GAME).convert('RGB'))
    if im.shape[1]>r.right:im=im[q.y-o.top:,q.x-o.left:]
    return im[y-q.y:y-q.y+b,x-q.x:x-q.x+a].copy()
screen._once=look
def show(pic):
    cv.imwrite(str(tmp/'new.png'),pic);os.replace(tmp/'new.png',tmp/'shot.png');time.sleep(.45)
told=screen.scale
try:
    strip=rgb[:205,688-220:688+393];want=p.bag(strip[:124,248:]);honey=hourly.honey(rgb[18:66,688-245:688-15]);slots=[rgb[774-101:774-35,688-260+75*i:688-260+75*i+66] for i in range(7)];assert want is not None and honey,(want,honey)
    for W,H,z,say in ((1376,774,1.,1.),(1139,641,1.25,1.25),(1369,770,1.25,1.25),(1120,630,1.5,1.5),(1067,600,1.5,1.5),(1600,900,1.5,1.5),(1020,574,1.75,1.75),(1200,675,2.,2.),(1024,576,1.,1.),(1200,675,1.,1.),(1900,1069,1.,1.),(1376,774,1.25,1.),(1376,774,1.,1.5)):          # the last two: Windows says another scale than the game uses
        screen.scale=lambda h=None,say=say:say;box=(20,40,round(W*z),round(H*z));got=d.place(GAME,box);assert got==box,(got,box);show(synth.scene(im,W,H,z));screen._zooms.clear()
        q=screen.client(GAME);assert q[4]==z and abs(q[2]-W)<2 and abs(q[3]-H)<2,(W,H,z,say,q)
        j=p.Pine(GAME,lambda:None,lambda t:None);im2=j.shot();raw=j.raw;assert raw.shape[:2]==(q[3],q[2]) and j.z==z
        level=j.gauge();assert level is not None and abs(level-want)<.02 and abs(j.gauge(raw)-want)<.02,(W,H,z,level,want);n=hourly.read(GAME);assert n in(None,honey),(W,H,z,n,honey)
        r=hotbar.read(*screen.client(GAME));same=sum(hotbar.same(x,y) for x,y in zip(r,slots));assert same>=6,(W,H,z,same,[x is not None for x in r])
        # a click lands on the same button
        spots=[];u=p.u
        class Mouse:
            def __getattr__(s,k):return getattr(u,k)
            GetAncestor=staticmethod(lambda *q:GAME);SetCursorPos=staticmethod(lambda x,y:spots.append((x,y)));mouse_event=staticmethod(lambda *q:None)
        p.u=Mouse()
        try:j.click(82,130)
        finally:p.u=u
        assert abs(spots[0][0]-(20+82*z))<=1 and abs(spots[0][1]-(40+130*z))<=1;print(f'{round(W*z)}x{round(H*z)} at {z*100:.0f}%: honey {"read" if n else "not read"}, {same} slots',f'{time.time()-t0:.0f} s',flush=True)
    pass
    # ---- the right size for a screen, and back out of the taskbar
    class User:
        def __getattr__(s,k):return getattr(real,k)
    for size,z in (((0,0,1920,1032),1.),((0,0,1920,1020),1.25),((0,0,1920,1008),1.5),((0,0,1366,720),1.),((0,0,1280,984),1.),((100,0,1180,1000),1.)):
        screen.scale=lambda h=None,z=z:z;d=dock.Dock(real);d.room=lambda h,whole=False,size=size:size;real.ShowWindow(GAME,9);real.SetWindowPos(GAME,None,0,0,800,700,0x14);time.sleep(.1);real.ShowWindow(GAME,6);time.sleep(.3);assert real.IsIconic(GAME)
        x,y,A,B=d.adapt(GAME);assert not real.IsIconic(GAME) and A>=dock.LEAST*z and abs(A/B-16/9)<.02 and x>=size[0] and y>=size[1] and x+A<=size[0]+size[2] and y+B<=size[1]+size[3],(size,z,x,y,A,B)
        x,y,A,B=d.adapt(GAME,'1280 x 720');assert A>=dock.LEAST*z and A==(max(1280,-(-1024*z//16)*16) if A>=1280 else dock.fit(size,'auto',z)[2]),(size,z,A)
    d.restore();print('sizes good')
finally:screen.scale=told;game.kill()
