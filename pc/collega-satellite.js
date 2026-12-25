// Collega a Home Assistant il satellite vocale del chiosco (ESPHome su 127.0.0.1:6053). Si può rilanciare senza danni.
const {api,sleep}=require('./ha.js');(async()=>{
const e=(await api('GET','/api/config/config_entries/entry?domain=esphome')).j;
if(Array.isArray(e)&&e.length)console.log('già presente',e.map(x=>x.title+' '+x.state).join(', '));
else{const f=await api('POST','/api/config/config_entries/flow',{handler:'esphome'});let r=await api('POST','/api/config/config_entries/flow/'+f.j.flow_id,{host:'127.0.0.1',port:6053});
if(r.j.type=='form'&&r.j.step_id=='discovery_confirm')r=await api('POST','/api/config/config_entries/flow/'+f.j.flow_id,{});
console.log('aggiunta',r.c,r.j.type,r.j.step_id||'',JSON.stringify(r.j.errors||r.j.reason||r.j.title));await sleep(5000)}
for(const x of (await api('GET','/api/states')).j)if(/scainet_chiosco|lva|assist_satellite/.test(x.entity_id))console.log(x.entity_id,'=',x.state,x.attributes.options?JSON.stringify(x.attributes.options):'');
})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
