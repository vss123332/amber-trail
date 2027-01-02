"""Names, numbers, states and proof of tokens, with made-up looks. Needs no recordings."""
import numpy as np,math,random
import tokens as T
N=('Haste','Focus','Token Link','Honey','Blue Boost');hot=lambda n,k=.95:np.eye(len(N))[N.index(n)]*k if n else np.zeros(len(N))
def world(things,walk,given=(),secs=6.,every=.2,see=lambda t,name:True,open_=lambda r,q:True,noise=0.,g=random.Random(1)):
    """things: [(name, r, q, from, until)]; walk(t) gives the player's place. Returns the memory and everything that ended."""
    m=T.Memory(N);out=[];t=100.;give=sorted(given,key=lambda q:q[1]);ids={}
    while t<100+secs:
        x=t-100;here=walk(x);found=[(.9,here[0]-r+g.gauss(0,noise),q-here[1]+g.gauss(0,noise),0,0,hot(n)) for n,r,q,a,b in things if a<=x<b and see(x,n)]
        m.given([(n,100+w) for n,w in give if w<=x]);give=[q for q in give if q[1]>x];out+=m.look(found,here,t,open_)
        for k in m.items:ids.setdefault(k['id'],(k['r'],k['q']))
        t+=every
    m.ids=ids;return m,out
still=lambda x:(0.,0.);right=lambda x:(min(12.,3*x),0.)
# walked over, gone, and the buff was renewed: proved
m,e=world([('Haste',5.,0.,0,1.7)],right,[('Haste',1.8)]);assert [(t['kind'],t['state']) for t in e]==[('Haste','confirmed')] and m.sure['Haste']==1 and m.picked==1 and not m.unseen,e
# the same without a renewed buff: only possible. Honey leaves no sign at all
m,e=world([('Haste',5.,0.,0,1.7)],right);assert [t['state'] for t in e]==['possible'] and m.maybe['Haste']==1 and not m.sure
m,e=world([('Honey',5.,0.,0,1.7)],right,[('Focus',1.8)]);assert [(t['kind'],t['state']) for t in e]==[('Honey','possible')] and m.unseen==1,'somebody else\'s proof does not count'
# it vanished far away: not collected, however often buffs are renewed
m,e=world([('Haste',5.,8.,0,1.7)],right,[('Haste',1.8)]);assert [t['state'] for t in e]==['expired'] and not m.picked and m.missed['Haste']==1 and m.unseen==1
# one renewal proves one token
m,e=world([('Haste',5.,0.,0,1.7),('Haste',5.8,.3,0,1.9)],right,[('Haste',1.8)]);assert sorted(t['state'] for t in e)==['confirmed','possible']
# an unknown token is named by the only buff it can have given, but not when there are two explanations
m,e=world([(None,5.,0.,0,1.7)],right,[('Focus',1.8)]);assert [(t['kind'],t['state']) for t in e]==[('Focus','confirmed')]
m,e=world([(None,5.,0.,0,1.7)],right,[('Focus',1.8),('Haste',1.8)]);assert [(t['kind'],t['state']) for t in e]==[('Unknown','possible')]
# a Token Link renews several at once; one buff is not enough for it
m,e=world([('Token Link',5.,0.,0,1.7)],right,[(n,1.8) for n in('Focus','Haste','Blue Boost','Melody')]);assert [(t['kind'],t['state']) for t in e]==[('Token Link','confirmed')] and not m.unseen
m,e=world([('Token Link',5.,0.,0,1.7)],right,[('Focus',1.8)]);assert e[0]['state']=='possible'
# still lying there after it was walked over: never counted
m,e=world([('Haste',5.,0.,0,99)],right);assert not e and not m.picked and m.items[0]['tries']==1 and m.items[0]['state'] in('unreachable','tracking')
# a fast step over a token between two looks still touches it
m,e=world([('Haste',5.,0.,0,1.)],lambda x:(0. if x<.95 else 10.,0.),[('Haste',1.)]);assert [t['state'] for t in e]==['confirmed']
# covered for a second: same number, not counted twice. Shaky places: same number
m,e=world([('Haste',5.,5.,0,99)],still,see=lambda x,n:not 2<x<3.1);assert len(m.ids)==1 and not e
m,e=world([('Haste',5.,5.,0,99)],still,see=lambda x,n:not 2<x<3.1,secs=2.9);assert m.items[0]['state']=='hidden'
m,e=world([('Haste',5.,5.,0,99),('Focus',6.1,5.,0,99)],right,noise=.18,secs=12);assert len(m.ids)==2 and {t['kind'] for t in m.items}=={'Haste','Focus'},m.ids
# out of the picture for a while: remembered, but not walked to on an old guess, and then lost rather than collected
m,e=world([('Haste',5.,5.,0,2)],still,open_=lambda r,q:False if m_[0]>0 else True) if (m_:=[1]) else 0;assert e[0]['state']=='lost' and not m.picked
# a flash that is seen once is nothing
m,e=world([('Haste',5.,5.,1,1.1)],still);assert not e and not m.found
# names: unknown until enough was seen, and two names that are equally likely stay unknown
m=T.Memory(N);t=dict(kinds=hot('Haste',.3));assert m.name(t)[0]=='Unknown';t=dict(kinds=hot('Haste')+hot('Focus'));assert m.name(t)[0]=='Unknown';t=dict(kinds=3*hot('Haste')+hot('Focus'));assert m.name(t)[0]=='Haste' and abs(m.name(t)[1]-.75)<.01
# a token that does not get closer is given up
m=T.Memory(N);m.look([(.9,5,0,0,0,hot('Haste'))],(0,0),0.);m.look([(.9,5,0,0,0,hot('Haste'))],(0,0),.2);q=m.ready(.2)[0];assert q['state']=='tracking';n=.2
while m.chase(q,n,(0,0),7.):n+=.2;assert n<4
assert q['state']=='unreachable' and not m.ready(n)
# what to go for: the user's list, or the value of the moment
mk=lambda i,n,r:dict(id=i,kind=n,r=r,q=0.,score=.9,n=5);a,b=mk(1,'Honey',3.),mk(2,'Focus',5.)
assert T.choose([a,b],(0,0),7,('Honey','Focus'))is a and T.choose([a,b],(0,0),7,('Focus','Honey'))is b
assert T.choose([mk(1,'Focus',4.),mk(2,'Haste',4.)],(0,0),7,buffs={'Focus':1.,'Haste':.1})['kind']=='Haste' and T.choose([mk(1,'Focus',4.),mk(2,'Haste',4.)],(0,0),7,buffs={'Focus':.1,'Haste':1.})['kind']=='Focus'
assert T.choose([mk(1,'Honey',14.)],(0,0),7) is None and T.choose([mk(1,'Token Link',14.)],(0,0),7)
r=world([('Haste',5.,0.,0,1.7)],right,[('Haste',1.8)])[0].report();assert r['found']==r['sure']==1 and r['names']=={'Haste':[1,1,0,0]}
# in the small docked window the game's own display lies over part of the searched area
import pinerun as p
assert p.on_hud(686,705,1376,774) and p.on_hud(300,78,1376,774) and p.on_hud(690,40,1376,774) and p.on_hud(965,695,1376,774) and not p.on_hud(690,387,1376,774) and not p.on_hud(1280,1100,2560,1440)
assert p.in_view(0,2) and not p.in_view(0,-9.5,1.,(1376,774)) and not p.in_view(20,2)
# lost at the rim of a field: away from the sides that are close
assert p.inward((None,-.3,1.8,None))=='DS' and p.inward((2.,None,None,1.))=='AW' and p.inward((9.,8.,2.,None))=='S' and p.inward((3.,2.,None,None))=='' and p.inward(None)==''
# the display covers more of a small window, and the ground maps know it
p.window(2560,1440);a=p._seen.sum();assert not p._hud[340,320] and p._hud[300,200];p.window(1376,774);b=p._seen.sum();assert b<a and not p._hud[330,250] and not p._hud[60,100] and p._hud[180,320]
import fields;fields.features(np.zeros((360,640,3),'uint8'));o=fields._ok[2].sum();p.window(2560,1440);fields.features(np.zeros((360,640,3),'uint8'));assert fields._ok[2].sum()>o
print('tokens: all good')
