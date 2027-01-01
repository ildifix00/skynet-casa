// Accende e spegne UN dispositivo alla volta, sempre indicato per nome. Il 2026-12-25 il modello, con HassTurnOn senza nome, ha acceso tutte le prese di casa:
// per questo le prese non sono più esposte all'assistente e si comandano solo da qui.
const {api,ws}=require('./ha.js');
const luce=(...z)=>z.flatMap(([n,di])=>['luce '+n,'luci '+n,'luce '+di,'luci '+di]);
const D={
stampante:['switch.ciabatta_interruttore_3','la stampante 3D','a',['stampante','stampante 3d','stampante tre d','stampante 3 d']],
camera:['switch.camera','la luce della camera','a',['camera','camera da letto',...luce(['camera','della camera'],['camera da letto','della camera da letto'])]],
salottino:['switch.salottino_ufficio','la luce del salottino','a',['salottino ufficio','salottino','salotto','ufficio',...luce(['salottino','del salottino'],['salotto','del salotto'],['ufficio',"dell'ufficio"],['salottino ufficio','del salottino ufficio'])]],
corridoio:['light.luci_corridoio','le luci del corridoio','e',['corridoio','scala','scale',...luce(['corridoio','del corridoio'],['scala','della scala'],['scale','delle scale'])]],
presa:['switch.sonoff_s60zbtpf','la presa','a',['presa','presa del salone','presa salone']],
'channel 1':['switch.ciabatta_interruttore','Channel 1','o',['channel 1','channel uno','canale 1','canale uno']],
'channel 2':['switch.ciabatta_interruttore_2','Channel 2','o',['channel 2','channel due','canale 2','canale due']]};
const LUCI=['camera','salottino','corridoio'],PRESE=Object.values(D).map(x=>x[0]).filter(e=>e.startsWith('switch.'));
const V={on:['accendi','accendimi','accenni','accende','attiva'],off:['spegni','spegnimi','spegne','disattiva']},art=n=>/^(luci|scale$)/.test(n)?['','le ']:n=='ufficio'?['',"l'"]:/^(corridoio|salottino|salotto|c[ha]a?n)/.test(n)?['','il ']:['','la '];
const triggers=[];for(const [k,[, , ,nomi]] of Object.entries(D))for(const [s,vv] of Object.entries(V))triggers.push({trigger:'conversation',id:s+'|'+k,command:vv.flatMap(v=>nomi.flatMap(n=>art(n).map(a=>`${v} ${a}${n}`)))});
triggers.push({trigger:'conversation',id:'off|luci',command:['spegni le luci','spegni tutte le luci','spegni luci']},{trigger:'conversation',id:'on|luci',command:['accendi tutte le luci']});
// luminosità senza modello: {n} per il PC (Whisper), le percentuali scritte per il Raspberry (Speech-to-Phrase non riconosce valori liberi)
const PC={dieci:10,venti:20,trenta:30,quaranta:40,cinquanta:50,sessanta:60,settanta:70,ottanta:80,novanta:90,cento:100},VL=['accendi','metti','imposta','regola','porta','abbassa','alza'];
for(const k of LUCI){const base=(k=='corridoio'?VL:VL.slice(0,2)).flatMap(v=>D[k][3].flatMap(n=>art(n).map(a=>`${v} ${a}${n}`)));triggers.push({trigger:'conversation',id:'perc|'+k,command:base.flatMap(b=>[b+' al {n}',b+' a {n}'])});
 if(k=='corridoio')triggers.push({trigger:'conversation',id:'perc|'+k,command:['accendi','metti'].flatMap(v=>['corridoio','luci corridoio','luce corridoio','le luci del corridoio'].flatMap(n=>Object.keys(PC).map(p=>`${v} ${n} al ${p} per cento`)))})}
const TAB=JSON.stringify(Object.fromEntries(Object.entries(D).map(([k,[e,n,g]])=>[k,{e,n,g}])));
const script={alias:'Skynet accendi e spegni',mode:'queued',description:"Accende o spegne UN dispositivo della casa: stampante 3D, luce della camera, luce del salottino ufficio, luci del corridoio o scala, presa, channel 1, channel 2. È l'unico modo per farlo. Se non è chiaro quale, chiedi: non provarne altri.",
fields:{dispositivo:{name:'Dispositivo',required:true,description:'Quello nominato dall\'utente. "stampante" è la stampante 3D.',selector:{select:{options:Object.keys(D)}}},stato:{name:'Stato',required:true,description:'on per accendere, off per spegnere.',selector:{select:{options:['on','off']}}}},
sequence:[{variables:{x:`{{ (${TAB}).get(dispositivo|default('')|lower) }}`}},
{if:[{condition:'template',value_template:"{{ not x or stato not in ['on','off',true,false] }}"}],then:[{variables:{risposta:"{{ {'riuscito': false, 'risultato': 'Non ho capito quale dispositivo. Non ho toccato niente.'} }}"}},{stop:'ok',response_variable:'risposta'}]},
{variables:{su:"{{ stato in ['on', true] }}"}},{action:"homeassistant.turn_{{ 'on' if su else 'off' }}",target:{entity_id:'{{ x.e }}'}},
{wait_template:"{{ is_state(x.e, 'on' if su else 'off') }}",timeout:{seconds:4},continue_on_timeout:true},
{variables:{risposta:"{% set ok = is_state(x.e, 'on' if su else 'off') %}{{ {'riuscito': ok, 'risultato': ('Ho ' ~ ('acceso ' if su else 'spento ') ~ x.n ~ '.') if ok else ('Ho mandato il comando, ma ' ~ x.n ~ ' non risponde.')} }}"}},{stop:'ok',response_variable:'risposta'}]};
const auto={alias:'Skynet accendi e spegni a voce',description:'Creata da Claude Code. Accende e spegne un dispositivo per nome, senza modello di linguaggio.',mode:'queued',triggers,conditions:[],
actions:[{variables:{s:"{{ trigger.id.split('|')[0] }}",d:"{{ trigger.id.split('|')[1] }}"}},
{if:[{condition:'template',value_template:"{{ s == 'perc' }}"}],then:[{variables:{p:`{% set f = trigger.slots.n|default('',true) if trigger.slots is defined and trigger.slots.n is defined else trigger.sentence %}{% set c = f|string|lower|regex_findall('[0-9]+') %}{% set ns = namespace(v=c[0]|int if c else -1) %}{% if not c %}{% for k,v in ${JSON.stringify(PC)}.items() %}{% if k in f|lower|replace('per cento','')|replace('percento','') %}{% set ns.v = v %}{% endif %}{% endfor %}{% endif %}{{ ns.v }}`,e:`{{ (${TAB})[d].e }}`,n:`{{ (${TAB})[d].n }}`}},
 {if:[{condition:'template',value_template:"{{ not 0 <= p|int(-1) <= 100 }}"}],then:[{set_conversation_response:'Non ho capito a quanto. Dimmi per esempio: accendi corridoio al 30 per cento.'},{stop:'ok'}]},
 {if:[{condition:'template',value_template:"{{ not e.startswith('light.') }}"}],then:[{set_conversation_response:"{{ n[0]|upper ~ n[1:] }} non si può regolare: si può solo accendere o spegnere."},{stop:'ok'}]},
 {action:'light.turn_on',target:{entity_id:'{{ e }}'},data:{brightness_pct:'{{ p|int }}'}},{set_conversation_response:"Ho messo {{ n }} al {{ p }} per cento."},{stop:'ok'}]},{if:[{condition:'template',value_template:"{{ d == 'luci' }}"}],
then:[{action:"homeassistant.turn_{{ s }}",target:{entity_id:LUCI.map(k=>D[k][0])}},{set_conversation_response:"{{ 'Ho acceso' if s == 'on' else 'Ho spento' }} tutte le luci."}],
else:[{action:'script.skynet_accendi',data:{dispositivo:'{{ d }}',stato:"{{ s }}"},response_variable:'r'},{set_conversation_response:"{% set x = r.risultato|default('Non ci sono riuscita.') %}{% if x.startswith('Ho acceso') or x.startswith('Ho spento') %}{% set m = 'h' ~ x[1:] %}{{ [x, 'Ecco, ' ~ m, 'Fatto, ' ~ m, 'Va bene, ' ~ m, 'Certo, ' ~ m]|random }}{% else %}{{ x }}{% endif %}"}]}]};
(async()=>{for(const [p,x] of [['script/config/skynet_accendi',script],['automation/config/skynet_accendi_voce',auto]]){const r=await api('POST','/api/config/'+p,x);console.log(p,r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)process.exit(1)}
console.log(triggers.flatMap(t=>t.command).length,'frasi');const w=await ws();const espo=(ids,si)=>w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids:ids,should_expose:si});
await espo(['script.skynet_accendi'],true);const ex=(await w.call({type:'homeassistant/expose_entity/list'})).result.exposed_entities;
const via=Object.keys(ex).filter(e=>e.startsWith('switch.')&&ex[e].conversation);await espo([...new Set([...via,...PRESE])],false);
const dopo=(await w.call({type:'homeassistant/expose_entity/list'})).result.exposed_entities;console.log('prese ancora esposte:',Object.keys(dopo).filter(e=>e.startsWith('switch.')&&dopo[e].conversation).join()||'nessuna');w.close()})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
