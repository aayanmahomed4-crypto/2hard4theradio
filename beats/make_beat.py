import numpy as np, wave, sys
SR=44100; BPM=143; BEAT=60/BPM; BAR=4*BEAT; STEP=BEAT/4
rng=np.random.default_rng(7)
def midi(n): return 440*2**((n-69)/12)
def fftfilt(x, lo=None, hi=None):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/SR); g=np.ones_like(f)
    if hi: g*=1/np.sqrt(1+(f/hi)**4)
    if lo: g*=1/np.sqrt(1+(lo/np.maximum(f,1e-3))**4)
    return np.fft.irfft(X*g, len(x))
def reverb(x, secs=2.5, mix=0.3):
    n=int(secs*SR); t=np.arange(n)/SR
    ir=rng.standard_normal(n)*np.exp(-t*3/secs); ir=fftfilt(ir,lo=200,hi=6000); ir/=np.sqrt((ir**2).sum())
    L=len(x)+n; y=np.fft.irfft(np.fft.rfft(x,L)*np.fft.rfft(ir,L),L)[:len(x)]
    return x*(1-mix)+y*mix
# arrangement: sections in bars
sections=[('intro',8),('full',24),('break',4),('full',24),('break',4),('full',24),('outro',4)]
total_bars=sum(b for _,b in sections); N=int((total_bars*BAR+3)*SR)
drums=np.zeros(N); bass=np.zeros(N); pad=np.zeros(N); bell=np.zeros(N)
def add(buf, sig, t):
    i=int(t*SR); j=min(N,i+len(sig)); buf[i:j]+=sig[:j-i]
# sounds
def kick():
    t=np.arange(int(.18*SR))/SR; f=50+110*np.exp(-t*40)
    return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*18)
def clap():
    t=np.arange(int(.35*SR))/SR; n=fftfilt(rng.standard_normal(len(t)),lo=900,hi=7000)
    env=np.exp(-t*14)
    for d in (0,.012,.024): env+= (t>=d)*np.exp(-(t-d)*90)*(t>=d)*.6
    body=np.sin(2*np.pi*190*t)*np.exp(-t*30)*.5
    return (n/np.abs(n).max()*env+body)*.8
def hat(dec=60, amp=.35):
    t=np.arange(int(.08*SR))/SR; n=fftfilt(rng.standard_normal(len(t)),lo=7000)
    return n/np.abs(n).max()*np.exp(-t*dec)*amp
def b808(notes, dur):
    # notes: list of (time_offset, midi) glides within one hit
    t=np.arange(int(dur*SR))/SR; f=np.full(len(t), midi(notes[0][1]))
    for k in range(1,len(notes)):
        t0=notes[k][0]; f0=midi(notes[k-1][1]); f1=midi(notes[k][1])
        m=t>=t0; f[m]=f1+(f0-f1)*np.exp(-(t[m]-t0)*35)
    ph=2*np.pi*np.cumsum(f)/SR; s=np.sin(ph)
    env=np.minimum(1,t/.004)*np.exp(-t*1.1); env*=np.minimum(1,(dur-t)/.03)
    click=np.sin(2*np.pi*np.cumsum(60+140*np.exp(-t*60))/SR)*np.exp(-t*30)*.5
    return np.tanh(2.2*(s*env+click))*.75
def padchord(ms, dur):
    t=np.arange(int(dur*SR))/SR; s=np.zeros(len(t))
    for m in ms:
        for det in (-.12,0,.12):
            fr=midi(m+det); s+=2*((t*fr+rng.random())%1)-1
    s=fftfilt(s,lo=150,hi=1400)
    env=np.minimum(1,t/.6)*np.minimum(1,(dur-t)/.5)
    return s/len(ms)/3*env*.5
def bellnote(m, dur=1.6):
    t=np.arange(int(dur*SR))/SR; f=midi(m)
    s=np.sin(2*np.pi*f*t)+.4*np.sin(2*np.pi*2.76*f*t)*np.exp(-t*6)+.2*np.sin(2*np.pi*5.4*f*t)*np.exp(-t*12)
    return s*np.exp(-t*2.2)*np.minimum(1,t/.003)*.28
K,C=kick(),clap()
# progression (C minor, original): Cm, Ab, Fm, G  — one chord per bar
chords=[[60,63,67],[56,60,63],[53,56,60],[55,59,62]]
roots=[36,32,29,31]
# bell motif per 4 bars: (bar, step, midi)
motif=[(0,0,75),(0,6,74),(0,10,72),(1,0,72),(1,6,70),(2,0,68),(2,8,67),(2,12,68),(3,0,67),(3,10,71)]
# 808 pattern per bar: list of (step, length_steps, [(offset_steps, interval)])
bass_pat=[(0,6,[(0,0)]),(6,4,[(0,0),(2,12)]),(10,6,[(0,0)])]
kick_steps=[0,6,10]; 
t=0.0; bar_idx=0
for name,nb in sections:
    for b in range(nb):
        ci=bar_idx%4; bt=t+b*BAR
        if name!='outro' or b<2: add(pad, padchord(chords[ci], BAR+.4), bt)
        for (bb,st,m) in motif:
            if bb==ci and name in('intro','full','break'): add(bell, bellnote(m), bt+st*STEP)
        if name=='full':
            for st in kick_steps: add(drums, K*.9, bt+st*STEP)
            add(drums, C, bt+8*STEP)
            if ci==3: add(drums, C*.5, bt+15*STEP)
            # hats: 8ths, with 16th/triplet rolls on bars 2 and 4 of the loop
            for st in range(0,16,2): add(drums, hat(amp=.32 if st%4==0 else .22), bt+st*STEP)
            if ci in (1,3):
                for k in range(6): add(drums, hat(dec=90,amp=.18+.02*k), bt+12*STEP+k*(2*STEP/3)*1.0)
            for (st,ln,gl) in bass_pat:
                notes=[(o*STEP, roots[ci]+iv) for o,iv in gl]
                add(bass, b808(notes, ln*STEP), bt+st*STEP)
        if name=='intro' and b>=4:
            for st in range(0,16,4): add(drums, hat(amp=.15), bt+st*STEP)
        bar_idx+=1
    t+=nb*BAR
pad=reverb(pad,3,.35); bell=reverb(bell,2.5,.4); drums=reverb(drums,1.2,.08)
mix=drums*1.0+bass*1.0+pad*.55+bell*.6
mix=mix[:int((t+2.5)*SR)]
fade=int(2.5*SR); mix[-fade:]*=np.linspace(1,0,fade)
mix=np.tanh(mix*1.1); mix/=np.abs(mix).max()/0.95
pcm=(mix*32767).astype(np.int16)
with wave.open(sys.argv[1],'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("seconds", len(mix)/SR)
