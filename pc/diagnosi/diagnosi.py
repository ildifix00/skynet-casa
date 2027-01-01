"""Skynet diagnosi: controlla il Raspberry, chiede al PC i suoi controlli e dice a voce che cosa non va.
Guarda soltanto: non ripara, non riavvia e non cambia nulla.
Evento skynet_diagnosi {id, dove} -> skynet_diagnosi_risposta {id, testo}. Il PC risponde a skynet_diagnosi_pc (agente-diagnosi.js)."""
import asyncio, json, pathlib, re, shutil, sys, time
from aiohttp import ClientSession, ClientTimeout, WSMsgType
HA, PAGINA, PER = "http://127.0.0.1:8123", "http://127.0.0.1:8790", ClientTimeout(total=8)
CONTENITORI = {"homeassistant": "Home Assistant", "jarvis-satellite-linux-voice-assistant-1": "l'ascolto della voce", "jarvis-speech-to-phrase": "il riconoscimento delle frasi",
               "jarvis-piper": "la voce di riserva", "photoprism-photoprism-1": "la raccolta foto"}
SISTEMA = {"skynet-orecchio": "l'orecchio", "skynet-voce": "la voce", "skynet-telecamera": "il movimento della telecamera", "skynet-spotify": "la ricerca musicale",
           "skynet-bentornato": "il saluto di bentornato", "earlyoom": "il guardiano della memoria"}
UTENTE = {"skynet-schermo": "la schermata", "skynet-impara": "la memoria", "skynet-foto": "l'ordine delle foto"}
# stesso elenco di installa-accendi.js
DISP = {"switch.ciabatta_interruttore_3": "stampante 3D", "switch.camera": "luce della camera", "switch.salottino_ufficio": "luce del salottino", "light.luci_corridoio": "luci del corridoio",
        "switch.sonoff_s60zbtpf": "presa", "switch.ciabatta_interruttore": "Channel 1", "switch.ciabatta_interruttore_2": "Channel 2"}
ZIGBEE, TELECAMERA = pathlib.Path("/dev/ttyUSB0"), ("@@IP_TELECAMERA@@", 554)
async def cmd(*a, t=8):
    p = await asyncio.create_subprocess_exec(*a, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try: o, _ = await asyncio.wait_for(p.communicate(), t)
    except asyncio.TimeoutError: p.kill(); raise
    return o.decode(errors="replace")
async def aperta(ip, porta, t=3):
    try: _, w = await asyncio.wait_for(asyncio.open_connection(ip, porta), t); w.close(); return True
    except (OSError, asyncio.TimeoutError): return False
def elenco(l): return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " e " + l[-1]
# ---- controlli del Raspberry: ognuno restituisce la lista dei problemi, vuota se va bene ----
async def corrente(s):
    v = int((await cmd("vcgencmd", "get_throttled")).split("=")[1], 16)
    if v & 1: return ["il Raspberry riceve poca corrente: controlla l'alimentatore"]
    return ["dall'ultima accensione al Raspberry è mancata corrente almeno una volta"] if v & 0x10000 else []
async def calore(s):
    g = float(re.search(r"[\d.]+", await cmd("vcgencmd", "measure_temp"))[0])
    return [f"il Raspberry è troppo caldo, {round(g)} gradi"] if g >= 75 else []
async def memoria(s):
    m = {k: int(v.split()[0]) // 1024 for k, v in (r.split(":", 1) for r in pathlib.Path("/proc/meminfo").read_text().splitlines())}
    return [f"la memoria del Raspberry è quasi finita, restano {m['MemAvailable']} mega"] if m["MemAvailable"] < 400 else []
async def esaurita(s):
    o = await cmd("journalctl", "-k", "--since", "-24h", "--no-pager", "-o", "cat")
    n = len(re.findall(r"Out of memory: Killed", o))
    return ["nelle ultime 24 ore il Raspberry ha finito la memoria e ha chiuso dei programmi"] if n else []
async def dischi(s):
    p = []
    if not pathlib.Path("/mnt/foto").is_mount(): p.append("il disco delle foto non è collegato")
    for d, n in (("/", "il disco del sistema del Raspberry"), ("/mnt/foto", "il disco delle foto")):
        u = shutil.disk_usage(d)
        if u.used / u.total > .9 and (d == "/" or not p): p.append(f"{n} è pieno al {round(u.used / u.total * 100)} per cento")
    return p
async def contenitori(s):
    v = dict(r.split("|", 1) for r in (await cmd("sudo", "-n", "docker", "ps", "-a", "--format", "{{.Names}}|{{.Status}}")).splitlines())
    return [f"{n} non funziona" for k, n in CONTENITORI.items() if not v.get(k, "").startswith("Up") or "unhealthy" in v[k]]
async def servizi(s):
    p = []
    for d, extra in ((SISTEMA, ()), (UTENTE, ("--user",))):
        stati = (await cmd("systemctl", *extra, "is-active", *d)).split()
        p += [f"{n} è ferma" if n.startswith("la ") else f"{n} è fermo" for n, x in zip(d.values(), stati) if x != "active"]
    return p
async def microfono(s):
    return [] if "USB-Audio" in pathlib.Path("/proc/asound/cards").read_text() else ["il microfono non è collegato"]
async def casse(s):
    for giro in range(2):
        if "hdmi" in (await cmd("wpctl", "inspect", "@DEFAULT_AUDIO_SINK@")).lower(): return []
        if not giro:                                       # a schermo spento l'uscita può mancare: lo sveglia e riprova
            try:
                async with s.post(PAGINA + "/sveglia", timeout=PER): pass
            except Exception: pass
            await asyncio.sleep(4)
    return ["le casse non si sentono: l'uscita audio dello schermo non c'è"]
async def tocco(s):
    return [] if any((d / "idVendor").is_file() and (d / "idVendor").read_text().strip() == "0484" for d in pathlib.Path("/sys/bus/usb/devices").iterdir()) else ["il tocco dello schermo non è collegato"]
async def pagina(s):
    return [] if (await cmd("pgrep", "-f", "^/usr/lib/chromium/chromium .*--kiosk")).strip() else ["la schermata del Raspberry è chiusa"]
async def wifi(s):
    r = [x for x in pathlib.Path("/proc/net/wireless").read_text().splitlines() if "wlan0" in x]
    dbm = float(r[0].split()[3]) if r else 0
    return [f"il Wi-Fi del Raspberry è debole, {round(dbm)} decibel"] if dbm and dbm < -75 else []
async def internet(s):
    return [] if await aperta("1.1.1.1", 443) or await aperta("8.8.8.8", 443) else ["internet non funziona"]
async def usb(s):
    o = await cmd("journalctl", "-k", "-b", "--no-pager", "-o", "cat")
    return ["una parte delle porte USB del Raspberry si è bloccata: va riavviato"] if "HC died" in o else []
async def telecamera(s):
    return [] if await aperta(*TELECAMERA) else ["la telecamera non risponde"]
async def copia(s):
    e = await cmd("systemctl", "show", "skynet-backup.service", "-p", "Result", "--value")
    return [] if e.strip() == "success" else ["l'ultima copia di sicurezza non è riuscita"]
async def casa(s):
    async with s.get(HA + "/api/states", headers=HH, timeout=PER) as r: st = {x["entity_id"]: x["state"] for x in await r.json()}
    giu, p = [n for k, n in DISP.items() if st.get(k, "unavailable") == "unavailable"], []
    if "turned off" in st.get("sensor.@@TELEFONO@@_ble_transmitter", ""): p.append("il Bluetooth del telefono è spento, quindi non posso salutarti quando rientri")
    if not ZIGBEE.exists(): return p + ["il Raspberry non vede la chiavetta Zigbee" + (": per questo non rispondono " + elenco(giu) if giu else "")]
    if giu: p.append(("non risponde " if len(giu) == 1 else "non rispondono ") + elenco(giu))
    if st.get("switch.scainet_chiosco_mute") == "on": p.append("il microfono di Skynet è disattivato")
    return p
CONTROLLI = {"corrente": corrente, "temperatura": calore, "memoria": memoria, "memoria esaurita": esaurita, "dischi": dischi, "programmi": contenitori, "servizi": servizi, "microfono": microfono, "casse": casse,
             "tocco": tocco, "schermata": pagina, "Wi-Fi": wifi, "internet": internet, "porte USB": usb, "telecamera": telecamera, "copia di sicurezza": copia, "dispositivi": casa}
async def raspberry(s):
    async def uno(nome, f):
        try: return await asyncio.wait_for(f(s), 14)
        except Exception as e: print(nome, type(e).__name__, str(e)[:120], flush=True); return [f"non sono riuscita a controllare: {nome}"]
    r = await asyncio.gather(*(uno(n, f) for n, f in CONTROLLI.items()))
    return {"fatti": len(r), "problemi": [x for p in r for x in p]}
def frase(ris):
    """ris: {"Raspberry": {...}, "PC": {...} oppure None se non risponde}"""
    muti, visti = [n for n, r in ris.items() if r is None], {n: r for n, r in ris.items() if r}
    tot = sum(len(r["problemi"]) for r in visti.values()); parti = []
    if tot: parti.append("Ho trovato un problema." if tot == 1 else f"Ho trovato {tot} problemi.")
    for n, r in visti.items():
        if r["problemi"]: parti.append(f"Sul {n}: " + "; ".join(r["problemi"][:5]) + (f"; e altri {len(r['problemi']) - 5}" if len(r["problemi"]) > 5 else "") + ".")
        else: parti.append(f"Sul {n} è tutto a posto, {r['fatti']} controlli fatti.")
    if muti: parti.append("Il PC non risponde: è spento, oppure Skynet lì è chiusa.")
    return " ".join(parti)
class Diagnosi:
    def __init__(s): s.attese = {}
    async def manda(s, ses, evento, dati):
        async with ses.post(f"{HA}/api/events/{evento}", headers=HH, json=dati, timeout=PER) as r: r.raise_for_status()
    async def pc(s, ses, rid):
        f = s.attese[rid] = asyncio.get_running_loop().create_future()
        try: await s.manda(ses, "skynet_diagnosi_pc", {"id": rid}); return await asyncio.wait_for(f, 10)
        except asyncio.TimeoutError: return None
        finally: s.attese.pop(rid, None)
    async def fai(s, ses, rid, dove):
        lavori = {n: f for n, f in (("Raspberry", lambda: raspberry(ses)), ("PC", lambda: s.pc(ses, rid))) if dove in ("tutto", n.lower())}
        ris = dict(zip(lavori, await asyncio.gather(*(f() for f in lavori.values())))); testo = frase(ris)
        async with ses.post(HA + "/api/states/sensor.skynet_diagnosi", headers=HH, timeout=PER, json={"state": sum(len(r["problemi"]) for r in ris.values() if r), "attributes": {
            "friendly_name": "Diagnosi di Skynet", "icon": "mdi:stethoscope", "quando": time.strftime("%Y-%m-%d %H:%M"), "testo": testo, **{n.lower(): r["problemi"] if r else ["non risponde"] for n, r in ris.items()}}}): pass
        return testo
    async def rispondi(s, ses, ev):
        rid, dove = str(ev.get("id", ""))[:60], ev.get("dove") if ev.get("dove") in ("raspberry", "pc") else "tutto"; t = time.monotonic()
        try: testo = await s.fai(ses, rid, dove)
        except Exception as e: print("diagnosi:", type(e).__name__, str(e)[:120], flush=True); testo = "La diagnosi non è riuscita."
        await s.manda(ses, "skynet_diagnosi_risposta", {"id": rid, "testo": testo}); print(f"{dove} {time.monotonic() - t:.1f}s {testo}", flush=True)
async def main():
    d, lavori = Diagnosi(), set()
    async with ClientSession() as s:
        while True:
            try:
                async with s.ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30, timeout=10) as w:
                    await w.receive_json(); await w.send_json({"type": "auth", "access_token": HH["Authorization"][7:]})
                    if (await w.receive_json())["type"] != "auth_ok": raise RuntimeError("token rifiutato")
                    for i, e in ((1, "skynet_diagnosi"), (2, "skynet_diagnosi_pc_risposta")): await w.send_json({"id": i, "type": "subscribe_events", "event_type": e})
                    print("collegato", flush=True)
                    async for m in w:
                        if m.type != WSMsgType.TEXT: break
                        j = json.loads(m.data)
                        if j["type"] == "result" and not j["success"]: raise RuntimeError("iscrizione rifiutata")
                        if j["type"] != "event": continue
                        ev = j["event"]["data"]
                        if j["id"] == 1: t = asyncio.create_task(d.rispondi(s, ev)); lavori.add(t); t.add_done_callback(lavori.discard)
                        elif (f := d.attese.get(ev.get("id"))) and not f.done(): f.set_result({"fatti": int(ev["fatti"]), "problemi": [str(x)[:200] for x in ev["problemi"]]})
            except Exception as e: print("home assistant:", type(e).__name__, str(e)[:120], flush=True)
            await asyncio.sleep(5)
async def prova():
    async with ClientSession() as s: r = await raspberry(s); print(json.dumps(r, ensure_ascii=False, indent=1)); print(frase({"Raspberry": r}))
if __name__ == "__main__":
    HH = {"Authorization": "Bearer " + (pathlib.Path.home() / "skynet-chiosco/schermo/token").read_text().strip()}
    asyncio.run(prova() if "prova" in sys.argv else main())
