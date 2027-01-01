// Lavori di Skynet sui file e sul PC. Prima prepara un piano e lo descrive; lo esegue solo conferma(), che il modello non può chiamare.
// Solo nelle cartelle personali. Niente comandi liberi, niente cancellazioni definitive dei file: vanno nel Cestino.
const fs=require('fs'),path=require('path'),os=require('os');const {execFile}=require('child_process');
const CASA=process.env.SKYNET_PROVA_CASA||os.homedir(),SCADE=120000,MAX=500,GIORNALE=path.join(process.env.SKYNET_PROVA_CASA||__dirname,'ultimo-riordino.json');
// secondo disco: solo la cartella personale, mai giochi e programmi che stanno sullo stesso disco
const DISCO=process.env.SKYNET_PROVA_CASA?process.env.SKYNET_PROVA_DISCO||'':'@@CARTELLA_DISCO@@',GRANDE=300*1048576;
const RADICI={desktop:'Desktop',scrivania:'Desktop',download:'Downloads',scaricati:'Downloads',documenti:'Documents',documents:'Documents',immagini:'Pictures',foto:'Pictures',pictures:'Pictures',video:'Videos',videos:'Videos',musica:'Music',music:'Music'};
const NOMI={Desktop:'Desktop',Downloads:'Download',Documents:'Documenti',Pictures:'Immagini',Videos:'Video',Music:'Musica'};
const TIPI={Immagini:'jpg jpeg png gif webp bmp svg heic tif tiff cr2 cr3 dng psd',Documenti:'pdf doc docx odt rtf txt md xls xlsx ods csv ppt pptx odp epub',Video:'mp4 mkv mov avi webm wmv m4v',Musica:'mp3 wav flac ogg m4a aac wma',Archivi:'zip 7z rar tar gz iso','Stampa 3D':'stl 3mf obj step stp gcode fcstd fcmacro fcbak',Programmi:'exe msi apk'};
const EST={};for(const [k,v] of Object.entries(TIPI))for(const e of v.split(' '))EST['.'+e]=k;
const MAI=/^(desktop\.ini|thumbs\.db|ntuser.*|~\$.*|\..*)$/i,NO_EST=new Set(['.lnk','.url','.crdownload','.part','.partial','.tmp','.download','.ini','.sys','.dll']);
const MESI='gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split(' ');
const piano=t=>String(t||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim();
const quanti=(n,u,p)=>n==1?u:`${n} ${p}`;
let attesa=null,incorso=null,ultimo='';
const suDisco=p=>{if(!DISCO)return false;const x=path.relative(DISCO,p);return !x||(!x.startsWith('..')&&!path.isAbsolute(x))};
function dentro(p){const r=fs.realpathSync(p);return [...Object.keys(NOMI).map(n=>path.join(CASA,n)),...(DISCO?[DISCO]:[])].some(c=>{let b;try{b=fs.realpathSync(c)}catch{return false}const x=path.relative(b,r);return !x||(!x.startsWith('..')&&!path.isAbsolute(x))})}
function cartella(t){
 const m=DISCO&&piano(t).replace(/\\/g,'/').match(/^(?:(?:sul |nel |il |su |in )?(?:disco |unita )(?:locale )?m|m:)(?:\/+|\s+|$)(.*)$/);
 if(m){if(!fs.existsSync(DISCO))throw Error('Il disco M non è collegato.');let p=DISCO;
  for(const [i,s] of m[1].split('/').filter(Boolean).entries()){const n=!i&&RADICI[s]||s,d=fs.readdirSync(p,{withFileTypes:true}).find(x=>x.isDirectory()&&piano(x.name)==piano(n));if(!d)throw Error('Non trovo la cartella '+t+'.');p=path.join(p,d.name)}
  if(!dentro(p))throw Error('Quella cartella non è tra quelle consentite.');return p}
 const parti=piano(t).replace(/^(la |il |i |sul |sulla |nel |nella |nei )?(cartella )?(dei |delle |del |di )?/,'').split(/[\\/]+/).filter(Boolean);
 if(!parti.length)throw Error('Dimmi quale cartella: Desktop, Download, Documenti, Immagini, Video o Musica.');
 let r=RADICI[parti[0]],resto=parti.slice(1);
 let p=r&&path.join(CASA,r);
 if(!p){                                                // nome di una sottocartella: si cerca al primo livello
  const l=[];for(const n of Object.keys(NOMI)){const b=path.join(CASA,n);if(fs.existsSync(b))for(const d of fs.readdirSync(b,{withFileTypes:true}))if(d.isDirectory()&&piano(d.name)==parti[0])l.push(path.join(b,d.name))}
  if(!l.length)throw Error('Non trovo la cartella '+t+'. Posso lavorare in Desktop, Download, Documenti, Immagini, Video e Musica, anche sul disco M.');
  if(l.length>1)throw Error('Ci sono più cartelle '+t+': dimmi anche dove si trova.');p=l[0]}
 for(const s of resto){const d=fs.readdirSync(p,{withFileTypes:true}).find(x=>x.isDirectory()&&piano(x.name)==s);if(!d)throw Error('Non trovo la cartella '+t+'.');p=path.join(p,d.name)}
 if(!fs.existsSync(p)||!dentro(p))throw Error('Quella cartella non è tra quelle consentite.');return p}
const nomeDi=p=>{const n=path.basename(p);if(p==DISCO)return 'disco M';return (path.dirname(p)==CASA||path.dirname(p)==DISCO)&&NOMI[n]?NOMI[n]+(suDisco(p)?' sul disco M':''):n+(suDisco(p)?' sul disco M':'')};
// "sul disco M" senza altro: stessa posizione, ma sotto la cartella personale di M
const gemella=c=>path.join(DISCO,path.relative(CASA,c));
const suM=t=>!!DISCO&&/^(sul |nel |il |su |in )?(disco |unita )(locale )?m$|^m:?[\\/]?$/.test(piano(t));
function misura(p){let n=0,b=0;const gira=q=>{for(const d of fs.readdirSync(q,{withFileTypes:true})){const f=path.join(q,d.name),s=fs.lstatSync(f);if(s.isSymbolicLink())throw Error('La cartella '+path.basename(p)+' contiene collegamenti: non la sposto.');if(s.isDirectory())gira(f);else{n++;b+=s.size}}};gira(p);return{n,b}}
const progetto=p=>['.git','node_modules','package.json'].some(x=>fs.existsSync(path.join(p,x)));
const spazio=p=>{const s=fs.statfsSync(p);return{liberi:s.bavail*s.bsize,totale:s.blocks*s.bsize}},giga=b=>Math.round(b/1073741824)+' giga';
function ciSta(l,p){while(!fs.existsSync(p))p=path.dirname(p);const b=l.reduce((a,x)=>a+x.peso,0);if(fs.statSync(l[0].f).dev!=fs.statSync(p).dev&&spazio(p).liberi<b*1.05+1073741824)throw Error('Sul disco di arrivo non c\'è abbastanza spazio.')}
function elenca(p){const l=[];for(const d of fs.readdirSync(p,{withFileTypes:true})){if(!d.isFile()||MAI.test(d.name)||NO_EST.has(path.extname(d.name).toLowerCase()))continue;
  const f=path.join(p,d.name),s=fs.lstatSync(f);if(Date.now()-s.mtimeMs<60000&&!process.env.SKYNET_PROVA_CASA)continue;l.push({f,nome:d.name,peso:s.size,ora:s.mtimeMs})}return l}      // appena scritti: forse ancora in uso
function filtra(l,cosa){const c=piano(cosa).replace(/^(i |gli |le |la |il |lo |tutti i |tutte le |tutti gli )?(file |files )?/,'').trim();if(/^(tutto|tutti|tutte|file)$/.test(c))return l;if(c.length<2)throw Error('Dimmi quali file: un tipo, come i PDF, o una parte del nome.');
 const g={immagini:'Immagini',foto:'Immagini',screenshot:'',documenti:'Documenti',video:'Video',musica:'Musica',canzoni:'Musica',archivi:'Archivi',zip:'',programmi:'Programmi',installer:'Programmi','stampa 3d':'Stampa 3D','modelli 3d':'Stampa 3D'}[c];
 if(g)return l.filter(x=>EST[path.extname(x.nome).toLowerCase()]==g);
 const e='.'+c.replace(/^\./,'');const per=l.filter(x=>path.extname(x.nome).toLowerCase()==e);return per.length?per:l.filter(x=>piano(x.nome).includes(c))}
function libero(p,presi){const e=path.extname(p),b=p.slice(0,p.length-e.length);let q=p,i=2;while(fs.existsSync(q)||presi.has(q.toLowerCase()))q=`${b} (${i++})${e}`;presi.add(q.toLowerCase());return q}
function nomeValido(n){n=String(n||'').trim();if(!n||n.length>100||/[<>:"/\\|?*\x00-\x1f]/.test(n)||/^\.+$|[. ]$/.test(n)||/^(con|prn|aux|nul|com\d|lpt\d)(\.|$)/i.test(n))throw Error('Il nome '+(n||'nuovo')+' non va bene per un file.');return n}
const peso=l=>{const m=l.reduce((a,x)=>a+x.peso,0)/1048576;return m>=1024?(m/1024).toFixed(1).replace('.',',')+' giga':Math.max(1,Math.round(m))+' mega'};
const esempi=l=>l.length<=3?l.map(x=>x.nome).join(', '):l.slice(0,2).map(x=>x.nome).join(', ')+` e altri ${l.length-2}`;
const ps=(codice,dati)=>new Promise((ok,no)=>{const p=execFile('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-Command','$ErrorActionPreference="Stop";[Console]::InputEncoding=[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false;$d=[Console]::In.ReadToEnd()|ConvertFrom-Json;'+codice],{windowsHide:true,timeout:80000},(e,o,x)=>e?no(Error((x||e.message).split('\n')[0].slice(0,200))):ok(o.trim()));p.stdin.end(JSON.stringify(dati||{}),'utf8')});
function proponi(testo,lavoro){attesa={lavoro,fino:Date.now()+SCADE};return `Non ho ancora toccato niente. Se confermi: ${testo[0].toLowerCase()+testo.slice(1)} Di' conferma oppure annulla: procedo?`}
const sposta=(l,dove)=>{const presi=new Set();return l.map(x=>({da:x.f,a:libero(path.join(dove(x),x.nome),presi),peso:x.peso,ora:x.ora,...(x.dir?{dir:true,n:x.n}:{})}))};
function limite(l){if(!l.length)throw Error('Non ho trovato file da toccare.');if(l.length>MAX)throw Error(`Sono ${l.length} file, più di ${MAX}: dimmi qualcosa di più preciso.`);return l}

const PREPARA={
 ordina_per_tipo(d){const c=cartella(d.cartella),l=limite(elenca(c)),g=x=>EST[path.extname(x.nome).toLowerCase()]||'Altro',n={};for(const x of l)n[g(x)]=(n[g(x)]||0)+1;
  return proponi(`In ${nomeDi(c)} sposto ${quanti(l.length,'un file','file')} in sottocartelle: ${Object.entries(n).map(([k,v])=>`${v} in ${k}`).join(', ')}. Cartelle e collegamenti restano dove sono.`,{tipo:'sposta',mosse:sposta(l,x=>path.join(c,g(x)))})},
 ordina_per_data(d){const c=cartella(d.cartella),l=limite(elenca(c)),g=x=>{const t=new Date(x.ora);return `${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')} ${MESI[t.getMonth()]}`},n=new Set(l.map(g));
  return proponi(`In ${nomeDi(c)} sposto ${quanti(l.length,'un file','file')} in ${quanti(n.size,'una cartella','cartelle')}, una per mese.`,{tipo:'sposta',mosse:sposta(l,x=>path.join(c,g(x)))})},
 sposta(d){const c=cartella(d.cartella),l=limite(filtra(elenca(c),d.cosa));let a;
  if(suM(d.destinazione)&&!suDisco(c))a=gemella(c);else try{a=cartella(d.destinazione)}catch(e){if(!/^Non trovo/.test(e.message))throw e;a=path.join(c,nomeValido(d.destinazione))}
  if(a==c)throw Error('I file sono già lì.');ciSta(l,a);return proponi(`Sposto ${quanti(l.length,'un file','file')} da ${nomeDi(c)} a ${nomeDi(a)}${fs.existsSync(a)?'':', una cartella nuova'}: ${esempi(l)}.`,{tipo:'sposta',mosse:sposta(l,()=>a)})},
 sposta_cartella(d){const c=cartella(d.cartella);if(path.dirname(c)==CASA||c==DISCO||path.dirname(c)==DISCO)throw Error('Non sposto le cartelle principali di Windows: dimmi una cartella che ci sta dentro, o di spostare tutti i file.');
  if(progetto(c))throw Error('La cartella '+path.basename(c)+' contiene un programma: spostandola smetterebbe di funzionare.');
  const base=suM(d.destinazione)&&!suDisco(c)?path.dirname(gemella(c)):cartella(d.destinazione);if(base==path.dirname(c))throw Error('La cartella è già lì.');
  const x=path.relative(c,base);if(!x||(!x.startsWith('..')&&!path.isAbsolute(x)))throw Error('Non posso spostare una cartella dentro se stessa.');
  const m=misura(c),l=[{f:c,nome:path.basename(c),peso:m.b,n:m.n,dir:true}];ciSta(l,base);
  return proponi(`Sposto la cartella ${path.basename(c)}, ${quanti(m.n,'un file','file')}, ${peso(l)}, in ${nomeDi(base)}.`,{tipo:'sposta',mosse:sposta(l,()=>base)})},
 libera_spazio(){if(!DISCO||!fs.existsSync(DISCO))throw Error('Il disco M non è collegato.');const l=[],per={};let fuori=0;
  for(const n of ['Downloads','Videos','Pictures','Music']){const c=path.join(CASA,n);if(!fs.existsSync(c)||!dentro(c)||suDisco(fs.realpathSync(c))||fs.statSync(c).dev!=fs.statSync(CASA).dev)continue;      // Download sta su F: non occupa C
   for(const x of elenca(c)){l.push({...x,base:gemella(c)});per[NOMI[n]]=(per[NOMI[n]]||0)+x.peso}
   for(const x of fs.readdirSync(c,{withFileTypes:true})){if(!x.isDirectory()||/^(\.|camera roll$|saved pictures$|screenshots$)/i.test(x.name))continue;const f=path.join(c,x.name);
    try{if(progetto(f))throw 0;const m=misura(f);if(!m.n)continue;l.push({f,nome:x.name,peso:m.b,n:m.n,dir:true,base:gemella(c)});per[NOMI[n]]=(per[NOMI[n]]||0)+m.b}catch{fuori++}}}
  const s=spazio(CASA);if(!l.length)return `Download, Video, Immagini e Musica sono già a posto: non c'è niente da spostare sul disco M. Sul disco C restano liberi ${giga(s.liberi)}.`;
  limite(l);ciSta(l,DISCO);return proponi(`Sposto sul disco M ${quanti(l.length,'un elemento','elementi')}, ${peso(l)}, da ${Object.keys(per).join(', ')}.${fuori?` Lascio dove ${fuori==1?'sta una cartella':`stanno ${fuori} cartelle`} di programmi o con collegamenti.`:''}`,{tipo:'sposta',mosse:sposta(l,x=>x.base)})},
 spazio_dischi(){const c=spazio(CASA);let t=`Sul disco C restano liberi ${giga(c.liberi)} su ${giga(c.totale)}`;if(DISCO&&fs.existsSync(DISCO)){const m=spazio(DISCO);t+=`, sul disco M ${giga(m.liberi)} su ${giga(m.totale)}`}
  return t+'.'+(incorso?` Sto ancora spostando ${incorso}.`:ultimo?' Ultimo spostamento: '+ultimo:'')},
 rinomina(d){const c=cartella(d.cartella),l=filtra(elenca(c),d.cosa);if(l.length!=1)throw Error(l.length?`Ci sono ${l.length} file simili: ${esempi(l)}. Dimmi il nome più preciso.`:'Non trovo quel file.');
  const e=path.extname(l[0].nome);let n=nomeValido(d.destinazione);if(path.extname(n).toLowerCase()!=e.toLowerCase())n+=e;return proponi(`Rinomino ${l[0].nome} in ${n}.`,{tipo:'sposta',mosse:[{da:l[0].f,a:libero(path.join(c,n),new Set()),peso:l[0].peso,ora:l[0].ora}]})},
 crea_cartella(d){const c=cartella(d.cartella),p=path.join(c,nomeValido(d.destinazione||d.cosa));if(fs.existsSync(p))throw Error('Quella cartella esiste già.');return proponi(`Creo la cartella ${path.basename(p)} in ${nomeDi(c)}.`,{tipo:'cartella',p})},
 cestina(d){const c=cartella(d.cartella),l=limite(filtra(elenca(c),d.cosa));return proponi(`Metto nel Cestino ${quanti(l.length,'un file','file')} da ${nomeDi(c)}, ${peso(l)}: ${esempi(l)}.`,{tipo:'cestina',l})},
 cerca(d){const zone=d.cartella?[cartella(d.cartella)]:[...Object.keys(NOMI).map(n=>path.join(CASA,n)),...(DISCO?[DISCO]:[])].filter(p=>fs.existsSync(p)),l=[],fine=Date.now()+8000;
  const gira=(p,k)=>{if(k>5||Date.now()>fine||l.length>20000)return;let v;try{v=fs.readdirSync(p,{withFileTypes:true})}catch{return}try{l.push(...elenca(p))}catch{}for(const x of v)if(x.isDirectory()&&!/^(\.|node_modules$)/.test(x.name))gira(path.join(p,x.name),k+1)};zone.forEach(z=>gira(z,0));
  const r=filtra(l,d.cosa);if(!r.length)return 'Non ho trovato file con quel nome.';return `Ho trovato ${quanti(r.length,'un file','file')}: ${r.sort((a,b)=>b.ora-a.ora).slice(0,3).map(x=>`${x.nome} in ${nomeDi(path.dirname(x.f))}`).join(', ')}${r.length>3?' e altri':''}.`},
 annulla_riordino(){let g;try{g=JSON.parse(fs.readFileSync(GIORNALE,'utf8'))}catch{throw Error('Non ci sono spostamenti da annullare.')}
  return proponi(`Rimetto ${quanti(g.mosse.length,'un file','file')} dove ${g.mosse.length==1?'era':'erano'} prima dell'ultimo spostamento.`,{tipo:'indietro',g})},
 async svuota_cestino(){const n=+(await ps('(New-Object -ComObject Shell.Application).Namespace(10).Items().Count'));if(!n)return 'Il Cestino è già vuoto.';return proponi(`Svuoto il Cestino: ${quanti(n,'un elemento','elementi')}, cancellati per sempre.`,{tipo:'svuota'})},
 async chiudi_programma(d){const q=piano(d.cosa);if(q.length<2)throw Error('Dimmi quale programma chiudere.');
  const l=JSON.parse(await ps('ConvertTo-Json @(Get-Process|Where-Object{$_.MainWindowHandle -ne 0}|ForEach-Object{@{id=$_.Id;nome=$_.ProcessName;titolo=$_.MainWindowTitle;desc="$($_.Description)"}}) -Compress')).filter(x=>!/^(explorer|textinputhost|applicationframehost|skynetglobo)$/i.test(x.nome)&&!/^skynet$/i.test(x.titolo)&&piano(x.nome+' '+x.desc).includes(q));
  if(!l.length)throw Error('Non vedo aperto '+d.cosa+'.');return proponi(`Chiudo ${[...new Set(l.map(x=>x.desc||x.nome))].slice(0,3).join(', ')}. Se c'è lavoro non salvato il programma te lo chiederà.`,{tipo:'chiudi',ids:l.map(x=>({id:x.id,nome:x.nome}))})},
 spegni_pc(){return proponi('Spengo il PC.',{tipo:'corrente',arg:['/s','/t','20'],testo:"Il PC si spegne tra 20 secondi. Per fermarlo di' annulla."})},
 riavvia_pc(){return proponi('Riavvio il PC.',{tipo:'corrente',arg:['/r','/t','20'],testo:"Il PC si riavvia tra 20 secondi. Per fermarlo di' annulla."})},
};
function uguale(m){try{const s=fs.lstatSync(m.da||m.f);if(m.dir){const x=misura(m.da);return s.isDirectory()&&x.n==m.n&&x.b==m.peso&&dentro(path.dirname(m.da))}return s.isFile()&&s.size==m.peso&&s.mtimeMs==m.ora&&dentro(path.dirname(m.da||m.f))}catch{return false}}
// tra dischi diversi: copia, controlla, e solo dopo toglie l'originale
async function copia(da,a,dir){
 if(!dir){const s=fs.lstatSync(da);await fs.promises.copyFile(da,a,fs.constants.COPYFILE_EXCL);await fs.promises.utimes(a,s.atime,s.mtime);const x=fs.lstatSync(a),y=fs.lstatSync(da);if(x.size!=s.size||y.size!=s.size||y.mtimeMs!=s.mtimeMs)throw Error('copia diversa');return}
 await fs.promises.mkdir(a);for(const d of await fs.promises.readdir(da,{withFileTypes:true}))await copia(path.join(da,d.name),path.join(a,d.name),d.isDirectory());
 const s=fs.lstatSync(da);await fs.promises.utimes(a,s.atime,s.mtime)}
async function trasferisci(m,a){try{await fs.promises.rename(m.da,a);return}catch(e){if(e.code!='EXDEV')throw e}
 try{await copia(m.da,a,m.dir);if(m.dir){const x=misura(a);if(x.n!=m.n||x.b!=m.peso)throw Error('copia diversa')}if(!uguale(m))throw Error('cambiato')}catch(e){if(e.code!='EEXIST')await fs.promises.rm(a,{recursive:true,force:true});throw e}
 // l'originale si toglie in un colpo solo: se è in uso il cambio di nome fallisce e resta intero
 const via=m.da+'.skynet-spostato';try{await fs.promises.rename(m.da,via)}catch(e){await fs.promises.rm(a,{recursive:true,force:true});throw e}
 await fs.promises.rm(via,{recursive:true,force:true,maxRetries:3})}
async function muovi(mosse,nuove){const fatte=[];let saltati=0;const presi=new Set();
 for(const m of mosse){try{const dir=path.dirname(m.a);if(!uguale(m)){saltati++;continue}
   const manca=[];for(let p=dir;!fs.existsSync(p);p=path.dirname(p))manca.unshift(p);
   if(!dentro(manca.length?path.dirname(manca[0]):dir)){saltati++;continue}for(const p of manca){fs.mkdirSync(p);nuove.push(p)}
   const a=libero(m.a,presi);await trasferisci(m,a);fatte.push({...m,a,...(m.dir?{}:{ora:fs.lstatSync(a).mtimeMs})})}catch(e){saltati++;console.log('saltato',e.code||e.message)}}
 return {fatte,saltati}}
const coda=n=>n?` ${quanti(n,'Un file saltato','file saltati')} perché in uso o cambiati nel frattempo.`:'';
const FAI={
 async sposta(w){const nuove=[],{fatte,saltati}=await muovi(w.mosse,nuove);if(fatte.length)fs.writeFileSync(GIORNALE,JSON.stringify({mosse:fatte,nuove}));return `Fatto: ${quanti(fatte.length,'un elemento sistemato','elementi sistemati')}.${coda(saltati)}`},
 async indietro(w){const {fatte,saltati}=await muovi(w.g.mosse.map(m=>({...m,da:m.a,a:m.da})),[]);for(const c of (w.g.nuove||[]).reverse())try{fs.rmdirSync(c)}catch{}      // toglie solo cartelle create da Skynet e rimaste vuote
  if(!saltati)fs.rmSync(GIORNALE,{force:true});return `Fatto: ${quanti(fatte.length,'un file rimesso','file rimessi')} al suo posto.${coda(saltati)}`},
 cartella(w){fs.mkdirSync(w.p);return 'Cartella creata.'},
 async cestina(w){const l=w.l.filter(uguale);if(!l.length)return 'I file sono cambiati nel frattempo: non ho toccato niente.';
  await ps('Add-Type -AssemblyName Microsoft.VisualBasic;foreach($f in $d.l){try{[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($f,"OnlyErrorDialogs","SendToRecycleBin")}catch{}}',{l:l.map(x=>x.f)});
  const n=l.filter(x=>!fs.existsSync(x.f)).length;return `Fatto: ${quanti(n,'un file','file')} nel Cestino.${coda(w.l.length-n)}`},
 async svuota(){await ps('Clear-RecycleBin -Force -ErrorAction SilentlyContinue;"ok"');return 'Cestino svuotato.'},
 async chiudi(w){await ps('foreach($x in $d.l){$p=Get-Process -Id $x.id -ErrorAction SilentlyContinue;if($p -and $p.ProcessName -eq $x.nome){$null=$p.CloseMainWindow()}};"ok"',{l:w.ids});return 'Ho chiesto al programma di chiudersi.'},
 corrente(w){return new Promise((ok,no)=>execFile('shutdown.exe',w.arg,{windowsHide:true},e=>e?no(Error('Windows non ha accettato il comando.')):ok(w.testo)))},
};
exports.OPERAZIONI=Object.keys(PREPARA);
exports.prepara=async d=>{if(incorso&&!['spazio_dischi','cerca'].includes(d.operazione))throw Error(`Sto ancora spostando ${incorso}: aspetta che finisca.`);attesa=null;if(!Object.hasOwn(PREPARA,d.operazione))throw Error('Non so fare questa operazione.');return PREPARA[d.operazione](d)};
exports.conferma=async()=>{const w=attesa;attesa=null;if(!w)return "Non c'è niente da confermare.";if(Date.now()>w.fino)return 'È passato troppo tempo: chiedimelo di nuovo.';const v=w.lavoro,l=v.mosse||v.g?.mosse||[],b=l.reduce((a,x)=>a+x.peso,0);
 // spostamenti lunghi: la voce non può aspettare, il lavoro prosegue da solo
 if(b<GRANDE||!l.some(m=>!stessoDisco(m,v.g)))return FAI[v.tipo](v);
 incorso=peso(l);ultimo='';FAI[v.tipo](v).then(t=>{ultimo=t},e=>{ultimo='non riuscito.';console.log('spostamento',e.message)}).finally(()=>{incorso=null;console.log(new Date().toISOString(),'spostamento finito',ultimo)});
 return `Ho iniziato a spostare ${incorso}. Ci vorrà un po': non spegnere il PC. Per sapere a che punto sono chiedimi quanto spazio c'è.`};
function stessoDisco(m,indietro){const d=p=>{while(!fs.existsSync(p))p=path.dirname(p);return fs.statSync(p).dev};try{return d(m.da)==d(m.a)}catch{return true}}
exports.annulla=async()=>{const c=!!attesa;attesa=null;const s=process.env.SKYNET_PROVA_CASA?false:await new Promise(ok=>execFile('shutdown.exe',['/a'],{windowsHide:true},e=>ok(!e)));return s?'Spegnimento annullato.':c?'Va bene, non faccio niente.':"Non c'è niente da annullare."};
