"""The eye behind the AI Vision page: looks at the game on its own thread, never at the macro's expense, and shows what is recognised and why."""
import collections,ctypes as c,threading,time
from ctypes import wintypes as w
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
import creature,fields,screen
# fps: pictures a second of the window; every: seconds between two looks of this page; beat: least seconds for one round of the macro's gathering; threads: processor threads for vision
MODES={'Low':dict(name='Low performance',info='For slower laptops. Fewer looks, simpler motion.',fps=12,every=3.,beat=.33,threads=1),
 'Balanced':dict(name='Balanced',info='Reacts quickly and leaves the game its room.',fps=24,every=1.2,beat=.2,threads=2),
 'High':dict(name='High accuracy',info='Looks as often as it can. For fast computers.',fps=30,every=.5,beat=0.,threads=4)}
View=collections.namedtuple('View','im raw look items bag ms every source note',defaults=(None,None,None,None,None,0.,0.,'',''))
GOLD,GREEN,TEAL=(245,190,60),(92,200,120),(98,200,207)
RED,ORANGE,SAFE,BLUE=(240,84,80),(255,166,77),(120,240,160),(120,205,250)
def _font(size):
    try:return ImageFont.truetype('seguisb.ttf',size)
    except OSError:return ImageFont.load_default(size)
def objects(im):
    """Large things on the ground of a 640x360 view as [(name, left, top, right, bottom)], told by colour and size alone."""
    h,s,v=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV));light=max(.45,float(np.percentile(v,92))/255);v=v/light;grass=((h>38)&(h<88)&(s>70)&(v>70)).astype('uint8');fine=cv.blur(np.abs(cv.Laplacian(grass.astype('float32'),cv.CV_32F)),(15,15));share=cv.blur(grass.astype('float32'),(15,15))
    masks=[('flower field',((share>.28)&(fine>.28)).astype('uint8'),9000,1),('tree',((h>35)&(h<95)&(s>60)&(v<=135)&(v>12)&(fine<.22)&(share>.0)).astype('uint8'),700,4),('red structure',(((h<7)|(h>172))&(s>140)&(v>80)).astype('uint8'),900,3),('blue structure',((h>100)&(h<126)&(s>130)&(v>70)).astype('uint8'),900,3),('yellow structure',((h>14)&(h<31)&(s>150)&(v>70)).astype('uint8'),900,3),('white surface',((s<38)&(v>232)).astype('uint8'),900,3)]
    out=[]
    for name,m,least,most in masks:
        m[:30]=0;m[322:]=0;m[:,592:][140:218]=0;m[:44,:125]=0;m=cv.morphologyEx(cv.morphologyEx(m,cv.MORPH_OPEN,np.ones((3,3),'uint8')),cv.MORPH_CLOSE,np.ones((9,9),'uint8'));_,_l,st,_c=cv.connectedComponentsWithStats(m)
        for x,y,a,b,n in sorted(st[1:].tolist(),key=lambda q:-q[4])[:most]:
            if n>=least and a>14 and b>14 and n>.28*a*b:out.append((name,x,y,x+a,y+b))
    bed=next((q[1:] for q in out if q[0]=='flower field'),None)
    return [('gathered flowers',*q[1:]) if bed and q[0]=='white surface' and bed[0]<(q[1]+q[3])/2<bed[2] and bed[1]<(q[2]+q[4])/2<bed[3] else q for q in out]
def paint(im,look,things,items,size=(576,324)):
    """The view with a labelled box around everything recognised."""
    p=Image.fromarray(im).resize(size,Image.Resampling.BILINEAR);d=ImageDraw.Draw(p);f=_font(11);k=size[0]/640
    def box(name,q,color):
        a=[v*k for v in q];d.rectangle(a,outline=color,width=2);n=d.textlength(name,font=f);y=max(0,a[1]-15);d.rectangle((a[0],y,a[0]+n+8,y+15),fill=color);d.text((a[0]+4,y),name,fill=(18,14,6),font=f)
    for name,*q in things:
        if name=='flower field':box(fields.title(look.field) if look and look.level in('high','medium') else name,q,GREEN)
        else:box(name,q,RED if name in creature.KINDS or name=='creature' else GOLD)
    for x,y,name in items or ():r=9;box(name,(x-r,y-r,x+r,y+r),TEAL)
    return p
def dashed(d,pts,color,width=2,on=7,off=5):
    """A line through these points in dashes of the same length."""
    left,draw=on,True
    for (x,y),(X,Y) in zip(pts,pts[1:]):
        n=((X-x)**2+(Y-y)**2)**.5;at=0.
        while n-at>1e-6:
            k=min(left,n-at)
            if draw:d.line((x+(X-x)*at/n,y+(Y-y)*at/n,x+(X-x)*(at+k)/n,y+(Y-y)*(at+k)/n),fill=color,width=width)
            at+=k;left-=k
            if left<1e-6:draw=not draw;left=on if draw else off
def threats(p,sight):
    """The creatures of a run on top of the view: a full red box for what is seen, dashes for everything that is only worked out."""
    import pinerun as g
    a,b=p.size;k=a/640;w_=sight.get('wide',1);r0,q0=sight['spot'];o=Image.new('RGBA',p.size);d=ImageDraw.Draw(o);f=_font(11)
    def at(q,high=0.):
        e,n=r0-q[0],q[1]-q0;z=n+g.ME;t=max(.5,(g.HEIGHT-high)*g.SIN+z*g.COS);return a/2+k*g.F*e/t/w_,b/2-k*g.F*(z*g.SIN-(g.HEIGHT-high)*g.COS)/t/w_,k*g.F/t/w_
    def label(x,y,text,color):
        n=d.textlength(text,font=f);x=max(0,min(a-n-8,x));y=max(0,min(b-15,y));d.rectangle((x,y,x+n+8,y+15),fill=color);d.text((x+4,y),text,fill=(18,14,6),font=f)
    for c_ in sight.get('creatures') or ():
        q=c_['at'];ring=[at((q[0]+c_['reach']*np.cos(v),q[1]+c_['reach']*np.sin(v)))[:2] for v in np.linspace(0,2*np.pi,49)];d.polygon(ring,fill=(*ORANGE,46));dashed(d,ring,(*ORANGE,255));dashed(d,[at(v)[:2] for v in c_['path']],(*ORANGE,255),3,4,4)
        x,y,m=at(q,c_['high']*.6);m*=c_['body'];box=(x-m,y-m,x+m,y+m);name=f"{c_['name']} {c_['sure']*100:.0f}%"
        if c_['seen']:d.rectangle(box,outline=(*RED,255),width=2);label(x-m,y-m-15,name+(', about to strike' if c_['angry'] else ''),RED)
        else:dashed(d,[(x-m,y-m),(x+m,y-m),(x+m,y+m),(x-m,y+m),(x-m,y-m)],(*ORANGE,255));label(x-m,y-m-15,name+', out of sight',ORANGE)
    x,y,_=at((r0,q0));way=sight.get('escape')
    if way:
        pts=[(x,y)]+[at(v)[:2] for v in way];dashed(d,pts,(*SAFE,255),3,8,5);X,Y=pts[-1];d.ellipse((X-13,Y-13,X+13,Y+13),fill=(*SAFE,90),outline=(*SAFE,255),width=2);label(X-20,Y+16,'Safe spot',SAFE)
    d.ellipse((x-7,y-7,x+7,y+7),fill=(*BLUE,255),outline=(255,255,255,255),width=2)
    text,color={'clear':('No creatures',GREEN),'watching':('Watching',GOLD),'dodging':('Stepping aside',ORANGE)}[sight.get('guard','clear')];n=d.textlength(text,font=f);d.rounded_rectangle((a-n-26,24,a-10,42),9,fill=(18,24,28,215),outline=(*color,255));d.text((a-n-18,26),text,fill=color,font=f)
    if sight.get('creatures'):
        X=10
        for name,color in (('Seen',RED),('Estimated',ORANGE),('Safe way',SAFE),('You',BLUE)):d.rectangle((X,b-19,X+d.textlength(name,font=f)+20,b-4),fill=(18,24,28,215));d.ellipse((X+4,b-15,X+11,b-8),fill=color);d.text((X+15,b-19),name,fill=(235,235,235),font=f);X+=d.textlength(name,font=f)+22
    p.paste(o,(0,0),o);return p
class Eye(threading.Thread):
    """Works only while its event is set. During a run it uses the pictures the macro takes anyway."""
    def __init__(s,app,own):
        super().__init__(daemon=True);s.app,s.own=app,own;s.on=threading.Event();s.job=None;s.care=MODES['Balanced'];s.boxes=True;s.view=None;s.memory=fields.Memory();s.last=None;s.threads=None;s.dead=False;s.usage=(0.,0.,0.,0.);s.start()
    def end(s):s.dead=True;s.on.set()
    def grab(s):
        """(picture, where it came from) or (None, what is missing)."""
        j=s.job
        if j is not None and j.raw is not None and j.state.key!='paused':return j.raw,'the macro\'s own picture'
        m=s.app.available_players()
        if len(m)!=1:return None,'Bee Swarm is not open' if not m else 'Several Roblox windows are open'
        u=s.app.u;r,p=w.RECT(),w.POINT()
        if u.IsIconic(m[0]):return None,'The game is minimised'
        u.GetClientRect(m[0],c.byref(r));u.ClientToScreen(m[0],c.byref(p))
        if r.right<600:return None,'The game window is too small'
        return screen.grab(p.x,p.y,r.right,r.bottom),'its own look at the screen'
    def look(s):
        t=time.perf_counter();raw,source=s.grab()
        if raw is None:s.memory.clear();return View(note=source)
        import pinerun as p
        j=s.job
        if raw is s.last and s.view and s.view.im is not None:return s.view._replace(source='the macro\'s last picture',ms=0.,every=s.pause())          # nothing new: neither more certain nor to be worked out again
        s.last=raw
        if j is None and s.threads!=s.care['threads']:s.threads=s.care['threads'];cv.setNumThreads(s.threads)
        small=cv.resize(p.cut(raw),(640,360),interpolation=cv.INTER_AREA);k=s.memory.add(fields.identify(small if j is None else p.closer(small,j.wide),own=s.own.pool()));bag=None
        y=raw.shape[1]//2
        try:bag=p.bag(raw[:124,y+28:y+393])
        except (cv.error,IndexError,ValueError):pass          # a small window: no bar to read
        items=None;sight=j.sight if j else None
        if sight:
            a,b=640,360;items=[]
            for _i,r,z,kind in sight['items']:X,Y=p.screen(sight['spot'][0]-r,z-sight['spot'][1],a,b);w_=sight.get('wide',1);items.append((a/2+(X-a/2)/w_,b/2+(Y-b/2)/w_,kind))
        things=objects(small) if s.boxes else []
        if s.boxes and not sight:          # outside of a run nothing is followed, only seen
            v=creature.view(p.cut(raw))
            for q in creature.plates(v):
                e=creature.lettering(v,q);n=sorted((creature.named(e) if e is not None else {'':0.}).items(),key=lambda r:-r[1])[0];things.append((n[0] if n[1]>.35 else 'creature',(q.x-q.w*.7)/2,(q.y-q.w*.6)/2,(q.x+q.w*.7)/2,(q.y+q.w*.6)/2))
        pic=paint(small,k,things,items if s.boxes else ())
        if s.boxes and sight:pic=threats(pic,sight)
        return View(pic,raw,k,items if items is not None else None,bag,(time.perf_counter()-t)*1e3,s.pause(),source)
    def pause(s):
        """Seconds to the next look: fewer while nothing changes places."""
        stage=s.job.stage if s.job else '';return s.care['every']*(2.5 if stage=='honey' else 1.)
    def run(s):
        while True:
            s.on.wait()
            if s.dead:return
            t=time.monotonic()
            try:s.view=s.look()
            except Exception as ex:s.view=View(note=f'This look failed: {type(ex).__name__}')          # the page may never take the macro down
            end=t+max(s.pause(),time.monotonic()-t+.15)
            while time.monotonic()<end and s.on.is_set() and not s.dead:time.sleep(.05)
    def cost(s):
        """(share of one processor core in percent, memory in MB) of this program, over the time since the last call."""
        k=c.WinDLL('kernel32');me=k.GetCurrentProcess;me.restype=w.HANDLE;h=me();q=[w.FILETIME() for _ in range(4)];k.GetProcessTimes.argtypes=[w.HANDLE]+[c.c_void_p]*4
        if not k.GetProcessTimes(h,*[c.byref(v) for v in q]):return None
        used=sum((v.dwHighDateTime<<32|v.dwLowDateTime)*1e-7 for v in q[2:]);now=time.monotonic();at,was,share,mem=s.usage
        if now-at>=2:
            m=(c.c_size_t*10)();m[0]=80;f=k.K32GetProcessMemoryInfo;f.argtypes=[w.HANDLE,c.c_void_p,w.DWORD];ok=f(h,c.byref(m),80);share=100*(used-was)/(now-at) if at else 0.;mem=m[2]/2**20 if ok else mem;s.usage=(now,used,share,mem)          # third field: the working set
        return share,mem
