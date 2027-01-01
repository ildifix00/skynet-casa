// "Fai una diagnosi": controlli su Raspberry e PC, solo in lettura. Il lavoro lo fanno diagnosi/diagnosi.py (Raspberry) e agente-diagnosi.js (PC).
const {api,ws,sleep}=require('./ha.js');
const script={alias:'Skynet diagnosi',mode:'queued',description:"Controlla lo stato del Raspberry e del PC (dischi, memoria, temperatura, programmi, microfono, casse, internet, telecamera, prese e luci) e dice che cosa non va. Usalo quando l'utente chiede una diagnosi, se funziona tutto o se c'è qualche problema. Non ripara nulla. Riferisci il risultato parola per parola.",
 fields:{dove:{name:'Dove',description:'raspberry, pc oppure tutto. Se non lo dice: tutto.',selector:{select:{options:['tutto','raspberry','pc']}}}},
 sequence:[{variables:{rid:"{{ 'd' ~ (now().timestamp()*1000)|int ~ '_' ~ range(1000,9999)|random }}"}},
 {event:'skynet_diagnosi',event_data:{id:'{{ rid }}',dove:"{{ dove|default('tutto',true) }}"}},
 {wait_for_trigger:[{trigger:'event',event_type:'skynet_diagnosi_risposta',event_data:{id:'{{ rid }}'}}],timeout:{seconds:25},continue_on_timeout:true},
 {variables:{risposta:"{{ {'risultato': wait.trigger.event.data.testo if wait.trigger is not none else 'La diagnosi sul Raspberry non risponde.'} }}"}},{stop:'ok',response_variable:'risposta'}]};
const V=['fai','lancia','avvia','esegui'],su=c=>V.flatMap(v=>['diagnosi','diagnostica'].map(d=>`${v} una ${d}${c}`)).concat(`diagnosi${c}`,`diagnostica${c}`);
const auto={alias:'Skynet diagnosi a voce',description:'Creata da Claude Code. Diagnosi di Raspberry e PC senza modello di linguaggio.',mode:'queued',conditions:[],
 triggers:[{trigger:'conversation',id:'tutto',command:[...su(''),...su(' completa'),"c'è qualcosa che non va","c'è qualche problema",'funziona tutto','va tutto bene','controlla se funziona tutto','controlla se va tutto bene']},
 {trigger:'conversation',id:'raspberry',command:[...su(' del raspberry'),...su(' sul raspberry'),'controlla il raspberry','come sta il raspberry']},
 {trigger:'conversation',id:'pc',command:[...su(' del pc'),...su(' sul pc'),...su(' del computer'),'controlla il pc','controlla il computer','come sta il pc','come sta il computer']}],
 actions:[{action:'script.skynet_diagnosi',data:{dove:'{{ trigger.id }}'},response_variable:'r'},{set_conversation_response:'{{ r.risultato }}'}]};
(async()=>{for(const [p,x] of [['script/config/skynet_diagnosi',script],['automation/config/skynet_diagnosi_voce',auto]]){const r=await api('POST','/api/config/'+p,x);console.log(p,r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)process.exit(1)}
await sleep(1000);const w=await ws();console.log('esposto',(await w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids:['script.skynet_diagnosi'],should_expose:true})).success);w.close()})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
