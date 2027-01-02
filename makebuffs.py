"""Builds buffs.npz from icons cut out of recordings: groups by number, looked through by eye."""
import pickle,sys,numpy as np
T,_,P=pickle.load(open(sys.argv[1]+'/tiles.pkl','rb'));G=pickle.load(open(sys.argv[1]+'/G.pkl','rb'))
np.savez('buffs.npz',names=['x'],look=np.zeros((1,1083),'float32'),base=np.zeros((1,3)),ground=np.ones((1,19,19),bool))
import buffs
W=[('Haste',(7,19,20)),('Melody',(8,)),('Focus',(11,)),('Blue Boost',(12,21)),('Red Boost',(15,)),('Baby Love',(14,)),('Bomb Combo',(13,)),('Pollen Mark',(33,)),('Honey Mark',(39,)),('Balloon',(5,)),('Snowflake',(10,)),('gift',(0,)),('tabby',(1,)),('flask',(2,)),('fork',(3,)),('clock',(4,)),('chick',(9,)),('bear',(16,)),('bulb',(17,)),('petal',(45,))]
names=[];look=[];base=[];ground=[]
def add(n,t):
    v=np.mean([buffs.sharp(q[...,::-1]) for q in t],0);names.append(n);look.append(v/np.linalg.norm(v));b=t[...,::-1][:,17:19][:,:,(1,2,16,17)].reshape(-1,3);c=np.median(b,0);base.append(c);near=np.abs(t[...,::-1].astype(int)-c).sum(3)<70;ground.append(near.mean(0)>.12)
for n,g in W:add(n,np.concatenate([T[G[k]] for k in g]))
b=T[G[6]].astype(int);red=b[:,6:13,5:9].mean((1,2));red=red[:,2]>red[:,0];add('Red Bomb Sync',T[G[6]][red]);add('Blue Bomb Sync',T[G[6]][~red])
np.savez('buffs.npz',names=names,look=np.array(look,'float32'),base=np.array(base),ground=np.array(ground));print([(n,g.any(1).sum()) for n,g in zip(names,ground)])
