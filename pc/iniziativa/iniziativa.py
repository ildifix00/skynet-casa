#!/usr/bin/python3
"""Skynet iniziativa: guarda la casa da sola, decide e tiene un diario. Gira sul Raspberry.
Modo in input_select.skynet_iniziativa: "osserva" scrive solo che cosa avrebbe fatto, "agisce" lo fa davvero, "spenta" non decide nulla.
Non tocca mai prese, ciabatta e stampante, non cancella, non riavvia il Raspberry e non cambia da sola il proprio modo.
Prove: "prova" controlla tutto una volta senza scrivere né agire; "racconta" stampa il diario delle ultime 24 ore."""
import asyncio, datetime, json, os, pathlib, re, sys, time
QUI = pathlib.Path(__file__).resolve().parent; BASE = QUI.parent
sys.path.insert(0, str(QUI)); import mappa
for d in ("diagnosi", "impara"): sys.path.insert(0, str(BASE / d))
ARCHIVIO, FUORI = QUI / "diario.json", BASE / "bentornato/fuori-da"
MODO, SENSORE, TELEFONO = "input_select.skynet_iniziativa", "sensor.skynet_iniziativa", "device_tracker.@@TELEFONO@@"
POSIZIONE, STANZE = "sensor.skynet_mappa", {"switch.camera": "camera", "switch.salottino_ufficio": "salottino ufficio", "light.luci_corridoio": "corridoio"}
AVVISO, AGGIORNATO = "notify/mobile_app_@@TELEFONO@@", pathlib.Path("/var/lib/skynet-aggiorna/quanti")
LUCI = {"camera": ("switch.camera", "la luce della camera"), "salottino": ("switch.salottino_ufficio", "la luce del salottino"), "corridoio": ("light.luci_corridoio", "le luci del corridoio")}
DIMENTICATE, CONTROLLI_OGNI, RIPOSO, SETTIMANA = 10 * 60, 15 * 60, 3600, 7 * 86400
RACCONTA = ("avrei", "fatto", "fallito", "risolto", "aggiornamento")      # le anomalie ancora aperte le dice già la diagnosi
def carica():
    try: d = json.loads(ARCHIVIO.read_text())
    except (OSError, ValueError): d = {}
    return {"inizio": time.time(), "righe": [], "aggiornato": 0, "settimana": False, "presenze": [], **d}
def salva(d): t = ARCHIVIO.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, indent=1)); t.replace(ARCHIVIO)
def durata(s):
    m = max(1, round(s / 60)); h = round(m / 60)
    return ("un minuto" if m == 1 else f"{m} minuti") if m < 60 else "un'ora" if h == 1 else f"{h} ore"
def frasi(righe, dal, massimo=3):
    """Le cose da raccontare da un certo momento in poi, senza ripetizioni, le più recenti."""
    l = []
    for r in righe:
        if r["t"] >= dal and r["tipo"] in RACCONTA and r["testo"] not in l: l.append(r["testo"])
    return l[-massimo:], max(0, len(l) - massimo)
def riassunto(righe, dal, massimo=3):
    l, altre = frasi(righe, dal, massimo)
    return " ".join(x[0].upper() + x[1:] + "." for x in l) + (f" E {'un' + chr(39) + 'altra cosa' if altre == 1 else f'altre {altre} cose'} nel diario." if altre else "")
chiave = lambda p: re.sub(r"\d+", "#", p)
def contrarie(a, b):
    """Accendere e spegnere la stessa luce quasi alla stessa ora è un viavai, non un'abitudine da imitare."""
    m = lambda x: int(x["ora"][:2]) * 60 + int(x["ora"][3:]); return a["disp"] == b["disp"] and a["stato"] != b["stato"] and abs(m(a) - m(b)) < 90
class Iniziativa:
    def __init__(s, ses, hh, prova=False):
        s.s, s.hh, s.prova, s.d = ses, hh, prova, carica(); s.gia, s.fermi, s.muta, s.problemi, s.ultimo_giro = {}, {}, 0, {}, 0; s.abitudini, s.giorno = [], None; s.visti, s.mappa_detta = {}, None; s.sentito = time.time()
    async def ha(s, m, p, dati=None):
        from aiohttp import ClientTimeout
        async with s.s.request(m, "http://127.0.0.1:8123/api/" + p, headers=s.hh, json=dati, timeout=ClientTimeout(total=15)) as r: r.raise_for_status(); return await r.json()
    def scrivi(s, tipo, testo):
        print(tipo + ":", testo, flush=True)
        if s.prova: return
        s.d["righe"] = (s.d["righe"] + [{"t": time.time(), "tipo": tipo, "testo": testo}])[-500:]; salva(s.d)
    async def modo(s):
        try: return (await s.ha("GET", "states/" + MODO))["state"]
        except Exception: return "osserva"                # nel dubbio non agisce mai
    async def decidi(s, nome, avrei, fatto, azione, pausa=RIPOSO):
        """Una decisione: in osservazione la scrive, in azione la esegue e controlla l'esito. La stessa non si ripete prima della pausa."""
        if time.time() - s.gia.get(nome, 0) < pausa: return
        m = "osserva" if s.prova else await s.modo()      # riletto adesso: "fermati" vale subito
        if m not in ("osserva", "agisce"): return
        s.gia[nome] = time.time()
        if m == "osserva": return s.scrivi("avrei", avrei)
        try: ok = await azione()
        except Exception as e: print(nome, type(e).__name__, str(e)[:120], flush=True); ok = False
        s.scrivi("fatto" if ok else "fallito", fatto if ok else "ci ho provato, ma non è riuscito: " + avrei.replace("avrei ", "volevo ", 1))
    async def luce(s, e, su):
        await s.ha("POST", "services/homeassistant/turn_" + ("on" if su else "off"), {"entity_id": e}); await asyncio.sleep(4)
        return (await s.ha("GET", "states/" + e))["state"] == ("on" if su else "off")
    # ---- decisioni ----
    async def dimenticate(s, st):
        """Luci accese quando l'utente è fuori da almeno 10 minuti. Chi altro c'è in casa non si vede: per questo solo le luci della mansarda."""
        try: da = float(FUORI.read_text())
        except (OSError, ValueError): return
        if st.get(TELEFONO) != "not_home" or time.time() - da < DIMENTICATE: return
        for k, (e, n) in LUCI.items():
            if st.get(e) == "on": await s.decidi(f"luce|{k}|{int(da)}", f"avrei spento {n}, rimasta accesa mentre eri fuori".replace("le luci del corridoio, rimasta accesa", "le luci del corridoio, rimaste accese"), f"ho spento {n} perché eri fuori", lambda e=e: s.luce(e, False), 86400)
    async def solite(s, st):
        """Un gesto abituale non ancora fatto 20 minuti dopo la solita ora, solo luci e solo con l'utente in casa."""
        ora = datetime.datetime.now()
        if s.giorno != ora.date():
            import impara; impara.HH = s.hh; x = impara.Stato(); await impara.cerca_abitudini(s.s, x); l = [a for a in x.proposte if a["disp"] in LUCI]; s.abitudini, s.giorno = [a for a in l if not any(contrarie(a, b) for b in l)], ora.date()
        if st.get(TELEFONO) != "home": return
        oggi = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")[ora.weekday()]
        for a in s.abitudini:
            h, m = map(int, a["ora"].split(":")); dopo = (ora.hour * 60 + ora.minute) - (h * 60 + m); e, n = LUCI[a["disp"]]; su = a["stato"] == "on"
            if oggi in a["giorni"] and 20 <= dopo < 30 and st.get(e) in ("on", "off") and st[e] != a["stato"]:
                await s.decidi(f"solita|{a['disp']}|{a['stato']}|{a['ora']}", f"avrei {'acceso' if su else 'spento'} {n}, come fai di solito verso le {h}" + (f" e {m:02}" if m else ""), f"ho {'acceso' if su else 'spento'} {n}, come fai di solito", lambda e=e, su=su: s.luce(e, su), 12 * 3600)
    async def segni(s, stati):
        """Mappa della casa: dove si è visto l'ultimo segno di presenza. Solo osservazione anche col permesso di agire: non si sa chi ha premuto."""
        nuovi = mappa.indizi(stati, s.visti)
        for e, stanza in mappa.M["voce"].items():
            x = next((x for x in stati if x["entity_id"] == e), None); t = x and mappa.quando(x["last_changed"])
            if not t or time.time() - t > 180: continue      # la storia si legge solo se il satellite si è mosso da poco
            da = datetime.datetime.fromtimestamp(time.time() - 300, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            h = await s.ha("GET", f"history/period/{da}?filter_entity_id={e}&minimal_response&no_attributes")
            v = mappa.parlato(h[0] if h else [], stanza, s.sentito)
            if v: s.sentito = v[-1]["t"]; nuovi = sorted(nuovi + v, key=lambda r: r["t"])
        if nuovi and not s.prova: s.d["presenze"] = mappa.aggiungi(s.d["presenze"], nuovi); salva(s.d)
        if await s.modo() != "spenta":
            for e, dove, t in mappa.dimenticate_altrove(stati, s.d["presenze"], time.time(), STANZE):
                n = next(n for x, n in LUCI.values() if x == e); k = f"altrove|{e}|{int(t)}"
                if k not in s.gia: s.gia[k] = time.time(); s.scrivi("avrei", f"avrei spento {n}: era accesa di sopra, ma l'ultimo segno di presenza era {mappa.NEL[dove]}".replace("le luci del corridoio: era accesa", "le luci del corridoio: erano accese"))
        u = s.d["presenze"][-1] if s.d["presenze"] else None
        if s.prova or s.mappa_detta == (u and u["ultimo"], bool(u and time.time() - u["ultimo"] < 3600)): return
        fresco = bool(u and time.time() - u["ultimo"] < 3600); ora = u and time.strftime("%H:%M", time.localtime(u["ultimo"]))
        await s.ha("POST", "states/" + POSIZIONE, {"state": u["stanza"] if fresco else "sconosciuta", "attributes": {"friendly_name": "Mappa della casa", "icon": "mdi:floor-plan",
            "frase": f"ultimo segno di presenza {mappa.NEL[u['stanza']]} alle {ora}" if fresco else "", "piano": mappa.piano(u["stanza"]) if fresco else None, "spostamenti": mappa.spostamenti(s.d["presenze"])}})
        s.mappa_detta = (u and u["ultimo"], fresco)
    async def voce(s):
        """Uscita audio sparita con lo schermo acceso: il rimedio provato il 2026-12-25."""
        import diagnosi
        from aiohttp import ClientTimeout
        async with s.s.get(diagnosi.PAGINA + "/dati", timeout=ClientTimeout(total=8)) as r: d = await r.json()
        if d.get("acceso") is not True: s.muta = 0; return
        async def c_e(): return "hdmi" in (await diagnosi.cmd("wpctl", "inspect", "@DEFAULT_AUDIO_SINK@")).lower()
        if await c_e(): s.muta = 0; return
        s.muta += 1
        if s.muta < 2: return
        async def rimedia():
            async with s.s.post(diagnosi.PAGINA + "/sveglia", timeout=ClientTimeout(total=8)): pass
            await asyncio.sleep(5); await diagnosi.cmd("systemctl", "--user", "restart", "wireplumber"); await asyncio.sleep(5); return await c_e()
        await s.decidi("audio", "avrei rimesso a posto l'audio, che era sparito", "ho rimesso a posto l'audio, che era sparito", rimedia)
    async def servizi(s):
        """Un programma di Skynet fermo per tre giri di fila: si riavvia quel programma, mai il Raspberry."""
        import diagnosi
        for d, extra, prima in ((diagnosi.SISTEMA, (), ("sudo", "-n")), (diagnosi.UTENTE, ("--user",), ())):
            stati = (await diagnosi.cmd("systemctl", *extra, "is-active", *d)).split()
            for (u, n), x in zip(d.items(), stati):
                s.fermi[u] = s.fermi.get(u, 0) + 1 if x in ("failed", "inactive") else 0
                if s.fermi[u] < 3: continue
                async def rimedia(u=u, extra=extra, prima=prima):
                    await diagnosi.cmd(*prima, "systemctl", *extra, "restart", u, t=30); await asyncio.sleep(5); return (await diagnosi.cmd("systemctl", *extra, "is-active", u)).strip() == "active"
                await s.decidi("servizio|" + u, f"avrei fatto ripartire {n}, che si era fermat" + ("a" if n.startswith("la ") else "o"), f"ho fatto ripartire {n}", rimedia)
    async def anomalie(s):
        """Gli stessi controlli della diagnosi ogni 15 minuti, senza svegliare lo schermo. Conta un problema visto due volte di fila."""
        import diagnosi; diagnosi.HH = s.hh; trovati = {}
        for n, f in diagnosi.CONTROLLI.items():
            if n == "casse": continue
            try:
                for p in await asyncio.wait_for(f(s.s), 14): trovati[chiave(p)] = p
            except Exception as e: print("controllo", n, type(e).__name__, flush=True); trovati.update({k: v["testo"] for k, v in s.problemi.items() if v["da"] == n})
            else:
                for k in trovati: s.problemi.setdefault(k, {"testo": trovati[k], "t": time.time(), "volte": 0, "da": n})
        for k in list(s.problemi):
            p = s.problemi[k]
            if k not in trovati:
                if p["volte"] >= 2: s.scrivi("risolto", f"per circa {durata(time.time() - p['t'])} ho notato un'anomalia, poi rientrata: {p['testo']}")
                del s.problemi[k]; continue
            p["volte"] += 1
            if p["volte"] == 2:
                s.scrivi("anomalia", p["testo"])
                if not s.prova and await s.modo() == "agisce": await s.avvisa("Skynet ha notato un'anomalia", p["testo"][0].upper() + p["testo"][1:] + ".")
        return list(trovati.values())
    async def avvisa(s, titolo, testo):
        try: await s.ha("POST", "services/" + AVVISO, {"title": titolo, "message": testo, "data": {"tag": "skynet_iniziativa"}})
        except Exception as e: print("avviso:", type(e).__name__, flush=True)
    async def aggiornamenti(s):
        try: t, n = AGGIORNATO.stat().st_mtime, int(AGGIORNATO.read_text())
        except (OSError, ValueError): return
        if t <= s.d["aggiornato"]: return
        primo, s.d["aggiornato"] = not s.d["aggiornato"], t
        if primo: salva(s.d)
        else: s.scrivi("aggiornamento", f"ho aggiornato il sistema del Raspberry, {n} pacchetti")
    async def settimana(s):
        """Finita la settimana di osservazione lo dice una volta sola. Il permesso di agire lo dà soltanto l'utente."""
        if s.d["settimana"] or time.time() - s.d["inizio"] < SETTIMANA: return
        s.d["settimana"] = True; salva(s.d); n = sum(r["tipo"] == "avrei" for r in s.d["righe"])
        if await s.modo() == "osserva": await s.avvisa("Skynet: settimana di osservazione finita", f"Avrei agito {n} volte. Di' \"leggi il diario\" per sentire cosa avrei fatto, oppure \"ti do il permesso di agire da sola\" per farmi cominciare.")
    async def pubblica(s):
        m = await s.modo(); t = riassunto(s.d["righe"], time.time() - 86400, 5)
        await s.ha("POST", "states/" + SENSORE, {"state": m, "attributes": {"friendly_name": "Iniziativa di Skynet", "icon": "mdi:head-lightbulb-outline", "problemi": sum(p["volte"] >= 2 for p in s.problemi.values()), "frase": t or "Nelle ultime 24 ore non ho avuto niente da fare.",
            "righe": [time.strftime("%d/%m %H:%M ", time.localtime(r["t"])) + r["testo"] for r in s.d["righe"][-20:]]}})
    async def giro(s):
        stati = await s.ha("GET", "states"); st = {x["entity_id"]: x["state"] for x in stati}; lavori = [("mappa", s.segni(stati)), ("luci", s.dimenticate(st)), ("abitudini", s.solite(st)), ("audio", s.voce()), ("servizi", s.servizi()), ("aggiornamenti", s.aggiornamenti())]
        if time.time() - s.ultimo_giro >= CONTROLLI_OGNI: s.ultimo_giro = time.time(); lavori.append(("anomalie", s.anomalie()))
        if not s.prova: lavori += [("settimana", s.settimana()), ("diario", s.pubblica())]
        for n, l in lavori:
            try: await l
            except Exception as e: print(n, type(e).__name__, str(e)[:160], flush=True)
async def main():
    from aiohttp import ClientSession
    hh = {"Authorization": "Bearer " + (BASE / "schermo/token").read_text().strip()}
    async with ClientSession() as ses:
        x = Iniziativa(ses, hh, "prova" in sys.argv)
        if x.prova: await x.giro(); print("problemi adesso:", [p["testo"] for p in x.problemi.values()], "abitudini:", x.abitudini, "modo:", await x.modo()); return
        salva(x.d); print("pronta", flush=True); await asyncio.sleep(0 if time.clock_gettime(time.CLOCK_BOOTTIME) > 300 else 240)      # dopo un'accensione i servizi partono con calma
        while True:
            try: await x.giro()
            except Exception as e: print("giro:", type(e).__name__, str(e)[:120], flush=True)
            await asyncio.sleep(60)
if __name__ == "__main__":
    if "racconta" in sys.argv: print(riassunto(carica()["righe"], time.time() - 86400, 5) or "niente")
    else: asyncio.run(main())
