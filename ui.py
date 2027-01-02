"""Amber Trail window. Everything is drawn on one canvas from antialiased pieces, so themes and slot shapes apply everywhere."""
import ctypes as c,json,math,os,queue,re,threading,time,tkinter as tk,shutil,traceback,webbrowser
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageTk
import beesmas,board,bot,comb,console,dock,fields,flight,history,hotbar,hourly,patterns,quests,report,screen,skin,sound,states,tokenbook,vision
from report import clock
from tkinter import filedialog,simpledialog
VERSION='6.5.0'
W,H=960,640
THEMES={
 'Honey':dict(bg='#100e0a',panel='#1a1610',line='#3b301b',text='#f7edd8',dim='#ab9a78',accent='#f5b21c',on='#241700',second='#62c8cf'),
 'Pine':dict(bg='#0e1f1b',panel='#162c26',line='#26453c',text='#eaf5ee',dim='#8fb0a3',accent='#86e08a',on='#0c1f14',second='#7aa5ff'),
 'Honeycomb':dict(bg='#1f170d',panel='#2d2214',line='#49371f',text='#fbf0da',dim='#bfa67e',accent='#ffb938',on='#2a1a00',second='#8ed6a6'),
 'Midnight':dict(bg='#0d111b',panel='#161d2c',line='#28334a',text='#edf1fa',dim='#8d9bb8',accent='#7fa8ff',on='#0b1430',second='#ffc46b'),
 'Gumdrop':dict(bg='#1c1330',panel='#291d45',line='#41306a',text='#f6effd',dim='#ab9acb',accent='#ff86d3',on='#38092a',second='#6fe9c4'),
 'Snowfield':dict(bg='#e9f0f5',panel='#ffffff',line='#d2dee7',text='#182733',dim='#5c7385',accent='#1f78d6',on='#ffffff',second='#0f8f6c'),
 'Blossom':dict(bg='#f8ecef',panel='#ffffff',line='#ecd3da',text='#33202a',dim='#866874',accent='#cf3f72',on='#ffffff',second='#3d7f5d'),
}
SHAPES=['Rounded','Hexagon','Circle']
MODES=[('off','Off'),('arrive','On arrival'),('field','In the field'),('hive','At the hive')]
STAGES=[('hive','Hive'),('cannon','Cannon'),('field','Pine Tree'),('home','Walk home'),('honey','Make honey')]
KINDS=['Token Link','Boost','Focus','Haste','Baby Love','Melody','Inspire','Item','Mark','Bomb','Scratch','Rage','Festive','Honey','Other']          # the same names as in pinerun, which loads too slowly for the window
NOTE={'Token Link':'Collects every token around you','Boost':'Red, blue and white boosts','Item':'Treats, berries, tickets, jelly and more','Mark':'Precise and Pollen Marks','Bomb':'Buzz Bombs and their sync','Festive':'Beesmas gifts, blessings and marks','Other':'Everything it cannot name yet'}
GIVERS=[('polar','Polar Bear'),('brown','Brown Bear'),('black','Black Bear'),('spirit','Spirit Bear')]
RED,BLUE,WHITE='#e0483a','#3f7fe8','#f2f2ee'
PLACES=[('strawberry',(RED,)),('rose',(RED,)),('pepper',(RED,)),('pinetree',(BLUE,)),('blueflower',(BLUE,)),('cactus',(RED,BLUE)),('mountaintop',(RED,BLUE)),('sunflower',(WHITE,)),('dandelion',(WHITE,)),('spider',(WHITE,)),('pineapple',(WHITE,)),('pumpkin',(WHITE,))]          # the fields it can work in, with the colours of their flowers
AGAIN=('rose','pineapple')          # the flight often comes down beside these, then it flies again
WALKS=('pinetree','spider','strawberry','blueflower')          # reached without the glider
def short(k):return quests.NAMES[k].rsplit(' ',1)[0]
SIDE=176          # the bar with the pages, left of the canvas
PAGES=[('Run','Dashboard'),('Fields','Fields'),('Vision','AI Vision'),('Boosters','Boosters'),('Navigation','Navigation'),('Quests','Quests'),('Tokens','Tokens'),('Pattern','Pattern'),('Slots','Slots'),('Statistics','Statistics'),('Console','Console'),('Discord','Discord'),('Settings','Settings'),('Look','Look')]
CHIP={'reconnect':'bad','gather':'accent','convert':'accent','full':'accent','error':'bad','recover':'bad','paused':'second','locate':'second','verify':'second'}          # the colour of the state light
BAD='#e8604c'
def th(n):return f"{n}{'th' if 10<=n%100<=20 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th')}"
FAR={'free':None,'near':4,'line':0}
REACH=[('free','Free'),('near','Near the line'),('line','Line only')]
STEPS=[10,15,20,30,45,60,90,120,180,240,300,420,600,900,1200,1800,3600]
AWAY='Waiting: another window is in front.'
def span(s):return f'{s} s' if s<60 else f'{s//60} min' if s%60==0 else f'{s//60} min {s%60} s'
def rgb(h):return tuple(int(h[i:i+2],16) for i in (1,3,5))
def mix(a,b,t):a,b=rgb(a),rgb(b);return '#%02x%02x%02x'%tuple(round(x+(y-x)*t) for x,y in zip(a,b))
def outline(shape,w,h,m,r):
    if shape=='Hexagon':
        cx,cy,R=w/2,h/2,min(w,h)/2-m;return 'poly',[(cx+R*math.sin(math.pi*k/3),cy-R*math.cos(math.pi*k/3)) for k in range(6)]
    if shape=='Circle':R=min(w,h)/2-m;return 'ellipse',(w/2-R,h/2-R,w/2+R,h/2+R)
    return 'round',(m,m,w-m-1,h-m-1)
@lru_cache(1500)
def piece(shape,w,h,fill,edge,line,r,level=None,liquid=None):
    """One antialiased shape, drawn at 4x and scaled down. level fills it from the bottom with the liquid colour."""
    k=4;im=Image.new('RGBA',(w*k,h*k),(0,0,0,0));d=ImageDraw.Draw(im)
    def put(dr,m,color):
        kind,p=outline(shape,w*k,h*k,m*k,r*k)
        if kind=='poly':dr.polygon(p,fill=color)
        elif kind=='ellipse':dr.ellipse(p,fill=color)
        else:dr.rounded_rectangle(p,max(0,r-m)*k,fill=color)
    if edge:put(d,0,edge)
    put(d,line if edge else 0,fill)
    if level is not None:
        mask=Image.new('L',im.size,0);put(ImageDraw.Draw(mask),line+3,255);y=h*k*(1-level)*.94+h*k*.03
        wave=[(x,y+math.sin(x/(w*k)*math.pi*3)*2.2*k) for x in range(0,w*k+1,k)] if 0<level<1 else [(0,y),(w*k,y)]
        lay=Image.new('L',im.size,0);ImageDraw.Draw(lay).polygon(wave+[(w*k,h*k),(0,h*k)],fill=255)
        im.paste(Image.new('RGBA',im.size,rgb(liquid)+(255,)),(0,0),Image.fromarray(np.minimum(np.asarray(mask),np.asarray(lay))))
    return im.resize((w,h),Image.Resampling.LANCZOS)
NAV=39          # the height of a line in the bar with the pages
class Window(board.Board):
    H=H
    def __init__(s,root,app):
        s.r,s.a=root,app;s.tokens=Image.open(app.resources/'tokenpics.png').convert('RGBA');s.file=app.home/'run.json';s.cfg=dict(percent=95,speed=18.,repeat=True,theme='Honey',shape='Rounded',mode='Balanced',animate=True,volume=30,boxes=True,glider=True,pattern='Middle loop',reach='free',dodge=True,ranked=True,rejoin=True,back=True,window='auto',flight=True,dock=True,big=False,view=1.,boost='quest',discord=False,hook='',bot='',shots=True,overlay=True,markers=True,beesmas=False,quests=False,skip=[],givers=['polar','brown','black','spirit'],order=list(KINDS),unwanted=[],hive=None,field='pinetree',slots=[dict(when='off',every=60) for _ in range(7)])
        s.load();s.page='Run';s.pick=0;s.job=None;s.thread=None;s.stop=threading.Event();s.started=0;s.ended=0;s.pending=None;s.classic=None;s.rep=None;s.note='';s.log=console.Log();s.over=s.marks=s.game=None;s.back=0;s.shown=s.wanted=False
        s.events=queue.Queue();s.message='Some settings were damaged and are back to normal. Please check the Settings and Discord pages.' if s.damaged else 'Ready. Stand on your hive pad and press Start.';s.hot=None;s.keys={};s.ink=[];s.drawing=False;s.first=0;s.book={};s.areas=[];s.sig=None;s.focus=None
        s.cards=[s.card(i) for i in range(7)];s.side='Reports';s.tab='Order';s.leaf=None;s.faces=Image.open(app.resources/'tokenfaces.png').convert('RGB');s.todo=queue.Queue();s.bot=None;s.connect();s.logged=s.read_quests();s.top=0;s.reading=False
        root.title(f'Amber Trail {VERSION}');root.resizable(False,False)
        s.nav=tk.Canvas(root,width=SIDE,height=H,highlightthickness=0,bd=0);s.nav.pack(side='left');s.tabs=[];s.slide=None;s.navs=[]
        s.v=tk.Canvas(root,width=W,height=H,highlightthickness=0,bd=0,takefocus=1);s.v.pack(side='left');s.deck,s.foot,s.low=(board.Panel(tk.Canvas(root,highlightthickness=0,bd=0)) for _ in range(3));s.dock=dock.Dock(app.u);s.kept={};s.graphs={};s.t=THEMES[s.cfg['theme']]
        s.comb=comb.Comb(260,s.t['panel'],s.t['accent']);s.jar=ImageTk.PhotoImage(s.comb.frame(True));s.mark=None;s.view=None;s.paper=ImageTk.PhotoImage('RGB',(W,H));s.sheet=None;s.shown_view=None;s.library=False;s.ref=0;s.tab_set='General';s.session=None;s.was='idle';s.last=time.monotonic()
        s.sounds=sound.Sounds(app.home,s.cfg['volume']);s.past=history.History(app.home/'sessions.json');s.refs=fields.References(app.home/'views');s.eye=vision.Eye(app,s.refs);s.kept_at=0.;s.chosen=None
        s.nav.bind('<Motion>',lambda e:s.set_hot(s.hit_nav(e.y)));s.nav.bind('<Leave>',lambda e:s.set_hot(None));s.nav.bind('<Button-1>',lambda e:s.press(s.hit_nav(e.y)))
        s.v.bind('<Motion>',s.motion);s.v.bind('<Leave>',lambda e:s.set_hot(None));s.v.bind('<Button-1>',s.click);s.v.bind('<B1-Motion>',s.drag);s.v.bind('<ButtonRelease-1>',s.drop);s.v.bind('<MouseWheel>',s.wheel)
        for k in ('<Tab>','<Shift-Tab>'):s.v.bind(k,s.tab)
        for k in ('<Return>','<space>'):s.v.bind(k,lambda e:s.run_area(s.focus))
        for q in (s.deck,s.foot,s.low):
            q.v.bind('<Motion>',lambda e,q=q:s.set_hot(s.hit_in(q.areas,e.x,e.y)));q.v.bind('<Leave>',lambda e:s.set_hot(None));q.v.bind('<Button-1>',lambda e,q=q:s.press(s.hit_in(q.areas,e.x,e.y)))
        for k in ('<Motion>','<Button>','<Key>','<MouseWheel>'):root.bind_all(k,lambda e:setattr(s,'touched',time.monotonic()),add='+')
        root.protocol('WM_DELETE_WINDOW',s.close);s.v.focus_set()
        if s.cfg['dock']:s.enter()
        s.draw();s.tick();s.animate()
    # settings
    damaged=False
    def load(s):
        """Every value on its own: a damaged one costs only itself, and a file that cannot be read is kept aside before anything is written over it."""
        f=s.cfg
        try:
            d=json.loads(s.file.read_text(encoding='utf8'))
            if not isinstance(d,dict):raise ValueError
        except FileNotFoundError:return
        except (OSError,ValueError,RecursionError):
            s.damaged=True
            try:shutil.copyfile(s.file,s.file.with_name('run.bad.json'))
            except OSError:pass
            return
        def take(k,do):
            if k in d:
                try:v=do(d[k])
                except (ValueError,KeyError,TypeError,OverflowError,AttributeError):s.damaged=True;return
                if v is not None:f[k]=v
        among=lambda names:lambda v:v if v in names else None;whole=lambda lo,hi:lambda v:min(hi,max(lo,int(v)))
        take('percent',whole(5,100));take('speed',lambda v:min(60.,max(10.,float(v))));take('theme',among(list(THEMES)));take('shape',among(SHAPES));take('reach',among([k for k,_ in REACH]));take('mode',among(list(vision.MODES)));take('volume',whole(0,100))
        if 'mode' not in d:f['theme']='Honey'          # first start with the new look; the old themes are still there to pick
        for k in ('repeat','glider','shots','overlay','markers','beesmas','quests','animate','boxes','dodge','dock','big','rejoin','flight','back'):take(k,bool)
        take('window',among(['auto','keep',*dock.SIZES]))
        take('view',lambda v:min(1.,max(.5,float(v))));take('boost',among([k for k,_ in board.BOOSTS]))
        take('hook',lambda v:report.parse(report.BASE+str(v)) or '');take('discord',lambda v:bool(v) and bool(f['hook']));take('bot',lambda v:str(v or ''))
        take('skip',lambda v:[str(q)[:80] for q in v][:60]);take('givers',lambda v:[k for k,_ in GIVERS if k in v]);take('unwanted',lambda v:[k for k in dict.fromkeys((*KINDS,*tokenbook.NAMES)) if k in v]);take('hive',lambda v:v if isinstance(v,int) and v in range(6) else None)
        take('order',lambda v:(lambda o:o+[k for k in KINDS if k not in o])(list(dict.fromkeys(k for k in v if k in KINDS))));take('field',among([k for k,_ in PLACES]));take('pattern',among(list(s.shelf())))
        def slots(v):
            for q,n in zip(f['slots'],v):
                try:
                    if n['when'] in dict(MODES):q.update(when=n['when'],every=min(3600,max(10,int(n['every']))))
                except (ValueError,KeyError,TypeError,OverflowError):s.damaged=True
        take('slots',slots)
    def save(s):
        try:
            t=s.file.with_suffix('.tmp');t.write_text(json.dumps(s.cfg,indent=1),encoding='utf8');t.replace(s.file)
        except OSError as ex:s.message=f'Settings were not saved: {ex}'
        s.draw()
    def picture(s,i):return s.a.home/f'slot{i+1}.png'
    def card(s,i):
        try:
            im=np.asarray(Image.open(s.picture(i)).convert('RGB'));return im if im.shape==(66,66,3) else None
        except OSError:return None
    # drawing
    def put(s,x,y,im,key=None,to=None):
        """Draw a picture onto the page. Pictures with a key are made once and kept. The page is one sheet that Tk shows as a whole: a hundred see-through pictures of their own took it four times as long."""
        q=s.kept.get(key) if key else None
        if q is None:
            q=im() if callable(im) else im
            if to:q=ImageTk.PhotoImage(q)
            if key:s.kept[key]=q
        if to:return to.create_image(x,y,image=q,anchor='nw')
        s.sheet.paste(q,(int(x),int(y)),q if q.mode=='RGBA' else None)
    def line(s,x0,y0,x1,y1,color,width=1):ImageDraw.Draw(s.sheet).line((x0,y0,x1,y1),fill=color,width=width)
    def shape(s,x,y,w,h,fill,edge=None,r=14,shape='Rounded',line=1,to=None,**k):
        a=(shape,int(w),int(h),fill,edge,line,r,*k.items());s.put(x,y,lambda:piece(shape,int(w),int(h),fill,edge,line,r,**k),a,to)
    def icon(s,x,y,name,size,color,to=None):s.put(x,y,lambda:skin.icon(name,size,color),('icon',name,size,color),to)
    def text(s,x,y,t,size=11,color=None,bold=False,anchor='nw',width=None):
        s.v.create_text(x,y,text=t,fill=color or s.t['text'],font=('Segoe UI Variable Display Semibold' if bold else 'Segoe UI Variable Text',size),anchor=anchor,**({'width':width} if width else {}))
    def area(s,name,x,y,w,h,do):s.areas.append((name,x,y,w,h,do));return s.hot==name
    def button(s,name,x,y,w,h,label,do,kind='plain',size=11,icon=None):
        t=s.t;hot=s.area(name,x,y,w,h,do);r=min(14,h//2);ink=t['on'] if kind!='plain' else t['text']
        if kind=='plain':s.shape(x,y,w,h,mix(t['panel'],t['accent'],.16 if hot else .04),t['text'] if s.focus==name else mix(t['line'],t['accent'],.55 if hot else 0),r=r,line=2 if s.focus==name else 1)
        else:
            a=mix(t['accent'],'#ffffff',.42 if hot else .24);b=mix(t['accent'],'#8a3c00' if t['bg']<'#8' else '#000000',.08 if hot else .2);edge=t['text'] if s.focus==name else None
            s.put(x,y,lambda:skin.bar(int(w),int(h),a,b,r,edge),('bar',int(w),int(h),a,b,r,edge))
        cx=x+w/2
        if icon:k=h//2-1;n=len(label)*size*.62;s.icon(int(cx-n/2-k*.75),int(y+h/2-k/2),icon,k,ink);cx+=k*.45
        s.text(cx,y+h/2,label,size,ink,True,'center')
    def stepper(s,name,x,y,value,down,up,w=190):
        s.button(name+'-',x,y,38,38,'−',down,size=14);s.text(x+w/2,y+19,value,13,None,True,'center');s.button(name+'+',x+w-38,y,38,38,'+',up,size=14)
    def draw(s):
        t=THEMES[s.cfg['theme']]
        if t is not s.t:s.kept.clear();s.comb.paint(t['panel'],t['accent']);s.jar.paste(s.comb.frame(True))
        s.t=t;s.v.delete('all');s.areas=[]
        if len(s.kept)>1200:s.kept.clear()
        s.sheet=skin.backdrop(W,H,t['bg'],t['accent']).copy();s.v.create_image(0,0,image=s.paper,anchor='nw');s.top_bar();getattr(s,'page_'+s.page.lower())();s.side_bar();s.paper.paste(s.sheet);s.draw_board()
    def side_bar(s):
        t=s.t;v=s.nav;sig=(s.page,s.cfg['theme'],s.hot if s.hot and s.hot.startswith('page ') else None,s.focus);lost=('nav',t['bg']) not in s.kept
        if sig==s.navsig and not lost:return
        s.navsig=sig;v.delete('all');v.config(bg=mix(t['bg'],'#000000',.25) if t['bg']<'#8' else mix(t['bg'],t['panel'],.5));s.tabs=[]
        s.shape(18,20,34,34,t['accent'],None,shape='Hexagon',to=v);s.shape(29,31,12,12,t['bg'],None,shape='Hexagon',to=v);v.create_text(62,37,text='Amber Trail',fill=t['text'],font=('Segoe UI Variable Display Semibold',14),anchor='w')
        at=84+NAV*[k for k,_ in PAGES].index(s.page);s.slide=at if s.slide is None or not s.cfg['animate'] else s.slide
        s.navs=[v.create_image(10,s.slide,image=s.kept.setdefault(('nav',t['bg']),ImageTk.PhotoImage(piece('Rounded',SIDE-20,NAV-3,mix(t['panel'],t['accent'],.12),mix(t['line'],t['accent'],.35),1,12))),anchor='nw')]
        for i,(k,label) in enumerate(PAGES):
            y=84+i*NAV;name='page '+k;on=k==s.page;lit=on or s.hot==name or s.focus==name;s.tabs.append((name,0,y,SIDE,NAV,lambda k=k:s.go(k)));s.icon(22,y+8,{'Run':'Dashboard'}.get(k,k),20,t['accent'] if on else t['text'] if lit else t['dim'],v)
            v.create_text(54,y+18,text=label,fill=t['text'] if lit else t['dim'],font=('Segoe UI Variable Text Semibold' if on else 'Segoe UI Variable Text',11),anchor='w')
            if s.focus==name:v.create_rectangle(11,y+1,SIDE-11,y+NAV-3,outline=t['text'])
        v.create_line(SIDE-1,0,SIDE-1,4000,fill=t['line'])
    navsig=None;before='';rested=0.;away=False
    def hit_nav(s,y):return next((q[0] for q in s.tabs if q[2]<=y<q[2]+q[4]),None)
    def press(s,name):s.v.focus_set();s.focus=None;s.sounds.play('click');s.run_area(name)
    def key_of(s):
        """The state to show: the macro's own while it runs, else ready, or error when the last run ended by itself."""
        if s.running() and s.job:return s.job.state.key
        return 'error' if s.job and s.job.state.key=='error' else 'idle'
    def top_bar(s):
        t=s.t;live=s.running();k=s.key_of();m=s.job.state if s.job else None;color={'bad':BAD}.get(CHIP.get(k)) or t[CHIP.get(k,'dim')]
        s.shape(30,29,16,16,mix(t['bg'],color,.35),None,shape='Circle');s.mark=s.v.create_oval(34,33,42,41,fill=color,outline='')
        s.text(58,17,states.name(k) if not s.pending else 'Waiting for Roblox',14,None,True);why='F6 goes on, F8 stops.' if k=='paused' and m.hold.is_set() else s.message if not live or k in('error','paused') else m.why or s.message
        s.text(58,42,why[:84]+('...' if len(why)>84 else ''),10,t['dim'])
        if live:
            hold=m.hold.is_set();s.button('pause',W-28-248,20,120,42,'Resume  F6' if hold else 'Pause  F6',s.pause,'main' if hold else 'plain',11,'play' if hold else 'pause');s.button('start',W-28-120,20,120,42,'Stop  F8',s.halt,'plain' if hold else 'main',11,'stop')
        else:busy=s.pending or s.reading;s.button('start',W-28-168,20,168,42,'Cancel  F8' if busy else 'Start  F8',s.halt if busy else s.start,'main',12,'stop' if busy else 'play')
    def pause(s):
        """Hold the macro where it stands, or let it go on. In the air it waits for the landing first."""
        if not s.running():return
        q=s.job.state.hold
        if q.is_set():q.clear();s.message=s.before
        else:s.before=s.message;q.set();s.message='Pausing at the next safe moment.'
    def numbers(s):
        """(honey earned, honey per hour, seconds) of this run. None where the counter on the screen could not be read."""
        q=s.rep.stats if s.rep else None;spent=s.worked();earned=q.earned if q and q.honey is not None else None
        return earned,earned*3600/spent if earned is not None and spent>=60 else None,spent
    def worked(s):
        """Seconds of this run without its pauses."""
        return max(0.,(time.monotonic() if s.running() else s.ended)-s.started-(s.job.paused()-s.rested if s.job else 0.)) if s.started else 0.
    def curve(s,rows,bins=96):
        """Honey per minute in equal steps of time."""
        if len(rows)<4 or rows[-1][0]-rows[0][0]<20:return None
        a,b=rows[0][0],rows[-1][0];n=max(8,min(bins,int((b-a)/15)));cut=np.linspace(a,b,n+1);got=np.diff(np.interp(cut,[r[0] for r in rows],[r[1] for r in rows]))*60/(cut[1]-cut[0]);return np.convolve(np.pad(got,1,mode='edge'),(.25,.5,.25),'valid').tolist()
    def graph(s,x,y,w,h,values,title,key):
        """A panel with one curve, its highest axis value and nothing else."""
        t=s.t;s.shape(x,y,w,h,t['panel'],t['line'],r=20);s.text(x+20,y+13,title,10,t['dim'])
        if not values:s.text(x+w/2,y+h/2+6,'The graph begins after the first half minute of a run.' if key=='live' else 'No measurements in this session.',11,t['dim'],anchor='center');return
        top=skin.nice(max(values));s.text(x+w-20,y+13,'top line '+hourly.short(top),10,t['dim'],anchor='ne');s.put(x+20,y+42,lambda:skin.area(w-40,h-62,values,top,t['accent'],t['panel'],3,t['line']),('graph',w,h,t['accent'],t['panel'],hash(tuple(values))));last=s.graphs.get(key);s.graphs[key]=now=('graph',w,h,t['accent'],t['panel'],hash(tuple(values)))
        if last and last!=now:s.kept.pop(last,None)          # only the newest one is ever needed again
    def page_run(s):
        t,j=s.t,s.job;live=s.running();stage=j.stage if live and j else ''
        s.shape(28,84,292,404,t['panel'],t['line'],r=20);s.text(48,97,'Backpack',10,t['dim']);level=j.level if j else 0.
        s.comb.set(level,stage=='honey')
        if not s.cfg['animate']:s.jar.paste(s.comb.frame(True))
        s.v.create_image(44,114,image=s.jar,anchor='nw');dark=level>.5;s.pct=s.v.create_text(174,244,text=f'{level*100:.0f}%' if j else '-',fill=t['on'] if dark else t['text'],font=('Segoe UI Variable Display Semibold',21))
        goal=s.cfg['percent']/100;word=('Paused' if live and j.state.key=='paused' else 'Draining into honey' if stage=='honey' else 'Full' if level>=.995 else 'Nearly full' if level>=.9 else 'Filling' if stage=='field' else 'Holding') if live else 'Last reading' if j else 'No reading yet'
        s.text(174,398,word,13,t['accent'] if live and (level>=.9 or stage=='honey') else t['text'],True,'center');s.text(174,426,f"Goes home at {s.cfg['percent']}%",10,t['dim'],anchor='center')
        k=s.cfg['hive'];s.text(174,450,'Hive: found on the first trip' if k is None else 'Hive: '+('next to the red cannon' if k==0 else th(k+1)+' from the red cannon'),10,t['dim'],anchor='center')
        s.shape(336,84,596,132,t['panel'],t['line'],r=20);s.text(356,97,'Paused. F6 goes on.' if live and j.state.key=='paused' and j.state.hold.is_set() else s.message,12,None,True,width=556)
        place=getattr(j,'name','').rsplit(' ',1)[0] if live else '';place=place or short(s.cfg['field']);names=[q[0] for q in STAGES];at=names.index(stage) if stage in names else -1;x0,gap=392,121;y=164
        s.line(x0,y,x0+4*gap,y,t['line'],3)
        if at>0:s.line(x0,y,x0+at*gap,y,t['accent'],3)
        for i,(k,label) in enumerate(STAGES):
            x=x0+i*gap;now=i==at;done=i<at;R=17 if now else 11
            s.shape(x-R,y-R,2*R,2*R,t['accent'] if now or done else t['panel'],None if now or done else t['dim'],shape='Hexagon',line=2)
            if now:s.shape(x-5,y-5,10,10,t['panel'],shape='Circle')
            s.text(x,y+31,place if k=='field' else 'Way home' if k=='home' and place!='Pine Tree' else 'Fly home' if k=='home' and s.cfg['glider'] else label,10,t['text'] if now else t['dim'],now,'center')
        earned,rate,spent=s.numbers();no='not readable' if live and spent>20 else '-'
        for i,(value,label) in enumerate([(hourly.short(earned) if earned is not None else no,'Honey earned'),(hourly.short(rate) if rate is not None else 'soon' if earned is not None and live else no,'Honey per hour'),(clock(spent),'This run'),(str(j.bags if j else 0),'Bags lost')]):
            x=336+i*151;s.shape(x,228,143,72,t['panel'],t['line'],r=18);s.text(x+16,238,value,17 if len(value)<9 else 12,BAD if i==3 and j and j.bags else None,True);s.text(x+16,272,label,9,t['dim'])
        s.graph(336,312,596,176,s.curve(s.rep.stats.rows) if s.rep and earned is not None else None,'Honey per minute, this run','live')
        s.shape(28,500,904,112,t['panel'],t['line'],r=20);active=[(i,q) for i,q in enumerate(s.cfg['slots']) if q['when']!='off']
        if not active:s.text(48,545,'No hotbar slots in use.',11,t['dim']);s.button('goslots',214,536,128,38,'Set up slots',lambda:s.go('Slots'),size=10)
        for n,(i,q) in enumerate(active):s.slot(48+n*78,512,62,i);s.text(79+n*78,590,s.slot_note(i),8,t['dim'],anchor='center')
        for i,(value,label) in enumerate([(str(j.cycles if j else 0),'Honey trips'),(f'{j.tokens:,}' if j else '0','Tokens'),(f'{j.tokens*60/spent:.0f}' if j and spent>60 else '-','Tokens a minute')]):x=640+i*98;s.text(x,528,value,16,None,True);s.text(x,562,label,9,t['dim'])
    def slot_note(s,i):
        q=s.cfg['slots'][i]
        if s.running() and s.job:
            for k in s.job.slots:
                if k['key']==str(i+1) and k['note']:return {'used':f"used {k.get('used',0)}x",'empty or cooling down':'waiting','different item, not pressed':'item moved'}[k['note']]
        return {'arrive':'arrival','hive':'hive','off':'off'}.get(q['when']) or span(q['every'])
    def slot(s,x,y,size,i,ring=None):
        t=s.t;im=s.cards[i];s.shape(x,y,size,size,mix(t['panel'],t['text'],.07),ring or t['line'],r=size//5,shape=s.cfg['shape'],line=3 if ring else 1)
        if im is None:s.text(x+size/2,y+size/2,str(i+1),size//4,t['dim'],True,'center');return
        k=int(size*(.62 if s.cfg['shape']!='Rounded' else .8));s.put(int(x+(size-k)/2),int(y+(size-k)/2),lambda:hotbar.art(im).resize((k,k),Image.Resampling.LANCZOS),('slot',hash(im.tobytes()),k))
    def page_slots(s):
        t=s.t;s.text(28,90,'Hotbar slots',20,None,True);s.text(28,126,'Your items as they look in the game. Pick a slot, then choose when it is pressed.',11,t['dim'])
        s.button('scan',W-28-168,94,168,42,'Scan hotbar',s.scan)
        for i in range(7):
            x=28+i*131;q=s.cfg['slots'][i];on=i==s.pick;hot=s.area(f'slot{i}',x,164,118,162,lambda i=i:s.choose(i))
            s.shape(x,164,118,162,t['panel'] if not hot else mix(t['panel'],t['text'],.05),t['accent'] if on else t['text'] if s.focus==f'slot{i}' else t['line'],r=18,line=2 if on else 1)
            s.slot(x+19,178,80,i);s.text(x+59,274,dict(MODES)[q['when']],10,t['text'] if q['when']!='off' else t['dim'],True,'center')
            s.text(x+59,296,span(q['every']) if q['when']=='field' else f'Key {i+1}',9,t['dim'],anchor='center')
        i,q=s.pick,s.cfg['slots'][s.pick];s.shape(28,346,W-56,266,t['panel'],t['line'],r=20);s.slot(56,374,128,i)
        s.text(212,372,f'Slot {i+1}',18,None,True)
        if s.cards[i] is None:s.text(212,412,'Nothing scanned here yet. Open Bee Swarm so the hotbar is visible, then press Scan hotbar.',12,t['dim'],width=640);return
        s.text(212,408,'Press this item',11,t['dim'])
        for n,(k,label) in enumerate(MODES):s.button('mode '+k,212+n*146,434,136,42,label,lambda k=k:s.set_slot(when=k),'on' if q['when']==k else 'plain')
        info={'off':'The macro leaves this slot alone.','arrive':'Pressed once each time you reach the field. Right for a sprinkler.','hive':'Pressed once each time honey making starts.'}.get(q['when'])
        if info:s.text(212,500,info,12,t['dim'],width=640)
        else:
            s.text(212,510,'Every',12,t['dim']);k=min(range(len(STEPS)),key=lambda n:abs(STEPS[n]-q['every']))
            s.stepper('every',268,500,span(q['every']),lambda:s.set_slot(every=STEPS[max(0,k-1)]),lambda:s.set_slot(every=STEPS[min(len(STEPS)-1,k+1)]));s.text(480,510,'while gathering. Uses up items.',12,t['dim'])
        s.text(212,568,'Before every press the macro checks that this picture is still in the slot.',10,t['dim'])
    def page_settings(s):
        t,f=s.t,s.cfg;s.text(28,82,'Settings',20,None,True)
        for i,k in enumerate(('General','Window','Performance','Navigation','Recovery')):s.button('set '+k,W-28-(5-i)*130+8,84,122,36,k,lambda k=k:setattr(s,'tab_set',k),'on' if s.tab_set==k else 'plain',10)
        if s.tab_set=='General':
            y=s.row(0,'Return home at','How full the backpack gets before going back to the hive.');s.stepper('percent',W-52-190,y+21,f"{f['percent']}%",lambda:s.step('percent',-5,5,100),lambda:s.step('percent',5,5,100))
            s.switch('repeat',s.row(1,'Keep going','Repeats trips until you press F8. Off: one trip only. Applies at the next start.'))
            y=s.row(2,'Extra stops',', '.join(beesmas.STOPS[k][0] for k in beesmas.READY)+', whenever they are ready.');s.switch('beesmas',y)
            y=s.row(3,'Sounds','Soft sounds for clicks, a confirmed field, a full backpack and finished honey.');s.stepper('volume',W-52-190,y+21,f"{f['volume']}%" if f['volume'] else 'Off',lambda:s.loud(-10),lambda:s.loud(10))
            y=s.row(4,'Classic tools','Route editor, custom samples and the older walking modes.');s.button('classic',W-52-148,y+19,148,42,'Open',s.open_classic)
        elif s.tab_set=='Window':
            s.switch('dock',s.row(0,'Game inside this window','Full-screen dashboard with the game in it. Off: the game has a window of its own.'))
            s.switch('back',s.row(1,'Bring the game back when it is minimised','During a run it returns by itself, at the right size. Pause with F6 when you need the computer.'))
            y=s.row(2,'Size of the game','For a window of its own. Automatic picks the largest that fits this screen.');s.shape(28,y+80,W-56,64,t['panel'],t['line'],r=20);a,b=s.screen()
            for i,(k,n) in enumerate((('auto','Automatic'),('keep','Leave it'),*((k,k) for k in dock.SIZES))):s.button('size '+k,44+i*126,y+92,118,40,n,lambda k=k:s.set_size(k),'on' if f['window']==k else 'plain',10)
            z=screen.scale(s.frame());s.text(28,y+162,f'This screen: {a} x {b}, display scale {z*100:.0f}%.'+(f' The game gets {s.spread[0][2]} x {s.spread[0][3]} inside the dashboard.' if s.docked else ''),11)
            s.text(28,y+186,'The game needs 1024 x 576 at 100% display scale, 1280 x 720 at 125%, 1536 x 864 at 150%. A size that does not fit becomes the largest one that does.',10,t['dim'],width=W-56)
            if s.note:s.text(28,y+226,s.note,11,t['accent'],width=W-56)
        elif s.tab_set=='Performance':
            s.shape(28,136,W-56,158,t['panel'],t['line'],r=20);s.text(52,151,'How hard it looks',13,None,True)
            for i,(k,q) in enumerate(vision.MODES.items()):
                x=52+i*286;on=f['mode']==k;s.button('mode_'+k,x,186,270,44,q['name'],lambda k=k:s.set_mode(k),'on' if on else 'plain');s.text(x+4,242,q['info'],10,t['text'] if on else t['dim'],width=262)
            s.switch('animate',s.row(1.86,'Animations','Honey that moves, drops and bubbles. Off: the honeycomb still shows the exact level.'))
            c=s.eye.cost();s.text(28,402,'The macro looks less often by itself while it makes honey, and the AI Vision page only works while it is open.',10,t['dim'],width=W-56)
            s.text(28,430,f'This app right now: {c[0]:.0f}% of one processor core, {c[1]:.0f} MB memory.' if c else '',11)
        elif s.tab_set=='Recovery':
            s.switch('rejoin',s.row(0,'Reconnect by itself','After a lost connection, idling or a server shutdown. Never when you joined from another device.'))
            s.switch('flight',s.row(1,'Flight recorder','Keeps the last minute in pictures when something goes wrong. Shown on the Console page, under Problems.'))
            y=s.row(2,'Recorded problems',f'The newest {flight.KEEP} stay on this computer. The pictures can show the names of other players.');s.button('openflight',W-52-148,y+19,148,42,'Open folder',s.open_flight)
            s.text(28,418,'Reconnecting is new and has only been tested with pretend pictures of the message, not with a real disconnect.',10,t['dim'],width=W-56)
        else:
            y=s.row(0,'Walking speed','Your speed without buffs, in studs per second. A starting guess, measured again on every walk.'+(' Applies at the next start.' if s.running() else ''));s.stepper('speed',W-52-190,y+21,f"{f['speed']:g}",lambda:s.step('speed',-1,10,60),lambda:s.step('speed',1,10,60))
            y=s.row(1,'Measure it','Stand in the middle of a field. It walks eight short lines and compares them with the map.');s.button('measure',W-52-148,y+19,148,42,'Measure',s.measure)
            s.switch('glider',s.row(2,'I have a glider or parachute','On: flies with the cannons. Off: walking only. Not finished: it does not reach the field yet.'+(' Applies at the next start.' if s.running() else '')))
            k=f['hive'];y=s.row(3,'My hive','Not known yet. It is found on the first trip.' if k is None else 'Remembered: '+('next to the red cannon.' if k==0 else th(k+1)+' from the red cannon.'));s.button('forget',W-52-148,y+19,148,42,'Forget it',s.forget)
            if s.note:s.text(52,136+4*91+8,s.note,11,t['accent'],width=W-104)
        try:note=(s.a.home/'Updates'/'notice.txt').read_text(encoding='utf-8-sig').strip()[:90] if os.getenv('AMBER_MANAGED') else 'Standalone build'
        except OSError:note=''
        s.text(28,609,f'Version {VERSION}.  {note}',10,t['dim'])
    def set_size(s,k):
        s.cfg['window']=k;s.save();s.note='Inside the dashboard the game always fits by itself. Switch the dashboard off to use this size.' if s.docked else ''
        if s.docked:return
        m=s.a.available_players()
        if s.running():s.refit=True          # the macro does it at a moment when nothing is moving
        elif len(m)==1:s.dock.adapt(m[0],k)
    refit=False
    def bring(s,h):
        """The game out of the taskbar and at the right size, in front again. On the macro's thread, while it stands still."""
        u=s.a.u;s.refit=False
        if s.docked:
            if u.IsIconic(h):u.ShowWindow(h,9);time.sleep(.6)
            s.put_game(h)
        else:got=s.dock.adapt(h,s.cfg['window']);s.log.add(f'The game is {got[2]} x {got[3]} now')
        u.keybd_event(0x12,0,0,0);u.SetForegroundWindow(h);u.keybd_event(0x12,0,2,0);time.sleep(.3)          # Windows lets a program change the window in front only after a key press
    def loud(s,d):s.step('volume',d,0,100);s.sounds.set(s.cfg['volume']);s.sounds.play('field')
    def set_mode(s,k):
        s.cfg['mode']=k;s.save()
        if s.job:s.job.care=vision.MODES[k]
    def forget(s):
        s.cfg['hive']=None;s.save()
        if s.job:s.job.settle(None)
        s.note='Forgotten. The next trip finds your hive again.'
    def measure(s):s.reach_game(lambda h:s.hold_game(lambda:s.aside(h,'Measuring',lambda q:q.calibrate(),s.measured)))
    def measured(s,q):
        if q:s.cfg['speed']=min(60.,max(10.,round(q[0])));s.note=f'Walking speed {q[0]:.1f} studs per second. Between the walks and the map the difference was {q[1]:.2f} tiles on average.'+('' if q[1]<.6 else ' That is a lot: speed buffs or a crowded field can spoil it.')
        else:s.note='That did not work: '+s.message
        s.page,s.tab_set='Settings','Navigation';s.save();s.front()
    # AI vision
    def page_vision(s):
        if s.library:return s.page_library()
        t,f=s.t,s.cfg;q=s.view
        s.shape(28,84,576,324,t['panel'],t['line'],r=10)
        if q and q.im is not None:s.put(28,84,q.im)
        else:s.text(316,232,q.note if q else 'Waiting for the first picture...',12,None,True,'center',width=440);s.text(316,274,'Open Bee Swarm and leave its window in view. This page looks by itself.',10,t['dim'],anchor='center')
        k=q.look if q else None;x=616;w=W-28-x;s.shape(x,84,w,324,t['panel'],t['line'],r=20);s.text(x+20,96,'Where am I',10,t['dim'])
        name=fields.title(k.field) if k and k.field else 'Unknown place';word={'high':'High confidence','medium':'Medium: checking more pictures','low':'Low: no decision','none':'No field recognised'}[k.level if k else 'none'];tint=t['accent'] if k and k.level=='high' else t['second'] if k and k.level=='medium' else t['dim']
        s.text(x+20,116,name if k and k.level!='none' else 'Unknown place',18,None,True);s.text(x+20,150,word,10,tint);s.text(x+w-20,142,f'{k.sure*100:.0f}%' if k and k.field else '-',16,tint,True,'ne')
        s.shape(x+20,174,w-40,8,t['line'],r=4)
        if k and k.sure>.02:s.shape(x+20,174,(w-40)*k.sure,8,tint,r=4)
        s.text(x+20,194,'Why',10,t['dim'])
        for i,line in enumerate((k.why if k else [])[:5]):s.text(x+20,214+i*19,line,10)
        s.text(x+20,316,'Other candidates',10,t['dim'])
        for i,(n,p) in enumerate((k.rivals if k else [])[:3]):
            y=336+i*21;s.text(x+20,y,fields.title(n),10);s.shape(x+136,y+6,110,6,t['line'],r=3)
            if p>.03:s.shape(x+136,y+6,110*p,6,t['dim'],r=3)
            s.text(x+w-20,y,f'{p*100:.0f}%',10,t['dim'],anchor='ne')
        # what the macro does
        y=420;s.shape(28,y,576,192,t['panel'],t['line'],r=20);m=s.job.state if s.job and s.running() else None;key=s.key_of();info=states.STATES[key];j=s.job
        s.text(48,y+13,'Macro',10,t['dim']);s.text(48,y+31,info[0],15,None,True);s.text(270,y+38,f'for {clock(m.seconds())}'+(f', at most {info[1]//60} min' if info[1] and info[1]>=60 else '') if m else '',10,t['dim'])
        age=time.monotonic()-j.read if m and j.read else 0;bag=f'{q.bag*100:.0f}%' if q and q.bag is not None else f'{j.level*100:.0f}%, read {hourly.spell(age)} ago' if m and j.read else 'not readable' if q and q.im is not None else '-';last=j.faults[-1] if j and j.faults else None
        rows=[('Began because',info[2]),('Ends when',info[3]),('After the time limit',info[4] or 'has no limit'),('Backpack',bag+(f', {len(q.items)} tokens in sight' if q and q.items is not None else '')),('Recovery',f'{max(j.lost,len(j.faults))} problem'+('s' if max(j.lost,len(j.faults))!=1 else '')+f' so far. Last: {last[2]}' if last else 'no problems in this run' if m else 'no run going'),('Looking',f'{q.ms:.0f} ms per picture, every {q.every:.1f} s, {q.source}' if q and q.im is not None else '-')]
        for i,(a,b) in enumerate(rows):s.text(48,y+62+i*20,a,10,t['dim']);s.text(178,y+62+i*20,b[:66]+('...' if len(b)>66 else ''),10)
        # own reference pictures
        s.shape(x,y,w,192,t['panel'],t['line'],r=20);names=fields.ALL;n=names[s.ref%len(names)];mine=s.refs.count(n)
        s.text(x+20,y+13,'Teach it a place',10,t['dim']);s.stepper('ref',x+20,y+36,fields.title(n),lambda:s.pick_ref(-1),lambda:s.pick_ref(1),w-40)
        s.text(x+20,y+82,(('Built-in map. '+(f'{mine} own view'+('s' if mine!=1 else '')+' saved.' if mine else 'No own views yet.') if n in fields.MAPS else f'No map: recognised by {mine} own view'+('s' if mine!=1 else '')+'.' if mine else 'No map and no views yet. Save some first.')),10,t['dim'],width=w-40)
        s.button('teach',x+20,y+136,134,38,'Save this view',s.teach,'main' if q and q.im is not None else 'plain',10);s.button('library',x+162,y+136,134,38,'Library',lambda:setattr(s,'library',True),size=10)
        s.button('dodge',332,374,136,28,'Dodge creatures: '+('on' if f['dodge'] else 'off'),lambda:s.flip('dodge'),size=9)
        s.button('boxes',476,374,120,28,'Boxes: '+('on' if f['boxes'] else 'off'),lambda:s.flip('boxes'),size=9)
        if s.note:s.text(x+20,y+114,s.note,10,t['accent'],width=w-40)
    def pick_ref(s,d):s.ref=(s.ref+d)%len(fields.ALL);s.note=''
    def teach(s):
        """Keep what the camera shows now as a view of the chosen place."""
        q=s.view;n=fields.ALL[s.ref%len(fields.ALL)]
        if not q or q.raw is None:s.note='No picture yet.';return
        s.note=s.refs.add(n,q.raw)
    def page_library(s):
        """All views the recognition compares with, built in and own."""
        t=s.t;s.shape(16,76,W-32,H-88,t['bg'],t['line'],r=20);n=fields.ALL[s.ref%len(fields.ALL)];s.text(40,92,'Recognition library',18,None,True);s.button('close library',W-28-110,90,96,34,'Back',lambda:setattr(s,'library',False),size=10)
        for i,k in enumerate(fields.ALL):
            y=136+i*27;on=k==n;c=s.refs.count(k);hot=s.area('lib '+k,32,y,196,25,lambda i=i:setattr(s,'ref',i))
            if on or hot or s.focus=='lib '+k:s.shape(32,y,196,25,mix(t['panel'],t['accent'],.16 if on else .06),t['text'] if s.focus=='lib '+k else None,r=8)
            s.text(44,y+4,fields.title(k),10,t['accent'] if on else t['text']);s.text(218,y+4,('map' if k in fields.MAPS else '')+(f' +{c}' if c else '' if k in fields.MAPS else 'none'),9,t['dim'],anchor='ne')
        s.text(252,136,'Built-in map' if n in fields.MAPS else 'No built-in map for this place',11,t['dim'])
        if n in fields.MAPS:
            s.put(252,162,lambda:fields.picture(n),('map',n));im=s.kept['map',n];q=fields.MAPS[n];s.text(252,162+im.size[1]+8,q,10,t['dim'],width=210)
        s.text(490,136,'Your own views',11,t['dim']);mine=s.refs.of(n)
        if not mine:s.text(490,168,'None. Stand in the field, open AI Vision, pick the place and press Save this view. Four to eight views from different spots and times of day work best.',11,t['dim'],width=420)
        for i,q in enumerate(mine[:9]):
            x=490+(i%3)*142;y=162+(i//3)*140;s.put(x,y,lambda q=q:s.refs.thumb(q),('view',str(q)));s.button('drop '+q.stem,x,y+82,134,30,'Remove',lambda q=q:(s.refs.remove(q),setattr(s,'note','')),size=9)
        if len(mine)>9:s.text(490,590,f'and {len(mine)-9} more',10,t['dim'])
    # statistics
    def page_statistics(s):
        t=s.t;all_,week=s.past.totals(),s.past.totals(7);s.text(28,82,'Statistics',20,None,True);s.text(166,92,'Measured from the honey counter on the screen. Sessions under 30 seconds are left out.',11,t['dim'])
        no='-';h=lambda v:hourly.short(v) if v is not None else no
        for i,(v,l) in enumerate([(h(all_['honey']),'Honey, all sessions'),(h(week['honey']),'Honey, last 7 days'),(h(all_['rate']),'Honey per hour'),(hourly.spell(all_['seconds']),'Time at work'),(str(all_['trips']),'Honey trips'),(str(all_['bags']),'Bags lost')]):
            x=28+i*152;s.shape(x,126,144,72,t['panel'],t['line'],r=18);s.text(x+16,136,v,16,None,True);s.text(x+16,170,l,9,t['dim'])
        rows=s.past.rows[::-1]
        if not rows:s.shape(28,210,W-56,402,t['panel'],t['line'],r=20);s.text(W/2,400,'No sessions yet. Your first run appears here.',14,None,True,'center');return
        rates=[r['honey']*3600/r['seconds'] if r.get('honey') is not None else None for r in s.past.rows[-24:]];top=skin.nice(max([v for v in rates if v is not None] or [1]));s.shape(28,210,W-56,150,t['panel'],t['line'],r=20);s.text(48,222,'Honey per hour by session, newest on the right',10,t['dim']);s.text(W-48,222,'top line '+hourly.short(top),10,t['dim'],anchor='ne');s.line(48,246,W-48,246,t['line']);s.line(48,344,W-48,344,t['line'])
        s.chosen=s.chosen if any(r['began']==s.chosen for r in rows) else rows[0]['began'];step=(W-96)/24
        for i,(r,v) in enumerate(zip(s.past.rows[-24:],rates)):
            x=48+(24-len(rates)+i)*step;on=r['began']==s.chosen;hot=s.area(f"bar {r['began']}",x,246,step,98,lambda r=r:setattr(s,'chosen',r['began']))
            if v is None:s.text(x+step/2,336,'?',9,t['dim'],anchor='center')
            else:k=max(3,int(98*v/top));s.shape(int(x+4),344-k,int(step-8),k,t['accent'] if on else mix(t['panel'],t['accent'],.62 if hot else .42),r=min(4,k//2))
        q=next(r for r in rows if r['began']==s.chosen);s.shape(28,372,440,240,t['panel'],t['line'],r=20)
        for i,r in enumerate(rows[:7]):
            y=384+i*31;on=r is q;hot=s.area(f"session {r['began']}",38,y,420,29,lambda r=r:setattr(s,'chosen',r['began']))
            lit=s.focus==f"session {r['began']}"
            if on or hot or lit:s.shape(38,y,420,29,mix(t['panel'],t['accent'],.16 if on else .06),t['text'] if lit else None,r=9)
            s.text(50,y+6,time.strftime('%d %b %H:%M',time.localtime(r['began'])),10);s.text(150,y+6,fields.title(r.get('field'))[:18],10,t['dim']);s.text(262,y+6,hourly.spell(r['seconds']),10,t['dim']);s.text(446,y+6,h(r.get('honey')),10,None,True,'ne')
        pts=q['points']
        if len(pts)>3 and q.get('honey') is not None:s.graph(480,372,452,150,s.curve([(p[0],p[1]) for p in pts]),'Honey per minute, '+time.strftime('%d %b %H:%M',time.localtime(q['began'])),'past')
        else:s.graph(480,372,452,150,None,'Honey per minute','past')
        s.shape(480,534,452,78,t['panel'],t['line'],r=20)
        for i,(v,l) in enumerate([(hourly.spell(q['seconds']),'Duration'),(str(q.get('trips',0)),'Trips'),(f"{q.get('tokens',0):,}",'Tokens'),(str(q.get('bags',0)),'Bags lost'),(str(q.get('lost',0)),'Problems')]):s.text(500+i*88,546,v,13,None,True);s.text(500+i*88,576,l,9,t['dim'])
    # quests
    def read_quests(s):
        try:
            q=json.loads((s.a.home/'quests.json').read_text(encoding='utf8'));return [dict(title=str(v['title']),giver=v.get('giver'),event=bool(v.get('event')),tasks=[dict(t,text=str(t['text']),need=int(t['need']),done=int(t['done'])) for t in v['tasks']]) for v in q]
        except (OSError,ValueError,KeyError,TypeError):return []
    def keep_quests(s,log):
        """The macro has read the quest log of the game."""
        s.logged=log
        try:t=(s.a.home/'quests.tmp');t.write_text(json.dumps(log),encoding='utf8');t.replace(s.a.home/'quests.json')
        except OSError:pass
    def flip_in(s,key,what):
        v=s.cfg[key];(v.remove if what in v else v.append)(what);s.save()
        if s.job:s.job.skip=tuple(s.cfg['skip']);s.job.givers=tuple(s.cfg['givers']);s.job.unwanted=tuple(s.cfg['unwanted'])
    def quest_line(s,q):
        """(what is next, share done) of a quest, for the list."""
        left=quests.left(q);own=quests.giver(q)
        if not left:return 'Complete. '+('The macro hands it in' if own else 'Hand this one in yourself'),1.
        can=[t for t in left if quests.doable(t) and ('colour' not in t or quests.able(q)==2)];t=(can or left)[0];n=len(left)-len(can);f=quests.NAMES.get(t.get('field'),'')
        text=f"{f}: {t['done']:,} of {t['need']:,}" if f and 'goo' not in t else f"{t['text'][:58]}  {t['done']:,} of {t['need']:,}"
        return text+(f'   +{n} by hand' if can and n else ''),sum(t['done']/t['need'] for t in q['tasks'])/len(q['tasks'])
    def page_fields(s):
        t,f=s.t,s.cfg;live=s.running();s.text(28,82,'Fields',20,None,True)
        s.text(118,92,'Click a field: the bag goes home first, then it moves there.' if live else 'Click a field: the macro starts, goes there and stays on it.',11,t['dim'])
        for i,(k,colours) in enumerate(PLACES):
            x=28+(i%4)*229;y=136+(i//4)*140;on=k==f['field'];name='field '+k;hot=s.area(name,x,y,217,128,lambda k=k:s.farm(k))
            s.shape(x,y,217,128,mix(t['panel'],t['text'],.06 if hot else 0),t['accent'] if on else t['text'] if s.focus==name else t['line'],r=20,line=3 if on else 1)
            s.shape(x+20,y+20,34,34,colours[0],t['dim'],shape='Hexagon',level=.5 if colours[1:] else None,liquid=colours[-1])
            s.text(x+66,y+37,short(k),13,None,True,'w');s.text(x+20,y+70,{RED:'Red',BLUE:'Blue',WHITE:'White'}[colours[0]]+(' and blue' if colours[1:] else '')+' field',10,t['dim'])
            s.text(x+20,y+94,('Working here' if live and s.job.stage!='event' else 'Going here') if on and live else 'Chosen' if on else 'Needs the glider' if not f['glider'] and k not in WALKS else 'Often flies twice' if k in AGAIN else 'On foot' if k in WALKS[1:] else '',10,t['accent'] if on else t['dim'],on)
        on=f['quests'];s.button('quests3',28,562,196,38,'Quests first: '+('on' if on else 'off'),lambda:s.flip('quests'),'on' if on else 'plain',11)
        s.text(240,573,'It leaves the field for quests, then comes back.' if on else 'It stays on the chosen field. Clicking a field switches quests off.',11,t['dim'])
    def farm(s,k):
        """Work in this field from now on. Starts the macro when it is not running."""
        s.cfg.update(field=k,quests=False);s.save()
        if s.running():s.job.farm=None if k=='pinetree' else k;s.job.quests=False
        else:s.start()
    SEEN=6
    def page_quests(s):
        t,f=s.t,s.cfg;on=f['quests'];s.text(28,82,'Quests',20,None,True);s.button('quests',W-28-196,84,196,38,'Do my quests: '+('on' if on else 'off'),lambda:s.flip('quests'),'on' if on else 'plain',11)
        s.button('readlog',W-28-196-166,84,156,38,'Reading...' if s.reading else 'Read my quests',s.scan_quests,size=11)
        s.text(130,92,'On: quests come before normal gathering.' if on else 'Off: the macro only gathers and ignores quests.',11,t['dim'])
        rows=sorted(s.logged,key=lambda q:-quests.able(q) if quests.left(q) else -3 if quests.giver(q) else -.5);s.top=max(0,min(s.top,len(rows)-s.SEEN))
        if not rows:
            s.shape(28,136,W-56,404,t['panel'],t['line'],r=20);s.text(W/2,320,'No quests read yet.',14,None,True,'center');s.text(W/2,350,'Open Bee Swarm, then press Read my quests. It takes about 15 seconds.',11,t['dim'],anchor='center')
        for i,q in enumerate(rows[s.top:s.top+s.SEEN]):
            y=136+i*68;can=quests.able(q) or not quests.left(q) and quests.giver(q);go=q['title'] not in f['skip'];lit=can and go and on;line,share=s.quest_line(q)
            s.area('quest row',28,y,W-56,60,lambda:None);s.shape(28,y,W-56,60,t['panel'],t['line'],r=16);s.shape(46,y+20,20,20,t['accent'] if lit else t['line'],shape='Hexagon')
            s.text(80,y+9,q['title'][:52],12,t['text'] if can else t['dim'],True);s.text(80,y+33,line[:88],10,t['dim'])
            s.shape(620,y+26,170,8,t['line'],r=4)
            if share>.03:s.shape(620,y+26,170*min(1,share),8,t['accent'] if can else t['dim'],r=4)
            s.text(800,y+21,f'{share*100:.0f}%',10,t['dim'])
            if can:
                key='quest '+q['title'];s.area(key,W-52-56,y+14,56,32,lambda q=q:s.flip_in('skip',q['title']));s.shape(W-108,y+14,56,32,t['accent'] if go else t['line'],t['text'] if s.focus==key else None,r=16,line=2);s.shape(W-108+(28 if go else 4),y+18,24,24,t['on'] if go else t['dim'],shape='Circle')
            else:s.text(W-52,y+21,'by hand',10,t['dim'],anchor='ne')
        if len(rows)>s.SEEN:s.button('qup',28,552,80,34,'Up',lambda:setattr(s,'top',s.top-s.SEEN),size=10);s.button('qdown',116,552,80,34,'Down',lambda:setattr(s,'top',s.top+s.SEEN),size=10);s.text(210,560,f'{s.top+1} to {min(len(rows),s.top+s.SEEN)} of {len(rows)}',10,t['dim'])
        s.text(W-28-4*106-8,560,'Bears it visits',10,t['dim'],anchor='ne')
        for i,(k,n) in enumerate(GIVERS):o=k in f['givers'];s.button('giver '+k,W-28-(4-i)*106+6,552,100,34,n,lambda k=k:s.flip_in('givers',k),'on' if o else 'plain',10)
        s.text(28,606,'Fields it can work in: Pine Tree, '+', '.join(sorted(quests.NAMES[k].rsplit(' ',1)[0] for k in quests.READY))+'.',10,t['dim'])
    def scan_quests(s):
        if s.running() or s.reading:s.message='The list renews itself while the macro does quests.';return
        s.reach_game(lambda h:s.hold_game(lambda:s.read_now(h)))
    def read_now(s,h):
        def then(got):
            if got:s.keep_quests(got);s.message=f'{len(got)} quests read.'
            elif s.message=='Done':s.message='The quest log could not be read. Close other menus in the game and try again.'
            s.page='Quests';s.front()
        s.aside(h,'Reading',lambda q:q.questlog(),then)
    def hold_game(s,do):s.reading=True;s.stop.clear();s.r.after(300,do)
    def aside(s,h,title,do,then):
        """A short job in the game outside of a run. then(result) follows on the window's own thread."""
        a=s.a
        def check():
            if s.stop.is_set() or a.u.GetForegroundWindow()!=h:raise a.Finished(title+' stopped')
        def work():
            got=q=None
            try:import pinerun;q=pinerun.Pine(h,check,lambda t:None,s.cfg['speed'],log=s.log.add);got=do(q);s.message='Done'
            except Exception as ex:s.message=str(ex) or title+' stopped'
            finally:q and q.release()
            s.aside_done=lambda:then(got);s.reading=False
        threading.Thread(target=work,daemon=True).start()
    aside_done=None
    # tokens
    WIDE=W
    def page_tokens(s):
        t,f=s.t,s.cfg;tokenbook.tabs(s)
        if s.tab!='Order':getattr(tokenbook,s.tab.lower())(s);return
        s.text(28,82,'Tokens',20,None,True);s.text(28,115,'The highest one on this list first.' if f['ranked'] else 'It decides by value, distance and your buffs.',10,t['dim'])
        for i,k in enumerate(f['order']):
            x=28+(i//8)*304;y=136+(i%8)*56;on=k not in f['unwanted'];s.shape(x,y,296,50,t['panel'],t['accent'] if i==0 else t['line'],r=14,line=2 if i==0 else 1)
            s.text(x+18,y+25,str(i+1),11,t['dim'],True,'center');s.put(x+33,y+8,lambda:s.token(k,on),('token',k,on));s.text(x+84,y+25,k,12,t['text'] if on else t['dim'],True,'w')
            if i:s.button('up '+k,x+172,y+10,30,30,'↑',lambda i=i:s.shift(i,-1),size=11)
            if i<len(KINDS)-1:s.button('dn '+k,x+206,y+10,30,30,'↓',lambda i=i:s.shift(i,1),size=11)
            key='want '+k;s.area(key,x+244,y+12,44,26,lambda k=k:s.flip_in('unwanted',k));s.shape(x+244,y+12,44,26,t['accent'] if on else t['line'],t['text'] if s.focus==key else None,r=13,line=2);s.shape(x+244+(21 if on else 3),y+15,20,20,t['on'] if on else t['dim'],shape='Circle')
        x=640;s.shape(x,130,W-28-x,442,t['panel'],t['line'],r=20);s.text(x+22,150,'How far it goes',12,None,True)
        for n,(key,label) in enumerate(REACH):s.button('reach '+key,x+22,180+n*46,W-28-x-44,38,label,lambda key=key:(f.update(reach=key),s.job and setattr(s.job,'reach',FAR[key]),s.save()),'on' if f['reach']==key else 'plain')
        s.text(x+22,324,{'free':'Collects anywhere in the field. The pattern is used when no token is in sight.','near':'Leaves the pattern for tokens up to 4 tiles away, then comes back.','line':'Walks the pattern and ignores tokens.'}[f['reach']],10,t['dim'],width=W-28-x-44)
        s.text(x+22,366,'Who decides',12,None,True)
        for n,(on,label) in enumerate(((True,'My order'),(False,'Automatic'))):s.button('ranked'+label,x+22+n*128,392,120,36,label,lambda on=on:(f.update(ranked=on),s.job and setattr(s.job,'ranked',on),s.save()),'on' if f['ranked']==on else 'plain',10)
        on=f['markers'];s.button('markers2',x+22,440,W-28-x-44,36,'Names over the game: '+('on' if on else 'off'),lambda:s.flip('markers'),'on' if on else 'plain',10)
        s.text(x+22,482,'Green known, gold top of your list, cyan going there, orange not sure, red out of reach.',8,t['dim'],width=W-28-x-44)
        s.button('order0',x+22,518,W-28-x-44,38,'Standard order',lambda:(f.update(order=list(KINDS),unwanted=[]),s.shift(0,0)),size=10)
        k=f['order'][0];s.text(28,592,f"First: {k}. {NOTE.get(k,'')}"+('.' if k in NOTE else '')+'  Changes work at once, also during a run.',10,t['dim'])
    def token(s,k,on):
        i=KINDS.index(k)*44;im=s.tokens.crop((i,0,i+44,34))
        if not on:a=im.getchannel('A').point(lambda v:v*2//5);im=im.convert('L').convert('RGBA');im.putalpha(a)
        return im
    def shift(s,i,d):
        o=s.cfg['order'];j=i+d
        if 0<=j<len(o):o[i],o[j]=o[j],o[i]
        s.save()
        if s.job:s.job.order=tuple(o);s.job.unwanted=tuple(s.cfg['unwanted'])
    ROWS=22
    def page_console(s):
        t=s.t;s.text(28,82,'Console',20,None,True);on=s.cfg['overlay'];rows=s.log.last(s.ROWS,s.back);s.back=min(s.back,max(0,len(s.log.rows)-s.ROWS))
        s.button('errors',150,84,160,38,f'Problems: {len(s.flights())}',lambda:setattr(s,'errors',not s.errors),'on' if s.errors else 'plain',10)
        s.button('overlay',W-28-314,84,190,38,'Over the game: '+('on' if on else 'off'),lambda:s.flip('overlay'),'on' if on else 'plain',10);on=s.cfg['markers'];s.button('markers',W-28-516,84,190,38,'Item markers: '+('on' if on else 'off'),lambda:s.flip('markers'),'on' if on else 'plain',10);s.button('copylog',W-28-112,84,112,38,'Copy',s.copy_log,size=10)
        if s.errors:s.problems();return
        s.shape(28,136,W-56,476,t['panel'],t['line'],r=20);s.area('log',28,136,W-56,476,lambda:None)
        if not rows:s.text(52,156,'Every check and move shows up here once the macro runs.',11,t['dim'])
        for i,q in enumerate(rows):s.v.create_text(52,152+i*20,text=console.line(q)[:104],fill=BAD if q in s.log.faults else t['accent'] if q[3] else t['text'],font=('Cascadia Mono',10),anchor='nw')
        if s.back:s.text(W-52,586,f'{s.back} newer lines below',10,t['dim'],anchor='ne')
    errors=False;flown=None;frame_at=0;flights_=(-9.,[])
    def flights(s):
        """Read from disk every two seconds at most: the page is drawn for every new line."""
        if time.monotonic()-s.flights_[0]>2:s.flights_=time.monotonic(),flight.load(s.a.home/'problems')
        return s.flights_[1]
    def problems(s):
        """What the flight recorder kept: a list, and for the chosen one what happened, with the last pictures before it."""
        t=s.t;rows=s.flights();s.shape(28,136,316,476,t['panel'],t['line'],r=20)
        if not rows:s.text(48,156,'Nothing recorded yet.' if s.cfg['flight'] else 'The flight recorder is switched off. Settings, Recovery.',11,t['dim'],width=276);return
        d,q=next((r for r in rows if r[0].name==s.flown),rows[0]);done=sum(r[1].get('recovered') is not None for r in rows);s.text(48,150,f'{done} of {len(rows)} recovered by itself',10,t['dim'])
        for i,(f,r) in enumerate(rows[:12]):
            y=174+i*35;name='flown '+f.name;on=f==d;hot=s.area(name,38,y,296,33,lambda f=f:(setattr(s,'flown',f.name),setattr(s,'frame_at',0)))
            if on or hot or s.focus==name:s.shape(38,y,296,33,mix(t['panel'],t['accent'],.16 if on else .06),t['text'] if s.focus==name else None,r=9)
            s.text(48,y+8,f.name[5:16].replace('.',':'),9,t['dim']);s.text(128,y+7,r['problem'][:28]+('...' if len(r['problem'])>28 else ''),10,BAD if r.get('recovered') is None else None)
        x=356;w=W-28-x;s.shape(x,136,w,476,t['panel'],t['line'],r=20);pics=sorted(d.glob('*.jpg'));n=min(s.frame_at,len(pics)-1)
        if pics:
            def small(f=pics[n]):
                try:im=Image.open(f).convert('RGB');im.thumbnail((400,225));return im
                except OSError:return Image.new('RGB',(400,225),t['line'])
            s.put(x+20,152,small,('flown',str(pics[n])));s.button('older',x+430,152,126,38,'Earlier',lambda:setattr(s,'frame_at',min(len(pics)-1,n+1)),size=10);s.button('newer',x+430,198,126,38,'Later',lambda:setattr(s,'frame_at',max(0,n-1)),size=10);s.text(x+430,250,f'{int(pics[n].name[:4])} s before',11);s.text(x+430,272,f'picture {len(pics)-n} of {len(pics)}',9,t['dim'])
        y=392;spot=q.get('spot');back=q.get('recovered')
        for a,b in (('Problem',q['problem']),('Meaning',q.get('means','-')),('Destination',q.get('going','-')),('It was',f"{states.name(q['state']) if q.get('state') in states.STATES else '-'}, {q.get('why') or '-'}"),('Last place',(fields.title(q['seen'])+f", {q['sure']*100:.0f}% sure" if q.get('seen') and q.get('sure') is not None else 'none recognised')+(f', {spot[0]} from the east, {spot[1]} from the south edge' if spot else '')),('Recovery',(q.get('then') or 'It tries again')+(f'. Back at work after {hourly.spell(back)}' if back is not None else '. Not back at work yet, or stopped')),('Hint',q.get('hint','-'))):
            s.text(x+20,y,a,10,t['dim']);s.text(x+112,y,str(b)[:72]+('...' if len(str(b))>72 else ''),10);y+=29
    def open_flight(s):
        d=s.a.home/'problems'
        try:d.mkdir(parents=True,exist_ok=True);os.startfile(d)
        except OSError as ex:s.message=f'The folder could not be opened: {ex}'
    def copy_log(s):s.r.clipboard_clear();s.r.clipboard_append(s.log.text())
    def page_discord(s):
        t,f=s.t,s.cfg;s.text(28,82,'Discord '+s.side.lower(),20,None,True)
        for i,k in enumerate(('Reports','Commands')):s.button('side '+k,W-28-282+i*146,84,136,38,k,lambda k=k:(setattr(s,'side',k),setattr(s,'note','')),'on' if s.side==k else 'plain',10)
        if s.side=='Commands':s.page_commands();return
        y=s.row(0,'Channel link','Saved. Anyone who has this link can post in the channel, so keep it private.' if f['hook'] else 'No link yet. The steps are below.')
        if f['hook']:s.button('unhook',W-52-148,y+19,148,42,'Remove',s.unhook)
        s.button('hook',W-52-(306 if f['hook'] else 148),y+19,148,42,'Paste link',s.paste_hook)
        s.switch('discord',s.row(1,'Send progress reports','One message per trip, plus graphs every hour, problems and the end of a run.'+(' Changes apply at the next start.' if s.running() else '')))
        s.switch('shots',s.row(2,'Include screenshots','A picture of the game window only. Chat and player names in the game can be visible in it.'))
        y=s.row(3,'Test message',s.note or 'Checks that messages arrive in your channel.');s.button('hooktest',W-52-148,y+19,148,42,'Send test',s.test_hook)
        s.shape(28,500,W-56,112,t['panel'],t['line'],r=20)
        for i,q in enumerate(('In Discord on a computer, open the settings of a channel on your own server.','Choose Integrations, then Webhooks, then New Webhook.','Press Copy Webhook URL, come back here and press Paste link.')):s.text(52,514+i*30,f'{i+1}.',12,t['accent'],True);s.text(78,514+i*30,q,12)
    SITE='https://discord.com/developers/applications'
    def page_commands(s):
        t=s.t;on=bool(s.bot);y=s.row(0,'Bot token',s.note or ('Saved, encrypted for this Windows account. Never show it to anyone.' if on else 'Commands need a bot of your own. The steps are below.'))
        if on:s.button('unbot',W-52-148,y+19,148,42,'Remove',s.remove_bot)
        s.button('bot',W-52-(306 if on else 148),y+19,148,42,'Paste token',s.paste_bot)
        y=s.row(1,'Your server','Opens Discord in the browser, where you pick the server.' if on else 'Paste the token first.')
        if on:s.button('invite',W-52-148,y+19,148,42,'Add bot',lambda:s.busy() or webbrowser.open(bot.invite(s.bot.token)))
        s.row(2,'Connection: '+(s.bot.state if on else 'off'),'Commands work while this app is open. Only you, the owner of the bot, can start, stop or change settings.')
        s.row(3,'Try it','Type /progress in your server for a live view, or /help for all commands.')
        s.shape(28,500,W-56,112,t['panel'],t['line'],r=20);s.button('site',W-52-148,512,148,34,'Open the site',lambda:s.busy() or webbrowser.open(s.SITE),size=10)
        for i,q in enumerate(('Open the Discord developer site, press New Application and give it a name.','On its Bot page press Reset Token, then Copy.','Come back here, press Paste token, then Add bot.')):s.text(52,514+i*30,f'{i+1}.',12,t['accent'],True);s.text(78,514+i*30,q,12)
    def connect(s):
        if s.bot:s.bot.close();s.bot=None
        token=bot.unlock(s.cfg['bot']) if s.cfg['bot'] else ''
        if token:s.bot=bot.Bot(token,View(s))
    def paste_bot(s):
        try:got=bot.parse(s.r.clipboard_get())
        except tk.TclError:got=None
        if not got:s.note='The clipboard holds no bot token. Copy it on the Bot page first.';return
        try:s.cfg['bot']=bot.lock(got)
        except OSError as ex:s.note=str(ex);return
        s.r.clipboard_clear();s.note='Token saved, and removed from the clipboard.';s.connect();s.save()
    def remove_bot(s):s.file.with_name('run.bad.json').unlink(missing_ok=True);s.cfg['bot']='';s.connect();s.note='Token removed from this computer.';s.save()
    def order(s,name,value):
        """A command that changes something, on the window's own thread. Returns (done, what to answer)."""
        f,j,on=s.cfg,s.job,s.running()
        if name=='start':
            if on:return False,'It is already running.'
            s.a.u.keybd_event(0x12,0,0,0);s.start();s.a.u.keybd_event(0x12,0,2,0);return True,s.message          # Windows lets a program change the window in front only after a key press
        if name=='returnat':
            f['percent']=value
            if on:j.percent=value/100
            if s.rep:s.rep.percent=value
            s.save();return True,f'Goes home at {value}% from now on.'
        if name=='pattern':
            book=s.shelf();got=next((k for k in book if k.casefold()==value.strip().casefold()),None)
            if not got:return False,'I do not know that pattern. These exist: '+', '.join(list(book)[:30])
            s.book=book;f['pattern']=got;s.ink=[];s.save();return True,f'{got} is used from the next start.'
        if not on and not s.pending:return False,'It is not running.'
        if name=='stop':s.halt();return True,'Stopping.'
        if not on:return False,'It is still starting. Try again in a moment.'
        j.enough=True;return True,'It brings this bag home, makes honey and then stops.'
    def paste_hook(s):
        try:got=report.parse(s.r.clipboard_get())
        except tk.TclError:got=None
        if not got:s.note='The clipboard holds no Discord webhook link. Copy it in Discord first.';return
        s.cfg.update(hook=got,discord=True);s.note='Link saved. Send a test to check it.';s.save()
    def unhook(s):
        s.cfg.update(hook='',discord=False);s.note='Link removed from this computer.';s.file.with_name('run.bad.json').unlink(missing_ok=True)
        if s.rep and s.rep.hook:s.rep.dead=True
        s.save()
    def test_hook(s):
        if not s.cfg['hook']:s.note='Paste a channel link first.';return
        s.note='Sending...';threading.Thread(target=lambda h=s.cfg['hook']:setattr(s,'note',report.test(h)),daemon=True).start()
    def row(s,i,name,info):
        t=s.t;y=136+i*91;s.shape(28,y,W-56,80,t['panel'],t['line'],r=20);s.text(52,y+15,name,13,None,True);s.text(52,y+43,info,10,t['dim']);return y
    def switch(s,key,y):
        t=s.t;on=s.cfg[key];x=W-52-64;s.area(key,x,y+22,64,36,lambda:s.flip(key))
        s.shape(x,y+22,64,36,t['accent'] if on else t['line'],t['text'] if s.focus==key else None,r=18,line=2);s.shape(x+(32 if on else 4),y+26,28,28,t['on'] if on else t['dim'],shape='Circle')
    def flip(s,key):
        if key=='discord' and not s.cfg['hook']:s.note='Paste a channel link first.';return
        s.cfg[key]=not s.cfg[key];s.save()
        if key=='quests' and s.job:s.job.quests=s.cfg[key]
        if key=='dodge' and s.job:s.job.dodge=s.cfg[key]
        if key=='rejoin' and s.job:s.job.rejoins=s.cfg[key]
        if key=='flight' and s.job:s.job.flight.home=s.a.home/'problems' if s.cfg[key] else None
        if key=='beesmas' and s.job:s.job.events=s.events_now()
        if key=='dock':(s.enter if s.cfg[key] else s.leave)()
        if key=='discord' and s.rep and s.rep.hook:s.rep.dead=not s.cfg[key]
        if key=='repeat' and s.running():s.note='Applies at the next start.'
    # patterns: the map shows Pine Tree Forest from above, 22 by 28 tiles
    MAP=(28,128,384,484);TILE=17.
    def shelf(s):
        out={k:patterns.clean(v) for k,v in patterns.BUILTIN.items()}
        for f in sorted((s.a.home/'patterns').glob('*.py'))[:40]:
            try:
                if f.stat().st_size<200000:out[f.stem]=patterns.from_python(f.read_text(encoding='utf8'))
            except (OSError,ValueError):pass
        return out
    def spot(s,x,y):x0,y0,w,h=s.MAP;return x0+w-5+(x-patterns.MIDDLE[0])*s.TILE,y0+h-4-(y+patterns.MIDDLE[1])*s.TILE
    def tile(s,px,py):x0,y0,w,h=s.MAP;return (px-x0-w+5)/s.TILE+patterns.MIDDLE[0],(y0+h-4-py)/s.TILE-patterns.MIDDLE[1]
    def page_pattern(s):
        t=s.t;x0,y0,w,h=s.MAP;s.text(28,80,'Pattern',20,None,True);book=s.book
        if s.cfg['pattern'] not in book:s.cfg['pattern']='Middle loop'
        grass='#2f7d46';s.shape(x0,y0,w,h,grass,t['line'],r=16)
        for a in range(1,22):
            for b in range(1,28):
                if (a*7+b*5)%11<4:s.v.create_oval(x0+a*17.4-2,y0+b*17-2,x0+a*17.4+2,y0+b*17+2,fill='#4f79d8' if (a+b)%3 else '#e8efe4',outline='')
        for px,py,r in ((60,82,76),(330,34,42),(44,430,62)):s.shape(x0+px-r if px>r else x0,y0+py-r if py>r else y0,min(2*r,w-px+r),2*r if py+r<h else h-py+r,'#1d5234',shape='Circle')
        a,b=s.spot(patterns.EAST[0],patterns.NORTH[1]),s.spot(patterns.EAST[1],patterns.NORTH[0]);s.v.create_rectangle(*a,*b,outline='#ffffff',dash=(4,5))
        s.area('map',x0,y0,w,h,lambda:None);pts=s.ink or book[s.cfg['pattern']];line=[s.spot(*q) for q in pts]
        if not s.ink and math.dist(pts[0],pts[-1])<3:line.append(line[0])
        if len(line)>1:s.v.create_line(*[v for q in line for v in q],fill='#ffffff',width=7,joinstyle='round',capstyle='round',tags='ink');s.v.create_line(*[v for q in line for v in q],fill='#e2701a',width=4,joinstyle='round',capstyle='round',tags='ink')
        s.v.create_oval(line[0][0]-7,line[0][1]-7,line[0][0]+7,line[0][1]+7,fill='#ffffff',outline='#e2701a',width=3)
        s.text(440,88,'Draw a line on the field to make your own.',11,t['dim'])
        names=list(book);n=5;page=max(0,min(s.first,len(names)-n));s.first=page
        for k,name in enumerate(names[page:page+n]):
            y=128+k*50;on=name==s.cfg['pattern'] and not s.ink;hot=s.area('pat '+name,440,y,492,44,lambda name=name:s.take(name))
            s.shape(440,y,492,44,mix(t['panel'],t['text'],.06 if hot else 0),t['accent'] if on else t['text'] if s.focus=='pat '+name else t['line'],r=14,line=2 if on else 1);s.text(460,y+22,name[:40],12,None,on,'w')
            s.text(912,y+22,'Built in' if name in patterns.BUILTIN else 'Yours',10,t['dim'],anchor='e')
        if len(names)>n:s.button('up',440,382,90,34,'Earlier',lambda:s.turn(-n),size=10);s.button('down',538,382,90,34,'More',lambda:s.turn(n),size=10);s.text(642,390,f'{page+1} to {min(len(names),page+n)} of {len(names)}',10,t['dim'])
        if s.ink:s.button('keep',440,430,240,42,'Save drawing',s.keep_ink,'main');s.button('wipe',692,430,240,42,'Clear',lambda:setattr(s,'ink',[]))
        else:s.button('import',440,430,156,42,'Import .py',s.import_pattern);s.button('export',608,430,156,42,'Export .py',s.export_pattern);s.button('file',776,430,156,42,'Show code',s.show_code)
        s.text(440,492,'Which tokens it leaves this line for, and how far, is set under Tokens.',11,t['dim'],width=490)
    def turn(s,d):s.first=max(0,s.first+d)
    def take(s,name):s.ink=[];s.cfg['pattern']=name;s.save()
    def drag(s,e):
        if s.page!='Pattern' or not s.drawing:return
        x,y=s.tile(e.x,e.y);x=min(patterns.EAST[1],max(patterns.EAST[0],x));y=min(patterns.NORTH[1],max(patterns.NORTH[0],y))
        if len(s.ink)<4000 and (not s.ink or math.dist(s.ink[-1],(x,y))>.15):
            if s.ink:s.v.create_line(*s.spot(*s.ink[-1]),*s.spot(x,y),fill='#e2701a',width=5,capstyle='round')
            s.ink.append((x,y))
    def drop(s,e):
        if not s.drawing:return
        s.drawing=False
        try:s.ink=patterns.clean(patterns.simplify(s.ink))
        except ValueError:s.ink=[]
        s.draw()
    def add_pattern(s,name,points):
        name=''.join(q for q in name if q.isalnum() or q in ' -_').strip()[:40]
        if not name:return
        if name in patterns.BUILTIN or name.split('.')[0].upper() in {'CON','PRN','AUX','NUL'}:name+=' 2'
        d=s.a.home/'patterns';d.mkdir(exist_ok=True);f=d/f'{name}.py';n=2
        while f.exists():f=d/f'{name} {n}.py';n+=1
        f.write_text(patterns.to_python(f.stem,points),encoding='utf8');s.ink=[];s.cfg['pattern']=f.stem;s.first=99;s.book=s.shelf();s.save()
    def busy(s):
        if s.running():s.message='Stop the run first, this needs the keyboard.';s.page='Run'
        return s.running()
    def keep_ink(s):
        if s.busy():return
        name=simpledialog.askstring('Save drawing','Name for this pattern',parent=s.r)
        if name is not None:
            try:s.add_pattern(name,s.ink)
            except (OSError,ValueError) as ex:s.tell('Saving failed',str(ex))
    def import_pattern(s):
        if s.busy():return
        f=filedialog.askopenfilename(parent=s.r,title='Import a pattern',filetypes=[('Pattern files','*.py')])
        if not f:return
        try:
            if os.path.getsize(f)>200000:raise ValueError('This file is too large for a pattern')
            s.add_pattern(os.path.splitext(os.path.basename(f))[0],patterns.from_python(open(f,encoding='utf-8-sig').read()))
        except (OSError,ValueError) as ex:s.tell('Import failed',str(ex))
    def export_pattern(s):
        if s.busy():return
        name=s.cfg['pattern'];f=filedialog.asksaveasfilename(parent=s.r,title='Export this pattern',defaultextension='.py',initialfile=name+'.py',filetypes=[('Pattern files','*.py')])
        if f:
            try:open(f,'w',encoding='utf8').write(patterns.to_python(name,s.book[name]))
            except OSError as ex:s.tell('Export failed',str(ex))
    def show_code(s):s.busy() or s.tell(s.cfg['pattern'],patterns.to_python(s.cfg['pattern'],s.book[s.cfg['pattern']]))
    def tell(s,title,text):
        t=s.t;w=tk.Toplevel(s.r,bg=t['bg']);w.title(title);w.transient(s.r);q=tk.Text(w,width=64,height=min(18,text.count(chr(10))+3),bg=t['panel'],fg=t['text'],insertbackground=t['text'],font=('Cascadia Mono',11),relief='flat',padx=16,pady=12,wrap='word');q.insert('1.0',text);q.config(state='disabled');q.pack(padx=14,pady=14);w.bind('<Escape>',lambda e:w.destroy());w.focus_set()
    def page_look(s):
        t=s.t;s.text(28,90,'Look',20,None,True);s.text(28,132,'Theme',12,t['dim'])
        for i,(name,q) in enumerate(THEMES.items()):
            x,y=28+(i%4)*229,160+(i//4)*150;on=s.cfg['theme']==name;hot=s.area('theme '+name,x,y,217,138,lambda name=name:(s.cfg.update(theme=name),s.save()))
            s.shape(x,y,217,138,q['bg'],t['accent'] if on else t['text'] if s.focus=='theme '+name or hot else t['line'],r=20,line=3 if on else 1)
            s.shape(x+16,y+18,185,60,q['panel'],q['line'],r=12)
            for n,k in enumerate(('accent','second','text')):s.shape(x+28+n*32,y+36,24,24,q[k],shape='Hexagon')
            s.shape(x+136,y+37,52,22,q['accent'],r=11);s.text(x+18,y+96,name,12,q['text'],True)
            if on:s.text(x+199,y+99,'In use',10,q['dim'],anchor='ne')
        s.text(28,470,'Slot shape',12,t['dim']);keep=s.cfg['shape']
        for i,k in enumerate(SHAPES):
            x=28+i*304;on=keep==k;s.area('shape '+k,x,498,292,112,lambda k=k:(s.cfg.update(shape=k),s.save()));s.shape(x,498,292,112,t['panel'],t['accent'] if on else t['text'] if s.focus=='shape '+k else t['line'],r=20,line=2 if on else 1)
            s.cfg['shape']=k;s.slot(x+20,518,72,1);s.cfg['shape']=keep;s.text(x+112,542,k,13,None,True)
    # input
    def hit(s,x,y):return s.hit_in(s.areas,x,y)
    def hit_in(s,areas,x,y):return next((q[0] for q in reversed(areas) if q[1]<=x<q[1]+q[3] and q[2]<=y<q[2]+q[4]),None)
    def set_hot(s,n):
        if n!=s.hot:s.hot=n;s.v.config(cursor='hand2' if n else '');s.draw()
    def motion(s,e):
        if not s.drawing:s.set_hot(s.hit(e.x,e.y))
    def run_area(s,n):
        for q in s.tabs+s.areas+s.deck.areas+s.foot.areas+s.low.areas:
            if q[0]==n:q[5]();s.draw();return
    def click(s,e):
        s.v.focus_set();s.focus=None;n=s.hit(e.x,e.y)
        if n=='map':s.ink=[];s.draw();s.drawing=True;s.drag(e)
        else:
            if n and n!='log':s.sounds.play('click')
            s.run_area(n)
    def wheel(s,e):
        n=s.hit(e.x,e.y)
        if n=='log':s.back=max(0,s.back+(3 if e.delta>0 else -3));s.draw()
        elif s.page=='Vision' and s.library:s.ref+=-1 if e.delta>0 else 1;s.draw()
        elif s.page=='Quests' and n and n.startswith('quest'):s.top-=1 if e.delta>0 else -1;s.draw()
        elif n and n[-1] in '+-':s.run_area(n[:-1]+('+' if e.delta>0 else '-'))
    def tab(s,e):
        names=[q[0] for q in s.tabs+s.areas+(s.deck.areas if s.docked else []) if q[0]!='quest row'];i=names.index(s.focus) if s.focus in names else -1 if not e.state&1 else 0
        s.focus=names[(i+(-1 if e.state&1 else 1))%len(names)];s.draw();return 'break'
    def go(s,p):
        s.page=p;s.note='';s.library=False;s.show_page()
        if p=='Pattern':s.book=s.shelf()
    def choose(s,i):s.pick=i
    def set_slot(s,**k):
        i=s.pick;q=s.cfg['slots'][i];q.update(k)
        if s.job and s.running() and s.cards[i] is not None:          # also for the run that is going
            old=next((v for v in s.job.slots if v['key']==str(i+1)),None)
            if old:old.update(when=q['when'],every=q['every'],next=min(old['next'],s.job.state.clock()+q['every']))
            elif q['when']!='off':s.job.slots=s.job.slots+[dict(key=str(i+1),when=q['when'],every=q['every'],picture=s.cards[i],next=0,note='')]
        s.save()
    def step(s,key,d,lo,hi):
        s.cfg[key]=min(hi,max(lo,s.cfg[key]+d))
        if key=='percent' and s.job:s.job.percent=s.cfg[key]/100
        if key=='percent' and s.rep:s.rep.percent=s.cfg[key]
        s.save()
    # game
    def running(s):return bool(s.thread and s.thread.is_alive())
    def reach_game(s,then):
        """Bring Roblox to the front, then call then(window). Gives up after ten seconds."""
        if s.running() or s.pending:return
        if s.reading:s.message='The game is being read right now. Try again in a moment.';s.draw();return
        if s.classic and s.classic.winfo_exists():s.message='Close the classic tools first, both listen to F8.';s.page='Run';s.draw();return
        a=s.a;m=a.available_players()
        if len(m)!=1:s.message='Open Bee Swarm in Roblox first.' if not m else 'Several Roblox windows are open. Keep only the Bee Swarm one.';s.page='Run';s.draw();return
        s.pending=(m[0],then,time.monotonic()+10);s.message='Switching to Roblox. If it stays behind, click it.'
        if a.u.IsIconic(m[0]):a.u.ShowWindow(m[0],9)
        a.u.SetForegroundWindow(m[0])
    def others(s):
        """Another open Amber Trail, also an older one: F8 reaches all of them, and two macros at once fight over the keys."""
        a=s.a;out=[]
        @c.WINFUNCTYPE(a.w.BOOL,a.w.HWND,a.w.LPARAM)
        def look(h,_):
            b=c.create_unicode_buffer(80);a.u.GetWindowTextW(h,b,80);pid=a.w.DWORD();a.u.GetWindowThreadProcessId(h,c.byref(pid))
            if re.match(r'Amber Trail \d+\.\d',b.value) and pid.value!=os.getpid() and a.u.IsWindowVisible(h):out.append(b.value)
            return True
        a.u.EnumWindows(look,0);return out
    def start(s):
        s.page='Run'
        if (q:=s.others()):s.message=f'{q[0]} is open as well. Close that window first, both listen to F8.';s.draw();return
        s.reach_game(s.begin)
    def client(s,h):
        a=s.a;r=a.w.RECT();p=a.w.POINT();a.u.GetClientRect(h,c.byref(r));a.u.ClientToScreen(h,c.byref(p));return p.x,p.y,r.right,r.bottom
    def scan(s):s.reach_game(s.scanned)
    def scanned(s,h):
        s.v.after(350,lambda:s.keep_scan(h))
    def keep_scan(s,h):
        if s.a.player()!=h:s.message='The scan was interrupted. Keep Roblox in front and scan again.';s.page='Run';s.draw();return
        got=hotbar.read(*screen.client(h));n=0
        for i,im in enumerate(got):
            if im is None:continue
            n+=1;old=s.cards[i]
            if old is not None and not hotbar.same(old,im) and hotbar.ready(im):s.cfg['slots'][i]['when']='off'        # another item now: ask again before using it
            if old is None or hotbar.ready(im) or not hotbar.ready(old):s.cards[i]=im;Image.fromarray(im).save(s.picture(i))
        s.message=f'{n} of 7 slots read from the screen.' if n else 'No hotbar found. Close menus in the game and scan again.';s.page='Slots' if n else 'Run';s.save();s.front()
    def front(s):s.r.lift();s.r.attributes('-topmost',True);s.r.after(250,lambda:s.r.attributes('-topmost',False));s.r.focus_force()
    def begin(s,h):
        import pinerun
        a=s.a;s.stop.clear();f=s.cfg
        slots=[dict(key=str(i+1),when=q['when'],every=q['every'],picture=s.cards[i]) for i,q in enumerate(f['slots']) if q['when']!='off' and s.cards[i] is not None]
        own=None if f['pattern']=='Middle loop' else s.shelf().get(f['pattern']);reach=FAR[f['reach']]
        asked=[0];down=[0]
        def wake():
            """After a pause: is the game in front again? Asked once to come forward, then it is the user's click that counts."""
            if a.u.GetForegroundWindow()==h:asked[0]=0;return True
            if not asked[0]:
                asked[0]=1
                if a.u.IsIconic(h):s.bring(h)
                a.u.keybd_event(0x12,0,0,0);a.u.SetForegroundWindow(h);a.u.keybd_event(0x12,0,2,0);time.sleep(.3)          # Windows lets a program change the window in front only after a key press
                if a.u.GetForegroundWindow()!=h:s.message='Click the game to go on.'
            return False
        def ours(front):pid=a.w.DWORD();a.u.GetWindowThreadProcessId(front,c.byref(pid));return pid.value==os.getpid()
        def away():
            """Held because another window is in front. From this app it goes back by itself once nobody uses it any more; another program is never pushed aside."""
            front=a.u.GetForegroundWindow()
            if front==h and not a.u.IsIconic(h):return True
            if not a.u.IsWindow(h):s.stop.set();return False
            if a.u.IsIconic(h):
                down[0]=down[0] or time.monotonic()
                if s.cfg['back'] and time.monotonic()-down[0]>1.5:down[0]=0;s.log.add('The game was minimised, bringing it back',True);s.bring(h)
                elif not s.cfg['back'] and not s.message.startswith(AWAY):s.before,s.message=s.message,AWAY+' Open the game to go on.'
                return False
            down[0]=0
            if front and ours(front):
                if time.monotonic()-s.touched>1.5:a.u.SetForegroundWindow(h)
            elif not s.message.startswith(AWAY):s.before,s.message=s.message,AWAY+' Click the game to go on.'
            return False
        def check():
            if s.stop.is_set():raise a.Finished('Stopped')
            if job.state.hold.is_set() and job.grounded():
                job.rest(s.stop.is_set,wake)
                if s.stop.is_set():raise a.Finished('Stopped')
            if s.refit and job.grounded():job.rest(s.stop.is_set,lambda:(s.refit and s.bring(h)) or True,'the window gets another size')
            front=a.u.GetForegroundWindow()
            if not front:          # Windows is between two windows: that lasts an instant
                end=time.monotonic()+.6
                while not (front:=a.u.GetForegroundWindow()) and time.monotonic()<end and not s.stop.is_set():time.sleep(.02)
                if front==h:job.regrip()
            if front!=h or a.u.IsIconic(h):
                if not a.u.IsWindow(h):raise a.Finished('Stopped because Roblox was closed')
                if not ours(front) or a.u.IsIconic(h) or s.docked and job.grounded():          # no key may reach another window: stand still until the game is in front again
                    job.rest(s.stop.is_set,away,'the game is not in front');s.message=s.before if s.message.startswith(AWAY) else s.message
                    if s.stop.is_set():raise a.Finished('Stopped')
                    return
                # This app was opened. Keys only reach the window in front, so the game goes back there and the app is laid over it instead.
                s.wanted=True;a.u.SetForegroundWindow(h);end=time.monotonic()+1.5
                while a.u.GetForegroundWindow()!=h:
                    if s.stop.is_set():raise a.Finished('Stopped')
                    if time.monotonic()>end:raise a.Finished('Stopped because Roblox is no longer in front')
                    time.sleep(.01)
                time.sleep(.05);job.regrip()
        rep=None
        def say(t):
            s.events.put((job,t));s.log.add(t,True)
            if rep:rep.note(t)
        job=pinerun.Pine(h,check,say,f['speed'],f['percent'],slots,f['glider'],own,reach,s.log.add);s.job=job;job.farm=None if f['field']=='pinetree' else f['field'];job.off=('redboost',) if f['boost']=='off' else ();job.records=s.a.home/'navigation';job.events,job.diary=s.events_now(),beesmas.Diary(s.a.home/'events.json');job.quests=f['quests'];job.dodge=f['dodge'];job.ranked=f['ranked'];job.rejoins=f['rejoin'];job.flight.home=s.a.home/'problems' if f['flight'] else None;job.skip,job.givers,job.order,job.unwanted=tuple(f['skip']),tuple(f['givers']),tuple(f['order']),tuple(f['unwanted']);job.seen_quests=s.keep_quests;job.settle(f['hive']);job.care=vision.MODES[f['mode']];job.own=s.refs;s.rested=job.paused();s.session=int(time.time());s.kept_at=time.monotonic();s.was='idle';s.started=time.monotonic()
        s.rep=rep=report.Reporter(f['hook'],job,f['percent'],lambda:report.picture(h) if f['shots'] else None,lambda:hourly.read(h)) if f['discord'] and f['hook'] else report.Reporter('',job,f['percent'],count=lambda:hourly.read(h))
        job.trouble=s.log.fault;s.log.keep(s.a.home/'log.txt');s.log.add('Started',True)
        s.game=h;s.box=None;s.wanted=False;s.land();s.failed=False
        s.log.add('F7 makes the game larger and smaller' if s.docked else 'F7 shows and hides the app over the game')
        if s.docked:a.u.SetWindowLongW(s.frame(),-20,a.u.GetWindowLongW(s.frame(),-20)|0x8000000)          # clicks on the dashboard leave the game in front
        def work():
            end='One trip done'
            try:
                if not s.docked or not s.put_game(h):
                    if s.docked:s.log.add('The game could not be put into the dashboard, so it gets a window of its own',True)
                    q=s.dock.adapt(h,f['window']);s.log.add(f'The game is {q[2]} x {q[3]}, display scale {screen.scale(h)*100:.0f}%')
                job.run(once=not f['repeat'])
            except a.Finished as ex:end=str(ex);job.state.enter('idle',end)
            except pinerun.Lost as ex:end=f'Stopped safely: {ex}';job.flight.keep(job,end,'The run ended');job.state.enter('error',end);s.log.fault(end)
            except Exception as ex:end=f'Stopped: {type(ex).__name__}: {ex}';job.flight.keep(job,end,'The run ended');job.state.enter('error',end);s.log.fault(end+'\n'+traceback.format_exc()[-1500:])
            else:job.state.enter('idle',end)
            finally:job.release();s.log.add(end,True);s.ended=time.monotonic();s.events.put((job,end));rep and rep.finish(end)
        s.thread=threading.Thread(target=work,daemon=True);s.thread.start()
    def halt(s):
        if s.pending:s.pending=None;s.message='Start cancelled.'
        s.stop.set()
    # the app over the running game: it takes clicks but never the focus, and stays out of the macro's captures
    box=box_new=None
    def frame(s):return s.a.u.GetAncestor(s.r.winfo_id(),2)
    def peek(s):
        if s.docked:s.resize_view(big=not s.cfg['big']);return
        if not s.running():s.r.deiconify();s.front();return
        u,h=s.a.u,s.frame()
        if s.shown and not u.IsIconic(h):s.shown=False;u.SetWindowPos(h,c.c_void_p(-2),0,0,0,0,0x13);u.SetWindowPos(h,s.game,0,0,0,0,0x13);return          # behind the game
        u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)|0x8000000)
        if not u.SetWindowDisplayAffinity(h,0x11):s.land();s.log.add('This Windows version cannot hide the app from the macro, so it stays behind the game');return
        if u.IsIconic(h):u.ShowWindow(h,4)
        s.narrow(s.client(s.game)[2]<1500)
        x,y,a,b=s.client(s.game);r=s.a.w.RECT();u.GetWindowRect(h,c.byref(r));s.shown=True;u.SetWindowPos(h,c.c_void_p(-1),max(x,x+a-(r.right-r.left)-12),y+max(0,min(90,b-(r.bottom-r.top))),0,0,0x51)
    def narrow(s,on):
        """Without the side bar over a small game window: the macro needs a free spot there to swing the tool."""
        if on and s.nav.winfo_manager():s.nav.pack_forget();s.r.update_idletasks()
        elif not on and not s.nav.winfo_manager():s.nav.pack(side='left',before=s.v);s.r.update_idletasks()
    def land(s):
        """Back to a normal window, without the pieces that belong to a run."""
        for q in (s.over,s.marks):
            if q:q.close()
        s.over=s.marks=None;u,h=s.a.u,s.frame()
        if not s.docked:s.narrow(False)
        u.SetWindowDisplayAffinity(h,0x11 if s.eye.on.is_set() and not s.running() else 0);u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)&~0x8000000)
        if s.shown:s.shown=False;u.SetWindowPos(h,c.c_void_p(-2),0,0,0,0,0x13)
    def halt_f9(s):
        # F9 also opens the Roblox developer console, which would hide the game. Close it again.
        if not s.running() and not s.reading:return
        s.halt();u=s.a.u
        def close():
            if s.a.player():u.keybd_event(120,u.MapVirtualKeyW(120,0),0,0);s.r.after(80,lambda:u.keybd_event(120,u.MapVirtualKeyW(120,0),2,0))
        s.r.after(500,close)
    def open_classic(s):
        if s.running():s.message='Stop the run before opening the classic tools.';s.page='Run';return
        if s.classic and s.classic.winfo_exists():s.classic.lift();return
        s.classic=tk.Toplevel(s.r);s.a.App(s.classic)
    def tick(s):
        try:
            busy=bool(s.classic and s.classic.winfo_exists())
            for f,do in ((6,s.pause),(7,s.peek),(8,s.halt if s.running() or s.pending or s.reading else s.start),(9,s.halt_f9)):
                down=bool(s.a.u.GetAsyncKeyState(111+f)&32768)
                if down and not s.keys.get(f) and not (busy and f<9):do()
                s.keys[f]=down
            while not s.events.empty():
                job,t=s.events.get()
                if isinstance(t,tuple):          # the game stands in the dashboard, or did not fit
                    if t[1]:s.cut(t[1])
                    else:s.failed=True;s.leave()
                    continue
                if job is s.job:s.message=t+('' if t.endswith(('.','!')) else '.')
            while not s.todo.empty():
                name,value,box=s.todo.get();box.append(s.order(name,value))
            if s.pending:
                h,then,until=s.pending
                if s.a.player()==h:s.pending=None;then(h)
                elif time.monotonic()>until:s.pending=None;s.message='Could not switch to Roblox. Click the game, then press F8.'
            s.settle_view();s.keep_up()
            if s.wanted:
                s.wanted=False
                if s.running() and not s.shown and not s.docked:s.peek()
            if s.game and s.running():          # switches also work during a run
                box=s.client(s.game)
                if s.box is not None and box!=s.box and box==s.box_new and box[2]>600:          # the game window was moved and stands still again
                    for q in (s.over,s.marks):
                        if q:q.close()
                    s.over=s.marks=None;s.box=box
                s.box=s.box or box;s.box_new=box
                if s.cfg['markers'] and not s.marks:import pinerun;s.marks=console.Markers(s.a.u,s.r,s.client(s.game),pinerun.screen)
                if s.cfg['overlay'] and not s.over and not s.docked:
                    s.over=console.Overlay(s.a.u,s.r,s.client(s.game),s.t)
                    if not s.over.ok:s.log.add('This Windows version cannot hide the console from the macro, so it is only shown in the app')
            if s.over:
                away=bool(s.job and s.job.state.key=='paused' and not s.shown and s.a.u.GetForegroundWindow()!=s.game)
                if away!=s.away:s.away=away;s.over.w.attributes('-alpha',0. if away else .88)          # paused and busy elsewhere: out of the way
                s.over.show(s.log)
                if not s.cfg['overlay']:s.over.close();s.over=None
            if s.marks:
                s.marks.gap=1000//vision.MODES[s.cfg['mode']]['fps']
                s.marks.show(s.job.sight if s.running() else None)
                if not s.cfg['markers']:s.marks.close();s.marks=None
            if s.game and not s.running() and time.monotonic()-s.ended>(0 if s.shown else 6):s.game=None;s.land()
            j=s.job
            if j and j.slot!=s.cfg['hive'] and (j.slot is not None or s.running()):s.cfg['hive']=j.slot;s.save()
            if s.aside_done:do,s.aside_done=s.aside_done,None;do();s.draw()
            s.follow_run();s.look_on()
            sig=(s.reading,s.page=='Quests' and id(s.logged),s.page=='Console' and s.log.n,s.message,s.note,s.rep and s.rep.error,s.page=='Discord' and s.bot and s.bot.state,bool(s.pending),s.running(),int(time.monotonic()) if s.running() else 0,j and (j.stage,j.tokens,j.cycles,j.bags,round(j.level,2),j.state.key,j.state.hold.is_set(),j.trip and (j.trip.step,j.trip.back,j.trip.spot)),s.holed,s.cfg['big'],s.errors and len(s.log.faults))
            if sig!=s.sig and not s.drawing:s.sig=sig;s.draw()
        except tk.TclError:return
        except Exception as ex:s.message=f'Problem: {ex}'
        s.r.after(50,s.tick)
    def follow_run(s):
        """Sounds for what just happened, and the session kept on disk every minute, so that a crash loses little."""
        j=s.job
        if not j:return
        k=j.state.key
        if k!=s.was:
            if s.running() and (name:='field' if k=='gather' and s.was in('verify','locate','travel') else 'full' if k=='full' else 'done' if s.was=='convert' and k not in('paused','error','idle') else None):s.sounds.play(name)
            s.was=k
        if s.session and (over:=not s.running() or time.monotonic()-s.kept_at>60):
            live=s.running();s.kept_at=time.monotonic();s.past.put(history.entry(s.rep.stats if s.rep else None,j,s.session,s.worked(),s.cfg['field'],'' if live else s.message))
            if not live:s.session=None
    def look_on(s):
        """The eye works while its page is open and only then. The window is left out of its pictures, so it looks through it at the game."""
        want=s.page=='Vision' and s.r.state()!='iconic'
        if want!=s.eye.on.is_set():
            if not s.running():s.a.u.SetWindowDisplayAffinity(s.frame(),0x11 if want else 0)
            (s.eye.on.set if want else s.eye.on.clear)()
        if want:
            s.eye.job=s.job if s.running() else None;s.eye.care=vision.MODES[s.cfg['mode']];s.eye.boxes=s.cfg['boxes']
            if s.eye.view is not s.view:
                s.view=s.eye.view;s.draw()
    def animate(s):
        now=time.monotonic();dt,s.last=now-s.last,now;behind=bool(s.game) and s.running() and not s.shown and not s.docked and s.a.u.GetForegroundWindow()==s.game;fps=vision.MODES[s.cfg['mode']]['fps']
        try:
            if s.r.state()=='iconic' or behind:
                fps=2
                if behind and s.page=='Run' and s.comb.shown!=s.comb.goal:s.comb.shown=s.comb.goal;s.comb.drops=[];s.jar.paste(s.comb.frame(True));s.v.itemconfigure(s.pct,text=f'{s.comb.shown*100:.0f}%')          # maybe on a second screen: right, but without motion
            elif s.cfg['animate']:
                goal=84+NAV*[k for k,_ in PAGES].index(s.page)
                if s.slide is not None and s.slide!=goal:s.slide=goal if abs(goal-s.slide)<.7 else s.slide+(goal-s.slide)*min(1,dt*15);s.nav.coords(s.navs[0],10,round(s.slide))
                if s.running() and s.mark:r=4+1.6*math.sin(now*3.4);s.v.coords(s.mark,38-r,37-r,38+r,37+r)
                if s.page=='Run':
                    was=s.comb.shown;s.comb.step(dt)
                    if s.comb.shown or was or s.comb.drops:s.jar.paste(s.comb.frame());s.v.itemconfigure(s.pct,text=f'{s.comb.shown*100:.0f}%' if s.job else '-',fill=s.t['on'] if s.comb.shown>.5 else s.t['text'])
                    elif s.slide==goal and not s.running():fps=8
                elif s.slide==goal:fps=8
            else:fps=4
        except tk.TclError:return
        s.r.after(max(5,int(1000/fps-(time.monotonic()-now)*1000)),s.animate)
    def close(s):
        s.stop.set();s.eye.end()
        if s.bot:s.bot.close()
        if s.thread:
            s.thread.join(3)
            if s.session:
                s.kept_at=0;s.message=s.job.state.why if not s.running() and s.job.state.why else 'The app was closed'
                try:s.follow_run()
                except Exception:pass          # closing must not fail
        if s.rep:s.r.withdraw();s.rep.thread.join(5)          # let the last report out
        s.dock.restore()
        s.r.destroy()
class View:
    """What the bot may see and do."""
    def __init__(s,w):s.w=w
    job=property(lambda s:s.w.job);stats=property(lambda s:s.w.rep and s.w.rep.stats);cfg=property(lambda s:s.w.cfg);log=property(lambda s:s.w.log)
    def running(s):return s.w.running()
    def seconds(s):return s.w.worked()
    def snap(s):m=s.w.a.available_players();return report.picture(m[0]) if len(m)==1 else None
    def act(s,name,value=None):
        box=[];s.w.todo.put((name,value,box));end=time.monotonic()+5
        while not box:
            if time.monotonic()>end:return False,'The app did not answer.'
            time.sleep(.05)
        ok,text=box[0]
        if ok and name in('start','stop'):
            end=time.monotonic()+12
            while time.monotonic()<end and s.w.running()!=(name=='start'):
                if name=='start' and not s.w.pending and time.monotonic()>end-10:break
                time.sleep(.1)
            ok=s.w.running()==(name=='start');text=('Started.' if name=='start' else 'Stopped.') if ok else s.w.message
        return ok,text
def main(app):
    root=tk.Tk();root.tk.call('tk','scaling',96/72);w=Window(root,app)          # the layout counts in pixels, so the text has to as well
    def broken(kind,ex,trace):w.message=f'That did not work: {ex or kind.__name__}';w.log.fault(w.message+'\n'+''.join(traceback.format_exception(kind,ex,trace))[-1500:])
    root.report_callback_exception=broken
    def ready():
        if os.getenv('AMBER_MANAGED'):
            try:(app.home/'Updates'/f'ready-{VERSION}').touch()
            except OSError:pass
    root.after(400,ready);root.mainloop()
