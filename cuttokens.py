"""Cuts everything the finder takes for a round thing out of recordings: py cuttokens.py part parts. Writes data/tok3/<session>.npz; the labels come from the eye, see labels in data/tok3."""
import glob,os,sys
import cv2 as cv,numpy as np
import pinerun as p,feat,nn
cv.setNumThreads(1);part,parts=map(int,sys.argv[1:3]);most=260
S=[d for d in sorted(glob.glob('data/quest/*/')) if len(glob.glob(d+'*.jpg'))>60]
for d in S[part::parts]:
    name=os.path.basename(d[:-1]);out=f'data/tok3/{name}.npz'
    if os.path.exists(out):continue
    f=sorted(glob.glob(d+'*.jpg'));f=f[::max(1,len(f)//most)];C=[];R=[];F=[]
    for k,x in enumerate(f):
        im=cv.imread(x)
        if im is None:continue
        im=cv.cvtColor(im,cv.COLOR_BGR2RGB)
        if im.shape[1]!=1280:im=cv.resize(im,(1280,round(im.shape[0]*1280/im.shape[1])),interpolation=cv.INTER_AREA)
        view=im[im.shape[0]//2-300:im.shape[0]//2+300,240:1040];view=cv.resize(view,(640,480),interpolation=cv.INTER_AREA);p.finder.setInput(cv.dnn.blobFromImage(view,1/255));o=p.finder.forward()[0]
        q=1/(1+np.exp(-o[0]));peak=(q>=cv.dilate(q,np.ones((3,3),'uint8')))&(q>.15);spots=[]
        for gy,gx in sorted(zip(*np.where(peak)),key=lambda t:-q[t])[:50]:
            X,Y=gx*8+4+8*o[1,gy,gx],gy*8+4+8*o[2,gy,gx]
            if not any(np.hypot(X-a,Y-b)<15 for _,a,b in spots):spots.append((float(q[gy,gx]),float(X),float(Y)))
        for s,X,Y in spots:
            x0,y0=640+(X-320)*1.25,im.shape[0]/2+(Y-240)*1.25;C.append(cv.getRectSubPix(im,(56,56),(x0,y0)));R.append((k,s,x0,y0))
        F.append(os.path.basename(x))
    if C:np.savez_compressed(out,C=np.array(C),R=np.array(R,'float32'),F=F);print(name,len(F),len(C),flush=True)
