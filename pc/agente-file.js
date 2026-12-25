// Secondo agente di Skynet sul PC: file e azioni che richiedono conferma (pc-file.js), aiuto guidato sullo schermo (guida.js). Un solo lavoro alla volta.
const {ws,sleep}=require('./ha.js');const F={...require('./pc-file.js'),...require('./guida.js')};
const T=(p,ms)=>Promise.race([p,sleep(ms).then(()=>{throw Error('timeout')})]);let fila=Promise.resolve();
(async()=>{for(;;){let w;try{w=await T(ws(),15000);const fire=(t,d)=>w.call({type:'fire_event',event_type:t,event_data:d});
 w.on(await w.sub('skynet_pc_file'),ev=>{const {id,fase,...d}=ev.data;fila=fila.then(async()=>{let att=null;const tm=setTimeout(()=>{att=fire('skynet_pc_risposta',{id,stato:'attendi'}).then(()=>sleep(400))},1500);
  let out;try{if(!['prepara','conferma','annulla','aiuta','avanti','basta'].includes(fase))throw Error('Richiesta non valida.');out={ok:true,testo:await F[fase](d)}}catch(e){out={ok:false,testo:/^(E[A-Z]+:|Cannot|Unexpected)/.test(e.message)?'Non riesco a leggere quella cartella.':e.message}}
  clearTimeout(tm);await (att||sleep(300));await fire('skynet_pc_risposta',{id,stato:'fatto',...out});console.log(new Date().toISOString(),fase,d.operazione||'',out.ok)}).catch(e=>console.log(e.message))});
 console.log(new Date().toISOString(),'collegato');for(;;){await sleep(20000);await T(w.call({type:'ping'}),10000)}
}catch(e){console.log(new Date().toISOString(),e.message);try{w&&w.close()}catch{}await sleep(5000)}}})();
