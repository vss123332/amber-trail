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
def grab(x,y,a,b,patience=2.):
    """RGB pixels of a x b at x, y in screen coordinates. A screen that is just changing its mode or waking up gets another try."""
    if a<=0 or b<=0:raise OSError('the window has no size')
    end=time.monotonic()+patience
    while True:
        try:return _once(int(x),int(y),int(a),int(b))
        except OSError:
            if time.monotonic()>end:raise
            time.sleep(.1)
