# ADR-001: Chart.js statt D3 für das Verlaufsdiagramm

**Status:** Akzeptiert, 2026-12-20; ergänzt 2026-12-20 (OQ-007)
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

## Ergänzung 2026-12-20 (OQ-007): Vier synchronisierte Verlaufsdiagramme

FR-004 neu verlangt vier übereinander gestapelte Liniendiagramme, je eines pro Metrik (Ölproduktion, Ölverbrauch, Ölimport, Ölexport), mit gemeinsamer Zeitraum- und Länderauswahl und Tooltip je Diagramm. Entscheidung: vier Chart.js-Instanzen aus der weiterhin vendierten UMD-Datei — ein Canvas je Metrik in fester Reihenfolge, je Diagramm eigener Achsentitel (Metrik + Anzeigeeinheit). Die Synchronisation ist Zustand, kein Ereignis-Mechanismus: Fenster, Auswahl und Einheit liegen als gemeinsamer Zustand (site/scripts/app.js) und werden bei jeder Änderung per `updateChart` auf alle vier Instanzen angewendet; die x-Achsen sind dadurch konstruktiv identisch — eine visuell gemeinsame Achse oder ein Achs-Sync ist nicht nötig, FR-004 verlangt je Diagramm eigene Achsen. Serienfarben: Zuordnung nach Auswahlreihenfolge über `SERIES_COLORS`, dasselbe Land trägt damit in allen vier Diagrammen dieselbe Farbe. Umfang bleibt Canvas-unkritisch: 4 Diagramme × höchstens 10 Serien × höchstens ~126 Punkte.

Zugänglichkeits-Kompensation (NFR-002 neu): je Diagramm `role="img"` plus benanntem `aria-label` (Metrik, Einheit, Fenster, Auswahl) **und** eine je Diagramm vorhandene, visuell ausgeblendete Datentabelle; die Vergleichstabelle (FR-005) ist nicht mehr die einzige zugängliche Fassung der Diagrammwerte (korrigiert die frühere Konsequenz-Formulierung). Layout: vier eigene Diagramm-Paneele untereinander, Höhen responsiv über CSS (NFR-004, 320–1920 px).
