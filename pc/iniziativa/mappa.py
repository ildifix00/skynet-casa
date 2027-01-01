"""Mappa della casa per Skynet: stanze, passaggi e ultimo segno di presenza. Le stanze sono quelle di schermo/web/casa3d.js.
In casa non ci sono sensori di movimento: un pulsante premuto o un interruttore a parete dicono che QUALCUNO era lì, non chi. Sono indizi, mai certezze.
Voce, automazioni e app non contano: accendono una luce senza che nessuno sia in quella stanza."""
import collections, datetime, json, pathlib
M = json.loads((pathlib.Path(__file__).resolve().parent / "mappa.json").read_text(encoding="utf-8"))
NEL = {"salone": "in salone", "cucina": "in cucina", "camera": "in camera", "corridoio": "in corridoio", "salottino ufficio": "nel salottino"}
def piano(stanza): return next((p for p, l in M["piani"].items() if stanza in l), None)
def percorso(a, b):
    """Le stanze da attraversare per andare da a a b, estremi compresi."""
    coda, visti = collections.deque([[a]]), {a}
    while coda:
        v = coda.popleft()
        if v[-1] == b: return v
        for x, y in M["passaggi"]:
            for p, q in ((x, y), (y, x)):
                if p == v[-1] and q not in visti: visti.add(q); coda.append(v + [q])
    return []
def quando(t):
    try: return datetime.datetime.fromisoformat(t).timestamp()
    except (TypeError, ValueError): return None
def indizi(stati, prima):
    """Segni di presenza nuovi rispetto al giro precedente. stati = elenco di /api/states; prima = {entità: ultimo valore visto}, aggiornato qui. Al primo giro non c'è confronto, quindi nessun indizio."""
    per, l = {x["entity_id"]: x for x in stati}, []
    comandi = {i for x in stati if x["entity_id"].split(".")[0] in ("automation", "script", "assist_satellite", "conversation") for i in (x["context"]["id"], x["context"].get("parent_id")) if i}
    for e, stanza in M["pulsanti"].items():
        v = (per.get(e) or {}).get("state"); t = quando(v)
        if t is None: continue
        if prima.get(e) not in (None, v): l.append({"t": t, "stanza": stanza, "come": "pulsante"})
        prima[e] = v
    for e, stanza in M["interruttori"].items():
        x = per.get(e); v = (x or {}).get("state")
        if v not in ("on", "off"): prima[e] = None; continue      # tornato dopo un distacco: non l'ha premuto nessuno
        c = x["context"]
        if prima.get(e) not in (None, v) and not c.get("user_id") and not c.get("parent_id") and c["id"] not in comandi: l.append({"t": quando(x["last_changed"]), "stanza": stanza, "come": "interruttore"})
        prima[e] = v
    return sorted(l, key=lambda r: r["t"])
def parlato(righe, stanza, dopo):
    """Dalla storia del satellite: "processing" arriva solo se qualcuno ha detto una frase. Annunci, sveglie e ascolti a vuoto non ci passano."""
    l = [t for r in righe if r.get("state") == "processing" and (t := quando(r.get("last_changed"))) and t > dopo]
    return [{"t": t, "stanza": stanza, "come": "voce"} for t in l]
def aggiungi(storia, nuovi):
    """Storia dei segni: la stessa stanza di seguito aggiorna solo l'ora, così restano gli spostamenti."""
    storia = [dict(r) for r in storia]
    for r in nuovi:
        if storia and storia[-1]["stanza"] == r["stanza"]: storia[-1].update(ultimo=r["t"])
        else: storia.append({**r, "ultimo": r["t"]})
    return storia[-300:]
def spostamenti(storia, entro=900):
    """Quante volte si è passati da una stanza all'altra in meno di un quarto d'ora."""
    c = collections.Counter((a["stanza"], b["stanza"]) for a, b in zip(storia, storia[1:]) if b["t"] - a["ultimo"] <= entro)
    return [{"da": a, "a": b, "volte": n, "percorso": percorso(a, b)} for (a, b), n in c.most_common(8)]
def dimenticate_altrove(stati, storia, ora, luci, attesa=1800):
    """Luci della mansarda accese da mezz'ora mentre l'ultimo segno, arrivato dopo, è su un altro piano."""
    if not storia: return []
    u, per = storia[-1], {x["entity_id"]: x for x in stati}; l = []
    for e, stanza in luci.items():
        x = per.get(e)
        if not x or x["state"] != "on" or piano(stanza) == piano(u["stanza"]): continue
        acceso = quando(x["last_changed"])
        if acceso and u["t"] > acceso and ora - u["t"] >= attesa and ora - u["ultimo"] < 4 * 3600: l.append((e, u["stanza"], u["t"]))
    return l
