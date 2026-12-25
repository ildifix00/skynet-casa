"""Orecchio di Skynet: fa ascoltare la stessa frase al Raspberry (Speech-to-Phrase) e al PC (Whisper) e sceglie. Solo su 127.0.0.1."""
import asyncio, os, time
from functools import partial
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer
from regole import scegli
CASA, PC = ("127.0.0.1", 10300), (os.environ.get("PC", "@@IP_PC@@"), 10300)
A = Attribution(name="Skynet", url="https://github.com/rhasspy/wyoming")
INFO = Info(asr=[AsrProgram(name="skynet-orecchio", description="Comandi dal Raspberry, domande dal PC", attribution=A, installed=True, version="1", models=[AsrModel(name="skynet", description="Skynet", attribution=A, installed=True, version="1", languages=["it"])])])
async def ascolta(dove, coda, dopo_fine):
    """Inoltra l'audio man mano che arriva; None se il servizio non risponde."""
    try:
        c = AsyncTcpClient(*dove); await asyncio.wait_for(c.connect(), 2)
        try:
            await c.write_event(Transcribe(language="it").event())
            while (e := await coda.get()) is not None: await asyncio.wait_for(c.write_event(e), 5)
            async with asyncio.timeout(dopo_fine):
                while (r := await c.read_event()) is not None:
                    if Transcript.is_type(r.type): return Transcript.from_event(r).text or ""
        finally: await c.disconnect()
    except Exception as x: print("non risponde", dove[0], type(x).__name__, flush=True)
    return None
class Orecchio(AsyncEventHandler):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.code, self.lavori = [], []
    async def handle_event(self, e: Event) -> bool:
        if Describe.is_type(e.type): await self.write_event(INFO.event())
        elif AudioStart.is_type(e.type):
            await self.disconnect(); self.code = [asyncio.Queue(), asyncio.Queue()]
            self.lavori = [asyncio.create_task(ascolta(CASA, self.code[0], 6)), asyncio.create_task(ascolta(PC, self.code[1], 6))]
        if AudioStart.is_type(e.type) or AudioChunk.is_type(e.type) or AudioStop.is_type(e.type):
            for q in self.code: q.put_nowait(e)
        if AudioStop.is_type(e.type):
            t = time.monotonic()
            for q in self.code: q.put_nowait(None)
            casa, pc = await asyncio.gather(*self.lavori) if self.lavori else ("", None); testo = scegli(casa, pc)
            print("scelto", "Raspberry" if casa and testo == casa.strip() else "PC", round(time.monotonic() - t, 2), "s", flush=True)      # le frasi non si scrivono nel registro
            self.code, self.lavori = [], []
            await self.write_event(Transcript(text=testo).event()); return False
        return True
    async def disconnect(self):
        for l in self.lavori: l.cancel()
        self.lavori = []
async def main(): await AsyncServer.from_uri(f"tcp://127.0.0.1:{os.environ.get('PORTA', '10301')}").run(partial(Orecchio))
asyncio.run(main())
