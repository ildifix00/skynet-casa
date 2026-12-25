// Monitor di rete: traffico vero di questo apparecchio, tempi di risposta e ultima misura di velocità.
"use strict";
window.MonitorRete = function (c) {
  const g = c.getContext("2d"), N = 60, S = {d: null, giu: 0, su: 0, sg: Array(N).fill(0), ss: Array(N).fill(0), n: -1, t: 0, rgb: [255, 59, 48], arrivo: 0};
  const K = (a, b = 0) => `rgba(${S.rgb.map(v => Math.round(v + (255 - v) * b)).join(",")},${a})`, num = v => v == null ? "–" : v >= 100 ? Math.round(v).toString() : v.toFixed(v >= 10 ? 1 : 2).replace(".", ",");
  const scala = v => Math.min(1, Math.log10(1 + Math.max(0, v) * 9) / Math.log10(9001)), F = (p, w = 700) => `${w} ${p}px Orbitron, monospace`;   // da 0 a 1000 Mbit/s, logaritmica
  function testo(x, y, s, font, col, al = "left") { g.font = font; g.fillStyle = col; g.textAlign = al; g.fillText(s, x, y); }
  function disegna(dt) {
    const W = c.clientWidth, H = c.clientHeight, z = devicePixelRatio || 1; if (!W) return; if (c.width !== Math.round(W * z) || c.height !== Math.round(H * z)) { c.width = Math.round(W * z); c.height = Math.round(H * z); }
    g.setTransform(z, 0, 0, z, 0, 0); g.clearRect(0, 0, W, H); S.t += dt; const d = S.d, t = S.t; if (!d) return;
    const p = d.prova, inProva = !!p.fase, vg = inProva ? (p.fase === "giu" ? p.ora : 0) : d.giu, vs = inProva ? (p.fase === "su" ? p.ora : 0) : d.su, e = Math.min(1, dt * 6); S.giu += (vg - S.giu) * e; S.su += (vs - S.su) * e;
    // collegamento: apparecchio, router, internet
    const y = 12, nodi = [[8, d.nome, "left"], [W / 2, "ROUTER", "center"], [W - 8, "INTERNET", "right"]], ok = [d.router != null, d.internet != null];
    for (let i = 0; i < 2; i++) { const a = nodi[i][0] + 9, b = nodi[i + 1][0] - 9, ms = i ? d.internet : d.router; g.strokeStyle = ok[i] ? K(.35) : "rgba(150,150,150,.4)"; g.setLineDash(ok[i] ? [] : [3, 5]); g.lineWidth = 1; g.beginPath(); g.moveTo(a, y); g.lineTo(b, y); g.stroke(); g.setLineDash([]);
      if (ok[i]) for (let k = 0; k < 3; k++) { const u = (t * .5 + k / 3 + i * .17) % 1; g.fillStyle = K(.9, .4); g.fillRect(a + (b - a) * u - 3, y - 1, 6, 2); g.fillStyle = K(.5); g.fillRect(b - (b - a) * u - 2, y + 2, 4, 1); }
      testo((a + b) / 2, y - 4, ok[i] ? Math.round(ms) + " ms" : "ASSENTE", F(8.5, 600), ok[i] ? "#e8c9c5" : "#fff", "center"); }
    nodi.forEach(([x, s, al], i) => { const v = i ? ok[i - 1] : true; g.strokeStyle = v ? K(1) : "#888"; g.lineWidth = 1.4; g.save(); g.translate(x, y); g.rotate(Math.PI / 4); g.strokeRect(-4, -4, 8, 8); if (v) { g.fillStyle = K(.5 + .5 * Math.sin(t * 3 + i)); g.fillRect(-2, -2, 4, 4); } g.restore(); testo(i === 0 ? 0 : i === 2 ? W : x, y + 19, s, F(8.5, 600), "#b98a86", al); });
    // quadrante: arco esterno = scarica, interno = carica
    const gh = H - 40 - 46, r = Math.min(gh / 2, W * .23), cx = r + 6, cy = 40 + gh / 2, A = Math.PI * .75, B = Math.PI * 1.5;
    for (let i = 0; i <= 45; i++) { const a = A + B * i / 45, l = i % 5 ? 4 : 8, acc = i / 45 <= scala(S.giu); g.strokeStyle = acc ? K(1, .15) : K(.22); g.lineWidth = i % 5 ? 1.4 : 2.2; g.beginPath(); g.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); g.lineTo(cx + Math.cos(a) * (r - l), cy + Math.sin(a) * (r - l)); g.stroke(); }
    const arco = (q, w, v, col) => { g.lineWidth = w; g.strokeStyle = K(.14); g.beginPath(); g.arc(cx, cy, q, A, A + B); g.stroke(); const fine = A + B * Math.max(.004, scala(v)); g.beginPath(); g.arc(cx, cy, q, A, fine); g.strokeStyle = col; g.globalAlpha = .28; g.lineWidth = w + 5; g.stroke(); g.globalAlpha = 1; g.lineWidth = w; g.stroke(); };
    arco(r - 14, 5, S.giu, K(1)); arco(r - 22, 3, S.su, "#ffd6cf"); g.strokeStyle = K(.5); g.lineWidth = 1; g.beginPath(); g.arc(cx, cy, r - 28, t * 1.3, t * 1.3 + 1.1); g.stroke(); g.beginPath(); g.arc(cx, cy, r - 28, t * 1.3 + 3.14, t * 1.3 + 4.24); g.stroke();
    testo(cx, cy + 5, num(inProva && p.fase === "su" ? S.su : S.giu), F(Math.max(13, r * .3), 800), "#fff", "center"); testo(cx, cy + 17, "Mbit/s", F(7.5, 500), "#b98a86", "center");
    // valori
    const x = cx + r + 14, larg = W - x; const riga = (yy, s, v, col) => { testo(x, yy, s, F(8.5, 600), "#b98a86"); testo(W, yy, num(v), F(14, 800), col, "right"); g.fillStyle = K(.14); g.fillRect(x, yy + 5, larg, 3); g.fillStyle = col; g.fillRect(x, yy + 5, larg * scala(v), 3); };
    riga(cy - r + 14, "▼ SCARICA", S.giu, K(1, .1)); riga(cy - r + 42, "▲ CARICA", S.su, "#ffd6cf");
    const yy = cy - r + 68; if (inProva) { testo(x, yy, p.fase === "giu" ? "MISURO DOWNLOAD" : "MISURO UPLOAD", F(9, 700), Math.sin(t * 9) > 0 ? "#fff" : K(1)); g.fillStyle = K(.5); g.fillRect(x + (larg - 26) * (.5 + .5 * Math.sin(t * 4)), yy + 7, 26, 2); }
    else { testo(x, yy, p.errore ? "MISURA NON RIUSCITA" : p.quando ? "LINEA ORE " + new Date(p.quando * 1000).toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"}) : "LINEA DA MISURARE", F(8, 600), "#b98a86"); if (p.quando) testo(x, yy + 15, `▼${Math.round(p.giu)}  ▲${Math.round(p.su)}`, F(12.5, 800), "#fff"); testo(x, yy + 29, "TOCCA PER MISURARE", F(7, 500), K(.8)); }
    // ultimo minuto: sopra scarica, sotto carica
    const gy = H - 17, passo = W / N, sc = Math.max(1, ...S.sg, ...S.ss), sl = Math.min(1, (performance.now() - S.arrivo) / 1000); g.save(); g.beginPath(); g.rect(0, H - 42, W, 42); g.clip();
    for (let i = 0; i < N; i++) { const px = (i - sl) * passo + passo, a = 24 * Math.sqrt(S.sg[i] / sc), b = 14 * Math.sqrt(S.ss[i] / sc), l = .3 + .7 * i / N; g.fillStyle = K(l); g.fillRect(px, gy - a, passo - 1.5, a); g.fillStyle = `rgba(255,214,207,${l * .8})`; g.fillRect(px, gy + 2, passo - 1.5, b); }
    g.restore(); g.fillStyle = K(.5); g.fillRect(0, gy, W, 1); testo(W, H - 45, `MAX ${num(sc)}`, F(7, 500), "#b98a86", "right");
  }
  let prima = performance.now();
  (function ciclo(o) { requestAnimationFrame(ciclo); if (o - prima < 24) return; if (!inPausa()) disegna(Math.min(.1, (o - prima) / 1000)); prima = o; })(prima);
  return {dati(d) { if (!d) return; S.d = d; if (d.n !== S.n) { S.n = d.n; S.arrivo = performance.now(); S.sg.push(d.giu); S.ss.push(d.su); S.sg.shift(); S.ss.shift(); } }, colore(rgb) { S.rgb = rgb; }};
};
