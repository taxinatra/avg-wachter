"""Motor: zoekt, weegt de context, en maskeert of anonimiseert vondsten.

De motor weet niets van Claude Code. Hij krijgt tekst en geeft vondsten terug.
"""

import bisect
import hashlib
import re
from typing import Dict, Iterable, List, Optional

from .detectors import ALLE_DETECTOREN, ADRES, BSN, EMAIL, IBAN, KVK, TELEFOON, Vondst

# Woorden vlak voor of na een waarde die de kans op een echt persoonsgegeven verhogen.
POSITIEF = {
    BSN: ("bsn", "burgerservicenummer", "burgerservice", "sofinummer", "sofi-nummer", "sofi"),
    IBAN: ("iban", "rekening", "rekeningnummer", "bankrekening", "betaal", "overmaken", "t.n.v", "tnv"),
    TELEFOON: ("tel", "telefoon", "mobiel", "gsm", "bel ", "bellen", "whatsapp", "nummer", "phone", "contact"),
    ADRES: ("adres", "woont", "woonachtig", "postcode", "straat"),
    EMAIL: ("mail", "e-mail", "email"),
    KVK: ("kvk", "kamer van koophandel", "handelsregister"),
}
# Woorden die op een persoon wijzen, voor alle typen.
PERSOON = (
    "klant", "client", "cliënt", "patiënt", "patient", "werknemer", "medewerker",
    "huurder", "leerling", "naam", "geboren", "geboortedatum", "dhr", "mevr", "de heer", "mevrouw",
)
# Woorden die wijzen op een technisch of zakelijk nummer.
NEGATIEF = (
    "order", "bestel", "factuur", "invoice", "artikel", "sku", "ticket", "versie", "version",
    "build", "hash", "timestamp", "ref", "kenmerk", "zaaknummer", "dossiernummer", "id=", "id:", "uuid", "port",
)

VENSTER_VOOR = 40
VENSTER_NA = 20


def _koppen(tekst: str):
    """Scheidingsteken en kolomkoppen als de tekst een CSV/TSV met kopregel lijkt, anders None."""
    kopregel = tekst[:tekst.find("\n")] if "\n" in tekst else ""
    scheiding = max(",;\t|", key=kopregel.count) if kopregel else ","
    if kopregel.count(scheiding) < 1:
        return None
    return scheiding, kopregel.split(scheiding), len(kopregel)


def _context(tekst: str, v: Vondst, koppen) -> str:
    ctx = tekst[max(0, v.start - VENSTER_VOOR):v.start] + " " + tekst[v.eind:v.eind + VENSTER_NA]
    if koppen and v.start > koppen[2]:
        # shortcut: telt scheidingstekens ook binnen aanhalingstekens; goed genoeg voor de meeste exports.
        scheiding, kop, _ = koppen
        kolom = tekst.count(scheiding, tekst.rfind("\n", 0, v.start) + 1, v.start)
        ctx += " " + (kop[kolom] if kolom < len(kop) else "")
    return ctx.lower()


def _weeg(tekst: str, v: Vondst, koppen=None, losse_bsn: bool = True) -> float:
    ctx = _context(tekst, v, koppen)
    score = v.score
    if any(w in ctx for w in POSITIEF.get(v.type, ())):
        score += {BSN: 0.35, KVK: 0.6}.get(v.type, 0.15)
    if v.type == BSN and "kvk" in ctx:
        score -= 0.3
    if any(w in ctx for w in PERSOON):
        score += 0.2 if v.type == BSN else 0.1
    if any(w in ctx for w in NEGATIEF):
        score -= 0.3
    # Een getal midden in code, zoals een hexstring of een pad, is zelden een BSN.
    links = tekst[max(0, v.start - 2):v.start]
    rechts = tekst[v.eind:v.eind + 2]
    if v.type in (BSN, TELEFOON) and (re.search(r"[/_#=:]$", links) or re.match(r"^[/_]", rechts)):
        score -= 0.2
    # A bare nine-digit number that passes the check, with no clue either way: warn, never block.
    if losse_bsn and v.type == BSN and score == v.score == 0.5:
        score = 0.6
    return max(0.0, min(score, 1.0))


def waarde_hash(waarde: str) -> str:
    return "sha256:" + hashlib.sha256(waarde.encode("utf-8")).hexdigest()


def scan(tekst: str, toegestaan: Iterable[str] = (), losse_bsn: bool = True) -> List[Vondst]:
    """Geef alle vondsten in de tekst terug, met bijgestelde score, zonder overlap."""
    toegestaan = set(toegestaan)
    vondsten: List[Vondst] = []
    koppen = _koppen(tekst)
    for detector in ALLE_DETECTOREN:
        for v in detector(tekst):
            if waarde_hash(v.waarde) in toegestaan:
                continue
            v.score = _weeg(tekst, v, koppen, losse_bsn)
            vondsten.append(v)

    # Bij overlap wint de vondst met de hoogste score.
    vondsten.sort(key=lambda v: (-v.score, v.start))
    gekozen: List[Vondst] = []
    starts: List[int] = []  # gesorteerde, niet-overlappende intervallen
    for v in vondsten:
        i = bisect.bisect_left(starts, v.start)
        if i > 0 and gekozen[i - 1].eind > v.start:
            continue
        if i < len(starts) and starts[i] < v.eind:
            continue
        starts.insert(i, v.start)
        gekozen.insert(i, v)

    # Veel vondsten van hetzelfde type versterken elkaar (een export, een lijst).
    per_type: Dict[str, int] = {}
    for v in gekozen:
        if v.score >= 0.45:
            per_type[v.type] = per_type.get(v.type, 0) + 1
    for v in gekozen:
        if per_type.get(v.type, 0) >= 3 and v.score >= 0.45:
            v.score = min(1.0, v.score + 0.15)

    gekozen.sort(key=lambda v: v.start)
    return gekozen


def maskeer(v: Vondst) -> str:
    """Laat genoeg zien om de vondst te herkennen, maar niet de waarde zelf."""
    w = v.waarde
    if v.type == IBAN:
        return w[:4] + " " + w[4:8] + " " + "•" * (len(w) - 11) + w[-3:]
    if v.type == ADRES:
        return w[:2] + "•• ••" + (" •" if w.count(" ") >= 2 else "")
    if v.type == TELEFOON:
        return w[:2] + "•" * (len(w) - 4) + w[-2:]
    return "•" * (len(w) - 3) + w[-3:]


def anonimiseer(tekst: str, vondsten: List[Vondst], labels: Optional[Dict[str, str]] = None) -> str:
    """Vervang elke vondst door een plaatshouder. Dezelfde waarde krijgt hetzelfde label,
    ook over meerdere teksten heen als je hetzelfde labels-dict meegeeft."""
    labels = {} if labels is None else labels
    tellers: Dict[str, int] = {}
    for label in labels.values():
        t = label[1:label.rindex("-")].lower()
        tellers[t] = tellers.get(t, 0) + 1
    stukken: List[str] = []
    positie = 0
    for v in sorted(vondsten, key=lambda v: v.start):
        sleutel = v.type + ":" + v.waarde
        if sleutel not in labels:
            tellers[v.type] = tellers.get(v.type, 0) + 1
            labels[sleutel] = "[%s-%d]" % (v.type.upper(), tellers[v.type])
        stukken.append(tekst[positie:v.start])
        stukken.append(labels[sleutel])
        positie = v.eind
    stukken.append(tekst[positie:])
    return "".join(stukken)


def samenvatting(vondsten: List[Vondst]) -> str:
    """Bijvoorbeeld: '2× BSN, 1× IBAN'. Bevat nooit waarden."""
    tellen: Dict[str, int] = {}
    labels: Dict[str, str] = {}
    for v in vondsten:
        tellen[v.type] = tellen.get(v.type, 0) + 1
        labels[v.type] = v.label
    return ", ".join("%d× %s" % (n, labels[t]) for t, n in tellen.items())


def filter_op_score(vondsten: List[Vondst], drempel: float) -> List[Vondst]:
    return [v for v in vondsten if v.score >= drempel]



PLAATSHOUDER_RE = re.compile(r"\[(?:BSN|IBAN|TELEFOON|ADRES|EMAIL|KVK)-\d+\]")
