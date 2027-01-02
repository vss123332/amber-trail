"""Pictures and test results for the token book: py makebook.py. Needs data/tok3/named.npz, all3.npz and split3.npz from traintokens.py."""
import json,numpy as np,cv2 as cv
from PIL import Image
import feat,nn,traintokens as T,evaltokens as E
d=np.load('data/tok3/named.npz');Y=T.clean(d['Y']);ok=Y!='U';C,Y,S=d['C'][ok],Y[ok],d['S'][ok]
def nets(f):w=np.load(f);return [{k:w[k][i].astype('float32') for k in 'mu sd a b c d e f'.split()} for i in range(len(w['a']))],w
W,w=nets('data/tok3/split3.npz');cl=[k for k in T.CODE]+['E','MK','N'];assert [T.CODE[k] for k in cl[:-3]]==list(w['names'])
out=np.array([T.held(s) for s in S]);X=feat.feats([c[6:50,6:50].copy() for c in C[out]]);P=sum(nn.run(q,X) for q in W)/len(W);r,k,say,named=E.scores(P,cl,Y[out]);r6=E.scores(P,cl,Y[out],sure=.6)[0];print(r);print(r6['named'],r6['name_right']);y=Y[out];right=np.array(cl)[k]==y
info=dict(test=dict(pictures=int(named.sum()),recordings=len(set(S[out])),name=r['name_right'],sure=r6['name_right'],found=r['found'],wrong=r['wrong']),names={})
A,wa=nets('data/tok3/all3.npz');faces=Image.new('RGB',(44*(len(cl)-3),44));XA=feat.feats([c[6:50,6:50].copy() for c in C]);PA=sum(nn.run(q,XA) for q in A)/len(A)
FACE={'HO': 3484, 'FO': 793, 'HA': 735, 'ME': 2030, 'TL': 1182, 'BL': 2090, 'IN': 1047, 'RB': 3970, 'BB': 4021, 'BX': 3131, 'RX': 2282, 'WX': 3735, 'BS': 3225, 'RS': 3264, 'BP': 3288, 'RP': 4259, 'PM': 3322, 'HM': 2489, 'SC': 550, 'BE': 3423, 'RA': 3452, 'BC': 2653, 'SN': 1049, 'ST': 4538, 'BR': 4554, 'SD': 4604, 'GB': 3639, 'PN': 2739}          # chosen by eye
g=np.random.default_rng(5);back=C[Y=='N'][:50]
for i,c in enumerate(cl[:-3]):
    m=(y==c);q=m&say;info['names'][T.CODE[c]]=[int(m.sum()),round(float(right[q].mean()),2) if q.sum()>=3 else None,int((Y==c).sum())]
    if c in FACE:pic=C[FACE[c]][6:50,6:50]
    else:pic=T.drawn(T.DRAWN.get(c) or T.COIN[c],back,1,g,(140,222,235) if c in T.COIN else None)[0]
    faces.paste(Image.fromarray(pic),(i*44,0))
faces.save('tokenfaces.png');json.dump(info,open('tokeninfo.json','w'));np.savez_compressed('tokens.npz',**{k:wa[k] for k in wa.files});print({k:v for k,v in info['names'].items()})
