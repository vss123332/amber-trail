"""What a cut-out around a possible token looks like, as numbers: colours, edges and a small picture. Used by the check in pinerun.find_tokens and by its training."""
import cv2 as cv,numpy as np
_y,_x=np.mgrid[0:44,0:44]-21.5;_r=np.hypot(_x,_y);_rings=[_r<7,(_r>=7)&(_r<13),(_r>=13)&(_r<20)]
_cell=[(slice(a,a+11),slice(b,b+11)) for a in range(0,44,11) for b in range(0,44,11)]
def feats(c):
    """c: n x 44 x 44 x 3, RGB as in a view 1280 pixels wide."""
    out=[]
    for q in c:
        h=cv.cvtColor(q,cv.COLOR_RGB2HSV);H,S,V=h[...,0].astype(int),h[...,1].astype(int),h[...,2].astype(int)
        k=np.where(S<50,24+np.minimum(V//52,4),(H//8)%23+0)          # hue where there is colour, brightness where there is none
        col=np.concatenate([np.bincount(k[m],minlength=29)[:29]/m.sum() for m in _rings]+[np.bincount(k.ravel(),minlength=29)[:29]/1936])
        g=cv.GaussianBlur(cv.cvtColor(q,cv.COLOR_RGB2GRAY),(0,0),1.).astype('float32');dx,dy=cv.Sobel(g,5,1,0),cv.Sobel(g,5,0,1);mag=np.hypot(dx,dy);b=(np.arctan2(dy,dx)%np.pi*8/np.pi).astype(int)%8
        hog=np.concatenate([np.bincount(b[s].ravel(),mag[s].ravel(),8) for s in _cell]);hog=np.sqrt(hog/(hog.sum()+1e-6))
        t=cv.resize(q,(11,11),interpolation=cv.INTER_AREA).astype('float32').ravel()/255-.5
        out.append(np.concatenate([np.sqrt(col)*1.2,hog*2.5,t*.7,[mag.mean()/60]]))
    return np.array(out,'float32').reshape(len(c),-1)
