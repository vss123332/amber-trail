"""The console: every check and move of the macro as text, on its own page and as a small window over the game."""
import collections,math,time,tkinter as tk
class Log:
    """Newest lines last, as [time, text, times in a row, headline]. Written by the macro's thread, read by the window."""
    def __init__(s):s.rows=collections.deque(maxlen=1000);s.faults=collections.deque(maxlen=200);s.n=0;s.file=None
    def keep(s,path):
        """Also write to a file from now on, for looking into a bad night. The one from the last run is kept as well."""
        try:
            if s.file:s.file.close()
            if path.exists():path.replace(path.with_suffix('.old.txt'))
            s.file=path.open('w',encoding='utf-8',buffering=1)
        except OSError:s.file=None
    def add(s,text,head=False):
        last=s.rows[-1] if s.rows else None
        if last and last[1]==text:s.rows[-1]=[last[0],text,last[2]+1,last[3] or head]
        else:s.rows.append([time.strftime('%H:%M:%S'),text,1,head])
        s.n+=1
        try:s.file and s.file.write(line(s.rows[-1])+'\n')
        except (OSError,ValueError):s.file=None
    def last(s,n,back=0):
        rows=list(s.rows);end=len(rows)-back;return rows[max(0,end-n):end]
    def fault(s,text):
        """Something went wrong: kept in a list of its own, with the details in the file only."""
        first,_,more=text.partition('\n');s.add(first,True);s.faults.append(s.rows[-1])
        try:more and s.file and s.file.write(more+'\n')
        except (OSError,ValueError):s.file=None
    def bad(s,n,back=0):rows=list(s.faults);end=len(rows)-back;return rows[max(0,end-n):end]
    def text(s):return '\n'.join(line(q) for q in list(s.rows))
def line(q):return f'{q[0]}  {"> " if q[3] else "  "}{q[1]}'+(f'  x{q[2]}' if q[2]>1 else '')
def ghost(u,w):
    """Make a window click-through, never active, and invisible to screen captures. False when Windows cannot do the last."""
    h=u.GetAncestor(w.winfo_id(),2);u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)|0x80000|0x20|0x8000000|0x80);return bool(u.SetWindowDisplayAffinity(h,0x11))
class Markers:
    """Rings that stay on the items the macro sees, a line to the one it walks to, and the next point of the pattern.
    Drawn many times between the macro's own looks: every ring is tied to its spot on the ground and moves only as the ground does."""
    KEY='#010203'          # this colour is see-through
    gap=40          # milliseconds between two pictures, set by the performance mode
    SURE,FIRST,GOAL,DOUBT,OUT='#57d977','#ffc83d','#36d6f0','#ff9a3d','#ff5a52'          # named for certain, high on the list, walked to, not sure or not seen just now, out of reach
    WORD={'approaching':'going there','attempted':'picking up','hidden':'covered','unreachable':'out of reach'}
    def color(s,m):
        k=m['state'];return s.OUT if k in('unreachable','lost') else s.DOUBT if k=='hidden' or m['kind']=='Unknown' or m['sure']<.7 else s.GOAL if m['goal'] else s.FIRST if m['first'] else s.SURE
    def __init__(s,u,root,box,screen):
        s.screen=screen;s.box=x,y,a,b=box;s.w=w=tk.Toplevel(root,bg=s.KEY);w.overrideredirect(True);w.attributes('-topmost',True,'-transparentcolor',s.KEY)
        s.v=tk.Canvas(w,width=a,height=b,bg=s.KEY,highlightthickness=0,bd=0);s.v.pack();w.geometry(f'{a}x{b}+{x}+{y}');w.update_idletasks();s.ok=ghost(u,w);s.sight=None;s.here=None;s.last=time.monotonic();s.rings={};s.pops=[];s.done={};s.aim=None
        v=s.v;s.line=v.create_line(0,0,0,0,width=3,dash=(8,6),state='hidden');s.dot=[v.create_oval(0,0,0,0,outline=c,width=k,state='hidden') for c,k in (('#101010',8),('#ffffff',5))];s.name=[v.create_text(0,0,fill=c,font=('Segoe UI Semibold',15),state='hidden') for c in ('#101010',s.GOAL)]
        if s.ok:s.step()
        else:w.destroy()
    def show(s,sight):s.sight=sight
    def step(s):
        if not s.ok:return
        try:s.move(time.monotonic());s.w.after(s.gap,s.step)
        except tk.TclError:s.ok=False
    def move(s,now):
        v,q=s.v,s.sight;dt=min(.1,now-s.last);s.last=now;a,b=s.box[2:];g=b/1440
        if not q or now-q['at']>1:
            s.here=None;s.clear();return
        # Where the character is now: the last look, moved on by the way walked since, and drawn towards it gently so that nothing jumps.
        keys=q['keys'];n=q['pace']/math.sqrt(max(1,len(keys)));walk=(n*(('A' in keys)-('D' in keys)),n*(('W' in keys)-('S' in keys)));age=now-q['at'];true=[q['spot'][k]+walk[k]*age for k in (0,1)]
        if s.here is None or math.dist(true,s.here)>3:s.here=true
        else:s.here=[h+w*dt+(t-h-w*dt)*min(1,7*dt) for h,w,t in zip(s.here,walk,true)]
        def at(r,z):x,y=s.screen(s.here[0]-r,z-s.here[1],a,b);k=q.get('wide',1);return a/2+(x-a/2)/k,b/2+(y-b/2)/k          # some buffs widen the view
        seen=set()
        for i,r,z,kind,sure,state,first in q.get('tokens') or [(i,r,z,kind,1.,'tracking',False) for i,r,z,kind in q['items']]:
            m=s.rings.get(i)
            if m is None:m=s.rings[i]=dict(at=[r,z],size=0.,seen=now,ink=[v.create_oval(0,0,0,0,outline=c) for c in ('#101010',s.SURE)],tag=[v.create_text(0,0,fill=c,font=('Segoe UI Semibold',10),justify='center',anchor='n') for c in ('#101010',s.SURE)])
            m.update(seen=now,kind=kind,sure=sure,state=state,first=first,goal=i==q['goal']);m['at']=[p+(t-p)*min(1,5*dt) for p,t in zip(m['at'],(r,z))]
        for i,r,z,kind,state,age in q.get('ended',()):          # a ring that opens and fades: picked up
            if state in('confirmed','possible') and i not in s.done:s.done[i]=now-age;s.pops.append([now,r,z,kind,state,[v.create_oval(0,0,0,0,outline=s.SURE if state=='confirmed' else s.DOUBT,width=4),v.create_text(0,0,fill=s.SURE if state=='confirmed' else s.DOUBT,font=('Segoe UI Semibold',12))]])
        for i in [i for i,t in s.done.items() if now-t>4]:del s.done[i]
        for p in s.pops[:]:
            k=(now-p[0])/.6
            if k>=1:
                for c in p[5]:v.delete(c)
                s.pops.remove(p);continue
            x,y=at(p[1],p[2]);R=(34+40*k)*g;v.coords(p[5][0],x-R,y-R,x+R,y+R);v.itemconfigure(p[5][0],width=max(1,round(5*(1-k))));v.coords(p[5][1],x,y-R-10);v.itemconfigure(p[5][1],text=('+1 ' if p[4]=='confirmed' else '+1? ')+p[3])
        for i,m in list(s.rings.items()):
            goal=i==q['goal'];want=0. if now-m['seen']>.3 else 44. if goal else 34.;m['size']+=(want-m['size'])*min(1,12*dt)
            if want==0 and m['size']<4:
                for k in m['ink']+m['tag']:v.delete(k)
                del s.rings[i];continue
            x,y=at(*m['at']);R=m['size']*g;W=5 if goal else 3
            c=s.color(m);text=m['kind']+(f" {m['sure']*100:.0f}%" if m['kind']!='Unknown' else '')+f' #{i}'+(f"\n{s.WORD[m['state']]}" if m['state'] in s.WORD else '')
            if want==0:text=''
            for k,o,w in zip(m['ink'],('#101010',c),(W+3,W)):v.coords(k,x-R,y-R,x+R,y+R);v.itemconfigure(k,outline=o,width=w)
            for k,o,e in zip(m['tag'],('#101010',c),(1,0)):v.coords(k,x+e,y+R+4+e);v.itemconfigure(k,text=text,fill=o)
        m=s.rings.get(q['goal']);to=m['at'] if m else q['point'];s.aim=list(to) if s.aim is None or math.dist(to,s.aim)>12 else [p+(t-p)*min(1,14*dt) for p,t in zip(s.aim,to)]
        x,y=at(*s.aim);x0,y0=at(*s.here);r=(44 if m else 16)*g;color=s.GOAL if m else '#ffffff';d=math.dist((x,y),(x0,y0))
        for k in s.dot:v.coords(k,x-r,y-r,x+r,y+r);v.itemconfigure(k,state='hidden' if m else 'normal')
        if d>r+60*g:f,e=60*g/d,(d-r)/d;v.coords(s.line,x0+(x-x0)*f,y0+(y-y0)*f,x0+(x-x0)*e,y0+(y-y0)*e);v.itemconfigure(s.line,state='normal',fill=color)
        else:v.itemconfigure(s.line,state='hidden')
        for k,o in zip(s.name,(1,0)):v.coords(k,x+o,y-r-16+o);v.itemconfigure(k,text='Next point',state='hidden' if m else 'normal')
        v.itemconfigure(s.name[1],fill=color)
    def clear(s):
        for m in s.rings.values():
            for k in m['ink']+m['tag']:s.v.delete(k)
        for p in s.pops:
            for k in p[5]:s.v.delete(k)
        s.rings={};s.pops=[];s.aim=None
        for k in (s.line,*s.dot,*s.name):s.v.itemconfigure(k,state='hidden')
    def close(s):
        if s.ok:s.ok=False;s.w.destroy()
class Overlay:
    """Lies over the game without taking focus or clicks. Windows leaves it out of screen captures, so the macro looks straight through it."""
    LINES,W,H=11,500,226
    def __init__(s,u,root,box,theme):
        s.n=-1;s.w=w=tk.Toplevel(root,bg=theme['line']);w.overrideredirect(True);w.attributes('-topmost',True,'-alpha',0.)
        s.t=tk.Text(w,bg=theme['bg'],fg=theme['dim'],font=('Cascadia Mono',10),relief='flat',bd=0,padx=12,pady=8,wrap='none',state='disabled',cursor='arrow');s.t.tag_config('head',foreground=theme['accent']);s.t.pack(fill='both',expand=True,padx=1,pady=1)
        x,y,a,b=box;w.geometry(f'{s.W}x{s.H}+{x+12}+{y+b-s.H-40}');w.update_idletasks()
        s.ok=ghost(u,w)
        if s.ok:w.attributes('-alpha',.88)
        else:w.destroy()          # visible to captures it would cover part of what the macro has to see
    def show(s,log):
        if not s.ok or log.n==s.n:return
        s.n=log.n;t=s.t;t.config(state='normal');t.delete('1.0','end')
        for k,q in enumerate(log.last(s.LINES)):t.insert('end',('\n' if k else '')+line(q),'head' if q[3] else '')
        t.config(state='disabled')
    def close(s):
        if s.ok:s.ok=False;s.w.destroy()
