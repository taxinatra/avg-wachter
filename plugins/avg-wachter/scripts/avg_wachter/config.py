"""Instellingen: standaardwaarden, aangevuld met gebruikers- en projectbestand.

Volgorde (laatste wint): ingebouwd -> ~/.claude/avg-wachter.json -> <project>/.avg-wachter.json
"""

import json
import os
from typing import Any, Dict, Optional

WAARSCHUWEN = "waarschuwen"
BLOKKEREN = "blokkeren"
ANONIMISEREN = "anonimiseren"
UIT = "uit"
MODI = (WAARSCHUWEN, BLOKKEREN, ANONIMISEREN, UIT)

STANDAARD: Dict[str, Any] = {
    "standaardModus": WAARSCHUWEN,
    "modusPerType": {"bsn": BLOKKEREN, "iban": BLOKKEREN},
    # Onder deze score doet de plugin niets.
    "minimaleZekerheid": 0.6,
    # Blokkeren en anonimiseren alleen boven deze score; daaronder wordt het waarschuwen.
    "blokkeerZekerheid": 0.8,
    # sha256-hashes van waarden die altijd mogen (zie: cli.py hash <waarde>).
    "toegestaan": [],
}


def _lees(pad: str) -> Optional[Dict[str, Any]]:
    try:
        with open(pad, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def laad(cwd: Optional[str] = None) -> Dict[str, Any]:
    config = json.loads(json.dumps(STANDAARD))
    paden = [os.path.join(os.path.expanduser("~"), ".claude", "avg-wachter.json")]
    if cwd:
        paden.append(os.path.join(cwd, ".avg-wachter.json"))
    for pad in paden:
        data = _lees(pad)
        if not data:
            continue
        for sleutel, waarde in data.items():
            if sleutel == "modusPerType" and isinstance(waarde, dict):
                config["modusPerType"].update(waarde)
            elif sleutel == "toegestaan" and isinstance(waarde, list):
                config["toegestaan"].extend(waarde)
            else:
                config[sleutel] = waarde
    return config


def modus_voor(config: Dict[str, Any], type_: str, score: float) -> str:
    modus = config["modusPerType"].get(type_, config["standaardModus"])
    if modus not in MODI:
        modus = WAARSCHUWEN
    if modus in (BLOKKEREN, ANONIMISEREN) and score < config["blokkeerZekerheid"]:
        modus = WAARSCHUWEN
    return modus
