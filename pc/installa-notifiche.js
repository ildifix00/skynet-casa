// "Cancella le notifiche": svuota l'elenco di Skynet, tutto oppure una sola app. Non tocca il telefono.
const {api,ws,sleep}=require('./ha.js');const L='todo.notifiche_skynet';
const script={alias:'Skynet cancella notifiche',description:"Cancella le notifiche conservate da Skynet, tutte oppure di una sola app. Usalo solo quando l'utente chiede chiaramente di cancellare, eliminare o svuotare le notifiche o i messaggi. Poi riferisci la frase restituita. Non cancella nulla sul telefono.",mode:'queued',
 fields:{app:{name:'App',description:'Facoltativo. Solo una di queste: WhatsApp, Instagram, SMS, e-mail. Lascia vuoto per tutte.',selector:{text:{}}}},
 sequence:[
  {action:'todo.get_items',target:{entity_id:L},data:{status:['needs_action','completed']},response_variable:'r'},
  {variables:{scelte:`{% set f = app|default('',true)|string|lower|trim %}{% set ns = namespace(l=[]) %}{% for i in r['${L}']['items'] %}{% if f in ['','tutte','tutti','all'] or i.summary|lower is search('^' ~ f|regex_replace('[^a-z0-9-]','') ~ ' da ') %}{% set ns.l = ns.l + [{'u': i.uid, 'n': i.status == 'needs_action'}] %}{% endif %}{% endfor %}{{ ns.l }}`}},
  {if:[{condition:'template',value_template:'{{ scelte|count > 0 }}'}],then:[{action:'todo.remove_item',target:{entity_id:L},data:{item:"{{ scelte|map(attribute='u')|list }}"}}]},
  {variables:{risposta:"{% set n = scelte|count %}{{ {'cancellate': n, 'frase': 'Non ci sono notifiche da cancellare.' if n == 0 else ('Ho cancellato una notifica.' if n == 1 else 'Ho cancellato ' ~ n ~ ' notifiche.')} }}"}},
  {stop:'ok',response_variable:'risposta'}]};
const V=['cancella','elimina','svuota'],T=V.flatMap(v=>[v+' le notifiche',v+' notifiche',v+' tutte le notifiche']).concat('cancella i messaggi','cancella tutti i messaggi','pulisci le notifiche','togli le notifiche');
const app=(id,...n)=>({trigger:'conversation',id,command:n.flatMap(a=>['cancella le notifiche '+a,'elimina le notifiche '+a])});
const voce={alias:'Skynet cancella notifiche a voce',description:'Creata da Claude Code. "Cancella le notifiche" svuota l\'elenco di Skynet, anche a PC spento.',mode:'queued',
 triggers:[{trigger:'conversation',id:'tutte',command:T},app('WhatsApp','di WhatsApp'),app('Instagram','di Instagram'),app('SMS','degli SMS')],conditions:[],
 actions:[{action:'script.skynet_cancella_notifiche',data:{app:"{{ '' if trigger.id == 'tutte' else trigger.id }}"},response_variable:'c'},{set_conversation_response:'{{ c.frase }}'}]};
(async()=>{
 for(const [p,v] of [['script/config/skynet_cancella_notifiche',script],['automation/config/skynet_cancella_notifiche_voce',voce]]){const r=await api('POST','/api/config/'+p,v);console.log(p,r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)throw Error('installazione')}
 await sleep(1500);const w=await ws();console.log('esposto',(await w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids:['script.skynet_cancella_notifiche'],should_expose:true})).success);w.close();
})().catch(e=>{console.log('errore',e.message);process.exit(1)});
