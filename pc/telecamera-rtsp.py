# Gira dentro il contenitore di Home Assistant. Codice da stdin; stampa solo esito, nomi degli interruttori e numeri di stato.
import json, sys
from pyezvizapi.streaming.local.hcnetsdk import api
ip, seriale, utente = sys.argv[1:4]; codice = sys.stdin.buffer.read(200).strip(); testate = []
def fine(**k): print(json.dumps(k)); sys.exit(0)
E = api.HcNetSdkLanEndpoint(seriale, ip, command_port=8000)
C = api.HcNetSdkCommandPortClient; leggi = C.read_tcp_frame
def spia(self, *a, **k):
    r = leggi(self, *a, **k); h = getattr(r, "header", None)
    testate.append([getattr(h, x, None) for x in ("total_length", "field_4", "field_8", "field_12")]); return r
C.read_tcp_frame = spia
c = api.HcNetSdkPurePythonClient(E, codice, username=utente, timeout=10)
try:
    with C(E, timeout=10) as s: s.login(password=codice, username=utente)
except Exception as e: fine(fase="accesso", tipo=type(e).__name__, testo=str(e)[:160] if type(e).__name__ == "PyEzvizError" else "", risposte=testate)
testate.clear()
try: p = c.services_switch_state()
except Exception as e: fine(fase="lettura", tipo=type(e).__name__, testo=str(e)[:160] if type(e).__name__ == "PyEzvizError" else "", risposte=testate)
v = (p.raw or {}).get("servicesSwitch"); v = v if isinstance(v, dict) else {}
stato = {k: x for k, x in v.items() if isinstance(x, (int, bool)) or x in ("0", "1")}
if "rtsp" not in stato: fine(fase="assente", interruttori=stato)
if int(stato["rtsp"]) == 1: fine(fase="ok", cambiato=False, interruttori=stato)
try:
    r = c.services_switch_set(p.raw, rtsp=1); d = r.json() if r.succeeded else {}
    if d.get("statusCode") != 1: fine(fase="rifiutato", codice=d.get("statusCode"), sotto=str(d.get("subStatusCode"))[:60], interruttori=stato)
    fine(fase="ok" if int(c.services_switch_state().raw["servicesSwitch"]["rtsp"]) == 1 else "non_rimasto", cambiato=True, interruttori=stato)
except Exception as e: fine(fase="scrittura", tipo=type(e).__name__, risposte=testate)
