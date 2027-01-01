"""Modifiche all'interfaccia consentite a Skynet: elenco chiuso, valori controllati, sempre annullabili."""
import copy, re
BASE = {"colore": "#2ea8ff", "titoli": "#f0aa46", "globo": "#f0aa46", "sfondo": "#0a1d33", "titolo": "SKYNET", "sottotitolo": "MARK II", "nascosti": [], "testo": "normale", "stile": "", "spegnimento": 45, "luminosita": 100,
        "pulsanti": []}
COLORI = {"blu": "#2ea8ff", "azzurro": "#5cc8ff", "celeste": "#7fd8ff", "rosso": "#ff3b30", "verde": "#35f2a0", "giallo": "#ffd60a", "oro": "#f0aa46", "dorato": "#f0aa46", "arancione": "#ff8a1f", "viola": "#a970ff", "rosa": "#ff7ab8", "bianco": "#e9eef4", "argento": "#b9c3cf", "ciano": "#00d6d6", "turchese": "#2de0c8"}
TEMI = {"blu": ("blu", "oro", "oro", "#0a1d33"), "rosso": ("rosso", "arancione", "rosso", "#2a0707"), "terminator": ("rosso", "argento", "rosso", "#240505"), "verde": ("verde", "verde", "verde", "#06251a"), "oro": ("oro", "oro", "oro", "#2a1a05"), "viola": ("viola", "rosa", "viola", "#1a0a33"), "originale": ("blu", "oro", "oro", "#0a1d33"), "ghiaccio": ("celeste", "bianco", "celeste", "#0b2230")}
RIQUADRI = ("rete", "stato", "meteo", "avvisi", "casa", "telecamere", "globo", "ora", "pulsanti", "titolo")
ELEMENTI = ("tema", "colore", "colore_titoli", "colore_globo", "sfondo", "titolo", "sottotitolo", "mostra", "nascondi", "testo", "aggiungi_pulsante", "rimuovi_pulsante", "spegnimento", "luminosita", "annulla", "ripristina", "stato")
def colore(v):
    v = v.lower().strip()
    if re.fullmatch(r"#[0-9a-f]{6}", v): return v
    for k in COLORI:
        if re.search(rf"\b{k[:-1]}[a-z]?\b", v): return COLORI[k]
    raise ValueError("Colori disponibili: " + ", ".join(COLORI))
NUMERI = {"dieci": 10, "venti": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "sessanta": 60, "settanta": 70, "ottanta": 80, "novanta": 90, "cento": 100}
def luminosita(v, adesso):
    """Percentuale da "30", "trenta per cento", "massimo", "metà", "alza", "più scuro"... Mai sotto 10: lo schermo deve restare leggibile."""
    v = re.sub(r"per ?cento|%", "", v.lower()); c = re.search(r"\d+", v); p = next((n for k, n in NUMERI.items() if re.search(rf"\b{k}\b", v)), None)
    if c: p = int(c[0])
    elif p is None and re.search(r"massim|tutta|piena", v): p = 100
    elif p is None and re.search(r"minim", v): p = 10
    elif p is None and re.search(r"met[aà]", v): p = 50
    elif p is None and re.search(r"abbass|riduc|diminu|meno|scur|bass", v): p = adesso - 20
    elif p is None and re.search(r"alz|aument|più|piu|chiar|lumin|alt", v): p = adesso + 20
    if p is None: raise ValueError("Dimmi quanto, da 10 a 100")
    return max(10, min(100, p))
def scurisci(h): return "#" + "".join(f"{int(int(h[i:i + 2], 16) * .17):02x}" for i in (1, 3, 5))
def testo(v, n):
    v = re.sub(r"\s+", " ", re.sub(r"[<>\x00-\x1f]", "", v)).strip()[:n]
    if not v: raise ValueError("Manca il testo")
    return v
def cambia(d, elemento, valore):
    """Restituisce (nuovi dati, messaggio). d = {'ora': aspetto, 'prima': [aspetti precedenti]}"""
    ora, prima, v = copy.deepcopy(d["ora"]), d["prima"], str(valore or "").strip()
    if elemento == "stato": return d, "Aspetto attuale: " + ", ".join(f"{k} {ora.get(k, BASE[k])}" for k in ("titolo", "colore", "globo", "testo", "spegnimento", "luminosita")) + "; pulsanti " + ", ".join(p[0] for p in ora["pulsanti"]) + "; nascosti " + (", ".join(ora["nascosti"]) or "nessuno")
    if elemento == "annulla":
        if not prima: raise ValueError("Non ci sono modifiche da annullare")
        return {"ora": prima[-1], "prima": prima[:-1]}, "Ultima modifica annullata"
    if elemento == "ripristina": n, m = copy.deepcopy(BASE), "Aspetto originale ripristinato"
    else:
        n = ora
        if elemento == "tema":
            k = next((t for t in TEMI if t in v.lower()), "terminator" if "skynet" in v.lower() else None)
            if not k: raise ValueError("Temi disponibili: " + ", ".join(TEMI))
            c, t, g, s = TEMI[k]; n.update(colore=COLORI[c], titoli=COLORI[t], globo=COLORI[g], sfondo=s, stile="terminator" if k == "terminator" else "")
            if k == "terminator": n.update(titolo="SKYNET", sottotitolo="CYBERDYNE SYSTEMS")
            elif n["sottotitolo"] == "CYBERDYNE SYSTEMS": n["sottotitolo"] = BASE["sottotitolo"]
            m = f"Tema {k} attivato"
        elif elemento in ("colore", "colore_titoli", "colore_globo"): n[{"colore": "colore", "colore_titoli": "titoli", "colore_globo": "globo"}[elemento]] = colore(v); m = f"Colore cambiato in {v}"
        elif elemento == "sfondo": n["sfondo"] = "#000000" if "nero" in v.lower() else scurisci(colore(v)); m = f"Sfondo cambiato in {v}"
        elif elemento in ("titolo", "sottotitolo"): n[elemento] = testo(v, 18 if elemento == "titolo" else 30); m = f"{elemento.capitalize()} cambiato in {n[elemento]}"
        elif elemento in ("mostra", "nascondi"):
            k = next((r for r in RIQUADRI if r[:4] in v.lower()), None)
            if not k: raise ValueError("Riquadri disponibili: " + ", ".join(RIQUADRI))
            n["nascosti"] = [x for x in n["nascosti"] if x != k] + ([k] if elemento == "nascondi" else []); m = f"Riquadro {k} " + ("nascosto" if elemento == "nascondi" else "visibile")
        elif elemento == "testo":
            k = next((t for t in ("piccolo", "normale", "grande") if t[:5] in v.lower()), None)
            if not k: raise ValueError("Dimensioni: piccolo, normale, grande")
            n["testo"] = k; m = f"Testo {k}"
        elif elemento == "aggiungi_pulsante":
            nome, _, q = v.partition(":"); nome = testo(nome, 16); q = testo(q or nome, 160); n["pulsanti"] = [p for p in n["pulsanti"] if p[0].lower() != nome.lower()]
            if len(n["pulsanti"]) >= 6: raise ValueError("Ci sono già 6 pulsanti: prima rimuovine uno")
            n["pulsanti"].append([nome, q]); m = f"Pulsante {nome} aggiunto"
        elif elemento == "rimuovi_pulsante":
            r = [p for p in n["pulsanti"] if p[0].lower() != v.lower()]
            if len(r) == len(n["pulsanti"]): raise ValueError("Pulsanti presenti: " + ", ".join(p[0] for p in r))
            n["pulsanti"] = r; m = f"Pulsante {v} rimosso"
        elif elemento == "spegnimento":
            s = re.search(r"\d+", v)
            if not s: raise ValueError("Indica i secondi")
            n["spegnimento"] = max(15, min(3600, int(s[0]) * (60 if "minut" in v.lower() else 1))); m = f"Lo schermo si spegne dopo {n['spegnimento']} secondi"
        elif elemento == "luminosita":
            n["luminosita"] = luminosita(v, ora.get("luminosita", 100)); m = f"Luminosità dello schermo al {n['luminosita']} per cento" + {10: ", il minimo", 100: ", il massimo"}.get(n["luminosita"], "")
        else: raise ValueError("Modifiche possibili: " + ", ".join(ELEMENTI))
    return {"ora": n, "prima": (prima + [d["ora"]])[-10:]}, m
