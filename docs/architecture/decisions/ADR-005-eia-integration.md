# ADR-005: EIA-Integration mit Facet-Verifikation vor jedem Datenabruf

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-007, FR-008, FR-009, NFR-005, C-003, C-006

## Kontext

Zwei Facet-Annahmen aus OQ-002 sind nicht verifiziert: die activityId für „Exports" und productId „5 – Petroleum and other liquids" (Gesamt-Import/-Export je Land); die Prüfung scheiterte am 429-Rate-Limit (heute mit DEMO_KEY auf der Facet-Route reproduziert). Verifiziertes API-Verhalten: Ein Facet-Wert außerhalb der gültigen Liste ist kein Fehler — die Abfrage liefert leer (EIA-APIv2-Dokumentation); Paging bis 5.000 Zeilen je Anfrage; Annualwerte in TBPD. C-006: der Key läuft nur über `EIA_API_KEY` aus Umgebung bzw. Secret.

## Entscheidung

Der Build-Schritt verifiziert Facet-Werte vor jedem Datenabruf über die Facet-Route `GET /v2/international/data/facet/{facetId}/` gegen erwartete Werte aus benannten Konstanten (productId 5; activityId Imports und der angenommene Exports-Wert). Erst danach Datenabruf je Metrik mit Paging; Länderzuordnung über `iso_code`, Kosovo manuell aus `oilstats/config.py` (Glossar: Land). Gespeichert wird die Quelleinheit TBPD; die Anzeigeumrechnung folgt FR-008 mit den Glossar-Faktoren, ergänzt um den EIA-Jahresfaktor: Barrel/Jahr = TBPD × 1.000 × 365, Tonnen/Jahr = Barrel ÷ 7,33 — Annualwerte in TBPD sind Tagesdurchschnitte, 365 Tage ist die EIA-Konvention; die Faktoren werden wie OQ-003 auf der Seite ausgewiesen. Auslegung von FR-007 („im Build-Schritt … umgerechnet"): die Faktoren sind im Build-Schritt als Konstanten festgelegt und im Datenstand ausgewiesen; gespeichert wird die Quelleinheit (Glossar: Datenpunkt) — FR-008 rechnet ausdrücklich aus den Quelleinheiten um, eine Vor-Umrechnung im JSON widerspräche dem und verdoppelte die Slices.

Kontrollierte Abbrüche (NFR-005), die Meldung nennt immer den zu prüfenden Facet-Wert und den curl zum Nachsehen: fehlender `EIA_API_KEY` (im Live-Modus); Facet-Wert fehlt in der Facet-Liste; Datenabfrage leer trotz gültigem Facet; HTTP 429 nach Retry mit Backoff; sonstiger HTTP-Fehler.

## Konsequenzen

- Fällt die Exports-Annahme, bricht der erste Live-Build kontrolliert mit handlungsfähiger Meldung (erwarteter Wert, gefundene Werte, curl) — genau der in OQ-002 eingeplante Verifikationsschritt; die Korrektur ist dann ein Konstanten-Eintrag plus erneuter Build.
- Auch der EIA-Ländercode für Kosovo ist eine beim ersten Live-Lauf mitzuprüfende Konstante. EIA-Einträge ohne iso_code-Treffer im OWID-Landbestand entfallen mit Zähler im Build-Protokoll; führende Liste bleibt OWID (Glossar: Land).
- Der Jahresfaktor 365 ist eine feste Näherung (Schaltjahre vernachlässigt, unter 0,3 %) — konsistent mit den fixen Näherungsfaktoren des Glossars (OQ-003).
- Der Regelbetrieb braucht einen gültigen EIA-Key (C-006); das DEMO_KEY-Rate-Limit reicht für die Facet-Verifikation nicht aus.
