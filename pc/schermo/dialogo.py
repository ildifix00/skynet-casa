"""Dialogo sulle notifiche: cosa chiede Skynet e come capisce la risposta. Solo testo, nessun collegamento."""
import re, unicodedata
def piano(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())
def invito(n): return "Hai una notifica. La leggo o la cancello?" if n == 1 else f"Hai {n} notifiche. Le leggo o le cancello?"
NIENTE = re.compile(r"^(|grazie( mille| a tutti)?|ciao( a tutti)?|sottotitoli.*|iscrivetevi.*)$")      # silenzio, o parole che Whisper inventa nel silenzio
NO = re.compile(r"^(no( no)?( grazie)?|niente|nulla|nessuna delle due|basta( cosi)?|stop|dopo|piu tardi|magari dopo|non (ora|adesso)|lascia (stare|perdere)|va bene cosi|(no )?non (l[ea] )?(legg|cancell|elimin)\w+.*|no (dopo|lascia\w*( stare)?|basta))$")
SI = re.compile(r"^(si|certo|certamente|ok|okay|va bene|vai|dai|volentieri|continua|avanti|sentiamo)( (si|grazie|dai|vai|certo|pure|per favore))*$")
COSA = r"(tutt[eoi]( quante)?|le notifiche|la notifica|notifiche|i messaggi|il messaggio|messaggi|pure|per favore|grazie|adesso|subito)"
LEGGI = re.compile(rf"^((si|certo|ok|va bene|dai|vai) )*(leggi(mi|me)?(l[ea])?|me l[ea] leggi|leggere|le leggi)( {COSA})*( (e )?(poi )?(cancell|elimin)\w+( {COSA})*)?$")
VIA = re.compile(rf"^((si|no|certo|ok|va bene|dai|vai) )*(cancell(a|ale|ala|ami|amele|are)|elimin(a|ale|ala|ami|amele|are)|svuota(le)?|butta(le)?( via)?|le cancelli|le elimini|togli(le)?)( {COSA})*$")
def capisci(t):
    """niente, no, leggi, cancella, entrambe; None se la frase parla d'altro e va trattata come una richiesta normale."""
    p = piano(t)
    if NIENTE.match(p): return "niente"
    if NO.match(p): return "no"
    if LEGGI.match(p): return "entrambe" if re.search(r"cancell|elimin", p) else "leggi"
    if VIA.match(p): return "cancella"
    return "leggi" if SI.match(p) else None
# Frasi sulla casa che capisce solo il modello: devono cominciare come una richiesta e nominare qualcosa che Skynet gestisce. Serve a non rispondere alla TV.
INIZIO = re.compile(r"^((e|ma|ok|poi|senti|allora|anche|adesso|ora|per favore) )*(accend\w*|speg\w*|mett\w*|togli\w*|alza\w*|abbass\w*|aument\w*|riduci|impost\w*|regol\w*|chiud\w*|apri\w*|cancell\w*|elimin\w*|legg\w*|ricord\w*|crea\w*|aggiungi\w*|appunta\w*|avvia\w*|attiva\w*|disattiva\w*|blocca\w*|ferma\w*|riproduci|cerca\w*|mostra\w*|fammi|dimmi|puoi|potresti|vorrei|voglio|posso|devo|che|quant[oaie]|qual[ei]?|com e|come|cosa|c e|ci sono|ho|hai|quando|dove|a che|da (qua|qui|casa)|per andare|piove\w*|e? ?(domani|dopodomani|stasera) (piove\w*|che tempo))\b")
CASA = re.compile(r"\b(luc[ei]|camera|salottino|corridoio|scal[ae]|pres[ae]|stampante|channel|canale (1|2|uno|due)|musica|canzon[ei]|brano|volume|spotify|meteo|che tempo fa(ra)?|piov\w+|pioggia|temperatura|gradi|ore sono|che or[ae]|notific\w+|messagg\w+|promemoria|ricordami|sveglia|timer|appunt\w*|notizie|luna|schermo|luminosita|traffico|strada|in (macchina|auto)|ristorante|pizzeria|mangiare (al|alla|ai|da)|e aperto|computer|pc|desktop|cartella|telecamer\w+|foto|batteri[ae]|raspberry|scenario)\b")
def di_casa(t): p = piano(t); return len(p.split()) <= 16 and bool(INIZIO.match(p) and CASA.search(p))
def lettura(r):
    """Da script.skynet_leggi_notifiche a una frase; vero se ne restano altre da leggere."""
    l, restano = r.get("notifiche") or [], int(r.get("restano") or 0)
    if not l: return "Non hai notifiche nuove.", False
    pezzi = []
    for n in l:
        t = " ".join(str(n.get("testo") or "").split()); t = t if len(t) <= 160 else t[:159] + "…"
        pezzi.append(f"{n.get('da', '')}: {t}" + ("" if re.search(r"[.!?…]$", t) else "."))
    if restano: pezzi.append(("Ne resta una." if restano == 1 else f"Ne restano {restano}.") + " Continuo?")
    return " ".join(pezzi), restano > 0
