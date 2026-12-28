import sys,json;from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coins import *;from keys import KEYS
orb=cv.SIFT_create(1500);R=7
def feat(n):
    g=cv.cvtColor(roi(f'data/{n}.jpg'),cv.COLOR_RGB2GRAY);return orb.detectAndCompute(g,None)
def link(A,B):
    m=cv.BFMatcher().knnMatch(A[1],B[1],k=2);g=[a for a,b in m if a.distance<.75*b.distance]
    if len(g)<25:return None
    M,mask=cv.findHomography(np.float32([A[0][a.queryIdx].pt for a in g]),np.float32([B[0][a.trainIdx].pt for a in g]),cv.RANSAC,2.5)
    return M if M is not None and mask.sum()>=20 else None
rows=[];tracks=[]
for key,v in KEYS.items():
    A=feat(key);t0=int(key[1:]);Ms={}
    for d in range(-R,R+1):
        n=f'{key[0]}{t0+d:03d}'
        if (ROOT/'data'/f'{n}.jpg').exists():
            Ms[d]=(n,np.eye(3) if d==0 else link(A,feat(n)))
    ims={d:roi(f'data/{n}.jpg') for d,(n,M) in Ms.items()}
    for p in v['yes']:
        row=[];tr={}
        for d in range(-R,R+1):
            c=np.zeros((56,56,3),'uint8')
            if d in Ms and Ms[d][1] is not None:
                q=Ms[d][1]@np.array([p[0],p[1],1.]);x,y=q[:2]/q[2]
                if 0<=x<640 and 0<=y<480:
                    tr[d]=(Ms[d][0],round(float(x),1),round(float(y),1));P=cv.copyMakeBorder(ims[d],20,20,20,20,cv.BORDER_CONSTANT);xi,yi=int(round(x)),int(round(y));c=cv.resize(P[yi:yi+40,xi:xi+40],(56,56),interpolation=cv.INTER_CUBIC).copy()
            if d==0:cv.rectangle(c,(0,0),(55,55),(255,0,255),2)
            row.append(c)
        lab=np.zeros((56,40,3),'uint8');cv.putText(lab,str(len(tracks)),(2,34),0,.55,(255,255,0),1);rows.append(np.hstack([lab]+row));tracks.append(tr)
json.dump(tracks,open('learn/tracks.json','w'))
print(len(rows),'tracks, linked frames',sum(len(t) for t in tracks))
while len(rows)%22:rows.append(rows[0]*0)
cols=[np.vstack(rows[i:i+22]) for i in range(0,len(rows),22)]
for i in range(0,len(cols),2):
    a=cols[i:i+2];Image.fromarray(np.hstack(a)).save(f'strip{i//2}.jpg',quality=92)
