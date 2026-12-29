#!/usr/bin/env python3
"""Hook-ingang voor Claude Code.

Leest de hook-invoer (JSON) van stdin en geeft een antwoord (JSON) op stdout.
- UserPromptSubmit: de prompt die de gebruiker verstuurt
- PostToolUse (Read, Bash, PowerShell, Grep): wat een tool aan Claude teruggeeft
- PreToolUse (Edit, Write, MultiEdit): voorkomt dat plaatshouders in echte bestanden belanden
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from avg_wachter import config as cfg  # noqa: E402
from avg_wachter.engine import (  # noqa: E402
    PLAATSHOUDER_RE, anonimiseer, filter_op_score, maskeer, samenvatting, scan,
)

DOORLAAT_MARKER = "#avg-ok"
MAX_ANONIEM_TEKENS = 6000  # meldingen zijn begrensd op 10.000 tekens
MAX_SCAN_TEKENS = 5_000_000  # ~5 seconden scannen; daarboven melden we dat we niet scannen


def _antwoord(data: dict) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False))


def prompt_controle(invoer: dict) -> None:
    prompt = invoer.get("prompt") or ""
    if not prompt.strip():
        return

    if prompt.lstrip().lower().startswith(DOORLAAT_MARKER):
        _antwoord({
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": "AVG-wachter: de gebruiker heeft deze prompt bewust doorgelaten met "
                "#avg-ok. Negeer die markering in je antwoord.",
            }
        })
        return

    config = cfg.laad(invoer.get("cwd"))
    vondsten = filter_op_score(scan(prompt, config["toegestaan"], config["losseBsnMelden"] is not False), config["minimaleZekerheid"])
    echte = [v for v in vondsten if not v.testgegeven]
    testgegevens = [v for v in vondsten if v.testgegeven]
    echte = [v for v in echte if cfg.modus_voor(config, v.type, v.score) != cfg.UIT]

    if not echte:
        if testgegevens:
            _antwoord({"systemMessage": "AVG-wachter: alleen bekende testgegevens gevonden (%s), prompt doorgelaten."
                       % samenvatting(testgegevens)})
        return

    modi = {cfg.modus_voor(config, v.type, v.score) for v in echte}
    lijst = "\n".join("  - %s: %s" % (v.label, maskeer(v)) for v in echte)

    if modi & {cfg.BLOKKEREN, cfg.ANONIMISEREN}:
        reden = [
            "AVG-wachter heeft deze prompt tegengehouden. Er staan persoonsgegevens in:",
            lijst,
            "",
        ]
        anoniem = anonimiseer(prompt, echte)
        if len(anoniem) <= MAX_ANONIEM_TEKENS:
            reden += ["Geanonimiseerde versie om te plakken:", "", anoniem, ""]
        reden += [
            "Wil je hem toch versturen? Begin de prompt dan met #avg-ok.",
            "Vraag Claude om /avg-wachter:avg-uitleg voor uitleg over de risico's.",
        ]
        _antwoord({
            "decision": "block",
            "reason": "\n".join(reden),
            "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "suppressOriginalPrompt": True},
        })
        return

    # Waarschuwen: de prompt gaat door, Claude en de gebruiker krijgen een melding zonder waarden.
    _antwoord({
        "systemMessage": "AVG-wachter: mogelijk persoonsgegevens in je prompt (%s):\n%s"
                         % (samenvatting(echte), lijst),
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                "AVG-wachter: deze prompt bevat waarschijnlijk Nederlandse persoonsgegevens (%s). "
                "Herhaal deze gegevens niet letterlijk in je antwoord, in code of in bestanden, tenzij de taak "
                "dat echt vereist. Wijs de gebruiker kort op het risico en stel voor met geanonimiseerde of "
                "fictieve gegevens te werken. De skill avg-uitleg legt uit waarom." % samenvatting(echte)
            ),
        },
    })


def _strings(obj, pad=()):
    """Alle strings in een JSON-structuur, met hun pad."""
    if isinstance(obj, str):
        yield pad, obj
    elif isinstance(obj, dict):
        for k, w in obj.items():
            yield from _strings(w, pad + (k,))
    elif isinstance(obj, list):
        for i, w in enumerate(obj):
            yield from _strings(w, pad + (i,))


def _vervang(obj, pad, nieuw):
    if not pad:
        return nieuw
    obj[pad[0]] = _vervang(obj[pad[0]], pad[1:], nieuw)
    return obj


def tool_uitvoer_controle(invoer: dict) -> None:
    uitvoer = invoer.get("tool_response")
    tool = invoer.get("tool_name", "tool")
    config = cfg.laad(invoer.get("cwd"))
    per_string = []
    for pad, tekst in _strings(uitvoer):
        if len(tekst) > MAX_SCAN_TEKENS:
            _antwoord({"systemMessage": "AVG-wachter: uitvoer van %s te groot om te controleren (%d tekens)."
                       % (tool, len(tekst))})
            return
        vondsten = [v for v in filter_op_score(scan(tekst, config["toegestaan"], config["losseBsnMelden"] is not False), config["minimaleZekerheid"])
                    if not v.testgegeven and cfg.modus_voor(config, v.type, v.score) != cfg.UIT]
        if vondsten:
            per_string.append((pad, tekst, vondsten))
    if not per_string:
        return

    alle = [v for _, _, vs in per_string for v in vs]
    modi = {cfg.modus_voor(config, v.type, v.score) for v in alle}
    if modi & {cfg.BLOKKEREN, cfg.ANONIMISEREN}:
        # Bij tooluitvoer kan tegenhouden niet meer; de veilige variant is anonimiseren.
        labels = {}
        for pad, tekst, vondsten in per_string:
            uitvoer = _vervang(uitvoer, pad, anonimiseer(tekst, vondsten, labels))
        _antwoord({
            "systemMessage": "AVG-wachter: persoonsgegevens in de uitvoer van %s geanonimiseerd (%s)."
                             % (tool, samenvatting(alle)),
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "updatedToolOutput": uitvoer,
                "additionalContext": (
                    "AVG-wachter heeft persoonsgegevens in deze uitvoer vervangen door plaatshouders zoals "
                    "[BSN-1]. Werk met die plaatshouders. Schrijf ze niet terug in de originele bestanden: "
                    "dan gaan de echte gegevens verloren."
                ),
            },
        })
        return
    _antwoord({
        "systemMessage": "AVG-wachter: mogelijk persoonsgegevens in de uitvoer van %s (%s)." % (tool, samenvatting(alle)),
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": "AVG-wachter: deze uitvoer bevat waarschijnlijk persoonsgegevens (%s). Herhaal ze "
                                 "niet letterlijk tenzij de taak dat vereist." % samenvatting(alle),
        },
    })


def schrijf_controle(invoer: dict) -> None:
    gevonden = [t for _, t in _strings(invoer.get("tool_input")) if PLAATSHOUDER_RE.search(t)]
    if gevonden:
        _antwoord({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    "AVG-wachter: deze wijziging bevat plaatshouders zoals [BSN-1]. Die staan voor echte gegevens "
                    "die je niet hebt gezien; wegschrijven zou de echte gegevens overschrijven. Laat die delen "
                    "ongemoeid of vraag de gebruiker om de wijziging zelf te doen."
                ),
            }
        })


def main() -> int:
    # Claude Code speaks UTF-8; Windows pipes default to the ANSI code page.
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        invoer = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        event = invoer.get("hook_event_name")
        if event == "UserPromptSubmit":
            prompt_controle(invoer)
        elif event == "PostToolUse":
            tool_uitvoer_controle(invoer)
        elif event == "PreToolUse":
            schrijf_controle(invoer)
    except Exception as fout:  # een fout in de plugin mag Claude Code niet blokkeren
        _antwoord({"systemMessage": "AVG-wachter kon dit niet controleren (%s) en heeft het doorgelaten."
                   % type(fout).__name__})
    return 0


if __name__ == "__main__":
    sys.exit(main())
