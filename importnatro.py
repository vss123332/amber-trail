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
def route(text,way,note):
    """Steps of a route. way: 'walk' or 'cannon', for files that hold both."""
    text=strip(text)
    while m:=re.search(r'if\s*\(?\s*\(?MoveMethod\s*(!?=)\s*"(\w+)"\)?\s*\)?\s*(?=\{)',text,re.I):
        yes,j=block(text,m.end());no='';e=re.match(r'\s*else\s*(?=\{)',text[j:],re.I)
        if e:no,j=block(text,j+e.end())
        text=text[:m.start()]+(yes if (way==m[2].lower())==(m[1]=='=') else no)+text[j:]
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
if __name__=='__main__':
    R={};odd={}
    for f in sorted(glob.glob('natro_src/paths_*.ahk')):
        n=os.path.basename(f)[6:-4];t=open(f,encoding='utf-8-sig').read()
        for way in ('walk','cannon'):
            try:R.setdefault(n,{})[way]=route(t,way,lambda p,n=n:odd.setdefault(n,[]).append(p))
            except (ValueError,KeyError) as ex:odd.setdefault(n,[]).append(repr(ex))
        if n in R and R[n].get('walk')==R[n].get('cannon'):R[n]={'any':R[n]['walk']}
    Q=quests(open('n.ahk',encoding='utf-8-sig').read());json.dump(dict(source='NatroTeam/NatroMacro, GPL-3.0',routes=R,quests=Q),open('natro.dat.json','w'),separators=(',',':'))
    print(len(R),'routes,',len(R)-len(odd),'fully understood');print({g:len(q) for g,q in Q.items()});print(json.dumps({k:sorted(set(v))[:3] for k,v in odd.items()},indent=0)[:3500])
