// Funzioni comuni per parlare con Home Assistant. Il token resta in .claude.json.
const fs=require('fs'),os=require('os'),path=require('path');
const s=JSON.parse(fs.readFileSync(path.join(os.homedir(),'.claude.json'),'utf8')).mcpServers['home-assistant'];
const A=s.headers.Authorization,B=new URL(s.url).origin;
exports.sleep=ms=>new Promise(r=>setTimeout(r,ms));
exports.api=async(m,p,b,to=25000)=>{const r=await fetch(B+p,{method:m,headers:{Authorization:A,'Content-Type':'application/json'},body:b&&JSON.stringify(b),signal:AbortSignal.timeout(to)});const t=await r.text();let j;try{j=JSON.parse(t)}catch{j=t}return{c:r.status,j}};
exports.ws=async()=>{const w=new WebSocket(B.replace('http','ws')+'/api/websocket');let n=1;const q={},ev={};
await new Promise((ok,no)=>{w.onerror=()=>no(Error('ws'));w.onmessage=e=>{const m=JSON.parse(e.data);if(m.type=='auth_required')w.send(JSON.stringify({type:'auth',access_token:A.replace(/^Bearer /,'')}));else if(m.type=='auth_ok')ok();else if(m.type=='event'&&ev[m.id])ev[m.id](m.event);else if(q[m.id])q[m.id](m)}});
return{call:o=>new Promise(r=>{const id=n++;q[id]=r;w.send(JSON.stringify({id,...o}))}),sub:async t=>{const id=n;const r=await new Promise(r=>{n++;q[id]=r;w.send(JSON.stringify({id,type:'subscribe_events',event_type:t}))});if(!r.success)throw Error('iscrizione rifiutata');return id},on:(id,f)=>{ev[id]=f},close:()=>w.close()}};
