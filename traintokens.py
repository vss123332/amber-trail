"""Trains the names of tokens: real cut-outs named by eye (data/tok3/named.npz) plus drawn coins for those that are rare. Recordings are split: a quarter is never trained on."""
import glob,sys
import cv2 as cv,numpy as np
from PIL import Image
import feat,nn
CODE=dict(HO='Honey',FO='Focus',HA='Haste',ME='Melody',TL='Token Link',BL='Baby Love',IN='Inspire',RB='Red Boost',BB='Blue Boost',WB='White Boost',BX='Blue Bomb',RX='Red Bomb',WX='Buzz Bomb',BS='Blue Bomb Sync',RS='Red Bomb Sync',BP='Blue Pulse',RP='Red Pulse',PM='Pollen Mark',HM='Honey Mark',SC='Scratch',BE='Beamstorm',RA='Rage',IM='Impale',SF='Summon Frog',BN='Inflate Balloon',BC='Beesmas Cheer',SN='Snowflake',ST='Strawberry',BR='Blueberry',SD='Sunflower Seed',GB='Gingerbread',PN='Pineapple')
DRAWN=dict(HO='Honey_Token',FO='Focus_Token',HA='Haste_Token',ME='Melody_Token_Repicture',TL='Token_Link_Token',BL='Baby_Love_Token',IN='Inspire_Token',RB='Red_Boost_Token',WB='White_Boost_Token',SC='Scratch_Token',BE='Beamstorm_Token',RA='Rage_Token',IM='Impale_Token',SF='Summon_Frog_Token',BN='Inflate_Balloon_Token',BC='Beesmas_Cheer_Token',BS='Blue_Bomb_Sync_Token')
COIN=dict(PN='Pineapple',ST='Strawberry',BR='Blueberry',SD='Sunflower_Seed')          # items lie on a coin with a light blue rim
def drawn(name,backs,n,g,rim=None):
    """Coins with this picture on them, tilted and turned, on real ground."""
    im=np.array(Image.open(f'icons/{name}.webp').convert('RGBA').resize((64,64),Image.LANCZOS)).astype('float32')
    if rim is not None:          # items lie on a coin with a light blue rim
        disc=np.zeros((64,64,4),'float32');cv.circle(disc,(32,32),31,(*rim,255),-1,cv.LINE_AA);q=cv.resize(im,(50,50));a=q[...,3:]/255;disc[7:57,7:57,:3]=disc[7:57,7:57,:3]*(1-a)+q[...,:3]*a;im=disc
    a=im[...,3]>128;ring=a&~cv.erode(a.astype('uint8'),np.ones((5,5))).astype(bool);edge=np.median(im[...,:3][ring],0)*.8;out=[]
    for _ in range(n):
        s=im.copy()
        if g.random()<.5:s=s[:,::-1]
        size=g.uniform(30,40)/64;squash=g.uniform(.42,1.);turn,lie=g.uniform(0,360),g.uniform(0,2*np.pi)
        R=cv.getRotationMatrix2D((0,0),turn,1)[:,:2];u=np.array([np.cos(lie),np.sin(lie)]);S=np.eye(2)-(1-squash)*np.outer(u,u);M=size*S@R;c=np.array([22,22])+g.normal(0,1.6,2);thick=u*g.choice([-1,1])*np.sqrt(1-squash**2)*6
        back=backs[g.integers(len(backs))][6:50,6:50].astype('float32')
        for k in np.linspace(1,0,7):
            A=np.c_[M,c+thick*k-M@[32,32]].astype('float32');w=cv.warpAffine(s,A,(44,44),flags=cv.INTER_AREA);al=w[...,3:]/255;col=w[...,:3]/np.maximum(al,.02) if k==0 else edge;back=back*(1-al)+np.clip(col,0,255)*al
        back=cv.GaussianBlur(back,(0,0),g.uniform(.3,.9));out.append(np.clip(back*g.uniform(.6,1.15)+g.normal(0,4,back.shape),0,255).astype('uint8'))
    return out
def turned(c,n,g):
    out=[]
    for _ in range(n):
        M=cv.getRotationMatrix2D((27.5,27.5),g.uniform(0,360),g.uniform(.88,1.12));M[:,2]+=g.normal(0,1.2,2);q=cv.warpAffine(c,M,(56,56),borderMode=cv.BORDER_REFLECT)[6:50,6:50]
        if g.random()<.5:q=q[:,::-1]
        out.append(np.clip(q*g.uniform(.62,1.15)+g.uniform(-8,8),0,255).astype('uint8'))
    return out
def held(session):
    """Whether a recording is kept for the test only."""
    import zlib;return zlib.crc32(session.encode())%4==0
def sets(C,Y,g,per=340,syn=170):
    """Training pictures: about the same number for every name."""
    classes=[k for k in CODE]+['E','MK','N'];X=[];T=[];back=C[np.isin(Y,['N'])];back=back[g.permutation(len(back))[:400]]
    for i,k in enumerate(classes):
        r=C[Y==k];want=per*(18 if k=='N' else 2 if k in('E','MK') else 1);q=[]
        if len(r):
            n=int(np.ceil(want/len(r)));n=min(n,40)
            for c in r[g.permutation(len(r))]:
                q+=[c[6:50,6:50]]+turned(c,n,g)
                if len(q)>=want*1.3:break
        if k in DRAWN:q+=drawn(DRAWN[k],back,syn,g)
        if k in COIN:q+=drawn(COIN[k],back,syn,g,(140,222,235))
        X+=q;T+=[i]*len(q)
    return classes,X,np.array(T)
def clean(Y):return np.where(Y=='BU','WX',np.where(Y=='RO','RX',np.where(Y=='IT','E',Y)))          # IT: items nobody could name
if __name__=='__main__':
    # py traintokens.py all tokens.npz, or py traintokens.py split <file> without the recordings of the test
    d=np.load('data/tok3/named.npz');C,Y,S=d['C'],clean(d['Y']),d['S'];ok=Y!='U'
    if sys.argv[1]=='split':ok&=~np.array([held(s) for s in S])
    cl,X,y=sets(C[ok],Y[ok],np.random.default_rng(3),420,200);X=feat.feats(X);W=[nn.fit(X,y,len(cl),h=(160,80),epochs=18,seed=s) for s in range(3)];tok=cl[:-3]
    np.savez_compressed(sys.argv[2],names=[CODE[k] for k in tok],real=[int((Y[ok]==k).sum()) for k in tok],**{k:np.array([w[k] for w in W]).astype('float16' if k not in('mu','sd') else 'float32') for k in W[0]});print(len(X),cl)
