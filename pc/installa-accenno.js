// Skynet accenna alle notifiche nuove solo quando viene interpellata, una volta sola per gruppo di notifiche.
const {api,ws,sleep}=require('./ha.js');
// Dal 2026-12-28 le propone server.py sul Raspberry (dopo_risposta), con una domanda e il microfono aperto: qui si toglie la vecchia regola dalle istruzioni dei modelli.
const PRE="{% set n = states('todo.notifiche_skynet')|int(0) %}{# fine accenno #}",CODA="{% if n > states('input_number.skynet_notifiche_dette')|int(0) %} Ricorda: finisci con la frase sulle notifiche.{% endif %}";
(async()=>{const w=await ws();const l=await w.call({type:'input_number/list'});
if(!l.result.some(x=>x.id=='skynet_notifiche_dette'))console.log('contatore',(await w.call({type:'input_number/create',name:'Skynet notifiche dette',min:0,max:1000,step:1,mode:'box',icon:'mdi:bell-check'})).success);
const a={alias:'Skynet ricorda le notifiche già accennate',description:'Creata da Claude Code. Quando le notifiche vengono lette o cancellate abbassa il conto di quelle già nominate.',mode:'queued',max:10,triggers:[{trigger:'state',entity_id:'todo.notifiche_skynet'}],
conditions:["{{ trigger.to_state is not none and trigger.to_state.state not in ['unavailable','unknown'] }}"],
actions:[{variables:{n:"{{ states('todo.notifiche_skynet')|int(0) }}"}},{condition:'template',value_template:"{{ n < states('input_number.skynet_notifiche_dette')|int(0) }}"},{action:'input_number.set_value',target:{entity_id:'input_number.skynet_notifiche_dette'},data:{value:'{{ n }}'}}]};
console.log('automazione',(await api('POST','/api/config/automation/config/skynet_notifiche_dette',a)).c);
for(const [nome,entry,sub] of [['Skynet PC','@@ID_OLLAMA@@','@@ID_OLLAMA_AGENTE@@'],['Scainet','@@ID_GEMINI@@','@@ID_GEMINI_AGENTE@@']]){
 let f=(await api('POST','/api/config/config_entries/subentries/flow',{handler:[entry,'conversation'],subentry_id:sub})).j;
 if(!f.data_schema){console.log(nome,'non modificabile',JSON.stringify(f).slice(0,300));continue}
 const d={};for(const c of f.data_schema){const v=c.description?.suggested_value??c.default;if(v!==undefined)d[c.name]=v}
 if(d.prompt)d.prompt=d.prompt.replace(CODA,'');if(!d.prompt){console.log(nome,'istruzioni non trovate',JSON.stringify(f.data_schema).slice(0,400));await api('DELETE','/api/config/config_entries/subentries/flow/'+f.flow_id);continue}
 const i=d.prompt.indexOf("\n{% set n = states('todo.notifiche_skynet')");d.prompt=(i<0?d.prompt:d.prompt.slice(0,i)).split('{# fine accenno #}').pop();if(nome=='Skynet PC')d.prompt=PRE+d.prompt;
 const r=(await api('POST','/api/config/config_entries/subentries/flow/'+f.flow_id,d)).j;console.log(nome,r.type,r.reason||r.step_id||'',JSON.stringify(r.errors||''),'campi',Object.keys(d).join())}
w.close()})()
