"""The pages behind Tokens: what was collected, and the book with every kind the macro knows. Numbers come from the running macro or from the sessions on disk."""
import json,re,time
from pathlib import Path
import numpy as np
from PIL import Image
import fields,tokens
here=Path(__file__).resolve().parent
TABS=('Order','Collected','Book')
TEXT={'Honey':'Gives honey at once.','Focus':'Raises the chance of critical pollen for a while. Stacks.','Haste':'Makes you walk faster for a while. Stacks.','Melody':'Makes critical pollen stronger for a while.','Token Link':'Collects the other tokens around you in one go.','Baby Love':'Raises all pollen for a while.','Inspire':'Raises all pollen for a while. Stacks.','Red Boost':'More red pollen for a while. Stacks.','Blue Boost':'More blue pollen for a while. Stacks.','White Boost':'More white pollen for a while. Stacks.','Blue Bomb':'Collects blue pollen around the bee that made it.','Red Bomb':'Collects red pollen around the bee that made it.','Buzz Bomb':'Collects pollen around the bee that made it.','Blue Bomb Sync':'Works together with Blue Bombs.','Red Bomb Sync':'Works together with Red Bombs.','Blue Pulse':'A wave through your blue bees.','Red Pulse':'A wave through your red bees.','Pollen Mark':'Puts up a sign. Collect pollen near it.','Honey Mark':'Puts up a sign that turns pollen near it into honey.','Scratch':'Scratches rows of flowers.','Beamstorm':'Beams collect pollen from above.','Rage':'Makes your bees attack harder for a while.','Impale':'Spikes that hurt creatures.','Summon Frog':'Calls a frog that collects pollen.','Inflate Balloon':'Blows up a balloon in the field.','Beesmas Cheer':'Event token.','Snowflake':'Event item.','Strawberry':'Item, a treat for bees.','Blueberry':'Item, a treat for bees.','Sunflower Seed':'Item, a treat for bees.','Pineapple':'Item, a treat for bees.','Gingerbread':'Event item.'}
def facts():
    """{name: [pictures in the test, share named right or None, real pictures it learned from]}, written by makebook.py."""
    try:return json.loads((here/'tokeninfo.json').read_text(encoding='utf8'))
    except (OSError,ValueError):return {}
FACTS=facts();NAMES=[n for n in FACTS.get('names',{})]
def sign(n):
    q=tokens.PROOF.get(n)
    return 'Several buffs at the top left are renewed at once.' if n=='Token Link' else f"The {' or '.join(q)} icon at the top left is renewed." if q else 'The game shows no sign for it, so it only ever counts as possibly collected.'
def sound(q):
    """A report from disk or from the macro, or None when it is damaged."""
    num=lambda v:isinstance(v,(int,float)) and not isinstance(v,bool)
    return q if isinstance(q,dict) and all(num(q.get(k)) for k in('found','sure','maybe','missed')) and isinstance(q.get('names'),dict) and all(isinstance(v,list) and len(v)==4 and all(map(num,v)) for v in q['names'].values()) else None
def report(w):
    """(report, where it comes from) of the running macro, else of the newest session that has one."""
    m=getattr(w.job,'memory',None)
    if m is not None and m.found:return sound(m.report()),'This run' if w.running() else 'The last run'
    for r in reversed(w.past.rows):
        q=sound(r.get('kinds'))
        if q:return q,time.strftime('%d %b %H:%M',time.localtime(r['began']))
    return None,''
def tabs(w):
    for i,k in enumerate(TABS):w.button('tab '+k,w.WIDE-28-330+i*112,84,106,38,k,lambda k=k:setattr(w,'tab',k),'on' if w.tab==k else 'plain',10)
def collected(w):
    t=w.t;q,when=report(w);w.text(28,82,'Tokens collected',20,None,True)
    if not q:w.shape(28,136,w.WIDE-56,476,t['panel'],t['line'],r=20);w.text(w.WIDE/2,360,'Nothing yet. The numbers of your next run appear here.',14,None,True,'center');return
    w.text(28,112,when,10,t['dim']);got=q['sure']+q['maybe'];sec=q.get('seconds')
    for i,(v,l) in enumerate([(f"{q['sure']:,}",'Proven'),(f"{q['maybe']:,}",'Possibly collected'),(f"{q['found']:,}",'Seen'),(f"{q['missed']:,}",'Seen, not collected'),(f"{100*got/q['found']:.0f}%" if q['found'] else '-','Of those seen'),(f'{sec:.1f} s' if sec else '-','Time for one')]):
        x=28+i*152;w.shape(x,136,144,68,t['panel'],t['line'],r=18);w.text(x+16,144,v,16,None,True);w.text(x+16,177,l,9,t['dim'])
    w.shape(28,214,520,398,t['panel'],t['line'],r=20);w.text(48,224,'By kind',10,t['dim'])
    for x,l in ((300,'Proven'),(372,'Possibly'),(444,'Missed')):w.text(x+40,224,l,9,t['dim'],anchor='ne')
    w.text(528,224,'Got',9,t['dim'],anchor='ne');rows=list(q['names'].items());most=max([v[1]+v[2] for _,v in rows] or [1]) or 1
    for i,(n,(f,a,b,c)) in enumerate(rows[:12]):
        y=246+i*30;face(w,48,y+1,n,26);w.text(82,y+4,n,11,None,True);k=int(96*(a+b)/most)
        if k>3:w.shape(192,y+9,k,9,t['accent'],r=4)
        for x,v in ((300,a),(372,b),(444,c)):w.text(x+40,y+5,f'{v:,}',10,None if v else t['dim'],anchor='ne')
        w.text(528,y+5,f'{100*(a+b)/f:.0f}%' if f else '-',10,t['dim'],anchor='ne')
    live=w.rep.stats.rows if w.rep and w.rep.stats.rows and getattr(w.job,'memory',None) is not None else []
    w.graph(560,214,372,170,w.curve([(r[0],r[4]) for r in live]) if live else None,'Tokens per minute','live' if live else 'past')
    w.shape(560,394,372,128,t['panel'],t['line'],r=20);w.text(580,404,'Tokens per minute by field, all sessions',10,t['dim']);by={}
    for r in w.past.rows:
        if r.get('tokens') and r['seconds']>=300:v=by.setdefault(r.get('field') or 'pinetree',[0,0]);v[0]+=r['tokens'];v[1]+=r['seconds']
    for i,(k,(n,s)) in enumerate(sorted(by.items(),key=lambda p:-p[1][0]/p[1][1])[:3]):w.text(580,428+i*29,fields.title(k),11,None,True);w.text(912,428+i*29,f'{n*60/s:.1f}',11,anchor='ne')
    if not by:w.text(746,466,'No session of five minutes yet.',11,t['dim'],anchor='center')
    w.shape(560,532,372,80,t['panel'],t['line'],r=20);e=FACTS.get('test')
    w.text(580,540,'Recognition, tested on recordings it never learned from',10,t['dim'])
    w.text(580,560,f"{e['name']*100:.0f}% of the names right from one look, {e['sure']*100:.0f}% when it is sure. {e['pictures']} token pictures. In your fields it can differ." if e else 'No test result in this build.',10,width=336)
def face(w,x,y,name,size):
    """The picture of a kind, cut from the game where there is one."""
    if name not in NAMES:w.shape(x,y,size,size,w.t['line'],shape='Circle');w.text(x+size/2,y+size/2,'?',9,None,True,'center');return
    def make():
        i=NAMES.index(name)*44;im=w.faces.crop((i,0,i+44,44)).resize((size*2,size*2),Image.Resampling.LANCZOS);m=np.hypot(*(np.mgrid[:size*2,:size*2]-size+.5));im.putalpha(Image.fromarray(np.clip((size-m)*255,0,255).astype('uint8')));return im.resize((size,size),Image.Resampling.LANCZOS)
    w.put(x,y,make,('face',name,size))
def book(w):
    import ui
    t=w.t;w.text(28,82,'Token book',20,None,True);q,_=report(w);ignored=w.cfg['unwanted'];n=w.leaf if w.leaf in NAMES else NAMES[0] if NAMES else None
    for i,k in enumerate(NAMES[:35]):
        x,y=28+i%5*106,136+i//5*68;on=k==n;hot=w.area('leaf '+k,x,y,100,62,lambda k=k:setattr(w,'leaf',k));off=k in ignored or tokens.group(k) in ignored
        w.shape(x,y,100,62,ui.mix(t['panel'],t['accent'],.16 if on else .06 if hot else 0),t['text'] if w.focus=='leaf '+k else t['accent'] if on else t['line'],r=12,line=2 if on else 1);face(w,x+35,y+5,k,30);w.text(x+50,y+48,k,8,t['dim'] if off else t['text'],anchor='center')
    w.shape(568,136,364,476,t['panel'],t['line'],r=20)
    if n is None:return
    g=tokens.group(n);face(w,588,154,n,56);w.text(658,156,n,16,None,True);w.text(658,186,f'Line {w.cfg["order"].index(g)+1} of your order: {g}',10,t['dim']);w.text(588,224,TEXT.get(n,''),11,width=324)
    y=272;v=(q or {}).get('names',{}).get(n);f=FACTS.get('names',{}).get(n,[0,None,0])
    for l,x in (('How a pickup is proven',sign(n)),('This run',f'{v[0]} seen, {v[1]} proven, {v[2]} possibly collected' if v else 'Not seen yet'),('Recognition test',f'{f[0]} pictures, {f[1]*100:.0f}% named right' if f[1] is not None else 'Not enough pictures to test it'),('Learned from',f'{f[2]} real pictures from the game' if f[2]>=5 else f'{f[2]} real pictures and drawn ones. Names can be wrong.' if f[2] else 'Drawn pictures only. Names can be wrong.')):
        w.text(588,y,l,9,t['dim']);w.text(588,y+15,x,10,width=324);y+=52 if len(x)>56 else 40
    off=n in ignored;w.button('only',588,446,324,36,'Ignored. Collect it again' if off else 'Ignore this kind',lambda:w.flip_in('unwanted',n),'plain' if not off else 'on',10)
    w.text(588,494,'Last ones seen. A wrong name? Choose the right one on the left, then click its picture.',9,t['dim'],width=324);m=getattr(w.job,'memory',None)
    for i,k in enumerate([k for k in (list(m.ended) if m else []) if k.get('pic') is not None][-7:]):
        x=588+i*47;hot=w.area(f"look {k['id']}",x,528,43,43,lambda k=k:teach(w,k,n));w.put(x,528,Image.fromarray(k['pic']).convert('RGBA').resize((43,43)));w.text(x+21,576,k['kind'].split()[0][:7],8,t['accent'] if hot else t['dim'],anchor='n')
    if w.note:w.text(588,592,w.note,9,t['accent'],width=324)
def teach(w,t,name):
    """Keep this picture under its right name, for the next training."""
    d=w.a.home/'tokens'/re.sub(r'[^A-Za-z ]','',name)
    try:d.mkdir(parents=True,exist_ok=True);Image.fromarray(t['pic']).save(d/f"{int(time.time())}-{t['id']}.png");w.note=f'Kept as {name} for the next training.'
    except OSError as ex:w.note=f'Could not be saved: {ex}'
