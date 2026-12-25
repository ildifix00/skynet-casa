import sys,copy
K=int(sys.argv[1]);DP,DI,RU,WD,MIX=[(.3,.2,.5,.02,0),(.5,.3,.8,.05,0),(.3,.2,.8,.05,.3),(.5,.4,1.2,.1,.3)][K]
import numpy as np,torch,glob,os,shutil,tflite
from torch import nn
torch.manual_seed(1);rng=np.random.default_rng(1);torch.set_num_threads(4)
D=[np.load(f) for f in sorted(glob.glob("parti/*.npz"))]
P=np.concatenate([d["P"] for d in D]);TP=np.concatenate([d["TP"] for d in D]);TN=np.concatenate([d["TN"] for d in D])
k=0;TNi=[]
for d in D: TNi.append(d["TNi"]+k);k=TNi[-1].max()+1
TNi=np.concatenate(TNi)
D2=[np.load(f) for f in sorted(glob.glob("parti2/*.npz"))];N=np.load("N16.npy",mmap_mode="r");F=np.concatenate([d["TN"] for d in D2]);Ft=[];Fi=[]
for d in D2: Fi.append(d["TNi"]+len(Ft));Ft+=list(d["t"])
Fi=np.concatenate(Fi);print("positivi",P.shape,"prova",TP.shape,"simili",N.shape,"prova",TN.shape,k)
A=np.memmap("acav.part",dtype="<f2",mode="r",offset=128,shape=((os.path.getsize("acav.part")-128)//3072,16,96))
val=np.load("val.npy",mmap_mode="r");print("acav",len(A),"val",val.shape)
cut=int(len(val)*.4);vtr=np.array(val[:cut]);vte=np.array(val[cut:])
def fin(v): return np.lib.stride_tricks.sliding_window_view(v,16,axis=0).transpose(0,2,1)
W,Z=fin(vtr),fin(vte);ore=len(Z)*.08/3600
class R(nn.Module):
    def __init__(s): super().__init__();s.f=nn.Sequential(nn.Flatten(),nn.Linear(1536,32),nn.LayerNorm(32),nn.ReLU(),nn.Linear(32,32),nn.LayerNorm(32),nn.ReLU(),nn.Linear(32,1));s.d=nn.Dropout(DP);s.std=None
    def forward(s,x):
        h=s.f[0](x)
        for i,l in enumerate(s.f[1:],1): h=l(h) if i not in(3,6) else s.d(l(h))
        return h[:,0]
def punti(m,X,b=20000):
    m.eval()
    with torch.no_grad(): return np.concatenate([torch.sigmoid(m(torch.from_numpy(np.array(X[i:i+b],dtype=np.float32)))).numpy() for i in range(0,len(X),b)])
def eventi(p,s):                                       # falsi allarmi distinti: almeno 2 s l'uno dall'altro
    i=np.where(p>s)[0];return 0 if not len(i) else 1+int((np.diff(i)>25).sum())
m=R();o=torch.optim.AdamW(m.parameters(),1e-3,weight_decay=WD);PP=P.reshape(-1,16,96).astype(np.float32);PASSI=11000;STD=torch.from_numpy(np.asarray(PP[:4000],np.float32)).std((0,1));media=None;duri=np.zeros((0,16,96),np.float32)
for t in range(PASSI):
    if t and t%2000==0 and t<PASSI*.6:                           # i negativi che oggi sbaglia di più tornano in addestramento
        i=rng.integers(0,len(A)-150000);X=A[i:i+150000];q=punti(m,X);h=np.argsort(-q)[:3000];w=punti(m,W);g=np.argsort(-w)[:1500];qn=punti(m,N);DN=np.array(N[np.sort(np.argsort(-qn)[:15000])],np.float32);0 and print("  simili sopra 0.5:",int((qn>.5).sum()),"su",len(N));duri=np.concatenate([duri,np.array(X[np.sort(h)],np.float32),np.array(W[np.sort(g)],np.float32)]);print(t,"peggiori",q[h[0]].round(2),w[g[0]].round(2),flush=True) if 0 else None
    for g in o.param_groups: g["lr"]=1e-3*min(1,(t+1)/300)*(.5+.5*np.cos(np.pi*t/PASSI))+1e-6
    i=int(rng.integers(0,len(A)-1024));c=[PP[rng.integers(0,len(PP),192)],N[rng.integers(0,len(N),256)],A[i:i+768],W[rng.integers(0,len(W),192)]]
    if len(duri): c+=[duri[rng.integers(0,len(duri),256)],DN[rng.integers(0,len(DN),384)]]
    X=torch.from_numpy(np.concatenate([np.asarray(x,np.float32) for x in c]));X=X+torch.randn_like(X)*STD*RU*torch.rand(len(X),1,1);X=X*(torch.rand(len(X),16,1)>DI*.3)*(torch.rand(len(X),1,96)>DI*.5);y=torch.zeros(len(X));y[:192]=1
    if MIX:
        j=torch.randint(192,len(X),(len(X),));a=(torch.rand(len(X))<MIX)*torch.rand(len(X))*.4;a[:192]*=.5;X=X*(1-a)[:,None,None]+X[j]*a[:,None,None]
    pw=1+3*t/PASSI;w=torch.full((len(X),),float(pw));w[:192]=2.5
    m.train();l=(nn.functional.binary_cross_entropy_with_logits(m(X),y*.98+.01*(1-y),reduction="none")*w).mean();o.zero_grad();l.backward();o.step()
    if t>=PASSI*.6:
        with torch.no_grad():
            if media is None: media={k:v.clone() for k,v in m.state_dict().items()}
            else:
                for k_,v in m.state_dict().items(): media[k_].lerp_(v,.002)
m.load_state_dict(media)
m.eval();a=punti(m,TP.reshape(-1,16,96)).reshape(len(TP),-1).max(1);n=punti(m,TN);z=punti(m,Z)
f=punti(m,F);print("frasi italiane mai viste",len(Ft));print("ore di audio di confronto",round(ore,1))
for s in(.1,.2,.3,.5,.7,.8,.9,.95): print("soglia",s,"riconosciute",round(100*(a>s).mean(),1),"% | frasi simili che ingannano",round(100*len(set(TNi[n>s]))/k,1),"% | frasi comuni",round(100*len(set(Fi[f>s]))/len(Ft),1),"% | falsi/ora",round(eventi(z,s)/ore,2))
ing=sorted({(Ft[i]) for i in set(Fi[f>.8])});np.savez(f"ris{K}.npz",a=a,n=n,f=f,z=z)
# riscrive i pesi dentro il file originale, che ha la stessa forma
b=bytearray(open(os.path.expanduser("~/skynet-pc/parola/skynet.tflite"),"rb").read());M=tflite.Model.GetRootAs(b,0);g=M.Subgraphs(0);L=m.f
def metti(idx,v):
    B=M.Buffers(g.Tensors(idx).Buffer());v=v.detach().numpy().astype("<f4");d=B.DataAsNumpy();old=d.tobytes();p=bytes(b).find(old);assert len(old)==v.nbytes and p>=0 and bytes(b).count(old)==1,(idx,len(old),v.nbytes,g.Tensors(idx).ShapeAsNumpy());b[p:p+len(old)]=v.tobytes()
metti(11,L[1].weight);metti(4,L[1].bias);metti(5,L[2].weight);metti(6,L[2].bias);metti(12,L[4].weight);metti(7,L[4].bias);metti(8,L[5].weight);metti(9,L[5].bias);metti(13,L[7].weight);metti(10,L[7].bias)
open(f"skynet-v{K}.tflite","wb").write(b)
from pyopen_wakeword import OpenWakeWord
w=OpenWakeWord.from_model(f"skynet-v{K}.tflite");e=[]
for X in list(TP[:6,2])+list(TN[:6]):
    w.reset() if hasattr(w,"reset") else None
    q=[float(x) for r in X for x in w.process_streaming(r[None,None,None,:])];e.append(abs(q[-1]-punti(m,X[None])[0]))
print("scarto file/rete",max(e));torch.save(m.state_dict(),f"rete{K}.pt")
