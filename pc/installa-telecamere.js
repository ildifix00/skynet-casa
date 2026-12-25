// Telecamere EZVIZ: l'integrazione le cerca solo quando si carica. Finché non ce n'è nessuna si ricarica ogni 10 minuti, poi una volta a notte.
const {api,ws}=require('./ha.js');
(async()=>{
 const w=await ws(),conto=(await w.call({type:'config_entries/get',domain:'ezviz'})).result.find(x=>x.title.includes('@'));w.close();
 if(!conto)throw Error('account EZVIZ non trovato');
 const a={alias:'Skynet cerca telecamere EZVIZ',description:'Creata da Claude Code. Ricarica EZVIZ perché le telecamere nuove compaiano da sole sullo schermo.',mode:'single',
  triggers:[{trigger:'time_pattern',minutes:'/10',id:'spesso'},{trigger:'time',at:'04:35:00',id:'notte'}],
  conditions:[{condition:'template',value_template:"{{ trigger.id == 'notte' or integration_entities('ezviz')|select('match','camera[.]')|list|count == 0 }}"}],
  actions:[{action:'homeassistant.reload_config_entry',data:{entry_id:conto.entry_id}}]};
 const r=await api('POST','/api/config/automation/config/skynet_cerca_telecamere',a);console.log('automazione',r.c,r.c==200?'':JSON.stringify(r.j).slice(0,300));if(r.c!=200)process.exit(1);
})().catch(e=>{console.log('errore',e.message);process.exit(1)});
