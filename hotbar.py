"""Reads the seven hotbar slots off the Roblox window, so the app can show the real items and check them before pressing."""
import numpy as np,cv2 as cv
from PIL import Image
import screen
SIZE=66
def boxes(width,height):
    # The hotbar has a fixed pixel size and hangs from the bottom centre of the window.
    return [(width//2-260+75*i,height-101,width//2-260+75*i+SIZE,height-101+SIZE) for i in range(7)]
def is_slot(im):
    """True when the picture has the light grey rounded frame of a hotbar slot."""
    e=np.concatenate([im[2:5,20:46].reshape(-1,3),im[-5:-2,20:46].reshape(-1,3),im[20:46,2:5].reshape(-1,3),im[20:46,-5:-2].reshape(-1,3)]).astype(int)
    return bool(np.ptp(e,axis=1).mean()<14 and 60<e.mean()<215 and e.std(0).mean()<22)
def read(x,y,width,height,z=1.):
    """Seven 66x66 pictures from the screen, or None where no slot is visible. x,y is the client corner of the game, z its zoom."""
    out=[];q=boxes(width,height);left,top=q[0][:2];row=screen.grab(x+round(left*z),y+round(top*z),q[-1][2]-left,SIZE,z)          # one look for all seven
    for a,b,c,d in q:im=row[:,a-left:c-left].copy();out.append(im if is_slot(im) else None)
    return out
_mask=np.zeros((SIZE,SIZE),bool);_mask[9:44,9:57]=True;_mask[:25,40:]=False       # leaves out the key number and the count
def difference(a,b):
    # The slot background is a little see-through, so compare relative to its brightness.
    a,b=[cv.GaussianBlur(q,(3,3),0).astype(float)[_mask] for q in (a,b)]
    return float(np.abs(a*245/np.percentile(a,92,axis=0)-b*245/np.percentile(b,92,axis=0)).mean())
def same(a,b):
    """Same item in both pictures. A used up or cooling slot is darker and does not match."""
    if a is None or b is None or ready(a)!=ready(b):return False
    return difference(a,b)<13
def art(im):
    """The item without the white slot background, as RGBA."""
    c=im[9:57,9:57].copy();h,w=c.shape[:2];flood=np.zeros((h+2,w+2),'uint8')
    for p in ((2,2),(2,h-3),(w//2,1),(1,h//2),(w-3,h//2)):
        if flood[p[1]+1,p[0]+1]==0 and c[p[1],p[0]].min()>95:cv.floodFill(c.copy(),flood,p,0,(14,)*3,(14,)*3,4|cv.FLOODFILL_MASK_ONLY|(255<<8))
    if not ready(im):flood[:]=0          # greyed out: keep the whole picture
    keep=(flood[1:-1,1:-1]==0).astype('uint8');n,lab,stat,_=cv.connectedComponentsWithStats(keep)
    for k in range(1,n):
        if stat[k,4]<14:keep[lab==k]=0          # specks of the slot corners
    alpha=cv.GaussianBlur(keep*255,(3,3),0)
    return Image.fromarray(np.dstack([im[9:57,9:57],alpha]))
def ready(im):
    """False while the slot is greyed out: nothing left, or still cooling down."""
    return im is not None and int(im[9:14,9:30].max(2).mean())>200
