"""The game inside the dashboard: Roblox stays its own, unchanged window. It is only moved and sized like by hand, so that it fills the place the dashboard keeps free for it, and put back afterwards."""
import ctypes as c,math,time
from ctypes import wintypes as w
import screen
NAV,PAGE,GAP,HEAD=176,(960,640),16,96          # the bar with the pages, a page, the space between things, the room above the game for its title bar
LEAST=1024          # the macro needs a game this wide, counted in the game's own pixels (screen.py)
SIZES=('1280 x 720','1366 x 768','1600 x 900','1920 x 1080','2560 x 1440')
CAPTION=0x00C00000
class Monitor(c.Structure):_fields_=[('length',w.DWORD),('whole',w.RECT),('work',w.RECT),('flags',w.DWORD)]
class Place(c.Structure):_fields_=[('length',w.UINT),('flags',w.UINT),('show',w.UINT),('min',w.POINT),('max',w.POINT),('normal',w.RECT)]
def layout(width,height,big=False,share=1.,z=1.):
    """Where everything goes on a screen of this size: the game (x, y, width, height), the page or None, the lower right or None, and whether the page has to lie over the game. z: how large the game draws its own display there."""
    least=math.ceil(LEAST*z/16)*16
    low=height-HEAD-GAP-164          # below the game: the destination and the numbers
    room=width-NAV-PAGE[0]-3*GAP;beside=room>=least and not big;most=min(room if beside else width-NAV-2*GAP,low*16//9);a=int(max(min(least,most),most*min(1.,max(.5,share))))//16*16;b=a*9//16;game=(NAV+GAP,HEAD,a,b)
    if beside:x=width-GAP-PAGE[0];return game,(x,GAP,*PAGE),(x,GAP*2+PAGE[1],PAGE[0],height-PAGE[1]-3*GAP),False
    return game,(width-GAP-PAGE[0],HEAD+GAP,*PAGE),None,True
def fit(room,size='auto',z=1.):
    """Where the inside of the game goes on a free part of the screen: 16 to 9, in the middle, with room for its title bar. A size that does not fit becomes the largest one that does."""
    x,y,a,b=room;bar,edge=round(32*z),round(8*z);most=min(a-2*edge,(b-bar-edge)*16//9)
    want=most if size in('auto','keep') else min(most,max(math.ceil(LEAST*z),int(size.split()[0])));want=want//16*16;high=want*9//16
    return x+(a-want)//2,y+bar+(b-bar-edge-high)//2,want,high
class Dock:
    """One game window and where it was before."""
    def __init__(s,u,sleep=time.sleep):s.u=u;s.sleep=sleep;s.h=None;s.before=None;s.full=False
    def client(s,h):
        r,p=w.RECT(),w.POINT();s.u.GetClientRect(h,c.byref(r));s.u.ClientToScreen(h,c.byref(p));return p.x,p.y,r.right,r.bottom
    def fullscreen(s,h):return not s.u.GetWindowLongW(h,-16)&CAPTION==CAPTION and not s.u.IsIconic(h)          # Roblox takes its title bar away for it
    def _f11(s,h,want):
        """Roblox's own key for full screen. Only ever sent while the game is in front. True when the window is as wanted."""
        for _ in range(2):
            if s.fullscreen(h)==want:return True
            if s.u.GetForegroundWindow()!=h:return False
            for up in (0,2):s.u.keybd_event(0x7A,s.u.MapVirtualKeyW(0x7A,0),up,0);s.sleep(.06)
            for _ in range(30):
                s.sleep(.1)
                if s.fullscreen(h)==want:s.sleep(.3);return True
        return False
    def place(s,h,box):
        """Put the inside of the game window onto box. Returns the inside as it really is now, or None when that did not work."""
        u=s.u
        if s.h!=h:
            s.h,s.full=h,s.fullscreen(h);s.before=None
        if s.fullscreen(h) and not s._f11(h,False):return None
        if s.before is None:q=Place();q.length=c.sizeof(q);s.before=q if u.GetWindowPlacement(h,c.byref(q)) else None
        if u.IsIconic(h) or u.IsZoomed(h):u.ShowWindow(h,9);s.sleep(.2)
        for _ in range(3):          # the frame can change its width with the size
            r=w.RECT();u.GetWindowRect(h,c.byref(r));x,y,a,b=s.client(h)
            if (x,y,a,b)==tuple(box):break
            u.SetWindowPos(h,None,box[0]-(x-r.left),box[1]-(y-r.top),box[2]+(r.right-r.left-a),box[3]+(r.bottom-r.top-b),0x4014);s.sleep(.25)          # no change of order, no activation, not waiting for the game
        got=s.client(h);return got if got[2]>=min(1000,box[2]) and abs(got[0]-box[0])<9 and abs(got[1]-box[1])<9 else None
    def room(s,h,whole=False):
        """The part of the screen the window is on that is free, or all of it with the taskbar: x, y, width, height."""
        q=Monitor();q.length=c.sizeof(q);s.u.MonitorFromWindow.restype=w.HANDLE
        if not s.u.GetMonitorInfoW(w.HANDLE(s.u.MonitorFromWindow(w.HWND(h),2)),c.byref(q)):return 0,0,s.u.GetSystemMetrics(0),s.u.GetSystemMetrics(1)
        r=q.whole if whole else q.work;return r.left,r.top,r.right-r.left,r.bottom-r.top
    def adapt(s,h,size='auto'):
        """The game in its own window at the right size, also out of the taskbar. auto: full screen and maximised stay when the macro can read them, anything else becomes as large as fits. keep: only brought back."""
        u=s.u
        if u.IsIconic(h):u.ShowWindow(h,9);s.sleep(.6)
        x,y,a,b=s.client(h);z=screen.scale(h)
        if size=='keep' or size=='auto' and (s.fullscreen(h) or u.IsZoomed(h)) and a>=LEAST*z and a>=1.6*b:return x,y,a,b
        box=fit(s.room(h),size,z);whole=s.room(h,True)[2:]
        if box[2]<LEAST*z<=whole[0]+1 and whole[0]>=1.59*whole[1] and s._f11(h,True):return s.client(h)          # a small screen: only the whole of it is enough
        return s.place(h,box) or s.client(h)
    def restore(s):
        """The window as it was before the first place()."""
        h,s.h=s.h,None
        if not h or not s.u.IsWindow(h):return
        if s.before:s.u.SetWindowPlacement(h,c.byref(s.before))
        if s.full:
            s.u.SetForegroundWindow(h);s.sleep(.15);s._f11(h,True)
        s.before=None
def hole(u,frame,size,holes,solid=()):
    """Cut the game's place out of the dashboard, so that the game shows and takes its clicks whichever window is on top. solid: parts that cover it all the same. frame: the handle of the window."""
    g=c.windll.gdi32;g.CreateRectRgn.restype=w.HANDLE;g.CombineRgn.argtypes=[w.HANDLE]*3+[c.c_int];g.DeleteObject.argtypes=[w.HANDLE];f=u.SetWindowRgn;f.argtypes=[w.HWND,w.HANDLE,w.BOOL]
    if not holes:f(frame,None,True);return
    whole=g.CreateRectRgn(0,0,*size)
    for how,rects in ((4,holes),(2,solid)):          # difference, then union
        for x,y,a,b in rects:q=g.CreateRectRgn(x,y,x+a,y+b);g.CombineRgn(whole,whole,q,how);g.DeleteObject(q)
    f(frame,whole,True)          # the region belongs to Windows now
