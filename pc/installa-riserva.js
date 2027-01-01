// Assistente di riserva (Gemini, a PC spento): stesse istruzioni del cervello sul PC, senza la memoria personale, che non deve uscire di casa.
const {api}=require('./ha.js');let T=require('./installa-cervello.js').TESTO;T=T.slice(0,T.indexOf('{% set mem'));
(async()=>{const u='/api/config/config_entries/subentries/flow';const f=(await api('POST',u,{handler:['@@ID_GEMINI@@','conversation'],subentry_id:'@@ID_GEMINI_AGENTE@@'})).j;
if(!f.data_schema)throw Error(JSON.stringify(f).slice(0,300));
const d={};for(const c of f.data_schema){const v=c.description?.suggested_value??c.default;if(v!==undefined&&v!==null)d[c.name]=v}
const i=(d.prompt||'').indexOf("\n{% set n = states('todo.notifiche_skynet')");if(i<0||T.length<500||/\{[%{]/.test(T)){await api('DELETE',u+'/'+f.flow_id);throw Error('istruzioni diverse dal previsto: non tocco nulla')}
d.prompt=T+d.prompt.slice(i);d.recommended=false;
// con i filtri predefiniti bloccava anche "dimmi una curiosità sui gatti"
for(const k of ['harassment','hate','sexual','dangerous'])d[k+'_block_threshold']='BLOCK_ONLY_HIGH';
let r=(await api('POST',u+'/'+f.flow_id,d)).j;if(r.type=='form')r=(await api('POST',u+'/'+f.flow_id,d)).j;console.log('riserva',r.type,r.reason||r.step_id||'',JSON.stringify(r.errors||''))})().catch(e=>{console.log('errore',e.message);process.exitCode=1});
