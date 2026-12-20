# ADR-001: Chart.js statt D3 für das Verlaufsdiagramm

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-004, NFR-001, NFR-002, NFR-004, C-005

## Kontext

FR-004 verlangt ein Liniendiagramm mit Achsenbeschriftung (Jahr × Anzeigeeinheit), Tooltip mit Land bzw. Region, Jahr und Wert sowie sichtbaren Lücken für fehlende Jahre. NFR-002 fordert WCAG 2.1 AA, NFR-001 höchstens 1,5 MB Erstanzeige, NFR-004 volle Bedienbarkeit ab 320 px. Es gibt genau einen Diagrammtyp (Linie) über vier Metriken mit höchstens zehn Serien. D3 ist eine Toolbox, keine Chart-Bibliothek: Achsen, Tooltip, Legende und Resize-Verhalten wären Eigenentwicklung mit eigenem Zugänglichkeits-Aufwand.

## Entscheidung

Chart.js v4, vendiert als UMD-Datei neben der Seite (kein CDN — NFR-003, gleiche Herkunft). Vendiert ist Version 4.4.7 mit 205.615 Bytes minifiziert (rund 70 KB gzip) — keine Aktualisierung nötig. (Korrektur 2026-12-20: dieser ADR nannte zuvor fälschlich 4.6.1; die Zahl stammte aus bundlephobia, nicht aus der vendierten Datei.) Eingebaute Tooltips, Legende und responsives Container-Resize (NFR-004). Lücken bleiben sichtbar, weil `null`-Werte die Linie unterbrechen (FR-004).

## Konsequenzen

- Kaum Diagramm-Eigencode; Achsen, Tooltip und Resize kommen aus der Konfiguration.
- Akzeptierter Trade-off: Canvas-Inhalt ist für Screenreader nicht zugänglich (so die Chart.js-Dokumentation selbst). Kompensation genau wie von NFR-002 vorgesehen: `role="img"` plus `aria-label` auf dem Canvas und die Vergleichstabelle (FR-005) als zugängliche Fassung der Diagrammwerte. D3/SVG wäre nicht automatisch zugänglich und kostete ein Vielfaches an Code.
- Die UMD-Datei ist nicht tree-shakbar (~40 KB gzip mehr als ein minimales D3-Subset). Akzeptiert, weil kein Bundler-Werkzeug gewünscht ist; eine ESM-Teilregistrierung bliebe als spätere Optimierung, ohne Verhaltensänderung.
