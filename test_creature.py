"""Checks for creature.py: plates in filmed pictures, names, health, following through gaps, and the way out. Run: py test_creature.py"""
import math,time,cv2 as cv,numpy as np
import creature as k,pinerun as p
L=lambda f:k.view(cv.cvtColor(cv.imread('testdata/'+f+'.jpg'),cv.COLOR_BGR2RGB))
# every kind of creature on film, by day, at night, half covered, two at once; flowers with a bar of their own are none
for f,n,names in [('foe_mt4_0104_9',1,['Mondo Chick']),('foe_mt602_160337',1,['Mondo Chick']),('foe_boost604_034024',1,['Spider']),('foe_quest4_0414_2',1,['Werewolf']),('foe_quest3_0162_7',1,['Vicious Bee']),('foe_q-brown_0092_1',2,['Rhino Beetle']*2),('foe_app590b_180013',1,['Scorpion']),('foe_cac1_0060_1',0,[])]:
    im=L(f);q=k.plates(im);assert len(q)==n,(f,q);got=[]
    for v in q:s=k.named(k.lettering(im,v));got.append('Mondo Chick' if k.timed(im,v) else max(s,key=s.get))
    assert got==names,(f,got)
for f in ('day_mid','night_south','lost_bare','landed','crowded0','day_edge'):assert not k.plates(L(f)),f
q=k.plates(L('foe_mt602_160337'))[0];assert .6<q.health<.8
# the player's own health
for f,v in (('foe_mt4_0104_9',.6),('foe_mt4_0106_3',.25),('day_mid',None),('foe_quest4_0414_2',None)):h=k.health(L(f));assert h is None if v is None else abs(h-v)<.04,(f,h)
assert k.glow(L('foe_boost604_034025'),940,205)>.04>k.glow(L('foe_mt4_0104_9'),695,168)
# from the ground to the screen and back
for e,n in ((0,0),(5,3),(-7,-2)):x,y=p.screen(e,n,1280,720);assert math.dist(k.spot(x,y,0),(e,n))<1e-6
# the filter follows through noise and a gap, the character's own way does not matter, and what is gone is forgotten
r=np.random.default_rng(1);pl=k.Plate(0,0,96,14,1.,.9);t=k.Track((5,5),0.,pl);far=[]
for i in range(1,60):
    now=i*.15;at=np.array([5+2*now,5+1.5*now]);t.step(now)
    if not 30<i<34:t.meet(at+r.normal(0,.15,2),now,pl)
    if i>8:far.append(math.dist(t.x[:2],at))
assert np.mean(far)<.25 and max(far)<.8 and math.dist(t.x[2:],(2,1.5))<1.2,(np.mean(far),max(far),t.x)
s0,a=t.sure(now),t.reach(now);t.step(now+1.);assert t.sure(now+1.)<s0 and t.reach(now+1.)>a,'unsure: less trust, a wider berth'
said=[];G=k.Guard(said.append);im=L('foe_mt4_0104_9')
for i in range(5):G.look(im,(9.,13.),i*.15,field='mountaintop')
assert len(G.tracks)==1 and G.tracks[0].name=='Mondo Chick' and G.life<.7;G.look(L('foe_mt4_0106_3'),(9.,13.),.9,field='mountaintop');assert G.hits==1 and 'health down to 25%' in ' '.join(said);G.look(L('day_mid'),(9.,13.),6.);assert not G.tracks
G=k.Guard();G.look(im,(9.,13.),0.,field='mountaintop');G.look(L('foe_mt602_160337'),(9.,3.),.3,field='mountaintop');assert len(G.tracks)==1,'one boss, however far it jumps'
# a name without a picture is read once, in the background
G=k.Guard(said.append,lambda im:['Tunnel Bear (Lvl 9)']);v=k._names;k._names={n:v[n] for n in ('Mantis','Ladybug')}
for i in range(6):G.look(L('foe_boost604_034024'),(9.,13.),i*.15)
time.sleep(.3);k._names=v;assert G.tracks[0].name=='Tunnel Bear'
assert k.closest('Coconut Crab (Lvl 12)')=='Coconut Crab' and k.closest('Rhin0 Beetie (LVI 3)')=='Rhino Beetle' and k.closest('Time: 14:33') is None
# the way: unchanged without a creature or with one far off, away from one ahead, never into a second one, out of a corner
Z=(1.,17.,1.,26.);N=p.Pine
def guard(*foes):
    G=k.Guard()
    for x,y,n in foes:t=k.Track((x,y),0.,pl);t.name=n;t.n=5;t.P[:]=np.eye(4)*.1;G.tracks.append(t)
    return G
walk=lambda K,t=.5,a=(9,13):np.array(a)+k._d[k._k.index(K)]*6.6*t
assert guard().steer('W',(9,13),6.6,Z,0.)=='W';G=guard((3,24,'Ladybug'));G.tracks[0].hunts=0.;assert G.steer('S',(9,6),6.6,Z,0.)=='S' and G.state=='watching'
for K,at in (('W',(9,18)),('S',(9,8)),('A',(14,13)),('D',(4,13)),('WA',(12,16))):
    G=guard((*at,'Mondo Chick'));q=G.steer(K,(9,13),6.6,Z,0.);assert G.state=='dodging' and math.dist(walk(q),at)>math.dist((9,13),at)-.5,(K,q)
G=guard((9,17,'Scorpion'),(9,9,'Scorpion'));q=G.steer('W',(9,13),6.6,Z,0.);assert q in('A','D'),q
G=guard((12,6,'Mondo Chick'));q=G.steer('',(16.5,1.5),6.6,Z,0.);assert q in('W','D','WD'),('not over the edge',q)
# whole chases on paper: far fewer hits than before
import simcreature as sim
def total(g,**q):return sum(sim.run(g,seed,seconds=25,**q)['hits'] for seed in range(3))
for n in ('Mondo Chick hunting','two Scorpions','with gaps in sight'):a,b=total(False,**sim.CASES[n]),total(True,**sim.CASES[n]);assert b<=.35*a,(n,a,b)
# in the gathering loop: a token beside the boss is left alone, the keys lead away, switched off everything is as before
class Meadow(p.Pine):
    def __init__(s,**q):super().__init__(0,lambda:None,lambda t:None);s.keys=[];s.aims=[];s.pos.right,s.pos.bottom=9.,13.;s.name='Mountain Top Field';s.dims=(18.,27.);s.mid=(9.,13.);vars(s).update(q)
    def shot(s):s.raw=im;s.pos.seen=time.monotonic();return im
    def track(s,big=None):return True
    def gauge(s,im=None):return .5
    grip=lambda s,first=False:None;use=lambda s,w:None;push=lambda s,k:k;release=lambda s:None;steer=lambda s,k:s.keys.append(k)
    def debug(s,big,view,found,memo,goal,level):s.aims.append(goal and goal['kind']);s.last_sight=dict(s.sight)
im=L('foe_mt4_0104_9');old=p.find_tokens;hot=np.eye(len(p.NAMES))[p.NAMES.index('Token Link')];p.find_tokens=lambda big,raw=None:([(.9,1.4,3.4,0,0,hot)],None)
j=Meadow();j.gather(.8);assert set(j.aims)=={None} and j.guard.state=='dodging' and all('W' not in q for q in j.keys[1:]) and j.last_sight['creatures'][0]['name']=='Mondo Chick',(j.aims,j.keys)
j=Meadow(dodge=False);j.gather(.8);assert j.aims[-1]=='Token Link' and 'W' in j.keys[-1];p.find_tokens=old
import vision;from PIL import Image;assert vision.threats(Image.new('RGB',(576,324)),dict(j.last_sight,spot=(9.,13.),creatures=Meadow.__init__ and G.shown(0.)['creatures'],escape=[(8.,12.)],guard='dodging')).size==(576,324)
print('creature checks passed')
