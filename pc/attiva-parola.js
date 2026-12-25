// Attiva "Skynet" come seconda parola del chiosco, accanto a "Hey Skynet".
const {api,sleep}=require('./ha.js');(async()=>{const P='scainet_chiosco_',st=async e=>(await api('GET','/api/states/'+e)).j;
let s;for(let i=0;i<15;i++){s=await st('select.'+P+'wake_word_2');if(s.attributes?.options?.includes('Skynet (OWW)'))break;await sleep(1000)}
if(!s.attributes?.options?.includes('Skynet (OWW)'))throw Error('Skynet non è tra le parole disponibili');
await api('POST','/api/services/select/select_option',{entity_id:s.entity_id,option:'Skynet (OWW)'});await sleep(3000);
await api('POST','/api/services/number/set_value',{entity_id:'number.'+P+'wake_word_2_sensitivity',value:0.5});await sleep(2000);
for(const e of ['select.'+P+'wake_word','select.'+P+'wake_word_2','select.'+P+'assistant_2','number.'+P+'wake_word_1_sensitivity','number.'+P+'wake_word_2_sensitivity','assist_satellite.'+P+'assist_satellite'])console.log(e,'=',(await st(e)).state)
})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
