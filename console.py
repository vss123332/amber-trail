"""The console: every check and move of the macro as text, on its own page and as a small window over the game."""
import collections,math,time,tkinter as tk
class Log:
    """Newest lines last, as [time, text, times in a row, headline]. Written by the macro's thread, read by the window."""
    def __init__(s):s.rows=collections.deque(maxlen=1000);s.n=0
    def add(s,text,head=False):
        last=s.rows[-1] if s.rows else None
        if last and last[1]==text:s.rows[-1]=[last[0],text,last[2]+1,last[3] or head]
        else:s.rows.append([time.strftime('%H:%M:%S'),text,1,head])
        s.n+=1
    def last(s,n,back=0):
        rows=list(s.rows);end=len(rows)-back;return rows[max(0,end-n):end]
    def text(s):return '\n'.join(line(q) for q in list(s.rows))
def line(q):return f'{q[0]}  {"> " if q[3] else "  "}{q[1]}'+(f'  x{q[2]}' if q[2]>1 else '')
def ghost(u,w):
    """Make a window click-through, never active, and invisible to screen captures. False when Windows cannot do the last."""
    h=u.GetAncestor(w.winfo_id(),2);u.SetWindowLongW(h,-20,u.GetWindowLongW(h,-20)|0x80000|0x20|0x8000000|0x80);return bool(u.SetWindowDisplayAffinity(h,0x11))
class Markers:
    """Rings around the items the macro sees, a line to the one it walks to, and the next point of the pattern."""
    KEY='#010203'          # this colour is see-through
    def __init__(s,u,root,box,screen):
        s.screen=screen;s.box=x,y,a,b=box;s.w=w=tk.Toplevel(root,bg=s.KEY);w.overrideredirect(True);w.attributes('-topmost',True,'-transparentcolor',s.KEY)
        s.v=tk.Canvas(w,width=a,height=b,bg=s.KEY,highlightthickness=0,bd=0);s.v.pack();w.geometry(f'{a}x{b}+{x}+{y}');w.update_idletasks();s.ok=ghost(u,w)
        if not s.ok:w.destroy()
    def show(s,sight):
        if not s.ok:return
        v=s.v;v.delete('all')
        if not sight or time.monotonic()-sight['at']>1:return
        # The picture behind these positions is a moment old: move them on by the way walked since.
        a,b=s.box[2:];g=b/1440;keys=sight['keys'];n=sight['pace']*(time.monotonic()-sight['at']+.05)/math.sqrt(max(1,len(keys)))
        right=sight['spot'][0]+n*(('A' in keys)-('D' in keys));bottom=sight['spot'][1]+n*(('W' in keys)-('S' in keys))
        at=lambda q:s.screen(right-q[0],q[1]-bottom,a,b)
        def ring(q,r,color,width):
            x,y=at(q)
            for c,k in (('#101010',width+3),(color,width)):v.create_oval(x-r*g,y-r*g,x+r*g,y+r*g,outline=c,width=k)
            return x,y
        for q in sight['items']:
            if q!=sight['goal']:ring(q,34,'#ffb938',3)
        x0,y0=at((right,bottom));q=sight['goal'] or sight['point'];color='#ff4fa3' if sight['goal'] else '#ffffff';x,y=ring(q,44 if sight['goal'] else 16,color,5)
        d=math.dist((x,y),(x0,y0));r=(44 if sight['goal'] else 16)*g
        if d>r+60*g:
            f,e=60*g/d,(d-r)/d;v.create_line(x0+(x-x0)*f,y0+(y-y0)*f,x0+(x-x0)*e,y0+(y-y0)*e,fill=color,width=3,dash=(8,6))
        v.create_text(x+1,y-r-15,text='Next item' if sight['goal'] else 'Next point',fill='#101010',font=('Segoe UI Semibold',15));v.create_text(x,y-r-16,text='Next item' if sight['goal'] else 'Next point',fill=color,font=('Segoe UI Semibold',15))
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
