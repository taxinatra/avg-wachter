#!/usr/bin/env python3
"""Opdrachtregel voor AVG-wachter.

  python3 cli.py scan <bestand>   toon vondsten (gemaskeerd) in een tekstbestand, of '-' voor stdin
  python3 cli.py hash <waarde>    maak een hash voor de lijst 'toegestaan' in de configuratie
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from avg_wachter import config as cfg  # noqa: E402
from avg_wachter.detectors import ALLE_DETECTOREN  # noqa: E402
from avg_wachter.engine import maskeer, scan, waarde_hash  # noqa: E402


def _normaliseer(waarde: str) -> str:
    for detector in ALLE_DETECTOREN:
        for v in detector(waarde):
            return v.waarde
    return waarde.strip()


def main(argv) -> int:
    if len(argv) < 3 or argv[1] not in ("scan", "hash"):
        print(__doc__.strip())
        return 2
    if argv[1] == "hash":
        print(waarde_hash(_normaliseer(argv[2])))
        return 0

    tekst = sys.stdin.read() if argv[2] == "-" else open(argv[2], encoding="utf-8", errors="replace").read()
    config = cfg.laad(os.getcwd())
    vondsten = scan(tekst, config["toegestaan"], config["losseBsnMelden"] is not False)
    gemeld = 0
    for v in vondsten:
        if v.score < config["minimaleZekerheid"]:
            continue
        gemeld += 1
        regel = tekst.count("\n", 0, v.start) + 1
        actie = "testgegeven" if v.testgegeven else cfg.modus_voor(config, v.type, v.score)
        print("regel %-5d %-24s %-22s zekerheid %.2f  %s" % (regel, v.label, maskeer(v), v.score, actie))
    if not gemeld:
        print("Geen persoonsgegevens gevonden.")
    return 1 if gemeld else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
