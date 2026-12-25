// Collega Whisper sul PC a Home Assistant e lo imposta solo per l'assistente "Skynet PC".
const {api,ws,sleep}=require('./ha.js');
(async()=>{
 const st=async()=>(await api('GET','/api/states')).j.map(x=>x.entity_id).filter(x=>x.startsWith('stt.'));
 const prima=await st();let e=prima.find(x=>/whisper/.test(x));
 if(!e){const f=await api('POST','/api/config/config_entries/flow',{handler:'wyoming'});const r=await api('POST','/api/config/config_entries/flow/'+f.j.flow_id,{host:'@@IP_PC@@',port:10300});console.log('collegamento',r.c,r.j.type,JSON.stringify(r.j.errors||r.j.title||''));if(r.j.type!='create_entry')return;await sleep(3000);e=(await st()).find(x=>!prima.includes(x))}
 console.log('entità',e);if(!e)return;
 const w=await ws();const L=async()=>(await w.call({type:'assist_pipeline/pipeline/list'})).result.pipelines;
 const {id,...c}=(await L()).find(p=>p.name=='Skynet PC');
 const u=await w.call({type:'assist_pipeline/pipeline/update',pipeline_id:id,...c,stt_engine:e,stt_language:'it'});console.log('aggiornato',u.success,JSON.stringify(u.error||''));
 console.log((await L()).map(p=>p.name+': '+p.stt_engine).join(' | '));w.close();
})().catch(e=>console.log('errore',e.message));
