"""Sceglie tra il testo del Raspberry (preciso, ma conosce solo i comandi) e quello del PC (capisce tutto, ma storpia i comandi brevi)."""
import re, unicodedata
from difflib import SequenceMatcher
AZIONI = re.compile(r"^(conferma|confermo|spegni|spegnere|accendi|cancella|elimina|svuota|pulisci|togli|chiudi|apri|crea|creami|metti|aggiungi|imposta|alza|abbassa|aumenta|riduci|brano|canzone|traccia|prossim|successiv|precedente|pausa|riprendi|ferma|interrompi|silenzia|muta|attiva|disattiva|buonanotte|buona notte|vado|ricorda|avvia|blocca|sblocca|sistema|ordina)")
QUANDO = re.compile(r"\b(ogni|alle|alba|tramonto|mezzanotte|mezzogiorno|stasera|stanotte|domani|dopodomani|tra|fra|quando|appena|da sol[aeio]|tutti i giorni|tutte le (sere|mattine|notti)|automazione)\b")
SOGLIA = 0.45
RISPOSTE = {"si", "si grazie", "si leggile", "si leggimele", "leggile", "leggimele", "no", "no grazie", "cancellale", "eliminale", "si cancellale", "no cancellale", "continua", "basta"}      # le stesse di voce/frasi/it/risposte.yaml
INVENTATE = re.compile(r"^(grazie a tutti|grazie per la visione|grazie per l.ascolto|sottotitoli .*|iscrivetevi al canale.*)$")      # Whisper le scrive quando sente silenzio o musica
def piano(t):
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", " ", t).split()
NOME = re.compile(r"^\W*((ehi|hey|hei|ei|ehy|e i|ok|ciao)\W+)?(skynet|sky net|scainet|scai net|skaynet|easynet|skynette?)\b[\s,.;:!?]*", re.I)
DISPOSITIVI = [re.compile(r) for r in (r"\bcamera\b", r"\b(salott\w*|ufficio)\b", r"\b(corridoio|scal[ae])\b", r"\bstampante\b", r"\bpresa\b", r"\b(channel|canale|ciabatta) (1|uno)\b", r"\b(channel|canale|ciabatta) (2|due)\b")]
def quanti(t): return sum(bool(r.search(" ".join(piano(t)))) for r in DISPOSITIVI)
def senza_nome(t):
    """Toglie "hey Skynet" ripetuto davanti al comando; se c'è solo il nome resta "hey skynet", a cui si risponde riascoltando."""
    r, n = t, 0
    while n < 3 and (m := NOME.match(r)): r, n = r[m.end():], n + 1
    if n and not r.strip(" .,!?"): return "hey skynet"
    return re.sub(r"(?<!\d)[,;]\s*", " ", r) if n else r          # "accendi, corridoio" dopo aver ripreso fiato
def simili(a, b): return SequenceMatcher(None, "".join(piano(a)), "".join(piano(b)), autojunk=False).ratio()
def solo_nome(t, soglia=0.7): return 0 < len(piano(t)) <= 3 and len("".join(piano(t))) <= 12 and max(simili(t, n) for n in ("hey skynet", "skynet", "ei scainet", "scainet")) >= soglia      # "è scannet"
def scegli(casa, pc):
    """casa = testo del Raspberry, pc = testo del PC; pc None = PC non raggiungibile."""
    casa = senza_nome((casa or "").strip())
    if pc is None: return casa
    pc = senza_nome(pc.strip())
    if INVENTATE.match(" ".join(re.sub(r"[^\w' ]", " ", pc.lower()).split())): pc = ""
    if solo_nome(pc, 0.5 if casa.lower().strip(" .") == "hey skynet" else 0.7): return "hey skynet"
    if " ".join(piano(casa)) in RISPOSTE: return pc                                    # parole troppo corte per fidarsi del Raspberry quando il PC ha sentito
    if not casa or not pc: return casa if casa and not AZIONI.match(casa.lower()) else pc     # il PC non ha sentito parole: nessuna azione
    if casa.lower().strip(" .") == "hey skynet": return pc                                    # il PC ha sentito qualcosa oltre al nome
    if "non" in piano(pc) and "non" not in piano(casa): return pc                             # "non spegnere" non deve diventare "spegni"
    if AZIONI.match(casa.lower()) and re.search(r"%|per ?cento", pc) and "cento" not in casa: return pc      # "accendi corridoio al 30%" non è "accendi corridoio"
    if AZIONI.match(casa.lower()) and QUANDO.search(" ".join(piano(pc))) and not QUANDO.search(" ".join(piano(casa))): return pc   # "spegni la presa alle 22" non deve spegnerla adesso
    if re.match(r"(accend|speg|attiva|disattiva)", casa.lower()) and quanti(pc) > max(1, quanti(casa)): return pc      # "accendi camera e salotto" non è "accendi camera"
    if re.match(r"(rinomina|(cambia|cambiare|dai)\b.{0,12}\bnome)\b", " ".join(piano(pc))): return pc      # "rinomina channel uno in…" non deve accenderlo
    if len(piano(pc)) > len(piano(casa)) + 4: return pc                                       # frase molto più lunga del comando
    return casa if simili(casa, pc) >= (SOGLIA if AZIONI.match(casa.lower()) else 0.25) else pc
