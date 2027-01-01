// Terzo agente di Skynet sul PC: risponde alla diagnosi chiesta dal Raspberry con i controlli di diagnosi/pc.ps1. Legge soltanto. Separato dagli altri: funziona anche se sono occupati.
const {ws,sleep}=require('./ha.js');const {execFile}=require('child_process');const path=require('path');
const T=(p,ms)=>Promise.race([p,sleep(ms).then(()=>{throw Error('timeout')})]);
const controlla=()=>new Promise((ok,no)=>execFile('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'diagnosi','pc.ps1')],{windowsHide:true,timeout:14000,maxBuffer:1e6},(e,o)=>{try{if(e)throw e;const r=JSON.parse(o);ok({fatti:r.fatti,problemi:[].concat(r.problemi||[])})}catch(x){no(x)}}));
if(process.argv[2]=='prova')controlla().then(r=>console.log(r),e=>console.log('errore',e.message));
else(async()=>{for(;;){let w;try{w=await T(ws(),15000);
 w.on(await w.sub('skynet_diagnosi_pc'),async ev=>{const t=Date.now();let r;try{r=await controlla()}catch(e){console.log(e.message.split('\n')[0]);r={fatti:0,problemi:['i controlli del PC non sono riusciti']}}
  await w.call({type:'fire_event',event_type:'skynet_diagnosi_pc_risposta',event_data:{id:ev.data.id,...r}});console.log(new Date().toISOString(),'diagnosi',r.fatti,r.problemi.length,(Date.now()-t)+'ms')});
 console.log(new Date().toISOString(),'collegato');for(;;){await sleep(20000);await T(w.call({type:'ping'}),10000)}
}catch(e){console.log(new Date().toISOString(),e.message);try{w&&w.close()}catch{}await sleep(5000)}}})();
