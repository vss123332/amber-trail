import json;from pathlib import Path;import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from keys import KEYS
root=Path(__file__).resolve().parent.parent;tracks=json.load(open(root/'learn/tracks.json'))
r=lambda a,b:list(range(a,b+1))
A=r(-7,7)
SEEN={0:r(-2,3)+r(5,7),1:A,2:r(0,7),3:r(0,7),4:A,5:r(-5,5)+[7],6:[-5,-4]+r(-2,1),7:r(-2,5),8:r(-1,5),9:r(-6,5)+[7],11:r(-7,-5)+r(-3,2)+[4,5,7],13:r(-7,-5)+r(-3,7),14:r(-1,7),15:[-5]+r(-3,7),16:A,17:r(0,4),18:r(-1,7),19:[-5]+r(-3,6),20:r(-7,4),21:[-7]+r(-4,4),
22:r(-3,4),23:r(-6,4),24:r(-5,4),25:r(-2,4),26:r(-4,4),27:r(-3,6),28:r(-4,2),29:r(-1,7),30:r(-4,5),31:r(0,6),32:r(-4,4),33:r(-2,6),34:r(-1,7),35:r(-2,7),36:r(-4,0),37:r(0,7),38:A,39:r(0,4),40:r(-7,2),41:r(-6,3),42:r(-1,6),43:r(-5,7),
44:r(-5,6),45:[-7]+r(-5,7),46:r(-5,5),47:r(-4,3),48:r(-4,3)+r(5,7),49:r(-4,4),50:r(-6,7),51:r(-4,3),52:r(-7,4),53:r(-7,4),54:r(-1,4),55:A,56:r(-5,4),57:r(-7,4),58:r(-5,7),59:r(-2,7),60:r(-5,7),61:r(-1,7),62:r(0,7),63:r(-3,7),64:r(-4,4),65:[-6]+r(-4,7),
66:[-6]+r(-4,7),67:r(-1,7),68:r(-4,0),69:r(-4,3),70:r(-5,6),71:r(-5,7),72:r(-2,4),73:r(-6,4),74:r(-7,1),75:A,76:r(-5,6),77:r(-4,7),78:r(0,7),79:r(-2,7),80:r(-7,1),81:r(-1,5),82:r(-5,5),83:r(-7,1),84:r(-7,0),85:[-4,-3]+r(0,5)}
GONE={17:[5,6],26:[6],47:[5,6],52:[6,7],54:[5,6,7]}      # the pop-up after pickup
L={};k=0
def at(n):return L.setdefault(n,dict(yes=[],no=[],skip=[],full=False))
for key,v in KEYS.items():
    at(key)['full']=True;at(key)['no']+=v.get('no',[]);at(key)['skip']+=v.get('skip',[])
    for p in v['yes']:
        t=tracks[k]
        for d in A:
            q=t.get(str(d))
            if not q:continue
            if k in SEEN:
                if d in SEEN[k]:at(q[0])['yes'].append(q[1:])
                elif d in GONE.get(k,[]):at(q[0])['no'].append(q[1:])
                elif d in (min(SEEN[k])-1,max(SEEN[k])+1):at(q[0])['skip'].append(q[1:])
            else:at(q[0])['skip'].append(q[1:])
        k+=1
json.dump(L,open(root/'data/labels.json','w'));print(len(L),'frames',sum(len(v['yes']) for v in L.values()),'real token views',sum(len(v['no']) for v in L.values()),'pop-ups')
