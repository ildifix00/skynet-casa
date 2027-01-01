// Crea in Home Assistant l'assistente "Skynet Groq", usato quando il PC è spento. Con "node installa-nuvola.js togli" lo elimina e rimette tutto com'era.
// Per Home Assistant è un altro Ollama: in realtà è nuvola/nuvola.py sul Raspberry, che gira le domande a Groq.
const {api,ws,sleep}=require('./ha.js');const fs=require('fs'),path=require('path');
const NOME='Skynet Groq',URL_N='http://127.0.0.1:11435',PRIMA=path.join(__dirname,'nuvola','prima.json');
const PROMPT=`Sei Skynet, l'assistente vocale di casa. Adesso è {{ now().strftime('%d/%m/%Y, ore %H:%M') }}, in Italia. Rispondi sempre in italiano, con una o due frasi brevi e chiare, senza elenchi né simboli: la risposta viene letta ad alta voce.
Se la richiesta corrisponde a uno strumento chiamalo subito, poi riferisci solo quello che ha risposto. Se risponde riuscito false, di' che non è riuscito e perché. Non dire mai di aver fatto qualcosa senza aver usato uno strumento.
Le frasi arrivano dal riconoscimento vocale e possono essere storpiate o incomplete: "accendi camera" è la luce della camera. Se il senso è chiaro procedi, altrimenti chiedi solo "Puoi ripetere?".
Per accendere o spegnere usa skynet_accendi, solo sul dispositivo nominato: se non riesce dillo, non provare con altri.
Per la musica usa skynet_musica; se dice che manca il dispositivo, fai la domanda indicata e nient'altro.
Per qualcosa che si accende o spegne da solo a un'ora, all'alba o al tramonto usa skynet_automazione e riferisci il risultato parola per parola, domanda compresa.
Per la luna usa skynet_luna, per il meteo skynet_meteo, per notizie, risultati, prezzi e fatti che non sai con certezza skynet_web.
Se chiedono se un locale o un negozio è aperto, o se possono andarci, usa skynet_locale. Per la strada migliore, il traffico o quanto ci vuole in auto usa skynet_strada.
Il PC è spento: se chiedono qualcosa sul PC, sui suoi file o sullo schermo, di' che va acceso. Se non sai una cosa dillo, non inventare.`;
(async()=>{const w=await ws();const tutti=async()=>(await w.call({type:'assist_pipeline/pipeline/list'})).result;
const voce=async()=>(await w.call({type:'config_entries/get',domain:'ollama'})).result;
const cambia=async(p,o)=>{const {id,...c}=p;const u=await w.call({type:'assist_pipeline/pipeline/update',pipeline_id:id,...c,...o});if(!u.success)throw Error(p.name+': '+JSON.stringify(u.error))};
const elimina=async()=>{const l=await tutti(),p=l.pipelines.find(x=>x.name==NOME),s=l.pipelines.find(x=>x.name=='Scainet');
 if(p&&l.preferred_pipeline==p.id&&s)await w.call({type:'assist_pipeline/pipeline/set_preferred',pipeline_id:s.id});
 if(p)console.log('assistente tolto',(await w.call({type:'assist_pipeline/pipeline/delete',pipeline_id:p.id})).success);
 for(const e of (await voce()).filter(e=>e.title==URL_N||e.title==NOME))console.log('collegamento tolto',(await api('DELETE','/api/config/config_entries/entry/'+e.entry_id)).c)};
if(process.argv[2]=='togli'){await elimina();if(fs.existsSync(PRIMA)){const s=(await tutti()).pipelines.find(x=>x.name=='Scainet');if(s)await cambia(s,JSON.parse(fs.readFileSync(PRIMA,'utf8')));fs.unlinkSync(PRIMA);console.log('Scainet come prima')}return w.close()}
const pc=(await tutti()).pipelines.find(x=>x.name=='Skynet PC');if(!pc)throw Error('assistente Skynet PC non trovato');
await elimina();
const passo=async(b,h,d)=>{let f=(await api('POST',b,h)).j;for(let i=0;i<3&&f.type=='form';i++){const v={};for(const c of f.data_schema){const x=c.description?.suggested_value??c.default;if(x!==undefined)v[c.name]=x;if(c.name in d)v[c.name]=d[c.name]}
 f=(await api('POST',b+'/'+f.flow_id,v)).j;if(f.errors&&Object.keys(f.errors).length)throw Error(JSON.stringify(f.errors))}if(f.type!='create_entry')throw Error(JSON.stringify(f).slice(0,300));return f};
const C='/api/config/config_entries/';const e=(await passo(C+'flow',{handler:'ollama'},{url:URL_N})).result.entry_id;
await passo(C+'subentries/flow',{handler:[e,'conversation']},{name:NOME,model:'skynet-nuvola:latest',prompt:PROMPT,llm_hass_api:['assist'],num_ctx:8192,max_history:4,keep_alive:-1,think:false});
let agente;for(let i=0;i<15&&!agente;i++){await sleep(1000);agente=(await w.call({type:'config/entity_registry/list'})).result.find(x=>x.config_entry_id==e&&x.entity_id.startsWith('conversation.'))?.entity_id}
if(!agente)throw Error('agente non creato');console.log('agente',agente);
const {id,...copia}=pc;const n=await w.call({type:'assist_pipeline/pipeline/create',...copia,name:NOME,conversation_engine:agente});if(!n.success)throw Error(JSON.stringify(n.error));console.log('assistente',NOME,'| ascolto',n.result.stt_engine);
// anche la riserva Gemini usa l'orecchio combinato, che a PC spento ascolta con Whisper di Groq
const s=(await tutti()).pipelines.find(x=>x.name=='Scainet');if(s&&s.stt_engine!=pc.stt_engine){if(!fs.existsSync(PRIMA))fs.writeFileSync(PRIMA,JSON.stringify({stt_engine:s.stt_engine,stt_language:s.stt_language}));await cambia(s,{stt_engine:pc.stt_engine,stt_language:pc.stt_language});console.log('Scainet: ascolto',pc.stt_engine)}
for(const t of ['Quanto fa sette per otto?','Raccontami in una frase chi era Galileo']){const a=Date.now(),r=await api('POST','/api/conversation/process',{text:t,language:'it',agent_id:agente},40000);console.log(t,'|',r.j.response?.response_type,'|',r.j.response?.speech?.plain?.speech,'|',Date.now()-a+'ms')}
w.close()})().catch(e=>{console.log('errore',e.message);process.exit(1)});
