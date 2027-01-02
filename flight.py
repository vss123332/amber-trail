"""The flight recorder: the last minute of every run in small pictures and readings. When something goes wrong it is kept on disk with an explanation.
The pictures show the game window with the names of other players, so they stay on this computer."""
import collections,json,re,shutil,time
import cv2 as cv
EVERY,ROWS,KEEP,SAME=2.,30,30,20          # seconds between pictures, pictures per problem, problems kept, seconds in which the same problem counts once
WHY=[('field out of sight|not in sight|place is not recognised','The view did not fit the map well enough.','Fog, a big prop or an open menu can hide the ground. Look at the last pictures.'),
 ('own hive not found','It walked along the hives, but none showed your hive prompt.','The pictures show whether it was at the hives at all.'),
 ('landed in','The flight ended in another field.','A stutter of the game during the flight does this.'),
 ('cannon|ramp','The way to a cannon was missed.','Look for what was in the way, or a speed buff.'),
 ('marker|corner|corridor|off the route','A landmark of the route was not where it should be.','The last pictures show where it really was.'),
 ('disconnected','Roblox closed the connection.','Nothing to fix in the macro.'),
 ('longer than','One step took far too long.','The character may have been stuck.'),
 ('died|defeated','A creature defeated the character.','The field is left alone for 15 minutes.'),
 ('hive prompt not found','The hive was not reached after a reset.','A slow server can do this.'),
 ('honey','Making honey did not finish.','Another menu or player may have been in the way.'),
 ('pause','The character or the camera was moved during a pause.','It looks for its place again.')]
def explain(problem):
    """(what that means, a hint) in plain words."""
    return next(((a,b) for k,a,b in WHY if re.search(k,problem,re.I)),('No explanation for this one yet.','The pictures and the steps before it help to find out.'))
class Recorder:
    """Fed by the macro's thread with every picture it takes. home None: remembers, but writes nothing."""
    def __init__(s,home=None,clock=time.monotonic):s.home,s.clock=home,clock;s.rows=collections.deque(maxlen=ROWS);s.next=0.;s.open=None;s.last=(None,-SAME)
    def see(s,job,im):
        now=s.clock()
        if s.open and job.state.key in('gather','convert'):s.close(now)
        if now<s.next:return
        s.next=now+EVERY;h,w=im.shape[:2];ok,jpg=cv.imencode('.jpg',cv.cvtColor(cv.resize(im,(640,round(640*h/w)),interpolation=cv.INTER_AREA),cv.COLOR_RGB2BGR),[1,80])
        s.rows.append((now,dict(state=job.state.key,why=job.state.why,going=going(job),**place(job),bag=round(job.level,3)),jpg.tobytes()))
    def keep(s,job,problem,then=''):
        """Write down a problem. Returns its folder, or None."""
        now=s.clock()
        if s.home is None or problem==s.last[0] and now-s.last[1]<SAME:return None
        s.last=(problem,now);means,hint=explain(problem);d=s.home/time.strftime('%Y-%m-%d %H.%M.%S')
        try:
            d.mkdir(parents=True,exist_ok=True)
            for t,_,jpg in s.rows:(d/f'{now-t:04.0f} s before.jpg').write_bytes(jpg)
            s.write(d,dict(time=int(time.time()),problem=problem,means=means,hint=hint,then=then,going=going(job),state=job.state.key,why=job.state.why,**place(job),recovered=None,steps=[dict(before=round(now-t,1),**r) for t,r,_ in s.rows]));s.open=(d,now)
            for old in folders(s.home)[KEEP:]:shutil.rmtree(old,ignore_errors=True)
            return d
        except OSError:return None          # a full disk must not stop the macro
    def close(s,now):
        """Back at work: how long that took."""
        (d,since),s.open=s.open,None
        try:q=json.loads((d/'report.json').read_text(encoding='utf8'));q['recovered']=round(now-since);s.write(d,q)
        except (OSError,ValueError):pass
    def write(s,d,q):t=d/'report.tmp';t.write_text(json.dumps(q,indent=1),encoding='utf8');t.replace(d/'report.json')
def going(job):return 'Red Field Booster' if job.trip and job.trip.result is None else 'Own hive' if job.state.key in('full','home','respawn','convert') else job.name
def place(job):
    """Where the macro thinks it is, and how sure it is."""
    k=job.known;return dict(seen=k.field if k else None,sure=round(float(k.sure),2) if k else None,spot=[round(float(job.pos.right),1),round(float(job.pos.bottom),1)] if job.stage=='field' else None)
def folders(home):
    """The problems on disk, the newest first. Only folders this recorder made."""
    try:return sorted((q for q in home.iterdir() if re.fullmatch(r'\d{4}-\d\d-\d\d \d\d\.\d\d\.\d\d',q.name) and (q/'report.json').is_file()),reverse=True)
    except OSError:return []
def load(home):
    out=[]
    for d in folders(home):
        try:
            q=json.loads((d/'report.json').read_text(encoding='utf8'))
            if isinstance(q,dict) and isinstance(q.get('problem'),str):out.append((d,q))
        except (OSError,ValueError):pass
    return out
