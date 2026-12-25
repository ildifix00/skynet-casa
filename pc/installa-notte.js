// Installa in Home Assistant la "buonanotte" e la sveglia con la luce della camera.
const {api,ws,sleep}=require('./ha.js');const W='weather.forecast_casa',S='sensor.@@TELEFONO@@_next_alarm';
const COND="{'sunny':'sereno','clear-night':'sereno','partlycloudy':'poco nuvoloso','cloudy':'nuvoloso','rainy':'pioggia','pouring':'pioggia forte','snowy':'neve','snowy-rainy':'pioggia mista a neve','fog':'nebbia','lightning':'temporali','lightning-rainy':'temporali con pioggia','windy':'ventoso','windy-variant':'ventoso','hail':'grandine','exceptional':'condizioni eccezionali'}";
const LUCI=['light.luci_corridoio','switch.camera','switch.salottino_ufficio','switch.sonoff_s60zbtpf'];
// Dopo mezzanotte e fino alle 5 il meteo utile è quello di oggi, non di domani.
const frase=`{% set c = ${COND} %}{% set k = 0 if now().hour < 5 else 1 %}{% set m = namespace(t='') %}{% for f in (p|default({})).get('${W}',{}).get('forecast',[]) %}{% if (as_local(as_datetime(f.datetime)).date() - now().date()).days == k %}{% set m.t = (' Oggi ' if k == 0 else ' Domani ') ~ c.get(f.condition, f.condition) ~ ', massima ' ~ f.temperature|round|int ~ ' gradi' ~ (', minima ' ~ f.templow|round|int if f.templow is defined else '') ~ '.' %}{% endif %}{% endfor %}{% set a = as_datetime(states('${S}'), none) %}{% set s = namespace(t='Non vedo sveglie nelle prossime 24 ore.') %}{% if a and now() < a < now() + timedelta(hours=24) %}{% set l = as_local(a) %}{% set s.t = 'La sveglia è ' ~ ('oggi' if l.date() == now().date() else 'domani') ~ ' ' ~ ("all'una" if l.hour == 1 else 'alle ' ~ l.hour) ~ (' e ' ~ l.minute if l.minute else '') ~ '.' %}{% endif %}{% set r = namespace(l=[]) %}{% for e in ${JSON.stringify(LUCI).replace(/"/g,"'")} %}{% if not is_state(e,'off') %}{% set r.l = r.l + [state_attr(e,'friendly_name') or e] %}{% endif %}{% endfor %}{{ ('Ho spento tutto. ' if not r.l else 'Non sono riuscito a spegnere: ' ~ r.l|join(', ') ~ '. ') ~ s.t ~ m.t ~ ' Buonanotte.' }}`;
const script={alias:'Skynet buonanotte',description:"Prepara la casa per la notte: spegne le luci e la presa del salone, abbassa il volume del PC e restituisce prossima sveglia e meteo. Usalo quando l'utente dice buonanotte o che va a dormire. Poi riferisci la frase restituita.",mode:'single',
 sequence:[
  {action:'homeassistant.turn_off',continue_on_error:true,target:{entity_id:LUCI}},
  {action:'script.turn_on',continue_on_error:true,target:{entity_id:'script.skynet_comanda_pc'},data:{variables:{azione:'volume',valore:'10'}}},
  {action:'weather.get_forecasts',continue_on_error:true,target:{entity_id:W},data:{type:'daily'},response_variable:'p'},
  {wait_template:`{{ ${JSON.stringify(LUCI).replace(/"/g,"'")} | reject('is_state','off') | list | count == 0 }}`,timeout:{seconds:4},continue_on_timeout:true},
  {variables:{risposta:`{% set testo %}${frase}{% endset %}{{ {'frase': testo|trim} }}`}},
  {stop:'ok',response_variable:'risposta'}]};
const voce={alias:'Skynet buonanotte a voce',description:'Creata da Claude Code. Dicendo "buonanotte" spegne la casa e dice sveglia e meteo.',mode:'single',
 triggers:[{trigger:'conversation',command:['buonanotte','buona notte','buonanotte skynet','buona notte skynet','skynet buonanotte','skynet buona notte','vado a dormire','vado a letto']}],conditions:[],
 actions:[{action:'script.skynet_buonanotte',response_variable:'b'},{set_conversation_response:'{{ b.frase }}'}]};
const sveglia={alias:'Skynet sveglia con la luce',description:'Creata da Claude Code. Un minuto prima della sveglia del telefono accende la luce della camera, solo se fuori c\'è poca luce e il telefono è a casa.',mode:'single',
 // Poca luce = altezza del sole: al mattino sotto 10 gradi (a Natale fino alle 9:26, a giugno alle 6:51), dal pomeriggio sotto 3 gradi (16:24 e 20:52).
 // Un minuto prima: quando la sveglia suona il sensore passa già alla successiva.
 triggers:[{trigger:'time',at:{entity_id:S,offset:'-00:01:00'}}],
 conditions:[{condition:'state',entity_id:'device_tracker.@@TELEFONO@@',state:'home'},{condition:'template',value_template:"{% set e = state_attr('sun.sun','elevation')|float(-90) %}{{ e < (10 if state_attr('sun.sun','rising') else 3) }}"},{condition:'template',value_template:`{{ 'clock' in state_attr('${S}','Package')|default('',true) }}`}],
 actions:[{wait_template:"{{ states('switch.camera') in ['on','off'] }}",timeout:{minutes:5},continue_on_timeout:false},{action:'switch.turn_on',target:{entity_id:'switch.camera'}}]};
(async()=>{
 for(const [p,v] of [['script/config/skynet_buonanotte',script],['automation/config/skynet_buonanotte_voce',voce],['automation/config/skynet_sveglia_luce',sveglia]]){const r=await api('POST','/api/config/'+p,v);console.log(p,r.c,r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)throw Error('installazione')}
 await sleep(1500);const w=await ws();console.log('esposto',(await w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids:['script.skynet_buonanotte'],should_expose:true})).success);w.close();
})().catch(e=>{console.log('errore',e.message);process.exit(1)});
