// Backup automatico di Home Assistant ogni notte alle 4:45: ne resta uno solo, il vecchio si cancella dopo quello nuovo. La copia sul disco da 1 TB la fa backup/copia.sh.
const {ws}=require('./ha.js');(async()=>{const w=await ws();
const r=await w.call({type:'backup/config/update',create_backup:{agent_ids:['backup.local'],include_database:true,password:null},retention:{copies:1,days:null},schedule:{recurrence:'daily',time:'04:45:00'},automatic_backups_configured:true});console.log('programma',r.success,r.error?.message||'');
if(r.success&&process.argv[2]=='adesso'){console.log('avvio',(await w.call({type:'backup/generate_with_automatic_settings'})).success);for(let i=0;i<40;i++){await new Promise(s=>setTimeout(s,1500));const b=(await w.call({type:'backup/info'})).result;if(b.state=='idle'&&b.backups.length){console.log(b.backups.map(x=>[x.name,x.date,JSON.stringify(x.agents)]),b.last_completed_automatic_backup);break}}}
w.close();if(!r.success)process.exit(1)})();
