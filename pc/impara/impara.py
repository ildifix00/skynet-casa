"""Skynet impara: ricorda quello che l'utente le insegna, crea automazioni chieste a voce e nota le abitudini.
Le automazioni nascono solo dopo la parola "conferma"; un'abitudine è sempre e solo una proposta.
La memoria finisce nelle istruzioni del cervello sul PC tramite sensor.skynet_memoria: resta in casa."""
import asyncio, datetime, json, os, pathlib, re, statistics, sys, time, unicodedata
from aiohttp import ClientSession, ClientTimeout, WSMsgType
D = pathlib.Path(os.environ.get("SKYNET_IMPARA", pathlib.Path.home() / "skynet-chiosco/impara"))
HA, TELEFONO = "http://127.0.0.1:8123", "notify/mobile_app_@@TELEFONO@@"
ARCHIVIO, PER = D / "memoria.json", ClientTimeout(total=15)
MASSIMO, LUNGA, SCADENZA = 40, 160, 180          # righe, caratteri per riga, secondi per dire conferma
# stesso elenco di installa-accendi.js: nome a voce -> (entità, come si dice)
DISP = {"stampante": ("switch.ciabatta_interruttore_3", "la stampante 3D"), "camera": ("switch.camera", "la luce della camera"),
        "salottino": ("switch.salottino_ufficio", "la luce del salottino"), "corridoio": ("light.luci_corridoio", "le luci del corridoio"),
        "presa": ("switch.sonoff_s60zbtpf", "la presa"), "channel 1": ("switch.ciabatta_interruttore", "Channel 1"), "channel 2": ("switch.ciabatta_interruttore_2", "Channel 2")}
ABITUDINI = ("camera", "salottino", "corridoio", "presa")      # mai la ciabatta: ci sta la stampante 3D
GIORNI = {"lun": "lunedì", "mar": "martedì", "mer": "mercoledì", "gio": "giovedì", "ven": "venerdì", "sab": "sabato", "dom": "domenica"}
INGLESE = dict(zip(GIORNI, ("mon", "tue", "wed", "thu", "fri", "sat", "sun")))
SEGRETO = re.compile(r"\b(password|passwd|parola d.ordine|pin|puk|iban|cvv|token|otp|codice (fiscale|segreto|di sicurezza|della|del|dell)|carta di credito)\b|\d(?:[ .-]?\d){7,}", re.I)
GIORNI_MIN, TOLLERANZA, FINESTRA = 5, 20, 10
def carica():
    d = json.loads(ARCHIVIO.read_text()) if ARCHIVIO.exists() else {}
    return {"righe": [], "rifiutate": [], "avvisate": [], **d}
def salva(d): t = ARCHIVIO.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False, indent=1)); t.replace(ARCHIVIO)
def piano(t): return re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFD", str(t).lower()).encode("ascii", "ignore").decode())
VUOTE = set("il lo la i gli le un una uno di a da in con su per tra fra che e o mi ti si ci del dello della dei delle al alla ai alle nel nella sul sulla ho hai ha sono sei quando quello quella mio mia tuo tua piu non automazione".split())
def parole(t): return {p for p in piano(t).split() if p not in VUOTE}
def simili(testo, l, nome=lambda x: x):
    """Voci che contengono più parole di testo: più di una se sono alla pari."""
    q = parole(testo); v = [(len(q & parole(nome(x))), x) for x in l]; m = max((n for n, _ in v), default=0)
    return [x for n, x in v if n == m] if m and m * 2 >= len(q) else []
# ---- stato visibile a Home Assistant ----
class Stato:
    def __init__(s): s.d, s.attesa, s.blocco, s.proposte = carica(), None, asyncio.Lock(), []
    def viva(s):
        if s.attesa and time.time() > s.attesa["fine"]: s.attesa = None
        return s.attesa
async def ha(s, m, p, dati=None):
    async with s.request(m, HA + "/api/" + p, headers=HH, json=dati, timeout=PER) as r:
        if r.status >= 400: raise RuntimeError(f"Home Assistant {r.status} su {p.split('?')[0]}")
        return await r.json()
async def pubblica(s, st):
    a = st.viva()
    await ha(s, "POST", "states/sensor.skynet_memoria", {"state": len(st.d["righe"]), "attributes": {"friendly_name": "Memoria di Skynet", "icon": "mdi:brain",
        "righe": st.d["righe"], "attesa": a["fine"] if a else 0}})
# ---- memoria ----
def ricorda(st, testo):
    t = re.sub(r"[\s{}%]+", " ", str(testo or "")).strip(" .,;:")          # niente graffe: il testo entra in un modello di Home Assistant
    t = re.sub(r"^(che|di)\s+", "", t, flags=re.I)
    if len(parole(t)) < 1 or len(t) < 4: return "Non ho capito cosa devo ricordare."
    if SEGRETO.search(t): return "Password, codici e numeri di carte non li ricordo: non è sicuro. Non ho salvato niente."
    if len(t) > LUNGA: return "È troppo lungo da ricordare. Dimmelo in una frase più breve."
    if any(piano(t).split() == piano(r).split() for r in st.d["righe"]): return "Questo lo sapevo già."
    if len(st.d["righe"]) >= MASSIMO: return f"Ho già {MASSIMO} cose in memoria. Dimmi prima cosa posso dimenticare."
    st.d["righe"].append(t); salva(st.d); return f"Lo ricorderò: {t}."
def dimentica(st, testo):
    if piano(testo).split() in (["tutto"], ["tutto", "quanto"]):
        if not st.d["righe"]: return "Non ho niente in memoria."
        attendi(st, "svuota"); return f"Cancello tutte le {len(st.d['righe'])} cose che ho imparato. Se sei sicuro di' conferma, altrimenti annulla."
    l = simili(testo, st.d["righe"])
    if not l: return "Non ho niente del genere in memoria."
    if len(l) > 1: return "Ho più cose simili: " + "; ".join(l[:3]) + ". Dimmi meglio quale."
    st.d["righe"].remove(l[0]); salva(st.d); return f"Dimenticato: {l[0]}."
def racconta(st):
    r = st.d["righe"]
    if not r: return "Per ora niente. Insegnami qualcosa dicendo: ricordati che, e poi la cosa."
    return ("So una cosa: " if len(r) == 1 else f"So {len(r)} cose" + (", ecco le ultime otto: " if len(r) > 8 else ": ")) + "; ".join(r[-8:]) + "."
# ---- automazioni ----
def attendi(st, tipo, **x): st.attesa = {"tipo": tipo, "fine": time.time() + SCADENZA, **x}
def leggi_ora(q):
    q = str(q or "").lower().strip()
    if "tramonto" in q: return "sunset"
    if "alba" in q: return "sunrise"
    if "mezzanotte" in q or "mezzogiorno" in q: return "00:00" if "mezzanotte" in q else "12:00"
    m = re.fullmatch(r"\D*?(\d{1,2})(?:\s*(?:[:.,]|e)\s*(\d{1,2}|mezza|un quarto))?(?::\d\d)?\s*(di sera|di pomeriggio|del pomeriggio|di notte|di mattina|del mattino)?", q)
    if not m: return None
    h, n = int(m[1]), {"mezza": 30, "un quarto": 15}.get(m[2]) if m[2] in ("mezza", "un quarto") else int(m[2] or 0)
    if m[3] and ("sera" in m[3] or "pomeriggio" in m[3]) and h < 12: h += 12
    return f"{h:02}:{n:02}" if h < 24 and n < 60 else None
def leggi_giorni(g):
    g = piano(" ".join(g) if isinstance(g, list) else g or "")
    if not g.strip() or re.search(r"\b(una volta|oggi|domani|stasera|stanotte|solo)\b", g): return []      # senza "ogni" vale una volta sola
    if re.search(r"\b(tutti|ogni giorno|sempre|ogni sera|ogni mattina)\b", g): return list(GIORNI)
    if re.search(r"\b(feriali|lavorativi|settimana)\b", g) and "fine" not in g: return list(GIORNI)[:5]
    if re.search(r"\b(weekend|week end|festivi|fine settimana)\b", g): return ["sab", "dom"]
    return [k for k in GIORNI if re.search(rf"\b{k}", g)] or None
async def prossima(s, ora):
    """Giorno della prossima volta, per le automazioni di una volta sola."""
    adesso = datetime.datetime.now()
    if ora.startswith("sun"):
        a = (await ha(s, "GET", "states/sun.sun"))["attributes"]["next_setting" if ora == "sunset" else "next_rising"]
        return datetime.datetime.fromisoformat(a).astimezone().date().isoformat()
    return (adesso + datetime.timedelta(days=ora <= adesso.strftime("%H:%M"))).date().isoformat()
def dici_giorni(g):
    return {7: "tutti i giorni"}.get(len(g)) or ("dal lunedì al venerdì" if g == list(GIORNI)[:5] else "nel fine settimana" if g == ["sab", "dom"] else "ogni " + ", ".join(GIORNI[x] for x in g))
def dici_ora(o): return {"sunset": "al tramonto", "sunrise": "all'alba", "00:00": "a mezzanotte"}.get(o) or "alle " + (str(int(o[:2])) + (f" e {int(o[3:])}" if o[3:] != "00" else ""))
def descrivi(x): return f"{'accendere' if x['stato'] == 'on' else 'spegnere'} {DISP[x['disp']][1]} {dici_ora(x['ora'])}, {dici_giorni(x['giorni']) if x['giorni'] else 'una volta sola, il ' + '/'.join(str(int(n)) for n in reversed(x['data'].split('-')[1:]))}"
def chiave(x): return f"{x['disp'].replace(' ', '')}_{x['stato']}_{x['ora'].replace(':', '')}_{'tutti' if len(x['giorni']) == 7 else ''.join(k[:2] for k in x['giorni']) or 'il' + x['data'].replace('-', '')}"
def config(x):
    quando = {"trigger": "sun", "event": x["ora"]} if x["ora"].startswith("sun") else {"trigger": "time", "at": x["ora"] + ":00"}
    return {"alias": "Voce: " + descrivi(x), "description": "Creata da Skynet su richiesta dell'utente, dopo la sua conferma.", "mode": "single", "triggers": [quando],
            "conditions": [] if len(x["giorni"]) == 7 else [{"condition": "template", "value_template": "{{ now().date()|string == '" + x["data"] + "' }}"}] if not x["giorni"] else [{"condition": "time", "weekday": [INGLESE[g] for g in x["giorni"]]}],
            "actions": [{"action": f"homeassistant.turn_{x['stato']}", "target": {"entity_id": DISP[x["disp"]][0]}}]}
async def esistenti(s):
    """Solo le automazioni create da qui: le altre della casa non si toccano."""
    return [{"id": a["attributes"]["id"], "nome": a["attributes"]["friendly_name"].removeprefix("Voce: ")} for a in await ha(s, "GET", "states")
            if a["entity_id"].startswith("automation.") and str(a["attributes"].get("id", "")).startswith("skynet_voce_")]
async def pulisci(s):
    """Toglie le automazioni di una volta sola il cui giorno è passato."""
    for a in await esistenti(s):
        m = re.search(r"_il(\d{8})$", a["id"])
        if m and m[1] < datetime.date.today().strftime("%Y%m%d"): await ha(s, "DELETE", "config/automation/config/" + a["id"])
def prepara(st, x, abitudine=False):
    attendi(st, "crea", x=x, abitudine=abitudine)
    avviso = " Attenzione: se in quel momento sta stampando, la stampa si interrompe." if x["disp"] == "stampante" and x["stato"] == "off" else ""
    return f"Non ho ancora creato niente. L'automazione sarebbe: {descrivi(x)}.{avviso} Se va bene di' conferma, altrimenti annulla."
async def automazione(s, st, ev):
    op = str(ev.get("operazione") or ""); await pulisci(s)
    if op == "elenco":
        l = await esistenti(s)
        return "Non ho ancora automazioni create a voce." if not l else ("Ne ho una: " if len(l) == 1 else f"Ne ho {len(l)}: ") + "; ".join(a["nome"] for a in l) + "."
    if op == "elimina":
        t = " ".join(str(ev.get(k) or "") for k in ("testo", "dispositivo")); l = await esistenti(s)
        v = l if len(l) == 1 and not parole(t) else simili(t, l, lambda a: a["nome"])
        if not v: return "Non trovo un'automazione così tra quelle create a voce."
        if len(v) > 1: return "Ne trovo più di una: " + "; ".join(a["nome"] for a in v[:4]) + ". Dimmi meglio quale."
        attendi(st, "elimina", a=v[0]); return f"Elimino l'automazione: {v[0]['nome']}. Se va bene di' conferma, altrimenti annulla."
    if op != "crea": return "Non ho fatto nulla: operazione deve essere crea, elenco oppure elimina."
    disp, stato = str(ev.get("dispositivo") or "").lower(), {"on": "on", "off": "off", "true": "on", "false": "off"}.get(str(ev.get("stato")).lower())
    if disp not in DISP: return "Non ho capito quale dispositivo. Posso automatizzare: " + ", ".join(v[1] for v in DISP.values()) + "."
    if not stato: return "Devo accendere o spegnere?"
    ora = leggi_ora(ev.get("quando"))
    if not ora: return "A che ora?"
    giorni = leggi_giorni(ev.get("giorni"))
    if giorni is None: return "Non ho capito in quali giorni."
    x = {"disp": disp, "stato": stato, "ora": ora, "giorni": giorni, "data": "" if giorni else await prossima(s, ora)}
    if re.search(r"\bdomani\b", piano(ev.get("giorni"))): x["data"] = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    if any(a["id"] == "skynet_voce_" + chiave(x) for a in await esistenti(s)): return "Questa automazione c'è già."
    return prepara(st, x)
async def decidi(s, st, fase):
    a, st.attesa = st.viva(), None
    if not a: return "Non c'è niente da confermare."
    if fase != "conferma":
        if a.get("abitudine"): st.d["rifiutate"].append(chiave_ab(a["x"])); salva(st.d); return "Va bene, non te la propongo più."
        return "Annullato, non ho cambiato niente."
    if a["tipo"] == "svuota": st.d["righe"] = []; salva(st.d); return "Ho dimenticato tutto."
    if a["tipo"] == "elimina": await ha(s, "DELETE", "config/automation/config/" + a["a"]["id"]); return "Eliminata."
    i = "skynet_voce_" + chiave(a["x"]); await ha(s, "POST", "config/automation/config/" + i, config(a["x"]))
    for _ in range(10):                                                    # si dichiara fatto solo se Home Assistant la conosce davvero
        await asyncio.sleep(.4)
        if any(e["id"] == i for e in await esistenti(s)): return f"Fatto: {descrivi(a['x'])}."
    return "L'ho mandata a Home Assistant, ma non la vedo ancora attiva. Controlla tra poco."
# ---- abitudini ----
def chiave_ab(x): return f"{x['disp']}_{x['stato']}_{int(x['ora'][:2]) // 3}"
def trova(cambi):
    """cambi: [(disp, stato, datetime)]. Stesso gesto, in almeno 5 giorni diversi, entro 20 minuti."""
    out = []
    for d, v in sorted({(c[0], c[1]) for c in cambi}):
        l = [(t.date(), t.hour * 60 + t.minute) for a, b, t in cambi if (a, b) == (d, v)]; meglio = []
        for _, c in l:
            g = {}
            for giorno, m in l:
                if abs(m - c) <= TOLLERANZA and (giorno not in g or abs(m - c) < abs(g[giorno] - c)): g[giorno] = m
            if len(g) > len(meglio): meglio = g
        if len(meglio) < GIORNI_MIN: continue
        m = round(statistics.median(meglio.values()) / 5) * 5 % 1440; gs = {x.weekday() for x in meglio}
        out.append({"disp": d, "stato": v, "ora": f"{m // 60:02}:{m % 60:02}", "giorni": list(GIORNI)[:5] if max(gs) < 5 else list(GIORNI), "volte": len(meglio)})
    return out
async def cerca_abitudini(s, st):
    ora = datetime.datetime.now().astimezone(); da = ora - datetime.timedelta(days=FINESTRA); q = lambda t: t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = await ha(s, "GET", f"history/period/{q(da)}?end_time={q(ora)}&minimal_response&no_attributes&filter_entity_id=" + ",".join(DISP[d][0] for d in ABITUDINI))
    chi, cambi = {DISP[d][0]: d for d in ABITUDINI}, []
    for l in r:
        prima = None
        for c in l:
            if c["state"] in ("on", "off") and prima in ("on", "off") and c["state"] != prima: cambi.append((chi[l[0]["entity_id"]], c["state"], datetime.datetime.fromisoformat(c["last_changed"]).astimezone()))
            prima = c["state"]                                             # un ritorno da "non disponibile" non è un gesto
    nomi = [a["id"].split("_") for a in await esistenti(s)]
    st.proposte = [x for x in trova(cambi) if chiave_ab(x) not in st.d["rifiutate"] and not any(n[2:4] == [x["disp"], x["stato"]] for n in nomi)]
    return len(cambi)
def proponi(st):
    if not st.proposte: return "Per ora non ho notato abitudini precise. Mi servono almeno cinque giorni con lo stesso gesto alla stessa ora."
    x = st.proposte[0]; return f"Ho notato che in {x['volte']} degli ultimi {FINESTRA} giorni ti è capitato di {descrivi({**x, 'giorni': list(GIORNI)}).rsplit(',', 1)[0]} circa. " + prepara(st, {k: x[k] for k in ("disp", "stato", "ora", "giorni")}, True)
async def ogni_giorno(s, st):
    """Una sola notifica sul telefono per ogni abitudine nuova, alle 18. Mai annunci a voce."""
    while True:
        ora = datetime.datetime.now(); alle = ora.replace(hour=18, minute=0, second=0, microsecond=0)
        await asyncio.sleep(((alle if alle > ora else alle + datetime.timedelta(days=1)) - ora).total_seconds())
        try:
            await pulisci(s); await cerca_abitudini(s, st); nuove = [x for x in st.proposte if chiave_ab(x) not in st.d["avvisate"]]
            if nuove:
                await ha(s, "POST", "services/" + TELEFONO, {"title": "Skynet ha notato un'abitudine", "message": f"Potrei {descrivi(nuove[0])}. Se ti interessa chiedimi: che abitudini hai notato.", "data": {"tag": "skynet_abitudini"}})
                st.d["avvisate"].append(chiave_ab(nuove[0])); salva(st.d)
        except Exception as e: print("abitudini:", type(e).__name__, str(e)[:120], flush=True)
# ---- servizio ----
async def rispondi(s, st, ev):
    az, testo = str(ev.get("azione")), ev.get("testo") or ""
    try:
        async with st.blocco:
            if az == "aggiungi": m = ricorda(st, testo)
            elif az == "dimentica": m = dimentica(st, testo)
            elif az == "elenco": m = racconta(st)
            elif az == "automazione": m = await automazione(s, st, ev)
            elif az == "abitudini": await cerca_abitudini(s, st); m = proponi(st)
            elif az in ("conferma", "annulla"): m = await decidi(s, st, az)
            else: m = "Non ho fatto nulla: azione deve essere aggiungi, elenco oppure dimentica."
            await pubblica(s, st)
    except Exception as e: print(az, type(e).__name__, str(e)[:160], flush=True); m = "Non ci sono riuscita: Home Assistant non ha accettato la richiesta."
    await asyncio.sleep(.15)                                               # lascia partire l'attesa dello script
    await ha(s, "POST", "events/skynet_impara_risposta", {"id": ev.get("id"), "testo": m})
async def main():
    st = Stato()
    async with ClientSession() as s:
        giro = asyncio.create_task(ogni_giorno(s, st)); lavori = set()
        while True:
            try:
                async with s.ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30, timeout=10) as w:
                    await w.receive_json(); await w.send_json({"type": "auth", "access_token": HH["Authorization"][7:]})
                    if (await w.receive_json())["type"] != "auth_ok": raise RuntimeError("token rifiutato")
                    for i, e in ((1, "skynet_impara"), (2, "skynet_pc_file"), (3, "homeassistant_started")): await w.send_json({"id": i, "type": "subscribe_events", "event_type": e})
                    await pubblica(s, st); print("collegato", flush=True)
                    while True:
                        try: m = await w.receive(timeout=60)
                        except asyncio.TimeoutError: await pubblica(s, st); continue
                        if m.type != WSMsgType.TEXT: break
                        j = json.loads(m.data)
                        if j["type"] == "result" and not j["success"]: raise RuntimeError("iscrizione rifiutata")
                        if j["type"] != "event": continue
                        ev = j["event"]["data"]
                        if j["id"] == 1: t = asyncio.create_task(rispondi(s, st, ev)); lavori.add(t); t.add_done_callback(lavori.discard)
                        elif j["id"] == 3 or ev.get("fase") not in ("conferma", "annulla", "avanti", "basta"):   # un piano nuovo sul PC: la prossima conferma è per quello
                            if j["id"] == 2: st.attesa = None
                            await pubblica(s, st)
            except Exception as e: print("home assistant:", type(e).__name__, str(e)[:120], flush=True)
            await asyncio.sleep(5)
if __name__ == "__main__":
    HH = {"Authorization": "Bearer " + (pathlib.Path.home() / "skynet-chiosco/schermo/token").read_text().strip()}
    asyncio.run(main())
