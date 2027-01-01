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
    return {"righe": [], "rifiutate": [], "avvisate": [], "nomi": {}, "aggiunte": [], **d}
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
        "righe": st.d["righe"], "attesa": a["fine"] if a else 0, "nomi": {**st.d["nomi"], **{DISP[k][0]: n for k, n in st.d["nomi"].items()}}}})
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
# ---- nomi dei dispositivi ----
NOMI = {}                                        # scelti dall'utente: chiave di DISP -> nome; quelli originali continuano a valere
CIFRE = dict(zip("uno due tre quattro cinque sei sette otto nove dieci".split(), "1 2 3 4 5 6 7 8 9 10".split()))
A_CIFRE = {**CIFRE, **dict(zip("un una one two three four five".split(), "1 1 1 2 3 4 5".split()))}
VIETATI = {"tutto", "tutte", "tutti", "luci", "luce", "prese", "musica", "volume", "pc", "computer", "schermo", "telecamera", "skynet"}
def detto(k): return NOMI.get(k) or DISP[k][1]
def norma(t): return " ".join(A_CIFRE.get(p, p) for p in piano(t).split() if p not in ("il", "lo", "la", "le", "i", "gli", "l", "di", "del", "della"))
def bello(t):
    t = re.sub(r"\s+", " ", re.sub(r"[^\w' ]", " ", str(t or "")).replace("_", " ")).strip(); p = t.split()
    if len(p) > 1 and p[-1].lower() in CIFRE: p[-1] = CIFRE[p[-1].lower()]
    t = " ".join(p); return t[:1].upper() + t[1:]
def varianti(n):
    n = n.lower(); v = {n}
    for parola, cifra in CIFRE.items(): v |= {re.sub(rf"\b{cifra}\b", parola, n)}
    return sorted(v)
def frasi_nuove(t, nome):
    """Le stesse frasi di un comando, con il nome scelto dall'utente."""
    verbi = sorted({c.split()[0] for c in t["command"]}); code = (" al {n}", " a {n}") if t["id"].startswith("perc|") else ("",)
    if t["id"].startswith("perc|") and not any("{n}" in c for c in t["command"]): return []
    return [f"{v} {a}{n}{c}" for v in verbi for n in varianti(nome) for a in ("", "il ", "lo ", "la ", "le ") + (("l'",) if n[0] in "aeiou" else ()) for c in code]
def chi_e(cfg, testo):
    q = norma(testo); noti = {k: {norma(k), norma(DISP[k][1]), norma(NOMI.get(k, k))} for k in DISP}
    for t in cfg["triggers"]:
        s, _, k = t["id"].partition("|")
        if s == "on" and k in noti: noti[k] |= {norma(c.split(" ", 1)[1]) for c in t["command"] if " " in c}
    return next((k for k, v in noti.items() if q and q in v), None)
VOCE_ACCENDI = "config/automation/config/skynet_accendi_voce"
async def registro(s, comandi):
    async with s.ws_connect(HA.replace("http", "ws") + "/api/websocket", timeout=10, max_msg_size=0) as w:
        await w.receive_json(); await w.send_json({"type": "auth", "access_token": HH["Authorization"][7:]}); await w.receive_json(); out = []
        for i, c in enumerate(comandi, 1):
            await w.send_json({"id": i, **c}); r = await w.receive_json(timeout=10)
            if not r.get("success"): raise RuntimeError("registro: " + str(r.get("error"))[:100])
            out.append(r["result"])
        return out
async def applica_nomi(s, st):
    """Riporta i nomi scelti su schermata, frasi e istruzioni dei comandi. Si può ripetere: non duplica niente."""
    if not NOMI and not st.d["aggiunte"]: return
    cfg = await ha(s, "GET", VOCE_ACCENDI); vecchie = set(st.d["aggiunte"]); aggiunte = []
    for t in cfg["triggers"]:
        t["command"] = [c for c in t["command"] if c not in vecchie]; k = t["id"].partition("|")[2]
        if k in NOMI: n = [c for c in frasi_nuove(t, NOMI[k]) if c not in t["command"]]; t["command"] += n; aggiunte += n
    await ha(s, "POST", VOCE_ACCENDI, {k: v for k, v in cfg.items() if k != "id"}); st.d["aggiunte"] = aggiunte; salva(st.d)
    for p in ("skynet_accendi", "skynet_automazione", "skynet_rinomina"):
        x = await ha(s, "GET", "config/script/config/" + p); f = x["fields"]["dispositivo"]; f["description"] = f["description"].split(" Nomi scelti dall'utente:")[0] + (" Nomi scelti dall'utente: " + "; ".join(f'"{n}" = {k}' for k, n in NOMI.items()) + "." if NOMI else "")
        await ha(s, "POST", "config/script/config/" + p, x)
    x = await ha(s, "GET", "config/script/config/skynet_scenario")
    for k in DISP:
        f = x["fields"][k.replace(" ", "_")]; f["description"] = f["description"].split(" L'utente")[0] + (f' L\'utente lo chiama "{NOMI[k]}".' if k in NOMI else "")
    await ha(s, "POST", "config/script/config/skynet_scenario", x)
    reg = (await registro(s, [{"type": "config/entity_registry/list"}]))[0]; di = {e["entity_id"]: e.get("device_id") for e in reg}
    await registro(s, [{"type": "config/device_registry/update", "device_id": di[DISP[k][0]], "name_by_user": n} if di.get(DISP[k][0]) else {"type": "config/entity_registry/update", "entity_id": DISP[k][0], "name": n} for k, n in NOMI.items()])
async def riaddestra():
    """Il riconoscimento vocale del Raspberry impara le frasi nuove solo ripartendo: aspetta che la risposta a voce sia finita."""
    await asyncio.sleep(12); p = await asyncio.create_subprocess_exec("sudo", "-n", "docker", "restart", "jarvis-speech-to-phrase", stdout=asyncio.subprocess.DEVNULL); print("riaddestro le frasi:", await p.wait(), flush=True)
async def rinomina(s, st, testo, nome):
    cfg = await ha(s, "GET", VOCE_ACCENDI); coppie = [(testo, nome)]; m = re.fullmatch(r"(.+?),? e (?:anche )?(.+?) (?:in|a) (.+)", str(nome), re.I)      # "channel uno in ciabatta uno e channel due in ciabatta due"
    if m and chi_e(cfg, m[2]): coppie = [(testo, m[1]), (m[2], m[3])]
    fatti = {}
    for a, b in coppie:
        k, n = chi_e(cfg, a), bello(b)
        if not k: return f"Non conosco un dispositivo che si chiama {str(a).strip() or 'così'}. Posso rinominare: " + ", ".join(detto(x) for x in DISP) + "."
        if not 2 <= len(n) <= 30 or len(n.split()) > 4 or norma(n) in VIETATI or not re.search(r"[a-z]", piano(n)): return "Questo nome non va bene. Dimmene uno breve, di poche parole."
        altro = chi_e(cfg, n) or next((x for x, y in fatti.items() if norma(y) == norma(n)), None)
        if altro and altro != k: return f"Il nome {n} indica già {detto(altro)}. Scegline un altro."
        fatti[k] = n
    prima, vecchi = {k: detto(k) for k in fatti}, dict(NOMI); NOMI.update(fatti)
    try: await applica_nomi(s, st)
    except Exception: NOMI.clear(); NOMI.update(vecchi); raise
    st.d["nomi"] = dict(NOMI); salva(st.d); asyncio.create_task(riaddestra())
    return "Fatto: " + ", ".join(f"{prima[k]} adesso si chiama {n}" for k, n in fatti.items()) + "."
# ---- scenari ----
VOCE_SCENARI = "config/automation/config/skynet_scenari_voce"
def sigla(n): return re.sub(r"[^a-z0-9]", "", piano(n))
def uguale(l, nome): return next((x for x in l if sigla(x["nome"]) == sigla(nome)), None)
def pulisci_nome(t): return bello(re.sub(r"^\s*((lo|la|uno|una|il)\s+)?(scenario|scena|modalit[aà])\s+", "", str(t or ""), flags=re.I))
async def scenari(s):
    """Solo gli scenari creati da qui."""
    return [{"id": a["attributes"]["id"], "nome": a["attributes"]["friendly_name"], "entita": a["entity_id"], "tocca": a["attributes"].get("entity_id", [])} for a in await ha(s, "GET", "states")
            if a["entity_id"].startswith("scene.") and str(a["attributes"].get("id", "")).startswith("skynet_scena_")]
def leggi_stati(stati):
    """{dispositivo: on, off o percentuale} -> stati validi; una stringa è l'errore da dire."""
    out = {}
    for k, v in (stati if isinstance(stati, dict) else {}).items():
        k, v = str(k).lower().replace("_", " "), str(v if v is not None else "").lower().strip()
        if not v or v == "none": continue
        if k not in DISP: return "Non ho capito quali dispositivi usare."
        v = {"true": "on", "false": "off", "acceso": "on", "accesa": "on", "accese": "on", "spento": "off", "spenta": "off", "spente": "off"}.get(v, v)
        m = re.fullmatch(r"(\d{1,3})\s*(%|per ?cento)?", v)
        if m and DISP[k][0].startswith("light.") and int(m[1]) <= 100: v = int(m[1]) or "off"
        elif v not in ("on", "off"): return f"Per {detto(k)} posso solo accendere o spegnere." if not DISP[k][0].startswith("light.") else f"Non ho capito come mettere {detto(k)}."
        out[k] = v
    return out
def dici_stati(x): return ", ".join(f"{detto(k)} al {v} per cento" if isinstance(v, int) else f"{'accendere' if v == 'on' else 'spegnere'} {detto(k)}" for k, v in x.items())
def entita(x): return {DISP[k][0]: {"state": "off"} if v == "off" else {"state": "on", **({"brightness": max(1, round(v * 2.55))} if isinstance(v, int) else {})} for k, v in x.items()}
def spegne_stampante(x): return x.get("stampante") == "off"
def frasi_scenario(n): return [f"{v}{n.lower()}" for v in ("attiva scenario ", "attiva lo scenario ", "scenario ", "attiva modalità ", "modalità ")]
async def frasi_scenari(s):
    """Frasi fisse, così gli scenari si attivano anche con il PC e il server spenti."""
    l = await scenari(s)
    if not l:
        try: await ha(s, "DELETE", VOCE_SCENARI)
        except RuntimeError: pass
    else: await ha(s, "POST", VOCE_SCENARI, {"alias": "Skynet scenari a voce", "description": "Creata da Skynet: si aggiorna da sola quando gli scenari cambiano.", "mode": "queued", "conditions": [],
        "triggers": [{"trigger": "conversation", "id": x["nome"], "command": frasi_scenario(x["nome"])} for x in l],
        "actions": [{"action": "script.skynet_impara_decidi", "data": {"fase": "scenario", "operazione": "attiva", "testo": "{{ trigger.id }}", "nome": ""}, "response_variable": "r"}, {"set_conversation_response": "{{ r.risultato|default('Non ci sono riuscita.') }}"}]})
    asyncio.create_task(riaddestra())
async def scenario(s, st, ev):
    op, nome = str(ev.get("operazione") or ""), pulisci_nome(ev.get("testo")); l = await scenari(s)
    if not op and leggi_stati(ev.get("stati")): op = "crea"
    if op == "elenco": return "Non ci sono ancora scenari. Dimmi per esempio: crea lo scenario cinema con il corridoio al 20 per cento e la camera spenta." if not l else ("C'è uno scenario: " if len(l) == 1 else f"Ci sono {len(l)} scenari: ") + ", ".join(x["nome"] for x in l) + "."
    if op not in ("crea", "attiva", "elimina"): return "Non ho fatto nulla: operazione deve essere crea, attiva, elenco oppure elimina."
    if op == "crea":
        if not 2 <= len(nome) <= 30 or len(nome.split()) > 4 or not sigla(nome): return "Come lo chiamo? Dimmi un nome breve."
        x = leggi_stati(ev.get("stati"))
        if isinstance(x, str): return x
        if not x: return "Cosa deve accendere o spegnere questo scenario?"
        c = uguale(l, nome); attendi(st, "scenario", nome=nome, x=x)
        return f"Non ho ancora creato niente. {'Sostituirei lo scenario' if c else 'Lo scenario sarebbe'} {nome}: {dici_stati(x)}." + (" Attenzione: se sta stampando, la stampa si interrompe." if spegne_stampante(x) else "") + " Se va bene di' conferma, altrimenti annulla."
    c = uguale(l, nome); v = [c] if c else simili(nome, l, lambda x: x["nome"])
    if not v: return "Non trovo questo scenario." + (" Ci sono: " + ", ".join(x["nome"] for x in l) + "." if l else " Non ce ne sono ancora.")
    if len(v) > 1: return "Ne trovo più di uno: " + ", ".join(x["nome"] for x in v[:4]) + ". Dimmi meglio quale."
    if op == "attiva": await ha(s, "POST", "services/scene/turn_on", {"entity_id": v[0]["entita"]}); return f"Scenario {v[0]['nome']} attivato."
    usa = [a["nome"] for a in await esistenti(s) if a["id"].startswith(f"skynet_voce_scenario{sigla(v[0]['nome'])}_")]
    if usa: return f"Lo usa un'automazione: {usa[0]}. Elimina prima quella."
    attendi(st, "scenario elimina", a=v[0]); return f"Elimino lo scenario {v[0]['nome']}. Se va bene di' conferma, altrimenti annulla."
async def decidi_scenario(s, a):
    if a["tipo"] == "scenario elimina": await ha(s, "DELETE", "config/scene/config/" + a["a"]["id"]); await asyncio.sleep(1); await frasi_scenari(s); return "Scenario eliminato."
    i = "skynet_scena_" + sigla(a["nome"]); await ha(s, "POST", "config/scene/config/" + i, {"name": a["nome"], "icon": "mdi:creation", "entities": entita(a["x"])})
    for _ in range(10):
        await asyncio.sleep(.4); e = next((x for x in await scenari(s) if x["id"] == i), None)
        if e and set(e["tocca"]) == set(entita(a["x"])): await frasi_scenari(s); return f"Fatto. Per usarlo di': attiva scenario {a['nome']}."
    return "L'ho mandato a Home Assistant, ma non lo vedo ancora. Controlla tra poco."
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
def gesto(x): return f"attivare lo scenario {x['scena']['nome']}" if x["disp"] == "scenario" else f"{'accendere' if x['stato'] == 'on' else 'spegnere'} {detto(x['disp'])}"
def descrivi(x): return f"{gesto(x)} {dici_ora(x['ora'])}, {dici_giorni(x['giorni']) if x['giorni'] else 'una volta sola, il ' + '/'.join(str(int(n)) for n in reversed(x['data'].split('-')[1:]))}"
def chiave(x): return f"{x['disp'].replace(' ', '') + (sigla(x['scena']['nome']) if x['disp'] == 'scenario' else '')}_{x['stato']}_{x['ora'].replace(':', '')}_{'tutti' if len(x['giorni']) == 7 else ''.join(k[:2] for k in x['giorni']) or 'il' + x['data'].replace('-', '')}"
def config(x):
    quando = {"trigger": "sun", "event": x["ora"]} if x["ora"].startswith("sun") else {"trigger": "time", "at": x["ora"] + ":00"}
    return {"alias": "Voce: " + descrivi(x), "description": "Creata da Skynet su richiesta dell'utente, dopo la sua conferma.", "mode": "single", "triggers": [quando],
            "conditions": [] if len(x["giorni"]) == 7 else [{"condition": "template", "value_template": "{{ now().date()|string == '" + x["data"] + "' }}"}] if not x["giorni"] else [{"condition": "time", "weekday": [INGLESE[g] for g in x["giorni"]]}],
            "actions": [{"action": "scene.turn_on", "target": {"entity_id": x["scena"]["entita"]}} if x["disp"] == "scenario" else {"action": f"homeassistant.turn_{x['stato']}", "target": {"entity_id": DISP[x["disp"]][0]}}]}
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
    avviso = " Attenzione: se in quel momento sta stampando, la stampa si interrompe." if x["disp"] == "stampante" and x["stato"] == "off" or x["disp"] == "scenario" and DISP["stampante"][0] in x["scena"]["tocca"] else ""
    return f"Non ho ancora creato niente. L'automazione sarebbe: {descrivi(x)}.{avviso} Se va bene di' conferma, altrimenti annulla."
async def automazione(s, st, ev):
    op = str(ev.get("operazione") or ""); await pulisci(s)
    if not op and ev.get("dispositivo") and ev.get("stato"): op = "crea"          # il modello del PC spesso lo dimentica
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
    scena = None
    if disp == "scenario":
        l, stato = await scenari(s), "on"; scena = uguale(l, pulisci_nome(ev.get("testo")))
        if not scena: return "Non trovo questo scenario." + (" Ci sono: " + ", ".join(x["nome"] for x in l) + "." if l else " Prima va creato.")
    elif disp not in DISP: return "Non ho capito quale dispositivo. Posso automatizzare: " + ", ".join(detto(k) for k in DISP) + "."
    if not stato: return "Devo accendere o spegnere?"
    ora = leggi_ora(ev.get("quando"))
    if not ora: return "A che ora?"
    giorni = leggi_giorni(ev.get("giorni"))
    if giorni is None: return "Non ho capito in quali giorni."
    x = {"disp": disp, "stato": stato, "ora": ora, "giorni": giorni, "data": "" if giorni else await prossima(s, ora), "scena": scena}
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
    if a["tipo"].startswith("scenario"): return await decidi_scenario(s, a)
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
            elif az == "scenario": m = await scenario(s, st, ev)
            elif az == "abitudini": await cerca_abitudini(s, st); m = proponi(st)
            elif az == "rinomina": m = await rinomina(s, st, testo, ev.get("nome"))
            elif az == "nomi": await applica_nomi(s, st); m = "Nomi riapplicati."
            elif az in ("conferma", "annulla"): m = await decidi(s, st, az)
            else: m = "Non ho fatto nulla: azione deve essere aggiungi, elenco oppure dimentica."
            await pubblica(s, st)
    except Exception as e: print(az, type(e).__name__, str(e)[:160], flush=True); m = "Non ci sono riuscita: Home Assistant non ha accettato la richiesta."
    await asyncio.sleep(.15)                                               # lascia partire l'attesa dello script
    await ha(s, "POST", "events/skynet_impara_risposta", {"id": ev.get("id"), "testo": m})
async def main():
    st = Stato(); NOMI.update({k: n for k, n in st.d["nomi"].items() if k in DISP})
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
