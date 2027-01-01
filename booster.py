"""The way to the Red Field Booster as a state machine: every step ends only when its way mark is recognised, has a time limit, and a way back to the nearest mark that is known.
The booster stands in the Red HQ beside the shop. Which of the two E would use is read from the prompt, and that it worked from the countdown the game shows afterwards."""
import collections,json,math,re,shutil,subprocess,time as _time
from pathlib import Path
import cv2 as cv,numpy as np
import atlas,beesmas,fields,landmarks,quests
# key: (name, seconds it may take, how it is confirmed, place on the sketch in tiles east and north of pad 4)
STEPS={
 'hive':('Own hive',60,'the prompt of the own hive',(-40.,36.)),
 'pad25':('Pad 25, red cannon',75,'the prompt of the red cannon',(-6.9,33.6)),
 'pad3':('Pad 3, green',40,'the red 3 in its green ring',(-10.6,7.2)),
 'pad8':('Pad 8, teal',30,'the teal 8',(-2.2,11.6)),          # not on the way, but a good mark: it lies above a ledge that cannot be jumped from the hives
 'pad4':('Pad 4, before the Red HQ',40,'the red 4',(0.,0.)),
 'inside':('Inside the Red HQ',25,'the prompt of the shop, or red walls behind pad 4',(8.9,0.)),
 'booster':('Red Field Booster',45,'its own prompt',(9.5,10.)),
 'pine':('Pine Tree Forest',90,'the map of the forest',(12.,-88.)),
 'rose':('Rose Field',60,'the map of the field',(-1.3,-9.7)),
}
SHORT=('hive','pad25','pad3','pad4','inside','booster');LONG=('hive','pine','rose','pad4','inside','booster')          # past the hives, or around by the forest
WAYS=(SHORT,SHORT,LONG)          # one for every start from the hive
SOON=600          # seconds until the next try after a trip that failed
class Off(Exception):
    """This step did not work out. Where the character is now, is looked up again."""
def words(pane):
    """The white writing of the prompt at the top of the screen. pane is the same cut as everywhere: 440 wide."""
    w=np.where(pane.min(2)>170,0,255).astype('uint8')
    try:return ' '.join(q[5] for q in quests.recognise([cv.resize(w,None,fx=2,fy=2,interpolation=cv.INTER_CUBIC)])).lower()
    except (RuntimeError,OSError,subprocess.SubprocessError):return ''
def meaning(text,red):
    """(kind, seconds left) of what a prompt says: booster, cooling, shop, leave or other. red: it is the red banner of something that cannot be used now."""
    t=text.lower();m=re.search(r'(\d{1,2})\s*[:. ]\s*(\d\d)\s*\)?\s*$',t);left=int(m[1])*60+int(m[2]) if m and int(m[2])<60 else None
    if re.search(r'leave|exit',t):return 'leave',None
    if re.search(r'sho[pd]|open s',t):return 'shop',None
    if 'booster' in t or re.search(r'red f\w+ b',t):return ('cooling',left) if red else ('booster',None)
    return ('closed',left) if red else ('other',None) if t else ('none',None)
def time_left(pane):
    """Seconds on a red banner, whatever it belongs to, or None."""
    return meaning(words(pane),True)[1]
class Record:
    """What happened on a trip, kept on disk when it fails so that the same pictures can be looked at again: trace.json and the last looks of every step."""
    KEEP=20
    def __init__(s,home):s.home=home;s.rows=[];s.pictures=collections.deque(maxlen=40);s.t=_time.time()
    def add(s,what,**k):s.rows.append(dict(t=round(_time.time()-s.t,1),what=what,**k))
    def look(s,im,step):s.pictures.append((round(_time.time()-s.t,1),step,cv.imencode('.jpg',cv.cvtColor(im,cv.COLOR_RGB2BGR),[1,88])[1]))
    def save(s,reason):
        if s.home is None:return None
        d=Path(s.home)/_time.strftime('%Y%m%d-%H%M%S')
        try:
            d.mkdir(parents=True,exist_ok=True)
            for t,step,data in s.pictures:(d/f'{t:06.1f} {step}.jpg').write_bytes(data.tobytes())
            (d/'trace.json').write_text(json.dumps(dict(reason=reason,rows=s.rows),indent=1),encoding='utf8')
            for old in sorted(q for q in Path(s.home).iterdir() if re.fullmatch(r'\d{8}-\d{6}',q.name))[:-s.KEEP]:shutil.rmtree(old,ignore_errors=True)
        except OSError:return None
        return d
class Booster:
    """One trip. job is the running Pine; home the folder for records of failed trips."""
    def __init__(s,job,home=None):
        s.j=job;s.rec=Record(home);s.step='hive';s.since=s.now();s.at='hive';s.spot=STEPS['hive'][3];s.sure=1.;s.done=[];s.way=SHORT;s.seen={};s.blocked=[];s.back=0;s.state='on the way';s.said={};s.recs=[];s.looked=0.;s.result=None;s.misses=0
    def now(s):return s.j.state.clock()          # without the pauses
    # diagnosis: read by the window at any time
    def info(s):
        return dict(goal=STEPS['booster'][0],route=[(k,STEPS[k][0],'done' if k in s.done else 'now' if k==s.step else 'next',STEPS[k][3]) for k in s.way],spot=s.spot,at=STEPS[s.at][0] if s.at in STEPS else s.at,sure=s.sure,marks=dict(s.seen),blocked=list(s.blocked[-4:]),back=s.back,recoveries=list(s.recs[-4:]),state=s.state,step=STEPS[s.step][0],limit=STEPS[s.step][1],spent=s.now()-s.since,result=s.result)
    def note(s,text,**k):s.j.log('Booster: '+text);s.rec.add(text,step=s.step,spot=[round(v,1) for v in s.spot],**k)
    # sight
    def small(s,im=None):
        im=s.j.shot() if im is None else im;im=im if im.shape[1]==640 else cv.resize(im,(640,360),interpolation=cv.INTER_AREA)
        if s.now()-s.looked>.45:s.looked=s.now();s.rec.look(im,s.step)
        return im
    def pads(s,heading,im=None):
        """{name: (east, north)} of the pads in view, in true tiles, as the camera stands."""
        q=landmarks.pads(s.small(im),heading);out={k:(e/z,n/z) for k,(e,n,z,_) in q.items()}
        s.seen={k:(round(out[k][0],1),round(out[k][1],1),round(q[k][3],2)) for k in out}
        for k,(e,n) in out.items():
            key='pad'+k
            if key in STEPS:a=heading%8*math.pi/4;east,north=e*math.cos(a)+n*math.sin(a),-e*math.sin(a)+n*math.cos(a);x,y=STEPS[key][3];s.spot=(x-east,y-north);s.sure=q[k][3]
        return out
    def pane(s):r=s.j.raw;x=r.shape[1]//2;return r[40:190,x-220:x+220]
    def prompt(s):
        """What the prompt on the screen is about, as meaning() says. Read once for every new picture of it."""
        import pinerun as p
        q=s.pane()
        if q.shape[:2]!=(150,440):return 'none',None
        red=p.refused(q)
        if not red and not p.e_key(q):return 'none',None
        key=cv.resize(q[24:80,110:400],(58,14),interpolation=cv.INTER_AREA);key=(key.min(2)>150).tobytes()+bytes([red])
        if key not in s.said or red:          # the countdown changes every second
            t=words(q);s.said[key]=meaning(t,red);s.note(f'the prompt says: {t or "nothing readable"}',means=s.said[key][0])
        return s.said[key]
    def stop_at(s,*kinds):
        """For a walk: end it at one of these prompts. Another one, such as the shop's, is noted and passed."""
        def look(im):
            k=s.prompt()[0]
            if k=='shop':s.seen['shop']=(0,0,1.)
            return k in kinds
        return look
    def inside(s,im):
        """Red walls all around and pad 4 no longer in view."""
        h,a,v=cv.split(cv.cvtColor(s.small(im)[20:300],cv.COLOR_RGB2HSV));return float((((h<5)|(h>176))&(a>225)&(v>35)).mean())>.24 and '4' not in landmarks.pads(s.small(im),2)
    # movement
    def go(s,d,n,until=None,heading=0,jump=False):
        """A measured walk. Returns (tiles, blocked, stopped by until)."""
        s.late();hit=[False]
        def look(im):hit[0]=bool(until and until(im));s.late();return hit[0]
        far,wall=s.j.go(d,n,jump=jump,until=look);a=heading*math.pi/4;k=far/math.sqrt(max(1,len(d)));e,m=k*(('D' in d)-('A' in d)),k*(('W' in d)-('S' in d));s.spot=(s.spot[0]+e*math.cos(a)+m*math.sin(a),s.spot[1]-e*math.sin(a)+m*math.cos(a));s.sure*=.97
        if wall:s.blocked.append(f'{STEPS[s.step][0]}: blocked {far:.1f} tiles {"-".join({"W":"ahead","S":"back","A":"left","D":"right"}[q] for q in d)}');s.note(s.blocked[-1])
        return far,wall,hit[0]
    def around(s,d,n,until,sides,heading=0,jump=False):
        """The same, but steps aside when something is in the way. sides: what to try, in order. True when until stopped it."""
        left=n
        for side in (*sides,None):
            far,wall,hit=s.go(d,left,until,heading,jump);left-=far
            if hit:return True
            if not wall or left<1:return False
            if side is None:return False
            if s.go(side[0],side[1],until,heading)[2]:return True
        return False
    def late(s):
        if s.now()-s.since>STEPS[s.step][1]:raise Off(f'{STEPS[s.step][0]} took longer than {STEPS[s.step][1]} s')
    def onto(s,name,heading,close=.9,aim=(0.,0.)):
        """To a spot beside a pad in view, always by sight. aim: that spot, in tiles right and up of the pad as the camera stands."""
        blind=0
        for _ in range(14):
            s.late();q=s.pad(name,heading)
            if q is None:
                blind+=1
                if blind>3:raise Off(f'Pad {name} is out of sight')
                s.j.wait(.3);continue
            blind=0;e,n=q[0]+aim[0],q[1]+aim[1]
            if math.hypot(e,n)<close:return
            k=abs(e)>=abs(n);v=e if k else n;_,wall,_=s.go('DA'[v<0] if k else 'WS'[v<0],min(6.,max(.5,abs(v)*.9)),heading=heading)
            if wall and abs(n if k else e)>.5:w=n if k else e;s.go('WS'[w<0] if k else 'DA'[w<0],min(3.,abs(w)),heading=heading)
            s.j.wait(.1)
        raise Off(f'Pad {name} was not reached')
    def pad(s,name,heading):
        """Where a pad is as the camera stands, also when the character stands on its sign: by another pad in view, or by the plain disc at the expected place."""
        im=s.small();seen=s.pads(heading,im)
        if name in seen:return seen[name]
        a=heading%8*math.pi/4;x,y=STEPS['pad'+name][3];e,n=x-s.spot[0],y-s.spot[1];e,n=e*math.cos(a)-n*math.sin(a),e*math.sin(a)+n*math.cos(a)          # pads() has set the spot by the other one
        if any('pad'+k in STEPS for k in seen):return e,n
        near=[(u/z,v/z) for u,v,z,*_ in landmarks.discs(im) if .7<z<2.2 and math.dist((u/z,v/z),(e,n))<1.5]
        if not near:return None
        q=min(near,key=lambda q:math.dist(q,(e,n)));s.spot=(s.spot[0]+(e-q[0])*math.cos(a)+(n-q[1])*math.sin(a),s.spot[1]-(e-q[0])*math.sin(a)+(n-q[1])*math.cos(a));return q
    def turn(s,n):s.j.tap('right' if n>0 else 'left',abs(n));s.j.wait(.4)
    def facing(s):
        """How often the camera is turned right from north, told by the sign on a pad in view, or None."""
        best=landmarks.find(s.small());return best and best[0]
    # the steps: each one starts at the mark before it and returns only when its own mark is confirmed
    def to_hive(s):
        if not s.j.prompt('hive'):raise Off('Not on the own hive')
    def to_pad25(s):
        s.j.face_hive();s.j.to_ramp();s.j.up_ramp()          # returns only with the prompt of the red cannon, seen twice
        s.spot=STEPS['pad25'][3];s.sure=.9
        try:s.onto('25',0,1.)
        except Off:s.note('pad 25 is hidden, going by the prompt of the cannon')          # the cannon itself can cover it
    def to_pad3(s):
        if '25' in s.pads(0):s.onto('25',0,1.)
        s.go('S',3.2);s.go('D',9.4,jump=True);got=lambda im:(q:=s.pads(0,im).get('3')) is not None and q[1]>-5          # around the cannon, down the grey ramp to the dark ledge, along it to the left, and past its end
        if not s.go('S',20,got)[2] and not s.go('A',8,got,jump=True)[2] and not s.around('S',20,got,(('A',3.),('A',3.),('D',5.)),jump=True):raise Off('Pad 3 did not come into view')
        s.onto('3',0,1.2)
    def to_pad4(s):
        if s.at=='rose':
            if not s.around('W',18,lambda im:'4' in s.pads(0,im),(('A',1.3),('D',2.6))):raise Off('Pad 4 did not come into view')
        elif s.at=='pad3':          # over the corner of the Sunflower Field and up the edge of the red platform
            s.go('S',8);up=lambda im:(q:=s.pads(0,im).get('4')) is not None and q[0]<5.5
            if not s.around('D',16,up,(('S',2.),('S',2.),('W',5.)),jump=True):raise Off('Pad 4 did not come into view')
        elif s.at=='pad8':
            if not s.around('S',15,lambda im:'4' in s.pads(0,im),(('A',1.3),('D',2.6),('A',4.))):raise Off('Pad 4 did not come into view')
        s.turn(2);s.before_hq()          # facing north, the roof of the HQ hides the pad from close by
    def before_hq(s):
        for _ in range(5):          # the HQ ahead: from there the walls do not push the camera. Key presses get lost when the game stutters
            k=s.facing()
            if k==2:break
            if k is None:s.j.wait(.3)
            else:s.turn((2-k+3)%8-3)
        else:raise Off('The camera did not turn to the HQ' if k is not None else 'Pad 4 is out of sight')
        s.onto('4',2)
    def to_inside(s):
        seen=s.stop_at('shop','booster','cooling');s.before_hq()          # after a recovery pad 4 is only in view
        for n in range(3):
            if s.go('W',13,lambda im:seen(im) or s.spot[0]>4 and s.inside(im),2)[2]:break
            if s.inside(s.j.shot()):break
            s.go('S',4,heading=2);s.onto('4',2,.6)          # beside the door
        else:raise Off('The door of the Red HQ was not found')
        if s.prompt()[0] not in('booster','cooling'):s.go('W',3.,s.stop_at('booster','cooling'),2)          # clear of the door frame, which stops a step to the side
    def to_booster(s):
        """Along the front wall to the corner. The shop's prompt is on the way, and is passed."""
        here=s.stop_at('booster','cooling')
        if here(s.j.shot()):return
        for n in range(6):
            far,wall,hit=s.go('A',14,here,2)
            if hit:break
            if s.go('W',1.3,here,2)[2]:break
        else:
            for d,n in (('D',2.),('W',2.5),('A',3.),('S',1.3),('D',3.),('S',1.3)):
                if s.go(d,n,here,2)[2]:break
            else:raise Off('The prompt of the booster did not come up')
        s.j.wait(.25);s.j.shot()
        if s.prompt()[0] not in('booster','cooling'):          # walked past its edge
            for d in 'DAWS':
                if s.go(d,1.,here,2)[2]:break
            else:raise Off('The prompt of the booster was lost again')
    def to_pine(s):
        s.j.name='Pine Tree Forest';s.j.face_hive()
        if s.j.glider:s.j.to_cannon();s.j.fly()          # arrives only when the map says so
        else:s.j.walk_out()
        s.j.goto(10.3,1.5,12);s.j.goto(10.3,-5.,9)
        if s.j.now_far() or math.dist((s.j.pos.right,s.j.pos.bottom),(10.3,-5.))>2.5:raise Off('Could not get before the corridor')
    def to_rose(s):
        """Straight down the corridor between its walls: on the map of the forest for 16 tiles, on that of the field from its first tile on."""
        s.j.about();look=lambda name,im,turns:(atlas.use(name),atlas.locate(s.small(im),turns))[1];import pinerun as p
        try:
            s.go('W',5);q=look(None,s.j.shot(),(4,))
            if not p.sure(q) or not 8.7<q[2]<13.5:raise Off('Not in the corridor')
            n=[0]
            def there(im):
                n[0]+=1
                if n[0]%3:return False
                q=look('rose',im,(0,));ok=q is not None and q[0]>.5 and q[1]>.3 and 5<q[2]<27 and -2<q[3]<12
                if not ok and (z:=fields.near(s.small(im),'rose',15.7,3.,6.)):ok,q=True,(z[0],0,z[1],z[2])          # knows the rim at night too
                if ok:s.spot=(27.7-q[2],q[3]-27.2);s.sure=q[0]
                return ok
            s.around('W',45,there,(('D',1.3),('A',2.6),('D',4.)))          # 45 tiles end in the field. At night its rim can go unrecognised: the search there decides
        finally:atlas.use(None)
        with s.j.at_field('rose'):
            if not s.j.find_field(False):raise Off('Rose Field not in sight')
            s.j.goto(29,17.5,14)          # the gap between the field and the platform
            if s.j.now_far() or math.dist((s.j.pos.right,s.j.pos.bottom),(29,17.5))>3:raise Off('The way out of the Rose Field was not reached')
    def where(s):
        """The nearest known mark, from what is in view now. None when nothing is recognised."""
        s.j.shot();k=s.prompt()[0]
        if k=='leave':s.note('standing in the shop, leaving it');s.j.tap('E',hold=.1);s.j.wait(1.);s.j.shot();k=s.prompt()[0]
        if k in('booster','cooling'):return 'booster'
        if k=='shop' and (s.at in('pad4','inside','booster') or s.inside(s.j.raw_view())):return 'inside'          # other shops have the same prompt, but not these walls
        q=landmarks.find(s.small())
        if q:
            heading,name=q
            if s.pads(heading):name=min(landmarks.PADS,key=lambda k:math.dist(s.spot,STEPS['pad'+k][3]))          # the clearest sign need not be the nearest pad
            if name!='4' and heading:s.turn(-heading if heading<=4 else 8-heading)
            return 'pad'+name
        if s.at in('pad4','inside','booster') and s.inside(s.j.raw_view()):return 'inside'
        if s.j.prompt('hive'):return 'hive'
        k=s.j.look_around()
        return {'rose':'rose','pinetree':'pine'}.get(k.field) if k.level=='high' and k.right is not None else None
    def press(s):
        """E, and then the proof: the game's own countdown. Returns the seconds it shows."""
        for _ in range(2):
            s.j.shot();k,left=s.prompt()
            if k=='cooling':return None,left
            if k!='booster':raise Off('The prompt changed before E was pressed')
            s.state='pressing E';s.j.tap('E',hold=.1);end=s.now()+5
            while s.now()<end:
                s.j.wait(.25);s.j.shot();k,left=s.prompt()
                if k=='cooling' and (left is None or left>beesmas.STOPS['redboost'][1]-90):return True,left
                if k=='leave':s.j.tap('E',hold=.1);s.j.wait(1.);raise Off('The shop opened')
        raise Off('E was pressed, but no countdown came')
    def enter(s,key,why):
        s.step,s.since=key,s.now();s.state={'booster':'looking for its prompt'}.get(key,'on the way');s.note(f'next {STEPS[key][0]}, {why}')
    def run(s):
        """('used', seconds until it is ready again), ('cooling', seconds left) or ('failed', why). Starts on the own hive with an empty bag."""
        starts=0;reason='';s.at='hive' if s.j.prompt('hive') else s.where()
        if not s.at:
            if not s.j.empty():return 'failed','Not at the hive, and there is pollen in the bag'
            s.j.respawn();s.at='hive'
        while True:
            if s.at=='hive':
                if starts==len(WAYS):break
                s.way=WAYS[starts];starts+=1;s.done=['hive'];s.spot=STEPS['hive'][3];s.note('starting from the hive, '+('the short way past pad 3' if s.way is SHORT else 'the long way by Pine Tree Forest'))
            if s.at not in s.way and s.at!='pad8':s.way=LONG if s.at in LONG else SHORT
            if s.at=='booster':
                try:
                    s.enter('booster','its prompt is here');used,left=s.press();s.state='used' if used else 'cooling down';s.result=s.state;s.note(f'{s.state}, {"no time shown" if left is None else f"{left//60}:{left%60:02} left"}');return ('used' if used else 'cooling'),left
                except Off as ex:
                    reason=str(ex);s.misses+=1
                    if s.misses==2:break          # never again and again
            else:
                key='pad4' if s.at=='pad8' else s.way[s.way.index(s.at)+1];s.enter(key,'confirmed by '+STEPS[key][2])
                try:getattr(s,'to_'+key)();s.at=key;s.done=list(s.way[:s.way.index(key)+1]);s.note('confirmed',took=round(s.now()-s.since,1));continue
                except s.LOST as ex:reason=str(ex)
            # recovery: where is it really?
            s.j.release();s.back+=1;s.state='recovering';s.note('went wrong: '+reason);s.recs.append(reason);s.since=s.now();found=None
            if s.back<=6:
                try:found=s.where()
                except s.LOST as ex:reason=str(ex)
            s.note(f'recovery {s.back}: '+(f'standing at {STEPS[found][0]}' if found else 'nothing recognised, back to the hive'))
            if found and s.recs.count(reason)<3 and found!='hive':s.at=found;s.done=[k for k in s.way if k in s.done and k!=found]+[found];continue
            if starts==len(WAYS):break
            if not s.j.empty():reason='There is pollen in the bag, so no reset';break          # a reset would delete it
            s.j.respawn();s.at='hive'
        s.state=s.result='failed';s.note('given up: '+reason);d=s.rec.save(reason)
        if d:s.j.log(f'Booster: pictures and steps of this trip are in {d.name}')
        return 'failed',reason
    @property
    def LOST(s):import pinerun as p;return (Off,p.Lost)
