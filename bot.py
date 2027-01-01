"""Slash commands for Discord. A bot of the user's own connects from this computer to Discord, so nothing has to be opened to the internet.
Answers only read the running job; the few commands that change something are for the owner of the bot."""
import base64,ctypes as c,json,os,re,socket,ssl,struct,threading,time,urllib.error,urllib.request
import hourly,report
from report import BLUE,GREEN,GREY,RED,STAGE,clock
API='https://discord.com/api/v10/';HOST='gateway.discord.gg'
LIVE,GAP=600,5          # how long /progress keeps itself up to date (Discord allows 15 minutes), and between updates
# ---- the token gives full control of the bot, so it is stored encrypted for this Windows account
class _Blob(c.Structure):_fields_=[('n',c.c_uint32),('p',c.c_void_p)]
def _dpapi(name,data):
    src=c.create_string_buffer(data,len(data));a,b=_Blob(len(data),c.cast(src,c.c_void_p)),_Blob()
    if not getattr(c.windll.crypt32,name)(c.byref(a),None,None,None,None,1,c.byref(b)):raise OSError('Windows could not protect the token')
    out=c.string_at(b.p,b.n);c.windll.kernel32.LocalFree(c.c_void_p(b.p));return out
def lock(token):return base64.b64encode(_dpapi('CryptProtectData',token.encode())).decode()
def unlock(text):
    try:return parse(_dpapi('CryptUnprotectData',base64.b64decode(text)).decode()) or ''
    except (OSError,ValueError,TypeError):return ''
def parse(text):
    """A bot token, or None. Its first part is the application's number."""
    t=text.strip();t=t[4:].strip() if t.lower().startswith('bot ') else t
    return t if re.fullmatch(r'[\w-]{20,40}\.[\w-]{5,10}\.[\w-]{25,60}',t,re.A) and number(t) else None
def number(token):
    try:n=base64.urlsafe_b64decode(token.split('.')[0]+'==').decode('ascii');return n if re.fullmatch(r'\d{15,22}',n) else None
    except ValueError:return None
def invite(token):return f'https://discord.com/oauth2/authorize?client_id={number(token)}&scope=bot%20applications.commands&permissions=0'
# ---- websocket, client side, text only
class Closed(Exception):
    def __init__(s,code=0):s.code=code
class Socket:
    def __init__(s,host,path,plain=None):
        s.buf=b'';s.text=b'';s.lock=threading.Lock()
        s.s=socket.create_connection(plain or (host,443),timeout=10)
        if not plain:s.s=ssl.create_default_context().wrap_socket(s.s,server_hostname=host)
        s.s.sendall(f'GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n'.encode())
        while b'\r\n\r\n' not in s.buf:s.more()
        head,s.buf=s.buf.split(b'\r\n\r\n',1)
        if b' 101 ' not in head.split(b'\r\n')[0]:raise OSError('Discord refused the connection')
        s.s.settimeout(1)
    def more(s):
        d=s.s.recv(65536)
        if not d:raise Closed()
        s.buf+=d
    def send(s,data,op=1):
        d=data if isinstance(data,bytes) else data.encode();n=len(d);m=os.urandom(4);h=bytes([128|op])+(bytes([128|n]) if n<126 else bytes([254])+struct.pack('>H',n) if n<65536 else bytes([255])+struct.pack('>Q',n))
        with s.lock:s.s.sendall(h+m+bytes(v^m[i%4] for i,v in enumerate(d)))
    def recv(s):
        """The next message, or None when a second passes without one."""
        while True:
            b=s.buf;need=2
            if len(b)>=2:
                n=b[1]&127;k={126:2,127:8}.get(n,0);need=2+k
                if len(b)>=need:
                    if k:n=int.from_bytes(b[2:2+k],'big')
                    need+=n
                    if n>1<<24:raise Closed()
                    if len(b)>=need:
                        d=b[2+k:need];s.buf=b[need:];op=b[0]&15
                        if op==9:s.send(d,10)
                        elif op==8:raise Closed(int.from_bytes(d[:2],'big'))
                        elif op in (0,1):
                            s.text+=d
                            if b[0]&128:t,s.text=s.text,b'';return t.decode('utf8','replace')
                        continue
            try:s.more()
            except TimeoutError:return None
    def close(s):
        try:s.s.close()
        except OSError:pass
def rest(method,path,token,data=None):
    q=urllib.request.Request(API+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json','User-Agent':'DiscordBot (local client, 1.0)',**({'Authorization':'Bot '+token} if token else {})},method=method)
    with urllib.request.urlopen(q,timeout=10) as r:return json.loads(r.read() or b'null')
# ---- the commands
_hours=dict(type=4,name='hours',description='How many hours back, 1 if left out',min_value=1,max_value=24)
COMMANDS=[('progress','Live progress of the current trip, updates itself for 10 minutes',[]),('calculate','Honey made in the last hour or hours, and what that comes to in a day',[_hours]),
 ('honey','Current honey, honey made in this run and honey per hour',[]),('backpack','How full the backpack is and when it will be ready',[]),
 ('goal','How long until you have a certain amount of honey',[dict(type=3,name='amount',description='For example 2B, 750M or 1.5T',required=True)]),
 ('stats','All numbers of this run',[]),('trips','The last trips, with time and honey for each',[]),('graph','The report with graphs',[_hours]),('screenshot','A picture of the game right now',[]),
 ('console','The latest checks and moves of the macro',[dict(type=4,name='lines',description='How many lines, 15 if left out',min_value=1,max_value=30)]),('settings','The settings in use',[]),
 ('start','Start the macro',[]),('stop','Stop the macro now',[]),('finish','Bring this bag home, make honey, then stop',[]),
 ('returnat','Change how full the backpack gets before going home',[dict(type=4,name='percent',description='5 to 100',required=True,min_value=5,max_value=100)]),
 ('pattern','Choose the walking pattern for the next start',[dict(type=3,name='name',description='Name of the pattern',required=True)]),('help','All commands',[])]
OWNER={'start','stop','finish','returnat','pattern'}
def amount(text):
    m=re.fullmatch(r'\s*([\d.,]+)\s*(k|m|b|t|qd)?\s*',text.lower())
    try:v=float(m[1].replace(',',''))*{'k':1e3,'m':1e6,'b':1e9,'t':1e12,'qd':1e15}.get(m[2],1)
    except (TypeError,ValueError):return None
    return v if 0<v<1e18 else None
def bar(v):n=min(10,max(0,round(v*10)));return '▰'*n+'▱'*(10-n)
def rate(st,secs):
    """(honey per hour, seconds it is based on) over the last secs seconds of a run, or None."""
    if not st or not st.rows or st.honey is None:return None
    q=st.span(st.rows[-1][0]-secs,st.rows[-1][0]);return (q['earned']*3600/q['secs'],q['secs'],q) if q and q['secs']>=30 else None
def ready_in(st,percent):
    """Seconds until the backpack is ready, from how it filled in the last minutes."""
    if not st or not st.rows:return None
    end=st.rows[-1]
    q=[r for r in st.rows if r[0]>end[0]-150 and r[5]==end[5] and r[3]=='Gathering']
    if len(q)<3 or q[-1][0]-q[0][0]<20 or q[-1][2]-q[0][2]<=.01:return None
    return max(0,(percent/100-q[-1][2])/((q[-1][2]-q[0][2])/(q[-1][0]-q[0][0])))
class Answers:
    """Turns a command into (embed, picture). view is the app window: job, stats, running(), cfg, log and act(name, value)."""
    def __init__(s,view):s.v=view
    def __call__(s,name,opts):return getattr(s,'do_'+name)(**opts)
    def card(s,title,text='',color=BLUE,fields=()):return dict(title=title,description=text[:4000],color=color,fields=[dict(name=k,value=str(v),inline=True) for k,v in fields]),None
    def idle(s):return s.card('No run yet','The macro has not run since the app was opened. Use /start.',GREY)
    def do_progress(s):
        j,st=s.v.job,s.v.stats
        if not j:return s.idle()
        live=s.v.running();r=rate(st,3600);eta=ready_in(st,s.v.cfg['percent']) if live else None
        text=f'Backpack {bar(j.level)} {j.level*100:.0f}% (returns at {s.v.cfg["percent"]}%)'+(f'\nReady in about {hourly.spell(eta)}' if eta else '')+f'\nUpdated <t:{int(time.time())}:R>'
        return s.card(f'Trip {j.cycles+1}: {STAGE.get(j.stage,"Starting")}' if live else 'Not running',text,BLUE if live else GREY,[('Honey now',hourly.short(st.honey) if st and st.honey is not None else 'not readable'),('Made in this run',hourly.short(st.earned) if st and st.honey is not None else 'not readable'),('Honey per hour',hourly.short(r[0]) if r else 'not yet known'),('Honey trips',j.cycles),('Tokens',j.tokens),('Bags lost',j.bags),('Time running',clock(s.v.seconds()))])
    def do_calculate(s,hours=1):
        st=s.v.stats;r=rate(st,hours*3600)
        if not s.v.job:return s.idle()
        if not r:return s.card('Not enough yet','The honey counter has to be readable for at least 30 seconds of a run.',GREY)
        per,secs,q=r;less=secs<hours*3600-60
        return s.card(f'Last {hourly.spell(secs)}',f'The run is shorter than {hours} hour{"s" if hours>1 else ""}, so this covers all of it.' if less else '',GREEN,[('Honey made',hourly.short(q['earned'])),('Honey per hour',hourly.short(per)),('Honey trips',q['trips']),('Tokens',q['tokens']),('At this pace, 8 hours',hourly.short(per*8)),('At this pace, 24 hours',hourly.short(per*24))])
    def do_honey(s):
        st=s.v.stats
        if not s.v.job:return s.idle()
        if not st or st.honey is None:return s.card('Honey','The counter could not be read yet.',GREY)
        r=rate(st,3600);return s.card(f'{hourly.short(st.honey)} honey',f'{st.honey:,} exactly',GREEN,[('Made in this run',hourly.short(st.earned)),('Honey per hour',hourly.short(r[0]) if r else 'not yet known')])
    def do_backpack(s):
        j=s.v.job
        if not j:return s.idle()
        eta=ready_in(s.v.stats,s.v.cfg['percent']) if s.v.running() else None
        return s.card(f'Backpack {j.level*100:.0f}%',f'{bar(j.level)}\nGoes home at {s.v.cfg["percent"]}%'+(f', in about {hourly.spell(eta)}' if eta else ''))
    def do_goal(s,amount):
        want,st=globals()['amount'](amount),s.v.stats
        if not want:return s.card('Not a number I know','Try 2B, 750M or 1.5T.',RED)
        r=rate(st,3600)
        if not r or r[0]<=0:return s.card('Not enough yet','The pace is not known yet. Try again after the first honey trip.',GREY)
        left=want-st.honey
        if left<=0:return s.card('Already there',f'You have {hourly.short(st.honey)}.',GREEN)
        t=left/r[0]*3600;return s.card(f'{hourly.short(want)} honey',f'{hourly.short(left)} to go. At {hourly.short(r[0])} per hour that takes about {hourly.spell(t) if t<172800 else f"{t/86400:.1f} days"}'+(f', around <t:{int(time.time()+t)}:f>.' if t<3e7 else '.'),GREEN)
    def do_stats(s):
        j,st=s.v.job,s.v.stats
        if not j:return s.idle()
        words=hourly.summary(st,st.rows[0][0],st.rows[-1][0])[1] if st and st.span(st.rows[0][0],st.rows[-1][0]) else {}
        return s.card('This run' if s.v.running() else 'Last run','',BLUE,[(k,v) for g in ('Session','Activity','Results') for k,v in words.get(g,())]+[('Bags lost',j.bags),('Problems',j.lost)])
    def do_trips(s):
        st=s.v.stats;rows=list(st.rows) if st else [];ends=[a for a,b in zip(rows,rows[1:]) if b[5]>a[5]]
        if not ends:return s.card('No finished trip yet','',GREY)
        marks=[rows[0]]+ends;return s.card(f'{len(ends)} trips','\n'.join(f'**{i+1}.** {hourly.spell(b[0]-a[0])}, {b[4]-a[4]} tokens'+(f', {hourly.short(b[1]-a[1])} honey' if st.honey is not None else '') for i,(a,b) in list(enumerate(zip(marks,marks[1:])))[-12:]))
    def do_graph(s,hours=1):
        st=s.v.stats
        if not st or not st.rows or not st.span(st.rows[-1][0]-hours*3600,st.rows[-1][0]) or st.rows[-1][0]-st.rows[0][0]<60:return s.card('Not enough yet','Graphs need at least a minute of a run.',GREY)
        a,b=st.rows[-1][0]-hours*3600,st.rows[-1][0];return dict(title=f'Last {hourly.spell(min(b-a,b-st.rows[0][0]))}',color=GREEN),hourly.draw(st,a,b,time.time()-time.monotonic())
    def do_screenshot(s):
        im=s.v.snap();return (dict(title='The game right now',color=BLUE),im) if im else s.card('No picture','The game is closed or minimised.',GREY)
    def do_console(s,lines=15):
        import console
        text='\n'.join(console.line(q)[:110] for q in s.v.log.last(lines)).replace('```',"'''");return s.card('Console',f'```\n{text[-3900:]}\n```' if text else 'Nothing yet.')
    def do_settings(s):
        f=s.v.cfg;return s.card('Settings','',BLUE,[('Goes home at',f'{f["percent"]}%'),('Walking speed',f['speed']),('Pattern',f['pattern']),('Tokens',{'free':'anywhere','near':'near the line','line':'ignored'}[f['reach']]),('Glider','yes' if f['glider'] else 'no'),('Repeats','yes' if f['repeat'] else 'one trip'),('Slots in use',', '.join(str(i+1) for i,q in enumerate(f['slots']) if q['when']!='off') or 'none')])
    def act(s,name,value=None):ok,text=s.v.act(name,value);return s.card('Done' if ok else 'Not done',text,GREEN if ok else RED)
    def do_start(s):return s.act('start')
    def do_stop(s):return s.act('stop')
    def do_finish(s):return s.act('finish')
    def do_returnat(s,percent):return s.act('returnat',percent)
    def do_pattern(s,name):return s.act('pattern',name)
    def do_help(s):return s.card('Commands','\n'.join(f'**/{n}** {d}'+(' *(owner only)*' if n in OWNER else '') for n,d,_ in COMMANDS))
class Bot:
    """Keeps the connection. state is what the app shows."""
    def __init__(s,token,view):
        s.token,s.answer,s.view=token,Answers(view),view;s.state='Connecting';s.app=number(token);s.owners=set();s.off=threading.Event();s.live={}
        s.thread=threading.Thread(target=s.work,daemon=True);s.thread.start()
    def close(s):s.off.set()
    def setup(s):
        q=rest('GET','oauth2/applications/@me',s.token);s.app=q['id'];team=q.get('team') or {};s.owners={m['user']['id'] for m in team.get('members',())} or {q['owner']['id']}
        rest('PUT',f'applications/{s.app}/commands',s.token,[dict(name=n,description=d,options=o,type=1,contexts=[0],integration_types=[0]) for n,d,o in COMMANDS])
    def work(s):
        pause=5
        while not s.off.is_set():
            t=time.monotonic()
            try:s.session()
            except Closed as ex:
                if ex.code in (4004,4010,4011,4012,4013,4014):s.state='Discord does not accept this token';return
                s.state='Reconnecting'
            except urllib.error.HTTPError as ex:
                if ex.code==401:s.state='Discord does not accept this token';return
                s.state=f'Discord answered with error {ex.code}, trying again'
            except Exception:s.state='No connection, trying again'          # whatever a broken line sends, the thread has to live on
            pause=5 if time.monotonic()-t>120 else min(300,pause*2);s.off.wait(pause)          # Discord limits how often a bot may connect
    def session(s):
        s.setup();w=Socket(HOST,'/?v=10&encoding=json',s.plain)
        try:
            seq=None;beat=due=None;heard=True
            while not s.off.is_set():
                m=w.recv();now=time.monotonic()
                if beat and now>=due:
                    if not heard:raise Closed()          # no answer to the last heartbeat: the line is dead
                    w.send(json.dumps(dict(op=1,d=seq)));heard=False;due=now+beat
                if m is None:continue
                m=json.loads(m);seq=m.get('s') or seq;op=m['op']
                if op==10:
                    beat=m['d']['heartbeat_interval']/1000;due=now+beat*.5
                    w.send(json.dumps(dict(op=2,d=dict(token=s.token,intents=0,properties=dict(os='windows',browser='ambertrail',device='ambertrail')))))
                elif op==11:heard=True
                elif op==1:w.send(json.dumps(dict(op=1,d=seq)))
                elif op in (7,9):raise Closed()
                elif op==0 and m['t']=='READY':s.state='Connected'
                elif op==0 and m['t']=='INTERACTION_CREATE' and m['d'].get('type')==2:threading.Thread(target=s.handle,args=(m['d'],),daemon=True).start()
        finally:w.close()
    plain=None          # test hook: address of a stand-in without encryption
    def handle(s,d):
        try:
            name=d['data']['name'];opts={q['name']:q['value'] for q in d['data'].get('options',())};who=(d.get('member') or d)['user']['id']
            spec=next((q for q in COMMANDS if q[0]==name),None)
            if not spec:return
            no='Only the owner of this bot can use this command.' if name in OWNER and who not in s.owners else None
            rest('POST',f'interactions/{d["id"]}/{d["token"]}/callback',None,dict(type=5,data=dict(flags=64) if no else {}))          # Discord waits only 3 seconds, so say "thinking" first
            path=f'{s.app}/{d["token"]}/messages/@original';put=lambda e,im=None:report.call('PATCH',path,e,im,API+'webhooks/')
            if no:put(dict(title='Not allowed',description=no,color=RED));return
            try:e,im=s.answer(name,opts)
            except Exception as ex:e,im=dict(title='That did not work',description=type(ex).__name__,color=RED),None
            put(e,im)
            if name=='progress' and s.view.running():s.follow(d.get('channel_id'),put)
        except (OSError,KeyError,report.Gone):pass          # the message is gone or the line is down; the next command starts afresh
    def follow(s,place,put):
        """Keeps one /progress message per channel up to date."""
        me=s.live[place]=object();end=time.monotonic()+LIVE;run=s.view.job
        while not s.off.wait(GAP) and s.live.get(place) is me:
            over=time.monotonic()>end or not s.view.running() or s.view.job is not run;e,_=s.answer('progress',{})
            if over:e['footer']=dict(text='Live updates ended. Use /progress again.')
            put(e)
            if over:break
        if s.live.get(place) is me:del s.live[place]
