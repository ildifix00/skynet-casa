"""Orecchio di Skynet: fa ascoltare la stessa frase al Raspberry (Speech-to-Phrase) e al PC (Whisper) e sceglie. Solo su 127.0.0.1.
Se il PC non si collega usa il server di riserva: indirizzo Tailscale nel file "riserva" accanto a questo. Se manca o non risponde, usa Whisper di Groq (nuvola.py, solo se c'è la chiave)."""
import asyncio, io, ipaddress, json, os, pathlib, sys, time, urllib.request, wave
from functools import partial
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer
from regole import NOME, scegli
CASA, PC = ("127.0.0.1", 10300), (os.environ.get("PC", "@@IP_PC@@"), 10300)
def riserva():
    """Solo un indirizzo della rete Tailscale (100.64.0.0/10): l'audio non deve poter andare su internet in chiaro."""
    try: ip = ipaddress.ip_address((pathlib.Path(__file__).parent / "riserva").read_text().strip())
    except (OSError, ValueError): return None
    return (str(ip), 10300) if ip in ipaddress.ip_network("100.64.0.0/10") else None
A = Attribution(name="Skynet", url="https://github.com/rhasspy/wyoming")
INFO = Info(asr=[AsrProgram(name="skynet-orecchio", description="Comandi dal Raspberry, domande dal PC", attribution=A, installed=True, version="1", models=[AsrModel(name="skynet", description="Skynet", attribution=A, installed=True, version="1", languages=["it"])])])
async def ascolta(dove, coda, dopo_fine):
    """Inoltra l'audio man mano che arriva; None se il servizio non risponde."""
    try:
        c = AsyncTcpClient(*dove)
        try: await asyncio.wait_for(c.connect(), 2)
        except (OSError, asyncio.TimeoutError):
            if dove != PC or not (altro := riserva()): raise
            dove, dopo_fine = altro, 12; c = AsyncTcpClient(*dove); await asyncio.wait_for(c.connect(), 3)
        try:
            await c.write_event(Transcribe(language="it").event())
            while (e := await coda.get()) is not None: await asyncio.wait_for(c.write_event(e), 5)
            async with asyncio.timeout(dopo_fine):
                while (r := await c.read_event()) is not None:
                    if Transcript.is_type(r.type): return Transcript.from_event(r).text or ""
        finally: await c.disconnect()
    except Exception as x: print("non risponde", dove[0], type(x).__name__, flush=True)
    return None
NUVOLA = os.environ.get("NUVOLA", "http://127.0.0.1:11435") + "/trascrivi"
def chiedi_nuvola(pezzi):
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(pezzi[0].channels); w.setsampwidth(pezzi[0].width); w.setframerate(pezzi[0].rate); w.writeframes(b"".join(p.audio for p in pezzi))
    with urllib.request.urlopen(urllib.request.Request(NUVOLA, f.getvalue(), {"Content-Type": "audio/wav"}), timeout=8) as r: return json.load(r)["testo"]
async def ascolta_nuvola(pezzi):
    """Solo a PC spento: l'audio va a Groq. None se non disponibile, e allora vale il Raspberry."""
    try: return await asyncio.to_thread(chiedi_nuvola, pezzi) if pezzi else None
    except Exception as x: print("nuvola non risponde", type(x).__name__, flush=True); return None
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "schermo")); from umore import tono      # come è stata trattata: solo la categoria, mai la frase
class Orecchio(AsyncEventHandler):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.code, self.lavori, self.pezzi = [], [], []
    async def handle_event(self, e: Event) -> bool:
        if Describe.is_type(e.type): await self.write_event(INFO.event())
        elif AudioStart.is_type(e.type):
            await self.disconnect(); self.pezzi = []; self.code = [asyncio.Queue(), asyncio.Queue()]
            self.lavori = [asyncio.create_task(ascolta(CASA, self.code[0], 6)), asyncio.create_task(ascolta(PC, self.code[1], 6))]
        if AudioStart.is_type(e.type) or AudioChunk.is_type(e.type) or AudioStop.is_type(e.type):
            for q in self.code: q.put_nowait(e)
        if AudioChunk.is_type(e.type): self.pezzi.append(AudioChunk.from_event(e))
        if AudioStop.is_type(e.type):
            t = time.monotonic()
            for q in self.code: q.put_nowait(None)
            async def misura(l): r = await l; return r, round(time.monotonic() - t, 2)
            (casa, tc), (pc, tp), chi = ("", 0), (None, 0), "PC o riserva"
            if self.lavori:
                lc, lp = [asyncio.create_task(misura(l)) for l in self.lavori]; pc, tp = await lp
                # se il PC ha già il testo, il Raspberry ha ancora poco tempo: dopo una pausa lunga a volte ci mette più di 2 secondi
                fatti, _ = await asyncio.wait([lc], timeout=max(.4, 1.1 - (time.monotonic() - t)) if pc and pc.strip() else None)
                if fatti: casa, tc = lc.result()
                else: lc.cancel(); casa, tc = "", "in ritardo"
            if pc is None: pc, chi = await ascolta_nuvola(self.pezzi), "Groq"
            testo = scegli(casa, pc)
            if NOME.match(pc or "") or NOME.match(casa or ""):                 # detta con "Skynet" davanti: a microfono già aperto vale anche per le domande libere
                try: (pathlib.Path(__file__).parent / "nome").touch()
                except OSError: pass
            try:
                if (c := tono(testo)): (pathlib.Path(__file__).parent / "tono").write_text(c)
            except OSError: pass
            print("scelto", "Raspberry" if casa and testo == casa.strip() else chi if testo else "nessuno", round(time.monotonic() - t, 2), "s", f"(Raspberry {tc}, PC {tp})", flush=True)      # le frasi non si scrivono nel registro
            self.code, self.lavori, self.pezzi = [], [], []
            await self.write_event(Transcript(text=testo).event()); return False
        return True
    async def disconnect(self):
        for l in self.lavori: l.cancel()
        self.lavori = []
async def main(): await AsyncServer.from_uri(f"tcp://127.0.0.1:{os.environ.get('PORTA', '10301')}").run(partial(Orecchio))
asyncio.run(main())
