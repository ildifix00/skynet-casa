"""Cervello e orecchio di riserva quando il PC è spento: riceve le richieste come se fosse Ollama e le gira a Groq. Solo su 127.0.0.1.
Per cambiare servizio basta modificare BASE e i nomi dei modelli: serve un'API compatibile con OpenAI."""
import asyncio, json, os, pathlib, re, time
from datetime import datetime, timezone
from aiohttp import ClientError, ClientSession, ClientTimeout, FormData, web
D = pathlib.Path(__file__).parent
BASE = os.environ.get("NUVOLA_BASE", "https://api.groq.com/openai/v1")
MODELLI = os.environ.get("NUVOLA_MODELLI", "openai/gpt-oss-120b,openai/gpt-oss-20b").split(",")      # ognuno ha il suo limite gratuito: finito il primo si usa il secondo
UDITO = os.environ.get("NUVOLA_UDITO", "whisper-large-v3-turbo,whisper-large-v3").split(",")
CHIAVE = pathlib.Path(os.environ.get("NUVOLA_CHIAVE", D / "chiave-groq"))
HA, TOKEN = os.environ.get("SKYNET_HA", "http://127.0.0.1:8123"), pathlib.Path(os.environ.get("NUVOLA_TOKEN", D.parent / "schermo/token"))
NOME, RISERVA = "skynet-nuvola", "Scainet"
MASSIMO = 6500                                       # il piano gratuito conta i token al minuto (circa 8000): richieste più lunghe verrebbero rifiutate
# Restano in casa: memoria e messaggi privati. Con il PC spento i comandi del PC non servono. Le luci passano solo da skynet_accendi (vedi installa-accendi.js).
VIETATI = {"skynet_memoria", "skynet_leggi_notifiche", "skynet_cancella_notifiche", "skynet_riepilogo", "skynet_comanda_pc", "skynet_guarda_schermo", "skynet_file_pc", "skynet_aiuto_schermo", "HassTurnOn", "HassTurnOff", "schedule_command", "broadcast"}
def permesso(nome): return nome.split("__")[-1] not in VIETATI          # Home Assistant scrive "script__skynet_memoria"
PAROLE = "Skynet, accendi, spegni, luce camera, salottino, corridoio, presa, stampante, promemoria, sveglia, conferma, annulla."
DIRETTI = {"skynet_accendi", "skynet_automazione", "skynet_buonanotte", "skynet_luna", "skynet_strada", "skynet_locale"}      # la risposta è già una frase: leggerla subito dimezza le richieste
PAUSA = {}                                           # modello -> momento in cui si può riprovare
class Rifiuto(Exception): pass
def chiave():
    try: return CHIAVE.read_text().strip()
    except OSError: return ""
def liberi(nomi): return [m for m in nomi if PAUSA.get(m, 0) <= time.monotonic()]
def attesa(h):
    """Secondi da aspettare dopo un rifiuto per limite raggiunto."""
    try: return min(max(float(h.get("retry-after", 60)), 1), 86400)
    except ValueError: return 60
async def manda(app, modello, percorso, secondi, **corpo):
    """Una richiesta a Groq. Nel registro finiscono solo modello e codice d'errore, mai le frasi."""
    try:
        async with app["s"].post(BASE + percorso, headers={"Authorization": "Bearer " + chiave()}, timeout=ClientTimeout(total=secondi), **corpo) as r:
            if r.status == 200: return await r.json()
            if r.status == 429: PAUSA[modello] = time.monotonic() + attesa(r.headers)
            elif r.status in (401, 403, 404): PAUSA[modello] = time.monotonic() + 600          # chiave sbagliata o modello ritirato
            raise Rifiuto(f"HTTP {r.status}")
    except (ClientError, asyncio.TimeoutError, ValueError) as e:
        PAUSA[modello] = time.monotonic() + 20; raise Rifiuto(type(e).__name__)
def peso(x): return len(json.dumps(x, ensure_ascii=False)) / 3.2
def traduci(d):
    """Da Ollama a OpenAI: le chiamate agli strumenti hanno bisogno di un identificativo."""
    ms, attesi, n = [], [], 0
    for m in d.get("messages", []):
        ruolo, testo = m.get("role"), m.get("content") or ""
        if ruolo == "tool":                           # senza la sua chiamata (storia accorciata) Groq rifiuterebbe tutto
            if attesi: ms.append({"role": "tool", "tool_call_id": attesi.pop(0), "content": testo[:3000]})
        elif m.get("tool_calls"):
            cc = []
            for c in m["tool_calls"]:
                n += 1; f = c["function"]; cc.append({"id": f"c{n}", "type": "function", "function": {"name": f["name"], "arguments": json.dumps(f.get("arguments") or {}, ensure_ascii=False)}})
            attesi = [c["id"] for c in cc]; ms.append({"role": "assistant", "content": testo or None, "tool_calls": cc})
        elif ruolo == "system": ms.append({"role": ruolo, "content": "\n".join(x for x in testo.split("\n") if "intent__" not in x and "HassTurnO" not in x)})      # istruzioni su strumenti tolti
        else: ms.append({"role": ruolo, "content": testo})
    st = [t for t in d.get("tools") or [] if permesso(t["function"]["name"])]
    primo = 1 if ms and ms[0]["role"] == "system" else 0
    while peso([ms, st]) > MASSIMO:                   # via gli scambi più vecchi, mai l'ultima domanda
        utenti = [i for i, m in enumerate(ms) if m["role"] == "user"]
        if len(utenti) < 2: break
        ms = ms[:primo] + ms[utenti[1]:]
    if peso([ms, st]) > MASSIMO: st = [{"type": "function", "function": {**t["function"], "description": (t["function"].get("description") or "")[:160]}} for t in st]
    return ms, st
def leggibile(t): return re.sub(r"[*#`]|【.*?】", "", t or "").strip()
def frase(testo):
    """La frase pronta dentro la risposta di uno strumento, oppure niente."""
    try: j = json.loads(testo or "")
    except ValueError: return ""
    while isinstance(j, dict) and "risultato" not in j: j = j.get("data") or j.get("result")      # Home Assistant: {"data": {"result": {...}}}
    x = j.get("risultato") if isinstance(j, dict) else None; return x.strip() if isinstance(x, str) else ""
def gia_pronta(ms):
    """Una richiesta sola, uno strumento solo con la frase pronta: non serve chiedere di nuovo a Groq."""
    if len(ms) < 3 or ms[-1].get("role") != "tool" or len(ms[-2].get("tool_calls") or []) != 1 or ms[-3].get("role") != "user": return ""
    if ms[-2]["tool_calls"][0]["function"]["name"].split("__")[-1] not in DIRETTI or re.search(r"\b(e|ed|poi|dopo|anche)\b|,", ms[-3].get("content") or "", re.I): return ""
    return frase(ms[-1].get("content"))
async def gemini(app, d):
    """Se Groq non può rispondere: l'assistente di riserva di Home Assistant, oppure il risultato dello strumento appena usato."""
    ultimo = d["messages"][-1]
    if ultimo.get("role") == "tool":                 # l'azione è già stata fatta: non va ripetuta
        return frase(ultimo.get("content")) or "In questo momento non riesco a completare la risposta. Riprova tra poco."
    try:
        h = {"Authorization": "Bearer " + TOKEN.read_text().strip()}
        if not app.get("agente"):
            async with app["s"].ws_connect(HA.replace("http", "ws", 1) + "/api/websocket", timeout=5) as w:
                await w.receive_json(); await w.send_json({"type": "auth", "access_token": h["Authorization"][7:]}); await w.receive_json()
                await w.send_json({"id": 1, "type": "assist_pipeline/pipeline/list"})
                app["agente"] = next(p["conversation_engine"] for p in (await w.receive_json())["result"]["pipelines"] if p["name"] == RISERVA)
        async with app["s"].post(HA + "/api/conversation/process", headers=h, json={"text": ultimo.get("content") or "", "language": "it", "agent_id": app["agente"]}, timeout=ClientTimeout(total=15)) as r:
            r.raise_for_status(); print("risponde la riserva", flush=True); return (await r.json())["response"]["speech"]["plain"]["speech"]
    except Exception as e: print("riserva:", type(e).__name__, flush=True)
    return "In questo momento non riesco a rispondere. Riprova tra poco."
async def pensa(app, d):
    if t := gia_pronta(d["messages"]): return t, []
    ms, st = traduci(d)
    for m in liberi(MODELLI) if chiave() else []:
        c = {"model": m, "messages": ms, "temperature": .2, "max_completion_tokens": 700}
        if st: c["tools"] = st
        if "gpt-oss" in m: c |= {"reasoning_effort": "low", "include_reasoning": False}
        t = time.monotonic()
        try:
            r = (await manda(app, m, "/chat/completions", 12, json=c))["choices"][0]["message"]; permessi = {x["function"]["name"] for x in st}
            cc = [{"function": {"name": x["function"]["name"], "arguments": json.loads(x["function"].get("arguments") or "{}") or {}}} for x in r.get("tool_calls") or [] if x["function"]["name"] in permessi]
            testo = leggibile(r.get("content"))
            if cc or testo: print("risponde", m, round(time.monotonic() - t, 2), "s", flush=True); return testo, cc
            print(m, "risposta vuota", flush=True)
        except (Rifiuto, KeyError, IndexError, TypeError, ValueError) as e: print(m, e if isinstance(e, Rifiuto) else type(e).__name__, flush=True)
    return await gemini(app, d), []
async def chat(q):
    d = await q.json(); base = {"model": NOME, "created_at": datetime.now(timezone.utc).isoformat()}
    if not d.get("messages"): return web.json_response({**base, "message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "load"})
    testo, cc = await pensa(q.app, d); msg = {"role": "assistant", "content": testo} | ({"tool_calls": cc} if cc else {})
    fine = {"done": True, "done_reason": "stop"}
    if d.get("stream") is False: return web.json_response({**base, "message": msg, **fine})
    righe = [{**base, "message": msg, "done": False}, {**base, "message": {"role": "assistant", "content": ""}, **fine}]
    return web.Response(text="".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe), content_type="application/x-ndjson")
async def trascrivi(q):
    """Audio WAV: testo con Whisper di Groq. 503 = non disponibile, vale quello che ha capito il Raspberry."""
    audio = await q.read()
    for m in liberi(UDITO) if chiave() and audio else []:
        f = FormData(); f.add_field("file", audio, filename="voce.wav", content_type="audio/wav")
        for k, v in {"model": m, "language": "it", "temperature": "0", "response_format": "json", "prompt": PAROLE}.items(): f.add_field(k, v)
        try: return web.json_response({"testo": (await manda(q.app, m, "/audio/transcriptions", 5, data=f)).get("text", "").strip()})
        except Rifiuto as e: print(m, e, flush=True)
    raise web.HTTPServiceUnavailable()
async def salute(q): return web.json_response({"pronto": bool(chiave() and liberi(MODELLI)), "udito": bool(chiave() and liberi(UDITO))})
async def modelli(q): return web.json_response({"models": [{"name": NOME + ":latest", "model": NOME + ":latest", "modified_at": "2026-12-27T00:00:00Z", "size": 0, "digest": "0", "details": {}}]})
async def sessione(app):
    async with ClientSession() as app["s"]: yield
def crea():
    app = web.Application(client_max_size=8 * 2**20); app.cleanup_ctx.append(sessione); app["agente"] = None
    app.add_routes([web.post("/api/chat", chat), web.get("/api/tags", modelli), web.get("/api/version", lambda q: web.json_response({"version": "0.13.0"})), web.post("/trascrivi", trascrivi), web.get("/salute", salute)])
    return app
if __name__ == "__main__": web.run_app(crea(), host="127.0.0.1", port=int(os.environ.get("PORTA", "11435")), print=None, access_log=None)
