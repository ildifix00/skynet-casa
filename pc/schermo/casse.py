"""Casse mute: se all'accensione lo schermo non era pronto, l'uscita HDMI manca e resta solo quella finta ("Dummy Output"). Qui ci si accorge e si riavvia WirePlumber, come fatto a mano il 2026-12-25."""
import asyncio, json, time
PRONTO, PAUSE = 8, (0, 60, 300, 1800)            # secondi a schermo acceso prima di giudicare; attesa prima di ogni tentativo, l'ultima si ripete
ERR = {"ora": ""}
def uscita(d):
    """Dal risultato di pw-dump: vero se c'è almeno un'uscita audio vera."""
    pr = [((x.get("info") or {}).get("props") or {}) for x in d if str(x.get("type", "")).endswith(":Node")]
    return any(p.get("media.class") == "Audio/Sink" and p.get("node.name") != "auto_null" for p in pr)
async def esegui(*c):
    p = await asyncio.create_subprocess_exec(*c, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try: o, _ = await asyncio.wait_for(p.communicate(), 15)
    except asyncio.TimeoutError: p.kill(); await p.wait(); raise
    if p.returncode: raise RuntimeError(f"{c[0]} {p.returncode}")
    return o
async def presente():
    """Vero, falso, oppure None se non si riesce a saperlo: in quel caso non si tocca niente."""
    try: r = uscita(json.loads(await esegui("pw-dump"))); ERR["ora"] = ""; return r
    except Exception as e:
        if ERR["ora"] != type(e).__name__: print("casse:", type(e).__name__, e, flush=True)      # una riga sola, non ogni 5 secondi
        ERR["ora"] = type(e).__name__
async def controlla(schermo, libera, passo=5):
    """schermo(): da quanti secondi il segnale è acceso, None se è spento (a schermo spento l'uscita può mancare ed è normale). libera(): nessuno sta parlando."""
    provati, ultimo, prima, stato, mancata = 0, 0, None, None, 0
    while True:
        await asyncio.sleep(passo); da = schermo()
        if da is None or da < PRONTO: prima, mancata = da, 0; continue
        if prima is None or prima < PRONTO: provati = 0            # schermo appena riacceso: si riparte da capo
        prima = da
        if (c := await presente()) is None: continue
        if c:
            if stato is False: print("casse: uscita audio tornata", flush=True)
            stato, provati, mancata = True, 0, 0; continue
        stato, mancata = False, mancata + 1
        if mancata < 2 or not libera() or time.monotonic() - ultimo < PAUSE[min(provati, len(PAUSE) - 1)]: continue
        provati += 1; ultimo = time.monotonic(); mancata = 0; print(f"casse: manca l'uscita audio, riavvio WirePlumber (tentativo {provati})", flush=True)
        try: await esegui("systemctl", "--user", "restart", "wireplumber")
        except Exception as e: print("casse:", type(e).__name__, e, flush=True)
