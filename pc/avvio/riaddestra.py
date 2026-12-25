#!/usr/bin/python3
"""All'accensione: quando Home Assistant è pronto, riavvia Speech-to-Phrase se ha perso le frasi delle automazioni."""
import json, pathlib, subprocess, sys, time, urllib.request
C, F = "jarvis-speech-to-phrase", "/train/it_IT-rhasspy/sentences.yaml"
TOKEN = pathlib.Path("/home/@@UTENTE_PI@@/skynet-chiosco/schermo/token").read_text().strip()

def pronto():
    try:
        r = urllib.request.Request("http://127.0.0.1:8123/api/config", headers={"Authorization": f"Bearer {TOKEN}"})
        return json.load(urllib.request.urlopen(r, timeout=5)).get("state") == "RUNNING"
    except Exception: return False
def complete(): return subprocess.run(["docker", "exec", C, "grep", "-q", "mostrami le foto", F], capture_output=True).returncode == 0

fine = time.monotonic() + 900
while not pronto():
    if time.monotonic() > fine: sys.exit("Home Assistant non è pronto dopo 15 minuti")
    time.sleep(5)
time.sleep(10)
for prova in range(1, 4):
    if prova == 1 and "--forza" not in sys.argv and complete(): print("frasi già complete"); break
    subprocess.run(["docker", "restart", C], check=True, capture_output=True)
    for _ in range(30):
        time.sleep(2)
        if complete(): break
    else: print("tentativo", prova, "senza frasi", flush=True); continue
    print("frasi complete al tentativo", prova); break
else: sys.exit("frasi ancora mancanti")
