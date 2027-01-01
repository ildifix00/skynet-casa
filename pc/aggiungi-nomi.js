// Aggiunge i secondi nomi ("accendi camera", "salotto", "ufficio", "scala") all'automazione che c'è già in Home Assistant, senza toccare il resto. Si può rilanciare.
const {api}=require('./ha.js');const P='/api/config/automation/config/skynet_accendi_voce';
const NOMI={camera:[['la ','camera'],['la ','camera da letto']],salottino:[['il ','salotto'],["l'",'ufficio']],corridoio:[['la ','scala'],['le ','scale']]};
const V={on:['accendi','accendimi','accenni','accende','attiva'],off:['spegni','spegnimi','spegne','disattiva']},L=['accendi','metti'],LC=[...L,'imposta','regola','porta','abbassa','alza'];
(async()=>{const r=await api('GET',P);if(r.c!=200)throw Error('automazione non trovata: '+r.c);const c=r.j,T=c.triggers||c.trigger;const tutte=new Set(T.flatMap(t=>[].concat(t.command||[])));const prima=tutte.size;
const metti=(id,ff)=>{const t=T.find(t=>t.id==id);if(!t){console.log('salto',id);return}t.command=[].concat(t.command||[]);for(const f of ff)if(!tutte.has(f)){tutte.add(f);t.command.push(f)}};
for(const [k,nn] of Object.entries(NOMI)){const con=vv=>vv.flatMap(v=>nn.flatMap(([a,n])=>[`${v} ${n}`,`${v} ${a}${n}`]));
 for(const s in V)metti(s+'|'+k,con(V[s]));metti('perc|'+k,con(k=='corridoio'?LC:L).flatMap(b=>[b+' al {n}',b+' a {n}']))}
if(tutte.size>prima){const s=await api('POST',P,c);if(s.c!=200)throw Error(JSON.stringify(s.j).slice(0,300))}
console.log('secondi nomi:',tutte.size-prima,'frasi nuove,',tutte.size,'in tutto')})().catch(e=>{console.log('errore',e.message);process.exit(1)});
