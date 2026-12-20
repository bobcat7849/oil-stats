# ADR-006: Öl-Exporte aus UN Comtrade (HS 2709) statt EIA

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-007, FR-008, FR-009, NFR-005, C-003, C-006

## Kontext

Produkteinhaber-Entscheidung (2026-12-20): Öl-Exporte stammen aus UN Comtrade, HS-Code 2709 (nur Rohöl), Werte in kg, im Build-Schritt nach t umgerechnet (1 t = 1.000 kg); die EIA International Data API bleibt Quelle nur für die Importe (activityId «3», ADR-005 — dessen Export-Anteil ersetzt dieser ADR). Damit hat C-003s Mechanismus (dritte Datenquelle erfordert ausdrückliche Entscheidung) gegriffen; die Katalogformel «genau zwei benannte Quellen» sowie die Glossareinträge Öllexport und Datenpunkt sind durch den PM nachzuziehen.

Live verifiziert am 2026-12-20 (keylose Public-Preview): `GET https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=276&period=2020&partnerCode=0&cmdCode=2709&flowCode=X` antwortet 200 mit `{"elapsedTime","count","data":[…],"error"}`; je Zeile `refYear`/`period`, `reporterCode` (M49-numerisch), `reporterISO`, `netWgt` (kg), `primaryValue`, `isAggregate` — mit `partnerCode=0` genau eine Welt-Aggregatzeile je Reporter und Jahr (Verprobung Deutschland 2020: netWgt 30.554.440,868 kg zu primaryValue 7.878.351 USD ergibt ≈ 258 USD/t ≈ 35 USD/Barrel, plausibel für Rohölpreise 2020). Gäst-Rate-Limit live gesehen: zwei unmittelbar folgende Abrufe wurden mit 429 «Rate limit is exceeded. Try again in 3 seconds.» gedrosselt.

Dokumentiert (comtrade.un.org/api-docs), beim ersten Live-Build mit Key nachzuprüfen: Subscription-Data-API `GET https://comtradeapi.un.org/data/v1/get/C/A/HS` mit Key (Header `Ocp-Apim-Subscription-Key` oder Query `subscription-key=`, kostenlos mit Konto); Public-Preview keyless mit maximal 500 Datensätzen je Abruf; Free-Tier rund 500 Abrufe pro Tag bei 1 Abruf/s (Sekundärquellen). Zeitabdeckung: HS-Annualreihen ab 1988 (HS-88, unstats.un.org), frühe Jahre lückenhaft — der verfügbare Zeitraum folgt den Daten (FR-003), Lücken bleiben `null` (FR-004).

## Entscheidung

Neues Modul `oilstats/sources/comtrade.py` in der Form von `sources/eia.py` (injizierbarer Opener/Sleep, Fixture-Verzeichnis ersetzt nur die Quelle — ADR-002-Muster). Der Build-Schritt fragt je Abruf ein Jahr ab: `reporterCode=all`, `period={jahr}`, `partnerCode=0`, `cmdCode=2709`, `flowCode=X` auf der Route `/data/v1/get/C/A/HS` — eine Welt-Aggregatzeile je Reporter und Jahr, also je Jahr eine Antwort unter der 500er-Grenze. Live-Modus läuft gegen die Subscription-Route mit `COMTRADE_SUBSCRIPTION_KEY` aus der Umgebung (C-006-Modell analog); ohne Key kontrollierter Abbruch. Die keylose Preview-Route bleibt als manuelle Prüfansicht und steht keylos in jeder Abbruchmeldung.

Verifikation vor dem Abruf (ADR-005-Muster): Ein Preflight-Abruf für das jüngste Jahr muss nicht-leere Daten mit den erwarteten Feldern (`refYear`, `reporterISO`, `netWgt`, `isAggregate`) liefern — sonst kontrollierter Abbruch, der die Route-Annahme, den HS-Code 2709 und den keylosen curl nennt. Weitere beim ersten Live-Build zu prüfende Annahmen: `reporterCode=all` liefert je Jahr alle Reporter unter der 500er-Grenze; `reporterISO` ist je Zeile gesetzt. Zuordnung der Zeilen über `reporterISO` gegen den OWID-`iso_code`; Kosovo als Konstante in `oilstats/config.py` (Comtrade-Reportercode und erwartetes reporterISO «XKX»); Zeilen ohne Treffer oder ohne `netWgt` entfallen je mit Zähler im Build-Protokoll.

kg → t erfolgt im Build-Schritt (Entscheidung des Produkteinhabers): `netWgt` ÷ 1.000; der Slice `export.json` führt t — anders als bei OWID (TWh) und EIA (TBPD) ist die Umrechnung hier Teil des Builds, weil die Entscheidung sie so festlegt; die Anzeigeumrechnung t → Barrel (÷ 7,33) folgt weiter FR-008. `export.json` lädt lazy wie die übrigen Slices (ADR-003). Fixture-Weg analog ADR-002: `--comtrade-fixture-dir <verzeichnis>`, Seiten-Schema wie bei EIA (`data-export.json`, Folgeseiten `data-export-offset{n}.json`).

Kontrollierte Abbrüche (NFR-005), die Meldung nennt immer die zu prüfende Annahme und den keylosen curl: fehlender `COMTRADE_SUBSCRIPTION_KEY` (Live-Modus); Preflight leer oder ohne erwartete Felder (Route- bzw. HS-Annahme falsch); Datenabfrage leer; HTTP 429 nach Backoff; ungültiges JSON.

## Konsequenzen

- Drei Quellen statt zwei: `metadata.json` führt Datenstand und Annahmen je Quelle (OWID: Release-URL und Abrufdatum; EIA: Abrufdatum und Facet-Werte; UN Comtrade: Abrufdatum, Route, HS-2709, partnerCode=0); der Quellen- und Lizenzausweis (FR-010, C-002) ist um UN Comtrade zu erweitern — die Katalog- und Glossaranpassung liegt beim PM.
- Die unverifizierten Annahmen (Subscription-Quoten, all-Chunk-Verhalten, reporterISO-Belegung, Kosovo-Code) brechen beim ersten Live-Build kontrolliert mit handlungsfähiger Meldung — dasselbe Muster wie EIA in ADR-005; die Korrektur ist dann je ein Konstanten-Eintrag plus erneuter Build.
- Der erste Live-Lauf von T9 braucht einen (kostenlosen) registrierten Comtrade-Key; das Gäst-Limit der Preview-Route (429, live gesehen) trägt keinen Build über rund 40 Jahresabrufe.
- Akzeptierter Trade-off: nur Rohöl (HS 2709) statt «Petroleum and other liquids» wie bei den EIA-Importen — die Export-Metrik ist enger definiert als die Import-Metrik; Folge der Entscheidung des Produkteinhabers, auf der Seite auszuweisen.
- 1 Abruf/s im Free-Tier macht den Build über rund 40 Jahre langsam (~1 Minute), bleibt aber im manuellen Rahmen (FR-009, kein CI).
