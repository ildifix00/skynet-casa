// Notifiche: una voce per chat invece di una per messaggio, e mai più voci da leggere di quante notifiche ha il telefono.
// Il telefono non manda "last removed notification" finché quel sensore non è attivo nell'app: qui basta il numero delle notifiche presenti.
const {api}=require('./ha.js'),L='todo.notifiche_skynet',N='sensor.@@TELEFONO@@_active_notification_count';
const APP="{'com.whatsapp':'WhatsApp','com.instagram.android':'Instagram','com.google.android.gm':'e-mail','com.google.android.apps.messaging':'SMS'}";
const conto={alias:'Skynet allinea le notifiche al telefono',description:'Creata da Claude Code. Segna come lette le voci più vecchie quando il telefono ha meno notifiche di Skynet. Non le cancella: si possono ancora risentire.',mode:'restart',
 triggers:[{trigger:'state',entity_id:N,for:{seconds:15}},{trigger:'state',entity_id:L,for:{seconds:30}}],
 conditions:[{condition:'template',value_template:`{{ states('${N}')|is_number and states('${L}')|int(0) > states('${N}')|int(0) }}`}],
 actions:[{action:'todo.get_items',target:{entity_id:L},data:{status:['needs_action']},response_variable:'r'},
  {variables:{vecchie:`{% set l = r['${L}']['items']|map(attribute='uid')|list %}{{ l[:[l|count - states('${N}')|int(0), 0]|max] }}`}},
  {repeat:{for_each:'{{ vecchie }}',sequence:[{action:'todo.update_item',continue_on_error:true,target:{entity_id:L},data:{item:'{{ repeat.item }}',status:'completed'}}]}}]};
(async()=>{const P='/api/config/automation/config/skynet_archivia_notifiche',a=(await api('GET',P)).j;if(!a.actions)throw Error('archivio non trovato');
 const at="trigger.to_state.attributes";
 a.actions=[{variables:{app:`{{ ${APP}[${at}.get('package')] }}`,mittente:`{{ (${at}.get('android.title') or 'sconosciuto')|string|truncate(80) }}`,
   // "Chat (3 messaggi)" e "Chat" sono la stessa chat
   voce:`{{ ${APP}[${at}.get('package')] }} da {{ (${at}.get('android.title') or 'sconosciuto')|string|regex_replace(' \\\\(\\\\d+ [^)]*\\\\)$','')|truncate(80) }}`,
   nuovo:`{{ now().strftime('%d/%m %H:%M') }} - {{ (${at}.get('android.bigText') or ${at}.get('android.text') or trigger.to_state.state)|string|truncate(600) }}`}},
  {action:'todo.get_items',target:{entity_id:L},data:{status:['needs_action','completed']},response_variable:'r'},
  // le e-mail dello stesso mittente restano separate: sono notifiche distinte
  {variables:{stesse:`{% set ns = namespace(l=[]) %}{% for i in r['${L}']['items'] %}{% if app != 'e-mail' and i.status == 'needs_action' and i.summary == voce %}{% set ns.l = ns.l + [{'u': i.uid, 'd': i.description|default('')}] %}{% endif %}{% endfor %}{{ ns.l }}`}},
  {variables:{testo:"{{ ([nuovo] + (stesse|map(attribute='d')|list)|reverse|list)|join('\\n') }}"}},
  {if:[{condition:'template',value_template:'{{ stesse|count > 0 }}'}],then:[{action:'todo.remove_item',target:{entity_id:L},data:{item:"{{ stesse|map(attribute='u')|list }}"}}]},
  {action:'todo.add_item',target:{entity_id:L},data:{item:'{{ voce }}',description:'{{ testo[:900] }}'}},
  {variables:{vecchi:`{% set l = r['${L}']['items']|map(attribute='uid')|reject('in', stesse|map(attribute='u')|list)|list %}{{ l[:[l|count - 49, 0]|max] }}`}},
  {if:[{condition:'template',value_template:'{{ vecchi|count > 0 }}'}],then:[{action:'todo.remove_item',target:{entity_id:L},data:{item:'{{ vecchi }}'}}]}];
 for(const [id,x] of [['skynet_archivia_notifiche',a],['skynet_notifiche_conto',conto]]){const r=await api('POST','/api/config/automation/config/'+id,x);console.log(id,r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)process.exit(1)}
})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
