"""Stops that can be collected again after a while: Beesmas and the dispensers. Routes and loot walks follow Natro Macro (GPL-3.0), see importnatro.py."""
import json,time
from pathlib import Path
_r=lambda *q:[['go',k,n] for k,n in q]
def _rows(n,first,deep,side,step,last=True):
    """Up and down in n loops, moving sideways."""
    a,b=first,'S' if first=='W' else 'W';return n*_r((a,deep),(side,step),(b,deep),(side,step))+(_r((a,deep)) if last else [])
# key: (name, seconds until it is back, seconds to wait after E, loot walk)
STOPS={
 'wreath':('Honey Wreath',1800,4,_r(('S',1),('SA',4.5),('A',1))+_rows(3,'W',6,'D',1.25)),
 'stockings':('Stockings',3600,.5,_r(('W',8),('S',2.5),('D',3))+[['jump','D',3]]+_r(('A',9))+[['jump','A',3]]+_r(('D',6))),
 'feast':('Beesmas Feast',5400,3,[['turn',-1]]+_r(('WD',3),('D',1))+_rows(2,'S',5,'A',1.5)),
 'gingerbread':('Gingerbread House',7200,3,[]),
 'snowmachine':('Snow Machine',7200,1,[]),
 'candles':('Candles',14400,4,_r(('W',4),('D',6),('A',10))),
 'samovar':('Samovar',21600,5,_r(('WD',4),('D',1))+_rows(3,'S',6,'A',1.25)),
 'lidart':('Lid Art',28800,5,_r(('WD',3))+_rows(2,'S',4.5,'A',1.25)),
 'gummybeacon':('Gummy Beacon',28800,.5,[]),
 'blueberrydis':('Blueberry Dispenser',14400,.5,[]),
 'royaljellydis':('Royal Jelly Dispenser',79200,10,[]),
 'redboost':('Red Field Booster',2700,1,[]),
}
BOOST=('redboost',)          # has a navigator of its own, booster.py
ITEMS=('blueberrydis','royaljellydis')          # not part of the event
READY=('wreath','gingerbread','candles','blueberrydis')          # routes that arrived in the game; the others still need work
_file=Path(__file__).resolve().parent/'natro.dat.json';_data=None
def route(name):
    global _data
    if _data is None:_data=json.loads(_file.read_text(encoding='utf8'))
    return _data['routes'][name]
def way(key):
    """The route from the hive. On foot where there is one: walked steps are measured, flights are not."""
    r=route('gtc-'+key);r=r.get('any') or r.get('walk') or r['cannon']
    return r
class Diary:
    """When each stop was last collected, kept on disk so a restart does not walk there for nothing."""
    def __init__(s,file):
        s.file=file;s.at={}
        try:s.at={k:float(v) for k,v in json.loads(file.read_text(encoding='utf8')).items() if k in STOPS and 0<float(v)<=time.time()}
        except (OSError,ValueError,AttributeError,TypeError):pass
    def due(s,wanted):now=time.time();return [k for k in STOPS if k in wanted and now-s.at.get(k,0)>=STOPS[k][1]]
    def done(s,key,again=None):
        """Collected, or not possible: with again, it is tried again after that many seconds."""
        s.at[key]=time.time()-(STOPS[key][1]-again if again else 0)
        try:t=s.file.with_suffix('.tmp');t.write_text(json.dumps(s.at),encoding='utf8');t.replace(s.file)
        except OSError:pass
