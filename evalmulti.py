"""What the macro really does: up to four pictures of one spot, at the widths the game may show, until it is sure. On recordings the maps were made without: py evalmulti.py part parts"""
import sys,json,os,zlib,collections,cv2 as cv,numpy as np
import fields,buildrefs as b,evalnew as e,pinerun as p
cv.setNumThreads(1);T=os.environ['TEMP']+'/refs/';part,parts=int(sys.argv[1]),int(sys.argv[2]);M=[e.maps(0),e.maps(1)];out=[]
R=[(b.LABELS[d['i']],d['rows'],d['seen']) for f in sorted(e.glob_raw()) for d in json.load(open(f))];CAL=[e.train([r for r in R if b.fold(r[0]['film'],r[0]['field'])!=g]) for g in (0,1)]
L=sorted(b.LABELS,key=lambda q:zlib.crc32(q['path'].encode()))
for i,q in enumerate(L[:900]):
    if i%parts!=part:continue
    g=b.fold(q['film'],q['field']);fields._maps=M[g];fields.CAL.update({k:v for k,v in CAL[g].items()});im=b.small(q['path']);seen=fields.Memory(60.);wide=1.;r=None
    for n in range(4):          # the same picture again: the hardest case, for in the game the bees and tokens move at least
        k=(wide,*[v for v in p.WIDE if v!=wide])[n] if r is None or r.level in('low','none') else wide
        look=fields.identify(p.closer(im,k))
        if look.level!='none' or r is None:r=seen.add(look)
        if look.level in('high','medium') and k!=wide:wide=k
        if r.level=='high' or r.level=='none' and n==1:break
    out.append((q['field'],q['tags'],r.field,r.level,round(r.sure,3),n+1))
json.dump(out,open(f'{T}multi{part}.json','w'))
