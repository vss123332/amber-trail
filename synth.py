"""Pictures of the game as they look on other screens: the recorded world, with the game's own display at the size it really has there."""
import cv2 as cv,numpy as np
def parts(W,H):
    """Where the display of the game lies: (left, top, right, bottom) in a 1376 x 774 recording, and the shift to a W x H window, all in the game's pixels."""
    a,b=1376,774;cx,cy=W//2-a//2,H//2-b//2
    return [((a//2-328,0,a//2+328,112),(cx,0)),((0,0,165,60),(0,0)),((0,66,350,104),(0,0)),((0,104,260,158),(0,0)),((a-370,b-122,a,b),(W-a,H-b)),((a//2+255,b-104,a//2+385,b),(cx,H-b)),((a//2-285,b-112,a//2+256,b),(cx,H-b)),((a-120,70,a,130),(W-a,0)),((a-120,b//2-128,a,b//2+80),(W-a,cy))]
def scene(im,W,H,z=1.):
    """im: 1376 x 774. The window as W x H of the game's pixels, z screen pixels each."""
    w,h=round(W*z),round(H*z);n=round(h*16/9);plain=im.copy();soft=cv.GaussianBlur(im,(0,0),25)
    for (x0,y0,x1,y1),_ in parts(W,H):plain[y0:y1,x0:x1]=soft[y0:y1,x0:x1]          # the old display would show beside the new one
    world=cv.resize(plain,(n,h),interpolation=cv.INTER_AREA if h<774 else cv.INTER_CUBIC)
    if n>=w:out=world[:,(n-w)//2:(n-w)//2+w].copy()
    else:out=cv.copyMakeBorder(world,0,0,(w-n)//2,w-n-(w-n)//2,cv.BORDER_REFLECT_101)
    for (x0,y0,x1,y1),(dx,dy) in parts(W,H):
        X,Y=round((x0+dx)*z),round((y0+dy)*z);q=im[y0:y1,x0:x1];q=q if z==1 else cv.resize(q,(round((x1-x0)*z),round((y1-y0)*z)),interpolation=cv.INTER_CUBIC);u,v=max(0,-X),max(0,-Y);q=q[v:v+max(0,h-max(0,Y)),u:u+max(0,w-max(0,X))]
        out[max(0,Y):max(0,Y)+q.shape[0],max(0,X):max(0,X)+q.shape[1]]=q
    return out
def seen(im,z):
    """What the macro gets to see of it."""
    return im if z==1 else cv.resize(im,(round(im.shape[1]/z),round(im.shape[0]/z)),interpolation=cv.INTER_AREA)
