"""Turns Natro Macro's route files and quest lists (GPL-3.0, github.com/NatroTeam/NatroMacro) into natro.dat.json. The files are read as text and never run.
A route is a list of steps: ramp, cannon, go (keys, tiles), down / up (keys), tap (key, times), wait (seconds), turn (45 degree steps, right is positive)."""
import glob,json,os,re,sys
KEY={'fwdkey':'W','backkey':'S','leftkey':'A','rightkey':'D','rotleft':'left','rotright':'right','zoomout':'zout','zoomin':'zin','rotup':'up','rotdown':'down','sc_e':'E','e':'E','space':'space','sc_space':'space','shift':'shift'}
strip=lambda t:'\n'.join(re.sub(r'(^|\s);.*$','',l).strip() for l in t.lstrip('\ufeff').splitlines())
def sends(text):
    """The key list of a Send line, with variables written as " name "."""
    out=[];text=re.sub(r'"\s*(\w+)\s*"',lambda m:m[1],text.strip().strip('()').strip('"'))
    for k,arg in re.findall(r'\{(\w+)(?:\s+(\w+))?\}',text):
        k=KEY[k.lower()]
        if arg in('down','up'):out.append([arg,k])
        else:out.append(['turn',(1 if k=='right' else -1)*int(arg or 1)] if k in('left','right') else ['tap',k,int(arg or 1)])
    if re.sub(r'\{\w+(?:\s+\w+)?\}','',text).strip():raise ValueError('Send '+text)
    return out
def block(text,i):
    """Text inside the braces that open at or after i, and where they end. Braces inside quotes do not count."""
    i=text.index('{',i);n=0;q=False
    for j in range(i,len(text)):
        c=text[j]
        if c=='"':q=not q
        elif not q:
            n+=(c=='{')-(c=='}')
            if n==0:return text[i+1:j],j+1
    raise ValueError('open block')
def route(text,way,note,home=False):
    """Steps of a route. way: 'walk' or 'cannon', for files that hold both."""
    text=strip(text)
    while m:=re.search(r'if\s*\(?\s*\(?MoveMethod\s*(!?=)\s*"(\w+)"\)?\s*\)?\s*(?=\{)',text,re.I):
        yes,j=block(text,m.end());no='';e=re.match(r'\s*else\s*(?=\{)',text[j:],re.I)
        if e:no,j=block(text,j+e.end())
        text=text[:m.start()]+(yes if (way==m[2].lower())==(m[1]=='=') else no)+text[j:]
    if home:          # the last steps, along the hives, are done by sight
        text=re.split(r'switch\s+HiveSlot|nm_Walk\([^\n]*\n\s*nm_Walk\(35, RightKey\)',text)[0]
        while m:=re.search(r'if\s*\(\s*HiveBees\s*<\s*\d+\s*\)\s*(?=\{)',text):          # the longer way is for players with few bees
            few,j=block(text,m.end());e=re.match(r'\s*else\s*(?=\{)',text[j:]);yes,k=block(text,j+e.end()) if e else ('',j);text=text[:m.start()]+yes+text[k:]
    while m:=re.search(r'switch\s+HiveSlot\s*(?=\{)',text,re.I):          # one way per hive: the one that starts at the ramp works from every hive
        body,j=block(text,m.end());case=[q for q in re.split(r'(?:case\s+[\d,\s]+|default)\s*:',body)[1:] if 'ramp' in q.lower()]
        if not case:raise ValueError('no case for the ramp')
        text=text[:m.start()]+case[0].strip().strip('{}')+text[j:]
    out=[]
    for l in text.splitlines():
        l=l.strip()
        if not l:continue
        for part in ([l] if l.lower().startswith('send') else re.split(r',\s*(?=nm_|Walk|Hyper|Sleep|Send)',l)):
            low=part.lower().strip()
            if low.startswith('nm_gotoramp'):out.append(['ramp'])
            elif low.startswith('nm_gotocannon'):out.append(['cannon'])
            elif m:=re.fullmatch(r'nm_walk\(\s*([\d.]+)\s*((?:,\s*\w+\s*)+)\)',low):out.append(['go',''.join(KEY[k.strip()] for k in m[2].split(',') if k.strip()),float(m[1])])
            elif m:=re.fullmatch(r'walk\(\s*([\d.]+)\s*(?:,\s*\d+)?\)',low):out.append(['go','',float(m[1])])          # keys held since an earlier step
            elif m:=re.fullmatch(r'(?:hypersleep|sleep)[\s(]+(\d+)\s*\)?',low):out.append(['wait',int(m[1])/1000])
            elif low.startswith('send'):out+=sends(re.sub(r'^sendinput|^send','',part.strip(),flags=re.I))
            else:note(part)
    return out
def quests(text):
    """The quest lists: {giver: {quest: [[bar, kind, what], ...]}}."""
    out={};name=dict(PolarBear='Polar Bear',BlackBear='Black Bear',BuckoBee='Bucko Bee',RileyBee='Riley Bee')
    for v,n in name.items():
        a=re.search(rf'^{v}\s*:=\s*Map\(',text,re.M).end();b=re.search(r'^\w+\s*:=|^\w+\(',text[a:],re.M).start()
        body='\n'.join(re.sub(r'\s;.*$','',l) for l in text[a:a+b].splitlines())
        out[n]={q:json.loads(re.sub(r'\s+',' ',x)) for q,x in re.findall(r'"([^"]+)"\s*,\s*(\[\[.*?\]\s*\])',body,re.S)}
    return out
TUNED={          # changed after trials in the game: these take the place of Natro's own
 'gtf-pineapple':{"cannon": [["ramp"], ["cannon"], ["down", "E"], ["wait", 0.1], ["up", "E"], ["down", "A"], ["wait", 1.85], ["tap", "space", 2], ["wait", 1.2], ["up", "A"], ["down", "S"], ["wait", 1.15], ["up", "S"], ["tap", "space", 1], ["turn", 4], ["wait", 2], ["go", "S", 11], ["go", "D", 22]]},
 'wf-rose':{"any": [["at", 29, 17.5], ["go", "WA", 5], ["go", "A", 9], ["go", "W", 41], ["go", "A", 9], ["go", "W", 28], ["go", "A", 8], ["go", "WA", 6], ["go", "S", 9], ["go", "A", 12]]},
 'wf-blueflower':{"any": [["turn", 2], ["go", "D", 24], ["go", "WD", 80]]},
 'gtq-brown':{"walk": [["ramp"], ["go", "SA", 44.75], ["go", "A", 42.5], ["go", "S", 10.5], ["go", "A", 22.5], ["turn", -2], ["go", "W", 40.0], ["go", "S", 1.2], ["go", "D", 15.0]], "cannon": [["ramp"], ["cannon"], ["down", "E"], ["wait", 0.1], ["up", "E"], ["down", "W"], ["down", "A"], ["wait", 1.5], ["tap", "space", 2], ["wait", 8.0], ["up", "W"], ["up", "A"], ["go", "D", 20.0], ["go", "A", 8.0], ["go", "DS", 3.0], ["go", "S", 2.0]]},
 'gtf-rose':{"walk": [["ramp"], ["go", "SA", 67.5], ["turn", 4], ["go", "W", 31.0], ["go", "A", 7.8], ["go", "S", 10.0], ["go", "D", 5.0], ["go", "W", 1.5], ["go", "A", 60.0], ["go", "D", 3.75], ["go", "W", 38.0], ["turn", -4], ["go", "D", 14.0], ["go", "WA", 15.0], ["go", "S", 1.0], ["wait", 0.2], ["go", "D", 16.0], ["go", "W", 49.0], ["turn", 2]], "cannon": [["ramp"], ["cannon"], ["turn", 2], ["down", "E"], ["down", "W"], ["wait", 0.1], ["up", "E"], ["wait", 0.58], ["tap", "space", 2], ["up", "W"], ["wait", 3.05], ["tap", "space", 1], ["wait", 2.0], ["go", "A", 12]]},
 'gtq-polar':{"walk": [["ramp"], ["go", "SA", 67.5], ["turn", 4], ["go", "W", 31.5], ["go", "A", 9.0], ["go", "S", 9.0], ["go", "A", 58.5], ["go", "W", 49.5], ["go", "A", 3.375], ["go", "W", 36.0], ["go", "D", 60.0], ["go", "S", 60.0], ["go", "A", 9.0], ["go", "W", 9.0], ["go", "S", 5.0], ["go", "D", 2.0]], "cannon": [["ramp"], ["cannon"], ["turn", -4], ["wait", 0.1], ["down", "E"], ["wait", 0.1], ["up", "E"], ["down", "W"], ["wait", 0.8], ["up", "W"], ["tap", "space", 2], ["wait", 2.4], ["tap", "space", 1], ["wait", 1.0], ["go", "SA", 7.0], ["go", "AW", 9.0], ["go", "W", 5.0], ["go", "S", 5.0], ["go", "D", 2.0], ["go", "S", 20.0]]},
 'gtf-mountaintop':{"walk": [["ramp"], ["go", "SA", 67.5], ["turn", 4], ["go", "W", 31.0], ["go", "A", 7.8], ["go", "S", 10.0], ["go", "D", 5.0], ["go", "W", 1.5], ["go", "A", 60.0], ["go", "D", 3.75], ["go", "W", 85.0], ["go", "D", 45.0], ["go", "S", 50.0], ["go", "D", 60.0], ["go", "WA", 15.75], ["go", "W", 13.5], ["turn", 4]], "cannon": [["ramp"], ["cannon"], ["down", "E"], ["wait", 0.1], ["up", "E"], ["wait", 3.6]]},
 'wf-pineapple':{"any": [["at", 9.7, 10.5], ["go", "W", 18], ["go", "D", 31.5], ["go", "A", 4], ["go", "S", 10], ["go", "D", 4], ["turn", -4], ["go", "W", 60], ["yellow"], ["down", "E"], ["wait", 0.1], ["up", "E"], ["wait", 3.0], ["go", "W", 34]]},
 'gtq-spirit':{"any": [["ramp"], ["cannon"], ["pad"], ["go", "D", 20], ["spring", "D", 4], ["go", "W", 1], ["go", "D", 5], ["leap", "D", 4], ["go", "D", 2], ["go", "W", 3], ["leap", "W", 6], ["pad"], ["go", "W", 2], ["go", "A", 1.3], ["go", "DW", 12], ["go", "W", 3], ["leap", "W", 5], ["go", "W", 6], ["go", "A", 2], ["go", "D", 6], ["leap", "D", 5], ["go", "W", 2], ["leap", "W", 6], ["go", "W", 12], ["go", "A", 12], ["leap", "A", 5], ["go", "W", 4], ["leap", "W", 6]]},
 'gtf-pepper':{"any": [["ramp"], ["cannon"], ["pad"], ["go", "D", 20], ["spring", "D", 4], ["go", "W", 1], ["go", "D", 5], ["leap", "D", 4], ["go", "D", 2], ["go", "W", 3], ["leap", "W", 6], ["pad"], ["go", "W", 2], ["go", "A", 1.3], ["go", "DW", 12], ["go", "W", 3], ["leap", "W", 5], ["go", "W", 6], ["go", "A", 2], ["go", "D", 6], ["leap", "D", 5], ["go", "W", 2], ["leap", "W", 6], ["go", "W", 12], ["go", "A", 12], ["leap", "A", 5], ["go", "W", 4], ["leap", "W", 6], ["go", "D", 28], ["go", "W", 4], ["leap", "W", 4], ["go", "D", 6], ["go", "W", 8], ["spring", "D", 5], ["go", "D", 4]]},
 'wf-pepper':{"any": [["turn", 2], ["go", "D", 42.0], ["turn", -4], ["go", "W", 45.0], ["go", "A", 50.0], ["go", "W", 49.0], ["turn", 2], ["go", "W", 13.5], ["go", "S", 1.5], ["go", "D", 10.0], ["go", "S", 2.7]]}}
if __name__=='__main__':
    R={};odd={}
    for f in sorted(glob.glob('natro_src/paths_*.ahk')):
        n=os.path.basename(f)[6:-4];t=open(f,encoding='utf-8-sig').read()
        for way in ('walk','cannon'):
            try:R.setdefault(n,{})[way]=route(t,way,lambda p,n=n:odd.setdefault(n,[]).append(p),n.startswith('wf-'))
            except (ValueError,KeyError) as ex:odd.setdefault(n,[]).append(repr(ex))
        if n in R and R[n].get('walk')==R[n].get('cannon'):R[n]={'any':R[n]['walk']}
    R.update(TUNED)
    Q=quests(open('n.ahk',encoding='utf-8-sig').read());json.dump(dict(source='NatroTeam/NatroMacro, GPL-3.0',routes=R,quests=Q),open('natro.dat.json','w'),separators=(',',':'))
    print(len(R),'routes,',len(R)-len(odd),'fully understood');print({g:len(q) for g,q in Q.items()});print(json.dumps({k:sorted(set(v))[:3] for k,v in odd.items()},indent=0)[:3500])
