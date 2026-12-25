// MARK II: il globo dorato di Jarvis (globo_dati.json: solo geometria, punti e linee).
// Uso: const g = GloboDorato(tela); g.stato = "riposo" | "ascolto" | "elabora" | "parla"; g.nasci(2500) = i fili arrivano
// dai bordi dello schermo, dietro ai riquadri, e si assemblano. Si trascina col dito (gira) e, lanciato, continua a girare e rallenta.
"use strict";
window.GloboDorato = function (c) {
  const G = {dati: null, giro: 0, t: 0, ft: 0, fp: 0, vel: .55, att: 0, v: 0, nato: null, sp: null, stato: "riposo"};
  fetch("/globo_dati.json").then(r => r.json()).then(d => {
    let seme = 3; const caso = () => (seme = (seme * 16807) % 2147483647) / 2147483647;
    G.sp = Float32Array.from(d.g, () => .6 + caso() * 3.4);
    G.dati = d;
  }).catch(() => {});
  const TINTE = {riposo: ["170,70,10", "214,128,45", "240,170,70", "255,220,150"],
                 elabora: ["170,70,10", "214,128,45", "240,170,70", "255,220,150"],
                 ascolto: ["30,90,160", "80,160,230", "150,214,255", "225,245,255"],
                 parla: ["190,60,5", "235,115,30", "255,160,50", "255,225,170"]};

  const mista = (t, b) => { const i = Math.min(2, Math.floor(b)), u = b - i, x = t[i].split(","), y = t[i + 1].split(","); return x.map((v, k) => Math.round(v * (1 - u) + y[k] * u)).join(","); };

  // Tela grande quanto lo schermo, dietro ai riquadri: serve solo mentre il globo nasce.
  const sfondo = document.createElement("canvas");
  sfondo.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;display:none";
  document.body.prepend(sfondo);

  function disegna(dt) {
    const d = G.dati; if (!d || !c.offsetParent || inPausa()) return;
    // tela grande quanto i pixel veri: rimpicciolirla faceva sfarfallare i fili sottili
    const L = 460, px = Math.max(1, Math.round(c.clientWidth * (window.devicePixelRatio || 1))), sc = px / L; if (c.width !== px) { c.width = c.height = px; }
    const stato = G.stato, voce = stato === "parla" ? .5 + .4 * Math.sin(G.t * 7) ** 2 : 0;
    const VEL = {riposo: .55, ascolto: .8, elabora: 1.9, parla: 1.0}[stato] || .55, attivo = stato !== "riposo";
    // velocità e fasi cambiano piano: al cambio di stato niente salti
    const pg = 1 - Math.exp(-dt * 4); G.vel += (VEL - G.vel) * pg; G.att += ((attivo ? 1 : 0) - G.att) * pg;
    G.t += dt; G.ft += dt * (1.2 + 1.3 * G.att); G.fp += dt * (1 + 1.2 * G.att); G.giro += dt * (G.vel * .6 + G.v); G.v *= Math.exp(-dt * .9);
    const fatto = G.nato ? Math.max(0, Math.min(1, (performance.now() - G.nato.da) / G.nato.durata)) : 1, nasce = G.nato && G.nato.via ? 1 - fatto : fatto;
    const kn = 1 - Math.pow(1 - nasce, 3), corsa = nasce < 1 ? 0 : Math.min(1, Math.abs(G.v) / 14);
    const g = (nasce < 1 ? sfondo : c).getContext("2d");
    let bordi = null;                                  // schermo misurato nelle unità del globo, dal suo centro
    if (nasce < 1) {
      const q = c.getBoundingClientRect(), u = q.width / L, m = Math.min(1 / u, (navigator.hardwareConcurrency > 4 ? 1920 : 960) / innerWidth), W = Math.round(innerWidth * m), H = Math.round(innerHeight * m);
      if (sfondo.width !== W || sfondo.height !== H) { sfondo.width = W; sfondo.height = H; }
      if (sfondo.style.display) { sfondo.style.display = ""; const p = c.getContext("2d"); p.setTransform(1, 0, 0, 1, 0, 0); p.clearRect(0, 0, px, px); }
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); g.setTransform(u * m, 0, 0, u * m, q.left * m, q.top * m);
      const mx = q.left + q.width / 2, my = q.top + q.height / 2;
      bordi = [mx / u, (innerWidth - mx) / u, my / u, (innerHeight - my) / u];
    } else {
      if (!sfondo.style.display) { sfondo.style.display = "none"; sfondo.width = sfondo.height = 0; }
      g.setTransform(sc, 0, 0, sc, 0, 0);
    }
    if (corsa > .12) { g.globalCompositeOperation = "destination-out"; g.fillStyle = `rgba(0,0,0,${.55 - .35 * corsa})`; g.fillRect(0, 0, L, L); }
    else g.clearRect(0, 0, L, L);
    if (nasce <= 0) return;
    g.globalAlpha = Math.min(1, nasce * 1.6); g.globalCompositeOperation = "lighter";
    const R = L / 2.9, cx = L / 2, cy = L / 2, t = G.t, rr = R * (1 + .05 * voce * Math.sin(t * 9) + .015 * Math.sin(t * 1.7));
    const tinta = G.tinte || TINTE[stato] || TINTE.riposo;
    const alone = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.45); alone.addColorStop(0, `rgba(${tinta[2]},.18)`); alone.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = alone; g.fillRect(0, 0, L, L);
    const GV = [1, -1.7, 2.3, 1.4], GI = [.32, .9, -.4, .15], cs = [], sn = [], ci = [], si = [];
    for (let k = 0; k < 4; k++) { const a = G.giro * GV[k] + k, inc = GI[k] + .06 * Math.sin(t * .3); cs[k] = Math.cos(a); sn[k] = Math.sin(a); ci[k] = Math.cos(inc); si[k] = Math.sin(inc); }
    const n = d.g.length, X = G.X || (G.X = new Float32Array(n)), Y = G.Y || (G.Y = new Float32Array(n)), Z = G.Z || (G.Z = new Float32Array(n)), p = d.p;
    for (let i = 0; i < n; i++) {
      const k = d.g[i], x0 = p[3 * i] / 1000, y0 = p[3 * i + 1] / 1000, z0 = p[3 * i + 2] / 1000, x = x0 * cs[k] - z0 * sn[k], z = x0 * sn[k] + z0 * cs[k];
      X[i] = cx + x * rr; Y[i] = cy + (y0 * ci[k] - z * si[k]) * rr; Z[i] = y0 * si[k] + z * ci[k];
      if (bordi) {                                     // parte dal bordo dello schermo, ogni punto con il suo ritardo
        const s = (G.sp[i] - .6) / 3.4, a = Math.atan2(y0, x0) + (s - .5) * .5, ca = Math.cos(a), sa = Math.sin(a);
        const via = Math.min((ca < 0 ? bordi[0] : bordi[1]) / Math.max(1e-6, Math.abs(ca)), (sa < 0 ? bordi[2] : bordi[3]) / Math.max(1e-6, Math.abs(sa))) * (1 + .15 * s);
        const e = Math.max(0, Math.min(1, nasce * 1.3 - .3 * s)), r = e * e * (3 - 2 * e);
        X[i] = (cx + ca * via) * (1 - r) + X[i] * r; Y[i] = (cy + sa * via) * (1 - r) + Y[i] * r;
      }
    }
    const NB = 8, bande = Array.from({length: NB}, () => new Path2D()), spesse = new Path2D();   // 8 luminosità: passaggi meno bruschi
    for (let s = 0; s < d.s.length; s++) {
      const i = d.s[s], j = i + 1, prof = (Z[i] + Z[j]) / 2, trem = .8 + .2 * Math.sin(G.ft + d.f[s] / 40.6);
      const bordo = Math.min(1, Math.hypot(X[i] - cx, Y[i] - cy) / rr);
      const luce = d.l[s] / 255 * (.3 + .55 * (prof + 1.1) / 2.1 + .25 * bordo) * trem * (.85 + .4 * voce + .5 * corsa);
      const b = Math.max(0, Math.min(NB - 1, Math.round((luce - .25) / .6 * (NB - 1)))), pa = d.k[s] ? spesse : bande[b];
      pa.moveTo(X[i], Y[i]); pa.lineTo(X[j], Y[j]);
    }
    bande.forEach((pa, i) => { const b = i * 3 / (NB - 1); g.strokeStyle = `rgba(${mista(tinta, b)},${.38 + .17 * b})`; g.lineWidth = .8 + .25 * b; g.stroke(pa); });
    g.strokeStyle = `rgba(${tinta[3]},.75)`; g.lineWidth = 1.6; g.stroke(spesse);
    g.fillStyle = `rgba(${tinta[3]},.9)`;
    for (const i of d.n) if (Z[i] > -.2) g.fillRect(X[i] - 1, Y[i] - 1, 2.4, 2.4);
    const cg = Math.cos(G.giro), sg = Math.sin(G.giro);
    for (let s = 0; s < d.scf.length; s++) {
      const u = (G.fp * d.scv[s] / 255 + d.scf[s] / 255) % 1, dx = d.sc[3 * s] / 1000, dy = d.sc[3 * s + 1] / 1000, dz = d.sc[3 * s + 2] / 1000;
      g.globalAlpha = (1 - u) * Math.min(1, nasce * 1.6); g.fillRect(cx + (dx * cg - dz * sg) * (1 + u * .6) * R - 1, cy + dy * (1 + u * .25) * R - 1, 2, 2);
    }
    g.globalAlpha = 1;
    const forte = .7 + .4 * voce, cuore = g.createRadialGradient(cx, cy, 0, cx, cy, R * .22);
    cuore.addColorStop(0, `rgba(255,245,215,${Math.min(1, .8 * forte)})`); cuore.addColorStop(.35, `rgba(${tinta[2]},${.45 * forte})`); cuore.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = cuore; g.beginPath(); g.arc(cx, cy, R * .22, 0, 7); g.fill();
    g.strokeStyle = `rgba(${tinta[3]},${.8 * forte})`; g.lineWidth = 1.4; g.beginPath();
    g.ellipse(cx, cy, R * .11, R * .11 * (.55 + .45 * Math.abs(Math.cos(G.giro * 1.4))), 0, 0, 7); g.stroke();
    if (stato === "parla") for (let w = 0; w < 3; w++) {
      g.beginPath();
      for (let a = 0; a <= 360; a += 6) { const ar = a * Math.PI / 180, r2 = R * (1.2 + w * .09) + Math.sin(ar * 9 + w + t * 4) * 7 * voce * Math.sin(ar * 3 + t);
        const xx = cx + Math.cos(ar) * r2, yy = cy + Math.sin(ar) * r2; a ? g.lineTo(xx, yy) : g.moveTo(xx, yy); }
      g.strokeStyle = `rgba(${tinta[2]},${(.55 - w * .15) * voce})`; g.lineWidth = 1.4 - w * .3; g.stroke();
    }
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
  }
  let prima = performance.now();
  (function ciclo(ora) { disegna(Math.min(.1, (ora - prima) / 1000)); prima = ora; requestAnimationFrame(ciclo); })(prima);

  let tr = null;                                       // trascinato: gira; lanciato: continua e rallenta
  c.addEventListener("pointerdown", e => { tr = {x: e.clientX, t: performance.now(), v: 0, mosso: false}; });
  addEventListener("pointermove", e => {
    if (!tr) return;
    const ora = performance.now(), dx = e.clientX - tr.x, dt = Math.max(8, ora - tr.t);
    if (!tr.mosso && Math.abs(dx) < 10) return;
    tr.mosso = true; G.giro += dx * .012; G.v = 0;
    tr.v = tr.v * .5 + (dx * .012 / (dt / 1000)) * .5; tr.x = e.clientX; tr.t = ora;
  });
  addEventListener("pointerup", () => { if (tr && tr.mosso) G.v = Math.max(-22, Math.min(22, tr.v * .9)); G.trascinato = tr && tr.mosso; tr = null; });
  return {
    ascolta() {},
    get stato() { return G.stato; }, set stato(s) { G.stato = s; },
    colore(rgb) { const m = (k, v) => rgb.map(x => Math.round(x * k + 255 * v)).join(","); G.tinte = rgb ? [m(.6, 0), m(.85, 0), m(1, 0), m(.45, .52)] : null; },
    nasci(durata) { G.nato = {da: performance.now(), durata: durata || 2500}; },
    spegni(durata) { G.nato = {da: performance.now(), durata: durata || 1500, via: true}; },      // i fili tornano ai bordi
    get trascinato() { const x = G.trascinato; G.trascinato = false; return x; },
  };
};
