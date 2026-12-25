import sys
src=open("genera.py",encoding="utf-8").read();exec(src[:src.index("P,Nn,TP,TN=")])
rng=np.random.default_rng(900+k);T=open("testi.txt",encoding="utf-8").read().split("\n");tr=[t for i,t in enumerate(T) if i%6];te=[t for i,t in enumerate(T) if not i%6];Nn=[];TN=[];tt=[]
for i in range(6000//K):
    prova=i%6==0;v,sp=scegli()
    if rng.random()<.45: v,sp=V[["it_IT-paola-medium","it_IT-riccardo-x_low","it_IT-serena-medium"][rng.integers(3)]],None
    if sp is not None: sp=int(rng.integers(800,904) if prova else rng.integers(0,800))
    L=te if prova else tr;t=L[rng.integers(len(L))]
    x=np.concatenate([np.zeros(int(16000*rng.uniform(1.6,2.4))),dici(v,t,False,sp),np.zeros(5000)]);x=volume(stanza(x));x=x+rumore(len(x))*rng.uniform(20,160);w=np.array(finestre(x))
    if prova: TN.append(w);tt.append(t)
    else: Nn.append(w)
np.savez(f"parti2/{k}.npz",N=np.concatenate(Nn),TN=np.concatenate(TN),TNi=np.concatenate([[j]*len(w) for j,w in enumerate(TN)]),t=np.array(tt));print(k,len(Nn),len(TN),flush=True)
