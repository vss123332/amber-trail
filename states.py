"""What the macro is doing: exactly one state at a time, each with a reason to begin, a reason to end, a time limit and a way out when that limit is reached."""
import collections,threading,time
from contextlib import contextmanager
# key: (name, seconds it may take or None, begins when, ends when, what happens after the time limit)
STATES={
 'idle':('Ready',None,'no run is going','Start is pressed',''),
 'start':('Initializing',600,'a run begins','the hive or a place on a map is found','tries once more, then stops safely'),
 'locate':('Locating player',600,'the place is unknown','the view fits one map well enough','gives this trip up and goes home'),
 'travel':('Traveling to field',420,'the character leaves the hive','it has landed or walked in','looks where it is, then goes home'),
 'verify':('Verifying field',150,'it arrives somewhere','the field is confirmed, or another one is recognised','flies again'),
 'gather':('Collecting pollen',None,'the field is confirmed','the backpack is full, or another job is due',''),
 'full':('Backpack full',30,'the backpack reached the chosen level three looks in a row','the way home begins','goes home'),
 'home':('Returning to hive',1800,'there is pollen to bring home','the own hive is in reach','tries another way home, never a reset with pollen while one is left'),
 'convert':('Converting pollen',930,'Make Honey was pressed','the backpack is empty','starts over from the hive'),
 'stop':('Visiting a stop',600,'a Beesmas stop or a quest bear is due','it is collected or cannot be','goes home and tries it again later'),
 'recover':('Recovering location',600,'something went wrong','the next trip begins','stops safely after 12 failures in a row'),
 'respawn':('Respawning',150,'an empty backpack makes a reset the quickest way','the hive is in reach','stops safely after 12 failures in a row'),
 'paused':('Paused',None,'Pause is pressed','Resume or Stop is pressed',''),
 'reconnect':('Reconnecting',None,'Roblox shows its Disconnected box','the game is back, or it may not reconnect','tries six times over about 20 minutes, then stops'),
 'error':('Error detected',None,'recovery failed','Start is pressed',''),
}
_any=set(STATES)-{'idle','start'}
NEXT={'idle':{'start','error'},'start':_any|{'idle'},'locate':_any|{'idle','start'},'travel':{'locate','verify','gather','stop','recover','respawn','home','paused','error','idle'},'verify':{'locate','gather','travel','recover','home','respawn','paused','error','idle'},
 'gather':{'locate','full','home','travel','recover','respawn','paused','error','idle','stop'},'full':{'home','respawn','travel','recover','locate','paused','error','idle','stop'},'home':{'convert','locate','recover','respawn','travel','paused','error','idle','stop','verify'},
 'convert':{'travel','stop','recover','respawn','home','locate','paused','error','idle'},'stop':{'travel','home','respawn','recover','convert','locate','verify','gather','paused','error','idle'},'recover':_any|{'idle'},
 'respawn':{'home','convert','travel','stop','recover','locate','paused','error','idle'},'paused':_any|{'idle','start'},'error':{'idle','start'},'reconnect':{'start','idle','error','paused'}}
for _k in _any-{'error','reconnect'}|{'start'}:NEXT[_k]=NEXT[_k]|{'reconnect'}          # the connection can end at any moment
def name(k):return STATES[k][0]
class Machine:
    """Changed only by the macro's own thread; the window reads it and may ask for a pause."""
    def __init__(s,log=lambda t:None,clock=time.monotonic):s.log,s.clock=log,clock;s.key='idle';s.why='';s.since=clock();s.past=collections.deque(maxlen=200);s.odd=0;s.hold=threading.Event()
    def enter(s,key,why=''):
        """Leave the present state and begin this one. Entering the present one again changes nothing but the reason."""
        if key==s.key:s.why=why or s.why;return
        if key not in NEXT[s.key]:s.odd+=1;s.log(f'Unusual step from {name(s.key)} to {name(key)}')
        now=s.clock();s.past.append((s.key,s.since,now,s.why));s.key,s.why,s.since=key,why,now
    @contextmanager
    def during(s,key,why=''):
        """Another state for a while, then back to the one before with the time it already had used."""
        was,reason,spent=s.key,s.why,s.clock()-s.since;s.enter(key,why)
        try:yield
        finally:
            if s.key==key and was!=key and was!='idle':s.enter(was,reason);s.since=s.clock()-spent
    def seconds(s):return s.clock()-s.since
    def overdue(s):
        """What to say when the present state takes too long, once per limit, else None."""
        limit=STATES[s.key][1]
        if limit is None or s.clock()-s.since<=limit:return None
        s.since=s.clock();return f'{name(s.key)} took longer than {limit//60} min' if limit>=60 else f'{name(s.key)} took longer than {limit} s'
