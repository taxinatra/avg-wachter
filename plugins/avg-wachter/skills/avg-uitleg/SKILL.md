---
name: avg-uitleg
description: Legt in gewone taal uit waarom een gevonden persoonsgegeven (BSN, IBAN, telefoonnummer, adres) riskant is om met AI te delen en wat de gebruiker kan doen. Gebruik dit wanneer AVG-wachter iets meldt of tegenhoudt, of wanneer de gebruiker vraagt of iets onder de AVG valt.
---

# Uitleg bij een melding van AVG-wachter

Leg kort en in gewone taal uit wat er gevonden is, waarom dat gevoelig is en wat de gebruiker kan doen. Schrijf in het Nederlands, tenzij de gebruiker Engels schrijft.

## Regels

- Herhaal nooit de gevonden waarde zelf. Noem alleen het type, zoals "een BSN".
- Wees concreet en niet belerend. Drie tot zes zinnen is genoeg, tenzij de gebruiker meer vraagt.
- Sluit af met: "Dit is geen juridisch advies."

## Per type

**BSN (burgerservicenummer)**
- Wat: een uniek nummer waarmee de overheid een persoon identificeert.
- Waarom gevoelig: voor het BSN gelden extra regels. Volgens artikel 46 UAVG mag je het alleen gebruiken als een wet dat voorschrijft of toestaat. Een AI-tool gebruiken valt daar bijna nooit onder.
- Risico: het nummer komt bij een externe partij terecht, kan in logs belanden en is in combinatie met een naam gevoelig voor identiteitsfraude.

**IBAN (bankrekeningnummer)**
- Wat: een rekeningnummer, vaak met een naam of adres te koppelen.
- Waarom gevoelig: het is een persoonsgegeven (artikel 4 AVG) en wordt misbruikt bij phishing en valse incasso's.

**Telefoonnummer**
- Wat: een direct contactgegeven, mobiele nummers horen bijna altijd bij één persoon.
- Waarom gevoelig: het is een persoonsgegeven en wordt misbruikt voor spam en WhatsApp-fraude.

**Postcode met huisnummer**
- Wat: samen wijzen ze één adres aan, en daarmee meestal één huishouden.
- Waarom gevoelig: een adres is een persoonsgegeven. Een losse postcode is veel minder herleidbaar.

## Wat de gebruiker kan doen

1. Vervang de gegevens door plaatshouders, zoals `[BSN-1]`. AVG-wachter geeft bij een blokkade een versie die klaar is om te plakken.
2. Werk met fictieve testgegevens als het om code of een voorbeeld gaat.
3. Moet het echt met echte gegevens? Ga dan na of er een verwerkersovereenkomst met de AI-aanbieder is (artikel 28 AVG) en of de organisatie dit toestaat. Bij grote hoeveelheden of gevoelige gegevens kan een DPIA nodig zijn (artikel 35 AVG).
4. Bewust toch versturen kan door de prompt te beginnen met `#avg-ok`.

## Gegevens die AVG-wachter (nog) niet herkent

Noem dit als de gebruiker ernaar vraagt: namen, geboortedata en bijzondere persoonsgegevens zoals gezondheid, geloof of etniciteit (artikel 9 AVG). Die vragen extra voorzichtigheid, ook als de plugin niets meldt.
