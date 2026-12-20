# ADR-003: Ein JSON-Slice je Metrik, Lazy-Loading beim Metrikwechsel

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-001, FR-004, FR-008, FR-009, NFR-001, NFR-003

## Kontext

Vier Metriken × rund 220 Länder und Regionen × bis zu ~125 Jahre ergeben grob 25–30 Tsd. Datenpunkte, als kompakt formatiertes JSON etwa 0,6–0,8 MB. NFR-001 verlangt: Erstanzeige höchstens 1,5 MB, JSON weiterer Ansichten erst auf Abruf. Mögliche Schnitte: alles in einer Datei; je Land; je Jahr-Band; je Metrik.

## Entscheidung

Ein Slice je Metrik (`production.json`, `consumption.json`, `import.json`, `export.json`), spaltenorientiert pro Land bzw. Region: Startjahr plus Werte-Array, `null` für Lücken, Quelleinheit je Quelle (Datenpunkt: TWh bei OWID; die Comtrade-Handelsslices führen t, kg → t im Build-Schritt — ADR-006; Korrektur 2026-12-20, hier stand zuvor «TBPD bei EIA»). Mit der Startseite laden `countries.json`, `metadata.json` und der Slice der vorgewählten Metrik Ölproduktion (FR-001); die übrigen drei Slices erst beim ersten Metrikwechsel per `fetch`, im Speicher gecacht. Die Tonnen-/Barrel-Umrechnung geschieht erst bei der Anzeige (FR-008) — Einheiten werden nicht doppelt gespeichert.

## Konsequenzen

- Erstanfrage: countries + production + metadata + HTML/CSS/JS + Chart.js (~205 KB minifiziert) — deutlich unter 1,5 MB; Ölimport/-export lädt nur, wer sie anschaut (NFR-001). Alles same-origin, nach dem Laden keine Drittanfragen (NFR-003).
- Kein feinerer Schnitt nötig: Top-10-Rangliste und Vergleichstabelle brauchen ohnehin alle Einträge einer Metrik; je Land gäbe es hunderte Anfragen, je Jahr-Band zusätzliche Abhängigkeiten zwischen Slices. Trade-off: ein Metrikwechsel lädt einmal 100–200 KB same-origin.
- Determinismus (NFR-005) gilt je Quellstand: gleiche Eingaben erzeugen byte-identische Slices; allein `metadata.json` führt das Abrufdatum als Datenstand (FR-010) — zwei Läufe an verschiedenen Tagen unterscheiden sich nur in dieser Angabe.
