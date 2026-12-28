import sys,time,json,numpy as np,torch,torch.nn.functional as F
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coins import *
HOLD=[('c',40),('c',90),('c',130),('d',15),('d',62),('d',93),('d',124),('d',155)]
def held(f):return any(f.stem[0]==t and f.stem[1:].isdigit() and abs(int(f.stem[1:])-i)<=2 for t,i in HOLD)
lab=ROOT/'data'/'labels.json'
labels=json.loads(lab.read_text()) if lab.exists() else {}
bgs=None
def make(seed):
    # labels: {frame:{yes,no,skip:[[x,y]],full}} in 640x480 view pixels. full = every token in that frame is labelled.
    global bgs
    if bgs is None:
        clean=lambda f:f.stem.startswith(('map','night')) or (f.stem[0]=='b' and int(f.stem[1:])<30)
        all_=[(f.stem,roi(f)) for f in frames() if not held(f) and (f.stem in labels or clean(f))]
        bgs=[[q for q in all_ if labels.get(q[0],{}).get('full')],[q for q in all_ if q[0] in labels and not labels[q[0]]['full']],[q for q in all_ if q[0] not in labels]]
    rng=np.random.default_rng(seed);S=320;X=[];T=[];O=[];M=[]
    for _ in range(16):
        pool=bgs[rng.choice(3,p=[.45,.47,.08])];n,bg=pool[rng.integers(len(pool))];L=labels.get(n,dict(yes=[],no=[],skip=[],full=True))
        h,w=bg.shape[:2];x=int(rng.integers(0,(240 if n in ('c105','d037','d050','d104') or not L['full'] else w-S)+1));y=int(rng.integers(0,h-S+1));im=bg[y:y+S,x:x+S].astype('float32').copy()
        yes,no,skip=[[(a-x,b-y) for a,b in L[k] if -6<a-x<S+6 and -6<b-y<S+6] for k in ('yes','no','skip')]
        if rng.random()<.5:im=im[:,::-1].copy();yes,no,skip=[[(S-1-a,b) for a,b in q] for q in (yes,no,skip)]
        if rng.random()<.5:im=im[::-1].copy();yes,no,skip=[[(a,S-1-b) for a,b in q] for q in (yes,no,skip)]
        if rng.random()<.5:im=im.transpose(1,0,2).copy();yes,no,skip=[[(b,a) for a,b in q] for q in (yes,no,skip)]
        made=[]
        for _ in range(rng.integers(0,6)):
            big=rng.random()<.25;r=rng.uniform(17,22) if big else rng.uniform(11.5,14.5);cx,cy=rng.uniform(4,S-4,2)
            if any((cx-a)**2+(cy-b)**2<(34 if big else 22)**2 for a,b in yes+made):continue
            paste(rng,im,coin(rng,rng.integers(len(icons)),r,big),cx,cy,rng.uniform(.4,1.) if rng.random()<.5 else 1.);(no if big else made).append((cx,cy))
        im=im*rng.uniform(.48,1.12) if rng.random()<.4 else im
        im=(im-128)*rng.uniform(.85,1.15)+128 if rng.random()<.4 else im
        if rng.random()<.3:im=cv.GaussianBlur(im,(3,3),rng.uniform(.3,.9))
        heat=np.zeros((40,40),'float32');off=np.zeros((2,40,40),'float32');w_=np.full((40,40),2.5 if L['full'] else .8,'float32')
        gy,gx=np.mgrid[0:40,0:40]*8+4
        for a,b in skip:w_[(gx-a)**2+(gy-b)**2<16**2]=0
        for a,b in no:w_[(gx-a)**2+(gy-b)**2<18**2]=3
        for pts,wt in ((made,.6),(yes,2.)):
            for a,b in pts:
                d=(gx-a)**2+(gy-b)**2;w_[(d<12**2)&(heat==0)]=0
                q=d<6.5**2;heat[q]=1;w_[q]=wt;off[0][q]=((a-gx)/8)[q];off[1][q]=((b-gy)/8)[q]
        X.append(np.clip(im+rng.normal(0,rng.uniform(0,4),im.shape),0,255).astype('uint8'));T.append(heat);O.append(off);M.append(w_)
    return np.stack(X),np.stack(T),np.stack(O),np.stack(M)
if __name__=='__main__':
    from net import *
    steps=int(sys.argv[1]);start=sys.argv[2] if len(sys.argv)>2 else None
    torch.set_num_threads(5);net=Finder()
    if start:net.load_state_dict(torch.load(start))
    opt=torch.optim.AdamW(net.parameters(),2e-3,weight_decay=1e-4);sch=torch.optim.lr_scheduler.OneCycleLR(opt,4e-3 if not start else 2e-3,total_steps=steps)
    t=time.time();base=int(time.time())
    with ProcessPoolExecutor(5) as ex:
        futs=[ex.submit(make,base+i) for i in range(16)];run=[0,0]
        for i in range(steps):
            X,T,O,M=[torch.from_numpy(z) for z in futs.pop(0).result()];futs.append(ex.submit(make,base+16+i))
            net.train();y=net(X.permute(0,3,1,2).float()/255);p=y[:,0];q=torch.sigmoid(p)
            if i>steps*.4:M=torch.where((T==0)&(M==.8)&(q>.6),torch.zeros_like(M),M)   # probably a real token nobody labelled
            foc=F.binary_cross_entropy_with_logits(p,T,reduction='none')*torch.where(T>0,(1-q)**2*2,q**2)*M
            pos=T.sum().clamp(min=1);reg=(F.smooth_l1_loss(y[:,1:],O,reduction='none').sum(1)*T).sum()/pos
            loss=foc.sum()/pos+reg;opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),5);opt.step();sch.step()
            run[0]+=foc.sum().item()/pos.item();run[1]+=reg.item()
            if i%100==99:print(i+1,'cls %.3f off %.3f  %.0fs'%(run[0]/100,run[1]/100,time.time()-t),flush=True);run=[0,0]
        for f in futs:f.cancel()
    torch.save(net.state_dict(),ROOT/'learn/finder.pt');export(net,(1,3,480,640),str(ROOT/'finder.onnx'))
    n=cv.dnn.readNet(str(ROOT/'finder.onnx'));x=np.random.rand(1,3,480,640).astype('float32');n.setInput(x);a=n.forward()
    for _ in range(3):t0=time.perf_counter();n.setInput(x);n.forward();dt=time.perf_counter()-t0
    print('onnx matches torch',float(np.abs(a-net(torch.from_numpy(x)).detach().numpy()).max()),'ms',round(dt*1000,1))
