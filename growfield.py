"""Extends a field map with more film, from places the map is already certain of: py growfield.py field folder from to [folder from to ...]
For beds whose edges cannot be read everywhere (shadows, big props). Between two certain pictures the movement from picture to picture counts."""
import sys,math,numpy as np,cv2 as cv,atlas,buildfield as f,buildmap as b
name=sys.argv[1];v=sys.argv[2:];films=[f.film(v[i],float(v[i+1]),float(v[i+2])) for i in range(0,len(v),3)];size=atlas.use(name)
steps=[]
for r in films:
    old=None;q=[]
    for x in r:g=f.ground(b.I(x),None,size[0]);q.append(f.moved(old,g) if old else None);old=g
    steps.append(q)
for turn in range(5):
    rows=[];sure=0
    for r,mv in zip(films,steps):
        at=[atlas.locate(b.I(x),(0,)) for x in r];ok=[i for i,q in enumerate(at) if q and q[0]>.6 and q[1]>.15 and -8<q[2]<size[0]+8 and -14<q[3]<size[1]+8]
        # a lone match that no neighbour within two seconds agrees with is a mistake
        ok=[i for i in ok if any(j!=i and abs(j-i)<8 and math.dist(at[i][2:4],at[j][2:4])<1+2.5*abs(j-i) for j in ok)];sure+=len(ok)
        for i in ok:rows.append((r[i],at[i][2],at[i][3]))
        for i,j in zip([None]+ok,ok+[None]):
            if i is None and j is None:continue          # nothing certain in this film yet
            a,z=(i if i is not None else max(0,j-6)),(j if j is not None else min(len(r)-1,i+6))
            go=[];p=(0.,0.)
            for k in range(a+1,z+1):
                q=mv[k]
                if q is None or q[2]<.35:go=None;break
                p=(p[0]-q[0],p[1]+q[1]);go.append(p)
            if not go:continue
            if i is None:e=(at[j][2]-go[-1][0],at[j][3]-go[-1][1]);d=(0,0)
            else:
                e=at[i][2:4];d=(0,0) if j is None else (at[j][2]-e[0]-go[-1][0],at[j][3]-e[1]-go[-1][1])
                if math.hypot(*d)>1.5:continue
            for n,k in enumerate(range(a+1,z+1)):
                if k!=j:w=(n+1)/len(go);rows.append((r[k],e[0]+go[n][0]+w*d[0],e[1]+go[n][1]+w*d[1]))
    print(f'round {turn}: {sure} certain, {len(rows)} of {sum(map(len,films))} used',flush=True)
    f.save(name,rows,size);atlas._kept.pop(name,None);atlas.use(name)
cv.imwrite(f'data/quest/map_{name}.png',cv.cvtColor(f.paint(name),cv.COLOR_RGB2BGR))
