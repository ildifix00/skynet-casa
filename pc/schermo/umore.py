"""L'umore di Skynet: nasce da fatti veri (rientro, lodi, silenzio, guasti, notte) e cambia solo globo e tono di voce, mai quello che fa.
"voce" può differire per pochi secondi da "globo": il tocco sul globo lo disegna già la pagina, qui arriva solo per il tono."""
import re
ORA = 3600
LODE = re.compile(r"\b(brava|bravissima|ben fatto|ottimo lavoro|ti voglio bene|sei (la migliore|forte|grande|grandiosa|fantastica|gentile|simpatica|bella))\b", re.I)
INSULTO = re.compile(r"\b(stupida|scema|cretina|idiota|deficiente|stai zitta|fai schifo|sei (inutile|antipatica|lenta)|non capisci (niente|nulla|un))\b", re.I)
def tono(t):
    """Come è stata trattata: serve solo all'umore. Si scrive la categoria, non la frase."""
    if not t.strip() or t == "hey skynet": return None
    return "insulto" if INSULTO.search(t) and not re.search(r"\bnon sei\b", t, re.I) else "lode" if LODE.search(t) and not re.search(r"\bnon\b", t, re.I) else "parla"
TEMPI = {"lode": ("felice", 300), "rientro": ("felice", 600), "insulto": ("infastidita", 120)}
UMORI = ("serena", "felice", "curiosa", "infastidita", "spaventata", "triste", "assonnata")
TOCCHI = ("felice", "infastidita", "spaventata")
class Umore:
    def __init__(s, ora, ultima=None): s.ultima, s.temp, s.fino, s.tocco, s.tocco_fino, s.guasto_da = ultima or ora, None, 0, None, 0, None
    def evento(s, tipo, ora):
        if tipo in ("parla", "lode", "insulto"):
            muta, s.ultima = ora - s.ultima, ora
            if tipo == "parla" and muta > 3 * ORA and ora >= s.fino: s.temp, s.fino = "curiosa", ora + 180
        if tipo in TEMPI: s.temp, s.fino = TEMPI[tipo][0], ora + TEMPI[tipo][1]
    def tocca(s, umore, ora):
        if umore in TOCCHI: s.tocco, s.tocco_fino = umore, ora + 20
    def guasti(s, n, ora): s.guasto_da = (s.guasto_da or ora) if n else None
    def globo(s, ora, h):
        if ora < s.fino: return s.temp
        if (h >= 23 or h < 7) and ora - s.ultima > 600: return "assonnata"
        if ora - s.ultima > 24 * ORA or (s.guasto_da and ora - s.guasto_da < 2 * ORA): return "triste"      # un guasto che dura giorni non la tiene triste per giorni
        return "serena"
    def voce(s, ora, h): return s.tocco if ora < s.tocco_fino else s.globo(ora, h)
