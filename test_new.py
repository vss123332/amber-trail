"""Checks for the parts added in 6.0: states, pause, honeycomb, sounds, sessions, own views, several looks in a row."""
import json,math,tempfile,time
from pathlib import Path
import numpy as np
import comb,fields,history,skin,sound,states
# states: one at a time, every state can be left, limits fire once, a state for a while gives back the time already used
assert set(states.NEXT)==set(states.STATES) and all(v<=set(states.STATES) for v in states.NEXT.values());assert all(states.NEXT[k] for k in states.NEXT)
for k,(n,limit,begin,end,after) in states.STATES.items():assert n and begin and end and (after or limit is None),k
now=[0.];told=[];m=states.Machine(told.append,lambda:now[0]);m.enter('start');m.enter('travel','x');now[0]=400;assert m.overdue() is None;now[0]=421;assert 'longer than 7 min' in m.overdue() and m.overdue() is None
now[0]=500
with m.during('locate'):
    assert m.key=='locate';now[0]=700
assert m.key=='travel' and abs(m.seconds()-79)<1e-6,m.seconds()
assert not m.odd;m.enter('full');assert m.odd==1 and 'Unusual step' in told[-1]
m=states.Machine(clock=lambda:now[0]);m.enter('start');m.enter('gather')
try:
    with m.during('locate'):m.enter('recover','lost');raise ValueError
except ValueError:pass
assert m.key=='recover','a failure inside must not be painted over'
# honeycomb: the honey covers exactly the measured share, it only ever moves towards the reading
q=comb.Comb(seed=2);q.set(.5)
for _ in range(300):old=q.shown;q.step(.05);assert old<=q.shown<=.5
assert q.shown==.5
for v in (.05,.25,.5,.75,.97):
    q.shown=q.goal=v;q.drops=[];im=np.asarray(q.frame(True)).astype(int);on=(im[...,0]-im[...,2]>70)&(q.inside>.9);assert abs(on.sum()/(q.inside>.9).sum()-v)<.035,(v,on.sum()/(q.inside>.9).sum())
q.set(0.,True)
for _ in range(400):old=q.shown;q.step(.05);assert q.shown<=old and not q.drops,'nothing drips in while it drains'
assert q.shown==0
# sounds are short, quiet and start and end at zero
for k in sound.NOTES:a=sound.tones(k,1.);assert 0<np.abs(a).max()<=32767 and abs(int(a[0]))<400 and abs(int(a[-1]))<400 and len(a)<sound.RATE,k
s=sound.Sounds(Path(tempfile.mkdtemp()),0);s.play('click');assert not s.home.exists(),'silent means nothing at all'
# sessions
d=Path(tempfile.mkdtemp());h=history.History(d/'s.json');rows=[(i*3.,i*1000,.5,'Gathering',i,0) for i in range(2000)];p=history.thin(rows);assert len(p)==history.POINTS and p[0][0]==0 and p[-1][1]==1999000
e=dict(began=int(time.time()),seconds=100,field='rose',honey=50000,trips=1,tokens=5,bags=0,lost=0,end='',points=p);h.put(e);h.put(dict(e,seconds=200,honey=90000));assert len(h.rows)==1 and h.totals()['honey']==90000 and round(h.totals()['rate'])==1620000;h.put(dict(e,began=1,seconds=10));assert len(h.rows)==1,'too short'
h.put(dict(e,began=5,honey=None));t=h.totals();assert t['honey']==90000 and round(t['rate'])==1620000,'a session without a reading must not lower the rate';assert history.History(d/'s.json').rows==h.rows
(d/'s.json').write_text('{broken');assert history.History(d/'s.json').rows==[] and (d/'s.damaged.json').exists()
# several looks in a row
L=lambda k,p:fields.Look(k,p,fields.level(p),1.,2.,0,[],['a','b','c','d'],1.,.5,.2);M=fields.Memory()
M.add(L('rose',.8),0);q=M.add(L('rose',.81),1);assert q.field=='rose' and q.level=='high',q.sure
M=fields.Memory();[M.add(L('rose',.7),i*.1) for i in range(9)];assert M.add(L('rose',.7),1).level=='medium','a doubtful answer stays doubtful however often it is repeated'
M=fields.Memory();M.add(L('rose',.8),0);q=M.add(L('spider',.8),1);assert q.level not in('high','medium'),'two looks that contradict each other'
M=fields.Memory();[M.add(L('rose',.99),i*.1) for i in range(20)];assert M.add(L('rose',.99),3).sure<=.99,'never 100%';assert M.add(L(None,0.),60).sure==0,'old looks are forgotten'
# a blank or dark picture is no field
for v in (0,90,255):q=fields.identify(np.full((360,640,3),v,'uint8'));assert q.field is None and q.level=='none'
# own views
import cv2 as cv
r=fields.References(d/'views');im=cv.cvtColor(cv.imread('testdata/landed.jpg'),cv.COLOR_BGR2RGB);assert 'view 1' in r.add('stump',cv.resize(im,(1280,720)));assert 'Nothing to recognise' in r.add('stump',np.zeros((720,1280,3),'uint8'));small=cv.resize(im,(640,360),interpolation=cv.INTER_AREA);q=fields.identify(small,own=r.pool(),only=('stump',));assert q.field=='stump' and q.fit>.9 and q.right is None and q.sure<=.99;r.remove(r.of('stump')[0]);assert not r.count('stump') and not r.pool()
for k in skin.ICONS:assert np.asarray(skin.icon(k,20,'#ffffff'))[...,3].max()>200,k
# an own view of a field with a built-in map names it, but the place still comes from that map, and it costs no certainty
im=cv.cvtColor(cv.imread('testdata/day_mid.jpg'),cv.COLOR_BGR2RGB);small=cv.resize(im,(640,360),interpolation=cv.INTER_AREA);a=fields.identify(small);assert a.field=='pinetree' and a.level=='high';r.add('pinetree',im);time.sleep(.01);r.add('pinetree',np.roll(im,40,1));b=fields.identify(small,own=r.pool());assert b.field=='pinetree' and b.level=='high' and b.right is not None and math.dist((a.right,a.bottom),(b.right,b.bottom))<1 and b.sure>=a.sure-.02,(a,b)
(d/'views/rose').mkdir();(d/'views/rose/x.jpg').write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*50);(d/'views/rose/y.jpg').write_text('no picture');r.names=r.maps=None;assert len(r.pool())==2 and r.thumb(d/'views/rose/x.jpg').size==(134,76),'foreign files are skipped'
# correlation against the slow way, on random data
rng=np.random.default_rng(3);N=2*fields.SIDE;mean=rng.normal(0,1,(N,N,3)).astype('float32');have=(cv.GaussianBlur(rng.normal(0,1,(N,N)).astype('float32'),(0,0),9)>-.05).astype('float32');m=fields.Map(mean,have);n=4*fields.R;t=mean[70:70+n,90:90+n]*.5+3+rng.normal(0,.3,(n,n,3));ok=(rng.random((n,n))>.2).astype('float32');g=fields._search(m,fields.Shot((t*ok[...,None]).astype('float32'),ok,(0,)),2,0)
assert np.unravel_index(g.argmax(),g.shape)==(70,90)
for y,x in ((70,90),(30,11),(120,60)):
    w=(have[y:y+n,x:x+n]*ok)>0;num=d1=d2=0
    for c in range(3):a,b=mean[y:y+n,x:x+n,c][w],t[...,c][w];a,b=a-a.mean(),b-b.mean();num+=(a*b).sum();d1+=(a*a).sum();d2+=(b*b).sum()
    assert abs(num/math.sqrt(d1*d2)-g[y,x])<1e-3 or g[y,x]==-1,(y,x)
# the eye adds nothing when the macro has no new picture, and works like the macro on wide windows
import vision
class App:u=None
e=vision.Eye(App,r);e.job=type('J',(),dict(raw=im,wide=1.,sight=None,stage='field',level=.4,state=type('M',(),dict(key='gather'))));a=e.view=e.look();b=e.look();assert a.look is b.look and len(e.memory.rows)==1 and 'last picture' in b.source
wide=cv.copyMakeBorder(im,0,0,300,300,cv.BORDER_REPLICATE);e.memory.clear();e.job.raw=wide;assert e.look().look.field=='pinetree';e.end()
print('all new checks passed')
