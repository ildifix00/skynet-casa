"""Che strada conviene adesso: percorsi con il traffico vero di TomTom, autostrada contro strade normali, e il motivo dei ritardi.
Escono di casa solo destinazione e punto di partenza (posizione di casa arrotondata a circa 100 metri). Serve il file "chiave-tomtom" qui accanto."""
import asyncio, math, os, pathlib, re, unicodedata
from urllib.parse import quote
from aiohttp import ClientError, ClientTimeout
BASE, CHIAVE = os.environ.get("SKYNET_TOMTOM", "https://api.tomtom.com"), pathlib.Path(__file__).parent / "chiave-tomtom"
CAUSE = {1: "coda", 2: "incidente", 3: "lavori", 4: "lavori", 5: "chiusa", 13: "veicolo fermo"}      # codici TPEG2-TEC
CATEGORIE = {"JAM": "coda", "ROAD_WORK": "lavori", "ROAD_CLOSURE": "chiusa"}
class Guaio(Exception): """Messaggio già pronto da leggere all'utente."""
def chiave():
    try: return CHIAVE.read_text().strip()
    except OSError: return ""
def piano(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn").strip()
PREP = r"(?:ad|al|allo|alla|alle|all'|ai|agli|a|in|verso|fino a|per)"
QUI = ("casa", "casa mia", "qui", "qua", "questa casa")
def capisci(testo):
    """Da "andare ad Arezzo" o "da Roma ad Arezzo" a (partenza, destinazione, domani)."""
    t = " ".join(str(testo).replace("’", "'").split()).strip(" ?.!,"); domani = bool(re.search(r"\b(dopo)?domani\b", t, re.I))
    t = re.sub(r"\b(oggi|adesso|ora|stasera|stamattina|domani|dopodomani|per favore|(?:in|con la) (?:macchina|auto))\b", "", t, flags=re.I); t = " ".join(t.split()).strip(" ?.!,")
    t = re.sub(r"^(?:per )?(?:andare|arrivare|raggiungere)\s+", "", t, flags=re.I); da = ""
    if m := re.match(rf"^(?:da|dal|dalla|dall')\s*(.+?)\s+{PREP}\s*(.+)$", t, re.I): da, t = m[1], m[2]
    elif m := re.match(r"^(.+?),? (?:partendo|in partenza) da\s+(.+)$", t, re.I): t, da = m[1], m[2]
    elif m := re.match(r"^(.+?) da (qui|qua|casa mia|casa)$", t, re.I): t, da = m[1], m[2]
    return "" if piano(da) in QUI else da.strip(), re.sub(rf"^(?:{PREP}\s+|all')", "", t, flags=re.I).strip(), domani
async def chiama(s, percorso, **p):
    k = chiave()
    if not k: raise Guaio("Per consigliarti la strada mi serve la chiave di TomTom, che non è ancora stata inserita.")
    try:
        async with s.get(BASE + percorso, params=[(a, str(x)) for a, v in {**p, "key": k}.items() for x in (v if isinstance(v, list) else [v])], timeout=ClientTimeout(total=8)) as r:
            if r.status == 200: return await r.json()
            stato = r.status
    except (ClientError, asyncio.TimeoutError, ValueError) as e: stato = type(e).__name__
    print("tomtom:", stato, flush=True)            # mai l'indirizzo: contiene la chiave
    if stato in (401, 403): raise Guaio("TomTom non accetta la chiave: va controllata.")
    if stato == 429: raise Guaio("Ho finito le richieste gratuite sul traffico per adesso. Riprova più tardi.")
    if stato == 400: raise Guaio("Non trovo una strada in auto per arrivarci.")
    raise Guaio("Il servizio del traffico adesso non risponde. Riprova tra poco.")
async def trova(s, nome, vicino):
    """Un paese con quel nome vince su vie e negozi che si chiamano uguale."""
    com = dict(language="it-IT", countrySet="IT", lat=vicino[0], lon=vicino[1])
    g = (await chiama(s, f"/search/2/geocode/{quote(nome, safe='')}.json", limit=5, **com)).get("results") or []
    paese = next((x for x in g if x.get("type") == "Geography" and piano(nome) in {piano(str(x["address"].get(k, ""))) for k in ("municipality", "municipalitySubdivision", "countrySecondarySubdivision", "countrySubdivision", "freeformAddress")}), None)
    x = paese or next(iter((await chiama(s, f"/search/2/search/{quote(nome, safe='')}.json", limit=1, **com)).get("results") or g), None)
    if not x: raise Guaio(f"Non ho trovato {nome}. Dimmi anche il paese.")
    a = x.get("address", {}); poi = (x.get("poi") or {}).get("name")
    return (x["position"]["lat"], x["position"]["lon"]), nome[:1].upper() + nome[1:] if paese else ", ".join(v for v in (poi or a.get("freeformAddress"), a.get("municipality") if poi else "") if v)
def metri(a, b):
    x = math.radians(b["longitude"] - a["longitude"]) * math.cos(math.radians((a["latitude"] + b["latitude"]) / 2)); y = math.radians(b["latitude"] - a["latitude"])
    return 6371000 * math.hypot(x, y)
def leggi(r):
    """Le cose che servono di un percorso TomTom."""
    m, punti = r["summary"], [p for l in r.get("legs", []) for p in l.get("points", [])]; sez = r.get("sections") or []
    lungo = lambda tipo: sum(metri(punti[i], punti[i + 1]) for x in sez if x["sectionType"] == tipo for i in range(x["startPointIndex"], min(x["endPointIndex"], len(punti) - 1)))
    auto = lungo("MOTORWAY"); autostrada = auto > 5000 or auto > m["lengthInMeters"] * .4
    ii, usate = (r.get("guidance") or {}).get("instructions") or [], {}
    for i, x in enumerate(ii):
        fine = ii[i + 1]["routeOffsetInMeters"] if i + 1 < len(ii) else m["lengthInMeters"]
        for n in {re.sub(r"\s", "", n).upper() for n in x.get("roadNumbers") or []}:
            if re.match(r"A\d" if autostrada else r"S[SPR]\d", n): usate[n] = usate.get(n, 0) + fine - x["routeOffsetInMeters"]
    n = max(usate, key=usate.get, default=""); num = re.sub(r"^\D+", "", n)
    nome = ("l'autostrada " + n if n else "l'autostrada") if autostrada else {"SS": "la statale ", "SP": "la provinciale ", "SR": "la regionale "}.get(n[:2], "") + num if n else "la strada normale"
    cause = {}
    for x in sez:
        if x["sectionType"] != "TRAFFIC": continue
        codici = [CAUSE[c["mainCauseCode"]] for c in (x.get("tec") or {}).get("causes") or [] if c.get("mainCauseCode") in CAUSE]
        c = next((c for c in codici if c != "coda"), None) or CATEGORIE.get(x.get("simpleCategory")) or "coda"; cause[c] = cause.get(c, 0) + (x.get("delayInSeconds") or 0)
    return {"min": max(1, round(m["travelTimeInSeconds"] / 60)), "km": max(1, round(m["lengthInMeters"] / 1000)), "ritardo": round((m.get("trafficDelayInSeconds") or 0) / 60),
            "autostrada": autostrada, "nome": nome, "pedaggio": lungo("TOLL_ROAD") > 1000, "cause": cause}
def durata(m):
    if m < 60: return "un minuto" if m == 1 else f"{m} minuti"
    h, m = divmod(m, 60); return ("un'ora" if h == 1 else f"{h} ore") + (f" e {durata(m)}" if m else "")
def chilometri(k): return "un chilometro" if k == 1 else f"{k} chilometri"
def motivo(r):
    """Perché si rallenta, prima le cause più gravi; vuoto se il ritardo è trascurabile."""
    if r["ritardo"] < 3 and "chiusa" not in r["cause"]: return ""
    c = next((c for c in ("chiusa", "incidente", "veicolo fermo", "lavori") if c in r["cause"] and (c in ("chiusa", "incidente") or r["cause"][c] >= 60)), "coda")
    perche = {"chiusa": "c'è un tratto chiuso", "incidente": "c'è un incidente", "veicolo fermo": "c'è un veicolo fermo", "lavori": "ci sono rallentamenti per lavori", "coda": "c'è traffico"}[c]
    return perche + (f", con {durata(r['ritardo'])} di ritardo" if r["ritardo"] else "")
def racconta(dove, rotte, tempo=False):
    """tempo: ha chiesto quanto ci vuole, quindi si comincia dai minuti."""
    A, N = [min((r for r in rotte if r["autostrada"] == x), key=lambda r: r["min"], default=None) for x in (True, False)]
    b, o = (A, N) if A and (not N or A["min"] <= N["min"]) else (N, A)
    if tempo: t = f"In questo momento per {dove} ci {'vuole' if b['min'] == 1 or 60 <= b['min'] < 120 else 'vogliono'} {durata(b['min'])} con {b['nome']}, {chilometri(b['km'])}" + (", con pedaggio." if b["pedaggio"] else ".")
    else: t = f"Per {dove} ti consiglio {b['nome']}: {durata(b['min'])}, {chilometri(b['km'])}" + (", con pedaggio." if b["pedaggio"] else ".")
    if o:
        if x := motivo(o): t += f" Eviterei {o['nome']}: {x}." if o["min"] - b["min"] > 2 else f" Su {o['nome']} {x}."
        diff, km = o["min"] - b["min"], o["km"] - b["km"]
        t += f" Con {o['nome']} " + ("ci metti praticamente uguale" if diff <= 2 else f"ci metti {durata(diff)} in più") + (f" e fai {chilometri(km)} in più." if km >= 2 else f", ma fai {chilometri(-km)} in meno." if km <= -2 else ".")
    if x := motivo(b): t += f" Anche sulla strada che ti consiglio {x}." if o and motivo(o) else f" Adesso lì {x}."
    elif not (o and motivo(o)): t += " Il traffico è scorrevole."
    return t
async def consiglia(s, casa, testo, partenza="", tempo=False):
    """casa = (latitudine, longitudine). Restituisce la frase da leggere; Guaio se non si può."""
    da, a, domani = capisci(testo); da = partenza.strip() or da
    if not a: raise Guaio("Dove vuoi andare?")
    casa = (round(casa[0], 3), round(casa[1], 3)); inizio = casa
    if da and piano(da) not in QUI: inizio, _ = await trova(s, da, casa)
    fine, dove = await trova(s, a, casa); via = f"/routing/1/calculateRoute/{inizio[0]},{inizio[1]}:{fine[0]},{fine[1]}/json"
    com = dict(traffic="true", travelMode="car", routeType="fastest", computeTravelTimeFor="all", instructionsType="text", language="it-IT", sectionType=["traffic", "motorway", "tollRoad"])
    ris = await asyncio.gather(chiama(s, via, maxAlternatives=2, **com), chiama(s, via, avoid="motorways", **com), return_exceptions=True)
    rotte = [leggi(r) for x in ris if isinstance(x, dict) for r in x.get("routes") or []]
    if not rotte: raise next((x for x in ris if isinstance(x, Guaio)), Guaio("Non trovo una strada in auto per arrivarci."))
    return ("Il traffico di domani non lo conosco ancora, ti dico com'è adesso. " if domani else "") + racconta(dove, rotte, tempo)
