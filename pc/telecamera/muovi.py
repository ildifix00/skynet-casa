"""Muove le telecamere EZVIZ (porta 8000) e ci parla attraverso (canale audio di ritorno RTSP, porta 554), direttamente in casa, senza passare dal cloud. Ascolta solo su un socket locale.
Le credenziali arrivano da Home Assistant tramite systemd (LoadCredential): mai copiate né scritte nei log. Codice della telecamera cambiato: riavviare il servizio."""
import asyncio, hashlib, ipaddress, json, os, pathlib, random, re, struct, time
from urllib.parse import quote
from pyezvizapi.streaming.local.hcnetsdk import api
VERSI = {"su": "UP", "giu": "DOWN", "sinistra": "LEFT", "destra": "RIGHT"}; CHIAVE = api.hcnetsdk_command_port_rsa_key(); SCADENZA = 2.0
CRED = {e["title"]: e["data"] for e in json.loads((pathlib.Path(os.environ["CREDENTIALS_DIRECTORY"]) / "ha").read_text())["data"]["entries"] if e["domain"] == "ezviz" and e["source"] != "ignore" and "@" not in e["title"] and e["data"].get("password")}
MOTO, LUCCHETTO = {}, asyncio.Lock()
def ordine(seriale, ip, verso, parti, partito=None):
    c = CRED[seriale]; k = api.HcNetSdkPurePythonClient(api.HcNetSdkLanEndpoint(seriale, ip, command_port=8000), c["password"], username=c["username"], timeout=1.5, rsa_key=CHIAVE)
    h = k.ptz_control(getattr(api.EzvizPtzCommand, VERSI[verso]), action=api.EZVIZ_LAN_PTZ_ACTION_START if parti else api.EZVIZ_LAN_PTZ_ACTION_STOP, channel=1, speed=5, **({"ack_timeout": 1.5, "on_sent": lambda: partito.append(1)} if parti else {})).response.header
    return (h.field_4, h.field_8, h.field_12) == (1, 1, 0)
async def ferma(s):
    m = MOTO.pop(s, None)
    if not m: return True
    for _ in range(3):                                    # un ordine di stop perso lascerebbe girare il motore
        try:
            if await asyncio.to_thread(ordine, s, m["ip"], m["verso"], False): return True
        except Exception as e: print("stop:", type(e).__name__, flush=True)
    return False
async def guardia():
    """Se la pagina sparisce mentre si tiene premuto, la telecamera si ferma da sola."""
    while True:
        await asyncio.sleep(.25)
        for s in [s for s, m in MOTO.items() if time.monotonic() > m["fino"]]:
            async with LUCCHETTO:
                if s in MOTO and time.monotonic() > MOTO[s]["fino"]: await ferma(s)
class Rtsp:
    """Il minimo per il canale audio verso la telecamera (ONVIF backchannel). In AAC a 16 kHz, il suo formato: dichiara anche PCMU 8 kHz, ma con quello gracchiava senza far capire la voce."""
    RICHIEDE = "Require: www.onvif.org/ver20/backchannel\r\n"
    def __init__(self, c, ip): self.u, self.p, self.url, self.ip, self.n, self.sfida, self.sess = c["username"], c["password"], f"rtsp://{ip}:554/Streaming/Channels/102", ip, 0, None, ""
    async def chiedi(self, metodo, url, extra=""):
        for _ in range(2):
            self.n += 1; a = ""
            if self.sfida:
                h = lambda x: hashlib.md5(x.encode()).hexdigest(); re_, no = self.sfida
                a = f'Authorization: Digest username="{self.u}", realm="{re_}", nonce="{no}", uri="{url}", response="{h(h(f"{self.u}:{re_}:{self.p}") + ":" + no + ":" + h(metodo + ":" + url))}"\r\n'
            self.w.write(f"{metodo} {url} RTSP/1.0\r\nCSeq: {self.n}\r\n{a}{self.sess}{extra}\r\n".encode()); await self.w.drain()
            t = (await asyncio.wait_for(self.r.readuntil(b"\r\n\r\n"), 4)).decode(errors="replace"); l = re.search(r"content-length:\s*(\d+)", t, re.I); stato = int(t.split()[1])
            corpo = (await asyncio.wait_for(self.r.readexactly(int(l[1])), 4)).decode(errors="replace") if l else ""
            d = re.search(r'Digest[^\r\n]*?realm="([^"]+)"[^\r\n]*?nonce="([^"]+)"', t)
            if stato == 401 and d: self.sfida = (d[1], d[2]); continue
            break
        if stato != 200: raise RuntimeError(f"{metodo} {stato}")
        return t, corpo
    async def apri(self):
        self.r, self.w = await asyncio.wait_for(asyncio.open_connection(self.ip, 554), 3)
        _, sdp = await self.chiedi("DESCRIBE", self.url, "Accept: application/sdp\r\n" + self.RICHIEDE)
        voce = next((s for s in re.split(r"(?=^m=)", sdp, flags=re.M) if s.startswith("m=audio") and "a=sendonly" in s and "mpeg4-generic/16000" in s), None)
        if not voce: raise RuntimeError("senza canale voce")
        self.pt = int(re.search(r"a=rtpmap:(\d+) mpeg4-generic/16000", voce)[1])
        k = re.search(r"^a=control:(\S+)", voce, re.M)[1]; k = k if k.startswith("rtsp://") else self.url + "/" + k
        t, _ = await self.chiedi("SETUP", k, "Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\n" + self.RICHIEDE)
        self.sess = "Session: " + re.search(r"^session:\s*([^;\s]+)", t, re.I | re.M)[1] + "\r\n"; m = re.search(r"interleaved=(\d+)", t); self.ch = int(m[1]) if m else 0
        await self.chiedi("PLAY", self.url, "Range: npt=0.000-\r\n" + self.RICHIEDE); self.seq, self.ts, self.id = random.randrange(65536), random.randrange(2**31), random.randrange(2**32)
    async def manda(self, b):
        """Un fotogramma AAC (1024 campioni) senza intestazione ADTS, RFC 3640 AAC-hbr."""
        self.w.write(struct.pack("!BBH", 36, self.ch, 16 + len(b)) + struct.pack("!BBHII", 128, 128 | self.pt, self.seq, self.ts, self.id) + struct.pack("!HH", 16, len(b) << 3) + b)
        self.seq = (self.seq + 1) & 65535; self.ts = (self.ts + 1024) & 0xffffffff; await self.w.drain()
    async def scarta(self):
        while await self.r.read(4096): pass
    async def chiudi(self):
        try: self.w.write(f"TEARDOWN {self.url} RTSP/1.0\r\nCSeq: {self.n + 1}\r\n{self.sess}\r\n".encode()); await asyncio.wait_for(self.w.drain(), 1)
        except (OSError, asyncio.TimeoutError): pass
        self.w.close()
async def parla(s, ip, r, w):
    """Riceve PCMU dal server della pagina e lo passa alla telecamera, al massimo un minuto."""
    c = None
    for _ in range(4):
        c = Rtsp(CRED[s], ip)
        try: await c.apri(); break
        except Exception as e:
            print("voce:", type(e).__name__, str(e)[:40] if isinstance(e, RuntimeError) else "", flush=True)
            if hasattr(c, "w"): c.w.close()
            c = None; await asyncio.sleep(.5)
    w.write(b"1\n" if c else b"0\n"); await w.drain()
    if not c: return
    p = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-fflags", "nobuffer", "-probesize", "32", "-analyzeduration", "0", "-f", "mulaw", "-ar", "8000", "-ac", "1", "-i", "pipe:0",
        "-af", "highpass=f=120,volume=6dB,alimiter=limit=0.9", "-ar", "16000", "-c:a", "aac", "-profile:a", "aac_low", "-b:a", "32k", "-flush_packets", "1", "-f", "adts", "pipe:1", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    n = 0
    async def inoltra():
        nonlocal n
        while True:
            h = await p.stdout.readexactly(7)
            if h[0] != 255 or h[1] & 240 != 240: raise RuntimeError("AAC non valido")
            b = await p.stdout.readexactly(((h[3] & 3) << 11 | h[4] << 3 | h[5] >> 5) - 7)
            if not h[1] & 1: b = b[2:]
            await c.manda(b); n += 1
    pulisci, invio, fine = asyncio.create_task(c.scarta()), asyncio.create_task(inoltra()), time.monotonic() + 60
    try:
        while time.monotonic() < fine and not pulisci.done() and not invio.done():
            b = await asyncio.wait_for(r.read(320), 5)
            if not b: break
            p.stdin.write(b); await p.stdin.drain()
        p.stdin.close(); await asyncio.wait([invio], timeout=1.5)      # le ultime parole
    except (OSError, asyncio.TimeoutError): pass
    finally:
        pulisci.cancel(); invio.cancel()
        if p.returncode is None: p.kill()
        await p.wait(); await c.chiudi(); print("voce mandata:", round(n * .064, 1), "s", flush=True)
# Flusso principale (15 al secondo; il ridotto ne dà 10). Arriva a raffiche dal Wi-Fi: ogni fotogramma segue il precedente di 1/15 s, corretto piano verso l'orario vero.
LISCIO = "setpts='if(eq(N,0),PTS,st(0,PREV_OUTPTS+1/(15*TB));if(gt(abs(PTS-ld(0))*TB,2),PTS,ld(0)+0.04*(PTS-ld(0))))'"
async def video(s, ip, w):
    """Video H265 convertito in H264 finché la pagina guarda. Senza canale voce: la telecamera ne concede uno solo e serve a parlare."""
    # Orario di arrivo al posto di quello della telecamera: il suo fa salti di ore dopo i primi secondi e l'immagine resta ferma.
    c = CRED[s]; p = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-use_wallclock_as_timestamps", "1", "-analyzeduration", "1000000", "-probesize", "500000", "-rtsp_transport", "tcp",
        "-i", f"rtsp://{quote(c['username'], safe='')}:{quote(c['password'], safe='')}@{ip}:554/Streaming/Channels/101", "-map", "0:v:0", "-map", "0:a:0?", "-vf", LISCIO + ",scale=1280:-2", "-fps_mode", "vfr", "-enc_time_base", "1:1000", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-profile:v", "baseline", "-level", "3.1", "-pix_fmt", "yuv420p", "-g", "20", "-threads", "2", "-c:a", "aac", "-b:a", "48k",
        "-movflags", "frag_keyframe+empty_moov+default_base_moof", "-frag_duration", "200000", "-f", "mp4", "pipe:1", stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        while b := await asyncio.wait_for(p.stdout.read(32768), 12): w.write(b); await w.drain()
    except (OSError, asyncio.TimeoutError): pass
    finally:
        if p.returncode is None: p.kill()
        await p.wait()
async def servi(r, w):
    ok = False
    try:
        j = json.loads(await asyncio.wait_for(r.readline(), 3)); s, verso, ip = j["seriale"], j.get("verso"), j["ip"]
        if j["fase"] in ("parla", "video"):
            if s not in CRED or not ipaddress.IPv4Address(ip).is_private: raise ValueError
            await (video(s, ip, w) if j["fase"] == "video" else parla(s, ip, r, w)); w.close(); return
        if s not in CRED or verso not in VERSI or not ipaddress.IPv4Address(ip).is_private: raise ValueError
        async with LUCCHETTO:
            if j["fase"] == "ferma": ok = await ferma(s)
            elif s in MOTO and MOTO[s]["verso"] == verso: MOTO[s]["fino"] = time.monotonic() + SCADENZA; ok = True
            else:
                await ferma(s); MOTO[s] = {"verso": verso, "ip": ip, "fino": time.monotonic() + SCADENZA + 3}
                for _ in range(2):                        # a volte la telecamera chiude il collegamento: se l'ordine non è partito si riprova subito
                    partito = []
                    try: ok = await asyncio.to_thread(ordine, s, ip, verso, True, partito)
                    except Exception as e: print("via:", type(e).__name__, "inviato" if partito else "non inviato", flush=True)
                    if ok or partito: break
                if ok: MOTO[s]["fino"] = time.monotonic() + SCADENZA
                elif partito: await ferma(s)
                else: MOTO.pop(s, None)
    except Exception as e: print("ordine:", type(e).__name__, flush=True)
    try: w.write(b"1\n" if ok else b"0\n"); await w.drain()
    except ConnectionError: pass
    w.close()
async def main():
    s = await asyncio.start_unix_server(servi, os.environ["RUNTIME_DIRECTORY"] + "/s"); print("telecamere:", len(CRED), flush=True); await asyncio.gather(s.serve_forever(), guardia())
asyncio.run(main())
