# ADR-005: EIA-Integration mit Facet-Verifikation vor jedem Datenabruf

**Status:** Superseded by ADR-006 (2026-12-20)

Supersediert am 2026-12-20: Verifiziert liefert die EIA-v2-Route KEINE Erdöl-Importreihen (Live-Probe: activityId 3 × productId 5 und 53 → total 0; die Facetliste ist vollständig 1/2/3/5; Petroleum-Routen der EIA decken nur die USA) — EIA-Entfall per Produkteinhaber-Entscheidung, Ölimport und Ölexport kommen aus UN Comtrade (ADR-006); das Modul `oilstats/sources/eia.py` wird entfernt, und die frühere Routenkorrektur unten (Facet-Route ohne `/data`-Segment) ist damit hinfällig. Der Inhalt darunter bleibt unverändert.
**Date:** 2026-12-20
**Requirements:** FR-007, FR-008, FR-009, NFR-005, C-003, C-006

## Kontext

Zwei Facet-Annahmen aus OQ-002: die activityId für „Exports" und productId „5 – Petroleum and other liquids" (Gesamt-Import/-Export je Land). Stand der Verifikation nach dem Live-Lauf der Implementierung (2026-12-20): Die Facet-Route der EIA-API v2 liegt unter `GET /v2/international/facet/{facetId}/` — die Variante `/data/facet/{facetId}/` liefert eine Daten- statt Facet-Antwort; der Code (`oilstats/sources/eia.py`) folgt der Live-Route (Routenkorrektur dieses ADR). Die abgerufene activityId-Facetliste zeigte «1 Production, 2 Consumption, 3 Imports, 5 Stocks, OECD» und kein «4 Exports»; die Export-Konstante («4», Annahme aus OQ-002) bleibt damit unbelegt, bis ein registrierter Key die vollständige Facetliste liefert (ggf. gefiltert/gepaginiert abzurufen). Verifiziertes API-Verhalten: Ein Facet-Wert außerhalb der gültigen Liste ist kein Fehler — die Abfrage liefert leer (EIA-APIv2-Dokumentation); Paging bis 5.000 Zeilen je Anfrage; Annualwerte in TBPD. C-006: der Key läuft nur über `EIA_API_KEY` aus Umgebung bzw. Secret.

## Entscheidung

Der Build-Schritt verifiziert Facet-Werte vor jedem Datenabruf über die Facet-Route `GET /v2/international/facet/{facetId}/` (live verifiziert; die `/data/facet`-Variante liefert Daten-Antworten) gegen erwartete Werte aus benannten Konstanten (productId 5; activityId Imports «3» und der angenommene Exports-Wert «4»). Erst danach Datenabruf je Metrik mit Paging; Länderzuordnung über `iso_code`, Kosovo manuell aus `oilstats/config.py` (Glossar: Land). Gespeichert wird die Quelleinheit TBPD; die Anzeigeumrechnung folgt FR-008 mit den Glossar-Faktoren, ergänzt um den EIA-Jahresfaktor: Barrel/Jahr = TBPD × 1.000 × 365, Tonnen/Jahr = Barrel ÷ 7,33 — Annualwerte in TBPD sind Tagesdurchschnitte, 365 Tage ist die EIA-Konvention; die Faktoren werden wie OQ-003 auf der Seite ausgewiesen. Auslegung von FR-007 („im Build-Schritt … umgerechnet"): die Faktoren sind im Build-Schritt als Konstanten festgelegt und im Datenstand ausgewiesen; gespeichert wird die Quelleinheit (Glossar: Datenpunkt) — FR-008 rechnet ausdrücklich aus den Quelleinheiten um, eine Vor-Umrechnung im JSON widerspräche dem und verdoppelte die Slices.

Kontrollierte Abbrüche (NFR-005), die Meldung nennt immer den zu prüfenden Facet-Wert und den curl zum Nachsehen: fehlender `EIA_API_KEY` (im Live-Modus); Facet-Wert fehlt in der Facet-Liste; Datenabfrage leer trotz gültigem Facet; HTTP 429 nach Retry mit Backoff; sonstiger HTTP-Fehler.

## Konsequenzen

- Solange «4» (Exports) nicht in der activityId-Facet-Liste steht, bricht jeder Live-Build bei der Exports-Verifikation planmäßig kontrolliert ab (NFR-005) — die Meldung nennt erwarteten Wert, gefundene Werte und curl; die Korrektur bleibt ein Konstanten-Eintrag plus erneuter Build, sobald ein registrierter Key die vollständige Facetliste liefert: genau der in OQ-002 eingeplante Verifikationsschritt.
- Auch der EIA-Ländercode für Kosovo ist eine beim ersten Live-Lauf mitzuprüfende Konstante. EIA-Einträge ohne iso_code-Treffer im OWID-Landbestand entfallen mit Zähler im Build-Protokoll; führende Liste bleibt OWID (Glossar: Land).
- Der Jahresfaktor 365 ist eine feste Näherung (Schaltjahre vernachlässigt, unter 0,3 %) — konsistent mit den fixen Näherungsfaktoren des Glossars (OQ-003).
- Der Regelbetrieb braucht einen gültigen EIA-Key (C-006); das DEMO_KEY-Rate-Limit reicht für die Facet-Verifikation nicht aus.
