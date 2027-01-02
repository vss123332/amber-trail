"""The full-screen dashboard around the game, and the pages for boosters and navigation. Mixed into ui.Window, which does the drawing."""
import math,time
from contextlib import contextmanager
from PIL import Image,ImageDraw,ImageTk
import beesmas,booster,console,dock,hourly,screen,states
class Panel:
    """A canvas besides the page, with its own picture and its own things to click."""
    def __init__(s,v):s.v=v;s.size=None;s.paper=None;s.areas=[]
BOOSTS=(('quest','For quests'),('always','Whenever ready'),('off','Never'))
def mmss(t):return f'{int(t)//60}:{int(t)%60:02}'
class Board:
    docked=False;spread=None;drawn=(0.,0.);look_=None;holed=None;move=None;mine=False;touched=0.;failed=False
    # layout
    def screen(s):return s.r.winfo_screenwidth(),s.r.winfo_screenheight()
    def enter(s):
        """Fill the screen and keep a place free for the game. False when the screen is too small for a game the macro can read."""
        size=s.screen();z=screen.scale(s.frame());q=dock.layout(*size,s.cfg['big'],s.cfg['view'],z)
        if q[0][2]<dock.LEAST*z:s.message='This screen is too small for the dashboard, so the game keeps a window of its own. Everything else works the same.';return False
        s.spread=q;game,page,low,over=q
        if not s.docked:s.docked=True;s.nav.pack_forget();s.v.pack_forget();s.r.resizable(True,True);s.r.attributes('-fullscreen',True)
        s.nav.config(height=size[1]);s.nav.place(x=0,y=0);a=size[0]-dock.NAV if over else page[0]-dock.NAV;y=game[1]+game[3]+8;s.deck.v.config(width=a,height=y);s.deck.v.place(x=dock.NAV,y=0);s.deck.size=(a,dock.HEAD-4);s.foot.v.config(width=a,height=size[1]-y);s.foot.v.place(x=dock.NAV,y=y);s.foot.size=(a,size[1]-y);s.navsig=None;s.look_=None
        if low:s.low.size=low[2:];s.low.v.config(width=low[2],height=low[3]);s.low.v.place(x=low[0],y=low[1]);s.r.config(bg=s.t['bg'])
        else:s.low.size=None;s.low.v.place_forget()
        s.show_page();s.r.update_idletasks();return True
    def leave(s):
        """The small window again, and the game as it was."""
        if not s.docked:return
        s.docked=False;s.cut(None);s.r.attributes('-fullscreen',False)
        for q in (s.nav,s.v,s.deck.v,s.foot.v,s.low.v):q.place_forget()
        s.nav.config(height=s.H);s.nav.pack(side='left');s.v.pack(side='left');s.r.geometry('');s.r.resizable(False,False);s.navsig=None;s.dock.restore();s.draw()
    def show_page(s):
        """Beside the game the page is always there. Where it has to lie over the game, it only comes when it is opened."""
        if not s.docked:return
        game,page,low,over=s.spread;on=not over or s.page!='Run'
        if on:s.v.place(x=page[0],y=page[1]);s.v.tk.call('raise',s.v._w)
        else:s.v.place_forget()
        if s.holed:s.cut(s.holed)
    def cut(s,box):
        """Open the dashboard where the game is."""
        s.holed=box;u,h=s.a.u,s.frame();cover=bool(box and s.spread and s.spread[3] and s.page!='Run')
        dock.hole(u,h,s.screen(),[box] if box else [],[s.spread[1]] if cover else ())
        if s.running():
            u.SetWindowDisplayAffinity(h,0x11 if cover else 0)          # where the page lies over the game, the macro has to see through it
            u.SetWindowPos(h,dock.c.c_void_p(-1 if cover else -2),0,0,0,0,0x13)
    def undock(s):s.cfg['dock']=not s.cfg['dock'];s.save();(s.enter if s.cfg['dock'] else s.leave)()
    def resize_view(s,big=None,share=None):
        """Another size for the game. A run stands still until the game has it, then it goes on with the new measures."""
        f=s.cfg;f['big']=f['big'] if big is None else big;f['view']=f['view'] if share is None else round(min(1.,max(.5,share)),2);s.save()
        if s.docked and s.enter() and s.dock.h:s.move=s.spread[0]
    def settle_view(s):
        """Called all the time: moves the game when it has to, never while the macro is acting."""
        if not s.move:return
        if s.running():
            m=s.job.state
            if m.key!='paused':
                if not m.hold.is_set():s.mine=True;m.hold.set()
                return
        box,s.move=s.move,None;got=s.dock.place(s.dock.h,box);s.cut(got or s.dock.client(s.dock.h));s.log.add(f'The game is {got[2]} x {got[3]} now' if got else 'The game did not take the new size')
        if s.mine:s.mine=False;s.job.state.hold.clear()
    def put_game(s,h):
        """Before a run, on the macro's thread: the game into its place. Its real size is what counts from then on."""
        got=s.dock.place(h,s.spread[0])
        if got:s.events.put((None,('cut',got)))
        else:s.events.put((None,('cut',None)))
        return got
    # drawing
    @contextmanager
    def on(s,q):
        """Draw onto a panel with the same tools as onto the page."""
        keep=s.v,s.sheet,s.areas;q.v.delete('all');s.v=q.v;s.areas=[];s.sheet=Image.new('RGB',q.size,s.t['bg'])
        if q.paper is None or (q.paper.width(),q.paper.height())!=tuple(q.size):q.paper=ImageTk.PhotoImage('RGB',q.size)
        q.v.config(bg=s.t['bg']);q.v.create_image(0,0,image=q.paper,anchor='nw')
        try:yield
        finally:q.paper.paste(s.sheet);q.areas=s.areas;s.v,s.sheet,s.areas=keep
    def draw_board(s):
        """The panels around the page. Painting them takes longer than the page, so numbers that only tick on are painted twice a second at most, the navigation outside of a trip every three seconds."""
        if not s.docked:return
        now=time.monotonic();look=(s.hot,s.focus,s.holed,s.spread,s.cfg['theme'],s.running(),s.failed,bool(s.job and s.job.state.hold.is_set()));fresh=look!=s.look_;s.look_=look;a,b=s.drawn;trip=s.running() and s.job.trip and s.job.trip.result is None
        if fresh:
            with s.on(s.deck):s.draw_head()
        if fresh or now-a>.5:
            a=now
            with s.on(s.foot):s.draw_foot()
        if s.low.size and (fresh or now-b>(.5 if trip else 3.)):
            b=now
            with s.on(s.low):s.navigation(0,0,*s.low.size)
        s.drawn=a,b
    def keep_up(s):
        if s.docked and s.running() and time.monotonic()-s.drawn[0]>.9:s.draw_board()
    def goal(s):
        """(where it is going, a word for how that stands, its colour)."""
        t=s.t;j=s.job
        if not s.running() or not j:return 'Nowhere, press Start','Ready',t['dim']
        k=j.state.key
        if k=='paused':return j.name,'Paused',t['second']
        if k=='stop' and j.trip and j.trip.result is None:return j.trip.info()['goal'],'Recovering' if j.trip.state=='recovering' else 'Navigating','#ef7b45'
        return (j.name if k in('travel','verify','gather','locate') else 'Own hive' if k in('home','respawn','convert','full') else j.name),{'travel':'Navigating','verify':'Arriving','gather':'Working','home':'Going home','convert':'Making honey','respawn':'Going home','recover':'Recovering','locate':'Locating'}.get(k,states.name(k)),t['accent'] if k in('gather','convert') else '#ef7b45'
    def draw_head(s):
        t=s.t;(gx,gy,a,b),_page,_low,over=s.spread;x=gx-dock.NAV;j=s.job;live=s.running()
        s.text(x,24,'Game',16,None,True);s.text(x+72,31,f'{s.holed[2]} x {s.holed[3]}' if s.holed else 'not placed yet',10,t['dim'])
        y=16;right=x+a;bw=[('dockoff','Window mode',s.undock,118),('dockbig','Smaller' if s.cfg['big'] else 'Expand  F7',lambda:s.resize_view(big=not s.cfg['big']),104),('dock+','+',lambda:s.resize_view(share=s.cfg['view']+.1),38),('dock-','−',lambda:s.resize_view(share=s.cfg['view']-.1),38)]
        for n,label,do,w in bw:right-=w;s.button(n,right,y,w,36,label,do,size=10);right-=8
        if over:          # no page with the buttons in view
            s.button('deck start',right-108,y,108,36,'Stop  F8' if live else 'Start  F8',s.halt if live else s.start,'main',10);right-=116
            if live:s.button('deck pause',right-108,y,108,36,'Resume  F6' if j.state.hold.is_set() else 'Pause  F6',s.pause,size=10)
        s.v.create_rectangle(x-2,gy-2,x+a+1,gy+b+1,fill=t['panel'],outline=t['line'])
        if not s.holed:s.text(x+a/2,gy+b/2-14,'Bee Swarm comes here when you press Start.' if not s.failed else 'The game did not fit in here. Press F11 in Roblox, then Start again.',14,None,True,'center');s.text(x+a/2,gy+b/2+16,'Roblox keeps its own window. It is only moved and sized, and put back when this app closes.',10,t['dim'],anchor='center')
    def draw_foot(s):
        t=s.t;(gx,_gy,a,_b),*_=s.spread;x=gx-dock.NAV;j=s.job;live=s.running();y=4;where,word,color=s.goal();s.shape(x,y,a,48,t['panel'],t['line'],r=14);s.text(x+20,y+24,'Destination: '+where,13,None,True,'w');n=len(word)*9+32;s.shape(x+a-n-12,y+9,n,30,mix(t['panel'],color,.22),None,r=15);s.text(x+a-n/2-12,y+24,word,11,color,True,'center')
        y+=58;earned,rate,spent=s.numbers();sure=s.confidence();left=s.ready_in('redboost');trip=j.trip if live and j else None
        cells=[(f'{j.level*100:.0f}%' if j else '-','Backpack',t['accent']),(f'{sure*100:.0f}%' if sure is not None else '-','AI confidence','#86e08a' if (sure or 0)>.8 else t['text']),
            ('En route' if trip and trip.result is None else 'Ready' if left is not None and left<=0 else mmss(left) if left else '-','Red booster',t['text']),
            (hourly.short(rate) if rate is not None else '-','Honey per hour',t['text']),(str(j.cycles) if j else '0','Honey trips',t['text']),(f'{j.tokens:,}' if j else '0','Tokens',t['text'])];w=(a-5*8)//6
        for i,(v,l,color) in enumerate(cells):q=x+i*(w+8);s.shape(q,y,w,70,t['panel'],t['line'],r=14);s.text(q+14,y+8,l,9,t['dim']);s.text(q+14,y+26,v,18 if len(v)<9 else 13,color,True)
        y+=82;rows=(s.foot.size[1]-y-22)//18
        if rows>=3:
            s.shape(x,y,a,rows*18+14,t['panel'],t['line'],r=14)
            for i,q in enumerate(s.log.last(rows)):s.v.create_text(x+16,y+8+i*18,text=console.line(q)[:a//8-6],fill='#e8604c' if q in s.log.faults else t['accent'] if q[3] else t['dim'],font=('Cascadia Mono',9),anchor='nw')
    def confidence(s):
        """How sure the macro is of its place now, or None."""
        j=s.job
        if not j or not s.running():return s.view.look.sure if s.view and s.view.look else None
        if j.state.key=='stop' and j.trip and j.trip.result is None:return j.trip.sure
        if j.stage=='field':return max(0.,min(1.,1-(j.state.clock()-j.pos.seen)/6))*(j.known.sure if j.known else .9)
        return j.known.sure if j.known else None
    def ready_in(s,key):
        """Seconds until a stop is ready again by the game's own countdown or the last use, None when never seen."""
        d=s.job.diary if s.job and s.job.diary else beesmas.Diary(s.a.home/'events.json');return max(0.,beesmas.STOPS[key][1]-(time.time()-d.at[key])) if key in d.at else None
    def page_boosters(s):
        t=s.t;s.text(28,82,'Boosters',20,None,True);s.text(154,92,'Every trip is confirmed step by step, and E is only pressed at the prompt of the booster.',11,t['dim'])
        y=136;s.shape(28,y,W-56,214,t['panel'],t['line'],r=20);s.shape(52,y+22,34,34,'#e0483a',None,shape='Hexagon');s.text(102,y+20,'Red Field Booster',15,None,True);left=s.ready_in('redboost');j=s.job;q=j.trip if j else None
        s.text(102,y+48,'Inside the Red HQ, beside the shop. Boosts the red fields.',10,t['dim'])
        s.text(W-52,y+20,'Ready' if left is None or left<=0 else 'Ready in '+mmss(left),15,t['accent'] if not left else t['text'],True,'ne')
        for i,(k,n) in enumerate(BOOSTS):s.button('boost '+k,52+i*156,y+84,148,40,n,lambda k=k:s.set_boost(k),'on' if s.cfg['boost']==k else 'plain')
        s.text(532,y+95,{'quest':'Only while a quest asks for it, with Quests switched on.','always':'Each time it is ready, between two trips.','off':'Quests that ask for it are left alone.'}[s.cfg['boost']],10,t['dim'])
        i=q.info() if q else None;s.text(52,y+142,'Last trip in this run',10,t['dim']);s.text(52,y+162,('not yet' if not i else {'used':'Used, confirmed by the countdown in the game','cooling down':'It was still cooling down, nothing was pressed','failed':'Did not get there: '+(i['recoveries'] or ['-'])[-1]}.get(i['result'],'On the way: '+i['step'])+(f". {i['back']} recover"+('ies' if i['back']!=1 else 'y') if i['back'] else ''))[:110],12)
        y=366
        for n,(name,color) in enumerate((('Blue Field Booster','#3f7fe8'),('Mountain Top Booster','#c98a2b'))):
            s.shape(28,y+n*92,W-56,80,t['panel'],t['line'],r=20);s.shape(52,y+n*92+23,34,34,color,None,shape='Hexagon');s.text(102,y+n*92+15,name,13,None,True);s.text(102,y+n*92+43,'Not offered yet: nobody has recorded its surroundings, so there is nothing to confirm a route with.',10,t['dim'])
        s.text(28,566,'The cooldown comes from the red banner in the game. Where it cannot be read, the usual 45 minutes count.',10,t['dim'])
    def set_boost(s,k):
        s.cfg['boost']=k;s.save()
        if s.job:s.job.events,s.job.off=s.events_now(),('redboost',) if k=='off' else ()
    def events_now(s):return (beesmas.READY if s.cfg['beesmas'] else ())+(('redboost',) if s.cfg['boost']=='always' else ())
    def page_navigation(s):s.navigation(28,84,W-56,528)
    def navigation(s,x0,y0,w,h):
        """What the navigator knows now: for finding out why a way went wrong."""
        t=s.t;j=s.job if s.job and s.running() else None;q=s.job.trip if s.job else None;i=q.info() if q else None;active=bool(j and i and i['result'] is None)
        s.shape(x0,y0,w,h,t['panel'],t['line'],r=20);s.text(x0+20,y0+12,'Navigation',13,None,True);s.text(x0+118,y0+16,'booster trip going on' if active else 'last booster trip' if i else 'no booster trip in this run yet',10,t['dim'])
        mw=int(w*.46);mh=h-62;X,Y=x0+20,y0+44;s.sketch(X,Y,mw,mh,i);x=X+mw+22;y=Y-4;room=w-mw-62
        def row(a,b,color=None):
            nonlocal y
            if y>y0+h-20:return
            s.text(x,y,a,9,t['dim']);s.text(x+104,y-1,str(b)[:(room-104)//7],10,color);y+=19
        where,word,color=s.goal();row('Destination',where+', '+word.lower(),color)
        if active:row('Step',f"{i['step']}, {i['spent']:.0f} of {i['limit']} s");row('Booster',i['state'])
        elif i:row('Result',i['result'] or '-')
        if active or not j:row('Position',f"{i['spot'][0]:+.0f} east, {i['spot'][1]:+.0f} north of pad 4" if i else '-')
        else:row('Position',f'{j.pos.right:.1f} from the east, {j.pos.bottom:.1f} from the south edge' if j.stage=='field' else '-')
        v=s.confidence();row('Confidence',f'{v*100:.0f}%' if v is not None else '-',None if v is None or v>.6 else '#e8604c');row('Landmarks',', '.join(('Shop' if k=='shop' else 'Pad '+k)+(f' {m[2]*100:.0f}%' if k!='shop' else '') for k,m in i['marks'].items()) if i and i['marks'] else 'none in view')
        row('Recoveries',i['back'] if i else 0)
        if i:
            y+=5;s.text(x,y,'Way marks',9,t['dim']);y+=17
            for k,name,how,_ in i['route']:
                if y>y0+h-20:break
                s.shape(x,y+3,10,10,t['accent'] if how=='done' else '#ef7b45' if how=='now' else t['line'],None,shape='Circle');s.text(x+18,y,name,10,t['text'] if how!='next' else t['dim'],how=='now');s.text(x+room,y,{'done':'confirmed','now':'looking for it','next':''}[how],9,t['dim'],anchor='ne');y+=18
            for title,v in (('In the way',i['blocked']),('What went wrong',i['recoveries'])):
                if v and y<y0+h-50:
                    y+=5;s.text(x,y,title,9,t['dim']);y+=17
                    for k in v[::-1][:(y0+h-16-y)//17]:s.text(x,y,k[:room//7],9,'#e8604c' if title[0]=='W' else None);y+=17
        if y<y0+h-40:n=s.failures();s.text(x,y0+h-28,f'{n} failed trip'+('s' if n!=1 else '')+' kept with pictures, in the navigation folder' if n else 'Failed trips are kept here with their pictures',9,t['dim'])
    def failures(s):
        try:return sum(q.is_dir() for q in (s.a.home/'navigation').iterdir())
        except OSError:return 0
    def sketch(s,x,y,w,h,i):
        """The way from the hives to the booster from above, north at the top."""
        t=s.t;lo,hi=(-43.,-17.),(16.,42.);k=min(w/(hi[0]-lo[0]),h/(hi[1]-lo[1]));ox=x+(w-k*(hi[0]-lo[0]))/2;oy=y+(h-k*(hi[1]-lo[1]))/2;at=lambda e,n:(ox+(min(hi[0],max(lo[0],e))-lo[0])*k,oy+(hi[1]-min(hi[1],max(lo[1],n)))*k)
        def box(e0,n0,e1,n1,fill,name='',edge=None):
            a,b=at(e0,n1);c,d=at(e1,n0);s.shape(int(a),int(b),max(2,int(c-a)),max(2,int(d-b)),fill,edge,r=5)
            if name:s.text((a+c)/2,(b+d)/2,name,9,t['dim'],anchor='center')
        red,wood,green='#5a2224','#4a3a26','#25452c'
        if t['bg']>'#8':red,wood,green='#e6b9b6','#dccaa8','#bfe0c2'
        box(-43,37,-10,42,wood,'Hives');box(-10,17.3,3,37,wood);box(-5,5.4,3,17.3,mix(wood,t['bg'],.3));box(-30,-17,-7,3,green,'Sunflower');box(-7,-8,3,5.4,red);box(3,-6,12.4,10.7,red,'',mix(t['line'],'#ff5a50',.5));box(-3,-17,16,-8,green,'Rose Field');box(3,10.9,16,30,mix(wood,t['bg'],.45));s.text(*at(7.7,-3.4),'Shop',9,t['dim'],anchor='center')
        way=[q for q in (i['route'] if i else [(a,booster.STEPS[a][0],'next',booster.STEPS[a][3]) for a in booster.SHORT])];pts=[at(*q[3]) for q in way];d=ImageDraw.Draw(s.sheet)
        for (k0,_n,h0,_p),(k1,_m,h1,_q),p,q in zip(way,way[1:],pts,pts[1:]):d.line((*p,*q),fill=t['accent'] if h1=='done' else '#ef7b45' if h1=='now' else t['dim'],width=3)
        for (key,_n,how,_p),(px,py) in zip(way,pts):
            r=9;s.shape(int(px-r),int(py-r),2*r,2*r,t['accent'] if how=='done' else '#ef7b45' if how=='now' else t['panel'],t['dim'],shape='Circle',line=2);label={'hive':'','pad25':'25','pad3':'3','pad8':'8','pad4':'4','inside':'','booster':'B','pine':'P','rose':'R'}[key]
            if label:s.text(px,py,label,8,t['on'] if how!='next' else t['text'],True,'center')
        if i:px,py=at(*i['spot']);s.shape(int(px-8),int(py-8),16,16,'#78cdfa','#ffffff',shape='Circle',line=3)
W=960
def mix(a,b,t):
    a,b=([int(q[k:k+2],16) for k in (1,3,5)] for q in (a,b));return '#%02x%02x%02x'%tuple(round(v+(z-v)*t) for v,z in zip(a,b))
