"""Voce di Skynet: una voce italiana di Piper, secondo lo stile scelto (file "stile" qui accanto, letto a ogni frase). Solo su 127.0.0.1."""
import asyncio, os, pathlib, re, sys, wave
from functools import partial
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncEventHandler, AsyncServer
from wyoming.tts import Synthesize, SynthesizeChunk, SynthesizeStart, SynthesizeStop, SynthesizeStopped, SynthesizeVoice
BASE, TONO, VELOCITA = os.environ.get("BASE", "it_IT-serena-medium"), float(os.environ.get("TONO", "0.96")), float(os.environ.get("VELOCITA", "0.98"))
STILI = {"serena": "it_IT-serena-medium", "paola": "it_IT-paola-medium", "metallica": BASE}      # le prime due senza effetti; metallica è quella usata fino al 2026-12-28
def stile():
    try: s = (pathlib.Path(__file__).parent / "stile").read_text().strip()
    except OSError: s = ""
    return s if s in STILI else "serena"
TONI = {"felice": (1.025, 1.06), "curiosa": (1.015, 1.02), "infastidita": (.965, 1.06), "spaventata": (1.04, 1.1), "triste": (.965, .91), "assonnata": (.96, .87)}      # altezza e velocità: differenze leggere, si deve capire sempre
def umore():
    try: return TONI.get((pathlib.Path(__file__).parent / "umore").read_text().strip())
    except OSError: return None
A = Attribution(name="Skynet (Piper + effetti)", url="https://github.com/rhasspy/piper")
INFO = Info(tts=[TtsProgram(supports_synthesize_streaming=True, name="skynet", description="Voce femminile italiana", attribution=A, installed=True, version="1", voices=[TtsVoice(name="skynet", description="Skynet", attribution=A, installed=True, version="1", languages=["it_IT"])])])
def filtro(rate, st):
    m = umore() if st == "serena" else None
    if st != "metallica": return "[0:a]" + (f"asetrate={int(rate * m[0])},aresample=22050,atempo={m[1] / m[0]:.4f}," if m else "") + "highpass=f=60,acompressor=threshold=0.3:ratio=1.5:attack=15:release=200,loudnorm=I=-15:TP=-1.5,aresample=22050[o]"      # solo volume uniforme
    # voce naturale, solo un po' più grave e fredda: un riflesso cortissimo e leggero, niente vibrazione robotica
    return (f"[0:a]asetrate={int(rate * TONO)},aresample=22050,atempo={VELOCITA / TONO:.4f},asplit=2[a][b];"
            "[b]adelay=11,highpass=f=500[eco];[a][eco]amix=inputs=2:weights=1 0.16:normalize=0,"
            "bass=g=1.5:f=160,equalizer=f=3000:t=q:w=1.2:g=1.5,acompressor=threshold=0.2:ratio=2.5:attack=8:release=120,loudnorm=I=-15:TP=-1.5,aresample=22050[o]")
async def piper(testo, st):
    testo = re.sub(r"skynet|scainet", "Scàinet", testo, flags=re.I)
    async with AsyncTcpClient("127.0.0.1", 10200) as c:
        await c.write_event(Synthesize(text=testo, voice=SynthesizeVoice(name=STILI[st])).event()); pcm, rate = b"", 22050
        while True:
            e = await asyncio.wait_for(c.read_event(), 60)
            if e is None: raise RuntimeError("piper ha chiuso il collegamento")
            if AudioStart.is_type(e.type): rate = AudioStart.from_event(e).rate
            elif AudioChunk.is_type(e.type): pcm += AudioChunk.from_event(e).audio
            elif AudioStop.is_type(e.type): return pcm, rate
            elif e.type == "error": raise RuntimeError(str(e.data)[:200])
async def effetto(pcm, rate, st):
    p = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "-", "-filter_complex", filtro(rate, st), "-map", "[o]", "-f", "s16le", "-ac", "1", "-", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    o, e = await p.communicate(pcm + b"\0" * int(rate * .25) * 2)
    if p.returncode or not o: print("ffmpeg:", e.decode()[:300], flush=True); return pcm, rate       # meglio la voce normale che il silenzio
    return o, 22050
def taglia(testo, primo):
    """Stacca le frasi complete dal testo in arrivo. La prima, se lunga, si può spezzare a una virgola: così la voce parte prima."""
    pezzi = []
    while (m := re.search(r"[.!?…]+[\"»)]*\s+(?=\S)", testo)): pezzi.append(testo[:m.end()].strip()); testo = testo[m.end():]
    if primo and not pezzi and len(testo) > 60 and (m := re.search(r"[,;:]\s", testo[25:])): pezzi.append(testo[:25 + m.end()].strip()); testo = testo[25 + m.end():]
    return pezzi, testo
async def genera(testo, st=None): st = st or stile(); return await effetto(*await piper(testo, st), st)
class Voce(AsyncEventHandler):
    def __init__(self, *a, **k): super().__init__(*a, **k); self.flusso, self.resto, self.avviato = False, "", False
    async def di(self, testo):
        """Genera una frase e la manda subito, senza aspettare il resto della risposta."""
        if not re.search(r"\w", testo): return
        try: pcm, r = await genera(testo)
        except Exception as x: print("voce:", x, flush=True); return
        if not self.avviato: self.avviato = True; await self.write_event(AudioStart(rate=22050, width=2, channels=1).event())
        for i in range(0, len(pcm), 8192): await self.write_event(AudioChunk(rate=22050, width=2, channels=1, audio=pcm[i:i + 8192]).event())
    async def handle_event(self, e: Event) -> bool:
        if Describe.is_type(e.type): await self.write_event(INFO.event())
        elif SynthesizeStart.is_type(e.type): self.flusso, self.resto, self.avviato = True, "", False
        elif SynthesizeChunk.is_type(e.type) and self.flusso:
            pezzi, self.resto = taglia(self.resto + SynthesizeChunk.from_event(e).text, not self.avviato)
            for p in pezzi: await self.di(p)
        elif SynthesizeStop.is_type(e.type) and self.flusso:
            pezzi, resto = taglia(self.resto, not self.avviato)
            for p in pezzi + [resto]: await self.di(p)
            if not self.avviato: await self.write_event(AudioStart(rate=22050, width=2, channels=1).event())
            await self.write_event(AudioStop().event()); await self.write_event(SynthesizeStopped().event()); self.flusso = False
        elif Synthesize.is_type(e.type) and not self.flusso:      # durante il flusso il testo intero arriva di nuovo: si ignora
            try: pcm, r = await genera(Synthesize.from_event(e).text)
            except Exception as x: print("voce:", x, flush=True); pcm, r = b"", 22050
            await self.write_event(AudioStart(rate=r, width=2, channels=1).event())
            for i in range(0, len(pcm), 8192): await self.write_event(AudioChunk(rate=r, width=2, channels=1, audio=pcm[i:i + 8192]).event())
            await self.write_event(AudioStop().event())
        return True
async def main(): await AsyncServer.from_uri("tcp://127.0.0.1:10201").run(partial(Voce))
async def prova(st, testo, file):
    """voce.py prova <stile> <testo> <file.wav>: un esempio, senza cambiare la voce in uso."""
    pcm, r = await genera(testo, st)
    with wave.open(file, "wb") as w: w.setparams((1, 2, r, 0, "NONE", "")); w.writeframes(pcm)
if __name__ == "__main__": asyncio.run(prova(*sys.argv[2:5]) if sys.argv[1:2] == ["prova"] else main())
