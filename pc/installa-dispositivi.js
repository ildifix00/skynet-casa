// Nomi, alias e visibilità dei dispositivi in Home Assistant: un solo comando per ogni luce, senza doppioni.
const {ws}=require('./ha.js');
// Il nome sta sul dispositivo e quello dell'entità resta vuoto: Home Assistant li unisce, e con due nomi verrebbe un doppione.
const DISPOSITIVI={'switch.camera':'Luce camera','switch.salottino_ufficio':'Salottino ufficio'};
const luce=(...z)=>z.flatMap(([n,di])=>[n,'luce '+n,'luci '+n,'luce '+di,'luci '+di]);
const MOSTRA={
'light.luci_corridoio':['Luci corridoio',[...luce(['corridoio','del corridoio']),'luci scala','luce scala','scala']],
'switch.camera':['',luce(['camera','della camera'],['camera da letto','della camera da letto'])],
'switch.salottino_ufficio':['',[...luce(['salottino','del salottino'],['salotto','del salotto'],['ufficio',"dell'ufficio"]),'salottino ufficio','luce salottino ufficio','luci salottino ufficio']],
'switch.ciabatta_interruttore_3':[null,[null,'stampante','stampante 3D','stampante tre d']],
'switch.ciabatta_interruttore':[null,[null,'Ciabatta','Channel 1','Channel uno','canale 1','canale uno']],
'switch.ciabatta_interruttore_2':[null,[null,'Ciabatta','Channel 2','Channel due','canale 2','canale due']]};
// Restano nel gruppo o come riserva, ma nascosti: cancellarli romperebbe il gruppo.
const NASCONDI={'light.corridoio':'Corridoio lampadina 1','light.innr_rb_243_2':'Corridoio lampadina 2','media_player.tv_del_soggiorno_2':'TV del soggiorno (Cast)'};
(async()=>{const w=await ws();
const up=async(entity_id,o)=>console.log(entity_id,(await w.call({type:'config/entity_registry/update',entity_id,...o})).success);
const ex=(entity_ids,should_expose)=>w.call({type:'homeassistant/expose_entity',assistants:['conversation'],entity_ids,should_expose});
const reg=(await w.call({type:'config/entity_registry/list'})).result;
for(const [e,name_by_user] of Object.entries(DISPOSITIVI))console.log(name_by_user,(await w.call({type:'config/device_registry/update',device_id:reg.find(x=>x.entity_id==e).device_id,name_by_user})).success);
for(const [e,[name,aliases]] of Object.entries(MOSTRA))await up(e,{name,aliases,hidden_by:null});
for(const [e,name] of Object.entries(NASCONDI))await up(e,{name,hidden_by:'user'});
await ex(Object.keys(MOSTRA).filter(e=>!e.startsWith('switch.')),true);      // le prese no: vedi installa-accendi.js
await ex(Object.keys(NASCONDI),false);w.close()})().catch(e=>{console.log('errore',e.message);process.exit(1)});
