// La presenza di Skynet: migliaia di fili che partono da un centro luminoso, con particelle lontane. Disegna la scheda video (WebGL2).
// p.stato = "riposo" | "ascolto" | "elabora" | "parla"; p.ascolta(analizzatore) o p.livello(0..1) = volume vero; il numero di fili si adatta da solo alla macchina.
"use strict";
window.Presenza = function (c) {
  const g = c.getContext("webgl2", {alpha: true, antialias: true, premultipliedAlpha: true}); if (!g) return null;
  const RAD = Math.PI / 180, N = 48, PASSO = 1 / 40, STATI = ["riposo", "ascolto", "elabora", "parla"];
  const G = {stato: "riposo", t: 0, an: null, vol: 0, acuti: 0, picco: .08, st: new Float32Array(N), resto: 0, w: [1, 0, 0, 0], giri: [0, 1, 2, 3], v: [0, 0, 0, 0],
    nato: performance.now(), sguardo: [0, 0], meta: [0, 0], cambio: 0, fili: 1, ruota: 0, forza: 1, quadri: 0,
    durata: 2600, finito: 0, est: 0, arrivo: -1e9, colore: [1, .2, .12], chiaro: [1, .79, .66], auto: true, somma: 0, conta: 0, lenti: 0};
  // quanti fili: si parte da quanti ne reggeva l'ultima volta; piccoli schermi e telefoni partono leggeri
  const MINIMO = .16; try { G.fili = Math.max(MINIMO, Math.min(1, +localStorage.getItem("fili") || (innerWidth <= 1100 ? .36 : 1))); } catch (_) {}
  function adatta(ms) {                                  // due finestre lente di seguito (sotto 50 al secondo): meno fili. Un singolo intoppo non conta.
    if (!G.auto || ms > 250) return; G.somma += ms; if (++G.conta < 75) return; const m = G.somma / G.conta; G.somma = G.conta = 0;
    if (m < 20) { G.lenti = 0; return; } if (++G.lenti < 2) return; G.lenti = 0; G.fili = Math.max(MINIMO, G.fili * Math.max(.5, 17 / m)); try { localStorage.setItem("fili", G.fili.toFixed(3)); } catch (_) {}
  }

  const COMUNE = `#version 300 es
  precision highp float;
  uniform vec4 uDito,uUm,uOnda; uniform vec2 uPos; uniform float uScala; uniform float uT,uResp,uVol,uAcuti,uNasce,uLato; uniform vec4 uW,uGiri; uniform vec2 uSg,uTela; uniform float uS[${N}];
  float storia(float s){s=clamp(s*40.,0.,${N - 2}.);int i=int(s);return mix(uS[i],uS[i+1],fract(s));}   // volume di s secondi fa
  vec3 gy(vec3 p,float a){float k=cos(a),s=sin(a);return vec3(p.x*k-p.z*s,p.y,p.x*s+p.z*k);}
  vec3 gx(vec3 p,float a){float k=cos(a),s=sin(a);return vec3(p.x,p.y*k-p.z*s,p.y*s+p.z*k);}
  vec3 vivo(vec3 p,float k){                       // k = quanto il punto sente il corpo: 1 fili, meno le particelle lontane
    float r=length(p); vec3 n=p/(r+.001);
    float a=sin(n.x*9.+uT*2.1)*sin(n.y*11.-uT*1.7)*sin(n.z*8.+uT*1.3);
    p*=1.+k*uUm.y*(1.5*pow(abs(a),1.6)-.12)*smoothstep(.1,.6,r);                                        // punte: aculei quando è infastidita
    p+=k*uUm.x*.05*(.3+r)*vec3(sin(uT*13.+n.y*9.),cos(uT*15.+n.x*8.),sin(uT*11.+n.z*9.));                // tremore
    p.y-=k*uUm.z*(.1+.42*r*r+.1*n.x*n.x); p.x*=1.+k*uUm.z*.12;                                          // si affloscia
    p*=mix(1.,uScala,k);
    vec2 e=p.xy-uOnda.xy; float m=length(e),f=m-uOnda.z*1.9; p.xy+=e/(m+.001)*uOnda.w*exp(-f*f*26.)*.2;     // onda dal punto toccato
    e=p.xy-uDito.xy; m=length(e); p.xy+=e/(m+.02)*uDito.z*exp(-m*m/(uDito.w*uDito.w))*(uDito.z<0.?min(1.,m*2.2):1.);      // i fili si scostano dal dito, o lo cercano
    return p;}
  vec4 video(vec3 p){p.xy+=uPos; float f=2.9/(3.9-p.z);return vec4(p.x*f*.8*min(1.,uTela.y/uTela.x),p.y*f*.8*min(1.,uTela.x/uTela.y),0.,1.);}`;
  const FILO = COMUNE + `
  layout(location=0) in vec2 q; layout(location=1) in vec3 a; layout(location=2) in vec3 b; layout(location=3) in vec4 d; // strato, luce, caso, posizione lungo il filo
  uniform float uForza,uRuota; uniform vec2 uInc; uniform vec4 uTipo; out float vL; out float vB; out float vCaldo;
  // formati rotondi: tutto nasce dal centro e sfuma verso fuori. uTipo: x = 1 piatto (gira di fronte), y = quanto ondeggia, z = sfumatura, w = luce
  vec3 tondo(vec3 p){
    float r=length(p), v=storia(r*.34);
    float an=uRuota*1.6+uW.z*1.5*(1.-smoothstep(0.,1.15,r))*sin(uT*.9)+uW.w*v*.12*sin(uT*2.3);
    if(uTipo.x>.5)p.xy=mat2(cos(an),sin(an),-sin(an),cos(an))*p.xy; else p=gx(gy(p,an+uT*.06),.35+.2*sin(uT*.13));
    float n=sin(dot(p,vec3(2.7,2.1,3.1))+uT*.6)+sin(dot(p,vec3(-1.7,3.3,1.4))-uT*.43)+.6*sin(dot(p,vec3(4.1,-2.3,1.1))+uT*.9);
    float s=1.+uResp*2.+.035*n*uTipo.y;
    s+=uW.w*v*(.24+.07*n); s*=1.-.2*uW.y; s+=uW.y*storia(max(0.,1.-r)*.22)*(.13+.04*n);
    s+=uW.z*.07*sin(uT*3.4-r*8.);
    p*=s*1.05; p+=(.004+.022*r)*uTipo.y*vec3(sin(r*8.-uT*1.2+d.z*40.),cos(r*7.-uT+d.z*31.),sin(r*6.+uT*.9+d.z*23.))*(1.+uW.z*.7+uW.w*v*1.8);
    return gx(gy(p*mix(.03,1.,uNasce),uInc.x),uInc.y);}
  // particelle lontane: ognuna ha il suo giro, il suo verso e il suo vagare; la voce le spinge, l'ascolto le richiama
  vec3 vaga(vec3 p){
    float h=fract(d.z*13.7), k=fract(d.z*29.3), m=fract(d.z*51.1), r=length(p), w=(.035+.11*h)*(k<.5?-1.:1.);
    p=gy(p,uT*w+uRuota*(.4+h)*(k<.5?-1.:1.)); p=gx(p,(m-.5)*2.4+uT*w*.6*(m<.5?-1.:1.));
    p+=.16*vec3(sin(uT*(.21+.3*h)+k*40.),sin(uT*(.17+.33*k)+m*40.),sin(uT*(.19+.3*m)+h*40.))+.05*vec3(sin(uT*1.1+h*60.),cos(uT*.9+k*60.),0.);
    p*=1.+uResp+uW.w*storia(r*.3)*.16-.16*uW.y; p.z*=.6; return p*mix(.02,1.,uNasce);}
  vec3 forma(vec3 p){
    if(d.x>20.5)return vivo(vaga(p),.25);
    return vivo(tondo(p),1.);}
  void main(){
    vec3 A=forma(a),B=forma(b); float z=(A.z+B.z)*.5;
    vec4 pa=video(A),pb=video(B); vec2 sa=pa.xy*uTela*.5,sb=pb.xy*uTela*.5,dir=sb-sa; float l=length(dir); dir=l>.001?dir/l:vec2(1,0);
    float sp=max(.9,uTela.y/1000.)*(d.y>.86?1.35:.8)*(d.x>3.5?.62:1.); vec2 o=vec2(-dir.y,dir.x)*(q.y*(sp+.9));
    vec2 s=mix(sa,sb,q.x)+o; gl_Position=vec4(s/(uTela*.5),0.,1.);
    float r=length((A.xy+B.xy)*.5), v=storia(r*.32), prof=smoothstep(-1.1,1.1,z), u=d.w;
    bool st=d.x>3.5; float punte=st?smoothstep(1.,.8,u)*(d.x>19.5?1.:smoothstep(0.,.05,u)):pow(max(0.,sin(3.1416*u)),.6);
    // impulsi che corrono lungo i fili: pochi a riposo, tantissimi quando pensa, spinti dalla voce quando parla
    float cap=fract(d.z*17.3), vel=.16+.3*fract(d.z*5.7), testa=fract(uT*vel*(1.+1.3*uW.z+.5*uW.w)+d.z*7.1)*1.5-.2;
    float coda=(uW.y>.5?u-testa:testa-u), imp=coda>0.?exp(-coda*22.):exp(coda*90.);
    imp*=(st?.8:1.)*step(st?cap*2.4:cap,.1*uW.x+.3*uW.y+.75*uW.z+.55*uW.w)*(uW.x*.55+uW.y*(.35+uVol)+uW.z+uW.w*v*1.5);
    vL=d.y*(.1+.44*prof)*(.85+.1*uW.y-.12*uW.z)+uW.w*v*.3*d.y*(.35+prof)+uW.y*storia(max(0.,1.1-r)*.25)*.22*d.y;
    float ri=length((a.xy+b.xy)*.5), densi=d.x>19.5?1.:st?mix(.3,1.,smoothstep(.03,.42,ri))*(1.-.45*uW.w*v):1.; vL=(vL*uForza*densi+imp*(.35+.65*prof)*(st?.75*mix(.25,1.,smoothstep(.05,.4,ri)):1.))*punte*smoothstep(0.,.35,uNasce);
    if(d.x>19.5){float r3=length((a+b)*.5),f=exp(-r3*uTipo.z)*uTipo.w*mix(.17,1.,smoothstep(0.,.36,r3))*(1.-.35*uW.w*v); if(d.x>20.1)f*=mix(.22,1.,smoothstep(.27,.52,r3)); vL=(d.y*(.25+.75*prof)*uForza*(1.+uW.w*v*mix(.25,.85,smoothstep(.1,.6,r3))+uW.y*.15)+imp*.5*(.3+.7*prof)*mix(.4,1.,smoothstep(.2,.55,r3))*mix(.3,1.,smoothstep(.05,.4,r3)))*f*punte*smoothstep(0.,.35,uNasce);}
    if(d.x>20.5){float rl=length(a),lamp=.55+.45*sin(uT*(.6+1.7*fract(d.z*7.7))+d.z*90.); vL=d.y*lamp*(.35+.65*prof)*(1.05+uW.w*storia(rl*.3)*1.2+uW.z*.35+uW.y*.2)*smoothstep(2.5,1.2,rl)*smoothstep(.2,.9,uNasce);}
    vCaldo=clamp((d.x>20.5?.22:d.x>19.5?.6*exp(-r*r*14.):0.)+uW.w*v*(st?.42:.6)+imp*.9+uW.y*.14+(d.y>.86?.14:0.),0.,1.); vB=q.y*(sp+.9);}`;
  const FILO_F = `#version 300 es
  precision highp float; in float vL,vB,vCaldo; uniform vec3 uRosso,uChiaro; out vec4 o;
  void main(){float k=smoothstep(1.7,.25,abs(vB));vec3 c=mix(uRosso,uChiaro,vCaldo)*vL*k;o=vec4(c,0.);}`;
  // cuore: nessuna palla, solo luce che si addensa dove i fili si incontrano
  const DISCO = COMUNE + `
  layout(location=0) in vec2 q; out vec2 vP; void main(){vP=(vec2(q.x*2.-1.,q.y))*1.7;gl_Position=video(vec3(vP*uScala-vec2(0.,uUm.z*.1),0.));}`;
  const DISCO_F = COMUNE + `
  in vec2 vP; uniform vec3 uRosso,uChiaro; out vec4 o;
  void main(){
    float a=atan(vP.y,vP.x), di=length(vP)*(1.+.07*sin(a*3.+uT*.6)+.05*sin(a*5.-uT*.43)), v0=storia(0.);
    float cuore=exp(-di*di*(34.-16.*uW.w*v0))*(.2+.42*uW.w*v0+.2*uW.y*uVol+.16*uW.z*(.6+.4*sin(uT*5.)))*(1.+uResp*9.);
    float corpo=exp(-di*di*2.6)*(.085+.1*uW.w*uVol+.03*uW.z), onda=uW.w*storia(di*.32)*exp(-di*1.7)*.26;
    vec3 c=mix(uRosso,uChiaro,.55)*cuore+uRosso*corpo+mix(uRosso,uChiaro,.2)*onda; o=vec4(c*smoothstep(1.7,1.,di)*uNasce,0.);}`;
  // granelli che lasciano il centro: quanti e quanto forti lo decide il volume
  const GRANO = COMUNE + `
  layout(location=1) in vec3 a; layout(location=3) in vec4 d; out float vA;
  void main(){float u=fract(d.z+uT*(.05+.05*d.y)),v=storia(u*1.1);float par=fract(d.z*7.3+uT*.9);
    float t=mix(u,par,uW.w),r=mix(.08,1.4,uW.y>.5?1.-t:t); vec3 p=vivo(gy(a,uT*.05+t*.5)*r*(1.+uResp),.6);
    gl_Position=video(p); float f=uW.w*storia(t*.42)*1.1+uW.y*.35*(.3+uVol)+uW.z*.3+uW.x*.13;
    vA=f*sin(3.1416*t)*(p.z>-.2?1.:.25)*uNasce; gl_PointSize=max(1.5,uTela.y/520.)*(.7+.7*d.y+.6*uW.w*v);}`;
  const GRANO_F = `#version 300 es
  precision highp float; in float vA; uniform vec3 uRosso,uChiaro; out vec4 o; void main(){float r=length(gl_PointCoord-.5)*2.;o=vec4(mix(uRosso,uChiaro,.65)*vA*smoothstep(1.,.1,r),0.);}`;

  function programma(v, f) {
    const p = g.createProgram(); for (const [t, s] of [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]]) { const x = g.createShader(t); g.shaderSource(x, s); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(x)); g.attachShader(p, x); }
    g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw Error(g.getProgramInfoLog(p)); const u = {}, n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const k = g.getActiveUniform(p, i).name; u[k.replace("[0]", "")] = g.getUniformLocation(p, k); } return {p, u};
  }
  const pf = programma(FILO, FILO_F), pd = programma(DISCO, DISCO_F), pg = programma(GRANO, GRANO_F);
  const quad = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, quad); g.bufferData(g.ARRAY_BUFFER, new Float32Array([0, -1, 1, -1, 0, 1, 1, 1]), g.STATIC_DRAW);
  function insieme(l, ist = 1) {                                             // ogni riga: a(3) b(3) dati(4)
    const v = g.createVertexArray(); g.bindVertexArray(v); g.bindBuffer(g.ARRAY_BUFFER, quad); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
    if (l) { g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, l instanceof Float32Array ? l : Float32Array.from(l), g.STATIC_DRAW); [[1, 3, 0], [2, 3, 12], [3, 4, 24]].forEach(([i, n, o]) => { g.enableVertexAttribArray(i); g.vertexAttribPointer(i, n, g.FLOAT, false, 40, o); g.vertexAttribDivisor(i, ist); }); }
    g.bindVertexArray(null); return {v, n: l ? l.length / 10 : 0};
  }
  const disco = insieme(null); let grani;
  {
    let seme = 4711; const caso = () => (seme = (seme * 16807) % 2147483647) / 2147483647;
    const campi = Array.from({length: 4}, () => Array.from({length: 7}, () => { const a = caso() * 6.283, y = caso() * 2 - 1, r = Math.sqrt(1 - y * y), f = 1.6 + caso() * 3.4; return [Math.cos(a) * r * f, y * f, Math.sin(a) * r * f, caso() * 6.283, 1 / f]; }));
    G.semi = {caso, campi}; const s = []; for (let i = 0; i < 420; i++) { const y = 1 - 2 * (i + .5) / 420, a = i * 2.399963, r = Math.sqrt(1 - y * y); s.push(Math.cos(a) * r, y, Math.sin(a) * r, 0, 0, 0, 0, Math.random(), Math.random(), 0); } grani = insieme(s, 0);
  }

  const TIPO = [0, 1.1, 1.05, 1.35]; let trama = null;
  function costruisci() {
    const {caso, campi} = G.semi, gauss = () => Math.sqrt(-2 * Math.log(caso() + 1e-9)) * Math.cos(6.283 * caso()), l = [], S = 24;
    const verso = () => { const y = caso() * 2 - 1, a = caso() * 6.283, h = Math.sqrt(1 - y * y); return [Math.cos(a) * h, y, Math.sin(a) * h]; }, norma = v => { const m = Math.hypot(...v) || 1; return v.map(x => x / m); }, croce = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const filo = (f, n = S, luce = Math.pow(caso(), 1.7) * .75 + .25, tipo = 20) => { const c = caso(); let a = f(0); for (let i = 1; i <= n; i++) { const b = f(i / n); l.push(...a, ...b, tipo, luce, c, n < 5 ? .4 : (i - .5) / n); a = b; } };
    const corrente = (p, c, passo) => { const g3 = [0, 0, 0]; for (const [x, y, z, f, m] of campi[c]) { const w = Math.cos(p[0] * x + p[1] * y + p[2] * z + f) * m; g3[0] += w * x; g3[1] += w * y; g3[2] += w * z; } const v = norma(croce(p, g3)); return norma(p.map((x, i) => x + v[i] * passo)); };
    for (let n = 0; n < 2500; n++) {
      { const a = verso(), h = .1 + .74 * Math.pow(caso(), 1.7), b = norma(a.map(x => x + gauss() * (.22 + .5 * h))); filo(u => { const m = norma(a.map((x, i) => x * (1 - u) + b[i] * u)), r = .27 + h * Math.pow(Math.sin(3.1416 * u), .8); return m.map(x => x * r); }, S, Math.pow(caso(), 1.7) * .75 + .25, 20.3); }       // archi: partono dalla pelle del gomitolo
      if (n % 5 < 2) { const c = n % 4, passo = .09 + .08 * caso(), r0 = Math.min(.62, .04 + .3 * caso() + Math.abs(gauss()) * .11), dr = gauss() * .09, fuori = Math.min(1, r0 / .3); let p = verso(); const v = [p]; for (let i = 0; i < S; i++) v.push(p = corrente(p, c, passo)); filo(u => v[Math.round(u * S)].map(x => x * Math.max(.02, r0 + dr * u)), S, (.1 + .42 * Math.pow(caso(), 2.6)) * (1.75 - .75 * fuori)); }
      if (n % 10 < 9) { const r = .75 + 1.65 * Math.pow(caso(), .85), p = verso().map(x => x * r), t = verso(), L = .008 + .02 * caso(); filo(u => p.map((x, i) => x + t[i] * L * u), 1, .3 + .7 * Math.pow(caso(), 2), 21); }
    }
    trama = insieme(l);
  }
  function tonda(usa) { if (!trama) costruisci(); G.forza = .5 * Math.pow(.6 / G.fili, .6); usa(pf); g.bindVertexArray(trama.v); g.drawArraysInstanced(g.TRIANGLE_STRIP, 0, 4, Math.floor(trama.n * G.fili)); }

  // volume vero, regolato da solo: una voce bassa muove quanto una forte, ma pause e accenti restano
  const camp = new Float32Array(1024), spet = new Uint8Array(512);
  function senti(dt) {
    let v = 0, ac = 0;
    if (G.an) {
      G.an.getFloatTimeDomainData(camp); let q = 0; for (const x of camp) q += x * x; q = Math.sqrt(q / camp.length);
      G.picco = Math.max(q, G.picco * Math.exp(-dt * .25), .03); v = q < .004 ? 0 : Math.pow(Math.min(1, q / G.picco), .8);
      G.an.getByteFrequencyData(spet); let a = 0; for (let i = 90; i < 300; i++) a += spet[i]; ac = Math.min(1, a / 210 / 110);
    } else if (performance.now() - G.arrivo < 400) { G.picco = Math.max(G.est, G.picco * Math.exp(-dt * .25), .02); v = G.est < .003 ? 0 : Math.pow(Math.min(1, G.est / G.picco), .8); }
    else if (G.stato === "parla") v = Math.max(0, .3 + .3 * Math.sin(G.t * 9) * Math.sin(G.t * 2.3) + .2 * Math.sin(G.t * 5.1 + 1));            // audio non misurabile: un parlato leggero
    G.vol += (v - G.vol) * (1 - Math.exp(-dt * (v > G.vol ? 38 : 11))); G.acuti += (ac - G.acuti) * (1 - Math.exp(-dt * 20));
    G.resto += dt; while (G.resto >= PASSO) { G.st.copyWithin(1, 0); G.resto -= PASSO; } G.st[0] = G.vol;
  }
  // ---- umori: ogni numero scivola verso il nuovo, così un'emozione sfuma nell'altra ----
  const UM = {  //        velocità  grandezza tremore punte cade battito(al s) forza luce  respiro tinta              quanta
    serena:      {vel: 1,    sc: 1,    tr: 0,   pu: 0,   ca: 0,   bf: 0,   ba: 0,   lu: 1,    re: 1,   ti: [1, .2, .12],  q: 0},
    felice:      {vel: 1.5,  sc: 1.1,  tr: 0,   pu: 0,   ca: -.16, bf: 1.5, ba: .05, lu: 1.25, re: 1.6, ti: [1, .55, .12], q: .75},
    curiosa:     {vel: 1.15, sc: 1.05, tr: 0,   pu: .05, ca: 0,   bf: 0,   ba: 0,   lu: 1.12, re: .7,  ti: [.12, .72, .95], q: .92},
    infastidita: {vel: 2.1,  sc: .86,  tr: .5,  pu: .75, ca: 0,   bf: 2.6, ba: .035, lu: 1.35, re: .4, ti: [1, .06, .03], q: .8},
    spaventata:  {vel: 2.6,  sc: .58,  tr: 1,   pu: .12, ca: 0,   bf: 3.1, ba: .07, lu: .95,  re: .3,  ti: [.85, .8, 1],  q: .6},
    triste:      {vel: .42,  sc: .88,  tr: 0,   pu: 0,   ca: .95, bf: 0,   ba: 0,   lu: .7,  re: 2.6, ti: [.22, .36, 1], q: .8},
    assonnata:   {vel: .3,   sc: .82,  tr: 0,   pu: 0,   ca: .2,  bf: 0,   ba: 0,   lu: .4,   re: 4.2, ti: [.6, .3, .8],  q: .45}};
  const U = {...UM.serena, ti: [...UM.serena.ti]}; let base = "serena", adesso = "serena", batte = 0;
  const D = {giu: false, x: 0, y: 0, vx: 0, vy: 0, quando: 0, forza: 0, lento: 0, da: 0, fuga: [0, 0], vf: [0, 0], fastidio: 0, affetto: 0, spavento: 0, onda: [0, 0, 9, 0]};
  function inMondo(x, y) { const r = c.getBoundingClientRect(), a = r.height / r.width, k = .8 * 2.9 / 3.9; return [((x - r.left) / r.width * 2 - 1) / (k * Math.min(1, a)), (1 - (y - r.top) / r.height * 2) / (k * Math.min(1, 1 / a))]; }
  function dito(tipo, x, y) {
    const o = performance.now(), [mx, my] = x === undefined ? [D.x, D.y] : inMondo(x, y);
    if (tipo === "giu") {
      const fermo = o - D.da; D.giu = true; D.da = D.quando = o; D.x = mx; D.y = my; D.vx = D.vy = D.lento = 0; if (Math.hypot(mx - D.fuga[0], my - D.fuga[1]) > 1.25) return;
      D.onda = [mx - D.fuga[0], my - D.fuga[1], 0, 1]; D.fastidio = Math.min(1.2, D.fastidio + (fermo < 1500 ? .3 : .1)); if (adesso === "assonnata") D.spavento = 1;      // svegliata di soprassalto
    } else if (tipo === "muovi" && D.giu) {
      const dt = Math.max(.004, (o - D.quando) / 1000), k = Math.min(1, dt * 14); D.vx += ((mx - D.x) / dt - D.vx) * k; D.vy += ((my - D.y) / dt - D.vy) * k; D.x = mx; D.y = my; D.quando = o;
    } else if (tipo === "su") D.giu = false;
  }
  function vivi(dt) {
    if (performance.now() - D.quando > 90) D.vx *= Math.exp(-dt * 12), D.vy *= Math.exp(-dt * 12);
    const rx = D.x - D.fuga[0], ry = D.y - D.fuga[1], dist = Math.hypot(rx, ry), v = Math.hypot(D.vx, D.vy), sopra = D.giu && dist < 1.2, carezza = sopra && v > .12 && v < 2.6;
    D.lento = carezza ? D.lento + dt : Math.max(0, D.lento - dt * (sopra ? .5 : 2));
    if (sopra && v > 4) D.fastidio = Math.min(1.2, D.fastidio + dt * 1.1);
    if (sopra && D.lento > .7 && D.fastidio < .55) D.affetto = Math.min(1.2, D.affetto + dt * .7);
    D.fastidio *= Math.exp(-dt / (carezza && D.lento > .7 ? 1.6 : 5)); D.affetto *= Math.exp(-dt / 6); D.spavento *= Math.exp(-dt / 1.1);
    adesso = D.spavento > .35 ? "spaventata" : D.fastidio > .62 ? "infastidita" : D.affetto > .5 ? "felice" : base;
    const m = UM[adesso], k = 1 - Math.exp(-dt * (adesso === "spaventata" ? 12 : adesso === "infastidita" ? 6 : 2.2)); for (const n in m) if (n !== "ti" && n !== "bf") U[n] += (m[n] - U[n]) * k; U.bf = m.bf || U.bf; U.ti = U.ti.map((x, i) => x + (m.ti[i] - x) * k);
    // corpo su una molla: scansa il dito con uno scatto e poi torna; accarezzata, si avvicina
    const coccola = Math.min(1, D.affetto * 1.3) * (D.fastidio < .5 ? 1 : 0), spinta = sopra ? (.55 + .35 * Math.min(1, D.fastidio)) * Math.exp(-dist * dist * .9) : 0, ux = rx / (dist + .001), uy = ry / (dist + .001);
    const tx = ux * spinta * (coccola * .35 - (1 - coccola)), ty = uy * spinta * (coccola * .35 - (1 - coccola)), mo = adesso === "triste" || adesso === "assonnata" ? 9 : 46;
    [tx, ty + (adesso === "felice" ? .05 * Math.abs(Math.sin(G.t * 2.4)) : 0)].forEach((b, i) => { D.vf[i] += ((b - D.fuga[i]) * mo - D.vf[i] * (mo > 20 ? 7.5 : 5)) * dt; D.fuga[i] += D.vf[i] * dt; });
    D.forza += ((D.giu ? (coccola > .5 ? -.2 : .34) : 0) - D.forza) * (1 - Math.exp(-dt * (D.giu ? 16 : 5)));
    D.onda[2] += dt; D.onda[3] *= Math.exp(-dt * 1.5); batte = (batte + dt * U.bf) % 1;
    if (D.giu || adesso === "curiosa") { const a = D.giu ? [rx, ry] : [Math.sin(G.t * .9) * .9, Math.sin(G.t * .63 + 1) * .6]; G.meta = [-a[0] * .3, a[1] * .22]; }
    return Math.exp(-batte * 9) + .6 * Math.exp(-Math.abs(batte - .24) * 16);      // battito doppio, come un cuore
  }
  function disegna(dt) {
    if (!c.clientWidth) return;
    const dpr = Math.min(2, devicePixelRatio || 1), W = Math.round(c.clientWidth * dpr), H = Math.round(c.clientHeight * dpr); if (c.width !== W || c.height !== H) { c.width = W; c.height = H; }
    const cuore = vivi(dt); G.t += dt * U.vel; senti(dt); const t = G.t, tinta = (x, chiara) => x.map((v, i) => (v + ((chiara ? .62 + .38 * U.ti[i] : U.ti[i]) - v) * U.q) * U.lu * (1 + 1.6 * U.ba * cuore));
    STATI.forEach((s, i) => G.w[i] += ((G.stato === s ? 1 : 0) - G.w[i]) * (1 - Math.exp(-dt * (i === 1 ? 5 : 3.2))));
    const [ri, as, el, pa] = G.w;
    // respiro irregolare: tre ritmi che non si ripetono mai uguali
    const resp = (.012 * Math.sin(t * .83) + .008 * Math.sin(t * .51 + 1.3) + .005 * Math.sin(t * 1.37 + .4)) * (1 - .6 * as) * U.re + .01 * el * Math.sin(t * 2.3);
    const V = [[.1, -.13, .17, .08], [.05, -.05, .05, .05], [.75, -1.05, .9, -.6], [.17, -.2, .24, .14]];
    for (let k = 0; k < 4; k++) { const m = ri * V[0][k] + as * V[1][k] + el * V[2][k] * (.55 + .75 * Math.max(0, Math.sin(t * .9 + k * 1.7))) + pa * V[3][k] * (1 + 1.6 * G.vol); G.v[k] += (m - G.v[k]) * (1 - Math.exp(-dt * 3)); G.giri[k] += G.v[k] * dt; }
    if (t > G.cambio) { G.cambio = t + 4 + Math.random() * 7; if (G.stato !== "ascolto") G.meta = [(Math.random() - .5) * .22, (Math.random() - .5) * .12]; } if (G.stato === "ascolto") G.meta = [0, 0];
    G.sguardo = G.sguardo.map((x, i) => x + (G.meta[i] - x) * (1 - Math.exp(-dt * 1.4)));
    G.ruota += dt * (.018 + .3 * el + .05 * pa * G.vol); const x = Math.min(1, (performance.now() - G.nato) / G.durata), nasce = G.finito ? Math.pow(1 - Math.min(1, (performance.now() - G.finito) / G.durata), 2) : 1 - Math.pow(1 - x, 3);
    g.viewport(0, 0, W, H); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
    const TW = W, TH = H, usa = (p, lato = 0) => { const u = p.u; g.useProgram(p.p); const f = (n, v) => u[n] && g.uniform1f(u[n], v); f("uT", t); f("uResp", resp); f("uVol", G.vol); f("uAcuti", G.acuti); f("uNasce", nasce); f("uLato", lato); f("uForza", G.forza); f("uRuota", G.ruota); f("uScala", U.sc * (1 + U.ba * cuore)); u.uPos && g.uniform2f(u.uPos, D.fuga[0], D.fuga[1]); u.uUm && g.uniform4f(u.uUm, U.tr, U.pu, U.ca, 0); u.uDito && g.uniform4f(u.uDito, D.x - D.fuga[0], D.y - D.fuga[1], D.forza, .42); u.uOnda && g.uniform4fv(u.uOnda, D.onda); u.uInc && g.uniform2f(u.uInc, G.sguardo[0] * 1.5 + .16 * Math.sin(t * .21), G.sguardo[1] * 1.8 + .12 * Math.sin(t * .17 + 1));
      u.uW && g.uniform4fv(u.uW, G.w); u.uGiri && g.uniform4fv(u.uGiri, G.giri.map(a => a + G.sguardo[0])); u.uTela && g.uniform2f(u.uTela, TW, TH); u.uTipo && g.uniform4fv(u.uTipo, TIPO); u.uS && g.uniform1fv(u.uS, G.st); u.uRosso && g.uniform3fv(u.uRosso, tinta(G.colore)); u.uChiaro && g.uniform3fv(u.uChiaro, tinta(G.chiaro, true));
    };
    usa(pd); g.bindVertexArray(disco.v); g.drawArrays(g.TRIANGLE_STRIP, 0, 4); tonda(usa); usa(pg); g.bindVertexArray(grani.v); g.drawArrays(g.POINTS, 0, grani.n);
    g.bindVertexArray(null); G.quadri++;
  }
  let prima = performance.now();
  (function ciclo(o) { requestAnimationFrame(ciclo); if (!document.hidden && !(window.globoFermo && globoFermo())) { disegna(Math.max(0, Math.min(.05, (o - prima) / 1000))); adatta(o - prima); } prima = o; })(prima);
  return {dito, get umore() { return adesso; }, set umore(u) { if (UM[u]) { base = u; D.fastidio = D.affetto = D.spavento = D.lento = 0; } }, umori: Object.keys(UM), get corpo() { return {fuga: [...D.fuga], fastidio: D.fastidio, affetto: D.affetto}; }, get stato() { return G.stato; }, set stato(s) { G.stato = s; }, ascolta(a) { G.an = a; if (a) G.picco = .08; }, livello(v) { G.est = v; G.arrivo = performance.now(); }, get volume() { return G.vol; }, get quadri() { return G.quadri; },
    get fili() { return G.fili; }, set fili(v) { G.auto = false; G.fili = Math.max(.05, Math.min(1, v)); },
    colore(rgb) { const r = rgb.map(v => v / 255), rosso = rgb.join() === "255,59,48"; G.colore = rosso ? [1, .2, .12] : r; G.chiaro = rosso ? [1, .79, .66] : r.map(v => v + (1 - v) * .72); },
    nasci(ms = 2600) { G.finito = 0; G.nato = performance.now(); G.durata = ms; }, spegni(ms = 1500) { G.finito = performance.now(); G.durata = ms; }};
};
