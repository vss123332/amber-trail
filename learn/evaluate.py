# Scores finder.onnx on hand-labelled real frames that training never saw. Coordinates are 640x480 view pixels.
import sys,math,numpy as np,cv2 as cv
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent)]
TRUTH={'c130':([(300,126),(200,150),(195,175),(270,177),(219,229),(111,281),(135,330),(325,327),(410,340),(298,382),(382,386),(183,452),(262,452),(306,450)],[(55,55),(35,37),(375,175),(352,283),(292,301)]),
 'd015':([(231,178),(201,209),(149,237),(91,305),(111,371),(70,456)],[(182,372),(22,395),(70,397),(247,340)]),
 'd124':([(351,86),(118,255),(140,281),(170,283),(144,340),(161,339),(242,397),(243,406)],[(247,227),(301,176),(301,231)]),
 'd155':([(427,270),(483,296),(405,351),(597,376),(288,402)],[(525,365)])}
if __name__=='__main__':
    import pinerun as p
    from PIL import Image
    allhits=[];total=0;outside=0;pics=[]
    for f,(yes,skip) in TRUTH.items():
        im=cv.cvtColor(cv.imread(f'data/{f}.jpg'),cv.COLOR_BGR2RGB);hits,view=p.find_tokens(im,.15);left=list(yes);total+=len(yes);v=view.copy()
        q=p.place(cv.resize(im,(640,360),interpolation=cv.INTER_AREA));pos=p.Position();pos.bottom=q['bottom'] if q['bottom'] is not None else 8.5;pos.right=q['right'];Z=p.Pine.ZONE
        for s,e,n,x,y in hits:
            r,b=pos.right-e,pos.bottom+n
            if not (Z[0]-1<r<Z[1]+1 and Z[2]-.7<b<Z[3]+1) or math.hypot(e,n)<.9:
                if any(math.dist(m,(x,y))<15 for m in left):outside+=1;left=[m for m in left if math.dist(m,(x,y))>=15]
                continue
            m=min(left,key=lambda q:math.dist(q,(x,y)),default=None);good=m is not None and math.dist(m,(x,y))<15
            if good:left.remove(m)
            elif any(math.dist(q,(x,y))<18 for q in skip+list(yes)):continue
            allhits.append((s,good));cv.circle(v,(int(x),int(y)),17,(255,255,0) if good else (255,0,0),2);cv.putText(v,f'{s:.2f}',(int(x)+12,int(y)-12),0,.4,(255,0,255),1)
        for x,y in left:cv.circle(v,(x,y),17,(255,128,0),1);cv.putText(v,'miss',(x,y),0,.45,(255,0,0),1)
        pics.append(v)
    total-=outside;print('in the gathering zone only,',outside,'tokens outside it')
    for t in (.3,.4,.5,.6,.7,.8):
        k=[g for s,g in allhits if s>=t];print(f'score>={t}: found {sum(k)}/{total}, false {len(k)-sum(k)}')
    Image.fromarray(np.vstack([np.hstack(pics[:2]),np.hstack(pics[2:])])).save('eval.jpg',quality=92)
