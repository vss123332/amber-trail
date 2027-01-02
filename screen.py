"""Reads a part of the screen, and only that part: Pillow's ImageGrab copies every monitor first and cuts afterwards."""
import ctypes as c,threading,time
from ctypes import wintypes as w
import cv2 as cv,numpy as np
_u,_g=c.WinDLL('user32'),c.WinDLL('gdi32',use_last_error=True)          # own copies: the argument types stay out of the shared ones
_u.GetDC.restype=_g.CreateCompatibleDC.restype=_g.CreateDIBSection.restype=_g.SelectObject.restype=w.HANDLE
_u.GetDC.argtypes=[w.HWND];_u.ReleaseDC.argtypes=[w.HWND,w.HDC];_g.CreateCompatibleDC.argtypes=_g.DeleteDC.argtypes=[w.HDC];_g.SelectObject.argtypes=[w.HDC,w.HANDLE];_g.DeleteObject.argtypes=[w.HANDLE]
_g.CreateDIBSection.argtypes=[w.HDC,c.c_void_p,w.UINT,c.POINTER(c.c_void_p),w.HANDLE,w.DWORD];_g.BitBlt.argtypes=[w.HDC]+[c.c_int]*4+[w.HDC,c.c_int,c.c_int,w.DWORD]
_mine=threading.local()
class _Sheet:
    """Memory the screen is copied into. Kept for the next look of the same size."""
    old=bmp=dc=pixels=None
    def __init__(s,a,b):
        s.dc=_g.CreateCompatibleDC(None);bits=c.c_void_p();head=(c.c_int32*10)(40,a,-b,1|32<<16);s.bmp=_g.CreateDIBSection(s.dc,head,0,c.byref(bits),None,0)
        if not s.dc or not s.bmp:s.free();raise OSError('no memory for a picture of the screen')
        s.old=_g.SelectObject(s.dc,s.bmp);s.pixels=np.frombuffer((c.c_ubyte*(a*b*4)).from_address(bits.value),'uint8').reshape(b,a,4)
    def free(s):
        s.pixels=None
        if s.old:_g.SelectObject(s.dc,s.old)
        if s.bmp:_g.DeleteObject(s.bmp)
        if s.dc:_g.DeleteDC(s.dc)
        s.old=s.bmp=s.dc=None
    __del__=free          # when its thread ends
def _once(x,y,a,b):
    kept=_mine.__dict__.setdefault('sheets',{})
    if (a,b) not in kept:
        if len(kept)>=6:kept.pop(next(iter(kept))).free()
        kept[a,b]=_Sheet(a,b)
    s=kept[a,b];dc=_u.GetDC(None)
    try:
        if not dc or not _g.BitBlt(s.dc,0,0,a,b,dc,x,y,0xCC0020):raise OSError(c.get_last_error(),'the screen cannot be read')
    finally:
        if dc:_u.ReleaseDC(None,dc)
    _g.GdiFlush();return cv.cvtColor(s.pixels,cv.COLOR_BGRA2RGB)
def grab(x,y,a,b,z=1.,patience=2.):
    """RGB pixels of a x b at x, y in screen coordinates. With z, the zoom of the game, a and b count in the game's own pixels: z times as much of the screen is read and made smaller.
    A screen that is just changing its mode or waking up gets another try."""
    if z!=1:im=grab(x,y,round(a*z),round(b*z),1.,patience);return cv.resize(im,(int(a),int(b)),interpolation=cv.INTER_AREA if z>1 else cv.INTER_CUBIC)
    if a<=0 or b<=0:raise OSError('the window has no size')
    end=time.monotonic()+patience
    while True:
        try:return _once(int(x),int(y),int(a),int(b))
        except OSError:
            if time.monotonic()>end:raise
            time.sleep(.1)
# ---- the game's own pixels. Roblox draws its buttons, bars and texts larger with the display scale of Windows (125%, 150%, ...), but not the world behind them.
ZOOMS=(1.,1.25,1.5,1.75,2.,2.25,2.5,3.)
bar=None          # says whether a strip from the top of the game shows the pollen bar; set by AmberTrail
_zooms={}
def scale(h=None):
    """What Windows says for the screen this window is on."""
    try:d=_u.GetDpiForWindow(w.HWND(h)) if h else 0;return (d or _u.GetDpiForSystem() or 96)/96
    except AttributeError:return 1.          # before Windows 10
def zoom(h):
    """Screen pixels per pixel of the game. Windows says it, and the pollen bar has to agree: then it stays. Until that bar is in sight the other sizes are tried too, once a second."""
    r,p=w.RECT(),w.POINT();_u.GetClientRect(w.HWND(h),c.byref(r));_u.ClientToScreen(w.HWND(h),c.byref(p));d=scale(h);key=(h,r.right,r.bottom,d);k,sure,at=_zooms.get(key,(d,False,-9.))
    if sure or bar is None or time.monotonic()-at<1 or r.right<600:return k
    for q in (d,*(v for v in ZOOMS if v!=d)):
        try:seen=bar(grab(p.x+r.right//2-round(220*q),p.y,613,205,q,0.))
        except OSError:break
        if seen:k=q;sure=q==d;break
    if len(_zooms)>40:_zooms.clear()
    _zooms[key]=k,sure,time.monotonic();return k
def client(h):
    """(x, y on the screen, width, height in the game's pixels, zoom) of the inside of the game window."""
    r,p=w.RECT(),w.POINT()
    if not _u.GetClientRect(w.HWND(h),c.byref(r)) or not _u.ClientToScreen(w.HWND(h),c.byref(p)):return None
    z=zoom(h);return p.x,p.y,round(r.right/z),round(r.bottom/z),z
