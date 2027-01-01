"""Live test of the booster trip in the real game: py livetrips.py [rounds]. Uses mouse and keyboard, only after the user said yes. F8 or another window in front ends it.
Every round starts somewhere else. While the booster cools down a trip still counts: it has to end at the booster's own banner, without pressing anything."""
import json,os,sys,tempfile,time
from pathlib import Path
import AmberTrail as a,pinerun as p,booster,dock
def main(rounds,out,which=''):
    m=a.available_players();assert len(m)==1,'open Bee Swarm first';h=m[0];out=Path(out);out.mkdir(parents=True,exist_ok=True);f=(out/'trips.txt').open('a',encoding='utf8')
    def log(t):print(time.strftime('%H:%M:%S'),t,file=f,flush=True)
    def check():
        if a.u.GetAsyncKeyState(0x77)&32768 or a.u.GetForegroundWindow()!=h:raise a.Finished('Stopped by F8 or because another window is in front')
    a.u.keybd_event(0x12,0,0,0);a.u.SetForegroundWindow(h);a.u.keybd_event(0x12,0,2,0);time.sleep(1);d=dock.Dock(a.u);box=dock.layout(a.u.GetSystemMetrics(0),a.u.GetSystemMetrics(1))[0];log(f'the game at {d.place(h,box)}, wanted {box}')
    j=p.Pine(h,check,lambda t:log('> '+t),log=log);j.state.enter('start');good=0;rows=[]
    def hive():
        if not j.prompt('hive'):j.respawn() if j.empty() else j.come_home()
        j.honey()
    def inside():j.go('S',4);j.go('D',6)          # from the booster back towards the shop, camera to the HQ
    def platform():hive();q=booster.Booster(j);q.to_pad25();q.at='pad25';q.enter('pad3','test');q.to_pad3();q.at='pad3';q.enter('pad4','test');q.to_pad4();j.go('S',3);j.go('D',3)
    def forest():hive();j.name='Pine Tree Forest';j.face_hive();j.to_cannon();j.fly()
    def ledge():          # only to look: how the ledge south of pad 25 can be climbed
        import cv2 as cv
        hive();j.face_hive();j.to_ramp();j.up_ramp();j.go('S',3.2);j.go('D',9.4,jump=True);(out/'ledge').mkdir(exist_ok=True);t=time.time()
        def snap(im=None,tag=''):(out/'ledge'/f'{time.time()-t:05.1f} {tag}.jpg').write_bytes(cv.imencode('.jpg',cv.cvtColor(cv.resize(j.shot() if im is None else im,(960,540)),cv.COLOR_RGB2BGR))[1].tobytes());return False
        for n,(side,far) in enumerate((('A',0),('D',2.),('A',4.),('A',4.))):
            if far:j.go(side,far);snap(None,f'{n} moved')
            f,wall=j.go('S',20,until=lambda im:snap(im,f'{n} walk'));log(f'ledge try {n}: {f:.1f} tiles, blocked {wall}')
            for late in (False,True):
                j.climb('S',3,late);snap(None,f'{n} climb {late}');pads=booster.landmarks.pads(cv.resize(j.raw_view(),(640,360)),0);log(f'climbed, late {late}: {[(k,round(v[0],1),round(v[1],1)) for k,v in pads.items()]}')
                if '8' in pads:return
        raise p.Lost('no way over the ledge')
    starts=[('hive',hive),('hive',hive),('inside',inside),('platform',platform),('hive',hive),('forest',forest),('hive',hive),('inside',inside)]
    if which=='long':booster.WAYS=(booster.LONG,)
    if which=='ledge':starts=[('ledge',ledge)]
    try:
        for n in range(rounds):
            name,go=starts[n%len(starts)];kind,left='failed','-';t=time.time()
            try:go();j.state.enter('stop','live test');t=time.time();q=j.trip=booster.Booster(j,out/'navigation');kind,left=q.run();good+=kind!='failed';extra=f'{q.back} recoveries'
            except (p.Lost,booster.Off) as ex:extra=f'could not get to the start: {ex}'
            rows.append((name,kind,left,round(time.time()-t),extra));log(f'=== round {n+1}, from {name}: {kind}, {left}, {time.time()-t:.0f} s, {extra}')
    except a.Finished as ex:log(str(ex))
    finally:
        j.release();log(f'=== {good} of {len(rows)} trips reached the booster');json.dump(rows,(out/'trips.json').open('w'));time.sleep(.3)
        if a.u.GetForegroundWindow()==h:d.restore()
    print('\n'.join(map(str,rows)),f'\n{good} of {len(rows)}')
if __name__=='__main__':main(int(sys.argv[1]) if len(sys.argv)>1 else 8,*sys.argv[2:4])
