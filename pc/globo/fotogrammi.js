// Ricava dal globo vero i fotogrammi del globo sul desktop (fotogrammi.png). Si rilancia solo se cambia globo.js.
const http=require('http'),fs=require('fs'),os=require('os'),path=require('path'),{execFile}=require('child_process');
const W=path.join(__dirname,'../schermo/web'),N=120,X=20,L=132,COL=12;
const PAG=`<body style="margin:0"><canvas id=c style="width:${L}px;height:${L}px"></canvas><script>
let T=0,cb=null;performance.now=()=>T;window.requestAnimationFrame=f=>{cb=f};window.inPausa=()=>false</script><script src="/globo.js"></script><script>
const g=GloboDorato(c);g.colore([255,59,48]);const passo=()=>{T+=1000/15;const f=cb;f(T)};
setTimeout(()=>{for(let i=0;i<30;i++)passo();const F=[];for(let i=0;i<${N + X};i++){passo();const k=document.createElement('canvas');k.width=k.height=${L};k.getContext('2d').drawImage(c,0,0,${L},${L});F.push(k)}
const a=document.createElement('canvas');a.width=${COL * L};a.height=${N / COL * L};const q=a.getContext('2d');q.globalCompositeOperation='lighter';
for(let i=0;i<${N};i++){const x=i%${COL}*${L},y=Math.floor(i/${COL})*${L};if(i<${X}){const u=i/${X};q.globalAlpha=u;q.drawImage(F[i],x,y);q.globalAlpha=1-u;q.drawImage(F[i+${N}],x,y);q.globalAlpha=1}else q.drawImage(F[i],x,y)}
fetch('/salva',{method:'POST',body:a.toDataURL('image/png')})},1500)</script>`;
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'globo-'));let p;
const s=http.createServer((r,o)=>{if(r.url=='/salva'){let b='';r.on('data',d=>b+=d).on('end',()=>{fs.writeFileSync(path.join(__dirname,'fotogrammi.png'),Buffer.from(b.split(',')[1],'base64'));console.log('fotogrammi pronti');o.end();p.kill();setTimeout(()=>{try{fs.rmSync(tmp,{recursive:true,force:true})}catch{}process.exit(0)},1500)});return}
if(r.url=='/'){o.setHeader('Content-Type','text/html');return o.end(PAG)}const f=path.join(W,path.basename(r.url));fs.existsSync(f)?o.end(fs.readFileSync(f)):(o.statusCode=404,o.end())}).listen(0,'127.0.0.1',()=>{p=execFile('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless=new','--user-data-dir='+tmp,'--remote-debugging-port=0','http://127.0.0.1:'+s.address().port+'/'])});
setTimeout(()=>{console.log('tempo scaduto');p.kill();process.exit(1)},40000);
