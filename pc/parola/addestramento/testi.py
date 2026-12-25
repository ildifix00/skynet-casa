import re,glob,os,random
T=set();H=os.path.expanduser("~")
for f in glob.glob(H+"/skynet/**/*.md",recursive=True)+glob.glob(H+"/skynet-pc/installa-*.js"):
    s=open(f,encoding="utf-8",errors="ignore").read()
    for q in (re.split(r"[.;:\n()]",re.sub(r"`[^`]*`","",s)) if f.endswith("md") else re.findall(r"['\"]([a-zàèéìòù' ]{5,60})['\"]",s)):
        q=re.sub(r"[^A-Za-zÀ-ù' ,]"," ",q).strip();q=re.sub(r"\s+"," ",q)
        if 5<=len(q)<=110 and not re.search(r"sky ?net|scai|skai",q,re.I) and len(re.findall(r"[a-zà-ù]{3,}",q))>=1: T.add(q.lower())
A="scatta scala scaletta scade scarico scavo scaffale scappa scaglia scaldo schiaccia schiena schermo schede scelta sciarpa skai scandalo scambio scampo cabina cabinet caino carino casino caffè capito cantina cane chitarra cammina mai sai hai vai dai stai fai guai netto letto detto petto tetto stretto fretta internet planet magnete stagno stanotte Gaetano Caino Alain Heinz Einstein brain Ukraine Spain online inline design Spike spinat sparite spiega spinge spina scaena scaena scale net neto neanche niente nel negozio nette sonetto minestra finestra maestra".split()
B="che bello,la luce,sul tavolo,domani,di casa,con me,stasera,al negozio,la porta,nel letto,in fretta,niente,per favore,tutti,lo sai".split(",")
random.seed(5)
for a in A:
    T.add(a.lower())
    for b in random.sample(B,4): T.add(f"{a} {b}".lower())
T=sorted(T);random.shuffle(T);open("testi.txt","w",encoding="utf-8").write("\n".join(T));print(len(T),T[:6])
