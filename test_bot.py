"""Offline checks for the Discord commands, against a stand-in for Discord. Run: py test_bot.py"""
import base64,hashlib,json,re,socket,struct,threading,time,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import bot,console,hourly,report
tok=base64.urlsafe_b64encode(b'123456789012345678').decode().rstrip('=')+'.Gabcde.'+'x'*38
assert bot.parse(f' Bot {tok}\n')==tok and bot.number(tok)=='123456789012345678' and bot.unlock(bot.lock(tok))==tok and tok not in bot.lock(tok)
for bad in ('','hello','a.b.c',tok+'/x',tok.replace('.','/'),'https://discord.com/api/webhooks/1/2'):assert bot.parse(bad) is None,bad
assert bot.unlock('rubbish')=='' and [bot.amount(q) for q in ('2B','1.5t','750,000',' 3 qd','0','x','-1b','1e9')]==[2e9,1.5e12,750000,3e15,None,None,None,None]
# what Discord accepts as a command list
for n,d,o in bot.COMMANDS:
    assert re.fullmatch(r'[a-z]{1,32}',n) and 1<=len(d)<=100 and hasattr(bot.Answers,'do_'+n)
    for q in o:assert re.fullmatch(r'[a-z]{1,32}',q['name']) and 1<=len(q['description'])<=100
assert len({q[0] for q in bot.COMMANDS})==len(bot.COMMANDS)<=100
# a run of two hours: a trip every 6 minutes, 1M honey a minute while converting
class Job:stage='field';level=.5;cycles=0;tokens=0;bags=1;lost=2
class View:
    job=None;stats=None;log=console.Log();cfg=dict(percent=95,speed=25.,pattern='Snake',reach='near',glider=True,repeat=True,slots=[dict(when='off'),dict(when='field')]);on=False;did=[];pic=None
    def running(s):return s.on
    def seconds(s):return 7200
    def snap(s):return s.pic
    def act(s,name,value=None):s.did.append((name,value));return True,'ok'
def good(e,im):
    assert 1<=len(e['title'])<=256 and len(e.get('description',''))<=4096 and len(e.get('fields',()))<=25,e
    for f in e.get('fields',()):assert 1<=len(f['name'])<=256 and 1<=len(f['value'])<=1024,(e['title'],f)
    assert im is None or im[:2] in (b'\xff\xd8',b'\x89P');return e
v=View();ask=bot.Answers(v);args=dict(goal=dict(amount='2B'),returnat=dict(percent=80),pattern=dict(name='Snake'))
call=lambda n,**k:good(*ask(n,k or args.get(n,{})))
for n,_,_ in bot.COMMANDS:call(n)          # before the first run nothing may break
st=hourly.Stats();j=v.job=Job();now=time.monotonic();st.add(now-7200,None,j);v.stats=st
for n,_,_ in bot.COMMANDS:call(n)          # a run whose counter cannot be read
st=v.stats=hourly.Stats();honey=10**9
for t in range(0,7201,10):
    k=t%360;j.stage='field' if k<300 else 'honey';j.level=min(.95,k/300) if k<300 else .95*(1-(k-300)/60);j.cycles=t//360;j.tokens=t//5;honey+=170000 if k>=300 else 0;st.add(now-7200+t,honey,j)
j.stage='field';v.on=True
for n,_,_ in bot.COMMANDS:call(n)
val=lambda e,k:next(f['value'] for f in e['fields'] if f['name']==k)
e=call('calculate');assert val(e,'Honey made')==hourly.short(st.span(st.rows[-1][0]-3600,st.rows[-1][0])['earned']) and val(e,'Honey trips')=='10',e
assert abs(bot.rate(st,3600)[0]-10.2e6)<2e5 and 'covers all' in call('calculate',hours=24)['description'] and not call('calculate',hours=2)['description']
assert len(call('trips')['description'].splitlines())==12 and '20 trips' in call('trips')['title']
e=call('goal',amount='1.5B');assert 'hours' in e['description'] or 'days' in e['description'] or 'h ' in e['description'],e
assert call('goal',amount='5')['title']=='Already there' and call('goal',amount='lots')['title']=='Not a number I know'
st.rows.append((now+1,st.earned,.0,'Gathering',j.tokens,j.cycles));[st.rows.append((now+1+i*10,st.earned,i*.05,'Gathering',j.tokens,j.cycles)) for i in range(1,7)]
assert abs(bot.ready_in(st,95)-130)<5,bot.ready_in(st,95)
# the connection
ws=socket.create_server(('127.0.0.1',0));seen=[];rest=[];line=[None]
def read(s):
    def take(n):
        b=b''
        while len(b)<n:
            q=s.recv(n-len(b))
            if not q:raise OSError
            b+=q
        return b
    h=take(2);n=h[1]&127;assert h[1]&128,'a client has to mask'
    n=struct.unpack('>H',take(2))[0] if n==126 else n;m=take(4);return h[0]&15,bytes(x^m[i%4] for i,x in enumerate(take(n)))
def frame(d,op=1,last=True):
    d=d if isinstance(d,bytes) else json.dumps(d).encode();n=len(d);return bytes([(128 if last else 0)|op])+(bytes([n]) if n<126 else bytes([126])+struct.pack('>H',n))+d
visits=[0]
def gateway():
    while True:
        s,_=ws.accept();visits[0]+=1;h=b''
        while b'\r\n\r\n' not in h:h+=s.recv(999)
        s.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n'+frame(dict(op=10,d=dict(heartbeat_interval=600))));line[0]=s          # greeting in one piece with the first message
        try:
            while True:
                op,d=read(s);seen.append((op,d if op!=1 else json.loads(d)))
                if op==1 and seen[-1][1]['op']==2:s.sendall(frame(b'hi',9)+frame(dict(op=0,s=1,t='READY',d={})))
                if op==1 and seen[-1][1]['op']==1:s.sendall(frame(dict(op=11)))
        except OSError:pass
threading.Thread(target=gateway,daemon=True).start();code=[200]
class Rest(BaseHTTPRequestHandler):
    def go(s):
        raw=s.rfile.read(int(s.headers.get('Content-Length') or 0));rest.append((s.command,s.path,s.headers.get('Authorization'),raw))
        s.send_response(code[0]);s.end_headers();s.wfile.write(json.dumps(dict(id='77',owner=dict(id='1'))).encode())
    do_GET=do_POST=do_PUT=do_PATCH=go
    def log_message(s,*a):pass
web=ThreadingHTTPServer(('127.0.0.1',0),Rest);threading.Thread(target=web.serve_forever,daemon=True).start()
bot.API=f'http://127.0.0.1:{web.server_port}/';bot.Bot.plain=ws.getsockname();bot.GAP=.2
def until(ok,t=9):
    end=time.monotonic()+t
    while not ok():
        assert time.monotonic()<end,(seen[-3:],[q[:2] for q in rest[-4:]]);time.sleep(.02)
b=bot.Bot(tok,v);until(lambda:b.state=='Connected' and any(q[0]==10 for q in seen));assert (10,b'hi') in seen,'a ping needs its answer'
assert rest[1][:3]==('PUT','/applications/77/commands','Bot '+tok) and len(json.loads(rest[1][3]))==len(bot.COMMANDS)
until(lambda:sum(q[0]==1 and q[1]['op']==1 for q in seen)>=2)          # heartbeats
def press(name,who='1',opts=(),split=False):
    d=json.dumps(dict(op=0,s=2,t='INTERACTION_CREATE',d=dict(id='5',type=2,token='tk',channel_id='9',member=dict(user=dict(id=who)),data=dict(name=name,options=[dict(name=k,value=x) for k,x in opts]),pad='x'*300))).encode()
    n=len(rest);line[0].sendall(frame(d[:200],1,False)+frame(d[200:],0) if split else frame(d));return n
edits=lambda n:[q for q in rest[n:] if q[0]=='PATCH']
n=press('honey',split=True);until(lambda:edits(n));assert rest[n][:3]==('POST','/interactions/5/tk/callback',None) and edits(n)[0][1]=='/webhooks/77/tk/messages/@original'
v.did.clear();n=press('stop',who='2');until(lambda:edits(n));assert not v.did and b'Only the owner' in edits(n)[0][3] and json.loads(rest[n][3])['data']=={'flags':64}
n=press('returnat',opts=[('percent',80)]);until(lambda:edits(n));assert v.did==[('returnat',80)]
n=press('graph');until(lambda:edits(n));assert b'\x89PNG' in edits(n)[0][3]
n=press('progress');until(lambda:len(edits(n))>=4);v.on=False;until(lambda:b'Live updates ended' in edits(n)[-1][3]);k=len(edits(n));time.sleep(.6);assert len(edits(n))==k and not b.live,'live updates end with the run'
line[0].shutdown(2);until(lambda:visits[0]>=2 and b.state=='Connected',25)          # the line drops: connect again
b.close();code[0]=401;b=bot.Bot(tok,v);until(lambda:'does not accept' in b.state);b.thread.join(3);assert not b.thread.is_alive()
assert not any(tok.encode() in q[3] for q in rest)
print('all bot checks passed')
