// Installa in Home Assistant l'avviso di batteria scarica per pulsanti e interruttori Zigbee.
const {api,sleep}=require('./ha.js');
const B={'sensor.interruttore_batteria':'Interruttore','sensor.pulsante_batteria':'Pulsante salone','sensor.pulsante_corridoio_batteria':'Pulsante corridoio','sensor.pulsante_corridoio_1_batteria':'Pulsante corridoio 1'};
const elenco=soglia=>`{% set n = ${JSON.stringify(B).replace(/"/g,"'")} %}{% set r = namespace(l=[]) %}{% for e, nome in n.items() %}{% if states(e)|float(100) < ${soglia} %}{% set r.l = r.l + [nome ~ ' (' ~ states(e)|float|round|int ~ '%)'] %}{% endif %}{% endfor %}{{ r.l|join(', ') }}`;
const auto={alias:'Skynet batterie scariche',description:'Creata da Claude Code. Notifica sul telefono quando la batteria di un pulsante o interruttore scende sotto il 20%, e lo ricorda ogni sabato alle 11 finché non viene cambiata.',mode:'queued',
 triggers:[{trigger:'numeric_state',entity_id:Object.keys(B),below:20,for:{minutes:5}},{trigger:'time',at:'11:00:00',weekday:['sat']}],
 conditions:[],
 actions:[{variables:{scariche:elenco(20)}},{condition:'template',value_template:"{{ scariche|trim != '' }}"},
  {action:'notify.mobile_app_@@TELEFONO@@',data:{title:'Batterie da cambiare',message:'{{ scariche }}',data:{tag:'skynet_batterie'}}}]};
(async()=>{
 const r=await api('POST','/api/config/automation/config/skynet_batterie',auto);console.log('installazione',r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)process.exit(1);
 await sleep(1500);console.log('stato',(await api('GET','/api/states/automation.skynet_batterie_scariche')).j.state);
 if(process.argv[2]=='prova'){
  for(const s of [20,101])console.log('sotto',s,'=>',JSON.stringify((await api('POST','/api/template',{template:elenco(s)})).j));
  const m=(await api('POST','/api/template',{template:elenco(101)})).j;
  console.log('notifica',(await api('POST','/api/services/notify/mobile_app_@@TELEFONO@@',{title:'Prova avviso batterie',message:'Funziona. Livelli attuali: '+m,data:{tag:'skynet_batterie'}})).c);
 }
})().catch(e=>{console.log('errore',e.message);process.exit(1)});
