"""Amber Trail window. Everything is drawn on one canvas from antialiased pieces, so themes and slot shapes apply everywhere."""
import ctypes as c,json,math,os,queue,threading,time,tkinter as tk,webbrowser
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageTk
import beesmas,bot,console,hotbar,hourly,patterns,report
from report import clock
from tkinter import filedialog,simpledialog
VERSION='5.7.4'
W,H=960,640
THEMES={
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
REACH=[('free','Free'),('near','Near the line'),('line','Line only')]
STEPS=[10,15,20,30,45,60,90,120,180,240,300,420,600,900,1200,1800,3600]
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
class Window:
    def __init__(s,root,app):
        s.r,s.a=root,app;s.file=app.home/'run.json';s.cfg=dict(percent=95,speed=18.,repeat=True,theme='Pine',shape='Rounded',glider=True,pattern='Middle loop',reach='free',discord=False,hook='',bot='',shots=True,overlay=True,markers=True,beesmas=False,slots=[dict(when='off',every=60) for _ in range(7)])
        s.load();s.page='Run';s.pick=0;s.job=None;s.thread=None;s.stop=threading.Event();s.started=0;s.ended=0;s.pending=None;s.classic=None;s.rep=None;s.note='';s.log=console.Log();s.over=s.marks=s.game=None;s.back=0;s.shown=s.wanted=False
        s.events=queue.Queue();s.message='Ready. Stand on your hive pad and press Start.';s.hot=None;s.keys={};s.ink=[];s.drawing=False;s.first=0;s.book={};s.images=[];s.areas=[];s.sig=None;s.focus=None
        s.cards=[s.card(i) for i in range(7)];s.side='Reports';s.todo=queue.Queue();s.bot=None;s.connect()
        root.title(f'Amber Trail {VERSION}');root.resizable(False,False)
        s.v=tk.Canvas(root,width=W,height=H,highlightthickness=0,bd=0,takefocus=1);s.v.pack()
        s.v.bind('<Motion>',s.motion);s.v.bind('<Leave>',lambda e:s.set_hot(None));s.v.bind('<Button-1>',s.click);s.v.bind('<B1-Motion>',s.drag);s.v.bind('<ButtonRelease-1>',s.drop);s.v.bind('<MouseWheel>',s.wheel)
        for k in ('<Tab>','<Shift-Tab>'):s.v.bind(k,s.tab)
        for k in ('<Return>','<space>'):s.v.bind(k,lambda e:s.run_area(s.focus))
        root.protocol('WM_DELETE_WINDOW',s.close);s.v.focus_set();s.draw();s.tick()
    # settings
    def load(s):
        try:
            d=json.loads(s.file.read_text(encoding='utf8'));f=s.cfg
            f['percent']=min(100,max(5,int(d['percent'])));f['speed']=min(60.,max(10.,float(d['speed'])));f['repeat']=bool(d['repeat'])
            if d['theme'] in THEMES:f['theme']=d['theme']
            if d['shape'] in SHAPES:f['shape']=d['shape']
            f['glider']=bool(d.get('glider',True));f['reach']=d.get('reach') if d.get('reach') in dict(REACH) else 'free'
            f['hook']=report.parse(report.BASE+str(d.get('hook'))) or '';f['discord']=bool(d.get('discord')) and bool(f['hook']);f['bot']=str(d.get('bot') or '');f['shots']=bool(d.get('shots',True));f['overlay']=bool(d.get('overlay',True));f['markers']=bool(d.get('markers',True));f['beesmas']=bool(d.get('beesmas'))
            if d.get('pattern') in s.shelf():f['pattern']=d['pattern']
            for q,n in zip(f['slots'],d['slots']):
                if n['when'] in dict(MODES):q.update(when=n['when'],every=min(3600,max(10,int(n['every']))))
        except (OSError,ValueError,KeyError,TypeError):pass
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
    def put(s,x,y,im):
        t=ImageTk.PhotoImage(im);s.images.append(t);s.v.create_image(x,y,image=t,anchor='nw')
    def shape(s,x,y,w,h,fill,edge=None,r=14,shape='Rounded',line=1,**k):s.put(x,y,piece(shape,int(w),int(h),fill,edge,line,r,**k))
    def text(s,x,y,t,size=11,color=None,bold=False,anchor='nw',width=None):
        s.v.create_text(x,y,text=t,fill=color or s.t['text'],font=('Segoe UI Variable Display Semibold' if bold else 'Segoe UI Variable Text',size),anchor=anchor,**({'width':width} if width else {}))
    def area(s,name,x,y,w,h,do):s.areas.append((name,x,y,w,h,do));return s.hot==name
    def button(s,name,x,y,w,h,label,do,kind='plain',size=11):
        t=s.t;hot=s.area(name,x,y,w,h,do);fill={'main':t['accent'],'plain':t['panel'],'on':t['accent']}[kind]
        fill=mix(fill,t['text'] if kind=='plain' else '#ffffff',.08 if hot else 0)
        s.shape(x,y,w,h,fill,t['text'] if s.focus==name else t['line'] if kind=='plain' else None,r=min(14,h//2),line=2 if s.focus==name else 1)
        s.text(x+w/2,y+h/2,label,size,t['on'] if kind!='plain' else t['text'],True,'center')
    def stepper(s,name,x,y,value,down,up,w=190):
        s.button(name+'-',x,y,38,38,'−',down,size=14);s.text(x+w/2,y+19,value,13,None,True,'center');s.button(name+'+',x+w-38,y,38,38,'+',up,size=14)
    def draw(s):
        s.t=t=THEMES[s.cfg['theme']];s.v.delete('all');s.v.config(bg=t['bg']);old=s.images;s.images=[];s.areas=[]
        s.put(28,24,piece('Hexagon',34,34,t['accent'],None,1,0));s.put(39,35,piece('Hexagon',12,12,t['bg'],None,1,0))
        s.text(74,24,'Amber Trail',17,None,True);x=250
        for p in ('Run','Pattern','Slots','Console','Discord','Settings','Look'):
            on=s.page==p;hot=s.area('page '+p,x,24,67,34,lambda p=p:s.go(p))
            if on or hot or s.focus=='page '+p:s.shape(x,24,67,34,t['panel'] if on else mix(t['bg'],t['panel'],.6),t['text'] if s.focus=='page '+p else None,r=17)
            s.text(x+33,41,p,11,t['text'] if on else t['dim'],on,'center');x+=71
        busy=s.running() or s.pending
        s.button('start',W-28-168,20,168,42,'Stop   F8' if busy else 'Start   F8',s.halt if busy else s.start,'main',12)
        getattr(s,'page_'+s.page.lower())();old.clear()
    def page_run(s):
        t,j=s.t,s.job;live=s.running();stage=j.stage if live and j else ''
        s.shape(28,88,W-56,196,t['panel'],t['line'],r=20)
        s.text(56,110,'Current trip',10,t['dim']);s.text(56,130,s.message,15,None,True,width=W-112)
        if live and s.rep and s.rep.hook:s.text(W-56,110,f'Discord: {s.rep.error}' if s.rep.error else 'Reporting to Discord',10,t['dim'],anchor='ne')
        elif not live:s.text(W-56,110,'F7 opens this window over the game, also during a run',10,t['dim'],anchor='ne')
        names=[q[0] for q in STAGES];at=names.index(stage) if stage in names else -1;x0,gap=110,(W-220)/4;y=216
        s.v.create_line(x0,y,x0+4*gap,y,fill=t['line'],width=3)
        if at>0:s.v.create_line(x0,y,x0+at*gap,y,fill=t['accent'],width=3)
        for i,(k,label) in enumerate(STAGES):
            x=x0+i*gap;now=i==at;done=i<at;R=20 if now else 13
            s.shape(x-R,y-R,2*R,2*R,t['accent'] if now or done else t['panel'],None if now or done else t['dim'],shape='Hexagon',line=2)
            if now:s.shape(x-6,y-6,12,12,t['panel'],shape='Circle')
            s.text(x,y+36,'Fly home' if k=='home' and s.cfg['glider'] else label,11,t['text'] if now else t['dim'],now,'center')
        s.shape(28,304,292,308,t['panel'],t['line'],r=20);s.text(56,324,'Backpack',10,t['dim'])
        level=j.level if j else 0.
        s.shape(90,352,168,168,t['bg'],t['line'],shape='Hexagon',line=3,level=round(level,2),liquid=t['accent']);s.text(174,436,f'{level*100:.0f}%',24,t['text'] if level<.5 else t['on'],True,'center')
        s.text(174,560,f"Returns home at {s.cfg['percent']}%",11,t['dim'],anchor='center')
        spent=(time.monotonic() if live else s.ended)-s.started if s.started else 0
        for i,(value,label) in enumerate([(clock(spent),'Time running'),(str(j.cycles if j else 0),'Honey trips'),(str(j.tokens if j else 0),'Tokens reached'),(str(j.bags if j else 0),'Bags lost')]):
            x=340+(i%2)*300;yy=304+(i//2)*100;s.shape(x,yy,292,88,t['panel'],t['line'],r=20);s.text(x+24,yy+14,value,20,None,True);s.text(x+24,yy+52,label,10,t['dim'])
        s.shape(340,504,592,108,t['panel'],t['line'],r=20);active=[(i,q) for i,q in enumerate(s.cfg['slots']) if q['when']!='off']
        if not active:
            s.text(364,540,'No slots in use yet.',12,t['dim']);s.button('goslots',760,536,148,42,'Set up slots',lambda:s.go('Slots'))
        for n,(i,q) in enumerate(active):s.slot(364+n*78,520,64,i);s.text(396+n*78,598,s.slot_note(i),8,t['dim'],anchor='center')
    def slot_note(s,i):
        q=s.cfg['slots'][i]
        if s.running() and s.job:
            for k in s.job.slots:
                if k['key']==str(i+1) and k['note']:return {'used':f"used {k.get('used',0)}x",'empty or cooling down':'waiting','different item, not pressed':'item moved'}[k['note']]
        return {'arrive':'arrival','hive':'hive','off':'off'}.get(q['when']) or span(q['every'])
    def slot(s,x,y,size,i,ring=None):
        t=s.t;im=s.cards[i];s.shape(x,y,size,size,mix(t['panel'],t['text'],.07),ring or t['line'],r=size//5,shape=s.cfg['shape'],line=3 if ring else 1)
        if im is None:s.text(x+size/2,y+size/2,str(i+1),size//4,t['dim'],True,'center');return
        k=int(size*(.62 if s.cfg['shape']!='Rounded' else .8));s.put(int(x+(size-k)/2),int(y+(size-k)/2),hotbar.art(im).resize((k,k),Image.Resampling.LANCZOS))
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
        t,f=s.t,s.cfg;s.text(28,82,'Settings',20,None,True);on=f['beesmas'];s.text(W-28-200,95,'Collects '+', '.join(beesmas.STOPS[k][0] for k in beesmas.READY),10,t['dim'],anchor='ne')
        s.button('beesmas',W-28-186,84,186,38,'Extra stops: '+('on' if on else 'off'),lambda:s.flip('beesmas'),'on' if on else 'plain',10)
        rows=[('Return home at','How full the backpack gets before going back to the hive.','percent',f"{f['percent']}%",5,5,100),('Walking speed','Your speed without buffs, in studs per second. It only sets a starting guess.','speed',f"{f['speed']:g}",1,10,60)]
        for i,(name,info,key,value,step,lo,hi) in enumerate(rows):
            y=s.row(i,name,info);s.stepper(key,W-52-190,y+21,value,lambda key=key,d=-step,lo=lo,hi=hi:s.step(key,d,lo,hi),lambda key=key,d=step,lo=lo,hi=hi:s.step(key,d,lo,hi))
        s.switch('glider',s.row(2,'I have a glider or parachute','On: flies with the red and blue cannons. Off: walking only. Not finished: it does not reach the field yet.'))
        s.switch('repeat',s.row(3,'Keep going','Repeats trips until you press F8. Off: makes one trip and stops at the hive.'))
        y=s.row(4,'Classic tools','Route editor, custom samples and the older walking modes.');s.button('classic',W-52-148,y+19,148,42,'Open',s.open_classic)
        try:note=(s.a.home/'Updates'/'notice.txt').read_text(encoding='utf-8-sig').strip()[:90] if os.getenv('AMBER_MANAGED') else 'Standalone build'
        except OSError:note=''
        s.text(28,602,f'Version {VERSION}.  {note}',10,t['dim'])
    ROWS=22
    def page_console(s):
        t=s.t;s.text(28,82,'Console',20,None,True);on=s.cfg['overlay'];s.back=min(s.back,max(0,len(s.log.rows)-s.ROWS))
        s.button('overlay',W-28-314,84,190,38,'Over the game: '+('on' if on else 'off'),lambda:s.flip('overlay'),'on' if on else 'plain',10);on=s.cfg['markers'];s.button('markers',W-28-516,84,190,38,'Item markers: '+('on' if on else 'off'),lambda:s.flip('markers'),'on' if on else 'plain',10);s.button('copylog',W-28-112,84,112,38,'Copy',s.copy_log,size=10)
        s.shape(28,136,W-56,476,t['panel'],t['line'],r=20);s.area('log',28,136,W-56,476,lambda:None);rows=s.log.last(s.ROWS,s.back)
        if not rows:s.text(52,156,'Every check and move shows up here once the macro runs.',11,t['dim'])
        for i,q in enumerate(rows):s.v.create_text(52,152+i*20,text=console.line(q)[:104],fill=t['accent'] if q[3] else t['text'],font=('Cascadia Mono',10),anchor='nw')
        if s.back:s.text(W-52,586,f'{s.back} newer lines below',10,t['dim'],anchor='ne')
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
        if on:s.button('invite',W-52-148,y+19,148,42,'Add bot',lambda:webbrowser.open(bot.invite(s.bot.token)))
        s.row(2,'Connection: '+(s.bot.state if on else 'off'),'Commands work while this app is open. Only you, the owner of the bot, can start, stop or change settings.')
        s.row(3,'Try it','Type /progress in your server for a live view, or /help for all commands.')
        s.shape(28,500,W-56,112,t['panel'],t['line'],r=20);s.button('site',W-52-148,512,148,34,'Open the site',lambda:webbrowser.open(s.SITE),size=10)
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
    def remove_bot(s):s.cfg['bot']='';s.connect();s.note='Token removed from this computer.';s.save()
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
            f['pattern']=got;s.ink=[];s.save();return True,f'{got} is used from the next start.'
        if not on and not s.pending:return False,'It is not running.'
        if name=='stop':s.halt();return True,'Stopping.'
        j.enough=True;return True,'It brings this bag home, makes honey and then stops.'
    def paste_hook(s):
        try:got=report.parse(s.r.clipboard_get())
        except tk.TclError:got=None
        if not got:s.note='The clipboard holds no Discord webhook link. Copy it in Discord first.';return
        s.cfg.update(hook=got,discord=True);s.note='Link saved. Send a test to check it.';s.save()
    def unhook(s):s.cfg.update(hook='',discord=False);s.note='Link removed from this computer.';s.save()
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
        t=s.t;x0,y0,w,h=s.MAP;s.text(28,80,'Pattern',20,None,True);book=s.book=s.shelf()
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
        s.text(440,492,'Tokens',12,None,True)
        for k,(key,label) in enumerate(REACH):s.button('reach '+key,440+k*166,518,160,40,label,lambda key=key:(s.cfg.update(reach=key),s.save()),'on' if s.cfg['reach']==key else 'plain')
        s.text(440,572,{'free':'Collects anywhere in the area. The pattern is used when no token is in sight.','near':'Leaves the line for tokens up to 4 tiles away, then comes back.','line':'Walks the line and ignores tokens.'}[s.cfg['reach']],11,t['dim'],width=490)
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
        f.write_text(patterns.to_python(f.stem,points),encoding='utf8');s.ink=[];s.cfg['pattern']=f.stem;s.first=99;s.save()
    def busy(s):
        if s.running():s.message='Stop the run first, this needs the keyboard.';s.page='Run'
        return s.running()
    def keep_ink(s):
        if s.busy():return
        name=simpledialog.askstring('Save drawing','Name for this pattern',parent=s.r)
        if name:s.add_pattern(name,s.ink)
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
            x,y=28+(i%3)*304,160+(i//3)*150;on=s.cfg['theme']==name;s.area('theme '+name,x,y,292,138,lambda name=name:(s.cfg.update(theme=name),s.save()))
            s.shape(x,y,292,138,q['bg'],t['accent'] if on else t['text'] if s.focus=='theme '+name else t['line'],r=20,line=3 if on else 1)
            s.shape(x+20,y+20,252,60,q['panel'],q['line'],r=12)
            for n,k in enumerate(('accent','second','text','dim')):s.shape(x+34+n*36,y+36,28,28,q[k],shape='Hexagon')
            s.shape(x+196,y+38,60,24,q['accent'],r=12);s.text(x+20,y+96,name,13,q['text'],True)
            if on:s.text(x+272,y+99,'In use',10,q['dim'],anchor='ne')
        s.text(28,470,'Slot shape',12,t['dim']);keep=s.cfg['shape']
        for i,k in enumerate(SHAPES):
            x=28+i*304;on=keep==k;s.area('shape '+k,x,498,292,112,lambda k=k:(s.cfg.update(shape=k),s.save()));s.shape(x,498,292,112,t['panel'],t['accent'] if on else t['text'] if s.focus=='shape '+k else t['line'],r=20,line=2 if on else 1)
            s.cfg['shape']=k;s.slot(x+20,518,72,1);s.cfg['shape']=keep;s.text(x+112,542,k,13,None,True)
    # input
    def hit(s,x,y):return next((q[0] for q in reversed(s.areas) if q[1]<=x<q[1]+q[3] and q[2]<=y<q[2]+q[4]),None)
    def set_hot(s,n):
        if n!=s.hot:s.hot=n;s.v.config(cursor='hand2' if n else '');s.draw()
    def motion(s,e):
        if not s.drawing:s.set_hot(s.hit(e.x,e.y))
    def run_area(s,n):
        for q in s.areas:
            if q[0]==n:q[5]();s.draw();return
    def click(s,e):
        s.v.focus_set();s.focus=None;n=s.hit(e.x,e.y)
        if n=='map':s.ink=[];s.draw();s.drawing=True;s.drag(e)
        else:s.run_area(n)
    def wheel(s,e):
        n=s.hit(e.x,e.y)
        if n=='log':s.back=max(0,s.back+(3 if e.delta>0 else -3));s.draw()
        elif n and n[-1] in '+-':s.run_area(n[:-1]+('+' if e.delta>0 else '-'))
    def tab(s,e):
        names=[q[0] for q in s.areas];i=names.index(s.focus) if s.focus in names else -1 if not e.state&1 else 0
        s.focus=names[(i+(-1 if e.state&1 else 1))%len(names)];s.draw();return 'break'
    def go(s,p):s.page=p
    def choose(s,i):s.pick=i
    def set_slot(s,**k):s.cfg['slots'][s.pick].update(k);s.save()
    def step(s,key,d,lo,hi):s.cfg[key]=min(hi,max(lo,s.cfg[key]+d));s.save()
    # game
    def running(s):return bool(s.thread and s.thread.is_alive())
    def reach_game(s,then):
        """Bring Roblox to the front, then call then(window). Gives up after ten seconds."""
        if s.running() or s.pending:return
        a=s.a;m=a.available_players()
        if len(m)!=1:s.message='Open Bee Swarm in Roblox first.' if not m else 'Several Roblox windows are open. Keep only the Bee Swarm one.';s.page='Run';s.draw();return
        s.pending=(m[0],then,time.monotonic()+10);s.message='Switching to Roblox. If it stays behind, click it.'
        if a.u.IsIconic(m[0]):a.u.ShowWindow(m[0],9)
        a.u.SetForegroundWindow(m[0])
    def start(s):s.page='Run';s.reach_game(s.begin)
    def client(s,h):
        a=s.a;r=a.w.RECT();p=a.w.POINT();a.u.GetClientRect(h,c.byref(r));a.u.ClientToScreen(h,c.byref(p));return p.x,p.y,r.right,r.bottom
    def scan(s):s.reach_game(s.scanned)
    def scanned(s,h):
        s.v.after(350,lambda:s.keep_scan(h))
    def keep_scan(s,h):
        if s.a.player()!=h:return
        got=hotbar.read(*s.client(h));n=0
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
        own=None if f['pattern']=='Middle loop' else s.shelf().get(f['pattern']);reach={'free':None,'near':4,'line':0}[f['reach']]
        def check():
            if s.stop.is_set():raise a.Finished('Stopped')
            front=a.u.GetForegroundWindow()
            if front!=h:
                pid=a.w.DWORD();a.u.GetWindowThreadProcessId(front,c.byref(pid))
                if pid.value!=os.getpid():raise a.Finished('Stopped because Roblox is no longer in front')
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
        job=pinerun.Pine(h,check,say,f['speed'],f['percent'],slots,f['glider'],own,reach,s.log.add);s.job=job;job.events,job.diary=beesmas.READY if f['beesmas'] else (),beesmas.Diary(s.a.home/'events.json');s.started=time.monotonic()
        s.rep=rep=report.Reporter(f['hook'],job,f['percent'],(lambda:report.picture(h)) if f['shots'] else lambda:None,lambda:hourly.read(h)) if f['discord'] and f['hook'] else report.Reporter('',job,f['percent'],count=lambda:hourly.read(h)) if s.bot else None
        s.log.add('Started',True)
        s.game=h;s.wanted=False;s.land()
        s.log.add('F7 shows and hides the app over the game')
        def work():
            end='One trip done'
            try:job.run(once=not f['repeat'])
            except (a.Finished,pinerun.Lost) as ex:end=str(ex)
            except Exception as ex:end=f'Stopped: {ex}'
            finally:job.release();s.log.add(end,True);s.ended=time.monotonic();s.events.put((job,end));rep and rep.finish(end)
        s.thread=threading.Thread(target=work,daemon=True);s.thread.start()
    def halt(s):
        if s.pending:s.pending=None;s.message='Start cancelled.'
        s.stop.set()
    # the app over the running game: it takes clicks but never the focus, and stays out of the macro's captures
    def frame(s):return s.a.u.GetAncestor(s.r.winfo_id(),2)
    def peek(s):
        if not s.running():s.r.deiconify();s.front();return
        u,h=s.a.u,s.frame()
        if s.shown and not u.IsIconic(h):s.shown=False;u.SetWindowPos(h,c.c_void_p(-2),0,0,0,0,0x13);u.SetWindowPos(h,s.game,0,0,0,0,0x13);return          # behind the game
        u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)|0x8000000)
        if not u.SetWindowDisplayAffinity(h,0x11):s.land();s.log.add('This Windows version cannot hide the app from the macro, so it stays behind the game');return
        if u.IsIconic(h):u.ShowWindow(h,4)
        x,y,a,b=s.client(s.game);r=s.a.w.RECT();u.GetWindowRect(h,c.byref(r));s.shown=True;u.SetWindowPos(h,c.c_void_p(-1),max(x,x+a-(r.right-r.left)-12),y+max(0,min(90,b-(r.bottom-r.top))),0,0,0x51)
    def land(s):
        """Back to a normal window, without the pieces that belong to a run."""
        for q in (s.over,s.marks):
            if q:q.close()
        s.over=s.marks=None;u,h=s.a.u,s.frame();u.SetWindowDisplayAffinity(h,0);u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)&~0x8000000)
        if s.shown:s.shown=False;u.SetWindowPos(h,c.c_void_p(-2),0,0,0,0,0x13)
    def halt_f9(s):
        # F9 also opens the Roblox developer console, which would hide the game. Close it again.
        if not s.running():return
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
            for f,do in ((7,s.peek),(8,s.halt if s.running() or s.pending else s.start),(9,s.halt_f9)):
                down=bool(s.a.u.GetAsyncKeyState(111+f)&32768)
                if down and not s.keys.get(f) and not (busy and f<9):do()
                s.keys[f]=down
            while not s.events.empty():
                job,t=s.events.get()
                if job is s.job:s.message=t+('' if t.endswith(('.','!')) else '.')
            while not s.todo.empty():
                name,value,box=s.todo.get();box.append(s.order(name,value))
            if s.pending:
                h,then,until=s.pending
                if s.a.player()==h:s.pending=None;then(h)
                elif time.monotonic()>until:s.pending=None;s.message='Could not switch to Roblox. Click the game, then press F8.'
            if s.wanted:
                s.wanted=False
                if s.running() and not s.shown:s.peek()
            if s.game and s.running():          # switches also work during a run
                if s.cfg['markers'] and not s.marks:import pinerun;s.marks=console.Markers(s.a.u,s.r,s.client(s.game),pinerun.screen)
                if s.cfg['overlay'] and not s.over:
                    s.over=console.Overlay(s.a.u,s.r,s.client(s.game),s.t)
                    if not s.over.ok:s.log.add('This Windows version cannot hide the console from the macro, so it is only shown in the app')
            if s.over:
                s.over.show(s.log)
                if not s.cfg['overlay']:s.over.close();s.over=None
            if s.marks:
                s.marks.show(s.job.sight if s.running() else None)
                if not s.cfg['markers']:s.marks.close();s.marks=None
            if s.game and not s.running() and time.monotonic()-s.ended>(0 if s.shown else 6):s.game=None;s.land()
            j=s.job;sig=(s.page=='Console' and s.log.n,s.message,s.note,s.rep and s.rep.error,s.page=='Discord' and s.bot and s.bot.state,bool(s.pending),s.running(),int(time.monotonic()) if s.running() else 0,j and (j.stage,j.tokens,j.cycles,j.bags,round(j.level,2)))
            if sig!=s.sig and not s.drawing:s.sig=sig;s.draw()
        except tk.TclError:return
        except Exception as ex:s.message=f'Problem: {ex}'
        s.r.after(50,s.tick)
    def close(s):
        s.stop.set()
        if s.bot:s.bot.close()
        if s.thread:s.thread.join(3)
        if s.rep:s.r.withdraw();s.rep.thread.join(5)          # let the last report out
        s.r.destroy()
class View:
    """What the bot may see and do."""
    def __init__(s,w):s.w=w
    job=property(lambda s:s.w.job);stats=property(lambda s:s.w.rep and s.w.rep.stats);cfg=property(lambda s:s.w.cfg);log=property(lambda s:s.w.log)
    def running(s):return s.w.running()
    def seconds(s):return (time.monotonic() if s.w.running() else s.w.ended)-s.w.started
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
    root=tk.Tk();w=Window(root,app)
    def ready():
        if os.getenv('AMBER_MANAGED'):
            try:(app.home/'Updates'/f'ready-{VERSION}').touch()
            except OSError:pass
    root.after(400,ready);root.mainloop()
