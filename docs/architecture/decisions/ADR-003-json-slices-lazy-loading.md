# ADR-003: Ein JSON-Slice je Metrik, Lazy-Loading beim Metrikwechsel

**Status:** Akzeptiert, 2026-12-20; ergänzt 2026-12-20 (OQ-008)
**Date:** 2026-12-20
**Requirements:** FR-004, FR-008, FR-009, NFR-001, NFR-003 (FR-001 seit OQ-007 obsolet; ursprünglich: FR-001, FR-004, FR-008, FR-009, NFR-001, NFR-003)

## Kontext

Vier Metriken × rund 220 Länder und Regionen × bis zu ~125 Jahre ergeben grob 25–30 Tsd. Datenpunkte, als kompakt formatiertes JSON etwa 0,6–0,8 MB. NFR-001 verlangt: Erstanzeige höchstens 1,5 MB, JSON weiterer Ansichten erst auf Abruf. Mögliche Schnitte: alles in einer Datei; je Land; je Jahr-Band; je Metrik.

## Entscheidung

Ein Slice je Metrik (`production.json`, `consumption.json`, `import.json`, `export.json`), spaltenorientiert pro Land bzw. Region: Startjahr plus Werte-Array, `null` für Lücken, Quelleinheit je Quelle (Datenpunkt: TWh bei OWID; die Comtrade-Handelsslices führen t, kg → t im Build-Schritt — ADR-006; Korrektur 2026-12-20, hier stand zuvor «TBPD bei EIA»). Mit der Startseite laden `countries.json`, `metadata.json` und der Slice der vorgewählten Metrik Ölproduktion (FR-001); die übrigen drei Slices erst beim ersten Metrikwechsel per `fetch`, im Speicher gecacht. Die Tonnen-/Barrel-Umrechnung geschieht erst bei der Anzeige (FR-008) — Einheiten werden nicht doppelt gespeichert.

## Konsequenzen

- Erstanfrage: countries + production + metadata + HTML/CSS/JS + Chart.js (~205 KB minifiziert) — deutlich unter 1,5 MB; Ölimport/-export lädt nur, wer sie anschaut (NFR-001). Alles same-origin, nach dem Laden keine Drittanfragen (NFR-003).
- Kein feinerer Schnitt nötig: Top-10-Rangliste und Vergleichstabelle brauchen ohnehin alle Einträge einer Metrik; je Land gäbe es hunderte Anfragen, je Jahr-Band zusätzliche Abhängigkeiten zwischen Slices. Trade-off: ein Metrikwechsel lädt einmal 100–200 KB same-origin.
- Determinismus (NFR-005) gilt je Quellstand: gleiche Eingaben erzeugen byte-identische Slices; allein `metadata.json` führt das Abrufdatum als Datenstand (FR-010) — zwei Läufe an verschiedenen Tagen unterscheiden sich nur in dieser Angabe.

## Ergänzung 2026-12-20 (OQ-008): Erstanzeige lädt alle vier Metrik-Slices

FR-001 (Metrik-Umschalter) ist obsolet (OQ-007): alle vier Metriken werden immer gleichzeitig gezeigt. Die Entscheidung zum Schnitt bleibt unverändert bestätigt — ein Slice je Metrik, spaltenorientiert, Quelleinheit je Quelle; FR-009 und der Build-Schritt (oilstats/, scripts/build_data.py) ändern sich nicht, die vier Slices existieren bereits. Geändert wird nur die Lade-Klausel: Mit der Startseite laden `countries.json`, `metadata.json` und **alle vier** Metrik-Slices; die Klausel «übrige drei Slices erst beim ersten Metrikwechsel» entfällt mit dem Metrik-Umschalter. NFR-001 Satz 2 (JSON weiterer Ansichten erst auf Abruf) bleibt leer erfüllt — weitere Ansichten existieren nicht mehr.

Messwerte aus dem Live-Build 2026-12-20 (`publish/data/`, unkomprimiert): production.json 103.287 B, consumption.json 49.462 B, import.json 47.502 B, export.json 37.342 B, countries.json 9.436 B, metadata.json 973 B — JSON gesamt 248.002 B ≈ 0,25 MB. Mit HTML (5.920 B) und CSS (7.469 B) beträgt das NFR-001-Volumen der Erstanzeige 261.391 B ≈ 0,26 MB — rund 17 % des 1,5-MB-Budgets; selbst inklusive Chart.js (205.615 B) und der drei Site-Skripte (24.072 B) rund 0,49 MB (≈ 33 %). Gegenüber der alten Erstanzeige (nur production.json, JSON 113.696 B) wächst das Volumen um 134.306 B. Ein kombiniertes oder kompakteres Format brächte kein Budget-Argument und würde FR-009/Build-Schnittstellen berühren — abgelehnt; das Budget trägt mit großem Spielraum, auch gegen künftiges Datenwachstum.
