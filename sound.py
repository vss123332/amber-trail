"""Four short soft sounds, made here so that nothing has to be downloaded or licensed."""
import wave,winsound
import numpy as np
RATE=22050
# name: [(start, seconds, pitch at the start, pitch at the end, loudness)]
NOTES={'click':[(0,.05,1300,900,.5)],
 'field':[(0,.16,660,660,.6),(.09,.26,990,990,.6)],
 'full':[(0,.14,784,784,.6),(.12,.14,988,988,.6),(.24,.34,1175,1175,.65)],
 'done':[(0,.3,1047,1047,.5),(.07,.34,784,784,.5),(.16,.5,523,523,.6)]}
def tones(name,volume):
    out=np.zeros(int(RATE*(max(a+n for a,n,*_ in NOTES[name])+.05)))
    for at,n,lo,hi,loud in NOTES[name]:
        t=np.arange(int(RATE*n))/RATE;turn=2*np.pi*np.cumsum(np.linspace(lo,hi,len(t)))/RATE;soft=np.minimum(1,t/.006)*np.exp(-t*4.5/n)          # a plucked tone with one overtone
        i=int(at*RATE);out[i:i+len(t)]+=loud*soft*(np.sin(turn)+.22*np.sin(2*turn))
    return (np.clip(out*volume*.5,-1,1)*32767).astype('<i2')
class Sounds:
    def __init__(s,home,volume=0):s.home=home/'sounds';s.volume=0;s.set(volume)
    def set(s,volume):s.volume=max(0,min(100,int(volume)))          # 0 is silent
    def play(s,name):
        if not s.volume:return
        f=s.home/f'{name}-{s.volume}.wav'
        try:
            if not f.exists():
                s.home.mkdir(parents=True,exist_ok=True);t=f.with_suffix('.tmp')
                with wave.open(str(t),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(tones(name,s.volume/100).tobytes())
                t.replace(f)
            winsound.PlaySound(str(f),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        except (OSError,RuntimeError):pass          # no sound device: the macro does not need one
