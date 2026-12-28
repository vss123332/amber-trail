import sys;from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coins import *
names_=sys.argv[2:];v=[]
for n in names_:
    q=cv.resize(roi(f'data/{n}.jpg')[:,:520],(1040,960),interpolation=cv.INTER_CUBIC)[:,:,::-1].copy()
    for gx in range(0,520,40):
        for gy in range(0,480,40):
            cv.circle(q,(gx*2,gy*2),1,(0,0,255),-1)
            if gx%80==0 and gy%80==0:cv.putText(q,f'{gx},{gy}',(gx*2+3,gy*2+10),0,.35,(0,0,255),1)
    cv.putText(q,n,(930,940),0,1,(255,0,255),2);v.append(q)
cv.imwrite(sys.argv[1],np.hstack(v) if len(v)>1 else v[0],[cv.IMWRITE_JPEG_QUALITY,90])
