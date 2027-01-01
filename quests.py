"""The quest log: reads it with the text recognition that is part of Windows (ocr.ps1) and picks the work the macro can do."""
import difflib,itertools,json,os,re,subprocess,tempfile
from pathlib import Path
import cv2 as cv,numpy as np
from PIL import Image
LEFT,TOP,WIDE=0,160,300          # the list inside the game window: left, top, width. The game never scales it.
low=lambda h:65 if h>=1440 else 126          # free space below the list. shortcut: measured at heights 1440 and 774 only, measure again when another height cuts a task
FIELDS={'pineapple':'pineapple','dandelion':'dandelion','spider':'spider','pumpkin':'pumpkin','rose':'rose','strawberry':'strawberry','pepper':'pepper','mushroom':'mushroom','clover':'clover','bamboo':'bamboo',
 'blue flower':'blueflower','sunflower':'sunflower','cactus':'cactus','pine tree':'pinetree','stump':'stump','coconut':'coconut','mountain top':'mountaintop'}
GIVERS={'Polar Bear':'polar','Brown Bear':'brown','Black Bear':'black','Spirit Bear':'spirit'}
VERB=re.compile(r'(collect|defeat|make|complete|catch|discover|obtain|pop|match|grow|donate|let|share|use|earn|level|give|chase|craft|feed|get|convert|find|hatch|activate|open|win|reach|have|summon|spend|plant|harvest|visit|gather|kill) ',re.I)
_num=lambda t:int(re.sub(r'\D','',re.sub('[lI]','1',re.sub('[oO]','0',t))) or 0)
_far=re.compile(r'\s*([\d.,oOlI]+)\s*/\s*([\d.,oOlI]+)\s*$')
def recognise(pictures):
    """[(picture number, left, top, right, bottom, text)] of all lines in RGB arrays."""
    with tempfile.TemporaryDirectory() as d:
        names=[]
        for i,q in enumerate(pictures):names.append(str(Path(d)/f'{i}.png'));Image.fromarray(q).save(names[-1])
        r=subprocess.run([os.path.join(os.environ.get('SystemRoot',r'C:\Windows'),r'System32\WindowsPowerShell\v1.0\powershell.exe'),'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(Path(__file__).resolve().parent/'ocr.ps1'),*names],capture_output=True,timeout=60,creationflags=0x08000000)
    if r.returncode:raise RuntimeError('Windows text recognition is not available')
    return [(int(q[0].split('.')[0]),*map(int,q[1:5]),q[5]) for q in (l.split('\t') for l in r.stdout.decode('utf8','replace').splitlines()) if len(q)==6]
def pane(im):
    """The list as it is on the screen, from a picture of the whole game window."""
    return im[TOP:im.shape[0]-low(im.shape[0]),LEFT:LEFT+WIDE]
def turns(p):
    """How many turns of the wheel, 100 pixels each, keep enough of the last pane in sight."""
    return max(1,min(5,int(len(p)*.0055)))
def scrolled(a,b):
    """How many pixels the list moved up between two panes, or None when they do not fit together. Four strips look for themselves: a bee covers one or two of them."""
    votes=[];h=min(len(a),len(b));k=min(1,h/900);tall=min(200,h//4)          # a low window has lower strips, closer together
    for y in (20,int(160*k),int(300*k),int(440*k)):
        m=cv.matchTemplate(a[:,8:],b[y:y+tall,8:],cv.TM_CCOEFF_NORMED)[:,0];k=int(m.argmax())
        if m[k]>.6:votes.append(k-y)
    best=max(votes,key=lambda v:sum(abs(v-w)<2 for w in votes),default=None)
    return max(0,best) if best is not None and best>-3 and sum(abs(best-w)<2 for w in votes)>1 else None
def showing(p):
    """Is the list open? Its boxes and titles are in this pane."""
    return len(_boxes(p))+len(layout([p],[0]))>2
def _kind(p):
    """What a pixel row of the list belongs to: r and g the red and green of a task box, H and W a green or white title."""
    r,g,b=map(int,p)
    if r>200 and 80<g<150 and b<130:return 'r'
    if g>195 and r<180 and b<170 and g-b>55:return 'g'
    if abs(r-59)<28 and abs(g-176)<28 and abs(b-88)<32:return 'H'
    return 'W' if min(r,g,b)>212 else '.'
def _runs(v):
    y=0
    for k,g in itertools.groupby(v):n=len(list(g));yield y,n,k;y+=n
TITLE,FIRST,STEP,BOX=30,40,50,40          # heights in pixels: a title, from its top to its first task, from task to task, a task. The game never scales the list.
def _boxes(q):
    """The tops of all whole task boxes in a pane."""
    side=[_kind(c) for c in np.median(q[:,11:16],1)]
    return [y for y in range(12,len(q)-BOX-12) if side[y] in 'rg' and side[y-1] not in 'rg' and sum(c in 'rg' for c in side[y:y+BOX])>BOX-6 and side[y+BOX+1] not in 'rg']
def layout(panes,offsets):
    """Titles and task boxes of the whole list by their colours: [(top of the title, 'H' or 'W', [tops of its tasks])]."""
    heads={};tasks=set();h=panes[0].shape[0];hint=set()
    for q,at in zip(panes,offsets):
        for y,n,k in _runs([_kind(c) for c in np.median(q[:,270:276],1)]):
            if k in 'HW' and TITLE-1<=n<=TITLE+1:heads[at+y]=k
            elif k in 'HW' and n>5:hint.update((at+u,k) for u in range(y,y+n))
        tasks.update(at+y for y in _boxes(q))
    v=sorted(tasks)
    for a,z in zip(v,v[1:]):          # the usual room for a title between two tasks, but a bee sat on it
        if abs(z-a-100)<3 and not any(a<t<z for t in heads):
            k=[k for u,k in hint if z-FIRST<=u<z-FIRST+TITLE]
            if len(k)>5:heads[z-FIRST]=max('HW',key=k.count)
    tops=sorted(heads);out=[]
    for t,end in zip(tops,tops[1:]+[1e9]):out.append((t,heads[t],[y for k in range(40) for y in [t+FIRST+k*STEP] if y<end-20 and any(abs(y-q)<3 for q in tasks)]))
    return out
_known=None
def known():
    global _known
    if _known is None:
        d=json.loads((Path(__file__).resolve().parent/'natro.dat.json').read_text(encoding='utf8'))['quests'];_known=[f'{g}: {q}' for g,v in d.items() for q in v]+["Onett's Yard Art on The Lid","Science Bear's Beesmas Lights","Honey Bee's Honey Wreath?","Spirit Bear's Galentine's Shrine","Polar Bear's Beesmas Feast","Dapper Bear's Samovar","Panda Bear's Snowbear"]
    return _known
_faces=None
def face(panes,offsets,top):
    """Whose quest it is, by the round picture beside the title. A bee can sit on it, so every page counts."""
    global _faces
    if _faces is None:
        try:d=np.load(Path(__file__).resolve().parent/'givers.npz');_faces={k:d[k].astype('float32') for k in d.files}
        except OSError:_faces={}
    best=(.75,None)
    for q,at in zip(panes,offsets):
        y=top-at
        if y<14 or y+34>q.shape[0]:continue
        a=q[y:y+36,2:44].astype('float32')
        for k,f in _faces.items():
            v=float(cv.matchTemplate(a,f,cv.TM_CCOEFF_NORMED).max())
            if v>best[0]:best=v,k
    return best[1]
def _digits(t):
    """Windows reads some digits as letters: IO is 10, OOO is 000."""
    t=re.sub(r'(?<=\d[.,]) (?=\d{3}\b)','',t)
    return re.sub(r'(?<![A-Za-z])(?=[\dIlO.,]*[\dIO])[\dIlOo][\dIlOo.,]*(?![A-Za-z])',lambda m:re.sub('[Il]','1',re.sub('[Oo]','0',m[0])) if len(m[0])>1 else m[0],t)
def _worth(t):
    """How well a line of text reads as a task: the same box is seen on several pages, sometimes with a bee over it."""
    return 2*bool(VERB.match(t))+bool(_far.search(t) or re.search(r'complete\s*!',t,re.I))+(.5 if re.fullmatch(r"[\w\s.,'\"!?/:()%-]*",t) else 0)+min(len(t),90)/300
def read(panes,offsets):
    """All quests in the list: [{'title', 'giver', 'event', 'tasks': [{'text', 'need', 'done', 'share', ...}]}]. The boxes and the length of their bars are measured, only the words are recognised."""
    plan=layout(panes,offsets);h=panes[0].shape[0];bits=[];sheet=[];sheets=[];n=0
    def add(key,im):
        nonlocal n
        im=cv.copyMakeBorder(cv.resize(im,None,fx=2,fy=2,interpolation=cv.INTER_CUBIC),14,14,20,20,cv.BORDER_CONSTANT,value=255)
        if n+im.shape[0]>2200:sheets.append(np.vstack(sheet));sheet.clear();n=0
        bits.append((key,len(sheets),n,n+im.shape[0]));sheet.append(im);n+=im.shape[0]
    for i,(top,kind,tasks) in enumerate(plan):
        for q,at in zip(panes,offsets):
            y=top-at
            if 12<=y<=h-TITLE-12:a=q[y:y+TITLE,2:286].copy();a[:,:42]=a[:,-8:-6].mean((0,1));a[:,274:]=a[:,-12:-10].mean((0,1));add((i,-1),255-a.min(2) if kind=='H' else a.max(2))
            for k,t in enumerate(tasks):
                y=t-at
                if 12<=y<=h-BOX-12:add((i,k),q[y+1:y+BOX-1,11:295].max(2))
    if sheet:sheets.append(np.vstack(sheet))
    words={}
    for page,_,t,_r,b,text in recognise(sheets) if sheets else ():
        for j,(key,p,y1,y2) in enumerate(bits):
            if p==page and y1<=(t+b)/2<y2:words.setdefault(j,[]).append((t,text));break
    said={}
    for j,(key,*_) in enumerate(bits):said.setdefault(key,[]).append(_digits(' '.join(q[1] for q in sorted(words.get(j,[])))))
    out=[]
    for i,(top,kind,tasks) in enumerate(plan):
        names=said.get((i,-1),['']);t=max(names,key=len);best=max(((difflib.SequenceMatcher(None,a.lower(),k.lower()).ratio(),k) for a in names for k in known()),default=(0,''))
        q=dict(title=best[1] if best[0]>.7 else t.strip() or 'Quest',giver=face(panes,offsets,top),event=kind=='H',tasks=[])
        for k,y in enumerate(tasks):
            bars=[]
            for a,at in zip(panes,offsets):
                y0=y-at
                if 12<=y0<=h-BOX-12:row=[_kind(c) for c in np.median(a[y0+2:y0+5,11:295],0)];bars.append(sum(c=='g' for c in row)/max(1,sum(c in 'rg' for c in row)))
            q['tasks'].append(_task(max(said.get((i,k),['']),key=_worth),float(np.median(bars)) if bars else 0.))
        out.append(q)
    return [q for q in out if q['tasks']]
def _task(t,share):
    """One box: its words, and how much of its bar is green."""
    if re.search(r'\btalk to\b',t,re.I):return dict(text=t,need=1,done=1,share=1.)
    if '/' not in t:t=re.sub(r'(?<=[\d.,])V(?=[\d.,]+\s*$)','1/',t)          # "1/" is sometimes read as V
    far=_far.search(t);full=share>.985 and not far and not re.search(r'\d[\d.,]*\s*$',t)          # a finished task says Complete!: a number at its end means that something is missing, however green the bar looks
    text=re.sub(r'\s*complete\s*!?\s*$','',t[:far.start()] if far else t,flags=re.I).strip();n=re.search(r'\d[\d.,]*',text)
    need=_num(n[0]) if n and re.match(r'\w+ \d',text) else _num(far[2]) if far else 1;need=max(1,need);done=_num(far[1]) if far else -1
    if not 0<=done<=need or abs(done/need-share)>.03:done=round(share*need)          # what the bar shows beats a misread digit
    q=dict(text=text,need=need,done=need if full else min(done,need-1),share=share);q.update(_what(text));return q
def _what(text):
    """Where or how a task is done, as far as the macro knows."""
    if m:=re.match(r'collect \S+ (pollen|goo) from the (.+?) (fiel\S*|patc\S*|fores\S*)',text,re.I):
        f=difflib.get_close_matches(m[2].lower(),FIELDS,1,.7)
        if f:return {'field':FIELDS[f[0]],**({'goo':True} if m[1].lower()=='goo' else {})}
    elif m:=re.match(r'collect \S+ (red |blue |white |)pollen\.?$',text,re.I):return {'colour':m[1].strip().lower() or 'any'}
    elif m:=re.match(r'defeat \S+ (.+?)\.?$',text,re.I):return {'kill':m[1].lower()}
    elif re.match(r'use the red field b',text,re.I):return {'use':'redboost'}
    return {}
def lines(panes,offsets):
    """Text lines of the whole list, from top to bottom, as (middle, text)."""
    out=[];height=panes[0].shape[0]
    big=[cv.resize(cv.cvtColor(q,cv.COLOR_RGB2GRAY),None,fx=2,fy=2,interpolation=cv.INTER_CUBIC) for q in panes]
    for i,_,t,_r,b,text in recognise(big):
        if t<24 or b>2*height-24:continue          # cut off here, whole on the next page
        y=offsets[i]+(t+b)/4
        if not any(abs(y-o[0])<7 for o in out):out.append((y,text))
    return sorted(out)
def giver(quest):
    """polar, brown or black for one of their usual quests, else None. Event quests of the same bears are not handed in like that."""
    return None if quest.get('event') else quest['giver'] if quest.get('giver') in GIVERS.values() else next((k for n,k in GIVERS.items() if quest['title'].startswith(n+':')),None)
def left(quest):return [q for q in quest['tasks'] if q['done']<q['need']]
NAMES={v:k.title()+{'pineapple':' Patch','pumpkin':' Patch','pepper':' Patch'}.get(k,' Field') for k,v in FIELDS.items()}
READY={f.stem[6:] for f in Path(__file__).resolve().parent.glob('field_*.npz')}          # fields with a map: the macro can work there
WALK=('brown',)          # quest givers reached on foot; the others by cannon and glider
KILLS={'ladybug':('strawberry','mushroom','clover'),'rhino beetle':('pineapple','clover','bamboo','blueflower'),'spider':('spider',),'mantis':('pinetree','pineapple'),'scorpion':('rose',)}
AGAIN=330          # seconds until a defeated monster is back
def places(task):
    """Fields where a task can be done, best first. 'pinetree' is the normal work of the macro."""
    if 'goo' in task:q=()          # needs gumdrops
    elif 'field' in task:q=(task['field'],)
    elif 'colour' in task:q={'blue':('pinetree',),'any':('pinetree',),'red':('strawberry','rose'),'white':('spider','pineapple')}[task['colour']]
    elif 'kill' in task:q=next((v for k,v in KILLS.items() if task['kill'].startswith(k)),())
    else:q=()
    return [k for k in q if k in READY or k=='pinetree']
def doable(task):return bool(places(task)) or 'use' in task
def able(quest):
    """2: the macro can do all that is left, 1: some of it, 0: nothing. Pollen of one colour comes in anywhere, so it is no reason to start an unfinishable quest."""
    v=left(quest);return 2 if v and all(doable(t) for t in v) else 1 if any(doable(t) and 'colour' not in t for t in v) else 0
def plan(log,givers,later,now,off=()):
    """What to do next: ('visit', giver, why), ('field', field, seconds or None, why, task, title of the quest) or None when only normal gathering is left.
    Quests the macro can finish on its own come first, then the parts it can do of the others. later: things that have to wait, as {name: time}. off: titles the user switched off."""
    free=lambda k:later.get(k,0)<=now;log=[dict(q,title=q['title']) for q in log];own={giver(q):q for q in log if giver(q)};want=[q for q in log if q['title'] not in off]
    for g in givers:
        if g in own and own[g] in want and not left(own[g]) and free('visit '+g):return 'visit',g,f"{own[g]['title']} is complete"
    for q in sorted((q for q in want if able(q)),key=lambda q:(-able(q),giver(q) not in givers,sum(t['need']-t['done'] for t in left(q) if places(t)))):
        for t in sorted(left(q),key=lambda t:('kill' in t,'colour' in t,t['need']-t['done'])):
            if 'colour' in t and able(q)<2:continue
            for f in places(t):
                if f=='pinetree' or not free(f) or 'kill' in t and not free(f"{t['kill']} {f}"):continue
                return 'field',f,45 if 'kill' in t else None,f"{q['title']}: {t['text']}",t,q['title']
    for g in givers:
        if g not in own and free('visit '+g):return 'visit',g,f'{next(n for n,k in GIVERS.items() if k==g)}, for a new quest'
