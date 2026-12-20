# ADR-006: Öl-Außenhandel aus UN Comtrade (HS 2709): Import und Export

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-007, FR-008, FR-009, NFR-005, C-003, C-006
**Supersedes:** ADR-005

## Kontext

Produkteinhaber-Entscheidung (2026-12-20): Öl-Außenhandel — Import und Export — stammt aus UN Comtrade, HS-Code 2709 (nur Rohöl), Werte in kg, im Build-Schritt nach t umgerechnet (1 t = 1.000 kg), flowCode M (Import) und X (Export). Die EIA International Data API ist vollständig entfallen: verifiziert am 2026-12-20 liefert die EIA-v2-Route KEINE Erdöl-Importreihen (Live-Probe activityId 3 × productId 5 und 53 → total 0; die Facetliste ist vollständig 1/2/3/5; Petroleum-Routen der EIA decken nur die USA) — ADR-005 ist damit vollständig supersediert, das Modul `oilstats/sources/eia.py` wird entfernt. Die Datenbasis ist wieder zweiquellig (OWID plus UN Comtrade), aber die in C-003, FR-007, FR-008 (TBPD-Klausel), im Datenquellen-Abschnitt und in den Glossareinträgen Ölimport/Ölexport/Datenpunkt genannte EIA-Quelle ist durch den PM durch UN Comtrade zu ersetzen.

Live verifiziert am 2026-12-20 (keylose Public-Preview): `GET https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=276&period=2020&partnerCode=0&cmdCode=2709&flowCode=X` antwortet 200 mit `{"elapsedTime","count","data":[…],"error"}`; je Zeile `refYear`/`period`, `reporterCode` (M49-numerisch), `reporterISO`, `netWgt` (kg), `primaryValue`, `isAggregate` — mit `partnerCode=0` genau eine Welt-Aggregatzeile je Reporter und Jahr (Verprobung Deutschland 2020: netWgt 30.554.440,868 kg zu primaryValue 7.878.351 USD ergibt ≈ 258 USD/t ≈ 35 USD/Barrel, plausibel für Rohölpreise 2020). Gäst-Rate-Limit live gesehen: zwei unmittelbar folgende Abrufe wurden mit 429 «Rate limit is exceeded. Try again in 3 seconds.» gedrosselt.

Dokumentiert (comtrade.un.org/api-docs), beim ersten Live-Build mit Key nachzuprüfen: Subscription-Data-API `GET https://comtradeapi.un.org/data/v1/get/C/A/HS` mit Key (Header `Ocp-Apim-Subscription-Key` oder Query `subscription-key=`, kostenlos mit Konto); Public-Preview keyless mit maximal 500 Datensätzen je Abruf; Free-Tier rund 500 Abrufe pro Tag bei 1 Abruf/s (Sekundärquellen). Zeitabdeckung: HS-Annualreihen ab 1988 (HS-88, unstats.un.org), frühe Jahre lückenhaft — der verfügbare Zeitraum folgt den Daten (FR-003), Lücken bleiben `null` (FR-004).

## Entscheidung

Modul `oilstats/sources/comtrade.py` in der Form des bisherigen Quellenmoduls (injizierbarer Opener/Sleep, Fixture-Verzeichnis ersetzt nur die Quelle — ADR-002-Muster); es ersetzt `oilstats/sources/eia.py` samt deren Fixtures und Tests. Der Build-Schritt fragt je Abruf ein Jahr und einen Flow ab: `reporterCode=all`, `period={jahr}`, `partnerCode=0`, `cmdCode=2709`, `flowCode=M` (Import) bzw. `flowCode=X` (Export) auf der Route `/data/v1/get/C/A/HS` — je Flow eine Welt-Aggregatzeile je Reporter und Jahr, also je Antwort unter der 500er-Grenze. Live-Modus läuft gegen die Subscription-Route mit `COMTRADE_SUBSCRIPTION_KEY` aus der Umgebung (C-006-Modell); ohne Key kontrollierter Abbruch. Die keylose Preview-Route bleibt als manuelle Prüfansicht und steht keylos in jeder Abbruchmeldung.

Verifikation vor dem Abruf (ADR-005-Muster): Ein Preflight-Abruf je Flow (jüngstes Jahr) muss nicht-leere Daten mit den erwarteten Feldern (`refYear`, `reporterISO`, `netWgt`, `isAggregate`) liefern — sonst kontrollierter Abbruch, der die Route-Annahme, den HS-Code 2709 und den keylosen curl nennt. Weitere beim ersten Live-Build je Flow zu prüfende Annahmen: `reporterCode=all` liefert je Jahr alle Reporter unter der 500er-Grenze; `reporterISO` ist je Zeile gesetzt; `partnerCode=0` liefert auch für flowCode M die Welt-Aggregatzeile (Spiegel-Importe). Zuordnung der Zeilen über `reporterISO` gegen den OWID-`iso_code`; Kosovo als Konstante in `oilstats/config.py` (Comtrade-Reportercode und erwartetes reporterISO «XKX»); Zeilen ohne Treffer oder ohne `netWgt` entfallen je mit Zähler im Build-Protokoll.

kg → t erfolgt im Build-Schritt (Entscheidung des Produkteinhabers): `netWgt` ÷ 1.000; die Slices `import.json` (flowCode M) und `export.json` (flowCode X) führen t — anders als bei OWID (TWh) ist die Umrechnung hier Teil des Builds, weil die Entscheidung sie so festlegt; die Anzeigeumrechnung t → Barrel (÷ 7,33) folgt weiter FR-008. Beide Slices laden lazy wie production/consumption (ADR-003). Fixture-Weg analog ADR-002: `--comtrade-fixture-dir <verzeichnis>` deckt beide Flows, Seiten-Schema `data-import.json`, `data-export.json` inklusive Folgeseiten `data-{flow}-offset{n}.json`.

Kontrollierte Abbrüche (NFR-005), die Meldung nennt immer die zu prüfende Annahme und den keylosen curl: fehlender `COMTRADE_SUBSCRIPTION_KEY` (Live-Modus); Preflight je Flow leer oder ohne erwartete Felder (Route- bzw. HS-Annahme falsch); Datenabfrage leer; HTTP 429 nach Backoff; ungültiges JSON.

## Konsequenzen

- Zwei Quellen (OWID, UN Comtrade): `metadata.json` führt Datenstand und Annahmen je Quelle (OWID: Release-URL und Abrufdatum; UN Comtrade: Abrufdatum, Route, HS-2709, partnerCode=0, flowCode M/X); der Quellen- und Lizenzausweis (FR-010, C-002) nennt OWID (CC BY 4.0) und UN Comtrade — die Katalog- und Glossaranpassung liegt beim PM.
- Die unverifizierten Annahmen (Subscription-Quoten, all-Chunk-Verhalten, reporterISO-Belegung, Kosovo-Code, M-Spiegel-Aggregate) brechen beim ersten Live-Build kontrolliert mit handlungsfähiger Meldung — dasselbe Muster wie zuvor bei EIA (ADR-005, supersediert); die Korrektur ist dann je ein Konstanten-Eintrag plus erneuter Build.
- Der erste Live-Lauf von T9 braucht einen (kostenlosen) registrierten Comtrade-Key; das Gäst-Limit der Preview-Route (429, live gesehen) trägt keinen Build über rund 80 Jahres-Flow-Abrufe.
- Akzeptierter Trade-off: nur Rohöl (HS 2709) für Import und Export — enger als «Petroleum and other liquids»; Folge der Entscheidung des Produkteinhabers, auf der Seite auszuweisen.
- 1 Abruf/s im Free-Tier macht den Build über rund 80 Abrufe (40 Jahre × 2 Flows) langsam (~1,5 Minuten), bleibt aber im manuellen Rahmen (FR-009, kein CI).
- `EIA_API_KEY` wird nirgends mehr gebraucht; der Abbruch «EIA_API_KEY fehlt» entfällt mit dem Modul.
