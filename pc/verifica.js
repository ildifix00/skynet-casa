const {api,ws}=require('./ha.js'),fs=require('fs');(async()=>{const P=JSON.parse(fs.readFileSync('prima-aggiornamento.json'));
const c=(await api('GET','/api/config')).j;console.log('versione',c.version,c.state,'safe:',c.safe_mode,'recovery:',c.recovery_mode);
const st=new Map((await api('GET','/api/states')).j.map(x=>[x.entity_id,x.state]));
console.log('entità',st.size,'mancanti:',P.st.filter(([k])=>!st.has(k)).map(x=>x[0]).join(', ')||'nessuna');
console.log('peggiorate:',P.st.filter(([k,v])=>v!='unavailable'&&st.get(k)=='unavailable').map(x=>x[0]).join(', ')||'nessuna');
const w=await ws();const e=(await w.call({type:'config_entries/get'})).result;console.log('integrazioni non caricate',JSON.stringify(e.filter(x=>x.state!='loaded').map(x=>[x.domain,x.title,x.state,x.reason])));
const p=(await w.call({type:'assist_pipeline/pipeline/list'})).result.pipelines;console.log('assistenti',p.map(x=>`${x.name}: ${x.conversation_engine} / ${x.stt_engine} / ${x.tts_engine}`).join(' | '));
const r=((await w.call({type:'repairs/list_issues'})).result?.issues||[]);console.log('riparazioni',r.map(x=>x.domain+':'+x.issue_id).join(', ')||'nessuna');
const l=(await w.call({type:'system_log/list'})).result.filter(x=>x.level=='ERROR');for(const x of l.slice(0,8))console.log('ERR',x.name,String(x.message).slice(0,180));w.close();
console.log('automazioni attive',[...st].filter(([k,v])=>k.startsWith('automation.')&&v=='on').length,'su',[...st.keys()].filter(k=>k.startsWith('automation.')).length);
const s=async(n,d)=>JSON.stringify((await api('POST',`/api/services/script/${n}?return_response`,d||{},60000)).j.service_response||'ERRORE').slice(0,110);
console.log('meteo',await s('skynet_meteo'));console.log('promemoria',await s('skynet_elenco_promemoria'));console.log('pc',await s('skynet_comanda_pc',{azione:'stato'}));
for(const a of ['home_assistant','skynet_pc','google_ai_conversation']){const t=Date.now();const x=await api('POST','/api/conversation/process',{text:'Che tempo farà domani?',language:'it',agent_id:'conversation.'+a},60000).catch(e=>({j:e.message}));console.log(a,((Date.now()-t)/1000).toFixed(1)+'s',x.j?.response?.speech?.plain?.speech||JSON.stringify(x.j).slice(0,200))}
})().catch(e=>console.log('errore',e.message));
