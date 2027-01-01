"""Chases on paper: a field, a character that follows its pattern, and creatures that hunt it, seen through noise, gaps and delay. Compares walking on as before with creature.Guard.
py simcreature.py [seconds per case]"""
import math,sys,time,numpy as np
import creature as k,pinerun as p,patterns
W,H=18.,27.          # about the size of Mountain Top Field
def run(guard,seed,kinds,seconds=60,drop=.1,blind=0.,burst=0.,pace=6.6,rest=2.):
    """kinds: (name, speed, hurts within, hunts?) per creature. rest: seconds a creature backs off after a hit, as filmed."""
    r=np.random.default_rng(seed);me=np.array([9.,13.]);G=k.Guard();path=patterns.route(patterns.BUILTIN['Middle loop']);path=[(a*W/18,b*H/27) for a,b in path];way=0;keys='';life=100.;last=np.full((20,30),-30.);out=dict(farm=0.,hits=0,deaths=0,dodge=0.,useless=0.,ms=[],reached=0,time=seconds)
    foes=[dict(n=n,v=v,R=R,hunt=h,at=np.array([r.uniform(2,W-2),r.choice([2.,H-2])]),cool=0.,off=0.,track=None,hid=0.,to=None) for n,v,R,h in kinds];t=0.;look=0.;pending=[]
    while t<seconds:
        t+=.02
        if t>=look:
            look=t+r.uniform(.1,.2);G.tracks=[q for q in G.tracks if t-q.seen<(G.LOST if q.n>2 else .7)]
            for q in G.tracks:q.step(t,me)
            for f in foes:
                if t>f['hid'] and r.random()<blind*.15:f['hid']=t+r.uniform(.4,1.)          # covered by numbers or bees
                if t<f['hid'] or r.random()<drop or math.dist(f['at'],me)>10:continue
                z=f['at']+r.normal(0,.15,2);pl=k.Plate(0,0,96,14,1.,.9)
                if f['track'] in G.tracks:f['track'].meet(z,t,pl,me)
                else:f['track']=k.Track(z,t,pl);f['track'].name=f['n'];G.tracks.append(f['track'])
            if math.dist(path[way],me)<.9 or guard and G.unsafe(path[way],t):way=(way+1)%len(path);out['reached']+=1
            G.life=life/100;want=p.heading(me[0]-path[way][0],path[way][1]-me[1]);a=time.perf_counter()
            new=G.steer(want,tuple(me),pace,(1.,W-1,1.,H-1),t,path[way]) if guard else want;out['ms'].append((time.perf_counter()-a)*1e3);pending.append((t+.09,new))
        while pending and pending[0][0]<=t:keys=pending.pop(0)[1]
        q=k.KEYS.get(keys,k.KEYS.get(keys[::-1],(0,0)));me=np.clip(me+np.array(q)/max(1.,math.hypot(*q))*pace*.02,0,(W,H));life=min(100,life+.02*1.5);c=int(me[0]),int(me[1]);out['farm']+=min(1.,(t-last[c])/30);last[c]=t          # flowers grow back in about half a minute
        near=min(math.dist(f['at'],me)-f['R'] for f in foes)
        if guard and G.state=='dodging':out['dodge']+=.02;out['useless']+=.02*all(math.dist(f['at'],me)-f['R']>.6*(f['v']+pace) for f in foes)          # nothing could have reached it within 0.6 seconds
        for f in foes:
            d=me-f['at'];n=max(1e-6,math.hypot(*d));v=f['v']*(1.5 if burst and (t%7)<burst else 1.)
            if t<f['off']:f['at']=f['at']-d/n*v*.02
            elif f['hunt']:f['at']=f['at']+d/n*min(n,v*.02)
            else:
                if f['to'] is None or math.dist(f['to'],f['at'])<.5:f['to']=np.array([r.uniform(1,W-1),r.uniform(1,H-1)])
                g=f['to']-f['at'];f['at']=f['at']+g/max(1e-6,math.hypot(*g))*v*.02
            f['at']=np.clip(f['at'],0,(W,H))
            if math.dist(f['at'],me)<f['R'] and t>f['cool']:f['cool']=t+1.;f['off']=t+rest;out['hits']+=1;life-=38 if f['R']>3 else 15
        if life<=0:out['deaths']+=1;life=100.;me=np.array([9.,13.]);[f.update(at=np.array([2.,2.])) for f in foes]
    return out
M=('Mondo Chick',5.,3.3,True);B=('Scorpion',4.5,2.,True)
CASES={'Mondo Chick hunting':dict(kinds=[M]),'never backs off':dict(kinds=[M],rest=0.),'with gaps in sight':dict(kinds=[M],drop=.3,blind=1.),'sudden sprints':dict(kinds=[M],burst=1.),'two Scorpions':dict(kinds=[B,B]),'Mondo Chick and a Mantis':dict(kinds=[M,('Mantis',4.5,1.9,True)]),'walks about, does not hunt':dict(kinds=[('Mondo Chick',4.,3.3,False)]),'slow character':dict(kinds=[M],pace=5.4)}
def call(g,seed,sec,q):return run(g,seed,seconds=sec,**q)
if __name__=='__main__':
    from multiprocessing import Pool
    pool=Pool(6)
    sec=int(sys.argv[1]) if len(sys.argv)>1 else 60;print(f"{'':28}{'before':>16}{'with the guard':>18}   (hits a minute, deaths a minute)   dodging  needless  ground worked  plan ms")
    for n,q in CASES.items():
        A,B_=[pool.starmap(call,[(g,seed,sec,q) for seed in range(6)]) for g in (False,True)];mean=lambda R,key:sum(r[key] for r in R)/(6*sec)*60;print(f"{n:28}{mean(A,'hits'):8.1f}{mean(A,'deaths'):8.2f}{mean(B_,'hits'):10.1f}{mean(B_,'deaths'):8.2f}{'':38}{mean(B_,'dodge')/60:7.0%}{mean(B_,'useless')/60:10.0%}{mean(B_,'farm')/max(.1,mean(A,'farm')):14.0%}{np.percentile(sum((r['ms'] for r in B_),[]),95):12.1f}")
