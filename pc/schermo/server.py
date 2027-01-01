"""Schermo di Skynet: serve la grafica Mark II, parla con Home Assistant e accende/spegne lo schermo. Solo su 127.0.0.1."""
import asyncio, contextvars, hmac, ipaddress, json, os, pathlib, re, shutil, socket, time
import aspetto, casse, dialogo, psutil, strada, umore
from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
D = pathlib.Path(__file__).parent
HA, LOCALE = os.environ.get("SKYNET_HA", "http://127.0.0.1:8123"), os.environ.get("SKYNET_LOCALE") == "1"   # LOCALE = finestra sul PC, senza gestione dello schermo
def chiave():
    if (D / "token").exists(): return (D / "token").read_text().strip()
    c = json.loads((pathlib.Path.home() / ".claude.json").read_text(encoding="utf-8"))
    return c["mcpServers"]["home-assistant"]["headers"]["Authorization"].removeprefix("Bearer ").strip()
TOKEN = chiave()
H = {"Authorization": f"Bearer {TOKEN}"}
PP = os.environ.get("SKYNET_FOTO") or HA.rsplit(":", 1)[0] + ":2342"; PP += "/api/v1"
DETTE = "input_number.skynet_notifiche_dette"
CHIAVE_FOTO = next((p.read_text().strip() for p in (D / "token-foto", D.parent / "foto/token-schermi") if p.exists()), "")   # chiave in sola lettura
FOTO = {"tok": ""}
METEO, LN, LP = "weather.forecast_casa", "todo.notifiche_skynet", "todo.promemoria_skynet"
SAT = {"idle": "riposo", "listening": "ascolto", "processing": "elabora", "responding": "parla"}
FILE_ASP = D / "aspetto-salvato.json"                    # copia locale: all'avvio, o senza Home Assistant, resta l'ultimo aspetto usato
def aspetto_iniziale():
    try:
        v = json.loads(FILE_ASP.read_text(encoding="utf-8")); return {"ora": {**aspetto.BASE, **v["ora"]}, "prima": v["prima"]}
    except Exception: return {"ora": aspetto.cambia({"ora": aspetto.BASE, "prima": []}, "tema", "terminator")[0]["ora"], "prima": []}
def ricorda_aspetto():
    try:
        t = json.dumps(ASP["d"], ensure_ascii=False)
        if FILE_ASP.exists() and FILE_ASP.read_text(encoding="utf-8") == t: return
        p = FILE_ASP.with_suffix(".tmp"); p.write_text(t, encoding="utf-8"); os.replace(p, FILE_ASP)
    except OSError as e: print("aspetto:", e, flush=True)
ASP = {"d": aspetto_iniziale()}; CHIAVE = "skynet_aspetto"      # l'aspetto è salvato in Home Assistant, uguale per PC e Raspberry
S = {"stati": {}, "esposti": set(), "prev": [], "promemoria": [], "notifiche": 0, "sat": "riposo", "acceso": None, "ultimo": time.monotonic(), "pc": False, "ha": False, "ptz": {}, "pagina": 0, "chiosco": time.monotonic()}
PAGINA_FERMA = 150                                      # secondi; a schermo spento Chromium può rallentare le richieste fino a una al minuto
CARTELLA_FOTO, SPAZIO = pathlib.Path(os.environ.get("SKYNET_CARTELLA_FOTO", "/home/pi/photoprism/originals")), "sensor.skynet_spazio_foto"   # misurato dal Raspberry, letto anche dal PC
ROUTER = os.environ.get("SKYNET_ROUTER", "@@IP_ROUTER@@")
RETE = {"nome": "PC" if LOCALE else "RASPBERRY", "giu": 0, "su": 0, "router": None, "internet": None, "n": 0, "prova": {"fase": "", "ora": 0, "giu": 0, "su": 0, "quando": 0, "errore": False}}
if (D / "misura.json").exists(): RETE["prova"].update(json.loads((D / "misura.json").read_text()))
# Telefono: stessa schermata sulla rete di casa, porta 8791, solo con la chiave (file "chiave-telefono"; senza file la porta resta chiusa)
PORTA_TEL, REMOTO = 8791, contextvars.ContextVar("remoto", default=False)
CHIAVE_TEL = (D / "chiave-telefono").read_text().strip() if not LOCALE and (D / "chiave-telefono").exists() else ""
DIREZIONI = {"ptz_up": "su", "ptz_down": "giu", "ptz_left": "sinistra", "ptz_right": "destra"}

def suona():
    """Vero se dalle casse esce qualcosa: l'audio passa dall'HDMI, quindi il segnale deve restare acceso."""
    for p in pathlib.Path("/proc/asound").glob("card*/pcm*p/sub*/status"):
        try:
            if "RUNNING" in p.read_text(): return True
        except OSError: pass
    return False
async def segnale(on):
    try:
        p = await asyncio.create_subprocess_exec("wlopm", "--on" if on else "--off", "*", stderr=asyncio.subprocess.PIPE)
        _, e = await asyncio.wait_for(p.communicate(), 5)
        if p.returncode: print("wlopm:", e.decode()[:200], flush=True)
        else:
            if S.get("segnale") is not on: S["segnale_da"] = time.monotonic()
            S["segnale"] = on
    except Exception as e: print("schermo:", type(e).__name__, e, flush=True)
def tieni_segnale():
    """Di giorno con qualcuno in casa il riposo è solo nero: il monitor resta pronto e immagine e voce partono subito. Di notte (23-7) o senza nessuno si spegne davvero."""
    persone = [v["state"] for k, v in S["stati"].items() if k.startswith("person.")]
    return 7 <= time.localtime().tm_hour < 23 and (not persone or "home" in persone)
async def schermo(on):
    """Riposo: la pagina sfuma in nero, poi si toglie il segnale HDMI e il monitor si spegne. Chi fa parlare Skynet senza che nessuno la chiami deve prima accendere lo schermo (POST /sveglia) e aspettare circa 3 secondi, altrimenti si perde l'inizio."""
    if LOCALE: return
    if S["acceso"] != on: S["acceso"], S["cambio"] = on, time.monotonic()
    if on:
        if S.get("segnale") is not True: await segnale(True)
    elif S.get("segnale") is not False and time.monotonic() - S["cambio"] > 4.5:
        if tieni_segnale():
            if S.get("segnale") is not True: await segnale(True)      # si torna a casa o arriva mattina: pronto, ma nero
        elif not suona(): await segnale(False)
async def cura_casse(app):
    """Solo sul Raspberry: se manca l'uscita audio la rimette, mai mentre Skynet ascolta o parla."""
    if LOCALE: return
    await casse.controlla(lambda: time.monotonic() - S["segnale_da"] if S.get("segnale") is True else None, lambda: S["sat"] == "riposo" and not S.get("dialogo") and not suona())
async def controlla_pagina():
    """Se la pagina del chiosco non chiede dati da troppo tempo è bloccata: chiude Chromium, che avvia.sh riapre."""
    if time.monotonic() - max(S["chiosco"], S.get("riaperto", 0)) < PAGINA_FERMA: return
    S["riaperto"] = time.monotonic(); print("pagina bloccata: riapro Chromium", flush=True)
    for segno in ("-TERM", "-KILL"):
        p = await asyncio.create_subprocess_exec("pkill", segno, "-f", "^/usr/lib/chromium/chromium .*--kiosk"); await p.wait(); await asyncio.sleep(4)
async def tocca():
    if REMOTO.get(): return                               # chi usa il telefono non accende lo schermo del Raspberry
    S["ultimo"] = time.monotonic(); await schermo(True)
def stato_sat():
    for k, v in S["stati"].items():
        if k.startswith("assist_satellite.") and any(x in k for x in ("scainet", "skynet", "chiosco")): return SAT.get(v["state"], "riposo")
    return "riposo"

async def ascolta(app):
    """Segue gli stati di Home Assistant: quando il satellite vocale si attiva, accende lo schermo."""
    while True:
        try:
            # Attese brevi: se il Raspberry si blocca durante il collegamento, senza limite si resta appesi 5 minuti
            w = await asyncio.wait_for(app["s"].ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30, max_msg_size=0), 10)
            async with w:
                await w.receive_json(timeout=10); await w.send_json({"type": "auth", "access_token": TOKEN})
                if (await w.receive_json(timeout=10))["type"] != "auth_ok": raise RuntimeError("token rifiutato")
                await w.send_json({"id": 1, "type": "subscribe_events", "event_type": "state_changed"})
                await w.send_json({"id": 2, "type": "get_states"}); await w.send_json({"id": 3, "type": "homeassistant/expose_entity/list"})
                await w.send_json({"id": 4, "type": "frontend/get_user_data", "key": CHIAVE}); await w.send_json({"id": 5, "type": "subscribe_events", "event_type": "skynet_interfaccia_cambiata"})
                if not LOCALE: await w.send_json({"id": 6, "type": "subscribe_events", "event_type": "skynet_interfaccia"})
                await w.send_json({"id": 7, "type": "config/entity_registry/list"}); await w.send_json({"id": 8, "type": "subscribe_events", "event_type": "entity_registry_updated"})
                await w.send_json({"id": 9, "type": "subscribe_events", "event_type": "skynet_foto_mostra"})
                if not LOCALE: await w.send_json({"id": 10, "type": "subscribe_events", "event_type": "skynet_strada"})
                if not LOCALE: await w.send_json({"id": 11, "type": "subscribe_events", "event_type": "skynet_umore"})
                n_id = 100
                async for m in w:
                    if m.type != WSMsgType.TEXT: break
                    j = json.loads(m.data)
                    if j["type"] == "event" and j["id"] == 5: n_id += 1; ASP["rid"] = n_id; await w.send_json({"id": n_id, "type": "frontend/get_user_data", "key": CHIAVE})
                    elif j["type"] == "event" and j["id"] == 6:
                        e = j["event"]["data"]; ok = True
                        try: ASP["d"], msg = aspetto.cambia(ASP["d"], str(e.get("elemento", "")), e.get("valore", ""))
                        except ValueError as x: ok, msg = False, str(x)
                        if ok: ricorda_aspetto(); n_id += 1; ASP["salva"] = n_id; await w.send_json({"id": n_id, "type": "frontend/set_user_data", "key": CHIAVE, "value": ASP["d"]})
                        async def rispondi(e=e, ok=ok, msg=msg):
                            await asyncio.sleep(.3)
                            for t, d in ([("skynet_interfaccia_cambiata", {})] if ok else []) + [("skynet_interfaccia_risposta", {"id": e.get("id"), "ok": ok, "testo": msg})]: await servizio(app, "/api/events/" + t, d)
                        asyncio.create_task(rispondi()); await tocca()
                    elif j["type"] == "result" and j.get("id") in (4, ASP.get("rid")):
                        v = (j.get("result") or {}).get("value")
                        if v: ASP["d"] = {"ora": {**aspetto.BASE, **v["ora"]}, "prima": v["prima"]}; ricorda_aspetto()
                    elif j["type"] == "event" and j["id"] == 8: n_id += 1; S["reg_id"] = n_id; await w.send_json({"id": n_id, "type": "config/entity_registry/list"})
                    elif j["type"] == "result" and j.get("id") in (7, S.get("reg_id")):
                        if j["success"]: S["ptz"] = movimenti(j["result"]); S["flussi"] = {x["entity_id"]: f'{x["platform"]}_{x["unique_id"]}' for x in j["result"] if x["entity_id"].startswith("camera.") and x.get("unique_id")}; S["ezviz"] = ezviz(j["result"])
                    elif j["type"] == "event" and j["id"] == 9:
                        e = j["event"]["data"]; S["mostra"] = {"n": time.time(), "azione": str(e.get("azione", "")), "id": str(e.get("id", "")), "nome": str(e.get("nome", ""))}; await tocca()
                    elif j["type"] == "event" and j["id"] == 11:      # dal PC: carezze, lodi, insulti
                        e = j["event"]["data"]
                        if S.get("umore"): segna_umore(str(e.get("evento", "")), str(e.get("tocco", "")))
                    elif j["type"] == "event" and j["id"] == 10: asyncio.create_task(rispondi_strada(app, j["event"]["data"]))
                    elif j["type"] == "event":
                        d = j["event"]["data"]
                        if d["entity_id"] == "device_tracker.@@TELEFONO@@" and (d.get("old_state") or {}).get("state") == "not_home" and (d["new_state"] or {}).get("state") == "home" and S.get("umore"): S["umore"].evento("rientro", time.time())
                        if d["new_state"]: S["stati"][d["entity_id"]] = d["new_state"]
                        else: S["stati"].pop(d["entity_id"], None)
                        n = stato_sat()
                        if n != S["sat"]:
                            S["sat"] = n; segui_dialogo(app, n); avvisa()
                            if n == "ascolto" and not LOCALE: asyncio.create_task(scalda_voce())
                            await tocca()
                    elif j.get("id") == 2: S["stati"] = {x["entity_id"]: x for x in j["result"]}; S["ha"] = True
                    elif j.get("id") == 3 and j["success"]: S["esposti"] = {k for k, v in j["result"]["exposed_entities"].items() if v.get("conversation")}
        except Exception as e: print("home assistant:", type(e).__name__, e, flush=True)
        S["ha"] = False; await asyncio.sleep(5)
async def servizio(app, percorso, dati, to=15):
    async with app["s"].post(HA + percorso, headers=H, json=dati, timeout=ClientTimeout(total=to)) as r:
        r.raise_for_status(); return await r.json()
async def porta(n, attesa=.6, dove="@@IP_PC@@"):
    """Dice se un servizio del PC (o di un altro indirizzo) risponde adesso."""
    try: _, w = await asyncio.wait_for(asyncio.open_connection(dove, n), attesa); w.close(); return True
    except Exception: return False
def riavvia_udito():
    """Sul PC: se Whisper è fermo lo riavvia, al massimo una volta ogni 3 minuti."""
    if S["udito"] or time.monotonic() - S.get("riavvio", -999) < 180: return
    S["riavvio"] = time.monotonic(); print("whisper fermo: lo riavvio", flush=True)
    import subprocess; subprocess.Popen(["wscript.exe", str(D.parent / "avvia-whisper.vbs")])
async def groq_pronto(app):
    """Dice se il ponte verso Groq (nuvola.py) ha la chiave e richieste gratuite rimaste."""
    try:
        async with app["s"].get("http://127.0.0.1:11435/salute", timeout=ClientTimeout(total=2)) as r: return (await r.json())["pronto"]
    except Exception: return False
async def scegli_assistente(app):
    """L'assistente predefinito di Home Assistant segue il PC: Skynet PC se è acceso e completo, altrimenti Skynet Groq, altrimenti Scainet (Gemini)."""
    voluto = "Skynet PC" if S["pc"] and S["udito"] else "Skynet Groq" if await groq_pronto(app) else "Scainet"
    uguale, S["voluto"] = S.get("voluto") == voluto, voluto
    if not uguale or S.get("assistente") == voluto: return            # aspetta due letture uguali
    try:
        async with app["s"].ws_connect(HA.replace("http", "ws") + "/api/websocket") as w:
            await w.receive_json(); await w.send_json({"type": "auth", "access_token": TOKEN})
            if (await w.receive_json())["type"] != "auth_ok": return
            await w.send_json({"id": 1, "type": "assist_pipeline/pipeline/list"}); r = (await w.receive_json())["result"]
            nomi = {x["name"]: x["id"] for x in r["pipelines"]}; p = nomi.get(voluto) or nomi["Scainet"]      # Skynet Groq esiste solo dopo installa-nuvola.js
            if r["preferred_pipeline"] != p:
                await w.send_json({"id": 2, "type": "assist_pipeline/pipeline/set_preferred", "pipeline_id": p})
                if not (await w.receive_json())["success"]: return
            S["assistente"] = voluto; print("assistente predefinito:", voluto, flush=True)
    except Exception as e: print("assistente:", type(e).__name__, flush=True)
async def aggiorna(app):
    n = 0
    while True:
        S["pc"], S["udito"] = await asyncio.gather(porta(11434, 2), porta(10300, 2))
        if LOCALE: riavvia_udito()
        else:
            await scegli_assistente(app)
            if not S["pc"]: S["caldo"] = -9999                                            # PC spento: alla riaccensione il modello va ricaricato
            elif time.monotonic() - S.get("caldo", -9999) > 1500: asyncio.create_task(scalda(app))      # resta pronto finché il PC è acceso
        try:
            r = (await servizio(app, "/api/services/todo/get_items?return_response", {"entity_id": [LN, LP], "status": ["needs_action"]}))["service_response"]
            S["notifiche"] = len(r[LN]["items"]); S["n_promemoria"] = len(r[LP]["items"]); S["promemoria"] = sorted(({"testo": i["summary"], "quando": str(i.get("due", ""))} for i in r[LP]["items"]), key=lambda x: x["quando"])[:4]
            if n % 30 == 0: S["prev"] = (await servizio(app, "/api/services/weather/get_forecasts?return_response", {"entity_id": METEO, "type": "daily"}))["service_response"][METEO]["forecast"][:4]
            n += 1
        except Exception as e: print("dati:", e, flush=True)
        await asyncio.sleep(20 if S.get("voluto") == S.get("assistente") else 4)      # PC appena spento o acceso: la seconda lettura arriva subito
def misura_spazio():
    """Disco su cui stanno le foto, in GB; segue da solo la cartella se cambia disco."""
    d = shutil.disk_usage(CARTELLA_FOTO); f = sum(x.stat().st_size for x in CARTELLA_FOTO.rglob("*") if x.is_file())
    return {"liberi": round(d.free / 1e9, 1), "totale": round((d.used + d.free) / 1e9, 1), "foto": round(f / 1e9, 1)}
async def spazio(app):
    while not LOCALE:
        try:
            m = await asyncio.to_thread(misura_spazio)
            await servizio(app, "/api/states/" + SPAZIO, {"state": m["liberi"], "attributes": {**m, "friendly_name": "Spazio libero per le foto", "unit_of_measurement": "GB", "icon": "mdi:harddisk"}})
        except Exception as e: print("spazio:", type(e).__name__, str(e)[:100], flush=True)
        await asyncio.sleep(60)
async def spegni(app):
    await asyncio.sleep(5)
    while True:
        if S["sat"] != "riposo": S["ultimo"] = time.monotonic()
        if not LOCALE: await controlla_pagina()
        await schermo(time.monotonic() - S["ultimo"] < ASP["d"]["ora"]["spegnimento"]); await asyncio.sleep(1)

# le prese non sono esposte all'assistente (installa-accendi.js), ma qui servono i loro pulsanti
PRESE = {"switch.camera", "switch.salottino_ufficio", "switch.sonoff_s60zbtpf", "switch.ciabatta_interruttore", "switch.ciabatta_interruttore_2", "switch.ciabatta_interruttore_3"}
def comandabili():
    return [v for k, v in S["stati"].items() if (k in S["esposti"] or k in PRESE) and not k.startswith("switch.scainet_chiosco_") and k.split(".")[0] in ("light", "switch") and v["state"] in ("on", "off")]
nome = lambda v: v["attributes"].get("friendly_name", v["entity_id"]).strip()
async def umori(app):
    """Tiene l'umore: legge che tono aveva l'ultima frase (orecchio/tono, mai le parole), lo scrive per la voce (voce/umore)."""
    if LOCALE: return
    f, tono, voce = D / "umore-ultima", D.parent / "orecchio/tono", D.parent / "voce/umore"
    try: ultima = float(f.read_text())
    except (OSError, ValueError): ultima = None
    u = S["umore"] = umore.Umore(time.time(), ultima); letto, detta, pulire = time.time(), None, False
    while True:
        try:
            ora, h = time.time(), time.localtime().tm_hour
            t = tono.stat().st_mtime if tono.exists() else 0
            if t > letto: letto = t; u.evento(tono.read_text().strip(), ora); f.write_text(str(ora))
            n = (S["stati"].get("sensor.skynet_iniziativa") or {}).get("attributes", {}).get("problemi", 0); u.guasti(n, ora)
            v = u.voce(ora, h)
            if v != detta: voce.write_text(v); pulire, detta = detta is not None or pulire, v
            g = u.globo(ora, h)
            if S["ha"] and (S["stati"].get("sensor.skynet_umore") or {}).get("state") != g and ora - S.get("umore_detto", 0) > 3:      # lo legge il pannello del PC
                S["umore_detto"] = ora; await servizio(app, "/api/states/sensor.skynet_umore", {"state": g, "attributes": {"friendly_name": "Umore di Skynet", "icon": "mdi:emoticon-outline"}})
            if pulire and S["sat"] == "riposo" and not suona() and S["ha"]: pulire = False; await servizio(app, "/api/services/tts/clear_cache", {})      # le frasi già pronte avevano il tono di prima
        except Exception as e: print("umore:", type(e).__name__, str(e)[:100], flush=True); await asyncio.sleep(20)
        await asyncio.sleep(.4)
def segna_umore(evento="", tocco=""):
    if evento in ("parla", "lode", "insulto"): S["umore"].evento(evento, time.time()); (D / "umore-ultima").write_text(str(time.time()))
    if tocco: S["umore"].tocca(tocco, time.time())
async def racconta_umore(app, **d):
    """L'umore è uno solo e sta sul Raspberry: il PC gli manda solo la categoria, mai la frase."""
    try:
        if LOCALE: await servizio(app, "/api/events/skynet_umore", d)
        elif S.get("umore"): segna_umore(**d)
    except Exception as e: print("umore:", type(e).__name__, flush=True)
def umore_ora():
    if LOCALE: u = (S["stati"].get("sensor.skynet_umore") or {}).get("state"); return u if u in umore.UMORI else "serena"
    return S["umore"].globo(time.time(), time.localtime().tm_hour) if S.get("umore") and not REMOTO.get() else None
async def dimmi_umore(q): return web.json_response({"umore": umore_ora()})      # per il globo sul desktop
async def tocco_globo(q):
    u = str((await q.json()).get("umore", ""))
    if not REMOTO.get() and u in umore.TOCCHI: await racconta_umore(q.app, tocco=u)
    return web.json_response({"ok": True})
def avvisa():
    """Sveglia le pagine in attesa: lo stato cambia sullo schermo subito, senza aspettare il prossimo giro di /dati."""
    S["giro"] = S.get("giro", 0) + 1; e = S.get("campana"); S["campana"] = asyncio.Event()
    if e: e.set()
async def attendi(q):
    """Risponde appena cambia lo stato di Skynet, o dopo 20 secondi."""
    if q.query.get("da", "") == str(S.get("giro", 0)):
        e = S.setdefault("campana", asyncio.Event())
        try: await asyncio.wait_for(e.wait(), 20)
        except asyncio.TimeoutError: pass
    return web.json_response({"giro": S.get("giro", 0)})
async def scalda_voce():
    """Mentre l'utente parla fa generare a Piper una parola che nessuno sente: dopo una pausa lunga la prima frase era lenta."""
    if time.monotonic() - S.get("voce_calda", -999) < 120: return
    S["voce_calda"] = time.monotonic()
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", 10201), 2)
        d = json.dumps({"text": "Sì."}).encode(); w.write(json.dumps({"type": "synthesize", "version": "1.5.0", "data_length": len(d)}).encode() + b"\n" + d); await w.drain()
        await asyncio.wait_for(_.read(200), 8); w.close()
    except Exception as e: print("scalda voce:", type(e).__name__, flush=True)
async def dati(q):
    m, sp = S["stati"].get(METEO), S["stati"].get(SPAZIO); S["pagina"] = time.monotonic()
    if not REMOTO.get(): S["chiosco"] = S["pagina"]
    return web.json_response({"umore": umore_ora(), "mostra": S.get("mostra"), "locale": LOCALE, "rete": RETE, "spazio": {k: sp["attributes"].get(k) for k in ("liberi", "totale", "foto")} if sp else None, "aspetto": ASP["d"]["ora"], "stato": S["sat"], "segnale": S.get("segnale"), "acceso": True if REMOTO.get() else S["acceso"], "ha": S["ha"], "cervello": "SKYNET PC" if S["pc"] else "SCAINET",
        "meteo": {"cielo": m["state"], "gradi": m["attributes"].get("temperature"), "prev": S["prev"]} if m else None,
        "telecamere": [{"id": v["entity_id"], "nome": nome(v), "ok": v["state"] not in ("unavailable", "unknown"), "parla": v["entity_id"] in S.get("ezviz", {}), "muove": sorted(S["ptz"].get(v["entity_id"], {}))} for v in telecamere()], "promemoria": S["promemoria"], "n_promemoria": S.get("n_promemoria", 0), "notifiche": intero(LN), "casa": casa(), "tv": (S["stati"].get("media_player.tv_del_soggiorno") or {}).get("state") in ("on", "playing", "paused", "idle")})
def regolabile(v): return v["entity_id"].startswith("light.") and any(m not in ("onoff", "unknown") for m in v["attributes"].get("supported_color_modes") or [])
def casa():
    """Pulsanti della casa: prima le luci regolabili (i gruppi in cima); i nomi doppi sono numerati."""
    tutti = comandabili(); dentro = {m for v in tutti if regolabile(v) for m in v["attributes"].get("entity_id") or []}      # le lampadine di un gruppo si comandano solo dal gruppo
    l = sorted((v for v in tutti if v["entity_id"] not in dentro), key=lambda v: (not regolabile(v), "entity_id" not in v["attributes"], nome(v), v["entity_id"])); nomi = [nome(v) for v in l]; r = []
    for i, v in enumerate(l):
        x = {"id": v["entity_id"], "nome": nomi[i] + (f" {nomi[:i + 1].count(nomi[i])}" if nomi.count(nomi[i]) > 1 else ""), "on": v["state"] == "on"}
        if regolabile(v): x.update(luce=max(1, round((v["attributes"].get("brightness") or 0) / 2.55)) if x["on"] else 0, membri=v["attributes"].get("entity_id") or [])
        r.append(x)
    return r
async def luce(q):
    """Luminosità da 0 a 100 di una luce regolabile."""
    j = await q.json(); e, p = j.get("id"), j.get("perc")
    if e not in {v["entity_id"] for v in comandabili() if regolabile(v)}: raise web.HTTPForbidden()
    if type(p) is not int or not 0 <= p <= 100: raise web.HTTPBadRequest()
    await tocca(); await servizio(q.app, "/api/services/light/turn_" + ("on" if p else "off"), {"entity_id": e, **({"brightness_pct": p, "transition": .3} if p else {})}); return web.json_response({"ok": True})
def telecamere(): return sorted((v for k, v in S["stati"].items() if k.startswith("camera.")), key=nome)[:4]
FOTO_CAM, FILA_CAM = {}, {}
async def telecamera(q):
    """Immagine (o video con ?dal_vivo=1) di una telecamera di Home Assistant."""
    e = q.match_info["id"]; vivo = "dal_vivo" in q.query
    if e not in {v["entity_id"] for v in telecamere()}: raise web.HTTPNotFound()
    if not vivo:                                          # una foto sola per tutte le pagine aperte; col video acceso basta l'ultima, per non affollare la telecamera
        async with FILA_CAM.setdefault(e, asyncio.Lock()):
            f, v = FOTO_CAM.get(e), S.get("conv_video"); acceso = v and v.returncode is None
            if not f or time.monotonic() - f[0] > (120 if acceso else 4):
                async with q.app["s"].get(f"{HA}/api/camera_proxy/{e}", headers=H, timeout=ClientTimeout(total=12)) as r:
                    if r.status != 200: raise web.HTTPBadGateway()
                    f = FOTO_CAM[e] = (time.monotonic(), await r.read(), r.content_type)
        return web.Response(body=f[1], content_type=f[2], headers={"Cache-Control": "no-store"})
    async with q.app["s"].get(f"{HA}/api/camera_proxy{'_stream' if vivo else ''}/{e}", headers=H, timeout=ClientTimeout(total=None if vivo else 12, sock_connect=5, sock_read=30)) as r:
        if r.status != 200: raise web.HTTPBadGateway()
        o = web.StreamResponse(headers={"Content-Type": r.headers["Content-Type"], "Cache-Control": "no-store"}); await o.prepare(q)
        try:
            async for b in r.content.iter_any(): await o.write(b)
        except (ConnectionError, asyncio.TimeoutError): pass
        return o
def movimenti(registro):
    """Per ogni telecamera, i pulsanti di movimento che Home Assistant ha creato sullo stesso dispositivo."""
    r = {}
    for c in registro:
        if not c["entity_id"].startswith("camera.") or not c.get("device_id"): continue
        for b in registro:
            if b["entity_id"].startswith("button.") and b.get("device_id") == c["device_id"] and not b.get("disabled_by") and b.get("translation_key") in DIREZIONI:
                r.setdefault(c["entity_id"], {})[DIREZIONI[b["translation_key"]]] = b["entity_id"]
    return r
def ezviz(registro):
    """Telecamere EZVIZ: numero di serie e sensore con l'indirizzo in casa."""
    ip = {x["device_id"]: x["entity_id"] for x in registro if x["platform"] == "ezviz" and str(x.get("unique_id")).endswith(".local_ip")}
    return {x["entity_id"]: (x["unique_id"], ip[x["device_id"]]) for x in registro if x["platform"] == "ezviz" and x["entity_id"].startswith("camera.") and x.get("device_id") in ip}
PORTA_CAM, FILA_SSH = 8797, asyncio.Lock()
async def canale_cam():
    """Servizio telecamera del Raspberry. Dal PC ci si arriva con un tunnel ssh, aperto al primo uso e tenuto per i successivi."""
    if not LOCALE: return await asyncio.open_unix_connection("/run/skynet-telecamera/s")
    async with FILA_SSH:
        try: return await asyncio.open_connection("127.0.0.1", PORTA_CAM)
        except OSError: pass
        await asyncio.create_subprocess_exec("ssh", "-N", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=20", "-o", "StrictHostKeyChecking=yes",
            "-i", str(pathlib.Path.home() / ".ssh/@@CHIAVE_SSH@@"), "-L", f"127.0.0.1:{PORTA_CAM}:/run/skynet-telecamera/s", "@@UTENTE_PI@@@" + HA.split("://")[1].split(":")[0],
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL, creationflags=0x08000000)      # senza finestra
        for _ in range(30):
            await asyncio.sleep(.2)
            try: return await asyncio.open_connection("127.0.0.1", PORTA_CAM)
            except OSError: pass
        raise ConnectionError("telecamera: Raspberry non raggiungibile")
async def in_casa(e, dove, fase):
    """Movimento diretto: parte finché si tiene premuto. Falso se non riesce."""
    if e not in S.get("ezviz", {}): return False
    s, sens = S["ezviz"][e]
    try:
        r, w = await asyncio.wait_for(canale_cam(), 9 if LOCALE else 1)
        w.write(json.dumps({"seriale": s, "ip": S["stati"][sens]["state"], "verso": dove, "fase": fase}).encode() + b"\n"); a = await asyncio.wait_for(r.readline(), 8); w.close(); return a == b"1\n"
    except (OSError, KeyError, asyncio.TimeoutError): return False
async def parla_cam(q):
    """Voce dalla pagina alla telecamera: la pagina manda audio PCMU 8 kHz, il servizio locale lo consegna."""
    e = q.match_info["id"]
    if e not in S.get("ezviz", {}): raise web.HTTPNotFound()
    s, sens = S["ezviz"][e]; p = web.WebSocketResponse(heartbeat=20, max_msg_size=65536); await p.prepare(q); w = None
    try:
        r, w = await asyncio.wait_for(canale_cam(), 9 if LOCALE else 1); w.write(json.dumps({"seriale": s, "ip": S["stati"][sens]["state"], "fase": "parla"}).encode() + b"\n")
        if await asyncio.wait_for(r.readline(), 30) == b"1\n":
            await p.send_str("pronto")
            async for m in p:
                if m.type != WSMsgType.BINARY: break
                w.write(m.data); await w.drain()
    except (OSError, KeyError, asyncio.TimeoutError): pass
    finally:
        if w: w.close()
    await p.close(); return p
async def muovi(q):
    j = await q.json(); e, dove, fase = str(j.get("id")), str(j.get("dove")), j.get("fase"); b = S["ptz"].get(e, {}).get(dove)
    if not b: raise web.HTTPForbidden()
    if fase == "ferma": return web.json_response({"ok": await in_casa(e, dove, "ferma")})
    await tocca()
    if fase == "via" and await in_casa(e, dove, "via"): return web.json_response({"ok": True, "diretto": True})
    try: await servizio(q.app, "/api/services/button/press", {"entity_id": b})
    except Exception as e: print("movimento:", e, flush=True); raise web.HTTPBadGateway()
    return web.json_response({"ok": True})
class Casa:
    """Video di una telecamera EZVIZ dal servizio locale, con gli stessi comandi di un processo."""
    returncode = None
    def kill(self): self.returncode = 0; self.w.close()
    async def wait(self): self.kill()
async def flusso(e, comando):
    if e not in S.get("ezviz", {}): return await asyncio.create_subprocess_exec(*comando, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    s, sens = S["ezviz"][e]; c = Casa(); c.stdout, c.w = await asyncio.wait_for(canale_cam(), 9 if LOCALE else 1)
    c.w.write(json.dumps({"seriale": s, "ip": S["stati"][sens]["state"], "fase": "video"}).encode() + b"\n"); return c
async def app_foto(q):
    """App per caricare le foto su PhotoPrism: si scarica dal telefono con il browser. Non contiene chiavi."""
    f = D / "web/foto.apk"
    if not f.exists(): raise web.HTTPNotFound()
    return web.FileResponse(f, headers={"Content-Type": "application/vnd.android.package-archive", "Content-Disposition": 'attachment; filename="skynet-foto.apk"', "Cache-Control": "no-store"})
async def convertito(q):
    """Video H265 convertito in H264 solo mentre qualcuno guarda: il browser del Raspberry non apre H265 dal vivo. Uno alla volta.
    Il flusso lo tiene go2rtc di Home Assistant (solo locale), che lo registra quando la pagina chiede il video dal vivo."""
    e = q.match_info["id"]; nome_f = S.get("flussi", {}).get(e, "")
    if e not in {v["entity_id"] for v in telecamere()} or not re.fullmatch(r"[A-Za-z0-9_.-]+", nome_f): raise web.HTTPNotFound()
    comando = ["ffmpeg", "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay", "-analyzeduration", "1000000", "-probesize", "500000", "-rtsp_transport", "tcp", "-i", "rtsp://127.0.0.1:18554/" + nome_f,
        "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-profile:v", "baseline", "-level", "3.1", "-pix_fmt", "yuv420p", "-g", "20", "-threads", "2", "-c:a", "aac", "-b:a", "48k",
        "-movflags", "frag_keyframe+empty_moov+default_base_moof", "-frag_duration", "200000", "-f", "mp4", "pipe:1"]
    io = S["conv_giro"] = S.get("conv_giro", 0) + 1; o = p = None
    try:
        for _ in range(4):                                # la telecamera a volte rifiuta l'apertura: si riprova finché nessun altro ha chiesto il video
            vecchio = S.get("conv_video")
            if vecchio and vecchio.returncode is None: vecchio.kill()
            p = S["conv_video"] = await flusso(e, comando)
            b = await asyncio.wait_for(p.stdout.read(32768), 12)
            if b or io != S["conv_giro"]: break
            await p.wait(); await asyncio.sleep(.6)
        if not b or io != S["conv_giro"]: raise web.HTTPBadGateway()
        o = web.StreamResponse(headers={"Content-Type": "video/mp4", "Cache-Control": "no-store"}); await o.prepare(q)
        while b: await o.write(b); b = await asyncio.wait_for(p.stdout.read(32768), 12)
        return o
    except (asyncio.TimeoutError, FileNotFoundError, KeyError):
        if o: return o
        raise web.HTTPBadGateway()
    except ConnectionError: return o or web.Response(status=502)
    finally:
        if p and p.returncode is None: p.kill()
        if p: await p.wait()
async def dal_vivo(q):
    """Video con audio (WebRTC): passa i messaggi di collegamento tra la pagina e Home Assistant. Chiusa la pagina, si chiude il video."""
    e = q.match_info["id"]
    if e not in {v["entity_id"] for v in telecamere()}: raise web.HTTPNotFound()
    p = web.WebSocketResponse(heartbeat=20); await p.prepare(q); sessione, attesa, n = None, [], 10
    async with q.app["s"].ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30, max_msg_size=0) as w:
        await w.receive_json(); await w.send_json({"type": "auth", "access_token": TOKEN})
        if (await w.receive_json())["type"] != "auth_ok": await p.close(); return p
        async def candidato(c):
            nonlocal n
            n += 1; await w.send_json({"id": n, "type": "camera/webrtc/candidate", "entity_id": e, "session_id": sessione, "candidate": c})
        async def da_casa():
            nonlocal sessione
            async for m in w:
                if m.type != WSMsgType.TEXT: break
                j = json.loads(m.data)
                if j.get("id") != 1: continue
                if j["type"] == "result" and not j["success"]: await p.send_json({"type": "error", "message": j["error"]["message"]})
                elif j["type"] == "event":
                    if j["event"]["type"] == "session":
                        sessione = j["event"]["session_id"]
                        while attesa: await candidato(attesa.pop(0))
                    else: await p.send_json(j["event"])
            await p.close()
        t = asyncio.create_task(da_casa())
        try:
            async for m in p:
                if m.type != WSMsgType.TEXT: break
                j = json.loads(m.data)
                if "offerta" in j: await w.send_json({"id": 1, "type": "camera/webrtc/offer", "entity_id": e, "offer": j["offerta"]})
                elif j.get("candidato") and sessione: await candidato(j["candidato"])
                elif j.get("candidato"): attesa.append(j["candidato"])
        finally: t.cancel()
    return p
async def leggi_foto(q, percorso):
    if not CHIAVE_FOTO: raise web.HTTPServiceUnavailable()
    try:
        async with q.app["s"].get(PP + percorso, headers={"Authorization": "Bearer " + CHIAVE_FOTO}, timeout=ClientTimeout(total=20)) as r:
            r.raise_for_status(); FOTO["tok"] = r.headers.get("X-Preview-Token") or FOTO["tok"]; return await r.json()
    except Exception as e: print("foto:", type(e).__name__, flush=True); raise web.HTTPBadGateway()
async def foto_album(q):
    l = await leggi_foto(q, "/albums?count=200&type=album&order=name"); v = S["stati"].get("sensor.skynet_foto")
    async def uno(a):
        f = [x for x in await leggi_foto(q, f"/photos?count=1000&merged=true&order=newest&s={a['UID']}") if not x.get("Private")]
        return {"id": a["UID"], "nome": a["Title"], "quante": len(f), "copertina": f[0]["Hash"] if f else ""}
    return web.json_response({"album": [a for a in await asyncio.gather(*(uno(a) for a in l)) if a["quante"]], "stato": v["state"] if v else "", "in_corso": bool(v and v["attributes"].get("in_corso")), "doppioni": {k: v["attributes"].get("doppioni" + k, 0) for k in ("", "_mb", "_lista")} if v and v["attributes"].get("doppioni") else None})
async def foto_dentro(q):
    if not q.match_info["id"].isalnum(): raise web.HTTPNotFound()
    l = await leggi_foto(q, f"/photos?count=1000&merged=true&order=newest&s={q.match_info['id']}")
    return web.json_response([{"id": x["UID"], "h": x["Hash"], "data": x.get("TakenAtLocal", ""), "luogo": x.get("PlaceLabel", "") if x.get("PlaceSrc") else "", "video": x["Type"] == "video"} for x in l if not x.get("Private")])
async def foto_immagine(q):
    h, m = q.match_info["h"], {"piccola": "tile_224", "grande": "fit_1280"}.get(q.match_info["misura"])
    if not h.isalnum() or not m: raise web.HTTPNotFound()
    if not FOTO["tok"]: await leggi_foto(q, "/photos?count=1&merged=true")
    async with q.app["s"].get(f"{PP}/t/{h}/{FOTO['tok']}/{m}", timeout=ClientTimeout(total=30)) as r:
        if r.status != 200 or not r.content_type.startswith("image/"): raise web.HTTPNotFound()
        return web.Response(body=await r.read(), content_type=r.content_type, headers={"Cache-Control": "private, max-age=3600"})
async def foto_ordina(q):
    await tocca(); await servizio(q.app, "/api/events/skynet_foto", {"id": "schermo", "azione": "ordina"}); return web.json_response({"ok": True})
async def foto_cambia(q):
    """Elimina o ripristina una foto, toglie o tiene i doppioni. Lo fa il servizio delle foto; qui si aspetta solo l'esito."""
    d = await q.json(); az = d.get("azione")
    if az not in ("elimina", "ripristina", "togli_doppioni", "tieni_doppioni"): raise web.HTTPBadRequest()
    await tocca()
    try: r = await servizio(q.app, "/api/services/script/skynet_foto_schermo?return_response", {"azione": az, "foto": str(d.get("id") or "")}, 130)
    except Exception as e: print("foto:", type(e).__name__, flush=True); raise web.HTTPBadGateway()
    return web.json_response({"testo": r["service_response"]["risultato"]})
def scheda():
    """Nome della scheda di rete usata per uscire su internet."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect(("1.1.1.1", 53)); ip = s.getsockname()[0]
    return next(n for n, l in psutil.net_if_addrs().items() if any(a.address == ip for a in l))
async def tempo(ip, porta):
    """Millisecondi per una risposta; None se non risponde."""
    t = time.perf_counter()
    try: _, w = await asyncio.wait_for(asyncio.open_connection(ip, porta), 2); w.close()
    except ConnectionRefusedError: pass
    except Exception: return None
    return round((time.perf_counter() - t) * 1000, 1)
async def rete(app):
    """Traffico vero di questo apparecchio, una lettura al secondo."""
    prima = None; n = 0; k = None
    while True:
        try:
            if n % 30 == 0 or k is None: k = scheda()
            x = psutil.net_io_counters(pernic=True)[k]; o = time.monotonic()
            if prima and prima[0] == k: dt = o - prima[3]; RETE.update(giu=round(max(0, x.bytes_recv - prima[1]) * 8e-6 / dt, 3), su=round(max(0, x.bytes_sent - prima[2]) * 8e-6 / dt, 3), n=n)
            prima = (k, x.bytes_recv, x.bytes_sent, o)
            if n % 5 == 0: RETE["router"], RETE["internet"] = await asyncio.gather(tempo(ROUTER, 80), tempo("1.1.1.1", 443))
            p = RETE["prova"]; vista = S["acceso"] or (LOCALE and time.monotonic() - S["pagina"] < 5)
            if vista and RETE["internet"] is not None and S["sat"] == "riposo" and not p["fase"] and time.time() - max(p["quando"], p.get("tentata", 0)) > 21600: asyncio.create_task(misura(app))
        except Exception as e: print("rete:", type(e).__name__, str(e)[:100], flush=True); RETE.update(giu=0, su=0, router=None, internet=None, n=n); prima = k = None
        n += 1; await asyncio.sleep(1)
async def misura(app):
    """Misura vera della linea con il servizio pubblico di Cloudflare: circa 12 secondi. Non invia dati della casa."""
    p = RETE["prova"]
    if p["fase"]: return
    p.update(fase="giu", ora=0, errore=False, tentata=time.time()); U = "https://speed.cloudflare.com/"; TO = ClientTimeout(total=20, sock_connect=5)
    async def fase(nome, durata, flusso):
        c = {"b": 0}; t = [asyncio.create_task(flusso(c)) for _ in range(4)]; p.update(fase=nome, ora=0)
        try:
            await asyncio.sleep(1.2); b0, t0 = c["b"], time.monotonic(); segni = [(t0, b0)]      # il primo secondo non conta: la linea sta salendo
            while time.monotonic() - t0 < durata:
                await asyncio.sleep(.25); segni = (segni + [(time.monotonic(), c["b"])])[-5:]; p["ora"] = round((segni[-1][1] - segni[0][1]) * 8e-6 / (segni[-1][0] - segni[0][0]), 1)
            v = (c["b"] - b0) * 8e-6 / (time.monotonic() - t0)
        finally:
            for x in t: x.cancel()
            await asyncio.gather(*t, return_exceptions=True)
        if v <= 0: raise RuntimeError("nessun dato in " + nome)
        return round(v, 1)
    async def giu(c):
        while True:
            async with app["s"].get(U + "__down?bytes=25000000", timeout=TO) as r:
                r.raise_for_status()
                async for b in r.content.iter_chunked(65536): c["b"] += len(b)
    async def su(c):
        async def pezzi():
            for _ in range(128): yield bytes(65536); c["b"] += 65536
        while True:
            async with app["s"].post(U + "__up", data=pezzi(), timeout=TO) as r: r.raise_for_status()
    try:
        g = await fase("giu", 5, giu); s = await fase("su", 5, su); p.update(giu=g, su=s, quando=time.time())
        (D / "misura.json").write_text(json.dumps({k: p[k] for k in ("giu", "su", "quando")}))
    except Exception as e: p["errore"] = True; print("misura:", type(e).__name__, str(e)[:100], flush=True)
    finally: p.update(fase="", ora=0)
async def avvia_misura(q): await tocca(); asyncio.create_task(misura(q.app)); return web.json_response({"ok": True})
def intero(e):
    try: return int(float(S["stati"][e]["state"]))
    except (KeyError, ValueError): return 0
async def rispondi_strada(app, e):
    """Richiesta di script.skynet_strada: il risultato torna a Home Assistant come evento."""
    try:
        async with app["s"].get(HA + "/api/config", headers=H, timeout=ClientTimeout(total=5)) as r: r.raise_for_status(); c = await r.json()
        ok, t = True, await strada.consiglia(app["s"], (c["latitude"], c["longitude"]), str(e.get("destinazione", ""))[:150], str(e.get("partenza") or "")[:100], str(e.get("tempo")).lower() == "true")
    except strada.Guaio as x: ok, t = False, str(x)
    except Exception as x: print("strada:", type(x).__name__, flush=True); ok, t = False, "Non riesco a controllare la strada adesso."
    try: await servizio(app, "/api/events/skynet_strada_risposta", {"id": e.get("id"), "ok": ok, "testo": t})
    except Exception as x: print("strada:", type(x).__name__, flush=True)
# ---- dopo una risposta il microfono resta aperto senza parola di attivazione; se ci sono notifiche nuove prima le propone, una volta sola ----
SUONO = "http://127.0.0.1:8790/bip.wav"      # avvisa che il microfono si apre; quello di Home Assistant dura 2 secondi e chi risponde subito non veniva sentito
E_SAT, ATTESA_RISPOSTA = "assist_satellite.scainet_chiosco_assist_satellite", 90
def segui_dialogo(app, n):
    """Solo quando l'utente ha parlato con il satellite: gli annunci (promemoria, sveglie) non passano da "elabora"."""
    if LOCALE or S.get("dialogo"): return
    if n == "elabora" and S.get("chiamata") is None: S["chiamata"] = intero(LN)
    elif n == "riposo" and S.get("chiamata") is not None: asyncio.create_task(dopo_risposta(app))
async def dopo_risposta(app):
    await asyncio.sleep(.8)                               # se Skynet ha fatto una domanda il satellite torna subito in ascolto: non si interrompe
    if (S["stati"].get(E_SAT) or {}).get("state") != "idle" or S.get("chiamata") is None or S.get("dialogo"): return
    prima, S["chiamata"] = S["chiamata"], None; n = intero(LN)
    if DA_SALUTARE.exists() and time.time() - DA_SALUTARE.stat().st_mtime > 60:      # è rientrato ma il Bluetooth non l'ha sentito: il resoconto parte dopo il primo comando
        (DA_SALUTARE.parent / "adesso").touch(); return
    S["dialogo"] = True
    try:
        if n < prima: await segna_dette(app); n = 0       # le ha appena lette o cancellate
        if n > intero(DETTE) and not proposte_oggi(): await dialoga(app, await proponi(app))
        elif await verificato(): await dialoga(app, None)
        else: print("dialogo: microfono chiuso, Whisper non risponde", flush=True)
    except Exception as e: print("dialogo: finito,", type(e).__name__, getattr(e, "status", ""), flush=True)      # anche quando nessuno risponde
    finally: S["dialogo"], S["chiamata"], app["offerta"] = False, None, 0
async def verificato():
    """Microfono aperto senza domanda solo se la frase la controlla anche Whisper (PC o Groq): da solo il Raspberry scambia i rumori per comandi."""
    return await porta(10300) or await porta(11435, dove="127.0.0.1")
async def comando(app, testo):
    """Vero se Home Assistant riconosce la frase come comando. Chiede soltanto: non esegue niente."""
    try:
        async with asyncio.timeout(3), app["s"].ws_connect(HA.replace("http", "ws") + "/api/websocket") as w:
            await w.receive_json(); await w.send_json({"type": "auth", "access_token": TOKEN})
            if (await w.receive_json())["type"] != "auth_ok": return False
            await w.send_json({"id": 1, "type": "conversation/agent/homeassistant/debug", "sentences": [testo], "language": "it"}); r = await w.receive_json()
            return bool(r.get("success") and (r["result"]["results"][0] or {}).get("match"))
    except Exception as e: print("dialogo: controllo comando,", type(e).__name__, flush=True); return False
def chiamata_per_nome():
    """L'orecchio toglie "Skynet" davanti alla frase e lo segna qui: solo l'ora, mai le parole."""
    try: return time.time() - (D.parent / "orecchio/nome").stat().st_mtime < 5
    except OSError: return False
async def per_lei(app, testo): return chiamata_per_nome() or dialogo.di_casa(testo) or await comando(app, testo)
async def dialoga(app, frase):
    """Chiede (o suona soltanto, se frase è None), ascolta e risponde finché l'utente parla; se nessuno risponde smette in silenzio."""
    libera, scartate = False, 0                            # libera: ha fatto lei una domanda, vale qualsiasi risposta
    for _ in range(8):
        print("dialogo: riapro il microfono", flush=True)
        r = await servizio(app, "/api/services/assist_satellite/ask_question?return_response", {"entity_id": E_SAT, "preannounce": False, **({"question": frase} if frase else {"question_media_id": SUONO})}, 90)
        detto = str((r.get("service_response") or {}).get("sentence") or "").strip(); c = dialogo.capisci(detto)
        if c == "niente" or (c == "no" and not frase): return                            # silenzio, "grazie", "basta"
        if detto.lower().strip(" .!?") == "hey skynet": frase, libera = "Dimmi.", True; continue        # l'ha chiamata lo stesso
        if not libera and not (frase and c) and not await per_lei(app, detto):      # TV o altre voci: riprova una volta, poi chiude
            scartate += 1; print("dialogo: frase non per me", flush=True); frase = None
            if scartate > 1 or not await verificato(): return
            continue
        await tocca(); frase, libera = await rispondi(app, detto); scartate = 0
        if not frase: return
        if libera: continue
        await servizio(app, "/api/services/assist_satellite/announce", {"entity_id": E_SAT, "message": frase, "preannounce": False}, 90); frase = None
        if c == "no" or not await verificato(): return
async def segna_dette(app):
    try: await servizio(app, "/api/services/input_number/set_value", {"entity_id": DETTE, "value": intero(LN)})
    except Exception as e: print("accenno:", type(e).__name__, flush=True)
PROPOSTE, DA_SALUTARE = D / "notifiche-proposte", D.parent / "bentornato/da-salutare"      # il giorno dell'ultima proposta (la scrive anche bentornato.py); un rientro non ancora salutato
def proposte_oggi():
    """Le notifiche si propongono una volta al giorno in tutto. La finestra sul PC non le propone mai."""
    try: return LOCALE or PROPOSTE.read_text().strip() == time.strftime("%Y-%m-%d")
    except OSError: return False
async def proponi(app): PROPOSTE.write_text(time.strftime("%Y-%m-%d")); await segna_dette(app); app["offerta"] = time.monotonic() + ATTESA_RISPOSTA; return dialogo.invito(intero(LN))
async def risposta_notifiche(app, testo):
    """Risposta a "le leggo o le cancello?": (frase, resta in ascolto), oppure None se la frase parla d'altro."""
    c = dialogo.capisci(testo)
    if c is None: return None
    if c == "niente": return "", False
    if c == "no": return "Va bene, le tengo da parte.", False
    async def script(n): return (await servizio(app, f"/api/services/script/{n}?return_response", {}, 60)).get("service_response") or {}
    try:
        if c == "cancella": return (await script("skynet_cancella_notifiche"))["frase"], False
        frase, altre = dialogo.lettura(await script("skynet_leggi_notifiche"))
        if altre: app["offerta"] = time.monotonic() + ATTESA_RISPOSTA + 60; return frase, True
        return frase + (" " + (await script("skynet_cancella_notifiche"))["frase"] if c == "entrambe" else ""), False
    except Exception as e: print("notifiche:", type(e).__name__, flush=True); return "Non riesco a raggiungere le notifiche adesso.", False
async def accenna(app, risposta, nuove):
    """Notifiche nuove: le propone una volta sola, in fondo alla risposta, se la risposta non ne parla già."""
    if not nuove or not risposta or intero(LN) == 0: return risposta
    if proposte_oggi() and "notific" not in risposta.lower(): return risposta
    if risposta.rstrip().endswith("?"): return risposta      # una domanda per volta: le notifiche aspettano la prossima risposta
    if "notific" in risposta.lower(): await segna_dette(app); return risposta
    return risposta.rstrip() + " " + await proponi(app)
async def pc_vivo():
    """Controlla adesso se il cervello sul PC risponde, senza aspettare il giro da 20 secondi."""
    S["pc"] = await porta(11434); return S["pc"]
async def scalda(app):
    """Carica il modello in anticipo, così la prima domanda non aspetta 20 secondi. Stesso num_ctx di Home Assistant."""
    if time.monotonic() - S.get("caldo", -9999) < 300 or not await pc_vivo(): return
    S["caldo"] = t0 = time.monotonic()
    try:
        async with app["s"].post("http://@@IP_PC@@:11434/api/generate", json={"model": "skynet", "keep_alive": 3600, "options": {"num_ctx": 16384}}, timeout=ClientTimeout(total=120)) as r: r.raise_for_status()
        if time.monotonic() - t0 > 2: print("modello caricato in", round(time.monotonic() - t0), "s", flush=True)
    except Exception as e: S["caldo"] = -9999; print("scalda:", type(e).__name__, flush=True)
async def chat(q):
    await tocca(); detto = str((await q.json()).get("message", ""))[:500]
    if c := umore.tono(detto): await racconta_umore(q.app, evento=c)
    t, ancora = await rispondi(q.app, detto); return web.json_response({"reply": t, "ascolta": ancora})
async def rispondi(app, testo):
    """Risposta a una frase dell'utente, e vero se Skynet ha chiesto qualcosa e deve restare in ascolto."""
    if time.monotonic() < app["offerta"]:
        app["offerta"] = 0
        if r := await risposta_notifiche(app, testo): return r
    nuove, vivo = intero(LN) > intero(DETTE), asyncio.create_task(pc_vivo())
    # prima i comandi semplici gestiti da Home Assistant, poi il cervello
    for a, attesa in (("conversation.home_assistant", 25), ("conversation.skynet_pc", 60), ("conversation.google_ai_conversation", 25)):
        if a == "conversation.skynet_pc" and not await vivo: continue
        try:
            r = (await servizio(app, "/api/conversation/process", {"text": testo, "language": "it", "agent_id": a, **({"conversation_id": app["conv"].get(a)} if app["conv"].get(a) else {})}, attesa))
        except asyncio.TimeoutError:                       # potrebbe aver già agito: non ripete la richiesta con un altro cervello
            print("chat: tempo scaduto", a, flush=True); return ("Google non risponde in questo momento. Riprova tra poco." if "google" in a else "Ci sto mettendo troppo. Controlla se il comando è stato eseguito, poi riprova."), False
        except Exception as e: print("chat:", e, flush=True); continue
        if a != "conversation.home_assistant": app["conv"][a] = r.get("conversation_id")
        if r["response"]["response_type"] != "error": await tocca(); t = await accenna(app, r["response"]["speech"].get("plain", {}).get("speech", ""), nuove); return t, t.rstrip().endswith("?")
    return "In questo momento non riesco a rispondere.", False
async def voce(q):
    await tocca(); t = str((await q.json()).get("text", ""))[:900]
    for motore in ("tts.skynet", "tts.piper"):                # se la voce di Skynet non risponde, usa quella normale
        try:
            r = await servizio(q.app, "/api/tts_get_url", {"engine_id": motore, "message": t, "language": "it_IT"})
            async with q.app["s"].get(HA + r["path"], timeout=ClientTimeout(total=30)) as a:
                a.raise_for_status(); b = await a.read()
            if len(b) > 500: return web.Response(body=b, content_type="audio/mpeg")
        except Exception as e: print("voce:", motore, e, flush=True)
    raise web.HTTPServiceUnavailable()
async def ascolta_voce(q):
    """Audio WAV 16 kHz mono dal microfono della pagina: testo con Whisper se il PC è acceso, altrimenti Speech-to-Phrase."""
    await tocca(); audio = await q.read(); asyncio.create_task(scalda(q.app))
    for m in ["stt.skynet_orecchio"] + (["stt.faster_whisper"] if await porta(10300) else []) + ["stt.speech_to_phrase"]:
        try:
            async with q.app["s"].post(f"{HA}/api/stt/{m}", data=audio, headers={**H, "X-Speech-Content": "format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=it"}, timeout=ClientTimeout(total=25)) as r:
                r.raise_for_status(); j = await r.json()
            if j.get("text", "").strip(): return web.json_response({"text": j["text"].strip()})
        except Exception as e: print("voce:", e, flush=True)
    return web.json_response({"text": ""})
@web.middleware
async def solo_locale(q, handler):
    """Rifiuta richieste partite da altri siti aperti nel browser."""
    o = q.headers.get("Origin"); REMOTO.set(q.transport.get_extra_info("sockname")[1] == PORTA_TEL)
    if REMOTO.get():
        ip = ipaddress.ip_address(q.remote)
        if len(CHIAVE_TEL) < 20 or not ip.is_private or (o and o.split("://")[-1] != q.host): raise web.HTTPForbidden()
        giusta = lambda x: hmac.compare_digest((x or "").encode(), CHIAVE_TEL.encode())
        if q.path == "/" and giusta(q.query.get("chiave")):      # niente rinvio: aprendo da un QR il cookie andrebbe perso
            r = await handler(q); r.set_cookie("skynet", CHIAVE_TEL, max_age=10 * 365 * 86400, httponly=True, samesite="Lax"); return r
        if q.method == "GET" and q.path in ("/icona.png", "/skynet.webmanifest"): return await handler(q)      # il telefono li chiede senza cookie; niente di riservato
        if q.method in ("GET", "HEAD") and q.path.lower().strip("/. ") in ("foto.apk", "foto", "apk", "app"): return await app_foto(q)      # indirizzo scritto a mano: maiuscole e barre non contano
        if not giusta(q.cookies.get("skynet")):
            raise web.HTTPForbidden(content_type="text/html", text='<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body style="background:#0a0506;color:#f2e9e8;font:20px sans-serif;padding:24px"><p>Per le foto:</p><p><a href="/foto.apk" style="display:block;padding:18px;border:1px solid #ff3b30;border-radius:10px;color:#fff;text-align:center;text-decoration:none">Scarica Skynet Foto</a></p><p style="color:#a89795;font-size:16px">Per aprire Skynet serve la chiave: usa il codice QR.</p>')
        return await handler(q)
    buoni = ("127.0.0.1:8790", "localhost:8790")
    if q.host not in buoni or (o and o.split("://")[-1] not in buoni): raise web.HTTPForbidden()
    return await handler(q)
async def commuta(q):
    await tocca(); e = (await q.json()).get("id")
    if e not in {v["entity_id"] for v in comandabili()}: raise web.HTTPForbidden()
    await servizio(q.app, "/api/services/homeassistant/toggle", {"entity_id": e}); return web.json_response({"ok": True})
async def cancella_notifiche(q):
    await tocca(); r = await servizio(q.app, "/api/services/script/skynet_cancella_notifiche?return_response", {}, 60)
    return web.json_response((r.get("service_response") or {}))
async def volume(q):
    """Quanto è forte la voce che esce adesso dalle casse del Raspberry, 25 volte al secondo: il globo si muove con quella. Escono solo numeri, non l'audio."""
    if LOCALE: raise web.HTTPNotFound()
    p = await asyncio.create_subprocess_exec("pw-record", "-P", "{ stream.capture.sink=true node.name=skynet-volume }", "--rate", "8000", "--channels", "1", "--format", "s16", "--latency", "40ms", "-", stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    r = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-store"})
    try:
        await r.prepare(q); fine = time.monotonic() + 180
        while time.monotonic() < fine:
            a = memoryview(await asyncio.wait_for(p.stdout.readexactly(640), 5)).cast("h")
            await r.write(b"data: %.4f\n\n" % ((sum(x * x for x in a) / len(a)) ** .5 / 32768))
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError): pass
    finally:
        if p.returncode is None: p.kill()
        await p.wait()
    return r
async def sveglia(q): await tocca(); return web.json_response({"ok": True})
async def pagina(q):
    asyncio.create_task(scalda(q.app))
    if not LOCALE and not REMOTO.get():                   # schermo del Raspberry: niente tastiera, quindi niente casella per scrivere
        return web.Response(text=(D / "web/index.html").read_text(encoding="utf-8").replace('<html lang="it"', '<html class="chiosco" lang="it"', 1), content_type="text/html", headers={"Cache-Control": "no-cache"})
    if REMOTO.get():                                      # telefono in orizzontale: pagina larga 1100, rimpicciolita dal browser
        t = (D / "web/index.html").read_text(encoding="utf-8").replace('<html lang="it"', '<html class="telefono" lang="it"', 1).replace("width=device-width,initial-scale=1", "width=1100", 1)
        return web.Response(text=t, content_type="text/html", headers={"Cache-Control": "no-store"})
    return web.FileResponse(D / "web/index.html", headers={"Cache-Control": "no-store"})
async def vita(app):
    app["s"], app["conv"], app["offerta"] = ClientSession(), {}, 0
    t = [asyncio.create_task(f(app)) for f in (ascolta, aggiorna, spegni, rete, spazio, cura_casse, umori)]; yield
    for x in t: x.cancel()
    await app["s"].close()
app = web.Application(middlewares=[solo_locale], client_max_size=2_000_000); app.cleanup_ctx.append(vita)
app.add_routes([web.get("/", pagina), web.get("/dati", dati), web.get("/attendi", attendi), web.post("/umore", tocco_globo), web.get("/umore", dimmi_umore), web.get("/foto.apk", app_foto), web.post("/misura", avvia_misura), web.get("/telecamera/{id}", telecamera), web.get("/dalvivo/{id}", dal_vivo), web.get("/convertito/{id}", convertito), web.get("/parla/{id}", parla_cam), web.post("/muovi", muovi), web.get("/foto/album", foto_album), web.get("/foto/album/{id}", foto_dentro), web.get("/foto/img/{h}/{misura}", foto_immagine), web.post("/foto/ordina", foto_ordina), web.post("/foto/cambia", foto_cambia), web.post("/chat", chat), web.post("/tts", voce), web.post("/ascolta", ascolta_voce), web.post("/commuta", commuta), web.post("/luce", luce), web.post("/sveglia", sveglia), web.get("/volume", volume), web.post("/notifiche/cancella", cancella_notifiche), web.static("/", D / "web")])
def presa(ip, p):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1) if os.name != "nt" else None; s.bind((ip, p)); return s
if CHIAVE_TEL: web.run_app(app, sock=[presa("127.0.0.1", 8790), presa("0.0.0.0", PORTA_TEL)], print=None)
else: web.run_app(app, host="127.0.0.1", port=8790, print=None)
