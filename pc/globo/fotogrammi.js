// Ricava dal globo nuovo (presenza.js) i fotogrammi del globo sul desktop (fotogrammi.png). Si rilancia solo se cambia presenza.js. I fotogrammi del globo precedente sono in vecchio/.
const http=require('http'),fs=require('fs'),os=require('os'),path=require('path'),{execFile}=require('child_process');
const W=['../schermo/web','../prova-presenza/web'].map(d=>path.join(__dirname,d)).find(d=>fs.existsSync(path.join(d,'presenza.js')));
// Uso: node fotogrammi.js [umore]; senza umore fa "serena" (fotogrammi.png), gli altri vanno in fotogrammi-<umore>.png.
const UMORE=/^(felice|curiosa|infastidita|spaventata|triste|assonnata)$/.test(process.argv[2])?process.argv[2]:'serena',USCITA=UMORE=='serena'?'fotogrammi.png':'fotogrammi-'+UMORE+'.png';
const N=120,X=20,L=132,COL=12,K=4,LATO=640,FILI=.45,LUCE=1.5;   // K: quanto è più grande il disegno prima di rimpicciolirlo; LATO: più è piccolo, più il globo riempie il riquadro
const PAG=`<body style="margin:0;background:#000"><canvas id=c style="width:${LATO}px;height:${LATO}px"></canvas><script>
let T=0,cb=null;performance.now=()=>T;window.requestAnimationFrame=f=>{cb=f}</script><script src="/presenza.js"></script><script>
const p=Presenza(c),g=c.getContext('webgl2'),L=${L},K=${K},S=L*K,M=(${LATO}-S)/2;p.fili=${FILI};p.umore='${UMORE}';const passo=()=>{T+=1000/30;const f=cb;f(T)};
setTimeout(()=>{for(let i=0;i<100;i++)passo();const F=[],b=new Uint8Array(S*S*4);
for(let i=0;i<${N + X};i++){passo();passo();g.readPixels(M,M,S,S,g.RGBA,g.UNSIGNED_BYTE,b);const o=new Float32Array(L*L*3);
for(let y=0;y<S;y++)for(let x=0;x<S;x++){const q=(y*S+x)*4,d=((L-1-(y/K|0))*L+(x/K|0))*3;for(let k=0;k<3;k++)o[d+k]+=b[q+k]/K/K}F.push(o)}
const a=document.createElement('canvas');a.width=${COL * L};a.height=${N / COL * L};const q=a.getContext('2d');
for(let i=0;i<${N};i++){const m=q.createImageData(L,L),u=i<${X}?i/${X}:1;for(let j=0;j<L*L;j++){
const r=Math.hypot(j%L-65.5,(j/L|0)-65.5),bordo=Math.max(0,Math.min(1,(65-r)/9)),v=[0,1,2].map(k=>Math.min(255,(F[i][j*3+k]*u+(u<1?F[i+${N}][j*3+k]*(1-u):0))*${LUCE}*bordo)),x=Math.max(...v);
if(x>0)for(let k=0;k<3;k++)m.data[j*4+k]=v[k]/x*255;m.data[j*4+3]=x}                    // solo luce: la trasparenza è la luminosità
q.putImageData(m,i%${COL}*L,Math.floor(i/${COL})*L)}
fetch('/salva',{method:'POST',body:a.toDataURL('image/png')})},300)</script>`;
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'globo-'));let p;
const s=http.createServer((r,o)=>{if(r.url=='/salva'){let b='';r.on('data',d=>b+=d).on('end',()=>{fs.writeFileSync(path.join(__dirname,USCITA),Buffer.from(b.split(',')[1],'base64'));console.log('fotogrammi pronti',UMORE);o.end();p.kill();setTimeout(()=>{try{fs.rmSync(tmp,{recursive:true,force:true})}catch{}process.exit(0)},1500)});return}
if(r.url=='/'){o.setHeader('Content-Type','text/html; charset=utf-8');return o.end(PAG)}const f=path.join(W,path.basename(r.url));fs.existsSync(f)?o.end(fs.readFileSync(f)):(o.statusCode=404,o.end())}).listen(0,'127.0.0.1',()=>{p=execFile('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless=new','--mute-audio','--no-first-run','--window-size=800,800','--user-data-dir='+tmp,'--remote-debugging-port=0','http://127.0.0.1:'+s.address().port+'/'])});
setTimeout(()=>{console.log('tempo scaduto');p.kill();process.exit(1)},40000);
