"""The row of buff icons at the top left. A token that gives a buff renews its icon there, and that is the proof that it was picked up."""
from pathlib import Path
import cv2 as cv,numpy as np
SIZE,TOP,MOST=38,58,22          # the icons keep their size in pixels at every size of the window
_d=np.load(Path(__file__).resolve().parent/'buffs.npz');NAMES=[str(n) for n in _d['names']];_look=_d['look'];_base=_d['base'].astype('int16');_ground=_d['ground']
def sharp(t):
    """What an icon looks like without its slowly sinking background. The counter at the lower right hardly counts."""
    g=t.astype('float32');g=g-cv.GaussianBlur(g,(0,0),3);g[13:,8:]*=.3;v=g.ravel();return v/(np.linalg.norm(v)+1e-3)
def read(raw):
    """{name: (how full 0..1, picture of its counter)} of the icons in a picture of the whole window, RGB. Names not in NAMES are left out."""
    row=raw[TOP:TOP+SIZE,:SIZE*MOST];n=row.shape[1]//SIZE;out={}
    if row.shape[0]<SIZE or n<1:return out
    small=cv.resize(row[:,:n*SIZE],(n*19,19),interpolation=cv.INTER_AREA);blank=0
    for i in range(n):
        t=small[:,i*19:i*19+19];c=_look@sharp(t);k=int(c.argmax())
        if c[k]<.55:
            if t.astype('float32').std((0,1)).mean()<14:break          # past the last icon
            blank+=1
            if blank>6:break
            continue
        g=_ground[k].copy();g[11:,8:]=False;n_=g.sum(1);near=((np.abs(t.astype('int16')-_base[k]).sum(2)<85)&g).sum(1);m=18          # row by row from below: is the background still the full colour? the art and the counter do not count
        ok=(n_==0)|(near>=.5*n_)
        while m>=0 and (ok[m] or m>1 and ok[m-1] and ok[m-2]):m-=1
        out.setdefault(NAMES[k],((18-m)/19,t[11:18,8:18].copy()))
    return out
class Watch:
    """Notices when a buff starts or is renewed. One look can be wrong (the icon jumps when it is renewed, windows of the game cover it), so two looks have to agree."""
    def __init__(s):s.sure={};s.last={};s.gone={};s.since=None
    def look(s,raw,now):
        """[(name, when)] of the buffs that were given lately."""
        q=read(raw);new=[]
        if not q:return new          # covered
        if s.since is None or now-s.at>4:s.sure={};s.last={};s.gone={};s.since=now          # after a break nothing is known
        s.at=now
        for n,(full,digits) in q.items():
            old=s.last.get(n)
            if old and abs(full-old[0])<.13 and now-old[2]<2.5:
                was=s.sure.get(n);same=np.abs(digits.astype('int16')-old[1]).mean()<22
                if was is None:
                    if old[2]-s.since>1.:new.append((n,old[2]))
                elif full>was[0]+.13 or same and min(full,was[0])>.75 and np.abs(digits.astype('int16')-was[1]).mean()>34:new.append((n,old[2]))
                if was is None or same:s.sure[n]=(full,digits)
                else:s.sure[n]=(full,was[1])
            s.last[n]=(full,digits,now);s.gone.pop(n,None)
        for n in [n for n in s.sure if n not in q]:
            t,k=s.gone.get(n,(now,0));s.gone[n]=(t,k+1)
            if k>=3 and now-t>1.2:del s.sure[n],s.gone[n];s.last.pop(n,None)          # run out
        return new
