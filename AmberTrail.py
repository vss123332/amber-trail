import ctypes as c, os,time,threading,sys,math
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')          # before numpy: it sets aside memory for every processor thread otherwise
from ctypes import wintypes as w
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageTk, ImageGrab
import cv2 as cv
import numpy as np
import screen
u=c.windll.user32
k=c.windll.kernel32
try:
    u.SetProcessDpiAwarenessContext.argtypes=[c.c_void_p]
    if not u.SetProcessDpiAwarenessContext(-4):u.SetProcessDPIAware()          # real pixels on every screen, also when two screens have different scales
except AttributeError:u.SetProcessDPIAware()
u.GetForegroundWindow.restype=w.HWND
k.OpenProcess.restype=w.HANDLE
cv.setNumThreads(2)
home=Path(os.environ['LOCALAPPDATA'])/'AmberTrail'
home.mkdir(exist_ok=True)
def is_player(h):
    if not h:return
    pid=w.DWORD()
    u.GetWindowThreadProcessId(h,c.byref(pid))
    p=k.OpenProcess(4096,False,pid.value)
    if not p:return
    name=c.create_unicode_buffer(2048)
    n=w.DWORD(2048)
    try:
        if k.QueryFullProcessImageNameW(w.HANDLE(p),0,name,c.byref(n)) and Path(name.value).name.lower()=='robloxplayerbeta.exe':return h
    finally:k.CloseHandle(w.HANDLE(p))
def player():
    h=u.GetForegroundWindow()
    return is_player(h) if h and not u.IsIconic(h) else None
def available_players():
    matches=[]
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def visit(h,_):
        if u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) and is_player(h):
            r=w.RECT()
            if u.GetClientRect(h,c.byref(r)) and (u.IsIconic(h) or r.right>320):matches.append(h)
        return True
    u.EnumWindows(visit,0)
    return matches
def own_window():
    pid=w.DWORD()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(),c.byref(pid))
    return pid.value==os.getpid()
def capture(h):
    r=w.RECT()
    pt=w.POINT()
    if not u.GetClientRect(h,c.byref(r)) or not u.ClientToScreen(h,c.byref(pt)):raise ValueError('Cannot locate Roblox')
    a,b=int(r.right*.33),int(r.bottom*.32)
    x,y=pt.x+r.right//2,pt.y+r.bottom//2
    if min(a,b)<100:raise ValueError('Enlarge Roblox first')
    im=ImageGrab.grab((x-a,y-b,x+a,y+b),all_screens=True)
    return np.asarray(im.resize((round(2*a*260/b),520),Image.Resampling.BILINEAR))
def gray(im):return cv.cvtColor(im,cv.COLOR_RGB2GRAY)
def detect(im,samples,threshold):
    g=gray(im)
    height,width=g.shape
    reach=min(width,height)*.46
    hits=[]
    for idx,s in enumerate(samples):
        for scale in (1,.9,1.1):
            t=cv.resize(s,None,fx=scale,fy=scale)
            h,b=t.shape[:2]
            if b>=width or h>=height:continue
            result=cv.matchTemplate(g,gray(t),cv.TM_CCOEFF_NORMED)
            for _ in range(5):
                _,score,_,(x,y)=cv.minMaxLoc(result)
                if score<threshold:break
                result[max(0,y-h//2):y+h//2+1,max(0,x-b//2):x+b//2+1]=-1
                dx,dy=x+b/2-width/2,y+h/2-height/2
                dist=math.hypot(dx,dy)
                if not max(14,h*.35)<dist<reach:continue
                if cv.absdiff(im[y:y+h,x:x+b],t).mean()>50:continue
                hits.append((dist-65*score,idx,dx,dy,score,(x,y,b,h)))
    return min(hits) if hits else None
def barstate(strip):
    # Find long, flat areas of the pollen gauge in the top-center HUD.
    r,g,b=cv.split(strip)
    red=(r>=239)&(g<=13)&(b>=12)&(b<=34)
    progress=(r>=59)&(r<=249)&(g<=255)&(b>=13)&(b<=145)&(np.abs(g.astype(float)+1.4*r-346)<32)&(np.abs(b.astype(float)-.44*g-22)<12)
    # The numbers cover the middle. Require matching strips at both edges.
    for mask,answer,width in [(red,'FULL',218),(progress,'Filling',6)]:
        for x in (31,30,32):
            rows=mask[:,x:x+width].mean(axis=1)>.98
            bands=rows[2:] & rows[1:-1] & rows[:-2]
            if any(np.any(bands[:-gap]&bands[gap:]) for gap in (24,25,26,27)):
                return answer
    return 'Empty or unreadable'
def backpack(h):
    r=w.RECT();pt=w.POINT()
    if not u.GetClientRect(h,c.byref(r)) or not u.ClientToScreen(h,c.byref(pt)):return 'Unavailable'
    x=pt.x+r.right//2+28
    return barstate(np.asarray(ImageGrab.grab((x,pt.y,x+365,pt.y+124),all_screens=True)))
resources=Path(__file__).resolve().parent
with np.load(resources/'vision.npz',allow_pickle=False) as model:
    names=model['names'].tolist()
    weights=model['w']
with np.load(resources/'dense.npz') as m:
    taglist=m['names'].tolist()
    kernel=m['w']
with np.load(resources/'appear.npz') as bank:
    face_names=bank['ids'].tolist()
    templates=bank['ref'].astype('float32')[:,1:-1,1:-1].reshape(len(face_names),-1)
def refine(im,box,tag,score):
    x,y,d,_=box
    tile=cv.resize(im[y:y+d,x:x+d],(12,12),interpolation=cv.INTER_AREA)[1:-1,1:-1].astype('float32').ravel()
    delta=np.abs(tile-templates)
    # Trimming gives tolerance to clutter on one edge of a spinning drop.
    errors=np.minimum(delta,105).mean(1)
    k=np.argmin(errors)
    err=errors[k]
    if err<31 or (err<43 and face_names[k]==tag):
        return face_names[k],min(.98,.92-err*.008+.21*score)
    if score>=.50:return tag,score
    return None,0

def dense(im,threshold):
    hh,ww=im.shape[:2];cx,cy=ww//2,hh//2
    r=min(240,cy,cx)
    crop=im[cy-r:cy+r,cx-r:cx+r]
    allhits=[]
    for size in (96,128,72):
        view=cv.resize(crop,(size,size),interpolation=cv.INTER_AREA)
        tiles=np.lib.stride_tricks.sliding_window_view(view,(8,8),axis=(0,1)).transpose(0,1,3,4,2).reshape(-1,8,8,3)
        step=2*r/size
        y,x=np.indices((size-7,size-7)).reshape(2,-1)
        dx=(x+4)*step-r;dy=(y+4)*step-r
        mask=(x%2==0)&(y%2==0)&(dx*dx+dy*dy<r*r)&(dx*dx+dy*dy>26**2)
        rgb=tiles[mask].astype('float32')/255
        a=rgb.reshape(len(rgb),192)
        b=np.abs(rgb-rgb.mean((1,2),keepdims=True)).reshape(len(rgb),192)
        feature=np.concatenate([a,b],axis=1)
        score=feature@kernel[:-1]+kernel[-1]
        idx=score[:,:-1].argmax(axis=1)
        peak=score[np.arange(len(score)),idx]
        dx=dx[mask];dy=dy[mask]
        for i in np.flatnonzero((peak>.355+(threshold-.77)*.75)&(score[:,-1]<.40)):
            if abs(dx[i])<48 and abs(dy[i])<62:continue
            d=int(round(8*step))
            box=(round(dx[i]+cx-d/2),round(dy[i]+cy-d/2),d,d)
            tag,score=refine(im,box,taglist[idx[i]],float(peak[i]))
            if tag and score>=.465+(threshold-.77)*.75:allhits.append((0,-1,dx[i],dy[i],score,box,tag))
    out=[]
    for h in sorted(allhits,key=lambda x:-x[4]):
        if all(math.dist(h[2:4],p[2:4])>24 for p in out):out.append(h)
        if len(out)>=15:break
    return out


claim_mask=(np.asarray(Image.open(resources/'claim.png').convert('RGBA'))[:,:,3]>0).astype('float32')
claim_text=np.asarray(Image.open(resources/'claimtext.png').convert('L')).astype('float32')/255
def claim_prompt(h):
    return fullprompt(hud(h)[40:190,:440],claim_text)
with np.load(resources/'buff.npz') as pack:
    signs={name:pack[name] for name in pack.files}
def buff_speed(rgb,base):
    if rgb.shape[0]<30 or rgb.shape[1]<80:return base
    def line(name,tolerance):
        template=signs[name][:,:,:3].copy()
        region=rgb[24:29]
        _,_,(x,y),_=cv.minMaxLoc(cv.matchTemplate(region,template,cv.TM_SQDIFF))
        return cv.absdiff(region[y:y+1,x:x+template.shape[1]],template).max()<=tolerance
    def solid(data,color,length):
        equal=np.all(data==color,axis=2).astype('uint8')
        runs=cv.erode(equal,np.ones((1,length),'uint8'),borderType=cv.BORDER_CONSTANT,borderValue=0)
        return np.where(runs)
    sy,sx=solid(rgb[15:30],240,10)
    seen=[]
    for xx,yy in zip(sx,sy):
        x=int(xx)-5;y=int(yy)+15
        if x<0 or x+26>=rgb.shape[1] or any(abs(v[0]-x)<23 for v in seen):continue
        icon=rgb[:y,x+2:x+max(16,2*y-24)]
        dark=cv.inRange(icon,(24,24,24),(48,48,48))
        if cv.erode(dark,np.ones((2,3),'uint8'),borderType=cv.BORDER_CONSTANT,borderValue=0).any():continue
        # Only count runs with a recognizable stack glyph or surrounding icon.
        if icon.std()<15:continue
        seen.append((x,y))
    stacks=0
    if seen:
        x,y=min(seen)
        a=x+2*y-44
        roi=rgb[max(0,y-18):y,max(0,a):a+30]
        digit=cv.inRange(roi,(242,242,242),(244,244,244)).astype('float32')/255
        if digit.mean()<.32:
            stacks=1
            for n in range(9,0,-1):
                mask=(signs[str(n)][:,:,3]>0).astype('float32')
                if min(digit.shape)>=max(mask.shape) and cv.matchTemplate(digit,mask,cv.TM_CCORR).max()>=mask.sum()-.1:
                    stacks=10 if n==1 else n
                    break
    plus=len(solid(rgb[24:29],(237,219,76),20)[0])>0
    bear=any(line(k,8) for k in signs if k.startswith('pBMBear'))
    return (base+10*(len(seen)==2)+4*bear)*(1+.1*stacks)*(2 if plus else 1)*(1.2 if line('pBMOil',4) else 1)*(1.25 if line('pBMSmoothie',4) else 1)
def read_speed(h,base):
    r=w.RECT();pt=w.POINT()
    if not u.GetClientRect(h,c.byref(r)) or not u.ClientToScreen(h,c.byref(pt)):return base
    strip=screen.grab(pt.x,pt.y,r.right,148)
    x=r.right//2+28
    y=barready(strip[:124,x:x+365])
    if y is None:return base
    return buff_speed(strip[y+45:y+75],base)
def adjusted_travel(d,t,speed,measure,send):
    remaining=t*speed
    while remaining>.04:
        now=measure()
        length=min(.85,remaining/now)
        send(d,length)
        remaining-=length*now

def travel(moves,speed,send):
    for key,tiles in moves:send(key,4*tiles/speed)
def find_pad(h,speed,send,pause,claim):
    # Search from the ramp side in short steps. Require a stable interaction.
    if claim:travel([('D',4),('DW',20),('S',1.6)],speed,send)
    for step in range(38):
        pause(.15)
        prompt=claim_prompt if claim else at_hive
        if prompt(h):
            pause(.2)
            if prompt(h):
                if claim:
                    if not claim_prompt(h):raise Finished('Claim Hive prompt changed')
                    send('E',.11)
                    pause(1)
                    if claim_prompt(h) or not at_hive(h):raise Finished('Claim unconfirmed. Check your hive.')
                    return min(6,1+round(step*1.5/9.2))
                return max(1,min(6,round((step*1.5+4)/9.2)))
        if step<37:travel([('A',1.5)],speed,send)
    raise Finished('No available hive confirmed.' if claim else 'Hive prompt not found.')
def outbound(slot,speed,send):
    # Pine Tree Forest on foot, keeping the camera facing the hives throughout.
    travel([('W',5),('D',9.2*slot-4),('AS',67.5),('S',31),('D',7.8),('W',10),('A',5),('S',1.5),('D',60),('A',3.75),('S',38),('DS',33)],speed,send)
def inbound(h,speed,send,pause):
    travel([('S',31),('A',75),('W',20),('AW',3),('W',18),('DW',6),('D',10),('A',2),('W',6)],speed,send)
    send('W ',.16)
    travel([('W',108),('S',1.5),('D',35),('S',2.7)],speed,send)
    return find_pad(h,speed,send,pause,False)
def field_view(frame):
    h,w=frame.shape[:2]
    crop=frame[h//8:7*h//8,w//4:3*w//4]
    hue,s,v=cv.split(cv.cvtColor(crop,cv.COLOR_RGB2HSV))
    green=(hue>34)&(hue<86)&(s>52)&(v>43)
    return bool(green.mean()>.13)
def pine_view(frame):
    # Reject obvious misses (sky, hive, menu or a non-blue field).
    h,w=frame.shape[:2]
    hsv=cv.cvtColor(frame[h//6:-h//6,w//4:-w//4],cv.COLOR_RGB2HSV)
    hue,s,v=cv.split(hsv)
    green=(hue>34)&(hue<86)&(s>60)&(v>48)
    blue=(hue>96)&(hue<132)&(s>90)&(v>90)
    return green.mean()>.14 and blue.mean()>.012

def classify(patch):
    rgb=cv.resize(patch,(12,12),interpolation=cv.INTER_AREA).astype('float32').ravel()/255
    pred=rgb@weights[:-1]+weights[-1]
    best=pred.argmax()
    if pred[best]<.205 or pred[best]-np.partition(pred,-2)[-2]<.055:return 'Unknown'
    return names[best]
loot={'Diamond Egg','Mythic Egg','Gold Egg','Ticket','Royal Jelly','Star Jelly','Glitter','Gift','Festive Gift','Gingerbread','Glue','Oil','Enzymes','Moon Charm','Snowflake'}
buff={'Baby Love','Melody','Inspire','Tabby Love','Focus','Haste','Festive Blessing','Pollen Haze'}
def priority(name,n,profile):
    if profile=='Closest':return 0
    if name=='Token Link':return 390 if n>=2 else 85
    if name in loot:return 250 if profile=='Loot first' else 158
    if name in buff:return 205 if profile=='Buffs first' else 107
    return 0 if name=='Unknown' else 30
def titlehit(hit):
    return hit[6] if len(hit)>6 else 'Custom sample'
def pick(candidates,profile):
    ranked=[]
    for hit in candidates:
        x,y=hit[2:4]
        dist=math.hypot(x,y)
        neighbors=sum(1 for c in candidates if 18<math.dist(hit[2:4],c[2:4])<108)
        cost=dist-90*hit[4]-priority(titlehit(hit),len(candidates),profile)-9*min(4,neighbors)
        ranked.append((cost,*hit[1:]))
    return min(ranked,default=None)
def hud(h):
    q=screen.client(h)
    if not q:raise Finished('Roblox unavailable')
    return screen.grab(q[0]+round((q[2]//2-220)*q[4]),q[1],613,205,q[4])
def barready(strip):
    # Check for both pale side borders surrounding the dark/colored gauge.
    for y in range(4,80):
        a=strip[y:y+29]
        if np.abs(strip[y-1,31:250].astype(float)-strip[y-1,27].astype(float)).mean()>31:continue
        if np.abs(strip[y,31:250].astype(float)-strip[y,27].astype(float)).mean()<35:continue
        if np.abs(strip[y-2,31:250].astype(float)-strip[y,31:250]).mean()<25:continue
        border=a[:,[25,26,27,255,256,257],:].astype('int16')
        if border.mean()<145 or border.std(axis=(0,1)).mean()>16:continue
        line=a[:,31:251,:].astype('int16')
        if np.abs(line[:4]-border.mean((0,1))).mean()>25 and np.abs(line[-4:]-border.mean((0,1))).mean()>25:return y
    return None
screen.bar=lambda strip:abs((barready(strip[:124,248:]) or 99)-25)<4          # only at its own height is it the bar at the right zoom
def low(strip):
    y=barready(strip)
    if y is None:return False
    a=strip[y+3:y+6,31:251].astype('int16')
    if barstate(strip) in ('FULL','Filling'):return False
    return bool(np.abs(a[:,:15]-np.median(a[:,70:200],axis=(0,1))).mean()<11 and a.std(axis=2).mean()<34 and a.mean()<190)
def fullprompt(im,ref,needkey=True):
    if im.shape[0]<95 or im.shape[1]<400:return False
    near=(np.max(np.abs(im[:,110:397].astype('int16')-np.array([247,255,249])),axis=2)<9).astype('float32')
    key=(np.max(np.abs(im[:,30:116].astype('int16')-np.array([238,238,242])),axis=2)<10).astype('float32')
    if needkey and cv.matchTemplate(key,np.ones((4,50),'float32'),cv.TM_CCORR).max()<194:return False
    return bool(cv.matchTemplate(near,ref,cv.TM_CCOEFF_NORMED).max()>.85)
def maskprompt(im):
    return fullprompt(im,honey_text)
honey_text=np.asarray(Image.open(resources/'honeytext.png').convert('L')).astype('float32')/255
honey_mask=(np.asarray(Image.open(resources/'makehoney.png').convert('RGBA'))[:,:,3]>0).astype('float32')
empty_text=np.asarray(Image.open(resources/'emptytext.png').convert('L')).astype('float32')/255
def empty_prompt(im):return fullprompt(im,empty_text,False)
def at_hive(h):
    pane=hud(h)[40:190,:440]
    return maskprompt(pane) or empty_prompt(pane)
def convert(h,check,pause,send):
    for _ in range(10):
        pause(.25)
        view=hud(h)
        if empty_prompt(view[40:190,:440]) and low(view[:124,248:]):return
        if maskprompt(view[40:190,:440]):break
    else:raise Finished('Make Honey prompt missing. Check your hive path.')
    check()
    if not maskprompt(hud(h)[40:190,:440]):raise Finished('Make Honey prompt changed')
    send('E',.105)
    clear=0
    for _ in range(600):
        pause(.5)
        view=hud(h)
        clear=clear+1 if low(view[:124,248:]) and (empty_prompt(view[40:190,:440]) or maskprompt(view[40:190,:440])) else 0
        if clear>=3:return
    raise Finished('Conversion could not be confirmed. Check the hive.')
def segment(h,check):
    check()
    if u.GetForegroundWindow()!=h:return
    pt=w.POINT()
    if not u.GetCursorPos(c.byref(pt)):return
    if not u.ScreenToClient(h,c.byref(pt)):return
    r=w.RECT();u.GetClientRect(h,c.byref(r))
    if not (.25*r.right<pt.x<.75*r.right and .3*r.bottom<pt.y<.75*r.bottom):return
    if u.GetForegroundWindow()!=h:return
    u.mouse_event(2,0,0,0,0)
    try:time.sleep(.03)
    finally:u.mouse_event(4,0,0,0,0)

def auto(im,threshold,profile='Balanced',raw=False):
    height,width=im.shape[:2]
    cx,cy=width//2,height//2
    rad=int(min(width,height)*.46)
    left,top=cx-rad,cy-rad
    patch=im[top:cy+rad,left:cx+rad]
    g=cv.GaussianBlur(gray(patch),(3,3),.65)
    edges=cv.Canny(g,46,112)
    hsv=cv.cvtColor(patch,cv.COLOR_RGB2HSV)
    if not field_view(im):return [] if raw else None
    candidates=dense(im,threshold)
    for c0 in cv.findContours(edges,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,b,h=cv.boundingRect(c0)
        if not (11<=b<=77 and 13<=h<=80 and .49<=b/h<=1.22 and len(c0)>=8):continue
        dx,dy=x+b/2-rad,y+h/2-rad
        dist=math.hypot(dx,dy)
        if dist<max(22,h*.48) or dist>=rad:continue
        area=cv.contourArea(c0)
        if not .62<area/(b*h)<.85:continue
        hull=cv.contourArea(cv.convexHull(c0))
        if area<.91*hull:continue
        pts=c0[:,0,:].astype(float)
        err=np.mean(np.abs(np.hypot((pts[:,0]-x-(b-1)/2)*2/(b-1),(pts[:,1]-y-(h-1)/2)*2/(h-1))-1))
        if err>.14:continue
        yy,xx=np.ogrid[:h,:b]
        rr=((xx-(b-1)/2)*2/b)**2+((yy-(h-1)/2)*2/h)**2
        inside=rr<.57
        rim=(rr>.63)&(rr<.87)
        face=hsv[y:y+h,x:x+b]
        value=face[:,:,2]
        if np.percentile(value[inside],90)<150:continue
        if np.mean((face[:,:,0][rim]>36)&(face[:,:,0][rim]<82)&(face[:,:,1][rim]>95))>.78:continue
        inner=g[y:y+h,x:x+b][inside]
        detail=np.mean(edges[y:y+h,x:x+b][inside]>0)
        if detail<.035 or inner.std()<15:continue
        uniform=np.mean(np.abs(value[rim].astype(float)-np.median(value[rim]))<32)
        score=.43*max(0,1-err*4)+.21*uniform+.18*min(detail/.14,1)+.18*min(inner.std()/44,1)
        if score>=threshold-.085:
            box=(x+left,y+top,b,h)
            if any(math.dist((dx,dy),q[2:4])<max(8,h*.32) for q in candidates):continue
            name=classify(patch[y:y+h,x:x+b])
            if name=='Unknown' and score<threshold:continue
            candidates.append((0,-1,dx,dy,score,box,name))
    return candidates if raw else pick(candidates,profile)
def all_targets(im,samples,threshold,automatic):
    group=auto(im,threshold,raw=True) if automatic else []
    known=detect(im,samples,threshold) if samples else None
    if known:
        group=[q for q in group if math.dist(known[2:4],q[2:4])>18]
        group.append(known)
    return group
def associate(group,previous):
    def plausible(hit):
        if previous[1]!=hit[1]:return False
        if titlehit(previous)!=titlehit(hit):return False
        if math.dist(previous[2:4],hit[2:4])>max(32,previous[5][2]*1.25):return False
        return .48<max(hit[5][2:])/max(previous[5][2:])<1.85
    return min((h for h in group if plausible(h)),key=lambda h:math.dist(h[2:4],previous[2:4]),default=None)
def locate(im,samples,threshold,automatic,profile='Balanced',previous=None):
    group=all_targets(im,samples,threshold,automatic)
    return associate(group,previous) if previous else pick(group,profile)

def unwind(history):
    return [(d.translate(str.maketrans('WASD','SDWA')),t) for d,t in reversed(history) if d]

def direction(hit):
    x,y=hit[2:4]
    m=max(abs(x),abs(y))*.4
    return (('A' if x<0 else 'D') if abs(x)>m else '')+(('W' if y<0 else 'S') if abs(y)>m else '')
def walk(h,keys,duration,stop):
    held=[]
    try:
        for ch in keys:
            if stop.is_set() or u.GetForegroundWindow()!=h:return
            scan=u.MapVirtualKeyW(ord(ch),0)
            held.append((ord(ch),scan))
            u.keybd_event(ord(ch),scan,0,0)
        until=time.monotonic()+duration
        while time.monotonic()<until and not stop.wait(min(.008,max(0,until-time.monotonic()))):
            if u.GetForegroundWindow()!=h:return False
        return not stop.is_set()
    finally:
        for key,scan in held:u.keybd_event(key,scan,2,0)
BG='#0c1725'; PANEL='#1b3046'; GOLD='#ffca62'; WHITE='#f3f5ed'; MINT='#88e4c1'
import json,queue
from tkinter import ttk,simpledialog,messagebox
settings=home/'routes.json'
presets={'Small square':list(zip('WDSA',[400]*4)),
         'Field sweep':[('D',720),('W',240),('A',720),('W',240),('D',720),('S',480),('A',720)],
         'Diamond':[(d,420) for d in ('DW','DS','AS','AW')]}
def valid(route):
    return isinstance(route,list) and len(route)<=1500 and all(isinstance(s,(tuple,list)) and len(s)==2 and s[0] in ('','W','A','S','D','DW','DS','AW','AS') and type(s[1])==int and 1<=s[1]<=60000 for s in route)
def vector(d):
    l=math.sqrt(max(1,len(d)))
    return (('D' in d)-('A' in d))/l,(('S' in d)-('W' in d))/l
def record(route,d,ms):
    if ms<15:return
    if route and route[-1][0]==d and route[-1][1]+ms<=60000:
        route[-1]=(d,route[-1][1]+ms)
    else:route.append((d,min(ms,60000)))
def chase(scan,move,pause,step,back):
    hit=scan()
    if not hit:return 0
    trail=[]
    initial=math.hypot(*hit[2:4])
    for _ in range(12):
        pause(.035)
        nxt=scan(hit)
        if not nxt:
            pause(.045)
            nxt=scan(hit)
        if not nxt or nxt[1]!=hit[1] or titlehit(nxt)!=titlehit(hit):break
        if trail and math.hypot(*nxt[2:4])<27:break
        if len(trail)>=3 and math.hypot(*nxt[2:4])>=initial-5:break
        if trail and math.hypot(*nxt[2:4])>math.hypot(*hit[2:4])+18:break
        hit=nxt
        d=direction(hit)
        length=step*min(1,math.hypot(*hit[2:4])/85)
        move(d,length)
        trail.append((d,length))
    if trail and back:
        pause(.09)
        for d,length in reversed(trail):move(d.translate(str.maketrans('WASD','SDWA')),length)
    return int(bool(trail))
class Finished(Exception):pass
class App:
    def __init__(self,r):
        self.r=r
        r.title('Amber Trail 5.7.4    /    Classic tools')
        r.configure(bg=BG)
        r.resizable(False,False)
        self.stop=threading.Event()
        self.stop.set()
        self.paths=[];self.samples=[];self.last={}
        self.pop=None;self.active=False;self.rec=None
        self.events=queue.Queue()
        self.pending=None
        self.message=tk.StringVar(value='Click Start gathering to switch to Roblox automatically.')
        self.level=tk.IntVar(value=77);self.speed=tk.IntVar(value=75)
        self.mode=tk.StringVar(value='Route + tokens')
        self.session_profile='Balanced'
        self.repeat=tk.BooleanVar(value=True)
        self.routes=presets.copy()
        self.automatic=tk.BooleanVar(value=True)
        self.homefile=home/'hive.json'
        self.hive=[]
        try:
            saved=json.loads(self.homefile.read_text())
            if valid(saved):self.hive=saved
        except (ValueError,OSError):pass
        self.returning=tk.BooleanVar(value=bool(self.hive))
        self.hivetext=tk.StringVar(value=self.hive_label())
        self.name=tk.StringVar(value='Small square')
        try:
            data=json.loads(settings.read_text(encoding='utf8'))
            for key,val in data['routes'].items():
                if valid(val):self.routes[key]=val
            if data['name'] in self.routes:self.name.set(data['name'])
        except (OSError,ValueError,KeyError,TypeError,AttributeError):pass
        self.route=list(self.routes[self.name.get()])
        r.option_add('*Font','{Segoe UI} 10')
        r.configure(bg=BG)
        def label(p,t,size=10,col=WHITE):
            tk.Label(p,text=t,bg=p['bg'],fg=col,font=('Segoe UI Semibold',size),anchor='w').pack(fill='x',pady=3)
        def row(p):
            a=tk.Frame(p,bg=p['bg']);a.pack(fill='x',pady=4);return a
        def btn(p,t,fn,c=PANEL):
            tk.Button(p,text=t,command=fn,relief='flat',bd=0,bg=c,fg=BG if c!=PANEL else WHITE,font=('Segoe UI Semibold',10),padx=9,pady=5,cursor='hand2',activebackground=MINT).pack(side='left',expand=True,fill='x',padx=2)
        def switch(p,text,v):
            tk.Checkbutton(p,text='  '+text,variable=v,bg=p['bg'],fg=WHITE,selectcolor='#243951',activebackground=p['bg'],activeforeground=MINT,anchor='w',cursor='hand2',font=('Segoe UI Semibold',10)).pack(fill='x',pady=2)
        self.launch=tk.StringVar(value='Pine Tree → find my hive' if '--pine' in sys.argv else 'Current field')
        self.movespeed=tk.DoubleVar(value=18)
        self.adapt=tk.BooleanVar(value=True)
        self.profile=tk.StringVar(value='Balanced')
        self.dig=tk.BooleanVar(value=True)
        self.cycle=tk.BooleanVar(value=True)
        self.smart=tk.BooleanVar(value=True)
        self.metric=tk.StringVar(value='0 approaches    ·    0 hive cycles')
        self.mode.set('Route + tokens')
        nav=tk.Frame(r,bg='#132336',width=208,height=596)
        nav.pack(side='left',fill='y');nav.pack_propagate(False)
        top=tk.Frame(nav,bg=nav['bg']);top.pack(padx=17,pady=10,fill='x')
        label(top,'⬡  Amber Trail',17,GOLD)
        label(top,'CLASSIC     /     5.7.4',9,'#a9bfd5')
        area=tk.Frame(r,bg=BG,width=535,height=596);area.pack(side='left');area.pack_propagate(False)
        tabs=[]
        def show(i):
            for j,(b,p) in enumerate(tabs):
                b.config(bg='#28425b' if i==j else nav['bg'],fg=MINT if i==j else '#c1d4e4')
                p.pack_forget()
            tabs[i][1].pack(fill='both',expand=True,padx=24,pady=16)
        for i,t in enumerate(['Gather','Token priorities','Route editor','Hive & conversion']):
            b=tk.Button(nav,text='   '+t,anchor='w',command=lambda j=i:show(j),font=('Segoe UI Semibold',11),relief='flat',bd=0,pady=9,activebackground=MINT,cursor='hand2')
            b.pack(fill='x',padx=10,pady=2)
            tabs.append((b,tk.Frame(area,bg=BG)))
        foot=tk.Frame(nav,bg=nav['bg']);foot.pack(side='bottom',padx=14,pady=9,fill='x')
        self.update_status=tk.StringVar(value='Automatic updates' if os.getenv('AMBER_MANAGED') else 'Standalone build')
        tk.Label(foot,textvariable=self.update_status,bg=nav['bg'],fg=GOLD,font=('Segoe UI Semibold',9),wraplength=174,justify='left',anchor='w').pack(fill='x',pady=6)
        def update_notice():
            if os.getenv('AMBER_MANAGED'):
                try:
                    note=(home/'Updates'/'notice.txt').read_text(encoding='utf-8-sig').strip()
                    self.update_status.set(note[:90])
                except OSError:pass
                r.after(4000,update_notice)
        update_notice()

        for t in ['F7    Preview targets','F8    Start     F9    Stop']:label(foot,t)
        btn(row(foot),'Check game',lambda:self.switch_game(0))
        btn(row(foot),'Start gathering',lambda:self.switch_game(8),MINT)
        btn(row(foot),'Stop session',self.halt,GOLD)
        dash,right,left,hp=[p for b,p in tabs]
        label(dash,'Gather',22)
        label(dash,'Start near the center of your field with the camera fixed.',10,'#b5c8d8')
        card=tk.Frame(dash,bg=PANEL,padx=15,pady=12);card.pack(fill='x',pady=12)
        label(card,'SESSION',9,GOLD)
        tk.Label(card,textvariable=self.message,font=('Segoe UI Semibold',12),fg=WHITE,bg=PANEL,anchor='w',justify='left',height=2,wraplength=442).pack(fill='x')
        tk.Label(card,textvariable=self.metric,bg=PANEL,fg=MINT,anchor='w').pack(fill='x')
        label(dash,'Movement',13)
        switch(dash,'Auto path   ·   scan nearby drops and sweep the field',self.smart)
        switch(dash,'Keep gathering until F9',self.repeat)
        switch(dash,'Use collector while cursor is over the field',self.dig)
        label(dash,'Starting point',10,GOLD)
        ttk.Combobox(dash,state='readonly',textvariable=self.launch,values=['Current field','New spawn → claim → Pine Tree','Pine Tree → find my hive']).pack(fill='x',pady=2)
        ttk.Combobox(left,state='readonly',textvariable=self.mode,values=['Route + tokens','Route only','Tokens only']).pack(fill='x',pady=3)
        def update_mode(*args):
            if self.launch.get()=='Current field':
                self.message.set('Ready   /   F8 starts in your field.')
            else:
                self.message.set('Pine Tree   /   Automatic hive return. Check speed and camera before F8.')
            self.hivetext.set(self.hive_label())
        self.launch.trace_add('write',update_mode)
        label(dash,'Custom path only   /   Pine always returns when full',10)
        switch(dash,'Return to hive when full',self.returning)
        tk.Label(dash,textvariable=self.hivetext,bg=BG,fg=MINT,anchor='w').pack(fill='x')
        label(dash,'Start opens Roblox. Switching away stops movement.',9,'#b5c8d8')
        label(hp,'Hive & conversion',21)
        label(hp,'Pine Tree Forest   /   experimental',13,GOLD)
        label(hp,'Select your starting point in Gather. Face the hives at spawn.')
        label(hp,'New spawn checks pads for Claim Hive, then walks to Pine.')
        label(hp,'Already claimed? Start in Pine facing the same compass direction.')
        a=row(hp)
        tk.Label(a,text='Walking speed (studs/s)   ',bg=BG,fg=MINT).pack(side='left')
        tk.Spinbox(a,from_=10,to=60,increment=.5,textvariable=self.movespeed,width=7).pack(side='left')
        switch(hp,'Adjust Pine travel for visible speed buffs',self.adapt)
        label(hp,'Pine modes always return when full.',10,MINT)
        switch(hp,'Make honey and go back to the field',self.cycle)
        label(hp,'Current field   /   custom path',13,GOLD)
        label(hp,'Press F4 at your start, walk to Make Honey and press F4 again.')
        label(hp,'Use WASD only. New recordings replace the last one.')
        tk.Label(hp,textvariable=self.hivetext,bg=PANEL,fg=MINT,pady=9).pack(fill='x',pady=7)
        switch(hp,'Return to hive when full',self.returning)
        label(hp,'F9 stops movement. Missing prompts end the session.',9)
        label(left,'Route editor',20)
        a=row(left)
        self.combo=ttk.Combobox(a,textvariable=self.name,values=list(self.routes),state='readonly',width=20)
        self.combo.pack(side='left',fill='x',expand=True)
        self.combo.bind('<<ComboboxSelected>>',self.load)
        btn(a,'Save as',self.saveas,MINT);btn(a,'Delete',self.delete)
        self.map=tk.Canvas(left,width=394,height=238,bg=PANEL,highlightthickness=0,cursor='crosshair')
        self.map.pack(pady=4)
        self.map.bind('<Button-1>',self.point)
        self.stats=tk.StringVar()
        tk.Label(left,textvariable=self.stats,bg=BG,fg=MINT,font=('Segoe UI',10)).pack()
        label(left,'Click the map to add a segment. Gold marks the end.',9)
        a=row(left)
        btn(a,'Undo',lambda:self.change(self.route[:-1]))
        btn(a,'Clear',lambda:self.change([]))
        btn(a,'Wait 1s',lambda:self.change(self.route+[('',1000)]))
        btn(a,'Retrace',self.retrace)
        label(left,'F5    Record WASD  /  finish recording',11,GOLD)
        label(left,'Start in the field. Keep the camera fixed during replay.',9)
        label(left,'Turn off Auto path in Gather to play this route.',9)
        label(right,'Token priorities',20)
        label(right,'Choose a preference',11,GOLD)
        ttk.Combobox(right,state='readonly',textvariable=self.profile,values=['Balanced','Loot first','Buffs first','Closest']).pack(fill='x',pady=5)
        label(right,'Token Link gets priority near groups. Distance breaks ties.',10)
        label(right,'Other visible drops stay eligible, including unknown types.',10)
        switch(right,'Recognize tokens automatically',self.automatic)
        label(right,'Optional examples',11,GOLD)
        self.row=tk.Frame(right,bg=PANEL)
        self.row.pack(fill='x',pady=5)
        for path in sorted(home.glob('drop*.png'))[:8]:
            try:
                with Image.open(path) as f:self.add(np.array(f.convert('RGB')),path)
            except OSError:pass
        self.refresh()
        label(right,'F6    Add sample      •      F7    Preview + bag status',10,MINT)
        label(right,'Click a sample to remove it. Keep the same zoom.',9)
        for title,var,lo,hi in [('Match threshold (%)',self.level,65,96),('Chase step (ms)',self.speed,35,150)]:
            line=row(right)
            tk.Label(line,text=title,bg=BG,fg=WHITE,font=('Segoe UI',10)).pack(side='left')
            tk.Scale(line,variable=var,from_=lo,to=hi,orient='horizontal',length=195,bg=BG,fg=MINT,troughcolor=PANEL,highlightthickness=0,bd=0,activebackground=GOLD).pack(side='right')
        show(0)
        r.protocol('WM_DELETE_WINDOW',self.close)
        self.show=show;self.draw();self.hivetext.set(self.hive_label());self.poll()
    def hive_label(self):
        if hasattr(self,'launch') and self.launch.get()!='Current field':return 'Pine Tree   /   Automatic return enabled'
        return ('Hive walk saved   /   %.1f seconds'%(sum(t for d,t in self.hive)/1000)) if self.hive else 'F4 records your return path once per field'
    def draw(self):
        m=self.map;m.delete('all')
        pts=[(0,0)]
        for d,t in self.route:
            x,y=vector(d);a,b=pts[-1];pts.append((a+x*t,b+y*t))
        X,Y=zip(*pts)
        self.scale=min(.135,350/max(1,max(X)-min(X)),200/max(1,max(Y)-min(Y)))
        ox=197-(max(X)+min(X))*self.scale/2
        oy=119-(max(Y)+min(Y))*self.scale/2
        for i in range(0,400,24):
            m.create_line(i,0,i,238,fill='#243e42');m.create_line(0,i,394,i,fill='#243e42')
        m.create_text(16,14,text='W ↑',fill=WHITE,anchor='w')
        x,y=ox,oy
        for a,b in pts[1:]:
            xx,yy=ox+a*self.scale,oy+b*self.scale
            if (xx,yy)!=(x,y):m.create_line(x,y,xx,yy,fill=MINT,width=2,arrow='last')
            x,y=xx,yy
        self.end=x,y
        m.create_oval(ox-7,oy-7,ox+7,oy+7,outline=MINT,width=2)
        m.create_oval(x-4,y-4,x+4,y+4,fill=GOLD)
        self.stats.set('%d steps     /     %.2f s per pass     /     %s'%(len(self.route),sum(t for _,t in self.route)/1000,'Closed' if math.hypot(*pts[-1])<15 else 'Open path'))
    def change(self,route):
        if self.active or self.rec:return
        if valid(route):self.route=route;self.draw()
        else:self.message.set('Route too long. Use fewer than 1,501 steps.')
    def point(self,e):
        x,y=self.end
        dx,dy=e.x-x,e.y-y
        if math.hypot(dx,dy)<5:return
        self.change(self.route+[(direction((0,0,dx,dy)),round(math.hypot(dx,dy)/self.scale))])
    def retrace(self):
        self.change(self.route+[(d.translate(str.maketrans('WASD','SDWA')),t) for d,t in reversed(self.route) if d])
    def load(self,*args):
        if self.active or self.rec:self.message.set('Stop before loading. Select again after stopping.');return
        self.change(list(self.routes[self.name.get()]))
    def persist(self):
        self.combo.config(values=list(self.routes))
        tmp=settings.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(name=self.name.get(),routes=self.routes)),encoding='utf8')
        tmp.replace(settings)
    def saveas(self):
        if self.active or self.rec or not self.route:return
        name=(simpledialog.askstring('Save route','Route name') or '').strip()[:40]
        if not name:return
        if name in presets:self.message.set('Choose a new name for this preset.');return
        if name in self.routes and not messagebox.askyesno('Save','Replace this saved path?'):return
        self.routes[name]=self.route.copy();self.name.set(name);self.persist()
        self.message.set('Saved   /   '+name)
    def delete(self):
        n=self.name.get()
        if self.active or self.rec or n in presets:return
        if messagebox.askyesno('Delete route','Delete '+n+'?'):
            del self.routes[n];self.name.set('Small square');self.load();self.persist()
    def add(self,s,path):
        self.paths.append(path)
        self.samples.append(s)
    def refresh(self):
        for item in self.row.winfo_children():item.destroy()
        if not self.samples:
            tk.Label(self.row,text='Optional samples   /   None needed for auto',bg=PANEL,fg=MINT,pady=18).pack()
        for i,s in enumerate(self.samples):
            pic=ImageTk.PhotoImage(Image.fromarray(s).resize((38,38)))
            btn=tk.Button(self.row,image=pic,command=lambda j=i:self.remove(j),bg=PANEL,relief='flat')
            btn.image=pic
            btn.pack(side='left',padx=3,pady=6)
    def remove(self,i):
        if self.active:return
        from tkinter import messagebox
        if messagebox.askyesno('Saved tokens','Remove this token sample?'):
            self.paths[i].unlink(missing_ok=True)
            self.samples.pop(i);self.paths.pop(i);self.refresh()
    def report(self,text):
        self.pending=None
        self.show(0)
        self.message.set(text)
        self.r.deiconify()
        self.r.lift()
        self.r.attributes('-topmost',True)
        self.r.after(200,lambda:self.r.attributes('-topmost',False))
    def switch_game(self,action):
        if self.active or self.rec or self.pending or self.pop:return
        self.show(0)
        matches=available_players()
        if not matches:
            self.report('Roblox Player is closed. Join Bee Swarm and try again.');return
        if len(matches)!=1:
            self.report('Several games are open. Click the right Roblox window and press F8.');return
        h=matches[0]
        self.pending=(h,action,time.monotonic()+10)
        self.message.set('Switching to Roblox… F9 cancels.')
        self.r.attributes('-topmost',False)
        if u.IsIconic(h):u.ShowWindow(h,9)
        u.SetForegroundWindow(h)
        self.r.after(350,self.wait_game)
    def wait_game(self):
        if not self.pending:return
        h,action,deadline=self.pending
        if time.monotonic()>deadline:
            self.report('Could not switch to Roblox. Open the game and press F8.');return
        if player()!=h:
            self.message.set('Click the Roblox window within 10 seconds. F9 cancels.')
            self.r.after(100,self.wait_game);return
        self.pending=None
        try:
            if action==0 or action==8:
                problem=self.inspect_start(h)
                if problem or action==0:
                    self.report(problem or 'Roblox detected. Start checks passed. No movement sent.');return
            if player()!=h:
                self.report('Roblox lost focus before starting. Try Start gathering again.');return
            self.action(action)
            if action==8 and not self.active:self.report(self.message.get())
        except Exception as ex:self.report(str(ex))
    def inspect_start(self,h):
        if player()!=h:return 'Roblox is no longer in front.'
        strip=hud(h)[:124,248:]
        if barready(strip) is None and barstate(strip) not in ('Filling','FULL'):
            return 'Roblox found. Cannot see the pollen bar. Close menus and check HUD scale.'
        mode=self.launch.get()
        if mode.startswith('New spawn'):return ''
        frame=capture(h)
        if mode.startswith('Pine') and not pine_view(frame):
            return 'Roblox found. Move into Pine Tree Forest first, or select Current field for another field.'
        if self.smart.get() and not field_view(frame):
            return 'Roblox found. Stand in a flower field with the camera pointing down.'
        if mode=='Current field' and self.returning.get() and not self.hive:
            return 'Record a hive walk with F4 or turn off Return to hive.'
        return ''
    def halt(self,msg='Stopped'):
        self.pending=None
        self.stop.set()
        if self.rec:
            self.rec=None;msg='Recording discarded.'
        self.message.set(msg)
    def close(self):
        self.halt();self.r.destroy()
    def sample(self,finish=False):
        state=self.rec
        if u.GetForegroundWindow()!=state['h']:
            self.halt();return
        now=time.monotonic()
        keys=''.join(x for x in 'ADWS' if u.GetAsyncKeyState(ord(x))&32768)
        keys=keys.replace('AD','').replace('WS','')
        if keys!=state['keys'] or finish or now-state['time']>=59:
            if state['keys'] or state['path']:
                record(state['path'],state['keys'],round(1000*(now-state['time'])))
            state.update(keys=keys,time=now)
        if finish or len(state['path'])>=1500:
            self.rec=None
            route=state['path']
            if route and not route[-1][0]:route.pop()
            if not route:self.message.set('No movement recorded.');return
            if state.get('home'):
                tmp=self.homefile.with_suffix('.tmp')
                tmp.write_text(json.dumps(route));tmp.replace(self.homefile)
                self.hive=route;self.returning.set(True);self.hivetext.set(self.hive_label())
                self.message.set('Hive route saved. Return to your field before F8.');return
            n=time.strftime('Walk %m-%d %H.%M.%S')
            while n in self.routes:n+='–'
            self.routes[n]=route;self.name.set(n);self.change(route.copy());self.persist()
            self.repeat.set(False);self.smart.set(False)
            self.message.set('Saved '+n+'   /   Single pass selected.')
    def poll(self):
        try:
            while not self.events.empty():
                done,text=self.events.get()
                if done=='metric':self.metric.set(text);continue
                if done:self.active=False
                if not self.stop.is_set():
                    self.message.set(text)
                    if done and player() and not text.startswith('Finished'):self.report(text.split('   /   ')[0])
            if self.rec:self.sample()
            for f in (9,4,5,6,7,8):
                down=bool(u.GetAsyncKeyState(111+f)&32768)
                if down and not self.last.get(f):self.action(f)
                self.last[f]=down
        except Exception as ex:self.halt(str(ex))
        self.r.after(15,self.poll)
    def action(self,f):
        if f==9:self.halt();return
        if self.active or self.pop or self.pending:return
        if self.rec:
            if f==(4 if self.rec.get('home') else 5):self.sample(True)
            return
        h=player()
        if not h:
            if f==8 and own_window():self.switch_game(8)
            else:self.message.set('Use Start gathering here, or press F8 inside Roblox.')
            return
        if f in (4,5):
            self.rec=dict(home=f==4,h=h,path=[],keys='',time=time.monotonic())
            self.message.set('Recording WASD   /   F%d saves • F9 cancels'%f);return
        if f==6 and len(self.samples)>=8:self.message.set('Click a sample to remove it first.');return
        if f==7 and not self.samples and not self.automatic.get():self.message.set('F6 saves a token first.');return
        if f in (6,7):
            state=backpack(h)
            if f==7:
                if self.adapt.get():state+=f"   /   Speed estimate {read_speed(h,self.movespeed.get()):.1f}"
                if claim_prompt(h):state+='   /   Claim Hive'
                elif at_hive(h):state+='   /   Make Honey'
            self.preview(capture(h),f==6,state);return
        route=[] if self.mode.get()=='Tokens only' else self.route.copy()
        tokens=self.mode.get()!='Route only' and (self.automatic.get() or bool(self.samples))
        if not self.smart.get() and not tokens and not route:self.message.set('Add a route or teach a token with F6.');return
        self.pine=(self.launch.get(),self.movespeed.get())
        self.auto_speed=self.adapt.get()
        if not 10<=self.pine[1]<=60:self.message.set('Check walk speed in Hive & conversion.');return
        if self.launch.get()=='Current field' and self.returning.get() and not self.hive:self.message.set('Record a hive route with F4 first.');return
        self.session_profile=self.profile.get()
        if self.smart.get():
            route=presets['Field sweep'].copy()
            tokens=True
        self.opts=(self.dig.get(),self.cycle.get(),self.smart.get())
        if self.smart.get() and not self.automatic.get() and not self.samples:
            self.message.set('Enable recognition or add a sample before using Auto path.');return
        self.metric.set('0 approaches    ·    0 hive cycles')
        if self.dig.get():
            pt=w.POINT();r=w.RECT()
            if u.GetClientRect(h,c.byref(r)) and u.ClientToScreen(h,c.byref(pt)) and player()==h:
                u.SetCursorPos(pt.x+r.right//2,pt.y+int(r.bottom*.43))
        self.stop.clear();self.active=True
        threading.Thread(target=self.run,args=(h,self.level.get()/100,self.speed.get()/1000,route,tokens,self.repeat.get(),float("inf"),self.automatic.get(),self.hive.copy() if self.returning.get() else [])).start()
    def run(self,h,threshold,step,route,tokens,repeat,seconds,automatic=True,hive=None):
        end=time.monotonic()+seconds
        msg='Finished'
        count=0
        dig,cycle,smart=getattr(self,'opts',(False,False,False))
        launch,speed=getattr(self,'pine',('Current field',18))
        pine=launch!='Current field'
        slot=None
        history=[]
        cycles=0
        last_use=-1
        lost_hud=0
        not_field=0
        class Restart(Exception):pass
        next_test=0;full=0
        def check():
            if self.stop.is_set():raise Finished('Stopped')
            if time.monotonic()>=end:raise Finished('Time limit reached')
            if u.GetForegroundWindow()!=h:raise Finished('Roblox lost focus')
        def pause(t):
            check();self.stop.wait(min(t,max(0,end-time.monotonic())));check()
        def move(d,t):
            check()
            if not walk(h,d,min(t,max(0,end-time.monotonic())),self.stop):raise Finished('Movement interrupted')
            if hive or pine:history.append((d,t))
            check()
        def press(d,t):
            check()
            if not walk(h,d,min(t,max(0,end-time.monotonic())),self.stop):raise Finished('Travel interrupted')
            check()
        def measure():
            check()
            return read_speed(h,speed)
        def send(d,t):
            if pine and getattr(self,'auto_speed',False) and d and set(d)<=set('WASD'):
                adjusted_travel(d,t,speed,measure,press)
            else:press(d,t)
        def goto():
            self.events.put((False,f'Hive slot {slot}   /   Walking to Pine Tree'))
            outbound(slot,speed,send)
            pause(.6)
            if not pine_view(capture(h)):raise Finished('Could not confirm a blue field. Check the camera and speed.')
        def monitor():
            nonlocal slot
            nonlocal next_test,full
            check()
            nonlocal last_use,cycles,lost_hud
            if time.monotonic()>=next_test:
                strip=hud(h)[:124,248:]
                state=barstate(strip)
                seen=state in ('Filling','FULL') or barready(strip) is not None
                lost_hud=0 if seen else lost_hud+1
                if lost_hud>=5:raise Finished('Pollen gauge lost. Check Roblox or your HUD.')
                next_test=time.monotonic()+.35
                full=full+1 if state=='FULL' else 0
            if dig and not not_field and not lost_hud and full==0 and time.monotonic()-last_use>.32:
                segment(h,check)
                last_use=time.monotonic()
            if full<3:return
            if not (hive or pine):raise Finished('Backpack full. Select a Pine start or configure a hive route.')
            self.events.put((False,'Backpack full   /   Returning to hive'))
            path=unwind(history)+([] if pine else [(d,t/1000) for d,t in hive])
            for d,t in path:
                check()
                if d:
                    if not walk(h,d,min(t,max(0,end-time.monotonic())),self.stop):raise Finished('Return interrupted')
                else:pause(t)
                check()
            if pine:slot=inbound(h,speed,send,pause)
            if not cycle:raise Finished('Hive walk finished. Check position.')
            self.events.put((False,'At hive   /   Checking Make Honey'))
            convert(h,check,pause,send)
            self.events.put((False,'Conversion finished   /   Walking to field'))
            if pine:goto()
            else:
                for d,t in unwind([(d,ms/1000) for d,ms in hive]):send(d,t)
            cycles+=1
            history.clear();full=0
            self.events.put(('metric',f'{count} approaches    ·    {cycles} hive cycles'))
            raise Restart()
        def scan(previous=None):
            nonlocal not_field
            check();im=capture(h);check()
            if smart and not field_view(im):
                not_field+=1
                if not_field>=3:raise Finished('Field lost. Reposition in a flower field before F8.')
                pause(.18)
                return None
            not_field=0
            monitor()
            hit=locate(im,self.samples,threshold,automatic,self.session_profile,previous)
            if hit:self.events.put((False,'Target   /   '+titlehit(hit)))
            return hit
        try:
            if launch.startswith('New spawn'):
                if barready(hud(h)[:124,248:]) is None:raise Finished('Pollen gauge missing. Check the game first.')
                self.events.put((False,'Checking hive pads for Claim Hive'))
                slot=find_pad(h,speed,send,pause,True)
                goto()
            elif pine and not pine_view(capture(h)):
                raise Finished('Blue field not detected. Start in Pine or select Current field.')
            if smart and not field_view(capture(h)):
                raise Finished('Start Auto path inside a flower field.')
            lap=0
            while True:
                lap+=1
                try:
                    if not route:
                        self.events.put((False,'Scanning for nearby drops'))
                        while True:
                            found=chase(scan,move,pause,step,False)
                            count+=found
                            if found:self.events.put(('metric',f'{count} approaches    ·    {cycles} hive cycles'))
                            pause(.22 if found else .055)
                    steps=route
                    if smart:
                        # alternate horizontal and vertical coverage around the start
                        turn=str.maketrans('WDSA','DSAW')
                        steps=[(d.translate(turn) if lap%2==0 else d,t) for d,t in route]
                    for i,(d,ms) in enumerate(steps):
                        self.events.put((False,f'Gathering   /   Pass {lap}    ·    {i+1} of {len(steps)}'))
                        remain=ms/1000
                        while remain>.0001:
                            monitor()
                            if tokens:
                                before=len(history)
                                if smart:
                                    # Plan a short chain from successive observations, then return to the sweep.
                                    trail=[]
                                    def follow(d,t):
                                        move(d,t);trail.append((d,t))
                                    found=0
                                    for _ in range(3):
                                        if not chase(scan,follow,pause,step,False):break
                                        found+=1
                                        if sum(t for _,t in trail)>.85:break
                                    for d0,t0 in unwind(trail):move(d0,t0)
                                else:found=chase(scan,move,pause,step,True)
                                del history[before:]
                                count+=found
                                if found:self.events.put(('metric',f'{count} approaches    ·    {cycles} hive cycles'))
                            if not_field:continue
                            t=min(remain,.32 if tokens else .45 if hive else 1)
                            (move(d,t) if d else pause(t))
                            remain-=t
                    if all(abs(sum(vector(d)[i]*ms for d,ms in steps))<1 for i in (0,1)):history.clear()
                    if not repeat:break
                except Restart:continue
        except Finished as ex:msg=str(ex)
        except Exception as ex:msg='Stopped   /   '+str(ex)
        finally:self.events.put((True,msg+'   /   %d token approaches'%count))
    def preview(self,im,learn,bag="Unknown"):
        p=self.pop=tk.Toplevel(self.r)
        p.title('Amber Trail   /   Backpack: '+bag)
        p.attributes('-topmost',True)
        def close(*_):self.pop=None;p.destroy()
        p.protocol('WM_DELETE_WINDOW',close)
        p.bind('<Escape>',close)
        hh,ww=im.shape[:2]
        z=min(1.4,(p.winfo_screenwidth()-80)/ww,(p.winfo_screenheight()-160)/hh)
        note=tk.Label(p,text='Drag tightly around one clear token icon.   •   Esc cancels',bg=BG,fg=GOLD,pady=10,font=('Segoe UI Semibold',11))
        note.pack(fill='x')
        canvas=tk.Canvas(p,width=int(ww*z),height=int(hh*z),highlightthickness=0,cursor='crosshair')
        canvas.pack()
        canvas.pic=ImageTk.PhotoImage(Image.fromarray(im).resize((int(ww*z),int(hh*z))))
        canvas.create_image(0,0,image=canvas.pic,anchor='nw')
        p.focus_force()
        if not learn:
            group=all_targets(im,self.samples,self.level.get()/100,self.automatic.get())
            hit=pick(group,self.profile.get())
            cx,cy=ww*z/2,hh*z/2
            rad=.46*min(ww,hh)*z
            canvas.create_oval(cx-rad,cy-rad,cx+rad,cy+rad,outline=GOLD,dash=(5,5))
            note.config(text='No matching token inside the circle   /   Esc closes' if field_view(im) else 'No flower field detected   /   Esc closes')
            if hit:
                for other in group:
                    if other[2:4]==hit[2:4]:continue
                    xx,yy,bw,bh=other[5]
                    canvas.create_rectangle(xx*z,yy*z,(xx+bw)*z,(yy+bh)*z,outline=GOLD,width=2)
                    canvas.create_text(xx*z,yy*z-4,text=titlehit(other),anchor='sw',fill=GOLD,font=('Segoe UI Semibold',10))
                x,y,b,h=hit[5]
                canvas.create_line(cx,cy,(x+b/2)*z,(y+h/2)*z,fill=MINT,width=3,arrow='last')
                canvas.create_rectangle(x*z,y*z,(x+b)*z,(y+h)*z,outline=MINT,width=3)
                note.config(text=f'{len(group)} visible    /    '+(titlehit(hit) if hit[1]<0 else 'Sample %d'%(hit[1]+1))+'    •    %.0f%% score    •    %s    /    Esc closes'%(100*hit[4],direction(hit)))
            return
        def start(e):canvas.start=(e.x,e.y)
        def drag(e):
            canvas.delete('box')
            canvas.create_rectangle(*canvas.start,e.x,e.y,outline=GOLD,width=2,tags='box')
        def save(e):
            a,b=canvas.start
            x,X=sorted([round(a/z),round(e.x/z)])
            y,Y=sorted([round(b/z),round(e.y/z)])
            s=im[max(y,0):max(Y,0),max(x,0):max(X,0)].copy()
            if min(s.shape[:2])<9 or max(s.shape[:2])>110 or gray(s).std()<12:
                note.config(text='Try again with one distinct icon, 9–110 pixels wide and tall.');return
            path=home/('drop%d.png'%time.time_ns())
            Image.fromarray(s).save(path)
            self.add(s,path);self.refresh();close()
            self.message.set('Saved   /   F7 checks the target. Click a sample to remove it.')
        canvas.bind('<Button-1>',start)
        canvas.bind('<B1-Motion>',drag)
        canvas.bind('<ButtonRelease-1>',save)
if __name__=='__main__':
    import ui
    ui.main(sys.modules['__main__'])     # writes ready-5.7.4 for the updater
