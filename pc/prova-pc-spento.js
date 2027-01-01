// Con il PC reso irraggiungibile, controlla assistente predefinito e risposte senza PC.
const {api,ws,sleep}=require('./ha.js');(async()=>{const w=await ws();
const pref=async()=>{const r=(await w.call({type:'assist_pipeline/pipeline/list'})).result;return r.pipelines.find(p=>p.id==r.preferred_pipeline)};
const t=Date.now();let p=await pref();while(!['Skynet Groq','Scainet'].includes(p.name)&&Date.now()-t<75000){await sleep(2000);p=await pref()}
console.log('predefinito:',p.name,'dopo',Math.round((Date.now()-t)/1000)+'s','| stt',p.stt_engine,'| agente',p.conversation_engine,'| locale prima',p.prefer_local_intents,'| tts',p.tts_engine);
const luce=async()=>(await api('GET','/api/states/light.luci_corridoio')).j.state;
const frasi=['che ore sono'];if(await luce()=='off')frasi.push('accendi le luci del corridoio','spegni le luci del corridoio');else console.log('luci corridoio non spente: prova luci saltata');
for(const x of frasi){const a=Date.now();const r=await api('POST','/api/conversation/process',{text:x,language:'it',agent_id:'conversation.home_assistant'});const ms=Date.now()-a;await sleep(2000);console.log(x,'|',r.j.response?.response_type,'|',r.j.response?.speech?.plain?.speech,'|',ms+'ms','| corridoio',await luce())}
const a=Date.now();try{const r=await api('POST','/api/conversation/process',{text:'Raccontami in una frase chi era Galileo',language:'it',agent_id:p.conversation_engine},30000);console.log('domanda libera |',r.j.response?.response_type,'|',r.j.response?.speech?.plain?.speech,'|',Date.now()-a+'ms')}catch(e){console.log('domanda libera: errore',e.message)}
console.log('satellite:',(await api('GET','/api/states/assist_satellite.scainet_chiosco_assist_satellite')).j.state,'| assistente:',(await api('GET','/api/states/select.scainet_chiosco_assistant')).j.state);
w.close()})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
