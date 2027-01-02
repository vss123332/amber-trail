"""Progress reports to a Discord channel webhook. One message per trip, edited while the trip runs, plus one for each problem and for the end.
Runs on its own thread, so a slow or missing connection never holds up the macro."""
import ctypes as c,io,json,queue,re,threading,time,urllib.error,urllib.request
from ctypes import wintypes as w
from PIL import Image
import hourly
BASE='https://discord.com/api/webhooks/'
HOUR,LEAST,SAMPLE=3600,300,3          # seconds between reports with graphs, the shortest run that gets one at its end, and between samples
EVERY=30          # seconds between edits of the live message
STAGE={'hive':'At the hive','cannon':'Heading to the field','field':'Gathering','home':'Heading home','honey':'Making honey','event':'At a Beesmas stop'}
GREEN,BLUE,RED,GREY=0x6FCF74,0x5B8DEF,0xE5534B,0x8A94A6
class Gone(Exception):pass
def clock(s):s=int(s);return f'{s//3600}:{s//60%60:02d}:{s%60:02d}'
def parse(text):
    """The 'id/token' part of a Discord webhook link, or None. Only this part is kept, so reports can go nowhere but Discord."""
    m=re.fullmatch(r'https://(?:(?:canary|ptb)\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/(\d{5,25})/([\w-]{20,120})/?',text.strip(),re.A)
    return f'{m[1]}/{m[2]}' if m else None
_u,_g=c.WinDLL('user32'),c.WinDLL('gdi32')          # own copies: the argument types below stay out of the shared ones
_u.GetDC.restype=_g.CreateCompatibleDC.restype=_g.CreateCompatibleBitmap.restype=_g.SelectObject.restype=w.HANDLE
_u.GetDC.argtypes=[w.HWND];_u.ReleaseDC.argtypes=[w.HWND,w.HDC];_u.GetClientRect.argtypes=[w.HWND,c.c_void_p];_u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT]
_g.CreateCompatibleDC.argtypes=_g.DeleteDC.argtypes=[w.HDC];_g.CreateCompatibleBitmap.argtypes=[w.HDC,c.c_int,c.c_int];_g.SelectObject.argtypes=[w.HDC,w.HANDLE];_g.DeleteObject.argtypes=[w.HANDLE]
_g.GetDIBits.argtypes=[w.HDC,w.HANDLE,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT]
def picture(h):
    """JPEG of one window only, never of what lies over it, or None when it cannot be read (closed or minimised)."""
    r=w.RECT();_u.GetClientRect(h,c.byref(r));a,b=r.right,r.bottom
    if a<200 or b<200:return None
    screen=_u.GetDC(None);dc=_g.CreateCompatibleDC(screen);bmp=_g.CreateCompatibleBitmap(screen,a,b);old=_g.SelectObject(dc,bmp)
    try:
        ok=_u.PrintWindow(h,dc,3)          # 3: client area, including what the graphics card draws
        _g.SelectObject(dc,old);raw=c.create_string_buffer(a*b*4);head=(c.c_int32*10)(40,a,-b,1|32<<16)
        ok=ok and _g.GetDIBits(dc,bmp,0,b,raw,head,0)
    finally:_g.DeleteObject(bmp);_g.DeleteDC(dc);_u.ReleaseDC(None,screen)
    if not ok:return None
    im=Image.frombuffer('RGB',(a,b),raw,'raw','BGRX',0,1).copy();im.thumbnail((1280,1280))
    if max(hi-lo for lo,hi in im.getextrema())<8:return None          # blank
    out=io.BytesIO();im.save(out,'JPEG',quality=80);return out.getvalue()
def pack(embed,image):
    """Request body and content type. The attachment list also replaces the picture of an edited message."""
    png=bool(image) and image[:4]==b'\x89PNG';name='graphs.png' if png else 'game.jpg'
    data=dict(embeds=[dict(embed,image=dict(url='attachment://'+name)) if image else embed],allowed_mentions=dict(parse=[]),attachments=[dict(id=0,filename=name)] if image else [])
    text=json.dumps(data).encode()
    if not image:return text,'application/json'
    b=b'amber-trail-7f3a9c51e2';line=b'\r\n'          # shortcut: fixed separator, a JPEG holding these exact bytes is not a real risk
    return line.join([b'--'+b,b'Content-Disposition: form-data; name="payload_json"',b'Content-Type: application/json',b'',text,b'--'+b,b'Content-Disposition: form-data; name="files[0]"; filename="'+name.encode()+b'"',b'Content-Type: image/'+(b'png' if png else b'jpeg'),b'',image,b'--'+b+b'--',b'']),'multipart/form-data; boundary='+b.decode()
def call(method,path,embed,image=None,base=None):
    """Send one message. Raises Gone when Discord no longer knows it, OSError when it could not be delivered."""
    body,kind=pack(embed,image)
    for last in (False,True):
        q=urllib.request.Request((base or BASE)+path,body,{'Content-Type':kind,'User-Agent':'DiscordBot (local webhook client, 1.0)'},method=method)
        try:
            with urllib.request.urlopen(q,timeout=10) as r:return json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as ex:
            if ex.code in (401,404):raise Gone from None
            if ex.code!=429 or last:raise OSError(f'Discord answered with error {ex.code}') from None
            try:pause=float(ex.headers.get('Retry-After') or 1)
            except ValueError:pause=1
            time.sleep(min(30,pause))
        except ValueError:raise OSError('Discord sent an unreadable answer') from None
def test(hook):
    """Send a test message. Returns what to show the user."""
    try:call('POST',hook+'?wait=true',dict(title='Amber Trail is connected',description='Progress reports will appear in this channel.',color=GREEN));return 'Test message sent. Check your channel.'
    except Gone:return 'Discord does not know this link. The webhook may have been deleted.'
    except Exception as ex:return f'{ex}.' if 'Discord' in str(ex) else 'Discord could not be reached. Check your internet connection.'
class Reporter:
    """Watches a running job. note() must be called with every status text, from the job's own thread; finish() ends the reports."""
    def __init__(s,hook,job,percent,snap=lambda:None,count=lambda:None):
        """snap: returns a JPEG of the game, or None for a report without a picture. count: reads the honey total, or None."""
        s.hook,s.job,s.percent,s.snap,s.count=hook,job,percent,snap,count;s.stats=hourly.Stats();s.began=time.monotonic();s.q=queue.Queue();s.trouble=(0,0);s.error='';s.dead=not hook;s.card=None          # without a link it only keeps the numbers, for the bot
        s.thread=threading.Thread(target=s.work,daemon=True);s.thread.start()
    def note(s,text):
        now=(s.job.lost,s.job.bags)          # the job counts a failure right before it describes it
        if now!=s.trouble:s.trouble=now;s.q.put(('problem',text,s.look()))
    def finish(s,text):s.q.put(('end',text,s.look()))
    def look(s):
        try:return s.snap()
        except Exception:return None          # a report without a picture beats no report, and the macro must go on
    def send(s,method,path,embed,image=None):
        if s.dead:return None
        try:r=call(method,s.hook+path,embed,image);s.error='';return r
        except Gone:
            if method=='PATCH':s.card=None          # someone deleted the message: the next update posts a new one
            else:s.dead=True;s.error='the webhook no longer exists'
        except OSError as ex:s.error=str(ex) if 'Discord' in str(ex) else 'no connection'
        except Exception as ex:s.error=type(ex).__name__          # a report must never end the thread
    def totals(s):
        j=s.job;m=getattr(j,'memory',None);return [dict(name=n,value=str(v),inline=True) for n,v in (('Honey trips',j.cycles),('Tokens',f'{j.tokens} ({sum(m.sure.values())} proven)' if m and m.sure else j.tokens),('Bags lost',j.bags),('Time running',clock(time.monotonic()-s.began)))]
    def live(s,trip):
        j=s.job;n=min(10,round(j.level*10));s.put(dict(title=f'Trip {trip}: {STAGE.get(j.stage,"Starting")}',color=BLUE,description=f'Backpack {"▰"*n}{"▱"*(10-n)} {j.level*100:.0f}% (returns at {s.percent}%)\nUpdated <t:{int(time.time())}:R>',fields=s.totals()),s.look())
    def sample(s,now):
        try:total=s.count()
        except Exception:total=None          # the game may be closing
        s.stats.add(now,total,s.job)
    def graphs(s,a,b,title):
        """The report with graphs over the samples from a to b."""
        try:
            if s.dead or not s.stats.span(a,b):return
            shift=time.time()-time.monotonic();words=hourly.summary(s.stats,a,b)[1];icon={'This period':'🍯','Session':'🕒','Activity':'🐝','Results':'🎯'}
            fields=[dict(name=f'{icon[k]} {k}',value='\n'.join(f'{n}: **{v}**' for n,v in q),inline=True) for k,q in words.items()]
            m=getattr(s.job,'memory',None);best=list(m.report()['names'].items())[:6] if m and m.found else []
            if best:fields.append(dict(name='🪙 Tokens of this run',value='\n'.join(f'{n}: **{q[1]+q[2]}** of {q[0]} seen, {q[1]} proven' for n,q in best),inline=False))
            s.send('POST','?wait=true',dict(title=time.strftime('[%H:%M] ',time.localtime(b+shift))+title,color=GREEN,fields=fields),hourly.draw(s.stats,a,b,shift))
        except Exception as ex:s.error=f'no graphs: {type(ex).__name__}'          # must never end the reports
    def put(s,embed,image=None):
        if s.card:s.send('PATCH',f'/messages/{s.card}',embed,image)
        else:s.card=(s.send('POST','?wait=true',embed,image) or {}).get('id')
    def work(s):
        j=s.job;trips=tokens=0;since=told=s.began;due=take=0;last=None
        while True:
            try:kind,text,image=s.q.get(timeout=1)
            except queue.Empty:kind=text=image=None
            done,got,now=j.cycles,j.tokens,time.monotonic()
            if now>=take or kind=='end':s.sample(now);take=now+SAMPLE
            if now-told>=HOUR:s.graphs(told,now,'Hourly report');told=now
            if done>trips:          # close this trip's message; the next one starts below it
                s.put(dict(title=f'Trip {done}: honey made',color=GREEN,description=f'{got-tokens} tokens in {clock(now-since)}',fields=s.totals()),image or s.look());s.card=None;trips,tokens,since,due,last=done,got,now,now+2,j.stage          # a run that ends here posts no new trip
            if kind=='problem':s.send('POST','?wait=true',dict(title='Problem',color=RED,description=text[:500]),image)
            elif kind=='end':
                if s.card:s.put(dict(title=f'Trip {trips+1}: not finished',color=GREY,description=f'{got-tokens} tokens in {clock(now-since)}'))
                if now-told>=LEAST:s.graphs(told,now,'Last part of this run' if told>s.began else 'Report of this run')
                calm=text in ('Stopped','One trip done');s.send('POST','?wait=true',dict(title='Run finished' if calm else 'Run stopped by itself',color=GREY if calm else RED,description=text[:500],fields=s.totals()),image);return
            elif kind is None and (now>=due or j.stage!=last and now>=due-EVERY+5):s.live(trips+1);last=j.stage;due=now+EVERY
