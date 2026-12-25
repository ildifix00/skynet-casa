"""Ricerca nel catalogo Spotify per Skynet. Riceve eventi da Home Assistant e risponde con il risultato migliore.
Le chiavi arrivano da Home Assistant tramite systemd (LoadCredential): non vengono copiate né scritte nei log."""
import asyncio, json, os, pathlib, re, time, unicodedata
from aiohttp import BasicAuth, ClientSession, ClientTimeout, WSMsgType
HA = "http://127.0.0.1:8123"; TOKEN = (pathlib.Path.home() / "skynet-chiosco/schermo/token").read_text().strip()
def chiavi():
    d = json.loads((pathlib.Path(os.environ["CREDENTIALS_DIRECTORY"]) / "spotify").read_text())
    c = [x for x in d["data"]["items"] if x["domain"] == "spotify"][-1]; return BasicAuth(c["client_id"].strip(), c["client_secret"].strip())
T = {"v": None, "fino": 0}
async def token(s):
    if time.time() > T["fino"]:
        async with s.post("https://accounts.spotify.com/api/token", data={"grant_type": "client_credentials"}, auth=chiavi(), timeout=ClientTimeout(total=10)) as r:
            if r.status != 200: raise RuntimeError(f"accesso Spotify rifiutato ({r.status})")
            j = await r.json(); T.update(v=j["access_token"], fino=time.time() + j["expires_in"] - 60)
    return T["v"]
norm = lambda t: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()).strip()
TIPI = {"artista": "artist", "brano": "track", "canzone": "track", "album": "album", "playlist": "playlist"}
async def cerca(s, testo, tipo):
    q = re.sub(r"^\s*(metti|riproduci|fammi sentire|ascoltare|la canzone|il brano|l'album|la playlist|musica (di|dei|degli|delle|della|del)|i|gli|le)\s+", "", testo.strip(), flags=re.I)[:120]
    t = TIPI.get(tipo.lower().strip(), ""); par = {"q": q, "type": t or "artist,track,album", "limit": "5", "market": "IT"}
    async with s.get("https://api.spotify.com/v1/search", params=par, headers={"Authorization": "Bearer " + await token(s)}, timeout=ClientTimeout(total=10)) as r:
        if r.status != 200: raise RuntimeError(f"ricerca Spotify non riuscita ({r.status})")
        d = await r.json()
    el = lambda k: [x for x in (d.get(k + "s") or {}).get("items", []) if x]
    n = norm(q); scelta = None
    if t: scelta = (el(t) or [None])[0]
    else:
        esatto = [x for x in el("artist") if norm(x["name"]) == n]
        scelta = (esatto or el("track") or el("artist") or el("album") or [None])[0]
    if not scelta: return None
    a = ", ".join(x["name"] for x in scelta.get("artists", [])[:2])
    return {"titolo": scelta["name"] + (f" di {a}" if a else ""), "tipo": "spotify://" + scelta["type"], "id": scelta["uri"]}
async def rispondi(s, ev):
    try: m = await cerca(s, str(ev.get("testo", "")), str(ev.get("tipo", ""))); out = {"trovato": m, "errore": ""}
    except Exception as e: out = {"trovato": None, "errore": str(e)[:150]}; print("errore:", out["errore"], flush=True)
    await asyncio.sleep(.3)
    async with s.post(HA + "/api/events/skynet_spotify_risposta", json={"id": ev.get("id"), **out}, headers={"Authorization": "Bearer " + TOKEN}) as r: r.raise_for_status()
async def main():
    async with ClientSession() as s:
        while True:
            try:
                async with s.ws_connect(HA.replace("http", "ws") + "/api/websocket", heartbeat=30) as w:
                    await w.receive_json(); await w.send_json({"type": "auth", "access_token": TOKEN})
                    if (await w.receive_json())["type"] != "auth_ok": raise RuntimeError("token rifiutato")
                    await w.send_json({"id": 1, "type": "subscribe_events", "event_type": "skynet_spotify_cerca"}); print("collegato", flush=True)
                    async for m in w:
                        if m.type != WSMsgType.TEXT: break
                        j = json.loads(m.data)
                        if j["type"] == "event": asyncio.create_task(rispondi(s, j["event"]["data"]))
            except Exception as e: print("home assistant:", e, flush=True)
            await asyncio.sleep(5)
asyncio.run(main())
