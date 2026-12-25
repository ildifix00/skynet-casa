"""Genera voci sintetiche e ne calcola le caratteristiche, come fa il satellite. Uso: genera.py <parte> <parti>"""
import sys,io,wave,re,numpy as np,random,os
from scipy.signal import resample_poly,fftconvolve
from piper import PiperVoice,SynthesisConfig
from pyopen_wakeword import OpenWakeWordFeatures
k,K=int(sys.argv[1]),int(sys.argv[2]);rng=np.random.default_rng(100+k);random.seed(k)
import onnxruntime as ort
def carica(n): return PiperVoice.load(f"voci/{n}.onnx")
V={n:carica(n) for n in("it_IT-paola-medium","it_IT-riccardo-x_low","it_IT-serena-medium","libri")}
NOMI=["skˈainet","skˈaɪnet","skˈainɛt","skˈaɪnɛt","skainˈɛt","skˈainɛtt","skˈajnet","ʃkˈainet","skˈaɪnətː","skˈainet","skˈainetə","skˈaɪnet"]
CODE=["accendi le luci","che ore sono","spegni la stampante","metti musica","che tempo fa domani","accendi corridoio","quando è la prossima luna piena","chi sei","leggi le notifiche","spegni tutto"]
SIMILI=["internet","il gabinetto","cabinet","scansione","la schiena","skype","sky sport","scaletta","scaricalo","mai detto","sai niente","scarpe nette","chi è nato","stai netto","magnete","un sonetto","skateboard","scherzetto","clarinetto","netto","scatta","sky","planet","fai in fretta","mai nel letto","sai dov'è","scala netta","stagnetto","caminetto","caino","cabina","scaino","hai netflix","il cane","scaldabagno","guardai nel","sciame","ai netturbini","sta in letto","skylab","scai","reinetta","scusa","asciugamano"]
FRASI=["stasera andiamo a cena da mia sorella","internet non funziona chiama il tecnico","guarda che cielo sereno","accendi la televisione per favore","che bella giornata usciamo a fare la spesa","hai visto dove ho messo le chiavi","domani devo svegliarmi presto per il lavoro","il cane vuole uscire apri la porta","mi passi il telecomando","quanto costa questo clarinetto","la scala è nel garage vicino alla caldaia","ho comprato una stampante nuova","sai niente di quello che è successo","non mi ricordo il suo nome","la partita comincia alle nove","mettiti le scarpe che andiamo","scaricami quel file sul computer","ha detto che arriva più tardi","mamma dov'è il mio zaino","la cena è pronta venite a tavola"]
def dici(v,t,fon=False,sp=None):
    c=SynthesisConfig(speaker_id=sp,length_scale=float(rng.uniform(.75,1.35)),noise_scale=float(rng.uniform(.4,1.0)),noise_w_scale=float(rng.uniform(.4,1.1)))
    if fon:
        ph=list(t); ids=v.phonemes_to_ids(ph); a=v.phoneme_ids_to_audio(ids,c); a=a[0] if isinstance(a,tuple) else a
        a=np.asarray(a,dtype=np.float32); a=a/ (abs(a).max()+1e-6)
    else: a=np.concatenate([x.audio_float_array for x in v.synthesize(t,c)])
    r=v.config.sample_rate; f=rng.uniform(.86,1.16) if rng.random()<.7 else 1          # voce più grave o acuta
    a=np.interp(np.arange(0,len(a),r/16000*f),np.arange(len(a)),a)
    e=np.convolve(abs(a),np.ones(160)/160,"same");i=np.where(e>.02*e.max())[0];return a[i[0]:i[-1]+1] if len(i) else a
def scegli():
    if rng.random()<.6: return V["libri"],int(rng.integers(904))
    return V[["it_IT-paola-medium","it_IT-riccardo-x_low","it_IT-serena-medium"][rng.integers(3)]],None
def stanza(x):
    if rng.random()<.75:
        T=rng.uniform(.12,.6);n=int(16000*T);h=rng.normal(0,1,n)*np.exp(-6.9*np.arange(n)/n)*rng.uniform(.02,.12);h[0]=1;x=fftconvolve(x,h)[:len(x)]
    X=np.fft.rfft(x);fr=np.fft.rfftfreq(len(x),1/16000);X*=np.interp(fr,[0,150,1000,4000,8000],10**(rng.uniform(-6,6,5)/20));return np.fft.irfft(X,len(x))
def rumore(n):
    W=np.fft.rfft(rng.normal(0,1,n));f=np.maximum(np.fft.rfftfreq(n,1/16000),30);y=np.fft.irfft(W*f**(-rng.uniform(0,1)),n);return y/y.std()
def feat(x):
    f=OpenWakeWordFeatures.from_builtin();b=np.clip(x,-32768,32767).astype("<i2").tobytes();o=[]
    for i in range(0,len(b)-2047,2048):
        for e in f.process_streaming(b[i:i+2048]): o.append((i//2+1024,e[0,0].copy()))
    return o
def finestre(x,fine=None):
    """fine=None: tutte negative. Altrimenti le finestre che finiscono da 0 a 320 ms dopo la parola (il calcolo ha un piccolo ritardo)."""
    o=feat(x);E=[];T=[]
    for t,e in o:
        for r in e: E.append(r);T.append(t)
    E=np.array(E,dtype=np.float32);w=[(T[i],E[i-15:i+1]) for i in range(15,len(E))]
    return [a for t,a in w if (fine is None or fine+400<=t<=fine+6000)]
def volume(x): return x/ (abs(x).max()+1e-6)*10**rng.uniform(np.log10(400),np.log10(20000))
P,Nn,TP,TN=[],[],[],[]
nP,nN=4000//K+1,4000//K+1
for i in range(nP):
    prova=i%8==0; v,sp=scegli()
    if v is V["libri"]: sp=int(rng.integers(800,904) if prova else rng.integers(0,800))      # parlanti di prova mai visti in addestramento
    a=dici(v,NOMI[rng.integers(len(NOMI))],True,sp);pre=np.zeros(int(16000*rng.uniform(2.3,3)));x=np.concatenate([pre,a]);fine=len(x)
    q=[x,np.zeros(int(16000*rng.uniform(.02,.5)))]
    if rng.random()<.5: q.append(dici(v,CODE[rng.integers(len(CODE))],False,sp)*rng.uniform(.6,1))
    q.append(np.zeros(9000));x=volume(stanza(np.concatenate(q)));x=x+rumore(len(x))*rng.uniform(20,160)
    w=finestre(x,fine)
    if len(w)<2: continue
    (TP if prova else P).append(np.array([w[int(j)] for j in np.linspace(0,len(w)-1,5)]))
for i in range(nN):
    prova=i%8==0;v,sp=scegli()
    if v is V["libri"]: sp=int(rng.integers(800,904) if prova else rng.integers(0,800))
    t=[SIMILI,FRASI][int(rng.random()<.4)];t=t[rng.integers(len(t))]
    x=np.concatenate([np.zeros(int(16000*rng.uniform(2.2,2.8))),dici(v,t,False,sp),np.zeros(6000)]);x=volume(stanza(x));x=x+rumore(len(x))*rng.uniform(20,160)
    w=finestre(x);(TN if prova else Nn).append(np.array(w[::2] if not prova else w))
np.savez(f"parti/{k}.npz",P=np.array(P),TP=np.array(TP),N=np.concatenate(Nn),TN=np.concatenate(TN),TNi=np.concatenate([[j]*len(w) for j,w in enumerate(TN)]))
print(k,"positivi",len(P),len(TP),"negativi",sum(map(len,Nn)),flush=True)
