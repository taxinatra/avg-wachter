"""Detectoren voor Nederlandse persoonsgegevens.

Elke detector zoekt kandidaten met een patroon en houdt alleen kandidaten over
die de validatie halen (elfproef, mod-97, nummerplan). De score wordt daarna in
``engine.py`` bijgesteld op basis van de context.
"""

import re
from dataclasses import dataclass
from typing import Iterator, List

BSN = "bsn"
IBAN = "iban"
TELEFOON = "telefoon"
ADRES = "adres"
EMAIL = "email"
KVK = "kvk"

LABELS = {
    BSN: "BSN",
    IBAN: "IBAN",
    TELEFOON: "telefoonnummer",
    ADRES: "postcode met huisnummer",
    EMAIL: "e-mailadres",
    KVK: "KvK-nummer",
}


@dataclass
class Vondst:
    type: str
    start: int
    eind: int
    waarde: str  # genormaliseerde waarde, bijvoorbeeld zonder spaties
    score: float
    testgegeven: bool = False

    @property
    def label(self) -> str:
        return LABELS.get(self.type, self.type)


# --- BSN -------------------------------------------------------------------

def elfproef_bsn(cijfers: str) -> bool:
    """Elfproef voor BSN: 9*d1 + 8*d2 + ... + 2*d8 - 1*d9 is deelbaar door 11."""
    if len(cijfers) == 8:
        cijfers = "0" + cijfers
    if len(cijfers) != 9 or not cijfers.isdigit():
        return False
    if cijfers == "000000000":
        return False
    totaal = sum(int(c) * w for c, w in zip(cijfers[:8], range(9, 1, -1)))
    totaal -= int(cijfers[8])
    return totaal % 11 == 0


# 9 cijfers aaneen, of in de gangbare notaties 1234.56.782 en 123 456 782.
_BSN_RE = re.compile(
    r"(?<![\w.-])(?<!\d,)(\d{4}\.\d{2}\.\d{3}|\d{3} \d{3} \d{3}|\d{9}|\d{8})(?![\w]|[.-]\d|,\d{1,2}(?!\d))"
)

BSN_TESTNUMMERS = {"111222333", "123456782"}


def vind_bsn(tekst: str) -> Iterator[Vondst]:
    for m in _BSN_RE.finditer(tekst):
        ruw = m.group(1)
        cijfers = re.sub(r"\D", "", ruw)
        if not elfproef_bsn(cijfers):
            continue
        if len(cijfers) == 8:
            cijfers = "0" + cijfers
            basis = 0.3  # 8 cijfers alleen met sterke context
        elif ruw != cijfers:
            basis = 0.65  # notatie met punten of spaties is typisch voor een BSN
        else:
            basis = 0.5
        yield Vondst(BSN, m.start(1), m.end(1), cijfers, basis, cijfers in BSN_TESTNUMMERS)


# --- IBAN ------------------------------------------------------------------

# Lengte van het IBAN per land (EU/EER en buurlanden).
IBAN_LENGTES = {
    "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22,
    "DK": 18, "EE": 20, "ES": 24, "FI": 18, "FR": 27, "GB": 22, "GR": 27,
    "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20,
    "LU": 20, "LV": 21, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25,
    "RO": 24, "SE": 24, "SI": 19, "SK": 24,
}

IBAN_TESTNUMMERS = {
    "NL91ABNA0417164300", "NL02ABNA0123456789", "NL20INGB0001234567",
    "NL69INGB0123456789", "NL44RABO0123456789", "NL18RABO0123459876",
    "DE89370400440532013000", "BE68539007547034", "GB82WEST12345698765432",
    "FR1420041010050500013M02606",
}

# Bankcodes van banken die NL-rekeningen uitgeven (BIC-prefix). Onbekende code: lagere score.
NL_BANKCODES = {
    "ABNA", "ADYB", "AEGO", "ANDL", "ARBN", "ARSN", "ASNB", "ATBA", "BCDM", "BCIT", "BICK", "BINK",
    "BITS", "BKCH", "BKMG", "BLGW", "BMEU", "BNDA", "BNGH", "BNPA", "BOFA", "BOFS", "BOTK", "BUNQ",
    "CHAS", "CITC", "CITI", "COBA", "DEUT", "DHBN", "DLBK", "DNIB", "EBUR", "FBHL", "FLOR", "FRGH",
    "FRNX", "FTSB", "FVLB", "GILL", "HAND", "HHBA", "HSBC", "ICBK", "INGB", "ISAE", "ISBK", "KABA",
    "KASA", "KNAB", "KOEX", "KRED", "LOCY", "LOYD", "LPLN", "MHCB", "MOYO", "NNBA", "NWAB", "PCBC",
    "RABO", "RBRB", "RGGI", "SNSB", "SOGE", "TRIO", "UBSW", "UGBI", "VOWA", "YOUR", "ZWLB",
}

_IBAN_START_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{2})(\d{2})")


def mod97(iban: str) -> bool:
    herschikt = iban[4:] + iban[:4]
    try:
        getal = "".join(str(int(c, 36)) for c in herschikt)
    except ValueError:
        return False
    return int(getal) % 97 == 1


def vind_iban(tekst: str) -> Iterator[Vondst]:
    for m in _IBAN_START_RE.finditer(tekst):
        land = m.group(1).upper()
        lengte = IBAN_LENGTES.get(land)
        if not lengte:
            continue
        # Loop vanaf het begin tekens af (spaties overslaan) tot de juiste lengte.
        tekens: List[str] = []
        i = m.start()
        while i < len(tekst) and len(tekens) < lengte:
            c = tekst[i]
            if c.isalnum() and c.isascii():
                tekens.append(c.upper())
            elif c == " " and tekens and i + 1 < len(tekst) and tekst[i + 1].isalnum():
                pass
            else:
                break
            i += 1
        if len(tekens) != lengte:
            continue
        if i < len(tekst) and tekst[i].isalnum():
            continue  # loopt door: geen los IBAN
        iban = "".join(tekens)
        if land == "NL" and not re.fullmatch(r"NL\d{2}[A-Z]{4}\d{10}", iban):
            continue
        if not mod97(iban):
            continue
        if land == "NL":
            score = 0.9 if iban[4:8] in NL_BANKCODES else 0.65
        else:
            score = 0.85
        yield Vondst(IBAN, m.start(), i, iban, score, iban in IBAN_TESTNUMMERS)


# --- Telefoon --------------------------------------------------------------

_SEP = r"[ .\-]?"
_TEL_RE = re.compile(
    r"(?<![\w+])((?:\+31|0031)" + _SEP + r"(?:\(0\)" + _SEP + r")?|0)"
    r"(\d(?:" + _SEP + r"\d){8})(?![\w]|[.-]\d|,\d{1,2}(?!\d))"
)


def vind_telefoon(tekst: str) -> Iterator[Vondst]:
    for m in _TEL_RE.finditer(tekst):
        nationaal = re.sub(r"\D", "", m.group(2))
        if len(nationaal) != 9 or nationaal[0] == "0":
            continue
        internationaal = m.group(1) != "0"
        heeft_scheiding = bool(re.search(r"[ .\-]", m.group(0)))
        if nationaal.startswith("6"):
            if nationaal[1] == "6":  # 066: semafoonnummers, niet persoonlijk
                continue
            score = 0.75
        elif nationaal.startswith(("800", "900", "906", "909")):
            continue  # servicenummers
        elif nationaal.startswith(("85", "88")):
            score = 0.4  # bedrijfsnummers
        elif nationaal.startswith("97"):
            continue  # machine-tot-machine
        else:
            score = 0.55
        if internationaal or heeft_scheiding:
            score += 0.1
        yield Vondst(TELEFOON, m.start(), m.end(), "0" + nationaal, min(score, 0.95))


# --- Postcode + huisnummer -------------------------------------------------

_POSTCODE_RE = re.compile(r"(?<![\w])([1-9]\d{3})( ?)([A-Z]{2}|[a-z]{2})(?![\w])")
_HUISNR_ERVOOR_RE = re.compile(
    r"([A-Za-zÀ-ÿ][\w'À-ÿ.\-]*(?: [\w'À-ÿ.\-]+){0,3}) (\d{1,5}(?: ?[a-zA-Z]\b|[\-/]\d{1,4}|-?[A-Za-z]{1,3}\d?)?)[,\s]{1,3}$"
)
_HUISNR_ERNA_RE = re.compile(r"^[,\s]{1,3}(?:nr\.?|huisnummer)?\s?(\d{1,5}[a-zA-Z]?)(?![\w])", re.I)


def vind_adres(tekst: str) -> Iterator[Vondst]:
    for m in _POSTCODE_RE.finditer(tekst):
        letters = m.group(3).upper()
        if letters in ("SA", "SD", "SS"):
            continue
        if m.group(3).islower() and m.group(2):
            continue  # "1234 ab" met spatie en kleine letters: meestal geen postcode
        postcode = m.group(1) + " " + letters
        start, eind = m.start(), m.end()
        ervoor = _HUISNR_ERVOOR_RE.search(tekst[max(0, start - 60):start])
        erna = _HUISNR_ERNA_RE.match(tekst[eind:eind + 20])
        if ervoor:
            start = start - (len(tekst[max(0, m.start() - 60):m.start()]) - ervoor.start())
            yield Vondst(ADRES, start, eind, postcode + " " + ervoor.group(2), 0.8)
        elif erna:
            yield Vondst(ADRES, start, eind + erna.end(), postcode + " " + erna.group(1), 0.75)
        else:
            # Alleen een postcode: laag risico, wordt meestal niet gemeld.
            yield Vondst(ADRES, start, eind, postcode, 0.3)


# --- E-mail ----------------------------------------------------------------

_EMAIL_RE = re.compile(r"(?<![\w.%+-])([A-Za-z0-9][A-Za-z0-9._%+-]{0,63})@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24})(?![\w-])")
_ALGEMEEN = {"info", "noreply", "no-reply", "support", "contact", "sales", "admin", "hallo", "hello",
             "service", "klantenservice", "administratie", "facturen", "privacy", "team", "office"}
_TESTDOMEINEN = ("example.com", "example.org", "example.net", "voorbeeld.nl", "test.nl", "localhost")


def vind_email(tekst: str) -> Iterator[Vondst]:
    for m in _EMAIL_RE.finditer(tekst):
        lokaal, domein = m.group(1).lower(), m.group(2).lower()
        if domein.endswith((".png", ".jpg", ".svg", ".gif", ".webp")):
            continue  # bestandsnamen als logo@2x.png
        test = domein in _TESTDOMEINEN or domein.endswith(_TESTDOMEINEN)
        score = 0.35 if lokaal in _ALGEMEEN else 0.7
        yield Vondst(EMAIL, m.start(), m.end(), m.group(0).lower(), score, test)


# --- KvK-nummer ------------------------------------------------------------

# Een KvK-nummer heeft geen openbaar controlegetal; zonder contextwoord blijft de score laag.
_KVK_RE = re.compile(r"(?<![\w.-])(?<!\d,)(\d{8})(?![\w]|[.-]\d|,\d{1,2}(?!\d))")


def vind_kvk(tekst: str) -> Iterator[Vondst]:
    for m in _KVK_RE.finditer(tekst):
        yield Vondst(KVK, m.start(1), m.end(1), m.group(1), 0.2)


ALLE_DETECTOREN = (vind_bsn, vind_iban, vind_telefoon, vind_adres, vind_email, vind_kvk)
