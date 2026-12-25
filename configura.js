// Copia i sorgenti in pronto/ e sostituisce i segnaposto @@NOME@@ con i valori di config.json. I sorgenti non cambiano.
const fs = require('fs'), path = require('path');
const Q = __dirname, FUORI = path.join(Q, 'pronto');
if (!fs.existsSync(path.join(Q, 'config.json'))) { console.log('Copia config.esempio.json in config.json e compilalo.'); process.exit(1); }
const C = JSON.parse(fs.readFileSync(path.join(Q, 'config.json'), 'utf8')), mancano = new Set();
let n = 0;
const copia = (da, a) => {
  if (fs.statSync(da).isDirectory()) { fs.mkdirSync(a, { recursive: true }); for (const f of fs.readdirSync(da)) copia(path.join(da, f), path.join(a, f)); return; }
  const b = fs.readFileSync(da);
  n++;
  if (b.includes(0)) { fs.writeFileSync(a, b); return; }      // immagini, icone e caratteri: copiati uguali
  fs.writeFileSync(a, b.toString('latin1').replace(/@@([A-Z]+(?:_[A-Z]+)*)@@/g, (t, k) => {
    if (typeof C[k] !== 'string' || !C[k]) { mancano.add(k); return t; }
    return Buffer.from(C[k], 'utf8').toString('latin1');
  }), 'latin1');
};
for (const d of ['pc', 'raspberry', 'homeassistant', 'app-foto']) copia(path.join(Q, d), path.join(FUORI, d));
if (mancano.size) { console.log('Mancano in config.json:', [...mancano].join(', ')); process.exit(1); }
console.log(n + ' file pronti in pronto/');
