// La casa in 3D: mansarda, piano terra e seminterrato casa di esempio, 10 x 8 m: metti la tua in PIANI.
// Nessuna libreria: WebGL2. Si ferma quando il pannello è chiuso. Idea presa da J.A.R.V.I.S. MARK III di Andrea Buzzatti, codice scritto da capo.
// const c = Casa3D(contenitore, stanza => ...); c.avvia(); c.ferma(); c.piano(-1 tutta | 0 seminterrato | 1 piano terra | 2 mansarda); c.dati(d.casa, d.tv); c.colore([r,g,b]); c.scegli(stanza | null)
"use strict";
(() => {
  const L = 10, P = 8, ALTO = 1.35;                    // muri tagliati bassi, per vedere dentro
  // muri: [x0, z0, x1, z1, aperture...]; apertura: [da, a, "p" porta | "f" finestra] lungo il muro. x verso destra, z verso il basso del disegno
  // mobili: [x0, z0, x1, z1, altezza, da terra, acceso]; acceso: 1 TV, 2 stampante 3D, 3 sempre acceso, 4 acquario
  // tetto: altezza del muro in gronda e al colmo (abbassate un po' dal vero, per vedere dentro); i muri e i mobili seguono la pendenza
  const sedia = (x, z, v) => [[x - .22, z - .22, x + .22, z + .22, .08, .4], v == "n" ? [x - .2, z - .24, x + .2, z - .17, .5, .48] : v == "s" ? [x - .2, z + .17, x + .2, z + .24, .5, .48] : v == "o" ? [x - .24, z - .2, x - .17, z + .2, .5, .48] : [x + .17, z - .2, x + .24, z + .2, .5, .48], [x - .04, z - .04, x + .04, z + .04, .4]];
  // CASA DI ESEMPIO: cambia stanze e misure con le tue. Le entità in "cose" accendono la stanza quando la luce è accesa.
  const PIANI = [
    {nome: "Seminterrato", tetto: {gronda: 2, colmo: 2, z: 4, davanzale: 1.3},
      muri: [[0, 0, L, 0, [2, 2.8, "f"]], [0, P, L, P, [7, 8.5, "p"]], [0, 0, 0, P], [L, 0, L, P], [5, 0, 5, P, [3.5, 4.4, "p"]]],
      stanze: [{nome: "Cantina", r: [[0, 0, 5, P]], et: [2.5, 4]}, {nome: "Lavanderia", r: [[5, 0, L, P]], et: [7.5, 4]}],
      mobili: [[.1, 1, .7, 4, 1.6], [9.2, 1, 9.9, 1.7, .85], [9.2, 1.8, 9.9, 2.5, .85]], cilindri: [[6, 1, .35, 1.3]], linee: [], scritte: [["lavatrice", 9.3, 1.3]], scale: []},
    {nome: "Piano terra", tetto: {gronda: 2, colmo: 2, z: 4, davanzale: .7},
      muri: [[0, 0, L, 0, [1, 2, "f"], [7, 8, "f"]], [0, P, L, P, [2, 3, "p"], [7, 8.5, "f"]], [0, 0, 0, P], [L, 0, L, P], [6, 0, 6, P, [4, 5.2, "a"]], [6, 3, L, 3, [6.5, 7.3, "p"]]],
      stanze: [{nome: "Salone", r: [[0, 0, 6, P]], et: [3, 5]}, {nome: "Bagno", r: [[6, 0, L, 3]], et: [8, 1.5]}, {nome: "Cucina", r: [[6, 3, L, P]], et: [8, 6]}],
      mobili: [[1, 3, 1.9, 5.4, .42], [.8, 3, 1, 5.4, .78], [5.6, 3, 5.9, 5, .4], [5.72, 3.4, 5.8, 4.6, .7, .45, 1], [7.4, 4.6, 8.8, 5.6, .06, .69], [9.4, 3.2, 9.95, 7, .85]], cilindri: [], linee: [], scritte: [["TV", 5.7, 4]],
      scale: [0, 1, 2, 3, 4, 5, 6].map(i => [2 + i * .35, .1, 2.35 + i * .35, 1, .25 * (i + 1)])},
    {nome: "Mansarda", tetto: {gronda: .98, colmo: 2.25, z: 4},
      muri: [[0, 0, L, 0, [1, 2, "f"]], [0, P, L, P, [1, 2, "f"], [7, 8, "f"]], [0, 0, 0, P], [L, 0, L, P], [0, 4, L, 4, [1.5, 2.3, "p"], [6.5, 7.3, "p"]], [5, 4, 5, P]],
      stanze: [{nome: "Camera", r: [[0, 4, 5, P]], et: [2.5, 6], cose: ["switch.camera"]}, {nome: "Salottino ufficio", r: [[5, 4, L, P]], et: [7.5, 6], cose: ["switch.salottino_ufficio"]}, {nome: "Corridoio", r: [[0, 0, L, 4]], et: [5, 2.5], cose: ["light.luci_corridoio"]}],
      mobili: [[.2, 5, 2.2, 6.6, .45], [6, 7, 8, 7.7, .72]], cilindri: [], linee: [], scritte: [], scale: []}];
  // "lume": quali cose illuminano la stanza; se manca, tutte
  const STANZE = []; PIANI.forEach((p, n) => p.stanze.forEach(s => { s.piano = n; s.n = STANZE.length; s.et = s.et || [(s.r[0][0] + s.r[0][2]) / 2, (s.r[0][1] + s.r[0][3]) / 2]; STANZE.push(s); }));
  const dentro = (n, x, z) => PIANI[n].stanze.find(s => s.r.some(r => x >= r[0] && x <= r[2] && z >= r[1] && z <= r[3])) || (b => b && PIANI[n].stanze.find(s => s.nome == b[4]))((PIANI[n].buchi || []).find(r => x >= r[0] && x <= r[2] && z >= r[1] && z <= r[3]));

  // vertice: x y z | tipo (0 pavimento, 1 mobile, 2 muro, 3 filo), stanza, luce, acceso
  function geometria(p, n) {
    const pieni = [], veli = [], fili = [], T = p.tetto;
    const cima = z => T ? T.colmo - (T.colmo - T.gronda) * (z < T.z ? (T.z - z) / T.z : (z - T.z) / (P - T.z)) : ALTO, F0 = T ? T.davanzale || .25 : .55, PORTA = 1.75;
    const quad = (l, a, b, c, d, v) => { for (const q of [a, b, c, a, c, d]) l.push(...q, ...v); };
    const filo = (a, b, s, luce, acc = 0) => fili.push(...a, 3, s, luce, acc, ...b, 3, s, luce, acc);
    const scatola = (x0, z0, x1, z1, y0, y1, s, acc = 0, luce = .5) => {
      const v = l => [1, s, l, acc], A = [x0, y0, z0], B = [x1, y0, z0], C = [x1, y0, z1], D = [x0, y0, z1], E = [x0, y1, z0], F = [x1, y1, z0], G = [x1, y1, z1], H = [x0, y1, z1];
      quad(pieni, E, F, G, H, v(1)); quad(pieni, D, C, G, H, v(.62)); quad(pieni, A, B, F, E, v(.62)); quad(pieni, A, D, H, E, v(.4)); quad(pieni, B, C, G, F, v(.4));
      for (const [a, b] of [[E, F], [F, G], [G, H], [H, E], [A, E], [B, F], [C, G], [D, H]]) filo(a, b, s, luce, acc);
    };
    for (const s of p.stanze) for (const r of s.r) quad(pieni, [r[0], 0, r[1]], [r[2], 0, r[1]], [r[2], 0, r[3]], [r[0], 0, r[3]], [0, s.n, 1, 0]);
    for (const [x0, z0, x1, z1, ...ap] of p.muri) {
      const oriz = z0 == z1, pt = (k, y) => oriz ? [k, y, z0] : [x0, y, k], da = oriz ? x0 : z0, a = oriz ? x1 : z1, su = k => cima(oriz ? z0 : k);
      const tratti = (k0, k1) => T && !oriz && k0 < T.z && k1 > T.z ? [[k0, T.z], [T.z, k1]] : [[k0, k1]];      // al colmo la pendenza cambia verso
      const muro = (k0, k1, y0, y1) => { if (k1 - k0 < .01) return; for (const [a, b] of tratti(k0, k1)) quad(veli, pt(a, y0), pt(b, y0), pt(b, y1 ?? su(b)), pt(a, y1 ?? su(a)), [2, -1, 1, 0]); };
      const orlo = (k0, k1) => { for (const [a, b] of tratti(k0, k1)) filo(pt(a, su(a)), pt(b, su(b)), -1, 1); };
      let k = da; ap.sort((m, q) => m[0] - q[0]);
      for (const [k0, k1, t] of ap) {
        const alta = Math.min(su(k0), su(k1)), sopra = t == "f" ? alta - .1 : PORTA, chiuso = T && alta > sopra + .05, c = k => chiuso ? sopra : su(k);
        muro(k, k0, 0); filo(pt(k, 0), pt(k0, 0), -1, .55); orlo(k, k0);
        if (t == "a") {                                       // arco
          const m = (k0 + k1) / 2, w = (k1 - k0) / 2, al = Math.min(.7, w * .75), y = i => sopra - al + al * Math.sin(i / 10 * Math.PI), q = i => m - w * Math.cos(i / 10 * Math.PI);
          for (let i = 0; i < 10; i++) { quad(veli, pt(q(i), y(i)), pt(q(i + 1), y(i + 1)), pt(q(i + 1), su(q(i + 1))), pt(q(i), su(q(i))), [2, -1, 1, 0]); filo(pt(q(i), y(i)), pt(q(i + 1), y(i + 1)), -1, 1); }
          for (const e of [k0, k1]) filo(pt(e, 0), pt(e, sopra - al), -1, .8); orlo(k0, k1);
        } else {
          for (const e of [k0, k1]) filo(pt(e, 0), pt(e, c(e)), -1, .7);
          if (chiuso) { muro(k0, k1, sopra); orlo(k0, k1); if (t == "p") filo(pt(k0, sopra), pt(k1, sopra), -1, .7); }
          if (t == "f") { muro(k0, k1, 0, F0); filo(pt(k0, 0), pt(k1, 0), -1, .55); for (const y of [F0, c(k0)]) filo(pt(k0, y), pt(k1, y), -1, 1, 5); filo(pt((k0 + k1) / 2, F0), pt((k0 + k1) / 2, c(k0)), -1, .8, 5); }
        }
        k = k1;
      }
      muro(k, a, 0); filo(pt(k, 0), pt(a, 0), -1, .55); orlo(k, a); filo(pt(da, 0), pt(da, su(da)), -1, .8); filo(pt(a, 0), pt(a, su(a)), -1, .8);
    }
    if (T) {                                                  // tetto: solo linee, per non coprire le stanze
      if (T.colmo > T.gronda) filo([0, T.colmo, T.z], [L, T.colmo, T.z], -1, .45);
      for (const [x, z0, z1] of p.travi || []) for (const d of [-.07, .07]) { filo([x + d, cima(z0), z0], [x + d, cima(z1), z1], -1, .55); filo([x + d, cima(z0) - .14, z0], [x + d, cima(z1) - .14, z1], -1, .35); }
      for (const [x0, z0, x1, z1] of p.lucernari || []) { const q = [[x0, cima(z0), z0], [x1, cima(z0), z0], [x1, cima(z1), z1], [x0, cima(z1), z1]]; quad(veli, ...q, [2, -1, 1, 0]); q.forEach((a, i) => filo(a, q[(i + 1) % 4], -1, .9, 5)); }
    }
    const in_ = (x0, z0, x1, z1) => (dentro(n, (x0 + x1) / 2, (z0 + z1) / 2) || {n: -1}).n;
    for (const [x0, z0, x1, z1, h, y = 0, acc = 0] of p.mobili) scatola(x0, z0, x1, z1, y, T ? Math.min(y + h, Math.max(y + .02, Math.min(cima(z0), cima(z1)) - .03)) : y + h, in_(x0, z0, x1, z1), acc);
    for (const [x0, z0, x1, z1, h] of p.scale) h > 0 ? scatola(x0, z0, x1, z1, 0, h, in_(x0, z0, x1, z1)) : scatola(x0, z0, x1, z1, h - .1, h, in_(x0, z0, x1, z1));
    for (const [x0, z0, x1, z1, h = 1.2] of p.vetri || []) { quad(veli, [x0, 0, z0], [x1, 0, z1], [x1, h, z1], [x0, h, z0], [2, -1, 1, 0]); filo([x0, h, z0], [x1, h, z1], -1, .9, 5); for (const [x, z] of [[x0, z0], [x1, z1]]) filo([x, 0, z], [x, h, z], -1, .7, 5); }
    for (const [x0, z0, x1, z1] of p.linee) filo([x0, .02, z0], [x1, .02, z1], -1, .8);
    if (p.ringhiera) { const [x0, z0, x1, z1] = p.ringhiera; filo([x0, .8, z0], [x1, .8, z1], -1, 1); for (let i = 0; i <= 8; i++) { const x = x0 + (x1 - x0) * i / 8, z = z0 + (z1 - z0) * i / 8; filo([x, 0, z], [x, .8, z], -1, .6); } }
    for (const [q, h, y = 0, acc = 0] of p.prismi || []) {      // mobili non squadrati: pianta a poligono
      const s = in_(q[0][0], q[0][1], q[2][0], q[2][1]), su = y + h; for (let i = 1; i < q.length - 1; i++) for (const k of [0, i, i + 1]) pieni.push(q[k][0], su, q[k][1], 1, s, 1, acc);
      q.forEach((a, i) => { const b = q[(i + 1) % q.length]; quad(pieni, [a[0], y, a[1]], [b[0], y, b[1]], [b[0], su, b[1]], [a[0], su, a[1]], [1, s, .5, acc]); filo([a[0], su, a[1]], [b[0], su, b[1]], s, .6, acc); filo([a[0], y, a[1]], [b[0], y, b[1]], s, .4, acc); filo([a[0], y, a[1]], [a[0], su, a[1]], s, .5, acc); }); }
    if (p.anello) { const [cx, cz, r, h] = p.anello, N = 28, q = (i, y) => [cx + Math.cos(i / N * 6.2832) * r, y, cz + Math.sin(i / N * 6.2832) * r];      // parapetto tondo della chiocciola, aperto verso il cancelletto
      for (let i = 0; i < N; i++) { if (Math.abs(i + .5 - N / 2) < 3) continue; quad(veli, q(i, 0), q(i + 1, 0), q(i + 1, h), q(i, h), [2, -1, 1, 0]); filo(q(i, h), q(i + 1, h), -1, .9); } }
    if (p.chiocciola) { const [cx, cz, r, verso] = p.chiocciola, s = in_(cx, cz, cx, cz), N = 11; verso > 0 ? filo([cx, 0, cz], [cx, 1.9, cz], s, 1) : filo([cx, -1.9, cz], [cx, .8, cz], s, 1);
      for (let i = 0; i < N; i++) { const a = i * .52 * verso, b = a + .48, y = .16 * (i + 1) * verso, A = [cx, y, cz], B = [cx + Math.cos(a) * r, y, cz + Math.sin(a) * r], C = [cx + Math.cos(b) * r, y, cz + Math.sin(b) * r]; for (const q of [A, B, C]) pieni.push(...q, 1, s, .9, 0); filo(A, B, s, .7); filo(B, C, s, .9); filo(C, A, s, .7); } }
    for (const [cx, cz, r, h] of p.cilindri || []) { const s = in_(cx, cz, cx, cz), N = 20, q = (i, y) => [cx + Math.cos(i / N * 6.2832) * r, y, cz + Math.sin(i / N * 6.2832) * r];
      for (let i = 0; i < N; i++) { quad(pieni, q(i, 0), q(i + 1, 0), q(i + 1, h), q(i, h), [1, s, .5, 0]); for (const v of [[cx, h, cz], q(i, h), q(i + 1, h)]) pieni.push(...v, 1, s, 1, 0); filo(q(i, h), q(i + 1, h), s, .6); filo(q(i, 0), q(i + 1, 0), s, .4); if (i % 5 == 0) filo(q(i, 0), q(i, h), s, .5); } }
    return [pieni, veli, fili];
  }

  const VS = `#version 300 es
  precision highp float; layout(location=0) in vec3 p; layout(location=1) in vec4 d; uniform vec4 uV; uniform vec4 uC; uniform float uY;  // uV: cos/sin giro, cos/sin inclinazione; uC: fuoco, aspetto, distanza, altezza guardata
  out vec3 vP; flat out vec3 vD; out float vL;
  void main(){ vP=p; vD=d.xyw; vL=d.z; vec3 w=vec3(p.x-${(L / 2).toFixed(2)},p.y+uY-uC.w,p.z-${(P / 2).toFixed(2)});
    vec3 q=vec3(w.x*uV.x-w.z*uV.y,w.y,w.x*uV.y+w.z*uV.x); vec3 r=vec3(q.x,q.y*uV.z-q.z*uV.w,q.y*uV.w+q.z*uV.z); float z=uC.z-r.z;
    gl_Position=vec4(r.x*uC.x/uC.y,r.y*uC.x,(z*82.-160.)/78.,z); if(d.x>2.5)gl_Position.z-=.004*z; }`;
  const FS = `#version 300 es
  precision highp float; in vec3 vP; flat in vec3 vD; in float vL; out vec4 o; uniform vec3 uCol; uniform float uA,uTv,uSt,uScelta; uniform float uLuce[${STANZE.length}]; uniform vec2 uCentro[${STANZE.length}];
  void main(){ int t=int(vD.x+.5), s=int(vD.y), k=int(vD.z+.5); float l=s>=0?uLuce[s]:0., sc=float(s>=0&&abs(float(s)-uScelta)<.5); vec3 caldo=vec3(1.,.74,.4), c; float a=1.;
    if(t==0){ vec2 g=fract(vP.xz*2.5)-.5; float w=fwidth(vP.x*2.5)+.001, pt=smoothstep(.13+w,.13,length(g)); float alone=exp(-.16*dot(vP.xz-uCentro[s],vP.xz-uCentro[s]));
      c=uCol*.07+uCol*pt*.3+sc*uCol*(.16+.35*pt)+caldo*l*(.1+.55*alone)*(1.+.6*pt); }
    else if(t==1){ c=uCol*(.05+.15*vL)+caldo*l*vL*.3+sc*uCol*.08*vL;
      if(k==1)c+=vec3(.35,.6,1.)*uTv*(.5+.4*vL); if(k==2)c+=vec3(.2,1.,.55)*uSt*(.25+.3*vL); if(k==3)c+=uCol*.5*vL; if(k==4)c+=vec3(.05,.35,.5)*(.4+.6*vL); }
    else if(t==2){ c=uCol; a=.05+.13*smoothstep(0.,${ALTO.toFixed(2)},vP.y); }
    else { c=mix(uCol,vec3(1.),.28)*vL; if(k==5)c=mix(uCol,vec3(.75,.9,1.),.75)*vL; if(k==1)c=mix(c,vec3(.6,.8,1.),uTv); if(k==2)c=mix(c,vec3(.4,1.,.65),uSt); c+=caldo*l*.25; a=.9; }
    o=vec4(c*a*uA,a*uA); }`;

  window.Casa3D = function (box, tocco) {
    const tela = document.createElement("canvas"), et = document.createElement("div"); tela.style.cssText = "position:absolute;inset:0;width:100%;height:100%;touch-action:none"; et.className = "etichette tutte"; box.append(tela, et);
    const g = tela.getContext("webgl2", {alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: "low-power"}); if (!g) return null;
    let pr, U, buf; const luci = new Float32Array(STANZE.length), meta = new Float32Array(STANZE.length), centri = new Float32Array(STANZE.flatMap(s => s.et));
    function prepara() {
      pr = g.createProgram(); for (const [t, x] of [[g.VERTEX_SHADER, VS], [g.FRAGMENT_SHADER, FS]]) { const s = g.createShader(t); g.shaderSource(s, x); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(s)); g.attachShader(pr, s); }
      g.linkProgram(pr); U = Object.fromEntries(["uV", "uC", "uY", "uCol", "uA", "uTv", "uSt", "uScelta", "uLuce", "uCentro"].map(n => [n, g.getUniformLocation(pr, n)]));
      buf = PIANI.map((p, n) => geometria(p, n).map(l => { const v = g.createVertexArray(); g.bindVertexArray(v); g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array(l), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 3, g.FLOAT, false, 28, 0); g.enableVertexAttribArray(1); g.vertexAttribPointer(1, 4, g.FLOAT, false, 28, 12); return {v, n: l.length / 7}; }));
    }
    prepara(); tela.addEventListener("webglcontextlost", e => e.preventDefault()); tela.addEventListener("webglcontextrestored", prepara);
    const F = 2.6, SALTO = 4.5, N = PIANI.map((_, n) => n), C = {piano: -1, giro: -.45, incl: .62, zoom: 1, dist: 20, occhio: 2, alfa: N.map(() => 1), quota: N.map(n => n * SALTO), col: [1, .23, .19], tv: 0, st: 0, scelta: -1, toccato: -1e9, vivo: 0, prima: 0, lenti: 0, ferma: false};
    const quota = () => N.map(n => C.piano == -1 ? n * SALTO : 0), tetto = n => PIANI[n].tetto?.colmo || ALTO, guarda = () => C.piano == -1 ? (SALTO * (N.length - 1) + tetto(N.length - 1)) / 2 : tetto(C.piano) > ALTO ? .7 : .3;
    // distanza minima che tiene tutta la casa nel riquadro, vista da come è girata adesso
    function adatta() {
      const asp = tela.clientWidth / Math.max(1, tela.clientHeight), ys = C.piano == -1 ? [0, SALTO * (N.length - 1) + tetto(N.length - 1)] : [0, tetto(C.piano)], ct = Math.cos(C.incl), st = Math.sin(C.incl), a = Math.cos(C.giro), b = Math.sin(C.giro); let D = 6;
      for (const y0 of ys) for (const X of [-L / 2, L / 2]) for (const Z of [-P / 2, P / 2]) { const y = y0 - guarda(), q = X * b + Z * a, v = y * st + q * ct; D = Math.max(D, v + Math.abs(X * a - Z * b) * F / asp / .92, v + Math.abs(y * ct - q * st) * F / .92); } return D;
    }
    const proietta = (x, y, z) => { const a = Math.cos(C.giro), b = Math.sin(C.giro), ct = Math.cos(C.incl), st = Math.sin(C.incl), X = x - L / 2, Z = z - P / 2, Y = y - C.occhio, q = X * b + Z * a, r = C.dist - (Y * st + q * ct), w = tela.clientWidth, h = tela.clientHeight; return [w / 2 * (1 + (X * a - Z * b) * F / (w / h) / r), h / 2 * (1 - (Y * ct - q * st) * F / r), r]; };
    function sotto(px, py) {                                // quale stanza c'è sotto il dito: prima il piano di sopra
      const w = tela.clientWidth, h = tela.clientHeight, dx = (px / w * 2 - 1) * (w / h) / F, dy = (1 - py / h * 2) / F, ct = Math.cos(C.incl), st = Math.sin(C.incl), a = Math.cos(C.giro), b = Math.sin(C.giro);
      const gira = (x, y, z) => { const Y = y * ct + z * st, q = -y * st + z * ct; return [x * a + q * b, Y, -x * b + q * a]; }, o = gira(0, 0, C.dist), d = gira(dx, dy, -1);
      for (const n of [...N].reverse()) { if (C.piano != -1 && C.piano != n) continue; const k = (C.quota[n] - C.occhio - o[1]) / d[1]; if (k <= 0) continue; const s = dentro(n, o[0] + d[0] * k + L / 2, o[2] + d[2] * k + P / 2); if (s) return s; } return null;
    }
    // etichette: nomi delle stanze sopra il disegno; se due si coprono resta quella più vicina
    const scritte = STANZE.filter(s => !s.muta).map(s => { const e = document.createElement("button"); e.textContent = s.nome; e.onclick = () => { C.toccato = performance.now(); tocco(s); }; et.append(e); return {e, s, piano: s.piano, x: s.et[0], z: s.et[1]}; });
    PIANI.forEach((p, n) => p.scritte.forEach(([t, x, z]) => { const e = document.createElement("i"); e.textContent = t; et.append(e); scritte.push({e, piano: n, x, z}); }));
    function etichette() {
      const messe = [], tutte = C.piano == -1, l = scritte.map(o => ({o, p: proietta(o.x, C.quota[o.piano] + .5, o.z)})).sort((a, b) => !!b.o.s - !!a.o.s || (b.o.s && b.o.s.n == C.scelta) - (a.o.s && a.o.s.n == C.scelta) || a.p[2] - b.p[2]);
      for (const {o, p} of l) { const lw = o.lw || (o.lw = o.e.offsetWidth), lh = o.lh || (o.lh = o.e.offsetHeight); let si = C.alfa[o.piano] > .6 && (o.s || !tutte);
        if (si && messe.some(m => Math.abs(m[0] - p[0]) < (m[2] + lw) / 2 + 3 && Math.abs(m[1] - p[1]) < (m[3] + lh) / 2 + 2)) si = false; if (si) messe.push([p[0], p[1], lw, lh]);
        const v = si ? "visible" : "hidden"; if (o.v != v) o.e.style.visibility = o.v = v; if (si) o.e.style.transform = `translate(${(p[0] - lw / 2).toFixed(1)}px,${(p[1] - lh / 2).toFixed(1)}px)`; }
    }
    function quadro(ora) {
      if (!C.vivo) return; C.vivo = requestAnimationFrame(quadro); if (document.hidden) { C.prima = 0; return; }
      const passato = ora - C.prima, mosso = ora - C.toccato < 1500; if (C.prima && passato < (mosso ? 12 : 30)) return;      // da ferma bastano 30 al secondo: il globo accanto ha la precedenza
      const dt = C.prima ? Math.min(.1, passato / 1000) : .016; C.prima = ora;
      if (passato > 60 && passato < 400) { if (++C.lenti > 40) C.ferma = true; } else C.lenti = Math.max(0, C.lenti - 1);    // macchina in affanno: niente giro automatico
      const k = 1 - Math.exp(-dt * 6), q = quota(); if (ora - C.toccato > 5000 && !C.ferma && C.scelta < 0) C.giro += dt * .07;
      C.dist += (adatta() / C.zoom - C.dist) * k; C.occhio += (guarda() - C.occhio) * k; for (const n of N) { C.alfa[n] += ((C.piano == -1 || C.piano == n ? 1 : 0) - C.alfa[n]) * k; C.quota[n] += (q[n] - C.quota[n]) * k; } for (let i = 0; i < luci.length; i++) luci[i] += (meta[i] - luci[i]) * k;
      const R = Math.min(devicePixelRatio || 1, 1.5), W = Math.round(tela.clientWidth * R), H = Math.round(tela.clientHeight * R); if (!W || !H) return; if (tela.width != W || tela.height != H) { tela.width = W; tela.height = H; for (const o of scritte) o.lw = o.lh = 0; }
      g.viewport(0, 0, W, H); g.clearColor(0, 0, 0, 0); g.depthMask(true); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.useProgram(pr); g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.enable(g.BLEND);
      g.uniform4f(U.uV, Math.cos(C.giro), Math.sin(C.giro), Math.cos(C.incl), Math.sin(C.incl)); g.uniform4f(U.uC, F, W / H, C.dist, C.occhio); g.uniform3fv(U.uCol, C.col); g.uniform1f(U.uTv, C.tv); g.uniform1f(U.uSt, C.st); g.uniform1f(U.uScelta, C.scelta); g.uniform1fv(U.uLuce, luci); g.uniform2fv(U.uCentro, centri);
      for (const n of N) { if (C.alfa[n] < .02) continue; g.uniform1f(U.uA, C.alfa[n]); g.uniform1f(U.uY, C.quota[n]); const [p, v, f] = buf[n];
        g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.depthMask(C.alfa[n] > .5); g.bindVertexArray(p.v); g.drawArrays(g.TRIANGLES, 0, p.n); g.bindVertexArray(f.v); g.drawArrays(g.LINES, 0, f.n);
        g.depthMask(false); g.blendFunc(g.ONE, g.ONE); g.bindVertexArray(v.v); g.drawArrays(g.TRIANGLES, 0, v.n); }
      etichette();
    }
    // un dito gira, due dita o la rotella ingrandiscono, un tocco sceglie la stanza
    const dita = new Map(); let strada = 0, largo = 0, due = false; const zoom = z => C.zoom = Math.max(.8, Math.min(3, z)), apertura = () => { const [a, b] = [...dita.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    tela.addEventListener("pointerdown", e => { tela.setPointerCapture(e.pointerId); dita.set(e.pointerId, [e.clientX, e.clientY]); if (dita.size == 1) { strada = 0; due = false; } if (dita.size == 2) { due = true; largo = apertura(); } C.toccato = performance.now(); });
    tela.addEventListener("pointermove", e => { const d = dita.get(e.pointerId); if (!d) return; const x = e.clientX - d[0], y = e.clientY - d[1]; d[0] = e.clientX; d[1] = e.clientY; C.toccato = performance.now();
      if (dita.size == 2) { const a = apertura(); zoom(C.zoom * a / Math.max(1, largo)); largo = a; return; } strada += Math.hypot(x, y); if (strada < 8) return; C.giro -= x * .008; C.incl = Math.max(.25, Math.min(1.45, C.incl + y * .006)); });
    const via = e => { if (!dita.delete(e.pointerId) || e.type != "pointerup" || due || strada >= 8) return; const r = tela.getBoundingClientRect(); tocco(sotto((e.clientX - r.left) * tela.clientWidth / r.width, (e.clientY - r.top) * tela.clientHeight / r.height)); };
    for (const n of ["pointerup", "pointercancel"]) tela.addEventListener(n, via); tela.addEventListener("wheel", e => { e.preventDefault(); C.toccato = performance.now(); zoom(C.zoom * Math.exp(-e.deltaY * .0012)); }, {passive: false});
    return {
      stanze: STANZE, stato: C, proietta,
      avvia() { if (!C.vivo) { C.prima = 0; C.lenti = 0; C.dist = adatta() * 1.3; C.vivo = requestAnimationFrame(quadro); } }, ferma() { cancelAnimationFrame(C.vivo); C.vivo = 0; },
      piano(n) { C.piano = n; C.zoom = 1; et.classList.toggle("tutte", n == -1); for (const o of scritte) o.lw = o.lh = 0; }, scegli(s) { C.scelta = s ? s.n : -1; for (const o of scritte) if (o.s) o.e.classList.toggle("on", o.s == s); }, colore(c) { C.col = c.map(x => x / 255); },
      dati(casa, tv) { const m = new Map(casa.map(x => [x.id, x])); for (const s of STANZE) { let v = 0; for (const id of s.lume || s.cose || []) { const x = m.get(id); if (x && x.on) v = Math.max(v, x.luce ? .35 + .65 * x.luce / 100 : 1); } meta[s.n] = v; } C.st = m.get("switch.ciabatta_interruttore_3")?.on ? 1 : 0; C.tv = tv ? 1 : 0; }};
  };
})();
