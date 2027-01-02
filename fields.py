"""Which field is this? Compares the ground around the player with a picture map of every field: structure (edges, planks, fences, flowers) and colour differences,
both freed from brightness and tint, so that day, night, fog and coloured light look alike. The answer comes with a calibrated confidence, never with a guess."""
import collections,json,math,re,threading,time
from pathlib import Path
import cv2 as cv,numpy as np
from PIL import Image
import quests
_home=Path(__file__).resolve().parent
SIDE,R=128,20          # map size and how far a view reaches, in tiles
NAMES={**quests.NAMES,'pinetree':'Pine Tree Forest'}
ALL=['pinetree','sunflower','dandelion','mushroom','blueflower','clover','strawberry','spider','bamboo','pineapple','stump','cactus','pumpkin','rose','mountaintop','pepper','coconut']
def title(k):return NAMES.get(k) or {'mushroom':'Mushroom Field','clover':'Clover Field','bamboo':'Bamboo Field','stump':'Stump Field','coconut':'Coconut Field'}.get(k) or str(k or '-').capitalize()
Look=collections.namedtuple('Look','field sure level right bottom turn rivals why ms fit lead')
_lock=threading.Lock()          # the maps are prepared once, whoever needs them first
def _geometry():
    import pinerun as p
    global _p,_cut,_ok,_mask
    m=p.S*p.SPAN;_cut=slice(m-R*p.S,m+R*p.S);_ok={}
    for q in (1,2):
        n=2*R*q;ok=(cv.resize(p._seen[_cut,_cut],(n,n),interpolation=cv.INTER_AREA)>.9).astype('float32');y,x=np.mgrid[:n,:n]-n/2+.5;hole=(np.hypot(x,y)>=2*q).astype('float32');_ok[q]=ok*hole          # without the player
    _ok['hole']=hole;_p=p;_mask=p._seen
_p=_mask=None
def features(im,zoom=1.):
    """What a 640x360 view shows of the ground, 2 cells per tile: local light and dark, red against green, blue against yellow. And which cells count."""
    if _p is None or _mask is not _p._seen:_geometry()          # also when the window has changed its size
    n=2*R*2;ground,ok=_p.flat(im),_ok[2]
    if zoom!=1:m=_p.S*_p.SPAN;M=np.float32([[1/zoom,0,m*(1-1/zoom)],[0,1/zoom,m*(1-1/zoom)]]);w=(2*m,2*m);ground=cv.warpAffine(ground,M,w,flags=cv.INTER_AREA);ok=(cv.resize(cv.warpAffine(_p._seen,M,w)[_cut,_cut],(n,n),interpolation=cv.INTER_AREA)>.9).astype('float32')*_ok['hole']          # a closer camera shows less ground, larger
    a=cv.resize(ground[_cut,_cut],(n,n),interpolation=cv.INTER_AREA).astype('float32');r,g,b=np.moveaxis(a,-1,0);L=(r+2*g+b)/4+1
    near=cv.GaussianBlur(ok,(0,0),4)+1e-3;d=L-cv.GaussianBlur(L*ok,(0,0),4)/near;size=np.sqrt(cv.GaussianBlur(d*d*ok,(0,0),7)/(cv.GaussianBlur(ok,(0,0),7)+1e-3))+6
    return np.stack([np.clip(d/size,-2.5,2.5),np.clip((r-g)/L*4,-4,4),np.clip((b-(r+g)/2)/L*4,-4,4)],-1)*ok[...,None],ok
def spin(a,k):return a if k%8==0 else cv.warpAffine(a,cv.getRotationMatrix2D((a.shape[1]/2-.5,a.shape[0]/2-.5),45*k,1),(a.shape[1],a.shape[0]),flags=cv.INTER_LINEAR)
def _half(t,ok):n=t.shape[0]//2;w=cv.resize(ok,(n,n),interpolation=cv.INTER_AREA);return cv.resize(t,(n,n),interpolation=cv.INTER_AREA)/np.maximum(w,.05)[...,None]*(w>.6)[...,None],(w>.6).astype('float32')
def _spectra(planes,N):
    """Fourier transforms in OpenCV's packed form: four times quicker than numpy's."""
    out=[]
    for a in planes:b=np.zeros((N,N),'float32');b[:a.shape[0],:a.shape[1]]=a;out.append(cv.dft(b))
    return out
class Map:
    """A field from above as features, prepared for the search at 1 and 2 cells per tile."""
    def __init__(s,mean,have,size=None,share=.5):
        s.f={};s.size=size;s.share=share;s.rim=None          # share: how much of a view must lie on the known part of the map
        s.tint=cv.blur(mean[...,1:]*have[...,None],(3,3))/np.maximum(cv.blur(have,(3,3)),.3)[...,None];s.have=have
        for q in (2,1):a,w=(mean,have) if q==2 else _half(mean,have);a=a*w[...,None];s.f[q]=_spectra([w,a[...,0],a[...,1],a[...,2],(a*a).sum(-1)],SIDE*q)
class Shot:
    """One view, prepared for the search: turned every way once and used for all maps."""
    def __init__(s,t,ok,turns):s.q={2:(t,ok),1:_half(t,ok)};s.kept={};s.turns=turns
    def at(s,q,k):
        if (q,k) not in s.kept:t,ok=s.q[q];a,o=spin(t,-k),spin(ok,-k);o=(o>.9).astype('float32');a=a*o[...,None];s.kept[q,k]=_spectra([o,a[...,0],a[...,1],a[...,2],(a*a).sum(-1)],SIDE*q),float(o.sum())
        return s.kept[q,k]
def _search(m,shot,q,k):
    """Correlation of a view with a map at every place, -1 where too little of the map is known."""
    A=m.f[q];T,n=shot.at(q,k);mul=lambda a,b:cv.mulSpectrums(a,b,0,conjB=True);back=lambda f:cv.dft(f,flags=cv.DFT_INVERSE|cv.DFT_REAL_OUTPUT|cv.DFT_SCALE);e=(SIDE-2*R)*q
    c=np.maximum(back(mul(A[0],T[0])),1);num=back(mul(A[1],T[1])+mul(A[2],T[2])+mul(A[3],T[3]));d1,d2=back(mul(A[4],T[0])),back(mul(A[0],T[4]))
    for i in (1,2,3):a,b=back(mul(A[i],T[0])),back(mul(A[0],T[i]));num-=a*b/c;d1-=a*a/c;d2-=b*b/c
    g=num/np.sqrt(np.maximum(d1,1e-3*c)*np.maximum(d2,1e-3*c));g[c<m.share*n]=-1;return g[:e,:e]
def _facts(m,shot,b):
    """More evidence for one answer (fit, right, bottom, turn): how far its colours are from the map's there, and how many tiles outside of the flower bed it puts the player."""
    _v,right,bottom,k=b;t,ok=shot.q[2];o=spin(ok,-k)>.9;a=cv.blur(spin(t,-k)[...,1:],(3,3));y,x=round((SIDE/2-R-bottom)*2),round((SIDE/2-R-right)*2);n=4*R;z=slice(max(0,y),max(0,y)+n),slice(max(0,x),max(0,x)+n);c=m.tint[z];o=o[:c.shape[0],:c.shape[1]]&(m.have[z]>0);d=float(np.abs(a[:c.shape[0],:c.shape[1]][o]-c[o]).mean()) if o.sum()>200 else 2.
    w,h=m.size if m.size is not None else (99.,99.);return d,math.hypot(max(0.,-right,right-w),max(0.,-bottom,bottom-h))
def _tops(g,q,k,count=2):
    out=[];g=g.copy()
    for _ in range(count):
        y,x=np.unravel_index(g.argmax(),g.shape);v=float(g[y,x])
        if v<=-1:break
        def fine(r,i):
            if not 0<i<len(r)-1 or min(r[i-1],r[i+1])<=-1:return 0.
            d=r[i-1]-2*r[i]+r[i+1];return float(.5*(r[i-1]-r[i+1])/d) if d<0 else 0.
        out.append((v,SIDE/2-R-(x+fine(g[y],x))/q,SIDE/2-R-(y+fine(g[:,x],y))/q,k));z=3*q;g[max(0,y-z):y+z+1,max(0,x-z):x+z+1]=-1
    return out
RIMS={'mountaintop':.4}          # where red and blue flowers mix, every server lays them out differently: these fields get a second map of what lies around the bed. How much of a view that must cover
def rim(d,k):
    w,h=map(float,d[k+'_size']);y,x=np.mgrid[:2*SIDE,:2*SIDE];right,bottom=(SIDE-x-.5)/2,(SIDE-y-.5)/2;out=(right<.7)|(right>w-.7)|(bottom<.7)|(bottom>h-.7)
    return Map(d[k+'_mean'].astype('float32')/32,((d[k+'_seen']>=2)&out).astype('float32'),(w,h),RIMS[k])
_maps=None;MAPS={}
def load():
    """The built-in maps, prepared when they are first needed."""
    global _maps
    with _lock:
        if _maps is not None:return _maps
        d=np.load(_home/'structure.npz');out={}
        for k in ALL:
            if k+'_mean' in d:out[k]=Map(d[k+'_mean'].astype('float32')/32,(d[k+'_seen']>=2).astype('float32'),tuple(map(float,d[k+'_size'])))
        for k in RIMS:
            if k in out:out[k].rim=rim(d,k)
        _maps=out
    return _maps
def _describe():
    f=_home/'structure.npz'
    if f.exists():
        with np.load(f) as d:
            for k in ALL:
                if k+'_mean' in d:MAPS[k]=f"Made from {int(d[k+'_views'])} views, {int(d[k+'_films'])} recordings."+('' if k=='pinetree' or (_home/f'field_{k}.npz').exists() else ' It is recognised, but there is no route to it yet.')
_describe()
CAL=dict(pick=(12.,-1.5,-.15),w=(1.,1.,3.,1.),b=-3.,high=.95,medium=.6)          # how fit, colour and place outside the bed rank the fields, and how the best one's score, its lead, its lead over the next place and the visible share make a confidence. The visible share turned out to say nothing. Measured by evalnew.py
if (_home/'confidence.json').exists():CAL.update(json.loads((_home/'confidence.json').read_text(encoding='utf8')))
def rank(im,turns=range(8),own=(),maps=None,only=None,zoom=1.):
    """Candidates as [fit, name, right, bottom, turn, lead over the next place in the same field, colour difference, tiles outside the bed], and the share of the ground in view."""
    t,ok=features(im,zoom);n=float(ok.sum());full=float(_ok[2].sum())
    if n<500 or float(np.abs(t[...,0]).sum()/n)<.12:return [],n/full          # nothing to see: black, a menu, plain colour
    shot=Shot(t,ok,turns);pool=[(k,v,False) for k,m in (load() if maps is None else maps).items() if not only or k in only for v in (m,m.rim) if v]+[(k,m,True) for k,m in own if not only or k in only];rough=[]
    for i,(k,m,_) in enumerate(pool):
        for turn in turns:
            z=_tops(_search(m,shot,1,turn),1,turn,1)
            if z:rough.append((z[0][0],i,turn))
    rough.sort(reverse=True);out={};tried=collections.Counter()
    for v,i,turn in rough:          # the likeliest maps once more, at twice the detail
        mine=pool[i][2]
        if tried[i]==3 or i not in tried and sum(pool[n][2]==mine for n in tried)>=(4 if mine else 5):continue
        tried[i]+=1;out.setdefault(i,[]).extend(_tops(_search(pool[i][1],shot,2,turn),2,turn))
    rows={}
    for i,z in out.items():
        if not z:continue
        k,m,mine=pool[i];z.sort(reverse=True);b=z[0];other=next((q[0] for q in z[1:] if math.dist(q[1:3],b[1:3])>3 or q[3]!=b[3]),0.);tint,off=_facts(m,shot,b);rows.setdefault((k,mine),[]).append([b[0],k,*(b[1:] if not mine else (None,None,b[3])),b[0]-other,tint,0. if mine else off])
    best=[]
    for k in {k for k,_ in rows}:          # an own view says which field this is, but not where in it: the place only ever comes from the built-in map
        a=max(rows.get((k,False),[]),default=None,key=lambda q:q[0]);b=max(rows.get((k,True),[]),default=None,key=lambda q:q[0])
        if a and b and b[0]>a[0]:a=[b[0],k,*(a[2:5] if a[0]>.5 and a[7]<3 else (None,None,a[4])),max(a[5],b[5]),min(a[6],b[6]),0. if a[0]<=.5 else a[7]]
        best.append(a or b)
    return best,n/full
def order(rows,cal=None):
    """The candidates with their scores, best first."""
    w=(cal or CAL)['pick'];return sorted(((w[0]*q[0]+w[1]*q[6]+w[2]*min(q[7],12.),q) for q in rows),key=lambda v:-v[0])
def evidence(ranked,seen):
    if not ranked:return (0.,0.,0.,seen)
    s,q=ranked[0];return (s,min(8.,s-ranked[1][0]) if len(ranked)>1 else 8.,q[5],seen)
def confidence(ranked,seen,cal=None):
    cal=cal or CAL
    return float(1/(1+math.exp(-max(-30,min(30,sum(w*v for w,v in zip(cal['w'],evidence(ranked,seen)))+cal['b']))))) if ranked else 0.
def level(p):return 'high' if p>=CAL['high'] else 'medium' if p>=CAL['medium'] else 'low' if p>=.15 else 'none'
def near(im,name,right,bottom,reach=3.):
    """The place in a known field, facing north, searched around where it should be: (fit, right, bottom), or None when the view does not fit there or fits better elsewhere."""
    m=load().get(name);t,ok=features(im);n=float(ok.sum())
    if m is None or n<500 or float(np.abs(t[...,0]).sum()/n)<.12:return None
    shot=Shot(t,ok,(0,));c=(SIDE/2-R-bottom)*2,(SIDE/2-R-right)*2
    for a,least in ((m,.5),(m.rim,.35)):
        if a is None:continue
        g=_search(a,shot,2,0);top=float(g.max());y,x=np.ogrid[:g.shape[0],:g.shape[1]];g[(y-c[0])**2+(x-c[1])**2>(2*reach)**2]=-1;b=_tops(g,2,0,1)
        if b and b[0][0]>least and b[0][0]>top-.05:return b[0][:3]
    return None
def identify(im,turns=range(8),own=(),only=None,zoom=1.):
    """The best answer for one 640x360 view, with its confidence and the reasons for it. zoom: how many times closer the camera is than zoomed all the way out."""
    t0=time.perf_counter()
    rows,seen=rank(im,turns,own,only=only,zoom=zoom)
    ms=(time.perf_counter()-t0)*1e3;z=order(rows);p=confidence(z,seen)
    if not z:return Look(None,0.,'none',0.,0.,0,[],['Dark or plain: a loading screen or menu?' if float(im.std())<14 else 'Something covers the ground','Zoom all the way out and look straight down'],ms,0.,0.)
    fit,k,right,bottom,turn,lead,tint,out=z[0][1];p=min(p,.99);rest=1-p;q=[math.exp(max(-20.,v-z[0][0])) for v,_ in z[1:]]
    why=[f'Fits its map: {max(0,fit)*100:.0f}%',(f'{title(z[1][1][1])}: {max(0,z[1][1][0])*100:.0f}%'+(', but outside its bed' if z[1][1][7]>3 and out<3 else '')) if len(z)>1 else 'No other field came close','Colours '+('right' if tint<.45 else 'nearly right' if tint<.8 else 'off'),'Known from your own view, place unknown' if right is None else f'{right:.0f} tiles from the east, {bottom:.0f} from the south edge']
    if p<CAL['medium']:why.append('Zoom all the way out and look straight down')
    return Look(k,p,level(p),right,bottom,turn,[(r[1],rest*v/sum(q)) for v,(_s,r) in zip(q,z[1:])],why,ms,fit,lead)
class Memory:
    """Several looks in a row. Pictures from one spot resemble each other, so they are averaged, with one bonus when at least two agree: from a steady 80% on that makes a sure answer (measured: 3 of 971 fields wrong, 5 of 638 other places taken for a field), and a doubtful one never becomes sure by being repeated. Looks that contradict each other cancel out."""
    AGREE=1.56
    def __init__(s,keep=6.):s.keep=keep;s.rows=[]
    def add(s,look,now=None):
        now=time.monotonic() if now is None else now;s.rows=[q for q in s.rows if now-q[0]<s.keep]+[(now,look)];odds=collections.defaultdict(list)
        for _,q in s.rows:
            if q.field:v=max(.02,min(.995,q.sure));odds[q.field].append(math.log(v/(1-v)))
        if not odds:return look._replace(sure=0.,level='none')
        score={k:sum(v)/len(v)+(s.AGREE if len(v)>1 else 0) for k,v in odds.items()};k=max(score,key=score.get);top=score[k]-max([v for n,v in score.items() if n!=k and v>0],default=0.);p=min(.99,1/(1+math.exp(-max(-30,min(30,top)))))
        last=next(q for _,q in reversed(s.rows) if q.field==k);agree=sum(q.field==k for _,q in s.rows);return last._replace(sure=p,level=level(p),why=last.why[:4]+[f'{agree} of the last {len(s.rows)} pictures say so' if len(s.rows)>1 else 'Seen in one picture so far'])
    def clear(s):s.rows=[]
class References:
    """Views the user has saved, one folder per place. Each works like a small map of its own."""
    def __init__(s,home):s.home=home;s.maps=None;s.names=None;s.n=0          # n counts the changes: the window makes them while the macro may be reading
    def files(s):
        q=s.names
        if q is None:q=s.names={k:sorted((s.home/k).glob('*.jpg')) for k in ALL if (s.home/k).is_dir()}
        return q
    def of(s,k):return s.files().get(k,[])
    def count(s,k):return len(s.of(k))
    def add(s,k,im):
        """im is the whole game picture. Says what happened."""
        import pinerun;small=cv.resize(pinerun.cut(im),(640,360),interpolation=cv.INTER_AREA);t,ok=features(small)
        if float(np.abs(t[...,0]).sum()/max(1,ok.sum()))<.12:return 'Nothing to recognise here. Close menus.'
        if s.count(k)>=24:return '24 views already. Remove one first.'
        try:
            (s.home/k).mkdir(parents=True,exist_ok=True);f=s.home/k/f"{time.time_ns()//10**6}.jpg";Image.fromarray(small).save(f,quality=92)
        except OSError as ex:return f'Not saved: {ex}'
        s.n+=1;s.names=s.maps=None;return f'Saved as view {s.count(k)}.'
    def remove(s,f):
        if f in [q for v in s.files().values() for q in v]:f.unlink(missing_ok=True)
        s.n+=1;s.names=s.maps=None
    def thumb(s,f):
        try:return Image.open(f).convert('RGB').resize((134,76),Image.Resampling.LANCZOS)
        except Exception:return Image.new('RGB',(134,76))          # a foreign or broken file
    def pool(s):
        """[(place, Map)] of all own views, for rank()."""
        have=s.maps
        if have is None:
            out=[];n=s.n
            for k,v in list(s.files().items()):
                for f in v:
                    try:im=np.asarray(Image.open(f).convert('RGB'))
                    except Exception:continue          # a foreign or broken file must not end a run
                    if im.shape==(360,640,3):t,ok=features(im);N=2*SIDE;h=N//2-2*R;a=np.zeros((N,N,3),'float32');w=np.zeros((N,N),'float32');a[h:h+4*R,h:h+4*R]=t;w[h:h+4*R,h:h+4*R]=ok;out.append((k,Map(a,w)))
            have=out
            if n==s.n:s.maps=out
        return have
def picture(k):
    """The built-in map as the recognition sees it, for the library."""
    with np.load(_home/'structure.npz') as d:a=d[k+'_mean'].astype('float32')/32;have=d[k+'_seen']>=2
    y,x=np.nonzero(have);z=slice(y.min(),y.max()+1),slice(x.min(),x.max()+1);a,have=a[z],have[z];L,r,b=118+34*a[...,0],a[...,1]*30,a[...,2]*30;im=np.stack([L+r-b/2,L-r-b/2,L+b],-1).clip(0,255);im[~have]=(26,22,16);im=Image.fromarray(im.astype('uint8'));f=min(210/im.width,400/im.height);return im.resize((round(im.width*f),round(im.height*f)),Image.Resampling.LANCZOS)
