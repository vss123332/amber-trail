"""What every token in sight is called, where it lies, and whether it was really picked up. Knows nothing about pictures: it is given what was seen."""
import collections,math
import numpy as np
STATES={'detected':'Detected','tracking':'Tracking','approaching':'Approaching','attempted':'Collection attempted','confirmed':'Collected','possible':'Possibly collected','hidden':'Out of sight','lost':'Lost','expired':'Gone','unreachable':'Out of reach'}
UNKNOWN='Unknown'
# which buff icons are renewed by which token; tokens that are not here leave no sign that can be read
PROOF={'Haste':('Haste',),'Focus':('Focus',),'Melody':('Melody',),'Blue Boost':('Blue Boost',),'Red Boost':('Red Boost',),'White Boost':('Blue Boost','Red Boost'),'Baby Love':('Baby Love',),'Blue Bomb Sync':('Blue Bomb Sync',),'Red Bomb Sync':('Red Bomb Sync',),'Blue Bomb':('Bomb Combo',),'Red Bomb':('Bomb Combo',),'Buzz Bomb':('Bomb Combo',),'Pollen Mark':('Pollen Mark',),'Honey Mark':('Honey Mark',)}
BUFFS={b for q in PROOF.values() for b in q}-{'Bomb Combo'}
TOUCH=.95          # tiles between player and token at which the game picks it up
def passed(a,b,q):
    """The smallest distance from q to the way from a to b."""
    x,y=b[0]-a[0],b[1]-a[1];n=x*x+y*y;k=0. if n<1e-9 else min(1.,max(0.,((q[0]-a[0])*x+(q[1]-a[1])*y)/n));return math.dist(q,(a[0]+k*x,a[1]+k*y))
class Memory:
    """Every token keeps its number while it can be told apart. Places are tiles from the east and south edge of the field."""
    HOLD,NEAR,FAR,START=1.3,.75,1.3,.46          # seconds a token may be covered; tiles between two looks at the same one, and for one that was seen often; how clear the first look has to be
    def __init__(s,names,first=0):
        s.names=tuple(names);s.n=first;s.items=[];s.ended=collections.deque(maxlen=40);s.proofs=[];s.last=None
        s.found=collections.Counter();s.sure=collections.Counter();s.maybe=collections.Counter();s.missed=collections.Counter();s.took=[0.,0];s.unseen=0
    def clear(s):s.items=[];s.proofs=[];s.last=None
    def name(s,t):
        """(name, how sure). Unknown until the picture on it was seen well enough: most looks at a turning coin show its edge."""
        k=t['kinds'];total=float(k.sum())
        if t.get('proved'):return t['proved'],1.
        if total<.6:return UNKNOWN,0.
        i=int(k.argmax());return (s.names[i],float(k[i])/total) if k[i]/total>=.55 else (UNKNOWN,float(k[i])/total)
    def look(s,found,here,now,open_=lambda r,q:True):
        """found: [(score, east, north, x, y, kinds)] relative to the player; open_ tells whether a place can be seen now. Returns the tokens that ended with this look."""
        was=s.last or here;s.last=here;ended=[]
        for t in s.items:t['hit']=False;t['clear']=open_(t['r'],t['q']);t['looks']+=t['clear']
        spots=[(here[0]-e,here[1]+n,score,kinds,(x,y)) for score,e,n,x,y,kinds in found if math.hypot(e,n)>=.9]
        pairs=sorted((d,i,j) for i,t in enumerate(s.items) for j,q in enumerate(spots) if (d:=math.dist((t['r'],t['q']),q[:2]))<(s.FAR if t['n']>3 else s.NEAR));used=set()
        for d,i,j in pairs:          # the closest pairs first, so two tokens side by side do not swap their numbers
            t=s.items[i]
            if t['hit'] or j in used:continue
            r,q,score,kinds,at=spots[j];used.add(j);w=1/min(8,t['n']+1);t.update(r=t['r']+w*(r-t['r']),q=t['q']+w*(q-t['q']),seen=now,n=t['n']+(score>=s.START),looks=t['looks']+(score>=s.START and not t['clear']),score=max(score,t['score']*.97),hit=True,kinds=t['kinds']+score*kinds,at=at,clarity=float(kinds.max()))
        for j,(r,q,score,kinds,at) in enumerate(spots):
            if j not in used and score>=s.START:s.n+=1;s.items.append(dict(id=s.n,r=r,q=q,first=now,seen=now,n=1,looks=1,score=score,done=0,ban=0,hit=True,clear=True,kinds=score*kinds,at=at,clarity=float(kinds.max()),kind=UNKNOWN,sure=0.,state='detected',bare=0,tries=0,aimed=0.))
        keep=[]
        for t in s.items:
            d=math.dist((t['r'],t['q']),here);real=t['n']>=2 and t['n']>=.4*t['looks']
            if not t['done'] and now-t['seen']<s.HOLD and passed(was,here,(t['r'],t['q']))<TOUCH:t.update(done=now,real=real,state='attempted',bare=0)
            if t['done']:
                t['bare']=0 if t['hit'] else t['bare']+(t['clear'] and d>1.1)
                if t['hit'] and d>1.1 and now-t['done']>.8:          # still there: it was no token, or it was missed
                    t['tries']+=1;t.update(done=0,ban=now+6,n=0,looks=0,state='unreachable');keep.append(t);continue
                proof=s.proof(t)
                if proof:t.update(state='confirmed',proved=proof if t['kind']==UNKNOWN else None,real=True);end=True
                else:end=t['bare']>=2 and now-t['done']>.5 or now-t['done']>1.7;t['state']='possible' if end else 'attempted'
                if not end:keep.append(t)
                elif t['real']:ended.append(t)
            elif t['hit'] or now-t['seen']<(s.HOLD if real else .45) or real and not t['clear'] and now-t['seen']<4:
                t['state']='unreachable' if t['ban']>now else 'hidden' if not t['hit'] and now-t['seen']>.35 else 'detected' if not real else 'tracking';keep.append(t)
            elif real:t['state']='expired' if t['clear'] else 'lost';ended.append(t)
        s.items=keep
        for t in s.items+ended:t['kind'],t['sure']=s.name(t)
        for t in ended:
            n,k=t['kind'],t['state'];s.found[n]+=1;(s.sure if k=='confirmed' else s.maybe if k=='possible' else s.missed)[n]+=1;t['end']=now;s.ended.append(t)
            if t['aimed'] and k in('confirmed','possible'):s.took[0]+=now-t['aimed'];s.took[1]+=1
        s.unseen+=sum(1 for p in s.proofs if now-p[1]>2.2 and not p[2] and p[0] in BUFFS);s.proofs=[p for p in s.proofs if now-p[1]<=2.2];return ended
    def given(s,buffs):
        """Buffs the game renewed: [(name, when)]."""
        s.proofs+=[[n,t,False] for n,t in buffs if n in BUFFS or n=='Bomb Combo']
    def proof(s,t):
        """The name of the token that is proved by a buff renewed just when t was touched, or None. Every renewal proves one token only."""
        near=[p for p in s.proofs if not p[2] and -.7<=p[1]-t['done']<=1.5];n=t['kind'];burst=len({p[0] for p in near})
        if n=='Token Link' or n==UNKNOWN and burst>=3:
            if burst<3:return None
            for p in near:p[2]=True          # it collects everything in the field at once
            return 'Token Link'
        if n==UNKNOWN:
            near=[p for p in near if p[0] in BUFFS];rivals=sum(1 for o in s.items if o['done'] and o is not t)
            if len(near)!=1 or rivals:return None          # more than one explanation is none
            near[0][2]=True;return near[0][0]
        for p in near:
            if p[0] in PROOF.get(n,()):p[2]=True;return n
    def chase(s,t,now,here,pace):
        """Called while t is being walked to. Gives up on a token that does not get closer."""
        d=math.dist((t['r'],t['q']),here)
        if not t['aimed'] or now-t.get('last',0)>1.5:t.update(aimed=now,best=d,better=now)
        t['last']=now
        if d<t['best']-.25:t.update(best=d,better=now)
        elif now-t['better']>1.6+1.5/max(1.,pace):t['tries']+=1;t.update(ban=now+8,state='unreachable',aimed=0.);return False
        if not t['done']:t['state']='approaching'
        return True
    def ready(s,now):
        """Tokens worth walking to: seen often enough, lately, and not given up on."""
        return [t for t in s.items if t['ban']<now and not t['done'] and t['tries']<3 and t['n']>=2 and t['n']>=.4*t['looks'] and now-t['seen']<2.5]
    picked=property(lambda s:sum(s.sure.values())+sum(s.maybe.values()))
    def report(s):
        """Plain numbers for the page, the session file and the Discord report. names: [found, collected, possibly collected, missed]."""
        names=sorted(set(s.found),key=lambda n:-s.sure[n]-s.maybe[n]);return dict(found=sum(s.found.values()),sure=sum(s.sure.values()),maybe=sum(s.maybe.values()),missed=sum(s.missed.values()),unseen=s.unseen,seconds=round(s.took[0]/s.took[1],2) if s.took[1] else None,names={n:[s.found[n],s.sure[n],s.maybe[n],s.missed[n]] for n in names})
# ---- what to go for
ORDER=('Token Link','Boost','Focus','Haste','Baby Love','Melody','Inspire','Item','Mark','Bomb','Scratch','Rage','Festive','Honey','Other')          # most wanted first
GIVES={'Boost':('Blue Boost','Red Boost'),'Focus':('Focus',),'Haste':('Haste',),'Baby Love':('Baby Love',),'Melody':('Melody',),'Mark':('Pollen Mark','Honey Mark')}
FESTIVE=('Festive Blessing','Festive Gift','Festive Mark','Beesmas Cheer','Snowglobe Shake','Surprise Party')
ITEMS=('Blueberry','Strawberry','Pineapple','Sunflower Seed','Treat','Royal Jelly','Star Jelly','Ticket','Gingerbread','Snowflake','Gumdrops','Glitter','Glue','Oil','Enzymes','Moon Charm','Gold Egg','Diamond Egg','Mythic Egg','Coconut','Micro-Converter')
WORTH=dict(zip(ORDER,(3.,1.9,1.8,1.7,1.9,1.5,1.9,1.6,1.3,1.1,1.1,1.1,1.,.8,.8)))
def group(name):
    """The line of the priority list that a token belongs to."""
    return name if name in ORDER else 'Boost' if name.endswith('Boost') else 'Bomb' if 'Bomb' in name else 'Mark' if 'Mark' in name else 'Festive' if name in FESTIVE else 'Item' if name in ITEMS else 'Other'
def worth(group,buffs,level):
    """How much a token is worth right now, without a list by the user: a buff that is about to run out counts more than one that was just renewed."""
    v=WORTH.get(group,.8);b=GIVES.get(group)
    if b:v*=1.35-.7*max(buffs.get(n,0.) for n in b)
    if group=='Honey' and level>.85:v*=1.6          # it empties a full bag a little
    return v
def choose(live,here,pace,rank=None,goal=None,group=lambda n:n,buffs={},level=0.):
    """The token to walk to. rank: the user's order, None for the automatic one. Value for the time it takes, with a bonus for company and for the one already chosen (its number is goal)."""
    def score(t):
        g=group(t['kind']);d=math.dist((t['r'],t['q']),here);friends=sum(1 for o in live if o is not t and math.dist((t['r'],t['q']),(o['r'],o['q']))<3.5);hold=.8 if t['id']==goal else 0.
        v=(1.6-(rank.index(g) if g in rank else len(rank))/len(rank)) if rank else worth(g,buffs,level);first=bool(rank) and g==rank[0] and t['n']>=3
        return (not first,-t['score']*(1+.35*min(4,friends)+hold)*v/(d+1.2))          # the first of the user's list always goes first
    if not rank:live=[t for t in live if WORTH.get(group(t['kind']),.8)>1. or math.dist((t['r'],t['q']),here)<max(5.,1.2*pace) or t['id']==goal]          # not across the field for little
    return min(live,key=score,default=None)
