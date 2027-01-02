"""The hourly report: reads the honey counter off the screen, keeps samples of the run and draws them as one picture."""
import ctypes as c,io,math,re,time
from ctypes import wintypes as w
from pathlib import Path
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
import screen
BOX=(-245,18,-15,66)          # the honey counter, in pixels from the middle of the game's top edge
_file=Path(__file__).resolve().parent/'digits.npz'
_shapes=np.load(_file)['shapes'] if _file.exists() else None
def glyphs(im):
    """Digits and commas of the counter from left to right: [(x, is comma, 14x10 picture)]. The rate behind it is smaller text after a gap."""
    a=im.astype('int16');m=((a[...,0]>170)&(a[...,1]>150)&(a[...,0]-a[...,2]>25)).astype('uint8');n,lab,st,_=cv.connectedComponentsWithStats(m,connectivity=8)
    parts=sorted(tuple(int(v) for v in st[i]) for i in range(1,n) if st[i][4]>=8)
    tall=[q for q in parts if q[3]>=11 and q[3]>q[2]]
    if not tall:return []
    top,h=max(((q[1],q[3]) for q in tall),key=lambda k:sum(abs(q[1]-k[0])<2 and abs(q[3]-k[1])<2 for q in tall));out=[];end=None
    for x,y,w,hh,_n in parts:
        digit=abs(y-top)<2 and abs(hh-h)<2;comma=top+h*.6<y<top+h and y+hh>top+h and w<h*.5
        if not digit and not comma:continue
        if end is not None and x-end>h*.8:break
        end=x+w;pic=np.zeros((14,10),'float32')
        if digit:k=min(10,max(1,round(w*14/hh)));pic[:,(10-k)//2:(10-k)//2+k]=cv.resize(m[y:y+hh,x:x+w].astype('float32'),(k,14),interpolation=cv.INTER_AREA)
        out.append((x,comma,pic))
    return out
def honey(im):
    """The honey total in a picture of BOX, or None when it cannot be read for certain."""
    text=''
    for _x,comma,pic in glyphs(im):
        if comma:text+=',';continue
        d=np.abs(_shapes-pic).mean((1,2));k=d.argsort()
        if d[k[0]]>.2 or d[k[1]]-d[k[0]]<.02:return None
        text+=str(k[0])
    return int(text.replace(',','')) if re.fullmatch(r'\d{1,3}(,\d{3})*',text) else None
def read(h):
    """The honey total shown in the game window h right now, or None."""
    q=screen.client(h)
    if not q or q[2]<600:return None
    x,y,a,_b,z=q;w,h=BOX[2]-BOX[0],BOX[3]-BOX[1];im=screen.grab(x+round((a//2+BOX[0])*z),y+round(BOX[1]*z),round(w*z),round(h*z));v=honey(im)
    return v if z==1 or v==honey(cv.resize(im,(w,h),interpolation=cv.INTER_AREA)) else None          # larger digits are read in two sizes: a wrong number would spoil the statistics
def short(v):
    for size,name in ((1e15,'Qd'),(1e12,'T'),(1e9,'B'),(1e6,'M'),(1e3,'K')):
        if abs(v)>=size:v/=size;return f'{v:.{3 if abs(v)<10 else 2 if abs(v)<100 else 1}f}'.rstrip('0').rstrip('.')+name
    return f'{v:.0f}'
def spell(s):s=int(s);return f'{s//3600}h {s//60%60}m' if s>=3600 else f'{s//60}m {s%60}s'
KIND=lambda stage:{'field':'Gathering','honey':'Converting'}.get(stage,'Travelling')
class Stats:
    """Samples of one run: [time, honey, backpack 0-1, activity, tokens, trips]. Honey only ever counts up here; spending it does not lower what was earned."""
    def __init__(s):s.rows=[];s.first=s.honey=s.odd=None;s.earned=0
    def add(s,now,honey,job):
        if honey is not None:
            if s.honey is None:s.honey=s.first=honey
            elif s.honey<=honey<s.honey*1.2+1e6:s.earned+=honey-s.honey;s.honey,s.odd=honey,None
            elif s.odd is not None and s.odd<=honey<s.odd*1.01+1e6:s.earned+=honey-s.odd;s.honey,s.odd=honey,None          # a sudden jump must show up twice, one bad reading does not count
            else:s.odd=honey
        s.rows.append((now,s.earned,job.level,KIND(job.stage),job.tokens,job.cycles))
    def span(s,a,b):
        """Totals between two times."""
        q=[r for r in s.rows if a<=r[0]<=b]
        if len(q)<2:return None
        act=dict(Gathering=0.,Converting=0.,Travelling=0.)
        for x,y in zip(q,q[1:]):act[x[3]]+=min(60,y[0]-x[0])
        return dict(earned=q[-1][1]-q[0][1],act=act,tokens=q[-1][4]-q[0][4],trips=q[-1][5]-q[0][5],secs=q[-1][0]-q[0][0],rows=q)
BACK,PANEL,LINE,INK,DIM='#111110','#1a1a19','#383835','#ffffff','#a8a69d'
COLOR=dict(Gathering='#199e70',Converting='#c98500',Travelling='#3987e5')          # checked for colour blindness on PANEL
def _font(size,bold=False):
    try:return ImageFont.truetype('seguisb.ttf' if bold else 'segoeui.ttf',size)
    except OSError:return ImageFont.load_default(size)
def _nice(top):
    """A round axis end at or above top, split in 2 to 4 equal steps."""
    e=10**math.floor(math.log10(max(top,1)));return next((k*e,n) for k,n in ((1,2),(1.5,3),(2,2),(3,3),(4,4),(5,2),(6,3),(8,4),(10,2)) if k*e>=top)
def summary(st,a,b):
    """What the report says in words, as {title: [(label, value)]}."""
    q=st.span(a,b);old=st.span(a-3600,a) if a-st.rows[0][0]>=3500 else None;total=st.rows[-1][0]-st.rows[0][0];known=st.honey is not None
    change=f'{(q["earned"]/q["secs"])/(old["earned"]/old["secs"])*100-100:+.0f}%' if known and old and old['earned'] else 'first report'
    no='not readable';return q,{'This period':[('Honey earned',short(q['earned']) if known else no),('Honey per hour',short(q['earned']*3600/q['secs']) if known else no),('Change',change)],
        'Session':[('Current honey',short(st.honey) if known else no),('Session honey',short(st.earned) if known else no),('Duration',spell(total))],
        'Activity':[(k,spell(v)) for k,v in q['act'].items()],'Results':[('Honey trips',str(q['trips'])),('Tokens',str(q['tokens'])),('Tokens per minute',f'{q["tokens"]*60/q["secs"]:.1f}')]}
def draw(st,a,b,shift):
    """PNG of the samples from a to b. shift turns sample times into clock times."""
    q,words=summary(st,a,b);rows=q['rows'];a,b=rows[0][0],rows[-1][0];K=2;W,H=1400,1010;im=Image.new('RGB',(W*K,H*K),BACK);d=ImageDraw.Draw(im)
    box=lambda x,y,w,h:d.rounded_rectangle((x*K,y*K,(x+w)*K,(y+h)*K),10*K,fill=PANEL,outline=LINE,width=K)
    text=lambda x,y,t,size=15,color=INK,bold=False,anchor='la':d.text((x*K,y*K),t,fill=color,font=_font(size*K,bold),anchor=anchor)
    line=lambda pts,color,w=1:d.line([(x*K,y*K) for x,y in pts],fill=color,width=round(w*K),joint='curve')
    for i,(title,items) in enumerate(words.items()):
        x=16+i*344;box(x,16,336,128);text(x+18,28,title,14,DIM,True)
        for n,(k,v) in enumerate(items):
            y=56+n*27;dot=title=='Activity'
            if dot:d.ellipse(((x+18)*K,(y+5)*K,(x+30)*K,(y+17)*K),fill=COLOR[k])
            text(x+(38 if dot else 18),y,k,15,DIM);text(x+318,y,v,16,INK,True,'ra')
    L,R=96,W-40;X=lambda t:L+(t-a)/max(1,b-a)*(R-L)
    gap=next((g for g in (30,60,120,300,600,900,1800) if (b-a)/g<=8),3600);ticks=[t for t in range(math.ceil((a+shift)/gap)*gap,int(b+shift)+1,gap)]
    def panel(y,h,title,top,steps,label):
        box(16,y,W-32,h);text(34,y+12,title,15,INK,True);y0,y1=y+h-34,y+48;Y=lambda v:y0-(y0-y1)*min(1,v/top)
        for n in range(steps+1):v=top*n/steps;line([(L,Y(v)),(R,Y(v))],LINE);text(L-10,Y(v),label(v),12,DIM,anchor='rm')
        for t in ticks:line([(X(t-shift),y0),(X(t-shift),y0+5)],LINE);text(X(t-shift),y0+9,time.strftime('%H:%M' if gap>=60 else '%H:%M:%S',time.localtime(t)),12,DIM,anchor='ma')
        return Y,y0,y1
    # honey per second, in the colour of what the macro was doing
    size=max(6.,(b-a)/150);n=max(1,math.ceil((b-a)/size));t=np.array([r[0] for r in rows]);total=np.array([r[1] for r in rows],float);cut=np.linspace(a,b,n+1);got=np.diff(np.interp(cut,t,total))/np.maximum(np.diff(cut),.1);mid=(cut[1:]+cut[:-1])/2
    what=[rows[min(len(rows)-1,int(np.searchsorted(t,m)))][3] for m in mid];top,steps=_nice(got.max());Y,y0,y1=panel(156,290,'Honey per second' if st.honey is not None else 'Honey per second (the counter could not be read)',top,steps,short)
    x=R
    for k in reversed(COLOR):
        x-=d.textlength(k,font=_font(13*K))/K;text(x,169,k,13,DIM);x-=20;d.ellipse((x*K,172*K,(x+12)*K,184*K),fill=COLOR[k]);x-=20
    pts=[(X(m),Y(v)) for m,v in zip(mid,got)]
    for i in range(n-1):
        c=COLOR[what[i+1]];(x0,v0),(x1,v1)=pts[i:i+2];wash=tuple(round(int(PANEL[j:j+2],16)*.65+int(c[j:j+2],16)*.35) for j in (1,3,5))
        d.polygon([(x0*K,y0*K),(x0*K,v0*K),(x1*K,v1*K),(x1*K,y0*K)],fill=wash)
    for i in range(n-1):line(pts[i:i+2],COLOR[what[i+1]],2)
    # backpack: filled from green (empty) to red (full)
    Y,y0,y1=panel(458,220,'Backpack',1,2,lambda v:f'{v*100:.0f}%');mask=Image.new('L',im.size,0);md=ImageDraw.Draw(mask);edge=[(X(r[0])*K,Y(r[2])*K) for r in rows];md.polygon([(edge[0][0],y0*K)]+edge+[(edge[-1][0],y0*K)],fill=115);md.line(edge,fill=255,width=2*K,joint='curve')
    f=np.clip((y0*K-np.arange(H*K))/((y0-y1)*K),0,1)[:,None];ramp=np.array([25,158,112])*(1-f)+np.array([227,73,72])*f;im.paste(Image.fromarray(np.repeat(ramp[:,None],W*K,1).astype('uint8')),(0,0),mask)
    # tokens in equal steps of time
    size=next(g for g in (30,60,120,300,600,3600) if (b-a)/g<=62 or g==3600);n=max(1,math.ceil((b-a)/size));cut=a+size*np.arange(n+1);count=np.diff(np.interp(cut,t,[r[4] for r in rows]));top,steps=_nice(max(4,count.max()))
    Y,y0,y1=panel(690,200,'Tokens per '+{30:'30 seconds',60:'minute'}.get(size,f'{size//60} minutes'),top,steps,lambda v:f'{v:g}')
    for i,v in enumerate(count):
        x0,x1=X(cut[i]),min(R,X(cut[i+1]));w=min(24,x1-x0-2)
        if v>=.5 and w>0:c=(x0+x1)/2;r=min(4,w/2,y0-Y(v));d.rounded_rectangle(((c-w/2)*K,Y(v)*K,(c+w/2)*K,y0*K),r*K,fill='#9085e9',corners=(True,True,False,False))
    # activity over time
    box(16,902,W-32,72);text(34,914,'Activity',15,INK,True);i=0
    while i<len(rows)-1:
        j=i
        while j<len(rows)-1 and rows[j][3]==rows[i][3]:j+=1
        x0,x1=X(rows[i][0]),X(rows[j][0]);d.rectangle((x0*K,942*K,max(x0+1,x1-2)*K,960*K),fill=COLOR[rows[i][3]]);i=j
    when=lambda v,f:time.strftime(f,time.localtime(v+shift));text(18,984,'Amber Trail',13,DIM);text(W-18,984,f'{when(a,"%d %B %Y, %H:%M")} to {when(b,"%H:%M")}',13,DIM,anchor='ra')
    out=io.BytesIO();im.resize((W,H),Image.Resampling.LANCZOS).save(out,'PNG',optimize=False);return out.getvalue()
