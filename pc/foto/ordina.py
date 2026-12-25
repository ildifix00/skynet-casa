"""Skynet ordina le foto di PhotoPrism in album. Le guarda il modello sul PC: nessuna foto esce di casa.
Aggiunge album da solo. Elimina solo dopo una conferma dell'utente: una foto scelta va nell'Archivio di PhotoPrism,
dei doppioni identici si tolgono le copie e resta sempre la foto che PhotoPrism mostra."""
import asyncio, base64, datetime, filecmp, hashlib, json, os, pathlib, re, sys, time, unicodedata
from aiohttp import ClientSession, ClientTimeout, WSMsgType
D = pathlib.Path.home() / "skynet-chiosco/foto"
ORIGINALI = pathlib.Path(os.environ.get("SKYNET_ORIGINALI", "/mnt/foto/originals"))
PP, HA, IA = os.environ.get("SKYNET_PP", "http://127.0.0.1:2342/api/v1"), "http://127.0.0.1:8123", "http://@@IP_PC@@:11434"
MODELLO = "skynet"
HP = {"Authorization": "Bearer " + (D / "token-ordina").read_text().strip()}
HH = {"Authorization": "Bearer " + (pathlib.Path.home() / "skynet-chiosco/schermo/token").read_text().strip()}
ALBUM = {"Persone": "persone, ritratti, selfie, gruppi: le persone sono il soggetto", "Animali": "animali vivi", "Auto e veicoli": "automobili, camion, moto, bici, barche, mezzi da lavoro",
         "Cibo": "piatti, bevande, tavole apparecchiate", "Mare e natura": "mare, spiagge, montagne, cielo, piante, panorami", "Città e monumenti": "chiese, castelli, palazzi, strade, piazze, interni di musei",
         "Casa e lavori": "stanze, arredi, cantieri, impianti, attrezzi, riparazioni", "Oggetti": "prodotti, apparecchi, componenti, giocattoli, un oggetto in primo piano",
         "Documenti e schermate": "fogli, scontrini, etichette, schermate di telefono o computer, disegni, testo", "Altro": "sfocate, buie o che non rientrano in nessun altro gruppo"}
ARCHIVIO = D / "ordinate.json"
def carica(): return json.loads(ARCHIVIO.read_text()) if ARCHIVIO.exists() else {"foto": {}, "album": {}}
def salva(d): t = ARCHIVIO.with_suffix(".tmp"); t.write_text(json.dumps(d)); t.replace(ARCHIVIO)
async def pp(s, m, p, dati=None):
    async with s.request(m, PP + p, headers=HP, json=dati, timeout=ClientTimeout(total=40)) as r:
        if r.status >= 400: raise RuntimeError(f"PhotoPrism {r.status} su {p.split('?')[0]}")
        return await r.json(), r.headers.get("X-Preview-Token", "")
async def elenco(s):
    f, da, tok = {}, 0, ""
    while True:
        l, tok = await pp(s, "GET", f"/photos?count=500&offset={da}&merged=true&order=newest")
        f.update({x["UID"]: x for x in l if not x.get("Private")})
        if len(l) < 1: return f, tok
        da += 500
        if da > 100000: return f, tok
async def guarda(s, foto, tok):
    async with s.get(f"{PP}/t/{foto['Hash']}/{tok}/fit_720", timeout=ClientTimeout(total=40)) as r:
        if r.status != 200 or not r.content_type.startswith("image/jpeg"): raise RuntimeError("miniatura non disponibile")
        img = base64.b64encode(await r.read()).decode()
    d = {"model": MODELLO, "stream": False, "think": False, "keep_alive": 3600, "options": {"num_ctx": 16384, "temperature": 0, "num_predict": 120},
         "format": {"type": "object", "properties": {"soggetto": {"type": "string", "maxLength": 80}, "album": {"type": "string", "enum": list(ALBUM)}}, "required": ["soggetto", "album"]},
         "messages": [{"role": "user", "images": [img], "content": "Guarda la foto. In 'soggetto' scrivi in poche parole il soggetto principale. In 'album' scegli il gruppo più adatto:\n" + "\n".join(f"- {k}: {v}" for k, v in ALBUM.items())}]}
    async with s.post(IA + "/api/chat", json=d, timeout=ClientTimeout(total=120)) as r:
        r.raise_for_status(); j = json.loads((await r.json())["message"]["content"])
    if j.get("album") not in ALBUM: raise RuntimeError("risposta non valida")
    return j["album"], str(j.get("soggetto", ""))[:80]
STATO = {"testo": "ferme", "in_corso": False}
async def pubblica(s, testo, **a):
    STATO.update(testo=testo, **a)
    try:
        async with s.post(HA + "/api/states/sensor.skynet_foto", headers=HH, json={"state": testo[:250], "attributes": {"friendly_name": "Foto di Skynet", "icon": "mdi:image-multiple", **{k: v for k, v in STATO.items() if k != "testo"}}}, timeout=ClientTimeout(total=10)) as r: r.raise_for_status()
    except Exception as e: print("stato:", e, flush=True)
async def aggiorna(s):
    """Rilegge le cartelle delle foto. Lo fa PhotoPrism sul Raspberry: non servono né il PC né internet."""
    prima = len((await elenco(s))[0])
    p = await asyncio.create_subprocess_exec("sudo", "-n", "docker", "exec", "photoprism-photoprism-1", "photoprism", "index", stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    if await p.wait(): raise RuntimeError("aggiornamento delle cartelle non riuscito")
    return max(0, len((await elenco(s))[0]) - prima)
# ---- album di telefono e tablet: l'app carica in originals/<dispositivo>/<album>/ ----
def nome_album(cartella): return re.sub(r" \d{6,}$", "", cartella).strip() or cartella      # l'app aggiunge un numero agli album omonimi
def su_disco():
    """Tutte le foto e i video sul disco: percorso relativo -> (peso, data). Salta file e cartelle nascosti."""
    r = {}
    for base, cart, file in os.walk(ORIGINALI):
        cart[:] = [c for c in cart if not c.startswith(".")]
        for n in file:
            p = pathlib.Path(base, n)
            if n.startswith(".") or p.is_symlink(): continue
            try: i = p.stat()
            except OSError: continue
            if i.st_size: r[str(p.relative_to(ORIGINALI))] = (i.st_size, i.st_mtime_ns)
    return r
IMPRONTE = {}
def impronte(disco):
    """SHA1 dei soli file con lo stesso peso di un altro: è la stessa impronta usata da PhotoPrism."""
    per_peso = {}
    for n, (peso, _) in disco.items(): per_peso.setdefault(peso, []).append(n)
    r = {}
    for l in per_peso.values():
        for n in l if len(l) > 1 else ():
            k = (n, *disco[n])
            if k not in IMPRONTE:
                try:
                    with open(ORIGINALI / n, "rb") as f: IMPRONTE[k] = hashlib.file_digest(f, "sha1").hexdigest()
                except OSError: continue
            r[n] = IMPRONTE[k]
    for k in [k for k in IMPRONTE if disco.get(k[0]) != k[1:]]: del IMPRONTE[k]
    return r
def indice(foto):
    """Nome del file e impronta -> foto, solo per i file originali che PhotoPrism mostra."""
    nomi, sha = {}, {}
    for u, f in foto.items():
        for x in f.get("Files") or ():
            if x.get("Root") == "/": nomi[x["Name"]] = u; sha[x["Hash"]] = u
    return nomi, sha
def trova_doppioni(disco, imp, nomi):
    """Gruppi di file identici: si tiene quello mostrato da PhotoPrism. Se PhotoPrism non ne mostra nessuno, il gruppo si lascia stare."""
    g = {}
    for n, h in imp.items(): g.setdefault(h, []).append(n)
    r = []
    for h, l in sorted(g.items()):
        tieni = [n for n in l if n in nomi]; copie = sorted(n for n in l if n not in nomi)
        if tieni and copie: r.append({"h": h, "tieni": tieni[0], "copie": copie, "peso": disco[tieni[0]][0]})
    return r
async def album_cartelle(s, foto, disco, imp):
    """Mette le foto di telefono e tablet in album con lo stesso nome. Una foto tolta a mano dall'album non viene rimessa."""
    nomi, sha = indice(foto); a = carica(); messe = a.setdefault("messe", {}); da_mettere, mancano = {}, 0
    for n in disco:
        p = n.split("/")
        if len(p) != 3: continue
        u = nomi.get(n) or sha.get(imp.get(n)); t = nome_album(p[1])
        if not u: mancano += 1
        elif u not in messe.get(t, ()): da_mettere.setdefault(t, set()).add(u)
    if not da_mettere: return mancano
    esistenti = {x["Title"]: x["UID"] for x in (await pp(s, "GET", "/albums?count=1000&type=album"))[0]}
    for t, u in da_mettere.items():
        u = sorted(u); id_ = esistenti.get(t) or (await pp(s, "POST", "/albums", {"Title": t}))[0]["UID"]
        for i in range(0, len(u), 200): await pp(s, "POST", f"/albums/{id_}/photos", {"photos": u[i:i + 200]})
        a = carica(); m = a.setdefault("messe", {}); m[t] = sorted(set(m.get(t, ())) | set(u)); salva(a); print("album", len(u), "foto", flush=True)
    return mancano
DOPPI = {"lista": [], "chiesto": 0}
def copie(l): return sum(len(x["copie"]) for x in l)
def mb(l): return max(1, round(sum(x["peso"] * len(x["copie"]) for x in l) / 1e6))
def frase_doppioni(l): n = copie(l); return f"{'una copia identica' if n == 1 else f'{n} copie identiche'}, {mb(l)} megabyte"
async def controlla(s, avvisa=True):
    """Album dalle cartelle e ricerca dei doppioni. Restituisce quanti file PhotoPrism non conosce ancora."""
    foto = (await elenco(s))[0]; disco = await asyncio.to_thread(su_disco); imp = await asyncio.to_thread(impronte, disco)
    mancano = await album_cartelle(s, foto, disco, imp); a = carica(); tenuti = set(a.get("tenuti", ())); avvisati = set(a.get("avvisati", ()))
    l = DOPPI["lista"] = [x for x in trova_doppioni(disco, imp, indice(foto)[0]) if x["h"] not in tenuti]
    await pubblica(s, STATO["testo"], doppioni=copie(l), doppioni_mb=mb(l) if l else 0, doppioni_lista=[{"h": x["h"], "tieni": x["tieni"], "copie": x["copie"][:5]} for x in l[:40]])
    if avvisa and {x["h"] for x in l} - avvisati:                      # una sola notifica per ogni gruppo nuovo
        await avviso(s, "Foto doppie", f"Ho trovato {frase_doppioni(l)}. Elimino le copie? Di ogni foto ne resta una.", True); a = carica(); a["avvisati"] = sorted(avvisati | {x["h"] for x in l}); salva(a)
    return mancano
async def avviso(s, titolo, testo, chiedi=False):
    d = {"tag": "skynet_doppioni"}
    if chiedi: d["actions"] = [{"action": "SKYNET_DOPPIONI_SI", "title": "Elimina le copie"}, {"action": "SKYNET_DOPPIONI_NO", "title": "Tieni tutto"}]
    async with s.post(HA + "/api/services/notify/mobile_app_@@TELEFONO@@", headers=HH, json={"title": titolo, "message": testo, "data": d}, timeout=ClientTimeout(total=10)) as r: r.raise_for_status()
async def togli_doppioni(s, viste):
    """Elimina le copie già mostrate all'utente. Prima di ogni eliminazione rilegge i due file per intero."""
    nomi = indice((await elenco(s))[0])[0]; n = peso = saltate = 0; radice = ORIGINALI.resolve()
    for x in viste:
        tieni = ORIGINALI / x["tieni"]
        for c in x["copie"]:
            p = ORIGINALI / c
            try:
                buono = x["tieni"] in nomi and c not in nomi and tieni.is_file() and p.is_file() and not p.is_symlink() and radice in p.resolve().parents and not os.path.samefile(p, tieni) and await asyncio.to_thread(filecmp.cmp, p, tieni, False)
            except OSError: buono = False
            if not buono: saltate += 1; continue
            k = await asyncio.create_subprocess_exec("sudo", "-n", "rm", "--", str(p))
            if await k.wait() or p.exists(): saltate += 1
            else: n += 1; peso += x["peso"]; print("copia eliminata, resta", x["h"][:10], flush=True)
    filecmp.clear_cache(); await controlla(s, False)
    return (f"Ho eliminato {'una copia' if n == 1 else f'{n} copie'}, {max(1, round(peso / 1e6))} megabyte. Di ogni foto ne resta una." if n else "Non ho eliminato niente.") + (f" Lasciate stare perché cambiate nel frattempo: {saltate}." if saltate else "")
async def tieni_doppioni(s):
    a = carica(); a["tenuti"] = sorted(set(a.get("tenuti", ())) | {x["h"] for x in DOPPI["lista"]}); salva(a); await controlla(s, False); return "Va bene, le tengo tutte e non te lo chiedo più."
async def doppioni(s, az, ev):
    if az == "doppioni":
        await controlla(s, False); l = DOPPI["lista"]
        if not l: return "Non ci sono foto doppie."
        DOPPI["chiesto"] = time.monotonic(); DOPPI["viste"] = l; return f"Ho trovato {frase_doppioni(l)}. Se vuoi eliminare le copie, di': conferma elimina doppioni. Di ogni foto ne resta una."
    if az == "tieni_doppioni": return await tieni_doppioni(s)
    if az == "conferma_doppioni":                                     # a voce: solo entro due minuti dalla domanda
        if not DOPPI["chiesto"] or time.monotonic() - DOPPI["chiesto"] > 120: return "Prima chiedimi: ci sono foto doppie?"
        DOPPI["chiesto"] = 0; return await togli_doppioni(s, DOPPI["viste"])
    return await togli_doppioni(s, DOPPI["lista"]) if DOPPI["lista"] else "Non ci sono foto doppie."
async def elimina(s, az, u):
    """Foto scelta dall'utente sullo schermo: nell'Archivio di PhotoPrism, da dove si può riprendere."""
    if not re.fullmatch(r"p[a-z0-9]{15}", u): return "Foto non valida."
    await pp(s, "POST", "/batch/photos/" + ("archive" if az == "elimina" else "restore"), {"photos": [u]})
    return "Foto eliminata." if az == "elimina" else "Foto ripristinata."
async def sorveglia(s, lavoro):
    """Ogni 5 minuti guarda se sono arrivati file nuovi; rilegge PhotoPrism solo se è cambiato qualcosa, e riprova finché non li ha indicizzati."""
    prima, prove = None, 0
    while True:
        try:
            ora = await asyncio.to_thread(lambda: hash(frozenset(su_disco().items())))
            if ora != prima: prima, prove = ora, 6
            if prove > 0 and not (lavoro["t"] and not lavoro["t"].done()):
                async with lavoro["blocco"]: mancano = await controlla(s)
                prove = prove - 1 if mancano else 0
        except Exception as e: print("sorveglia:", type(e).__name__, str(e)[:120], flush=True)
        await asyncio.sleep(300)
def quante(n): return "nessuna foto nuova" if not n else "una foto nuova" if n == 1 else f"{n} foto nuove"
async def solo_aggiorna(s):
    try: await pubblica(s, "Aggiorno le cartelle", in_corso=True); await pubblica(s, "Cartelle aggiornate: " + quante(await aggiorna(s)), in_corso=False)
    except Exception as e: print("aggiorna:", e, flush=True); await pubblica(s, "Non riesco ad aggiornare le cartelle", in_corso=False)
async def pc_acceso():
    try: _, w = await asyncio.wait_for(asyncio.open_connection("@@IP_PC@@", 11434), 2); w.close(); return True
    except Exception: return False
def piatto(t): return " ".join("".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").casefold().split())
async def trova_album(s, nome):
    """Album con quel nome; se manca, l'unico che lo contiene. Il secondo valore dice se il nome è uguale."""
    l = (await pp(s, "GET", "/albums?count=1000&type=album"))[0]; n = piatto(nome)
    u = next((x for x in l if piatto(x["Title"]) == n), None)
    if u: return u, True
    v = [x for x in l if n and n in piatto(x["Title"])]
    return (v[0] if len(v) == 1 else None), False
def periodo(da, al, anno):
    """Giorni MM-GG e anno a parte: i modelli non sanno che anno è. Senza anno vale l'ultima volta che c'è stato quel giorno."""
    da, al, anno, oggi = str(da or "").strip()[:10][-5:], str(al or "").strip()[:10][-5:], str(anno or "").strip()[:4], datetime.date.today()
    if not da and anno: da, al = "01-01", "12-31"
    al = al or da
    def g(a, x): return datetime.date.fromisoformat(f"{a}-{x}")
    for a in [int(anno)] if anno else range(oggi.year, oggi.year - 5, -1):
        try: i = g(a, da)
        except ValueError: continue
        if anno or i <= oggi:
            f = g(a, al); return i, f if f >= i else g(a + 1, al)
    raise ValueError(da)
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
def data_parlata(t):
    """Capisce '8 dicembre', 'dal 3 al 5 agosto 2026', 'agosto', '2025', 'ieri' senza modello di linguaggio."""
    t = re.sub(r"^(di|del|dell|della|dello|in|nel|scattate|fatte)\b[' ]*", "", " ".join(str(t).lower().replace("’", "'").strip(" .!?").split())).replace("primo", "1").replace("1°", "1")
    fa = {"oggi": 0, "ieri": 1, "l'altro ieri": 2, "altro ieri": 2, "avantieri": 2}
    if t in fa: g = datetime.date.today() - datetime.timedelta(days=fa[t]); return g, g
    m = re.fullmatch(r"(?:(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}))?)", t)
    if m: return periodo(f"{int(m[2]):02}-{int(m[1]):02}", "", m[3])
    M = "|".join(MESI)
    m = re.fullmatch(rf"(?:dal?l?'? ?)(\d{{1,2}})(?: ({M}))?(?: (?:del )?(\d{{4}}))? al?l?'? ?(\d{{1,2}}) ({M})(?: (?:del )?(\d{{4}}))?", t)
    if m:
        m2 = MESI.index(m[5]) + 1; m1 = MESI.index(m[2]) + 1 if m[2] else m2; a = m[3] or (str(int(m[6]) - (m1 > m2)) if m[6] else "")
        return periodo(f"{m1:02}-{int(m[1]):02}", f"{m2:02}-{int(m[4]):02}", a)
    m = re.fullmatch(rf"(?:(\d{{1,2}}) )?({M})(?: (?:del )?(\d{{4}}))?", t)
    if m:
        k = MESI.index(m[2]) + 1
        if m[1]: return periodo(f"{k:02}-{int(m[1]):02}", "", m[3])
        i, _ = periodo(f"{k:02}-01", "", m[3]); return i, (i.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
    if re.fullmatch(r"(?:l'anno )?\d{4}", t): return periodo("", "", t[-4:])
    raise ValueError(t)
def pulisci(nome):
    """Toglie dal nome dell'album le parole che fanno parte della frase."""
    nome = re.sub(r"\s+(su|in|dentro)\s+(photo|foto)\s?-?pris\w*$", "", nome.strip(" .!?\"'"), flags=re.I)
    return re.sub(r"^(chiamat[oa]|di nome|con (il )?nome|dal nome)\s+", "", nome, flags=re.I).strip(" .!?\"'")
def detto(g): return f"{g.day}/{g.month}/{g.year}"
async def album(s, ev):
    """Crea un album con nome libero, lo riempie con le foto di un periodo o lo mostra sugli schermi."""
    az, nome = str(ev.get("azione")), " ".join("".join(c for c in str(ev.get("album") or "") if c.isprintable()).split())[:120]
    quando = str(ev.get("quando") or "")
    if az == "crea_album" and (m := re.search(r"^(.+?) (?:con|e mettici) (?:dentro )?(?:tutte )?le foto (.+)$", nome, re.I)): az, nome, quando = "riempi_album", m[1], m[2]
    nome = pulisci(nome)[:80]
    if az == "chiudi": await evento(s, "skynet_foto_mostra", {"azione": "chiudi"}); return "Ho chiuso le foto."
    if az == "apri" and not nome: await evento(s, "skynet_foto_mostra", {"azione": "apri"}); return "Ho aperto le foto sullo schermo di Skynet."
    if not nome: return "Manca il nome dell'album."
    a, uguale = await trova_album(s, nome)
    if az == "apri":
        if not a: return f"Non trovo un album chiamato {nome}."
        await evento(s, "skynet_foto_mostra", {"azione": "apri", "id": a["UID"], "nome": a["Title"]}); return f"Ho aperto l'album {a['Title']} sullo schermo di Skynet."
    if az == "crea_album":
        if a and uguale: return f"L'album {a['Title']} esiste già."
        await pp(s, "POST", "/albums", {"Title": nome}); return f"Ho creato l'album {nome}. È vuoto."
    try: da, al = data_parlata(pulisci(quando)) if quando else periodo(ev.get("data_da"), ev.get("data_a"), ev.get("anno"))
    except ValueError: return "Non ho capito la data delle foto. Dimmi per esempio: 8 dicembre, oppure dal 3 al 5 agosto."
    # Senza una data certa (TakenSrc vuoto) PhotoPrism usa quella del file: meglio non aggiungerle.
    u = [f["UID"] for f in (await elenco(s))[0].values() if f.get("TakenSrc") not in ("", None, "estimate") and da.isoformat() <= f["TakenAtLocal"][:10] <= al.isoformat()]
    quando = f"del {detto(da)}" if da == al else f"dal {detto(da)} al {detto(al)}"
    if not u: return f"Non ci sono foto {quando}. Non ho cambiato nessun album."
    nuovo = not a
    if nuovo: a = (await pp(s, "POST", "/albums", {"Title": nome}))[0]
    await pp(s, "POST", f"/albums/{a['UID']}/photos", {"photos": u})
    return f"Ho messo {len(u)} foto {quando} nell'album {a['Title']}" + (", che ho appena creato." if nuovo else ".")
async def evento(s, nome, dati):
    async with s.post(HA + "/api/events/" + nome, headers=HH, json=dati, timeout=ClientTimeout(total=10)) as r: r.raise_for_status()
async def ordina(s):
    a = carica()
    try:
        await pubblica(s, "Aggiorno le cartelle", in_corso=True); n = await aggiorna(s)
        if not await pc_acceso(): return await pubblica(s, f"Cartelle aggiornate: {quante(n)}. Le smisto in album quando il PC è acceso", in_corso=False)
        foto, tok = await elenco(s); nuove = [f for u, f in foto.items() if u not in a["foto"]]
        if not nuove: return await pubblica(s, "Tutte le foto sono già ordinate", in_corso=False)
        esistenti = {x["UID"]: x["Title"] for x in (await pp(s, "GET", "/albums?count=1000&type=album"))[0]}
        fatte = errori = di_fila = 0; t0 = time.time(); await pubblica(s, f"Ordino 0 di {len(nuove)}", in_corso=True)
        for f in nuove:
            try:
                k, _ = await guarda(s, f, tok)
                if a["album"].get(k) not in esistenti:                 # album mancante: riusa quello con lo stesso nome o creane uno
                    u = next((u for u, t in esistenti.items() if t == k), None)
                    if not u: u = (await pp(s, "POST", "/albums", {"Title": k}))[0]["UID"]
                    a["album"][k] = u; esistenti[u] = k; salva(a)
                await pp(s, "POST", f"/albums/{a['album'][k]}/photos", {"photos": [f["UID"]]})
                a["foto"][f["UID"]] = k; salva(a); fatte += 1; di_fila = 0
            except Exception as e:
                errori += 1; di_fila += 1; print("foto saltata:", type(e).__name__, str(e)[:120], flush=True)
                if di_fila >= 4: return await pubblica(s, f"Mi sono fermato dopo {fatte} foto: PC o PhotoPrism non raggiungibile", in_corso=False)
            if (fatte + errori) % 5 == 0: await pubblica(s, f"Ordino {fatte + errori} di {len(nuove)}", in_corso=True)
        await pubblica(s, f"{fatte} foto ordinate" + (f", {errori} da riprovare" if errori else ""), in_corso=False); print("finito", fatte, errori, round(time.time() - t0), "s", flush=True)
    except Exception as e: print("ordina:", e, flush=True); await pubblica(s, "Non riesco a ordinare le foto: PhotoPrism non risponde", in_corso=False)
def riassunto():
    c = {}
    for k in carica()["foto"].values(): c[k] = c.get(k, 0) + 1
    return ", ".join(f"{k} {n}" for k, n in sorted(c.items(), key=lambda x: -x[1])) or "nessuna foto ordinata"
async def rispondi(s, ev, lavoro):
    az = str(ev.get("azione"))
    if az in ("ordina", "aggiorna"):
        if lavoro["t"] and not lavoro["t"].done(): m = "Ci sto già lavorando: " + STATO["testo"]
        elif az == "aggiorna": lavoro["t"] = asyncio.create_task(solo_aggiorna(s)); m = "Aggiorno le cartelle delle foto. Le nuove compaiono tra poco."
        elif await pc_acceso(): lavoro["t"] = asyncio.create_task(ordina(s)); m = "Ho iniziato a ordinare le foto nuove in album. Ci vuole qualche minuto."
        else: lavoro["t"] = asyncio.create_task(ordina(s)); m = "Il PC è spento: aggiorno le cartelle, così vedi le foto nuove. Le smisto in album quando il PC è acceso."
    elif az in ("crea_album", "riempi_album", "apri", "chiudi"):
        try:
            async with lavoro["blocco"]: m = await album(s, ev)
        except Exception as e: print("album:", type(e).__name__, str(e)[:120], flush=True); m = "Non ci sono riuscito: PhotoPrism non risponde."
    elif az in ("doppioni", "conferma_doppioni", "togli_doppioni", "tieni_doppioni", "elimina", "ripristina"):
        try:
            async with lavoro["blocco"]: m = await (elimina(s, az, str(ev.get("foto"))) if az in ("elimina", "ripristina") else doppioni(s, az, ev))
        except Exception as e: print("elimina:", type(e).__name__, str(e)[:120], flush=True); m = "Non ci sono riuscito: PhotoPrism non risponde."
    elif az != "stato": m = "Errore: non ho fatto nulla, manca l'azione. Ripeti la chiamata con azione uguale a crea_album, riempi_album, apri, chiudi, aggiorna, ordina oppure stato."
    else: m = (STATO["testo"] + ". " if STATO["in_corso"] else "") + f"Foto già sistemate, per album: {riassunto()}." + (f" Ci sono anche {frase_doppioni(DOPPI['lista'])}." if DOPPI["lista"] else "")
    await asyncio.sleep(.3)
    if ev.get("notifica"): return await avviso(s, "Foto doppie", m)
    async with s.post(HA + "/api/events/skynet_foto_risposta", headers=HH, json={"id": ev.get("id"), "testo": m}) as r: r.raise_for_status()
async def main():
    lavoro = {"t": None, "blocco": asyncio.Lock()}
    async with ClientSession() as s:
        guardia = asyncio.create_task(sorveglia(s, lavoro))
        while True:
            try:
                async with s.ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30) as w:
                    await w.receive_json(); await w.send_json({"type": "auth", "access_token": HH["Authorization"][7:]})
                    if (await w.receive_json())["type"] != "auth_ok": raise RuntimeError("token rifiutato")
                    await w.send_json({"id": 1, "type": "subscribe_events", "event_type": "skynet_foto"}); await w.send_json({"id": 2, "type": "subscribe_events", "event_type": "mobile_app_notification_action"}); print("collegato", flush=True); await pubblica(s, STATO["testo"])
                    async for m in w:
                        if m.type != WSMsgType.TEXT: break
                        j = json.loads(m.data)
                        if j["type"] != "event": continue
                        ev = j["event"]["data"]
                        if j["id"] == 2:                                  # risposta alla notifica sul telefono
                            az = {"SKYNET_DOPPIONI_SI": "togli_doppioni", "SKYNET_DOPPIONI_NO": "tieni_doppioni"}.get(ev.get("action"))
                            if not az: continue
                            ev = {"azione": az, "notifica": True}
                        asyncio.create_task(rispondi(s, ev, lavoro))
            except Exception as e: print("home assistant:", e, flush=True)
            await asyncio.sleep(5)
async def campione(n):
    """Prova: guarda n foto sparse, senza creare nulla."""
    async with ClientSession() as s:
        foto, tok = await elenco(s); l = list(foto.values()); print("foto", len(l))
        cart = pathlib.Path("/tmp/campione"); cart.mkdir(exist_ok=True)
        for i, f in enumerate(l[:: max(1, len(l) // n)][:n]):
            t = time.time()
            try: r = await guarda(s, f, tok)
            except Exception as e: r = repr(e)[:150]
            async with s.get(f"{PP}/t/{f['Hash']}/{tok}/tile_224") as x: (cart / f"{i:02}.jpg").write_bytes(await x.read())
            print(i, f["Type"], round(time.time() - t, 1), r, flush=True)
if __name__ == "__main__": asyncio.run(campione(int(sys.argv[2])) if sys.argv[1:2] == ["campione"] else main())
