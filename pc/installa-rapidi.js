// Comandi immediati: li risolve Home Assistant senza modello di linguaggio, quindi con PC spento e senza internet (tranne Spotify).
const {api}=require('./ha.js');
const per=(...l)=>l.reduce((a,b)=>a.flatMap(x=>b.map(y=>x+y)),['']).map(f=>f.replace(/\s+/g,' ').trim());
const PC=[' del pc',' del computer'],S='sensor.@@TELEFONO@@_next_alarm',POCO=['','un po\' ','un poco ','un pochino '],VOL=['la musica','il volume','il volume della musica'];
const F={
 crea:per(['crea ','crea un ','crea l\'','crea la ','crea una ','creami un ','creami una '],['album ','cartella '],['{album}']).filter(f=>!/(un|l') ?cartella|(la|una) album/.test(f)),
 riempi:[...per(['metti ','aggiungi '],['nell\'album ','nella cartella '],['{album} le foto {quando}']),...per(['metti ','aggiungi '],['le foto {quando} '],['nell\'album ','nella cartella '],['{album}'])],
 apri:per(['apri ','mostrami ','mostra '],['l\'album ','la cartella '],['{album}']),
 stato:['a che punto sono le foto','quante foto ho','quante foto ci sono'],
 ordina:['sistema le foto','sistema le foto nuove','ordina le foto','ordina le foto nuove'],
 notifiche:['ho notifiche','ho nuove notifiche','ci sono notifiche','ho messaggi','ho nuovi messaggi','leggi le notifiche','leggimi le notifiche','leggi i messaggi','leggimi i messaggi'],
 promemoria:['che promemoria ho','che promemoria e sveglie ho','quali promemoria ho','elenca i promemoria'],
 ricorda:[...per(['ricordami '],['di ','che ',''],['{testo} '],['tra ','fra '],['{numero} '],['minuti','minuto','ore','ora']),...per(['ricordami '],['tra ','fra '],['{numero} '],['minuti','minuto','ore','ora'],[' di ',' che '],['{testo}'])],
 sveglia:['quando suona la sveglia','a che ora suona la sveglia','a che ora è la sveglia','a che ora ho la sveglia'],
 'musica pausa':['metti in pausa la musica','metti in pausa','ferma la musica','pausa','spegni la musica','stoppa la musica','basta musica'],
 'musica riprendi':['riprendi la musica','fai ripartire la musica'],
 'musica successivo':['prossima canzone','canzone successiva','brano successivo','salta canzone','salta la canzone','cambia canzone','cambia la canzone','cambia brano','passa alla successiva','passa alla prossima','cambia canzone passa alla successiva','metti la prossima canzone','avanti canzone'],
 'musica precedente':['canzone precedente','brano precedente','torna alla canzone precedente'],
 'musica alza_volume':['più forte','musica più forte',...per(['alza ','aumenta '],POCO,VOL,['',' per favore'])],
 'musica abbassa_volume':['più piano','musica più piano',...per(['abbassa ','riduci '],POCO,VOL,['',' per favore'])],
 // "metti musica" passa dal modello: deve chiedere dove e ascoltare la risposta
 presentati:['presentati','skynet presentati','chi sei','tu chi sei','dimmi chi sei','come ti chiami','fai la presentazione','puoi presentarti','ti puoi presentare','ti presenti','presentati agli ospiti','presentati a tutti'],
 saluto:['skynet','ehi skynet','hey skynet','ei skynet','e i sky net','ciao skynet','ci sei'],
 'pc alza_volume':per(['alza il volume'],PC),'pc abbassa_volume':per(['abbassa il volume'],PC),
 'pc muto':['metti muto il pc','silenzia il pc','silenzia il computer'],'pc togli_muto':['togli il muto al pc','riattiva l\'audio del pc'],'pc blocca_pc':['blocca il pc','blocca il computer'],
};
const SATELLITE='assist_satellite.scainet_chiosco_assist_satellite';
const NUM="{'un':1,'uno':1,'una':1,'due':2,'tre':3,'quattro':4,'cinque':5,'sei':6,'sette':7,'otto':8,'nove':9,'dieci':10,'quindici':15,'venti':20,'trenta':30,'quaranta':40,'quarantacinque':45,'cinquanta':50,'sessanta':60}";
const ore=e=>`{{ ${e} }}`,di=t=>({set_conversation_response:t}),sc=(s,data)=>({action:'script.'+s,data,response_variable:'r'});
const caso=(ids,sequence)=>({conditions:[{condition:'trigger',id:ids}],sequence});
const auto={alias:'Skynet comandi rapidi',description:'Creata da Claude Code. Frasi comuni risolte subito, senza modello di linguaggio: funzionano anche con il PC spento.',mode:'parallel',max:5,conditions:[],
triggers:Object.entries(F).map(([id,command])=>({trigger:'conversation',id,command})),
actions:[{variables:{s:'{{ trigger.slots|default({}) }}'}},{choose:[
 caso(['crea','riempi','apri','stato','ordina'],[sc('skynet_foto',{azione:"{{ {'crea':'crea_album','riempi':'riempi_album'}.get(trigger.id, trigger.id) }}",album:"{{ s.album|default('') }}",quando:"{{ s.quando|default('') }}"}),di('{{ r.risultato }}')]),
 caso(['notifiche'],[sc('skynet_leggi_notifiche',{}),di("{% if not r.numero %}Non hai notifiche nuove.{% else %}{{ 'Hai una notifica.' if r.numero == 1 else 'Hai ' ~ r.numero ~ ' notifiche.' }}{% for n in r.notifiche[-5:] %} {{ n.da }}: {{ n.testo|string|replace('\\n',' ')|truncate(160, true, '…') }}{{ '' if n.testo|string|trim|regex_search('[.!?]$') else '.' }}{% endfor %}{% if r.restano %} {{ 'Ne resta una' if r.restano == 1 else 'Ne restano ' ~ r.restano }} da leggere.{% endif %}{% endif %}")]),
 caso(['presentati'],[di("Ciao, sono Skynet, l'intelligenza artificiale che gestisce l'automazione di questa casa. Se avete bisogno, chiedete pure a me: vi do una mano con luci e prese, musica, foto, promemoria e sveglie, notizie, oppure vi dico che tempo fa.")]),
 // a schermo spento il primo "hey Skynet" non dà segnali e viene ripetuto: dal satellite si risponde e si resta in ascolto
 caso(['saluto'],[{if:[{condition:'template',value_template:"{{ trigger.device_id is not none and trigger.device_id == device_id('"+SATELLITE+"') }}"}],then:[{action:'script.turn_on',target:{entity_id:'script.skynet_riascolta'}},di('')],else:[di('Dimmi.')]}]),
 caso(['promemoria'],[sc('skynet_elenco_promemoria',{}),di("{% if not r.promemoria %}Non hai promemoria.{% else %}{% for p in r.promemoria %}{% set d = as_datetime(p.quando, none) %}{{ p.testo }}{% if d %}, {{ {0:'oggi',1:'domani'}.get((d.date() - now().date()).days, 'il ' ~ d.day ~ '/' ~ d.month) }} alle {{ d.strftime('%H:%M') }}{% endif %}. {% endfor %}{% endif %}")]),
 caso(['ricorda'],[{variables:{n:`{% set t = s.numero|default('')|lower|trim %}{{ ${NUM}.get(t, t|int(0)) }}`,ora:"{{ trigger.sentence|lower|regex_search('(tra|fra) \\\\S+ or[ae]') }}"}},
  {if:[{condition:'template',value_template:'{{ n|int(0) > 0 }}'}],then:[sc('skynet_crea_promemoria',{testo:"{{ s.testo|default('')|trim|regex_replace('^(di|che) ', '') }}",tra_minuti:'{{ n|int * (60 if ora else 1) }}'}),di("{{ 'Va bene, te lo ricordo alle ' ~ as_datetime(r.quando).strftime('%H:%M') ~ ': ' ~ r.testo ~ '.' if r.creato else 'Non sono riuscito a creare il promemoria.' }}")],else:[di('Non ho capito tra quanto. Dimmi per esempio: ricordami di buttare la pasta tra 10 minuti.')]}]),
 caso(['sveglia'],[di(`{% set a = as_datetime(states('${S}'), none) %}{% if a and a > now() %}{% set l = as_local(a) %}La prossima sveglia è {{ {0:'oggi',1:'domani'}.get((l.date() - now().date()).days, 'il ' ~ l.day ~ '/' ~ l.month) }} alle {{ l.strftime('%H:%M') }}.{% else %}Non vedo sveglie sul telefono.{% endif %}`)]),
 caso(Object.keys(F).filter(k=>k.startsWith('musica')),[sc('skynet_musica',{azione:"{{ trigger.id.split(' ')[1] }}"}),di("{{ r.risultato|default('Fatto.') }}")]),
 caso(Object.keys(F).filter(k=>k.startsWith('pc')),[sc('skynet_comanda_pc',{azione:"{{ trigger.id.split(' ')[1] }}"}),di("{{ r.risultato|default('Fatto.') }}")]),
]}]};
const riascolta={alias:'Skynet riascolta',mode:'single',description:'Interno: dice "Dimmi" e riapre il microfono del chiosco.',sequence:[{delay:{milliseconds:50}},{action:'assist_satellite.start_conversation',target:{entity_id:SATELLITE},data:{start_message:'Dimmi.',preannounce:false}}]};
(async()=>{console.log('riascolta',(await api('POST','/api/config/script/config/skynet_riascolta',riascolta)).c);const r=await api('POST','/api/config/automation/config/skynet_comandi_rapidi',auto);console.log('comandi rapidi',r.c,Object.values(F).flat().length,'frasi',r.c==200?'':JSON.stringify(r.j).slice(0,400));if(r.c!=200)process.exit(1)})();
