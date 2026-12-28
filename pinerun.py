"""Pine Tree Forest loop: respawn at hive, make honey, red cannon, glide in, gather by sight, repeat.
Routes and cannon timing follow Natro Macro (GPL-3.0). Position comes from the picture, not from timed walking."""
import ctypes as c,json,math,time
from ctypes import wintypes as w
from pathlib import Path
import cv2 as cv,numpy as np
import atlas,beesmas,hotbar,patterns
from PIL import Image,ImageGrab
u=c.windll.user32
_at=c.WinDLL('user32').WindowFromPoint;_at.argtypes,_at.restype=[w.POINT],w.HWND
here=Path(__file__).resolve().parent
finder=cv.dnn.readNet(str(here/'finder.onnx'))
cannon_text,blue_text,claim_text=[np.asarray(Image.open(here/f).convert('L')).astype('float32')/255 for f in ('cannontext.png','bluetext.png','claimtext.png')]
_key=(np.abs(np.asarray(Image.open(here/'ekey.png').convert('RGB')).astype('int16')-np.array([238,238,242])).max(2)<10).astype('float32')          # the E key of a prompt
WAY={'W':'forward','S':'back','A':'left','D':'right'}
PROMPT={'hive':'your own hive','cannon':'the red cannon','blue':'the blue cannon','honey':'Make Honey','claim':'a free hive','any':'something to use here','no':'a refusal'}
KEYS=dict(esc=0x1B,enter=0x0D,left=0xBC,right=0xBE,up=0x21,zout=0x4F,space=0x20)
class Lost(Exception):pass
def app():
    # The app runs as __main__; importing it again would load everything twice.
    import sys
    m=sys.modules['__main__']
    if hasattr(m,'barready'):return m
    import AmberTrail
    return AmberTrail

# ---- camera geometry: 70 degree view, steepest pitch (80 degrees), zoomed out. Units are tiles of 4 studs.
W,H=640,360
F=180/math.tan(math.radians(35));SIN,COS=math.sin(math.radians(80)),math.cos(math.radians(80));HEIGHT=15.07
def ground(x,y):
    v=180-np.asarray(y,float);t=HEIGHT/(F*SIN-v*COS)
    return (np.asarray(x,float)-320)*t,(F*COS+v*SIN)*t
ME=float(ground(320,180)[1])
def screen(east,north,a,b):
    """Pixel in an a x b game window of a spot on the ground, in tiles from the player. The reverse of ground()."""
    z=north+ME;d=HEIGHT*SIN+z*COS;k=a/640;return a/2+k*F*east/d,b/2-k*F*(z*SIN-HEIGHT*COS)/d
S,SPAN=10,24
_g=(np.arange(2*SPAN*S)+.5)/S-SPAN
_X,_Z=np.meshgrid(_g,ME-_g);_d=HEIGHT*SIN+_Z*COS
_mx=(320+F*_X/_d).astype('float32');_my=(180-F*(_Z*SIN-HEIGHT*COS)/_d).astype('float32')
def flat(im):return cv.remap(im,_mx,_my,cv.INTER_LINEAR,borderValue=0)
_hud=np.full((H,W),255,'uint8');_hud[322:,252:400]=0;_hud[:18,238:402]=0;_hud[:44,:125]=0;_hud[148:200,595:]=0
_seen=(flat(_hud)>200).astype('float32')
_py,_px=np.mgrid[-52:53,-52:53];_pr=np.hypot(_px,_py)
_pads=[[(k/k.sum()).astype('float32') for k in (_pr<R-3,(_pr>R+1)&(_pr<R+4),(_pr>R+8)&(_pr<R+13)&(_px<8))] for R in (24,27,30,33)]
def blue_pad(im,ground=True):
    """Tiles east and north from the player to pad 16 beside the blue cannon: a white disc with a blue ring on a dark platform. None when it is not in view.
    With ground=False any white disc with a blue ring, all around: pad 25 beside the red cannon."""
    f=flat(im);h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_RGB2HSV));pale=v[(s<45)&(_seen>0)];light=min(1.,max(.42,float(np.percentile(pale,97))/255)) if pale.size>500 else 1.
    parts=((s<60)&(v>170*light),(h>102)&(h<122)&(s>120)&(v>60*light),(s<60)&(v<150*light)&(v>25*light)&(_seen>0));m=S*SPAN;best=(.25,None)
    y0,x0=(m-100,m-40) if ground else (m-125,m-140)          # pad 16 is only ever ahead or to the right
    for ks in _pads:
        q=1.
        for part,k in zip(parts[:3 if ground else 2],ks):q=q*cv.filter2D(part.astype('float32'),-1,k,borderType=cv.BORDER_CONSTANT)[y0:m+125,x0:m+140]
        y,x=np.unravel_index(q.argmax(),q.shape)
        if q[y,x]>best[0]:best=float(q[y,x]),(float(x+x0-m)/S,float(m-y-y0)/S)
    return best[1]
N=512;_e=np.arange(N)+.5-N/2
_win=(np.outer(np.hanning(N),np.hanning(N))*(1-np.exp(-(_e[:,None]**2+_e[None]**2)/(2*34**2)))).astype('float32')
PIXELS=2*F/(HEIGHT*SIN+ME*COS)       # one tile near the player in a 1280 wide frame
def texture(big):
    """Fine ground detail around the player. The window fades the borders and hides the character."""
    h,w=big.shape[:2];r=round(N/2*w/1280);c=big[h//2-r:h//2+r,w//2-r:w//2+r]
    g=cv.cvtColor(cv.resize(c,(N,N),interpolation=cv.INTER_AREA),cv.COLOR_RGB2GRAY).astype('float32')
    g-=cv.GaussianBlur(g,(0,0),6);g/=np.abs(g).mean()+1.5;return np.clip(g,-4,4)*_win
_a,_b=np.arange(164)+.5-82,np.arange(256)+.5-128
_wide=(np.outer(np.hanning(164),np.hanning(256))*(1-np.exp(-(_a[:,None]**2+_b[None]**2)/(2*13**2)))).astype('float32')
def outlook(big):
    """The wide surroundings from above: field edges, trees and walls. Works where the ground itself is plain."""
    m=S*SPAN;g=cv.cvtColor(flat(cv.resize(big,(W,H),interpolation=cv.INTER_AREA)),cv.COLOR_RGB2GRAY).astype('float32')[m-82:m+82,m-128:m+128]
    g-=cv.GaussianBlur(g,(0,0),8);return np.clip(g/(np.abs(g).mean()+1.5),-4,4)*_wide
def step(before,after,ux,uz,dt):
    """Tiles walked along (ux,uz) between two (texture, outlook) pairs. None when nothing usable moved, 0 when all stood still."""
    calm=True;good=[]
    for a,b,px,py in ((before[0],after[0],PIXELS,PIXELS*.92),(before[1],after[1],S,S)):
        (dx,dy),match=cv.phaseCorrelate(a,b);e,z=-dx/px,dy/py;along,across=e*ux+z*uz,abs(e*uz-z*ux)
        calm=calm and math.hypot(e,z)<.07 and match>.2
        if match>.08 and 2<along/dt<19 and across<.25+.3*along:good.append(along)
    return 0. if calm else float(np.mean(good)) if good else None
def look(big):return texture(big),outlook(big)
def shift(before,after):
    """Tiles walked east and north between two overhead frames, and how well they match (0 to 1)."""
    (dx,dy),match=cv.phaseCorrelate(before,after);return -dx/PIXELS,dy/PIXELS/.92,match
_fade=cv.createHanningWindow((256,256),cv.CV_32F)
def rings(big):
    """The view around its centre with distance on a logarithmic scale, so zooming becomes a shift."""
    g=cv.cvtColor(cv.resize(big,(960,540),interpolation=cv.INTER_AREA),cv.COLOR_RGB2GRAY).astype('float32')[40:500,250:710]
    q=cv.warpPolar(g,(256,256),(230,230),230,cv.WARP_POLAR_LOG);q-=cv.GaussianBlur(q,(0,0),9);return np.clip(q/(np.abs(q).mean()+1.5),-4,4)*_fade
_ray=np.hanning(160)[None].astype('float32')
def dial(big):
    """The ground around the player by direction and distance, so turning the camera becomes a shift."""
    m=S*SPAN-.5;g=cv.cvtColor(flat(cv.resize(big,(W,H),interpolation=cv.INTER_AREA)),cv.COLOR_RGB2GRAY).astype('float32');q,ok=(cv.warpPolar(a,(160,360),(m,m),130,cv.WARP_POLAR_LINEAR) for a in (g,_seen))
    q-=cv.GaussianBlur(q,(0,0),7);return np.clip(q/(np.abs(q).mean()+1.5),-4,4)*ok*_ray
def turned(before,after,pressed):
    """45 degree steps to the right between two dial()s after pressing the key that many times, 0 to 4. Presses get lost but never doubled,
    so more than that is a misreading, and fewer only counts when it fits clearly better."""
    a,b=np.fft.fft(before,axis=0),np.fft.fft(after,axis=0);q=np.fft.ifft((a*np.conj(b)).sum(1)).real/math.sqrt(float((before**2).sum()*(after**2).sum())+1e-6)
    v=[max(q[(k*45+j)%360] for j in range(-3,4)) for k in range(pressed+1)];k=int(np.argmax(v));return k if v[k]>.14 and v[k]>2*v[pressed] else pressed
def shrunk(before,after):
    """How many times smaller the picture became between two rings(): 1 is unchanged, one zoom step is about 1.27."""
    (dx,_),_m=cv.phaseCorrelate(before,after);return math.exp(-dx*math.log(230)/256)
def e_key(pane):
    """Is any "E" prompt on the screen? Told by its pale key with the dark letter, whatever the words next to it say."""
    k=(np.abs(pane[:,30:116].astype('int16')-np.array([238,238,242])).max(2)<10).astype('float32');fit=cv.matchTemplate(k,_key,cv.TM_CCOEFF_NORMED)
    return bool(fit.max()>.8)
def refused(pane):
    """The red banner in the place of a prompt: this cannot be used now, because it is not unlocked or still has to refill."""
    if pane.shape[0]<95 or pane.shape[1]<400:return False
    a=pane.astype('int16');red=(a[...,0]>140)&(a[...,1]<100)&(a[...,2]<100);box=red[24:78,46:394]
    return bool(box.mean()>.6 and (a[24:78,46:394].min(2)>200).mean()>.05 and red[84:92,46:394].mean()<.4)
WIDE=(1.,1.1,1.2,1.3)          # some buffs widen the game's field of view, which shrinks everything around the middle of the screen
def closer(im,k):
    """The picture as it would be with the normal field of view."""
    if k==1:return im
    h,w=im.shape[:2];a,b=round(w/k/2),round(h/k/2);return cv.resize(im[h//2-b:h//2+b,w//2-a:w//2+a],(w,h),interpolation=cv.INTER_LINEAR)
def sure(q):
    """A place on the map that cannot be mistaken for another one."""
    return q is not None and q[0]>.5 and q[1]>.2
class Position:
    """Tiles from the snow east of the field and from the snow south of it. Negative beyond them."""
    def __init__(s,right=9.4,bottom=20.):s.right,s.bottom,s.seen,s.odd=right,bottom,time.monotonic(),0
    def fix(s,q):
        """Take over what the map says. Near the expected place a rough match is enough, a jump has to be certain and seen three times."""
        if q is None:return False
        far=math.dist((q[2],q[3]),(s.right,s.bottom))>2.5
        if not sure(q) and (far or q[0]<.15 or q[1]<.1):return False
        s.odd=s.odd+1 if far else 0
        if far and s.odd<3:return False
        s.right,s.bottom,s.seen,s.odd=q[2],q[3],time.monotonic(),0;return True
    def moved(s,d,n):
        k=n/math.sqrt(max(1,len(d)))
        s.right+=k*(('A' in d)-('D' in d));s.bottom+=k*(('W' in d)-('S' in d))
def open_ground(right,bottom):
    """The same spot, moved out from under the big tree in the north-west: it hides the character and pushes the camera in."""
    return (min(right,10.5),bottom) if bottom>17.5 else (right,bottom)

# ---- token finder
def find_tokens(big,least=.45):
    """Returns [(score, east, north, x, y)] in tiles relative to the player; x,y are 640x480 view pixels."""
    hh,ww=big.shape[:2];k=ww/1280
    view=cv.resize(big[round(hh/2-300*k):round(hh/2+300*k),round(ww/2-400*k):round(ww/2+400*k)],(640,480),interpolation=cv.INTER_AREA)
    finder.setInput(cv.dnn.blobFromImage(view,1/255));o=finder.forward()[0]
    p=1/(1+np.exp(-o[0]));peak=(p>=cv.dilate(p,np.ones((3,3),'uint8')))&(p>least);out=[]
    for gy,gx in sorted(zip(*np.where(peak)),key=lambda q:-p[q]):
        x,y=gx*8+4+8*o[1,gy,gx],gy*8+4+8*o[2,gy,gx]
        if any(math.dist((x,y),q[3:])<15 for q in out):continue
        X,Z=ground(320+(x-320)*.625,180+(y-240)*.625)
        out.append((float(p[gy,gx]),float(X),float(Z)-ME,float(x),float(y)))
    return out,view

# ---- gauge
BAR=25
def bag(strip):
    """Fill of the pollen gauge from 0 to 1, or None when it is covered. strip is the HUD crop used by barready()."""
    y=app().barready(strip)
    if y is None:          # the see-through frame gets lost on a two-coloured background, but the bar is always at the same place
        y=BAR;a=strip[y+4:y+25].astype('int16')
        if min(np.abs(a[:,i].mean((0,1))-a[:,k].mean((0,1))).mean() for i,k in ((slice(24,28),slice(33,37)),(slice(253,257),slice(245,249))))<25:return None
    row=strip[y+3:y+6,31:251].astype('int16').mean(0);sat=row.max(1)-row.min(1)
    # The bar runs from green over a dull olive (about 58 here, near 70% full) to red. The empty part is grey, tinted a little by what lies behind it.
    gap=np.flatnonzero(np.convolve(sat<=35,np.ones(6),'valid')==6);return float(gap[0]/len(sat)) if len(gap) else 1.

class Pine:
    """One session. check() must raise to stop; say(text) reports; the window handle must stay in front."""
    def __init__(s,h,check,say,speed=25,percent=95,slots=(),glider=True,pattern=None,reach=None,log=lambda t:None):
        """reach: how far tokens may pull the character off the pattern, in tiles. None collects everywhere in the zone, 0 ignores tokens."""
        s.h,s.check,s.say,s.log=h,check,say,log          # say: one line per stage, log: every check and move
        s.speed,s.percent=speed,percent/100
        # slots: dicts with key '1'-'7', when 'arrive', 'field' or 'hive', every (seconds) and picture (66x66 RGB)
        s.slots=[dict(q,next=0,note='') for q in slots];s.stage='';s.level=0.;s.glider=glider
        s.path=patterns.route(pattern or patterns.BUILTIN['Middle loop']);s.reach=reach;s.zone=s.EDGE if pattern else s.ZONE
        s.held=set();s.mouse=False;s.tokens=0;s.cycles=0;s.lost=0;s.bags=0;s.pos=Position();s.view=None;s.view_at=0.;s.pace=speed*1.1/4;s.hand=None;s.touched=0.;s.turning=0;s.turned=False;s.sight=None;s.landed=False;s.enough=False;s.owned=False;s.home=None;s.wide=1.;s.raw=None;s.events=();s.diary=None;s.got=0;s.sized=0.;s.still=(0.,(0.,0.),0)
    # input
    def key(s,vk,down):u.keybd_event(vk,u.MapVirtualKeyW(vk,0),(1 if vk==0x21 else 0)|(0 if down else 2),0)
    def tap(s,k,n=1,hold=.06,gap=.08):
        vk=KEYS.get(k) or ord(k)
        for _ in range(n):
            s.check();s.key(vk,True)
            try:time.sleep(hold)
            finally:s.key(vk,False)
            time.sleep(gap)
    def steer(s,keys):
        s.check();keys=set(keys)
        for k in s.held-keys:s.key(ord(k),False)
        for k in keys-s.held:s.key(ord(k),True)
        s.held=keys
    def scoop(s,on):
        if on!=s.mouse:u.mouse_event(2 if on else 4,0,0,0,0);s.mouse=on
    def grip(s,first=False):
        """Keep the tool swinging, also after someone used the mouse: a click by hand ends the hold, and the pointer may be anywhere."""
        now=time.monotonic();pt=w.POINT();u.GetCursorPos(c.byref(pt));spot=(pt.x,pt.y);game=u.GetAncestor(_at(pt),2)==s.h
        if spot!=s.hand and not first:s.hand=spot;s.touched=now
        if u.GetAsyncKeyState(2)&32768:s.turning+=1;s.touched=now          # right button held: the camera is being turned
        else:s.turned=s.turned or s.turning>1;s.turning=0
        down=bool(u.GetAsyncKeyState(1)&32768)
        if not game and s.mouse:s.scoop(False);s.touched=now;s.log('Mouse is on another window, letting go')          # else that window would get no clicks
        if s.mouse and down and not first:return
        if not first and now-s.touched<(1. if game else 3.):return          # still in use by hand
        x,y,a,b=s.area()
        for fx,fy in ((.5,.62),(.3,.62),(.7,.62),(.4,.35),(.2,.5)):          # the first spot no other window covers
            p=w.POINT(x+int(a*fx),y+int(b*fy))
            if u.GetAncestor(_at(p),2)==s.h:break
        else:return
        if not first:s.log('Mouse is free again, back to hitting flowers')
        u.SetCursorPos(p.x,p.y);u.GetCursorPos(c.byref(pt));s.hand=(pt.x,pt.y);s.mouse=False;s.scoop(True)
    def regrip(s):
        """The game lets go of every key when it loses the focus. Press the held ones again."""
        for k in tuple(s.held):s.key(ord(k),False);s.key(ord(k),True)
        s.scoop(False)
    def realign(s):
        """The camera was moved, or the place is unknown: find both again instead of giving the trip up."""
        s.steer('')
        if not s.find_field():raise Lost('Field out of sight')
        s.turned=False;s.say('Gathering')
    def release(s):
        for k in s.held:s.key(ord(k),False)
        s.held=set();s.scoop(False)
    def wait(s,t):
        end=time.monotonic()+t
        while (left:=end-time.monotonic())>0:s.check();time.sleep(min(.05,left))
    # sight
    def area(s):
        r=w.RECT();pt=w.POINT()
        if not u.GetClientRect(s.h,c.byref(r)) or not u.ClientToScreen(s.h,c.byref(pt)) or r.right<1000:raise Lost('Roblox window too small')
        return pt.x,pt.y,r.right,r.bottom
    def shot(s):
        s.check();x,y,a,b=s.area();im=np.asarray(ImageGrab.grab((x,y,x+a,y+b),all_screens=True));s.check();s.raw=im;return closer(im,s.wide)
    def prompt(s,name):
        a=app()
        pane=a.hud(s.h)[40:190,:440]
        seen=a.fullprompt(pane,cannon_text) if name=='cannon' else a.fullprompt(pane,blue_text) if name=='blue' else a.fullprompt(pane,claim_text) if name=='claim' else e_key(pane) and not any(a.fullprompt(pane,t) for t in (cannon_text,blue_text,claim_text,a.honey_text)) if name=='any' else refused(pane) if name=='no' else a.maskprompt(pane) if name=='honey' else a.maskprompt(pane) or a.empty_prompt(pane)
        s.log(f'Checking for {PROMPT[name]}: {"found" if seen else "not here"}');s.owned=s.owned or name=='hive' and bool(seen);return seen
    def gauge(s):
        a=app()
        return bag(a.hud(s.h)[:124,248:])
    def go(s,d,n,jump=False):
        """Walk up to n tiles, measured on the ground texture. Stops early at a wall; with jump, tries to hop over it first.
        Returns (tiles walked, blocked)."""
        k=1/math.sqrt(len(d));ux,uz=k*(('D' in d)-('A' in d)),k*(('W' in d)-('S' in d))
        s.log(f'Moving {" and ".join(WAY[q] for q in d)}, up to {n:g} tiles');old=look(s.shot());done=0;tries=0;stuck=0;last=time.monotonic();s.steer(d)
        try:
            while done<n:
                left=n-done
                if left<s.pace*.09:time.sleep(max(0,left/s.pace-.02));return n,False
                im=s.shot();now=time.monotonic();dt=now-last;last=now
                new=look(im);along=step(old,new,ux,uz,dt);old=new
                if along==0:
                    stuck+=dt
                    if stuck<.6:continue
                    if not jump or tries>=3:s.log(f'Blocked after {done:.1f} tiles');return done,True
                    s.log('Something in the way, jumping');s.tap('space',hold=.15,gap=0);s.wait(.4);tries+=1;stuck=0;old=look(s.shot());last=time.monotonic();continue
                if along is None:done+=s.pace*dt          # no usable match: go by the pace measured so far
                else:
                    s.pace+=.12*(along/dt-s.pace);done+=along
                    if along/dt>.6*s.pace:tries=0
                stuck=max(0,stuck-dt)
            return done,False
        finally:s.steer('')
    def use(s,when):
        """Press the hotbar slots that are due. A slot is only pressed while it still shows the item it was set up with."""
        now=time.monotonic();due=[q for q in s.slots if q['when']==when and now>=q['next']]
        if not due:return
        s.check();x,y,a,b=s.area();seen=hotbar.read(x,y,a,b)
        for q in due:
            im=seen[int(q['key'])-1]
            if not hotbar.ready(im):s.log(f"Slot {q['key']}: empty or cooling down");q.update(next=now+5,note='empty or cooling down');continue
            if not hotbar.same(im,q['picture']):s.log(f"Slot {q['key']}: a different item, not pressed");q.update(next=now+3,note='different item, not pressed');s.mismatch(q,im);continue
            s.log(f"Slot {q['key']}: item checked, pressing it");s.tap(q['key'],gap=.15);q.update(next=now+(1e9 if when=='arrive' else q['every']),note='used',used=q.get('used',0)+1)
    # travel
    def respawn(s):
        s.stage='hive';s.release();s.say('Returning to hive')
        for _ in range(3):
            s.log('Resetting character')
            for k in ('esc','R','enter'):s.tap(k,hold=.08,gap=.35)
            s.wait(5)
            for _ in range(16):
                if s.prompt('hive'):return
                s.wait(.5)
            if not s.owned and s.claim():return          # just joined: there is no hive to return to yet
        raise Lost('Hive prompt not found after respawn')
    def overhead(s):
        s.log('Zooming out, camera to top view');s.tap('zout',12,hold=.06,gap=.05);s.tap('up',9,hold=.06,gap=.05);s.wait(.4)
        # The game drops key presses when it stutters, and every distance depends on the zoom: press on until nothing changes.
        old=rings(s.shot())
        for _ in range(12):
            s.tap('zout',hold=.1);s.wait(.25);new=rings(s.shot());z=shrunk(old,new);old=new
            if abs(z-1)<.05:s.log('Checking zoom: fully out');return
            s.log('Checking zoom: not fully out yet')
    def face_hive(s):
        # From above, the hive wall is a yellow mass on one side of the pad. Turn until it is at the top.
        s.overhead();s.tap('right');s.wait(.3)          # the first tap also snaps a dragged camera to a 45 degree step
        s.turns=[]
        for _ in range(8):
            turns=hive_side(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))
            s.turns.append(turns);s.log('Checking hive direction: '+('not clear yet' if turns is None else 'facing the hives' if turns==0 else f'turning {"right" if turns>0 else "left"} {abs(turns)*45} degrees'))
            if turns==0:return
            if turns is None:s.tap('zout',6)          # not at full zoom yet
            else:s.tap('right' if turns>0 else 'left',abs(turns))
            s.wait(.4)
        raise Lost(f'Could not find the hive heading {s.turns}')
    def to_cannon(s):
        # Slide right along the hives until the ramp. Works from any hive slot.
        s.stage='cannon';s.say('Walking to the red cannon');s.go('W',5)
        s.log('Looking for the ramp')
        far,wall=s.go('D',75)
        if not wall:raise Lost('Ramp not found')
        if s.home is None:s.home=s.LANDING-far          # the way out already tells where the hive is
        s.up_ramp()
    def up_ramp(s):
        s.steer('D');s.tap('space',hold=.1,gap=0);s.wait(.32);s.steer('');s.go('W',1.5)
        for n in range(40):          # by sight to pad 25 beside the cannon: counted steps ran past it
            if s.prompt('cannon'):
                s.wait(.3)
                if s.prompt('cannon'):return
            q=s.pad(False)
            if q is None:s.go('D',.9,jump=True)
            elif math.hypot(*q)<.7:s.go('SDWA'[n%4],1.,jump=True)
            else:
                k=0 if abs(q[0])>=abs(q[1]) else 1;s.go('DA'[q[0]<0] if k==0 else 'WS'[q[1]<0],min(3,max(.6,abs(q[k]))),jump=True)
            s.wait(.06)
        raise Lost('Cannon prompt not found')
    def walk_out(s):
        # Natro's Pine Tree route on foot, for players without a glider.
        s.stage='cannon';s.say('Walking to Pine Tree Forest');s.go('W',5);s.go('D',75);s.mark('ramp')
        for d,n in (('AS',67.5),('S',31),('D',7.8),('W',10),('A',5),('S',1.5),('D',60),('A',3.75),('S',38),('SD',33)):s.go(d,n);s.mark(f'{d}{n:g}')
        s.arrive()
    def follow(s,steps):
        """Walk a route given as data (importnatro.py). Every walked step is measured. Starts on the own hive pad, facing the hives."""
        held=set();name={'left':'left','right':'right'}
        for q in steps:
            k=q[0]
            if k=='ramp':s.go('W',5);s.go('D',75)
            elif k=='cannon':s.up_ramp()
            elif k=='go':
                s.go(q[1] or ''.join(held),q[2])
                if held:s.steer(held)
            elif k=='turn':s.steer(held);s.tap('right' if q[1]>0 else 'left',abs(q[1]));s.wait(.3)
            elif k=='wait':s.wait(q[1])
            elif k=='tap':s.tap(q[1],q[2],hold=.1)
            elif k=='jump':s.steer(q[1]);s.tap('space',hold=.1,gap=0);s.wait(.15+q[2]/s.pace);s.steer('');s.wait(.5)
            elif q[1] in WAY:(held.add if k=='down' else held.discard)(q[1]);s.steer(held)
            elif k=='down':s.tap(q[1],hold=.1,gap=0)          # space and E are only ever tapped
        s.steer('')
    def visits(s):
        """Event stops that are due. Only with an empty bag: the way back is a reset."""
        for key in s.diary.due(s.events) if s.diary else ():
            if not s.empty():return
            name,_,rest,loot=beesmas.STOPS[key];s.stage='event';s.say(f'On the way to: {name}')
            try:
                s.face_hive();s.follow(beesmas.way(key));found=False
                for d in ('','W','S','A','D'):          # the prompt may be a step away
                    if d:s.go(d,1.2);s.wait(.1)
                    if s.prompt('any'):found=True;break
                    if s.prompt('no'):raise Lost('not available for you yet')
                s.mark('event '+key)
                if found:s.tap('E',hold=.1);s.wait(rest);s.follow(loot);s.got+=1;s.diary.done(key);s.say(f'Collected: {name}')
                else:s.diary.done(key,1800);s.say(f'{name} is not ready or was not reached, trying again in 30 minutes')
            except Lost as ex:s.release();s.diary.done(key,min(beesmas.STOPS[key][1],7200));s.say(f'{name}: {ex}. Trying again later')
            s.respawn()
    def fly(s):
        s.say('Cannon to Pine Tree Forest');s.tap('E',hold=.1,gap=0)
        s.steer('DS');s.wait(.925);s.tap('space',2,gap=.05);s.log('Glider open, flying');s.wait(4.5);s.steer('D');s.wait(.5);s.steer('');s.log('Closing the glider, landing');s.tap('space')
        s.wait(1.6);s.arrive()
    def arrive(s):
        s.tap('right',4);s.overhead()
        if not s.find_field():raise Lost('Pine Tree Forest not in sight')
    def walk_home(s):
        # Natro's Pine Tree walking route. Dying empties the backpack, so a bag with pollen must be carried home.
        s.stage='home';s.say('Walking home with the pollen');s.release();s.mark('start')
        s.go('W',31);s.mark('north')
        if not s.go('D',110)[1]:raise Lost('Corner after Pine Tree Forest not found')
        s.mark('east');s.about()
        for d,n in (('W',20),('WA',3),('W',18),('WD',6),('D',6),('W',14),('D',30),('A',2)):s.go(d,n)     # ends in the railing corner
        s.mark('step');s.to_pad()
    def claim(s):
        """Just joined the game: walk to the hives, pass them from the ramp on and take the first free one."""
        s.say('Looking for a free hive');s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)
        blind=0;old=None
        for _ in range(60):
            if s.here(True):s.say('Hive claimed');return True
            to=beam(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA),old)          # several hives can be free: stay with one
            if to is None and old is not None and blind<2:blind+=1;s.go(heading(*old),1.5,jump=True);continue          # the end of the beam is under the character
            if to is None:
                blind+=1;old=None
                if blind>8:break
                s.go('WDSA'[blind%4],2,jump=True);continue          # something hides the beam: look from next to it
            blind=0;old=to[:2];s.log(f'Following a red beam to a free hive, {to[2]:.0f} tiles or more');s.go(heading(*old),max(1.,min(6.,to[2]*.8)),jump=True);s.wait(.15)
        s.log('No free hive found');return False
    def quarter(s,turn=True):
        """Try the next direction: out of a diagonal first, then a quarter turn."""
        odd=straight(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))<-.05
        if odd or turn:s.log('Trying the next direction');s.tap('right',1 if odd else 2);s.wait(.4)
    def here(s,claim=False):
        """Standing on the own pad? With claim, a free one is taken."""
        if claim and s.prompt('claim'):
            s.wait(.3)
            if s.prompt('claim'):
                s.log('Claiming this hive');s.tap('E',hold=.1)
                for _ in range(12):          # the bees have to move in before it counts as the own hive
                    s.wait(.5)
                    if s.prompt('hive'):break
        if not s.prompt('hive'):return False
        s.wait(.3);return s.prompt('hive')
    def straight_home(s):
        """The glider always lands at the same spot, so the hive found once is always the same way off. False when it is not there."""
        s.log(f'Going straight to the remembered hive, {abs(s.home):.0f} tiles to the {"right" if s.home>0 else "left"}');s.go('S',3.5);at=0.
        for _ in range(2):
            left=s.home-at
            if abs(left)<.7:break
            n,wall=s.go('D' if left>0 else 'A',abs(left));at+=n if left>0 else -n
            if not wall:break
            s.go('S',2.5)          # caught between two hives
        s.go('W',6);s.go('S',4.2)          # the walk can start in a gap between two hives: touch the wall here, then step onto the pads
        for d in 'DDDAAAAAAA ':
            if s.here():s.home=at;return True
            if d!=' ':n=s.slide(d,1.4)[0];at+=n if d=='D' else -n
        s.log('Not there, looking at every hive');s.home=None;s.go('W',20);return False
    LANDING=28.7          # tiles from where the glider lands to the ramp
    def slide(s,d,n):
        """A short step sideways, measured from the picture afterwards: with haste it carries up to twice as far as asked. Returns (tiles, blocked)."""
        old=outlook(s.shot());n,wall=s.go(d,n);s.wait(.08);(dx,dy),match=cv.phaseCorrelate(old,outlook(s.shot()));far=dx/S if d=='A' else -dx/S
        return (max(0.,far) if match>.1 and -.5<far<7 and abs(dy/S)<1.5 else 0. if wall else n+.5),wall
    def to_pad(s,jump=True,claim=False):
        """From anywhere in front of the hives: touch the hive wall, then the ramp, then pass every pad from the right."""
        s.log('Looking for the hives')
        for _ in range(4):
            walked=s.go('W',160 if jump else 40,jump=jump)[0]
            if not jump or walked>25:break
            s.go('D',2)          # caught on a fence post before the hives: step aside
        s.mark('hives')
        if s.prompt('hive'):return
        if s.landed and not claim and s.home is not None and s.straight_home():return
        s.go('S',3.5);away=s.go('D',75)[0];s.mark('side');s.go('W',8);s.go('S',4.2);s.mark('ramp');s.log('Checking the hives one by one')
        stuck=0
        for _ in range(45):
            if s.here(claim):
                if s.landed:s.home=away          # tiles to the right of where the glider landed
                return
            n,wall=s.slide('A',1.4);stuck=stuck+1 if wall else 0;away-=n
            if stuck>2:break          # a wall: past the last hive, or not along the hives at all
        raise Lost('No free hive here' if claim else 'Own hive not found on the way home')
    def glide_home(s):
        """Blue cannon south of Pine Tree Forest, then the glider to the hives."""
        s.stage='home';s.say('Flying home with the blue cannon');s.release()
        for _ in range(5):
            if time.monotonic()-s.pos.seen>1 and not s.find_field():raise Lost('Field out of sight')
            if s.pos.bottom>0 or abs(s.pos.right-s.PATH)>3:s.log('Lining up at the south edge of the field');s.goto(s.PATH,1.5 if s.pos.bottom>0 else s.pos.bottom,12)
            s.log('Walking to the blue cannon');s.goto(s.PATH,s.BLUE,18)
            if math.dist((s.pos.right,s.pos.bottom),(s.PATH,s.BLUE))<1.5:break
            s.pos.seen=min(s.pos.seen,time.monotonic()-2)          # not there: look again from scratch
        else:raise Lost('Could not get beside the blue cannon pad')
        s.mark('field');s.to_blue()
    def about(s):
        """Turn the camera half around, and look whether it did: the game drops key presses when it stutters."""
        left=4
        for _ in range(4):
            old=dial(s.shot());s.tap('right',left);s.wait(.4);k=turned(old,dial(s.shot()),left);left-=k
            if not left:return s.log('Checking the camera: turned around')
            s.log(f'Camera turned {k*45} degrees, {left*45} to go')
    def square(s):
        """Look for the hives and turn towards them, all the way around if need be. False when none are in view from here."""
        none=0
        for _ in range(16):
            turns=hive_edge(cv.resize(s.shot(),(960,540),interpolation=cv.INTER_AREA))
            s.log('Checking hive direction: '+('no hives in view' if turns is None else 'facing the hives' if turns==0 else f'turning {"right" if turns>0 else "left"} {abs(turns)*45} degrees'))
            if turns==0:return True
            if turns is None:none+=1;turns=1
            s.tap('right' if turns>0 else 'left',abs(turns));s.wait(.4)
            if none==8:break          # once around: back where it started
        return False
    def pad(s,ground=True):return blue_pad(cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA),ground)
    def hop(s,d,n):
        """One jump that carries n tiles: the key is let go in the air. Held down until something is measured, haste carried the character across the platform and off its far side."""
        s.log(f'Hopping up, {WAY[d]}');s.steer(d);s.tap('space',hold=.1,gap=0);s.wait(.05+n/s.pace);s.steer('');s.wait(.5)
    PATH,BLUE=6.,-38.6          # the walkway west of the blue cannon, and how far down it pad 16 lies, on the map
    def to_blue(s):
        """From beside pad 16 up onto its platform, and off with the blue cannon. Always by sight of the pad: east of it is a drop."""
        s.log('Stepping up to the blue cannon');s.mark('beside');ring=((0,0),(1,0),(0,1),(1,1),(0,-1),(-1,0));k=blind=0
        def fire():
            if not s.prompt('blue'):return False
            s.wait(.25);return s.prompt('blue')
        for _ in range(45):
            if fire():break
            q=s.pad()
            if q is None:
                blind+=1
                if blind>6:raise Lost('Blue cannon pad out of sight')
                s.wait(.3);continue
            blind=0;e,n=q[0]+ring[k][0],q[1]+ring[k][1]
            if math.hypot(e,n)<.7:k=(k+1)%len(ring);continue
            d,m=('D' if e>0 else 'A',abs(e)) if abs(e)>=abs(n) else ('W' if n>0 else 'S',abs(n));
            if s.go(d,min(1.5,max(.5,m)))[1]:s.hop(d,2.2)
            s.wait(.3)
        else:raise Lost('Blue cannon not found')
        s.mark('blue');s.about();s.tap('E',hold=.1,gap=.2);s.tap('space',2,hold=.1,gap=.15)
        s.steer('W');s.log('Glider open, flying to the hives')
        try:s.wait(3.)          # a longer glide ends on the hive roofs
        finally:s.steer('')
        s.tap('space');s.wait(1.2);s.mark('landed');s.landed=True;s.square();s.to_pad(jump=False)
    def mark(s,name):pass       # test hooks
    def mismatch(s,slot,seen):pass
    def honey(s):
        level=s.gauge()
        if level is not None and level<.01 and not s.prompt('honey'):return
        s.stage='honey';s.say('Making honey');start=time.monotonic();pressed=0;clear=0;low=1.;since=start
        while time.monotonic()-start<900:
            s.wait(.5);level=s.gauge();now=time.monotonic()
            # "Make Honey" is only shown while not converting, so E never cancels a running conversion.
            if s.prompt('honey') and now-pressed>4:s.log('Pressing Make Honey');s.tap('E',hold=.1);pressed=now;s.wait(.3);s.use('hive');continue
            if now-since>150:raise Lost('Honey conversion stalled')
            if level is None:continue
            if int(level*20)!=int(s.level*20):s.log(f'Converting pollen, backpack {level*100:.0f}%')
            s.level=level
            clear=clear+1 if level<.01 else 0
            if clear>=4:s.cycles+=1;return
            if level<low-.004:low,since=level,now
        raise Lost('Honey conversion timed out')
    # gathering
    ZONE=(4.,12.,8.5,19.5)      # default: the middle of the field, in tiles from the snow east (min, max) and south (min, max)
    EDGE=(1.5,14.,1.5,24.)        # with an own pattern: everywhere the position can be read
    def track(s,big=None):
        """Update the position from the next frame: ground motion since the last one, then landmarks. True when a landmark confirmed it."""
        big=s.shot() if big is None else big;now=time.monotonic();view=outlook(big);dt=now-s.view_at
        if s.view is not None and dt<.8:
            (dx,dy),match=cv.phaseCorrelate(s.view,view)
            if match>.1 and math.hypot(dx,dy)/S<16*dt+.15:s.pos.right+=dx/S;s.pos.bottom+=dy/S
            else:s.pos.moved(''.join(s.held),s.pace*dt)
        s.view,s.view_at=view,now
        q=atlas.locate(cv.resize(big,(W,H),interpolation=cv.INTER_AREA),(0,))
        if (q is None or q[0]<.6) and now-s.sized>(.5 if q is None or q[0]<.45 else 1.5):q=s.size(q,(0,))
        return s.pos.fix(q)
    def size(s,q,turns):
        """A poor match can mean that the field of view changed: compare the newest picture at every width and keep the best."""
        s.sized=time.monotonic();best=q
        small=cv.resize(s.raw,(W,H),interpolation=cv.INTER_AREA);was=s.wide
        for k in WIDE:
            if k==was:continue
            r=atlas.locate(closer(small,k),turns)
            if r and sure(r) and (best is None or r[0]>best[0]+.1):best,s.wide=r,k
        if s.wide!=was:s.log(f'The field of view changed: {s.wide:g} times the normal width');s.view=None
        return best
    def push(s,keys):
        """The keys to hold now. Walking without getting anywhere: jump first, then step aside for a moment."""
        now=time.monotonic();spot=(s.pos.right,s.pos.bottom);since,at,n=s.still
        if not keys or math.dist(spot,at)>.6:s.still=(now,spot,0);return keys
        if now-since>1+n:
            s.log('Stuck, jumping');s.steer(keys);s.tap('space',hold=.1,gap=0);n+=1;s.still=(since,at,n if n<9 else 0)
        return keys if n<2 or (now-since)%1<.4 else 'WS'[n%2] if keys in('A','D') else 'DA'[n%2]
    def gather(s,limit=None):
        s.stage='field';s.say('Gathering');s.turned=False;s.grip(True)
        memo=[];way=min(range(len(s.path)),key=lambda i:math.dist(s.path[i],(s.pos.right,s.pos.bottom)));goal=None;full=0;gauge_at=0;placed=False;began=time.monotonic();level=None;waypoint_since=began;last=began;told=None;where=began
        try:
            while True:
                big=s.shot();now=time.monotonic();dt=min(.4,now-last);last=now
                s.grip()
                if s.turned:s.log('The camera was moved, lining it up again');s.realign();memo=[];goal=None;last=waypoint_since=time.monotonic();continue
                sure=s.track(big)
                away=now-s.pos.seen
                if away>2.5:s.log('Place unknown, comparing the view with the map');s.realign();memo=[];goal=None;last=waypoint_since=time.monotonic();continue
                if away>1:s.steer(s.push(heading(s.pos.right-patterns.MIDDLE[0],patterns.MIDDLE[1]-s.pos.bottom)));continue          # something hides the view: on to the middle, which is open
                if now>where:where=now+5;s.log(f'Position: {s.pos.right:.1f} tiles from the east edge, {s.pos.bottom:.1f} from the south edge')
                if now>gauge_at:
                    gauge_at=now+.4;level=s.gauge();s.log(f'Backpack {level*100:.0f}%') if level is not None and int(level*50)!=int(s.level*50) else None;s.level=s.level if level is None else level;full=full+1 if level is not None and level>=s.percent else 0
                    if full>=3:return 'Backpack ready'
                if limit and now-began>limit:return 'Time limit'
                found,view=find_tokens(big)
                # remember tokens in field coordinates so they survive being hidden for a moment
                here=(s.pos.right,s.pos.bottom)
                for t in memo:t['hit']=False;t['looks']+=1
                for score,e,n,vx,vy in found:
                    if math.hypot(e,n)<.9:continue
                    r,q=here[0]-e,here[1]+n
                    if not (s.zone[0]-1<r<s.zone[1]+1 and s.zone[2]-.7<q<s.zone[3]+1) or open_ground(r,q)[0]<r-1:continue
                    m=min((t for t in memo if not t['hit']),key=lambda t:math.dist((r,q),(t['r'],t['q'])),default=None)
                    if m and math.dist((r,q),(m['r'],m['q']))<.75:m.update(seen=now,n=m['n']+1,score=max(score,m['score']*.97),hit=True)
                    else:memo.append(dict(r=r,q=q,seen=now,n=1,looks=1,score=score,done=0,ban=0,hit=True))
                keep=[]
                for t in memo:
                    d=math.dist((t['r'],t['q']),here);real=t['n']>=3 and t['n']>=.5*t['looks']
                    if d<.95 and not t['done']:t['done']=now;t['real']=real
                    if t['done']:
                        # reached: gone means collected, still there means it was never a token
                        if t['hit'] and d>1.1 and now-t['done']>.8:t.update(done=0,ban=now+6,n=0,looks=0);keep.append(t)
                        elif now-t['done']<1:keep.append(t)
                        else:
                            s.tokens+=t['real']
                            if t['real']:s.log(f'Token {s.tokens} reached')
                    elif now-t['seen']<(.9 if real else .45):keep.append(t)
                memo=keep
                live=[t for t in memo if t['ban']<now and not t['done'] and t['n']>=3 and t['n']>=.5*t['looks']]
                def worth(t):
                    d=math.dist((t['r'],t['q']),(s.pos.right,s.pos.bottom))
                    friends=sum(1 for o in live if o is not t and math.dist((t['r'],t['q']),(o['r'],o['q']))<3.5)
                    return t['score']*(1+.35*min(4,friends)+(.35 if t is goal else 0))/(d+1.2)
                if s.reach is not None:live=[t for t in live if s.reach and math.dist((t['r'],t['q']),s.path[way])<=s.reach]
                goal=max(live,key=worth,default=None)
                if goal and goal is not told:s.log(f"Token seen, {math.dist((goal['r'],goal['q']),here):.1f} tiles away")
                told=goal
                if goal:tr,tq=goal['r'],goal['q'];waypoint_since=now
                else:
                    tr,tq=s.path[way]
                    if math.dist(open_ground(tr,tq),(s.pos.right,s.pos.bottom))<.9 or now-waypoint_since>4:way=(way+1)%len(s.path);waypoint_since=now;s.log(f'Following the pattern, point {way+1} of {len(s.path)}')
                if not placed and (math.dist((s.pos.right,s.pos.bottom),patterns.MIDDLE)<3 or now-began>10):
                    for q in s.slots:
                        if q['when']=='arrive':q['next']=0
                    placed=True
                if placed:s.use('arrive');s.use('field')
                tr=min(s.zone[1],max(s.zone[0],tr));tq=min(s.zone[3],max(s.zone[2],tq));tr,tq=open_ground(tr,tq)
                keys=s.push(heading(s.pos.right-tr,tq-s.pos.bottom));s.steer(keys)
                s.sight=dict(at=now,spot=(s.pos.right,s.pos.bottom),keys=keys,pace=s.pace,items=[(t['r'],t['q']) for t in live],goal=goal and (goal['r'],goal['q']),point=s.path[way])          # for the markers on the screen
                s.debug(big,view,found,memo,goal,level)
        finally:s.release();s.sight=None
    def debug(s,*a):pass
    def where(s):
        """Place and heading from the map, only when certain."""
        q=atlas.locate(cv.resize(s.shot(),(W,H),interpolation=cv.INTER_AREA))
        if not sure(q):q=s.size(q,(0,))
        if not sure(q):q=s.size(q,range(8))
        ok=sure(q)
        s.log(f'Comparing with the map: {q[2]:.0f} tiles from the east edge, {q[3]:.0f} from the south edge' if ok else 'Comparing with the map: nothing certain');return q if ok else None
    def find_field(s):
        """Compare the view with the map from every side until place and heading are known, and face north.
        A wall or a tree can hide everything: walk out from under it, first the way that leads away from both."""
        s.say('Looking for Pine Tree Forest');s.release();s.view=None
        def seen():
            for _ in range(4):
                q=s.where()
                if q is None:return False
                if q[4]==0:s.pos=Position(q[2],q[3]);s.turned=False;return True
                s.log(f'Turning {q[4]*45} degrees to face north');s.tap('left' if q[4]<=4 else 'right',min(q[4],8-q[4]));s.wait(.4)
            return False
        if seen():return True
        s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)          # the first tap also snaps a dragged camera to a 45 degree step
        if seen():return True
        s.log('Nothing to go by here, walking out')
        for n,d in enumerate('DSAW'*3):          # each way until something stops it, so a corner cannot hold the character
            for _ in range(4):
                _n,wall=s.go(d,4,jump=n>3)
                if seen():return True
                if wall:break
        return False
    def goto(s,right,bottom,most=8):
        """Walk to a spot in the field by sight."""
        end=time.monotonic()+most;s.view=None
        try:
            while time.monotonic()<end:
                s.track()
                if time.monotonic()-s.pos.seen>2.5:return
                e,n=s.pos.right-right,0 if bottom is None else bottom-s.pos.bottom;left=math.hypot(e,n)
                if left<.8:return
                if left>3:s.steer(s.push(heading(e,n)));continue
                # Close by: one measured step, then look. At full speed a look takes longer than the rest of the way.
                s.steer(heading(e,n));time.sleep(max(.03,.7*left/s.pace-.05));s.steer('');time.sleep(.12)
        finally:s.steer('')
    def empty(s):
        """Only certain when two looks agree: an empty bag may be reset, and a reset deletes what is in it."""
        for _ in range(2):
            level=s.gauge()
            if level is None or level>=.02:return False
            s.wait(.4)
        return True
    def come_home(s):
        if s.prompt('hive'):return
        if s.empty():s.respawn();return
        s.landed=False
        for again in range(1,6):          # several honest tries before giving up a bag
            try:
                if not s.glider:s.goto(9.3,None);s.walk_home()
                elif s.landed:
                    s.overhead();s.tap('right');s.wait(.3);s.tap('left');s.wait(.3)
                    if not s.square():s.quarter()
                    s.to_pad(jump=False)
                elif again>1 and s.pad():s.to_blue()
                else:s.glide_home()
                return
            except Lost as ex:
                s.release()
                if s.prompt('hive'):return
                if s.empty():s.respawn();return
                why=ex
                if again==5 or not s.landed and not s.pad() and not (s.glider and s.find_field()):break
                s.say(f'{ex}. Trying again, the bag still has pollen')
        s.bags+=1;s.say(f'{why}. Resetting, the pollen in this bag is lost');s.respawn()
    def run(s,once=False,limit=None):
        if not s.prompt('hive') and not s.empty() and s.where() is None and not s.claim() and not s.find_field():          # just joined, with pollen from before: a hive first, never a reset
            raise Lost('Stand on your own hive pad or in Pine Tree Forest first. Your backpack has pollen and a reset would delete it')
        s.level=s.gauge() or 0.
        misses=0
        while True:
            try:
                s.come_home();s.honey()
                if s.enough:return          # asked to stop after this trip
                s.visits()
                s.face_hive()
                if s.glider:s.to_cannon();s.fly()
                else:s.walk_out()
                s.say(s.gather(limit));misses=0
                if once:s.come_home();s.honey();return
            except Lost as ex:
                misses+=1;s.lost+=1;s.release();s.say(f'{ex}. Recovering ({misses} of 12)')
                if misses>=12:raise
_yy,_xx=np.mgrid[0:540,0:960];_dx,_dy=_xx-480,_yy-262;_ring=(_dx**2+_dy**2>85**2)&(_dx**2+_dy**2<215**2)
def straight(im):
    """Above 0 when the lines in a 960x540 view run along the screen edges, below 0 when they are diagonal. Hives and pads are square to each other."""
    g=cv.GaussianBlur(cv.cvtColor(im,cv.COLOR_RGB2GRAY),(0,0),1.5).astype('float32')[60:470,130:860];x,y=cv.Sobel(g,5,1,0),cv.Sobel(g,5,0,1)
    m=np.minimum(np.hypot(x,y),60);m[m<12]=0;return float((m*np.cos(4*np.arctan2(y,x))).sum()/max(m.sum(),1))
def hive_side(im):
    """Turns of 45 degrees to the right that bring the hive wall to the top, or None without a clear wall."""
    h,s,v=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV));m=(h>14)&(h<31)&(s>150)&(v>45)&_ring
    if m.sum()<9000:return None
    x,y=_dx[m].mean(),_dy[m].mean()
    if math.hypot(x,y)<30:return None
    turn=math.degrees(math.atan2(x,-y))/45;line=straight(im)
    # The yellow mass can sit half a turn off. The lines tell odd turns from even ones, which doubles the margin.
    if abs(line)>.05:turn=2*round(turn/2) if line>0 else 2*round((turn-1)/2)+1
    turn=round(turn);return turn+8 if turn<-4 else turn-8 if turn>4 else turn
def hive_edge(im):
    """The same from farther off, where the glider lands: the screen edge lined with yellow is the hive row. None when no edge clearly is."""
    if straight(im)<.05:return None
    h,v,l=cv.split(cv.cvtColor(im,cv.COLOR_RGB2HSV));m=(h>14)&(h<31)&(v>150)&(l>45)
    q=[float(a.any(k).mean()) for a,k in ((m[40:170,130:830],0),(m[70:470,790:890],1),(m[370:480,130:830],0),(m[70:470,60:160],1))];k=int(np.argmax(q))
    return (0,2,4,-2)[k] if q[k]>.6 and q[k]>1.25*sorted(q)[-2] else None
_angle=np.radians(np.arange(0,360,2));_reach=np.arange(55,235,3)
_bx=(480+_reach[None]*np.sin(_angle)[:,None]).astype('float32');_by=(262-_reach[None]*np.cos(_angle)[:,None]).astype('float32')
def beam(im,old=None):
    """The clearest red beam from the character as (east, north, tiles to its end), or None. After joining the game draws one to every free hive.
    Beams longer than the view count as 7 tiles. With old, a direction, only beams that roughly go on that way. im is 960x540."""
    a=cv.GaussianBlur(im,(0,0),1.2).astype('float32');q=cv.remap(a[...,0]-a[...,1:].mean(2),_bx,_by,cv.INTER_LINEAR,borderValue=0)          # redness along rays around the character
    edge=q-np.maximum(np.roll(q,6,0),np.roll(q,-6,0));way=np.ones(len(q)) if old is None else (np.sin(_angle)*old[0]+np.cos(_angle)*old[1]>.3)
    at=lambda k,far:(float(np.sin(_angle[k])),float(np.cos(_angle[k])),far)
    on=cv.blur((edge>8).astype('float32'),(5,1));run=np.argmin(np.c_[on>.55,np.zeros(len(on))],1);good=run*np.clip(edge,0,40).mean(1)*way;k=int(good.argmax());near=edge[k,:max(1,run[k])]
    if run[k]>=9 and way[k] and np.median(near)>60 and np.percentile(near,15)>40:return at(k,7. if run[k]>=len(_reach)-3 else float(_reach[run[k]])/25.6)          # solid from the character on
    far=edge[:,6:];good=np.median(np.clip(far,-40,40),1)*(far>8).mean(1)*way;k=int(good.argmax())          # faint, and hidden close to the character
    return at(k,7.) if way[k] and (far[k]>8).mean()>.62 and np.median(far[k])>10 else None
def heading(east,north):
    east,north=float(east),float(north);m=max(abs(east),abs(north))
    if m<.35:return ''
    return ('D' if east>0 else 'A')*(abs(east)>.41*m)+('W' if north>0 else 'S')*(abs(north)>.41*m)
