#!/usr/bin/python3
"""Bentornato: il telefono esce, rientra e si avvicina allo schermo; Skynet saluta e ascolta la risposta.
Distanza: segnale Bluetooth del telefono ("BLE Transmitter" dell'app di Home Assistant). La radio ascolta solo dopo un rientro.
Prove: --misura (30 secondi di segnale del telefono), --saluta (saluto subito), --testo (scrive la frase senza parlare; con "spento" finge il PC spento)."""
import asyncio, json, os, pathlib, random, re, struct, statistics, subprocess, sys, time, uuid, wave
from difflib import SequenceMatcher
import aiohttp
from bleak import BleakScanner
HA, TOKEN = "http://127.0.0.1:8123", pathlib.Path("/home/@@UTENTE_PI@@/skynet-chiosco/schermo/token").read_text().strip()
TELEFONO, FARO, SAT = "device_tracker.@@TELEFONO@@", "sensor.@@TELEFONO@@_ble_transmitter", "assist_satellite.scainet_chiosco_assist_satellite"
FUORI_MIN, ATTESA, SOGLIA = 30 * 60, 2 * 3600, -72        # fuori almeno 30 minuti; poi 2 ore per salire e avvicinarsi allo schermo; dBm: più vicino a 0 = più vicino
NOTIFICHE, DETTE, PC = "todo.notifiche_skynet", "input_number.skynet_notifiche_dette", ("@@IP_PC@@", 10300)
SI = ("si", "sì", "ok", "okay", "va bene", "certo", "dai", "leggi", "leggile", "leggimele", "leggi pure", "sì grazie", "si grazie", "sì leggile", "si leggile", "sì dai", "si dai", "sì leggimele", "si leggimele", "sì per favore")
FRUSCIO = pathlib.Path("/tmp/skynet-fruscio.wav")
INVENTATE = ("grazie", "grazie a tutti", "grazie mille", "grazie per la visione", "ciao", "ciao a tutti")   # frasi tipiche di Whisper nel silenzio
QUI = pathlib.Path("/home/@@UTENTE_PI@@/skynet-chiosco/bentornato"); DA_SALUTARE, ADESSO, PROPOSTE = QUI / "da-salutare", QUI / "adesso", QUI.parent / "schermo/notifiche-proposte"      # rientro in attesa (contiene l'ora di uscita); "adesso" lo crea server.py dopo il primo comando
STATO = pathlib.Path("/home/@@UTENTE_PI@@/skynet-chiosco/bentornato/fuori-da")   # resta anche se il Raspberry si riavvia

async def api(s, percorso, dati=None):
    async with s.request("POST" if dati is not None else "GET", HA + percorso, json=dati, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=aiohttp.ClientTimeout(total=60)) as r:
        return await r.json() if r.status < 300 else None
async def stato(s, e):
    try: return await api(s, "/api/states/" + e) or {}
    except (aiohttp.ClientError, asyncio.TimeoutError): return {}
async def codice(s):
    """UUID del faro del telefono, letto da Home Assistant."""
    a = (await stato(s, FARO)).get("attributes") or {}
    try: return uuid.UUID(str(a.get("id"))[:36]).bytes
    except ValueError: return None
def ascoltatore(cod, letture):
    def visto(_, adv):
        d = adv.manufacturer_data.get(0x004C, b"")
        if len(d) >= 23 and d[:2] == b"\x02\x15" and d[2:18] == cod: letture.append((time.monotonic(), adv.rssi))
    return BleakScanner(visto)
def sblocca():
    """La radio a volte accetta la ricerca ma non sente nulla: l'azzeramento la rimette in funzione."""
    r = subprocess.run(["hciconfig", "hci0", "reset"], capture_output=True, text=True); time.sleep(2)
    if r.returncode: print("azzeramento radio:", r.stderr.strip(), flush=True)
def vicino(letture):
    r = [x for t, x in letture if time.monotonic() - t < 4]
    return len(r) >= 3 and statistics.median(r) >= SOGLIA
def dice_si(p):
    """Vero per "sì", "leggile" e simili, anche storpiati: Whisper ha scritto "Sì, Reggie" per "sì, leggile". "Sì, accendi la luce" resta un comando."""
    if p in SI: return True
    m = re.match(r"(?:s[iì]\s+)?(\w+)$", p)
    return bool(m) and max(SequenceMatcher(None, m[1], x, autojunk=False).ratio() for x in ("leggile", "leggimele", "leggila", "leggimela", "leggi")) >= (.6 if p[:2] in ("si", "sì") else .7)
async def pc_acceso():
    try: _, w = await asyncio.wait_for(asyncio.open_connection(*PC), 2); w.close(); return True
    except (OSError, asyncio.TimeoutError): return False
async def script(s, nome, dati=None):
    r = await asyncio.wait_for(api(s, f"/api/services/script/{nome}?return_response", dati or {}), 18)
    return (r["service_response"].get("script." + nome) or r["service_response"])
async def salute(s, pc):
    """Diagnosi vera, la stessa di "fai una diagnosi". Se non riesce non dice che va tutto bene."""
    try:
        detto = (await script(s, "skynet_diagnosi", {"dove": "tutto" if pc else "raspberry"}))["risultato"]
        a = (await stato(s, "sensor.skynet_diagnosi")).get("attributes") or {}
        if a.get("testo") != detto: raise ValueError(detto[:80])
    except Exception as e: print("diagnosi:", type(e).__name__, str(e)[:80], flush=True); return "Non sono riuscita a controllare la casa."
    p = [x for n in ("raspberry", "pc") for x in a.get(n) or []]
    if not p: return "In casa funziona tutto."
    return ("C'è una cosa che non va: " if len(p) == 1 else f"Ci sono {len(p)} cose che non vanno: ") + "; ".join(p[:2]) + ("; per le altre di': fai una diagnosi." if len(p) > 2 else ".")
async def acceso(s):
    try: m = re.match(r"Acceso: (.+?)\.(?: Spento|$)", (await script(s, "skynet_cosa_acceso"))["frase"])
    except Exception as e: print("luci:", type(e).__name__, flush=True); return ""
    return f"Di acceso c'è: {m[1]}." if m else ""
def successo():
    """Che cosa è successo mentre era fuori, dal diario di iniziativa.py."""
    try:
        sys.path.insert(0, str(QUI.parent / "iniziativa")); import iniziativa
        t = iniziativa.riassunto(iniziativa.carica()["righe"], float(DA_SALUTARE.read_text())); return "Mentre eri via: " + t[0].lower() + t[1:] if t else ""
    except FileNotFoundError: return ""
    except Exception as e: print("diario:", type(e).__name__, str(e)[:80], flush=True); return ""
async def frase(s, pc=None):
    if pc is None: pc = await pc_acceso()
    casa, luci, n = await asyncio.gather(salute(s, pc), acceso(s), stato(s, NOTIFICHE))
    n = int(n["state"]) if str(n.get("state", "")).isdigit() else 0
    conto = "" if not n else "Hai una notifica." if n == 1 else f"Hai {n} notifiche."
    if not n: fine = "Vuoi una mano in qualcosa?"
    elif not pc: fine = "Te le leggo?" if n > 1 else "Te la leggo?"      # a PC spento capisce solo comandi e le risposte di voce/frasi/it/risposte.yaml
    else: fine = ("Te le leggo" if n > 1 else "Te la leggo") + ", o vuoi una mano in qualcos'altro?"
    return " ".join(x for x in ("Bentornato!", casa, luci, successo(), conto, fine) if x), n
async def sveglia_casse(s):
    """Le casse dello schermo si accendono qualche secondo dopo l'inizio dell'audio e mangiavano "Bentornato": prima un fruscio che non si sente, poi la voce."""
    if not FRUSCIO.exists():
        with wave.open(str(FRUSCIO), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b"".join(struct.pack("<h", random.randint(-20, 20)) for _ in range(48000 * 20)))
    try:
        async with s.post("http://127.0.0.1:8790/sveglia", timeout=aiohttp.ClientTimeout(total=5)): pass
        await asyncio.sleep(3)
        await asyncio.create_subprocess_exec("pw-play", str(FRUSCIO), env={**os.environ, "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await asyncio.sleep(4)
    except Exception as e: print("schermo:", type(e).__name__, flush=True)
PARLA = asyncio.Lock()
async def saluta(s):
    """Un saluto alla volta: Bluetooth e primo comando possono arrivare insieme."""
    if PARLA.locked(): return False
    async with PARLA: return await saluto(s)
async def saluto(s):
    """Saluta, ascolta una sola risposta e la esegue. Non usa start_conversation: nel silenzio Whisper inventa "Grazie a tutti" e il dialogo non finiva più."""
    if (await stato(s, SAT)).get("state") != "idle": return False
    (testo, n), _ = await asyncio.gather(frase(s), sveglia_casse(s))
    r = await api(s, "/api/services/assist_satellite/ask_question?return_response", {"entity_id": SAT, "question": testo, "preannounce": False})
    if r is None: return False
    DA_SALUTARE.unlink(missing_ok=True); ADESSO.unlink(missing_ok=True); PROPOSTE.write_text(time.strftime("%Y-%m-%d"))      # il resoconto vale come proposta di oggi
    if n: await api(s, "/api/services/input_number/set_value", {"entity_id": DETTE, "value": n})      # già dette: non le ripete alla prossima risposta
    detto = str(((r.get("service_response") or {}).get("sentence")) or "").strip()
    pulito = re.sub(r"[^\w ]", "", detto.lower()).strip()
    print("risposta sentita:", repr(detto), flush=True)
    if not pulito or pulito in INVENTATE or pulito.startswith("sottotitoli"): return True
    if n and dice_si(pulito): detto = "leggimi le notifiche"
    elif n and re.match(r"(?:no )?(?:cancell|elimin)a(?:l[ea]|mel[ea])?(?: tutt[ea])?$", pulito): detto = "cancella le notifiche"
    elif pulito in SI: detto = ""
    if not detto: testo = "Dimmi pure: chiamami e chiedi quello che ti serve."
    elif pulito in ("no", "no grazie", "niente", "no niente"): testo = "Va bene, sono qui."
    else:
        async with s.post("http://127.0.0.1:8790/chat", json={"message": detto}, timeout=aiohttp.ClientTimeout(total=60)) as c: j = await c.json() if c.status == 200 else {}
        testo = j.get("reply")
        for _ in range(6):                                # Skynet ha chiesto qualcosa (per esempio "le leggo o le cancello?"): ascolta la risposta
            if not testo or not j.get("ascolta"): break
            r = await api(s, "/api/services/assist_satellite/ask_question?return_response", {"entity_id": SAT, "question": testo, "preannounce": False})
            detto = str((((r or {}).get("service_response") or {}).get("sentence")) or "").strip()
            if not detto: return True
            async with s.post("http://127.0.0.1:8790/chat", json={"message": detto}, timeout=aiohttp.ClientTimeout(total=60)) as c: j = await c.json() if c.status == 200 else {}
            testo = j.get("reply")
    if testo: await api(s, "/api/services/assist_satellite/announce", {"entity_id": SAT, "message": testo, "preannounce": False})
    return True
async def aspetta(s):
    cod = await codice(s)
    if not cod: print("il telefono non trasmette: attivare BLE Transmitter nell'app", flush=True); return
    letture, fine, scritto = [], time.monotonic() + ATTESA, 0
    while time.monotonic() < fine:
        sblocca(); sentito = time.monotonic()
        async with ascoltatore(cod, letture):
          while time.monotonic() < fine:
            await asyncio.sleep(1); letture[:] = letture[-50:]
            if letture: sentito = max(sentito, letture[-1][0])
            if letture and time.monotonic() - scritto > 5: scritto = time.monotonic(); print("segnale", letture[-1][1], flush=True)      # serve a regolare la soglia
            if time.monotonic() - sentito > 120: break              # silenzio: azzera la radio e riprova
            if vicino(letture) and await saluta(s): print("bentornato detto, segnale", letture[-1][1], flush=True); return
            if int(time.monotonic()) % 30 == 0 and (await stato(s, TELEFONO)).get("state") == "not_home": return
    print("nessuno si è avvicinato: il resoconto resta pronto per il primo comando", flush=True)
async def a_richiesta(s):
    """Il primo comando dopo il rientro fa partire il resoconto anche se il Bluetooth non ha sentito il telefono. Falso se ci ha già pensato il Bluetooth."""
    while DA_SALUTARE.exists():
        if ADESSO.exists():
            ADESSO.unlink(missing_ok=True); await asyncio.sleep(1)
            if await saluta(s): print("bentornato detto dopo il primo comando", flush=True); return True
        if (await stato(s, TELEFONO)).get("state") == "not_home": return True
        await asyncio.sleep(1)
    return False
async def accogli(s):
    """Aspetta insieme il Bluetooth e il primo comando; un errore della radio non toglie il resoconto."""
    async def radio():
        try: await aspetta(s)
        except Exception as e: print("bluetooth:", repr(e), flush=True)
    r = asyncio.create_task(radio())
    try:
        if not await a_richiesta(s): await r                # lo sta dicendo il Bluetooth: si lascia finire
    finally: r.cancel(); await asyncio.gather(r, return_exceptions=True)
async def main():
    async with aiohttp.ClientSession() as s:
        if "--saluta" in sys.argv: print("saluto", await saluta(s)); return
        if "--testo" in sys.argv: t0 = time.monotonic(); print((await frase(s, False if "spento" in sys.argv else None))[0], round(time.monotonic() - t0, 1), "s"); return
        if "--misura" in sys.argv:
            cod = await codice(s)
            if not cod: print("faro del telefono non attivo"); return
            l = []
            async with ascoltatore(cod, l): await asyncio.sleep(30)
            print(len(l), "letture", sorted(x for _, x in l), "soglia", SOGLIA); return
        print("pronto", flush=True); ADESSO.unlink(missing_ok=True)
        if DA_SALUTARE.exists() and not STATO.exists():      # riavviato prima di salutare
            if time.time() - DA_SALUTARE.stat().st_mtime < 12 * 3600: await accogli(s)
            else: DA_SALUTARE.unlink()
        while True:
            t = (await stato(s, TELEFONO)).get("state")
            if t == "not_home" and not STATO.exists(): STATO.write_text(str(time.time()))
            elif t == "home" and STATO.exists():
                uscita = float(STATO.read_text()); fuori = time.time() - uscita; STATO.unlink()
                if fuori >= FUORI_MIN:
                    print("rientro dopo", round(fuori / 60), "minuti", flush=True)
                    DA_SALUTARE.write_text(str(uscita)); ADESSO.unlink(missing_ok=True); await accogli(s)
            await asyncio.sleep(3)
if __name__ == "__main__": asyncio.run(main())
