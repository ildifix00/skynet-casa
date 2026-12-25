#!/usr/bin/python3
"""Bentornato: il telefono esce, rientra e si avvicina allo schermo; Skynet saluta e ascolta la risposta.
Distanza: segnale Bluetooth del telefono ("BLE Transmitter" dell'app di Home Assistant). La radio ascolta solo dopo un rientro.
Prove: --misura (30 secondi di segnale del telefono), --saluta (saluto subito)."""
import asyncio, json, pathlib, re, statistics, subprocess, sys, time, uuid
import aiohttp
from bleak import BleakScanner
HA, TOKEN = "http://127.0.0.1:8123", pathlib.Path("/home/@@UTENTE_PI@@/skynet-chiosco/schermo/token").read_text().strip()
TELEFONO, FARO, SAT = "device_tracker.@@TELEFONO@@", "sensor.@@TELEFONO@@_ble_transmitter", "assist_satellite.scainet_chiosco_assist_satellite"
FUORI_MIN, ATTESA, SOGLIA = 10 * 60, 2 * 3600, -72        # fuori almeno 10 minuti; poi 2 ore per salire e avvicinarsi allo schermo; dBm: più vicino a 0 = più vicino
FRASE = "Bentornato! Posso aiutarti in qualche modo?"
INVENTATE = ("grazie", "grazie a tutti", "grazie mille", "grazie per la visione", "ciao", "ciao a tutti")   # frasi tipiche di Whisper nel silenzio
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
async def saluta(s):
    """Saluta, ascolta una sola risposta e la esegue. Non usa start_conversation: nel silenzio Whisper inventa "Grazie a tutti" e il dialogo non finiva più."""
    if (await stato(s, SAT)).get("state") != "idle": return False
    try:                                                  # l'audio esce dallo schermo: va acceso prima di parlare
        async with s.post("http://127.0.0.1:8790/sveglia", timeout=aiohttp.ClientTimeout(total=5)): pass
        await asyncio.sleep(3)
    except Exception as e: print("schermo:", type(e).__name__, flush=True)
    r = await api(s, "/api/services/assist_satellite/ask_question?return_response", {"entity_id": SAT, "question": FRASE, "preannounce": False})
    if r is None: return False
    detto = str(((r.get("service_response") or {}).get("sentence")) or "").strip()
    pulito = re.sub(r"[^\w ]", "", detto.lower()).strip()
    print("risposta sentita:", repr(detto), flush=True)
    if not pulito or pulito in INVENTATE or pulito.startswith("sottotitoli"): return True
    if pulito in ("no", "no grazie", "niente", "no niente"): testo = "Va bene, sono qui."
    else:
        async with s.post("http://127.0.0.1:8790/chat", json={"message": detto}, timeout=aiohttp.ClientTimeout(total=60)) as c: testo = (await c.json()).get("reply") if c.status == 200 else None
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
    print("nessuno si è avvicinato", flush=True)
async def main():
    async with aiohttp.ClientSession() as s:
        if "--saluta" in sys.argv: print("saluto", await saluta(s)); return
        if "--misura" in sys.argv:
            cod = await codice(s)
            if not cod: print("faro del telefono non attivo"); return
            l = []
            async with ascoltatore(cod, l): await asyncio.sleep(30)
            print(len(l), "letture", sorted(x for _, x in l), "soglia", SOGLIA); return
        print("pronto", flush=True)
        while True:
            t = (await stato(s, TELEFONO)).get("state")
            if t == "not_home" and not STATO.exists(): STATO.write_text(str(time.time()))
            elif t == "home" and STATO.exists():
                fuori = time.time() - float(STATO.read_text()); STATO.unlink()
                if fuori >= FUORI_MIN:
                    print("rientro dopo", round(fuori / 60), "minuti", flush=True)
                    try: await aspetta(s)
                    except Exception as e: print("bluetooth:", repr(e), flush=True)
            await asyncio.sleep(3)
if __name__ == "__main__": asyncio.run(main())
