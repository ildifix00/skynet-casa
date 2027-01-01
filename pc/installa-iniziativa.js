// Iniziativa di Skynet: interruttore a tre posizioni e frasi per fermarla, farla osservare, darle il permesso di agire e leggere il diario.
// Il modello di linguaggio non può cambiare il modo: l'interruttore non è esposto, valgono solo queste frasi fisse.
const {api,ws,sleep}=require('./ha.js');const E='input_select.skynet_iniziativa';
const F={spenta:['fermati','ferma le tue iniziative','ferma le iniziative','non fare niente da sola'],osserva:['torna a osservare','riprendi a osservare','osserva soltanto'],agisce:['ti do il permesso di agire da sola'],
diario:['leggi il diario','leggimi il diario','leggi il tuo diario','cosa hai fatto oggi','cosa hai fatto da sola','cosa avresti fatto','cosa avresti fatto oggi']};
const D={spenta:'Va bene, mi fermo. Non prendo più iniziative finché non mi dici: torna a osservare.',osserva:'Va bene, guardo soltanto e scrivo nel diario che cosa avrei fatto.',agisce:"D'accordo, da adesso spengo le luci dimenticate e rimedio ai guasti semplici da sola. Per fermarmi basta dire: fermati."};
const auto={alias:'Skynet iniziativa a voce',description:'Creata da Claude Code. Ferma, osserva, permesso di agire e diario.',mode:'queued',conditions:[],triggers:Object.entries(F).map(([id,command])=>({trigger:'conversation',id,command})),
actions:[{if:[{condition:'template',value_template:"{{ trigger.id == 'diario' }}"}],then:[{set_conversation_response:"{{ state_attr('sensor.skynet_iniziativa','frase') or 'Il diario adesso non è disponibile.' }}"}],
else:[{action:'input_select.select_option',target:{entity_id:E},data:{option:'{{ trigger.id }}'}},{set_conversation_response:`{{ (${JSON.stringify(D)})[trigger.id] if is_state('${E}', trigger.id) else 'Non ci sono riuscita.' }}`}]}]};
(async()=>{const w=await ws();const l=(await w.call({type:'input_select/list'})).result;
if(!l.some(x=>x.id=='skynet_iniziativa'))console.log('interruttore',(await w.call({type:'input_select/create',name:'Skynet iniziativa',icon:'mdi:head-lightbulb-outline',options:['osserva','agisce','spenta']})).success);
await w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids:[E],should_expose:false});w.close();await sleep(800);
const r=await api('POST','/api/config/automation/config/skynet_iniziativa_voce',auto);console.log('frasi',r.c,r.c==200?'':JSON.stringify(r.j).slice(0,300));console.log('modo',(await api('GET','/api/states/'+E)).j.state)})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
