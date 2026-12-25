// Notifiche: quelle tolte dal telefono (lette o scartate) spariscono da Skynet; a voce se ne leggono 5 alla volta e le altre restano da leggere.
const {api,ws,sleep}=require('./ha.js'),L='todo.notifiche_skynet',R='sensor.@@TELEFONO@@_last_removed_notification';
const APP="{'com.whatsapp':'WhatsApp','com.instagram.android':'Instagram','com.google.android.gm':'e-mail','com.google.android.apps.messaging':'SMS'}";
const auto={alias:'Skynet toglie le notifiche lette sul telefono',description:'Creata da Claude Code. Quando una notifica sparisce dal telefono la toglie anche da Skynet. Il telefono non dice se è stata letta o scartata.',mode:'queued',max:30,
 triggers:[{trigger:'state',entity_id:R}],
 conditions:[{condition:'template',value_template:`{{ trigger.to_state is not none and trigger.from_state is not none and trigger.from_state.state != 'unavailable' and trigger.to_state.state not in ['unavailable','unknown'] and trigger.to_state.attributes.get('package') in ${APP} }}`}],
 actions:[{variables:{app:`{{ ${APP}[trigger.to_state.attributes.get('package')] }}`,titolo:"{{ (trigger.to_state.attributes.get('android.title') or '')|string|truncate(80)|trim }}"}},
  {action:'todo.get_items',target:{entity_id:L},data:{status:['needs_action','completed']},response_variable:'r'},
  // il titolo può diventare "Chat (3 messaggi)" o "Chat: mittente"; tolto il riassunto "WhatsApp" non resta nessun messaggio WhatsApp
  {variables:{via:`{% set ns = namespace(l=[]) %}{% for i in r['${L}']['items'] %}{% set p = app ~ ' da ' %}{% if titolo and i.summary.startswith(p) %}{% set s = i.summary[p|length:]|trim %}{% if titolo == app or s == titolo or titolo.startswith(s ~ ' (') or titolo.startswith(s ~ ':') or s.startswith(titolo ~ ' (') or s.startswith(titolo ~ ':') %}{% set ns.l = ns.l + [i.uid] %}{% endif %}{% endif %}{% endfor %}{{ ns.l }}`}},
  {condition:'template',value_template:'{{ via|count > 0 }}'},{action:'todo.remove_item',target:{entity_id:L},data:{item:'{{ via }}'}}]};
(async()=>{
 const w=await ws(),e=await w.call({type:'config/entity_registry/update',entity_id:R,disabled_by:null});w.close();console.log('sensore',e.success);
 const r=await api('POST','/api/config/automation/config/skynet_notifiche_lette',auto);console.log('automazione',r.c,r.c==200?'':JSON.stringify(r.j).slice(0,300));if(r.c!=200)process.exit(1);
})().catch(e=>{console.log('errore',e.message);process.exit(1)});
