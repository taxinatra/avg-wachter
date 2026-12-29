# AVG-wachter

**Een Claude Code-plugin die Nederlandse persoonsgegevens tegenhoudt voordat ze naar Claude gaan**: in je prompt, in bestanden die Claude leest en in de uitvoer van commando's.

Generieke PII-scanners zoeken naar patronen. AVG-wachter controleert of een nummer ook echt klopt: een BSN moet de elfproef halen, een IBAN de mod-97-controle, een telefoonnummer het Nederlandse nummerplan. Daarna kijkt hij naar de woorden eromheen, zodat een ordernummer niet voor een BSN wordt aangezien.

```
> Mail de klant met BSN 725763863 over zijn aanvraag

AVG-wachter heeft deze prompt tegengehouden. Er staan persoonsgegevens in:
  - BSN: ••••••863

Geanonimiseerde versie om te plakken:

Mail de klant met BSN [BSN-1] over zijn aanvraag
```

## Wat hij herkent

| Gegeven | Controle | Standaard |
| --- | --- | --- |
| BSN | Elfproef, plus context (bsn, burgerservicenummer, klant ...) | Blokkeren; een los nummer van 9 cijfers zonder context: waarschuwen |
| IBAN | Mod-97 en lengte per land; NL-bankcodes | Blokkeren |
| Telefoonnummer | Nederlands nummerplan: 06, vast, +31/0031; servicenummers (0800/0900) genegeerd | Waarschuwen |
| Postcode met huisnummer | Geldige postcode (geen SA/SD/SS) met huisnummer ervoor of erna | Waarschuwen |
| E-mailadres | Persoonlijke adressen; info@, noreply@ en example.com tellen niet | Waarschuwen |
| KvK-nummer | Alleen met een woord als "KvK" ernaast (er bestaat geen controlegetal) | Waarschuwen |

In CSV-bestanden telt de kolomkop mee: een getal in de kolom `bsn` weegt zwaarder, in de kolom `order_id` lichter.

Bekende voorbeeldnummers (zoals `NL91ABNA0417164300` en `111222333`) worden herkend als testgegeven en nooit geblokkeerd.

**Waarschuwen**: de prompt gaat door. Je ziet een melding, en Claude krijgt het verzoek de gegevens niet te herhalen. Claude ziet daarbij alleen het *type* gegeven, nooit de waarde.

**Blokkeren**: de prompt wordt niet verstuurd. Je krijgt een geanonimiseerde versie om te plakken. Bewust toch versturen? Begin de prompt met `#avg-ok`.

**Bestanden en commando's** (Read, Bash, PowerShell, Grep): een tool heeft al gedraaid voordat de plugin de uitvoer ziet, dus blokkeren wordt hier anonimiseren. Claude krijgt `[BSN-1]` te zien in plaats van het nummer. Probeert Claude daarna een plaatshouder terug te schrijven in een bestand (Edit/Write), dan weigert de plugin dat, zodat je echte data heel blijft.

## Installeren

Vereist: Claude Code en Python 3.10 of nieuwer (`python3` of `python` op je pad; op Windows ook Git Bash). Geen andere pakketten.

```
/plugin marketplace add taxinatra/avg-wachter
/plugin install avg-wachter@avg-wachter
```

Daarna controleert de plugin elke prompt. Vraag `/avg-wachter:avg-uitleg` voor uitleg over waarom een gegeven riskant is.

## Instellen (optioneel)

Zet een `.avg-wachter.json` in je project, of `~/.claude/avg-wachter.json` voor al je projecten:

```json
{
  "standaardModus": "waarschuwen",
  "modusPerType": { "bsn": "blokkeren", "iban": "waarschuwen", "telefoon": "uit" },
  "minimaleZekerheid": 0.6,
  "blokkeerZekerheid": 0.8,
  "losseBsnMelden": true,
  "toegestaan": ["sha256:..."]
}
```

`losseBsnMelden` (standaard `true`): waarschuw ook bij een los getal van 9 cijfers dat de elfproef haalt. Zet op `false` als je te veel vals alarm krijgt. Claude Code vraagt dit ook bij het inschakelen van de plugin; een instellingenbestand gaat voor op dat antwoord.

Modi: `waarschuwen`, `blokkeren`, `anonimiseren` (voor prompts gelijk aan blokkeren) en `uit`.
Een waarde die altijd mag, zoals het IBAN van je eigen bedrijf, zet je als hash in `toegestaan`:

```
python3 plugins/avg-wachter/scripts/cli.py hash "<waarde>"
```

Een tekstbestand scannen zonder Claude:

```
python3 plugins/avg-wachter/scripts/cli.py scan klanten.csv
```

## Grenzen

- Het vervangen van de uitvoer van de Read-tool is nog niet in een echte sessie getest. Controleer het zelf met `bash tools/probe-read.sh`.
- Plaatshouders zijn per prompt of per tooluitvoer genummerd; `[BSN-1]` in twee verschillende bestanden kan een ander persoon zijn.
- Afbeeldingen, PDF's en uitvoer van MCP-tools (zoals mail) worden niet gecontroleerd.
- Claude Code kan een prompt niet herschrijven; daarom blokkeert de plugin en geeft hij een opgeschoonde versie om te plakken.
- Een tegengehouden prompt kan nog in de lokale geschiedenis van Claude Code staan. De plugin houdt gegevens weg bij het model, niet van je eigen schijf.
- Namen, geboortedata en bijzondere persoonsgegevens (gezondheid, geloof) worden nog niet herkend.
- Dit is een hulpmiddel, geen juridisch advies.

## Ontwikkelen

```
python3 -m unittest discover -s tests
claude --plugin-dir plugins/avg-wachter
```

Alle testdata is fictief en gegenereerd. Zet nooit echte persoonsgegevens in issues of tests.

## Licentie

MIT
