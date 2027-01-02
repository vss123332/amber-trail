"""Finished and running sessions on disk. Only measured numbers: honey is None when the counter on the screen could not be read."""
import json,time
import numpy as np
POINTS,KEEP=120,200
def thin(rows):
    """The samples of a run ([time, honey, bag, activity, tokens, trips]) as at most POINTS equal steps of time."""
    if len(rows)<2:return []
    t=np.array([r[0] for r in rows]);n=min(POINTS,len(rows));at=np.linspace(t[0],t[-1],n);honey=np.interp(at,t,[r[1] for r in rows]);bag=np.interp(at,t,[r[2] for r in rows])
    return [[round(float(a-t[0]),1),int(h),round(float(b),3)] for a,h,b in zip(at,honey,bag)]
def entry(stats,job,began,seconds,field,end=''):
    return dict(began=int(began),seconds=int(seconds),field=field,honey=stats.earned if stats and stats.honey is not None else None,trips=job.cycles,tokens=job.tokens,bags=job.bags,lost=job.lost,end=end[:120],kinds=job.memory.report() if getattr(job,'memory',None) is not None and job.memory.found else None,points=thin(stats.rows) if stats else [])
def _sound(q):
    num=lambda v:isinstance(v,(int,float)) and not isinstance(v,bool)
    return isinstance(q,dict) and all(isinstance(q.get(k),int) for k in ('began','seconds')) and (q.get('honey') is None or num(q['honey'])) and all(num(q.get(k,0)) for k in ('trips','tokens','bags','lost')) and isinstance(q.get('points'),list) and all(isinstance(p,list) and len(p)==3 and all(map(num,p)) for p in q['points'])
class History:
    def __init__(s,file):
        s.file=file;s.rows=[]
        try:
            d=json.loads(file.read_text(encoding='utf8'))
            if not isinstance(d,list):raise ValueError
            s.rows=[q for q in d if _sound(q)][-KEEP:]
        except (OSError,ValueError,TypeError):
            if file.exists():          # damaged: keep it aside instead of writing over it
                try:file.replace(file.with_suffix('.damaged.json'))
                except OSError:pass
    def put(s,q):
        """Add a session, or renew it when it is the one that runs."""
        if q['seconds']<30:return
        s.rows=[r for r in s.rows if r['began']!=q['began']][-KEEP+1:]+[q]
        try:t=s.file.with_suffix('.tmp');t.write_text(json.dumps(s.rows),encoding='utf8');t.replace(s.file)
        except OSError:pass
    def totals(s,days=None):
        q=[r for r in s.rows if days is None or r['began']>time.time()-86400*days];known=[r for r in q if r.get('honey') is not None];spent=sum(r['seconds'] for r in known)
        return dict(sessions=len(q),seconds=sum(r['seconds'] for r in q),honey=sum(r['honey'] for r in known) if known else None,rate=sum(r['honey'] for r in known)*3600/spent if spent else None,trips=sum(r.get('trips',0) for r in q),bags=sum(r.get('bags',0) for r in q))
