// Riceve il codice della telecamera da stdin (mai da riga di comando, mai scritto su disco o nei log), attiva RTSP in rete locale e completa il collegamento in Home Assistant.
const {api,ws,sleep}=require('./ha.js'),{spawn}=require('child_process'),os=require('os'),net=require('net');
const SERIALE=process.argv[2]||'@@SERIALE_TELECAMERA@@',U=process.argv[3]||'admin';
const esci=(ok,t)=>{console.log((ok?'OK: ':'ERRORE: ')+t);process.exit(ok?0:1)};
const porta=ip=>new Promise(r=>{const s=net.connect({host:ip,port:554,timeout:2500});s.on('connect',()=>{s.destroy();r(true)}).on('error',()=>r(false)).on('timeout',()=>{s.destroy();r(false)})});
const remoto=(cmd,dati)=>new Promise(r=>{const p=spawn('ssh',['-i',os.homedir()+'/.ssh/@@CHIAVE_SSH@@','-o','ConnectTimeout=8','@@UTENTE_PI@@@@@IP_RASPBERRY@@',cmd]);let o='';p.stdout.on('data',d=>o+=d);p.stderr.on('data',()=>{});p.on('close',c=>r({c,o}));p.stdin.end(dati)});
(async()=>{
 let codice='';for await(const d of process.stdin)codice+=d;codice=codice.replace(/^\uFEFF/,'').trim();
 if(!codice||codice.length>64||!/^[\x21-\x7e]+$/.test(codice))esci(false,'codice vuoto o con caratteri non validi.');
 if(!/^[A-Z0-9]+$/i.test(SERIALE)||!/^\w+$/.test(U))esci(false,'seriale o utente non validi.');
 const ip=(await api('GET','/api/states')).j.find(s=>s.entity_id.startsWith('sensor.')&&s.entity_id.includes(SERIALE.toLowerCase())&&s.entity_id.endsWith('ip_locale'))?.state;if(!net.isIPv4(ip||''))esci(false,'indirizzo della telecamera non trovato.');
 if(!await porta(ip)){
  const py=require('fs').readFileSync(__dirname+'/telecamera-rtsp.py').toString('base64');
  const r=await remoto(`sudo docker exec -i homeassistant timeout 75 python3 -c 'import base64;exec(base64.b64decode("${py}"))' ${ip} ${SERIALE} ${U}`,codice);
  let j;try{j=JSON.parse(r.o.trim().split('\n').pop())}catch{esci(false,'la telecamera non ha risposto al comando (uscita '+r.c+').')}
  console.log('dettagli',JSON.stringify(j));
  const M={accesso:'accesso rifiutato: codice sbagliato, oppure la telecamera ha bloccato gli accessi per un po\'.',lettura:'codice accettato, ma la telecamera non fa leggere le impostazioni locali.',assente:'codice accettato, ma questo modello non ha l\'interruttore RTSP.',rifiutato:'codice accettato, ma la telecamera rifiuta di accendere RTSP.',non_rimasto:'RTSP acceso ma si è spento subito.',scrittura:'errore mentre accendevo RTSP.'};
  if(j.fase!='ok')esci(false,M[j.fase]||'fase '+j.fase);
  let su=false;for(let i=0;i<10&&!su;i++){su=await porta(ip);if(!su)await sleep(2000)}if(!su)esci(false,"l'interruttore RTSP risulta acceso, ma la porta 554 resta chiusa. Forse serve riavviare la telecamera.");
 }
 console.log('porta video aperta');
 const w=await ws(),voci=async()=>(await w.call({type:'config_entries/get',domain:'ezviz'})).result;
 if(!(await voci()).some(x=>x.title==SERIALE&&x.source!='ignore')){
  const f=(await w.call({type:'config_entries/flow/progress'})).result.find(f=>f.handler=='ezviz'&&f.step_id=='confirm'&&f.context.unique_id==SERIALE);if(!f)esci(false,'telecamera non presente tra i dispositivi scoperti.');
  const r=(await api('POST','/api/config/config_entries/flow/'+f.flow_id,{username:U,password:codice},60000)).j;if(r.type!='create_entry')esci(false,'Home Assistant ha risposto: '+(r.errors?.base||r.reason||r.type||'errore'));
 }
 w.close();esci(true,'telecamera collegata.');
})().catch(e=>esci(false,'imprevisto: '+(e.code||e.name)));
