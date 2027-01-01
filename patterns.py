"""Walking patterns for the field. A pattern file is Python text with one line of data:
    pattern = [(east, north), ...]      # tiles from the middle of the field
Files are read as data and never executed, so patterns from other players are safe to load."""
import ast,math
MIDDLE=(9.,14.)                  # tiles from the east and south edge of Pine Tree Forest
EAST,NORTH=(-5.,7.5),(-12.,9.)    # where the macro can keep track of its position
BUILTIN={
 'Middle loop':[(0,3.5),(2.5,2.5),(3.5,0),(2.5,-2.5),(0,-3.5),(-2.5,-2.5),(-3.5,0),(-2.5,2.5)],
 'Snake':[(-3.5,4),(3.5,4),(3.5,2),(-3.5,2),(-3.5,0),(3.5,0),(3.5,-2),(-3.5,-2),(-3.5,-4),(3.5,-4)],
 'Figure eight':[(round(3.6*math.sin(t*math.pi/8),1),round(4*math.sin(t*math.pi/4)/1.4,1)) for t in range(16)],
 'Spiral':[(round(.27*t*math.cos(t*.7),1),round(.27*t*math.sin(t*.7),1)) for t in range(1,17)],
}
def clean(points):
    """Checks the points and keeps them inside the tracked part of the field."""
    if not isinstance(points,(list,tuple)) or not 2<=len(points)<=2000:raise ValueError('A pattern needs 2 to 2000 points')
    out=[]
    for q in points:
        if not isinstance(q,(list,tuple)) or len(q)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in q):raise ValueError('Each point must be (east, north) in tiles')
        q=(round(min(EAST[1],max(EAST[0],q[0])),1),round(min(NORTH[1],max(NORTH[0],q[1])),1))
        if not out or q!=out[-1]:out.append(q)
    if len(out)<2:raise ValueError('The pattern does not move')
    return out
def simplify(points,slack=.35):
    """Drops points of a drawn line that lie almost on a straight line (Douglas-Peucker)."""
    if len(points)<3:return list(points)
    (ax,ay),(bx,by)=points[0],points[-1];L=math.hypot(bx-ax,by-ay)
    off=[abs((bx-ax)*(ay-y)-(ax-x)*(by-ay))/L if L>.01 else math.hypot(x-ax,y-ay) for x,y in points];i=max(range(len(off)),key=off.__getitem__)
    return simplify(points[:i+1],slack)[:-1]+simplify(points[i:],slack) if off[i]>slack else [points[0],points[-1]]
def to_python(name,points):
    rows=[', '.join(f'({x:g}, {y:g})' for x,y in points[i:i+6]) for i in range(0,len(points),6)]
    return f'# Amber Trail pattern: {" ".join(name.split())}\n# (east, north) in tiles from the middle of the field\npattern = [\n    '+',\n    '.join(rows)+',\n]\n'
def from_python(text):
    try:tree=ast.parse(text)
    except (SyntaxError,ValueError,RecursionError,MemoryError):raise ValueError('This is not a pattern file') from None
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='pattern' for t in n.targets):
            try:return clean(ast.literal_eval(n.value))
            except (SyntaxError,TypeError,RecursionError,OverflowError):raise ValueError('The pattern line must be a plain list of points') from None
    raise ValueError('No "pattern = [...]" line found')
def route(points,gap=1.):
    """Evenly spaced walking targets as (tiles from east edge, tiles from south edge). Open lines are walked back and forth."""
    pts=clean(points);pts=pts+[pts[0]] if math.dist(pts[0],pts[-1])<3 else pts+pts[-2::-1];out=[]
    for a,b in zip(pts,pts[1:]):
        n=max(1,round(math.dist(a,b)/gap));out+=[(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(n)]
    return [(MIDDLE[0]-x,MIDDLE[1]+y) for x,y in out]
