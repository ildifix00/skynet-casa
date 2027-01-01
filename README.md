# Skynet

Assistente di casa in italiano, con grafica in stile Terminator. Gira su un Raspberry Pi 5 con Home Assistant e usa il PC, quando è acceso, per la parte pesante.

> **Prima di iniziare.** È un progetto nato per una sola casa, non un programma con installatore automatico. Serve un po' di pratica con Home Assistant, Docker e Linux. L'installazione da zero con questa versione non è stata ancora provata: se qualcosa non torna, apri una segnalazione.

## Cosa fa
- Comanda luci e prese a voce, dai pulsanti e dallo schermo.
- Promemoria, sveglie, meteo, notizie, appunti, notifiche lette su richiesta, musica con Spotify.
- Comandi per il PC. Le azioni sui file partono solo dopo la parola "conferma".
- "Buonanotte": spegne la casa e dice sveglia e meteo.
- Foto con PhotoPrism: crea album, smista le foto nuove, trova i doppioni. C'è anche un'app Android per caricarle.
- Telecamere EZVIZ: video, movimento e voce.
- Impara frasi e abitudini e crea automazioni a voce, sempre dopo una conferma.
- Casa in 3D sullo schermo, con le luci accese in tempo reale. Nel repository c'è una casa di esempio: la tua va scritta in `PIANI` dentro `pc/schermo/web/casa3d.js`.
- Un globo che reagisce al tocco e cambia umore: colori dello schermo e tono di voce seguono fatti veri (rientro, lodi, silenzio, guasti, notte). L'umore non cambia mai i comandi.
- Iniziativa: osserva la casa e tiene un diario di quello che avrebbe fatto. Agisce da sola solo se l'utente glielo permette a voce.
- Diagnosi di Raspberry e PC, consigli sulla strada con il traffico (TomTom), resoconto al rientro.
- A PC spento può usare Groq per capire la voce e rispondere (facoltativo, serve una chiave gratuita).

## Come è fatto

| Parte | Dove gira | Serve il PC? |
|---|---|---|
| Home Assistant e automazioni | Raspberry | no |
| Schermata (`pc/schermo`) | Raspberry e PC | no |
| Voce (`pc/voce`, Piper e ffmpeg) | Raspberry | no |
| Speech-to-Phrase: capisce solo frasi previste | Raspberry | no |
| Scainet: assistente con Gemini per le domande libere | Raspberry e internet | no |
| Skynet PC: Whisper e Ollama | PC Windows, provato con scheda NVIDIA | sì |
| Smistamento delle foto | Raspberry, con il modello sul PC | sì |

L'assistente predefinito cambia da solo: Skynet PC se il PC è acceso, altrimenti Scainet.

## Configurazione
Nei sorgenti i dati della casa sono segnaposto come `@@IP_RASPBERRY@@`. Per riempirli serve Node.js 22 o più recente:

1. Copia `config.esempio.json` in `config.json` e compilalo.
2. Lancia `node configura.js`.
3. Usa i file creati nella cartella `pronto/`. I sorgenti restano intatti.

| Voce | Cosa mettere |
|---|---|
| `IP_RASPBERRY`, `IP_PC`, `IP_ROUTER`, `IP_TELECAMERA` | Indirizzi nella rete di casa, meglio se fissi |
| `UTENTE_PI` | Utente Linux del Raspberry |
| `CHIAVE_SSH` | Nome del file della chiave in `~/.ssh` sul PC |
| `UUID_DISCO` | UUID del disco delle foto (`lsblk -f`) |
| `CARTELLA_OLLAMA` | Cartella dei modelli Ollama sul PC. In `config.json` le barre `\` vanno doppie |
| `TELEFONO`, `CHIOSCO` | Nomi dei dispositivi nell'app di Home Assistant: da `notify.mobile_app_pippo` si prende `pippo` |
| `SPOTIFY` | Entità di Spotify, senza `media_player.` |
| `ECHO_SOLITO` | Nome della cassa predefinita in Spotify |
| `CARTELLA_DISCO` | Cartella del PC dove Skynet può spostare i file, con le barre `/` |
| `TELECAMERA` | Entità della telecamera, senza `camera.` |
| `SERIALE_TELECAMERA` | Numero di serie EZVIZ, in maiuscolo |
| `ID_OLLAMA`, `ID_GEMINI` | `entry_id` delle due integrazioni in `.storage/core.config_entries` di Home Assistant |
| `ID_OLLAMA_AGENTE`, `ID_GEMINI_AGENTE` | `subentry_id` dell'agente di conversazione, nello stesso file |

Le voci delle parti che non usi possono tenere il valore di esempio.

**I nomi di luci e prese vanno cambiati a mano**, perché dipendono dalla casa. Cerca `switch.` e `light.` soprattutto in `installa-accendi.js`, `installa-dispositivi.js`, `installa-notte.js`, `installa-stato.js`, `impara/impara.py` e `schermo/server.py`. Lo stesso vale per i sensori delle batterie in `installa-batterie.js`. Stanze, passaggi e pulsanti della tua casa vanno in `iniziativa/mappa.json` e nelle istruzioni di `installa-cervello.js`.

## Installazione, a grandi linee
1. **Raspberry:** installa Home Assistant in Docker (contenitore `homeassistant`, cartella `~/homeassistant`). Prendi spunto da `homeassistant/configuration.yaml`.
2. **Home Assistant:** crea un token di accesso a lunga durata. Aggiungi le integrazioni che ti servono (Wyoming, Ollama, Google Gemini, Spotify, EZVIZ, app del telefono).
3. **Voce:** copia `raspberry/voce` in `~/jarvis-voce` e `raspberry/satellite` in `~/jarvis-satellite`. Scrivi `HASS_TOKEN=...` in `~/jarvis-voce/.env`. Rinomina `env.esempio` in `.env` nella cartella del satellite.
4. **Schermo e servizi:** copia in `~/skynet-chiosco` le cartelle `schermo`, `foto`, `impara`, `voce`, `orecchio`, `spotify`, `telecamera`, `avvio`, `bentornato`, `backup`, `diagnosi`, `iniziativa` e `nuvola`, più `raspberry/avvia.sh`. I servizi di sistema vanno in `/etc/systemd/system`, quelli utente in `~/.config/systemd/user`.
5. **PC:** copia il contenuto di `pc` in `%USERPROFILE%\skynet-pc`. Installa Ollama e faster-whisper, poi crea il modello `skynet`: parte da `qwen3.5:4b`, con `temperature 0.1` e `num_ctx 16384`.
6. **Script e automazioni:** da `skynet-pc` lancia i file `collega-*.js` e `installa-*.js` che ti servono, per esempio `node installa-rapidi.js`. Si possono rilanciare. Leggi ogni file prima di lanciarlo: modifica il tuo Home Assistant.

Il globo sul desktop cambia colore con l'umore solo dopo aver creato i fotogrammi: `node globo/fotogrammi.js felice`, poi lo stesso con `curiosa`, `infastidita`, `spaventata`, `triste` e `assonnata`.

Librerie Python usate: `aiohttp`, `psutil`, `wyoming`, `piper-tts`, `bleak`, `pyezvizapi`.

## Chiavi
Non sono nel repository e non vanno mai aggiunte:
- `~/skynet-chiosco/schermo/token`: token di Home Assistant.
- `~/skynet-chiosco/nuvola/chiave-groq`, `schermo/chiave-tomtom` e `schermo/chiave-telefono`: facoltative.
- `~/skynet-chiosco/foto/token-ordina` e `token-schermi`: chiavi di PhotoPrism.
- `HASS_TOKEN` in `~/jarvis-voce/.env` e `PHOTOPRISM_ADMIN_PASSWORD` per PhotoPrism.
- Sul PC, la voce `home-assistant` in `~/.claude.json`: `ha.js` legge da lì indirizzo e token.

Prima di pubblicare una tua modifica lancia `./controlla-segreti.sh`.

## Sicurezza
- Non aprire porte del router verso Skynet: da fuori casa usa una VPN.
- Gli script `skynet_pc_decidi` e `skynet_impara_decidi` eseguono le azioni confermate: non esporli mai all'assistente vocale.
- I backup di Home Assistant creati da `installa-backup.js` non sono cifrati e contengono le chiavi.

## Licenza e crediti
Codice con licenza MIT, vedi `LICENSE`.
- La grafica parte da [J.A.R.V.I.S. MARK II](https://github.com/AndreaBuzzatti/jarvis), licenza MIT in `pc/schermo/web/LICENSE-jarvis-mark2.txt`.
- Carattere Orbitron, SIL Open Font License in `pc/schermo/web/LICENSE-orbitron.txt`.
- Parola di attivazione: vedi `pc/parola/LICENSE-wakewords-collection.txt`. Il modello non è incluso.

Progetto amatoriale, senza alcun legame con i titolari del marchio Terminator.
