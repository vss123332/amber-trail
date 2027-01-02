"""Back into the game after a disconnect: reads Roblox's own box and says whether pressing Reconnect is right."""
import re
# Codes of connections that simply ended. Everything else stays stopped: pressing Reconnect could push the player off another device, or go against a kick.
AGAIN={'266':'the connection timed out','277':'the connection was lost','278':'the game saw no input for 20 minutes','279':'the connection to the server failed','288':'the server was shut down'}
ELSEWHERE=('264','273')
PAUSES=(3,20,60,120,300,600)          # seconds before each try
MOST=6          # disconnects within an hour: after that something else is wrong
HALF=(260,170)          # the part around the middle of the window that is read, in pixels: the box is 400 by 248 and never scales
def read(im,recognise):
    """(error code or None, where the Reconnect button is or None, all words) from a picture of the whole window."""
    h,w=im.shape[:2];x,y=max(0,w//2-HALF[0]),max(0,h//2-HALF[1]);rows=recognise([im[y:h//2+HALF[1],x:w//2+HALF[0]].repeat(2,0).repeat(2,1)])
    words=' '.join(r[5] for r in rows);code=re.search(r'code\W*(\d{3})\b',words,re.I);at=None
    for r in rows:
        if r[2]/2+y>h//2+40 and (m:=re.search('reconnect',r[5],re.I)):          # the sentence above the button can hold the word as well. "Leave" and "Reconnect" can come as one line: then the word's share of it
            n=max(1,len(r[5]));at=(int(x+(r[1]+(r[3]-r[1])*(m.start()+m.end())/2/n)/2),int(y+(r[2]+r[4])/4))
    if at is None and im[h//2+72:h//2+100,w//2+20:w//2+164].min(2).mean()>200:at=(w//2+92,h//2+86)          # the word was not read, but the white button is where it always is
    return code and code[1],at,words
def refuse(code,at,words):
    """Why not to reconnect, or None."""
    if code in ELSEWHERE or re.search(r'different\s+de|another\s+de|same\s+acc',words,re.I):return 'your account joined from another device'
    if code is None:return 'the reason could not be read'
    if code not in AGAIN:return f'error code {code}, which is not a lost connection'
    return None if at else 'there was no Reconnect button'
