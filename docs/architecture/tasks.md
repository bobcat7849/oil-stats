# Implementierungs-Aufgaben — oil-stats

Stand nach dem UI-Umbau-Auftrag (OQ-007, Produkteinhaber-Anordnung 2026-12-20): T1–T5 und T7–T9 sind umgesetzt und auf gh-pages veröffentlicht (Live-Build 2026-12-20); T6 ist mit der EIA entfallen, die Nummer wird nicht wiederverwendet. Die Aufgaben **T10–T13** setzen den UI-Umbau um: alle vier Metriken immer gleichzeitig als vier übereinander gestapelte Verlaufsdiagramme (FR-004) plus Vier-Spalten-Vergleichstabelle (FR-005) mit rollendem Zeitraum-Fenster (FR-003); Metrik-Umschalter (FR-001, Obsolet) und Top-10-Rangliste (FR-006, entfernt) entfallen. Jede Aufgabe ist ein vertikaler, für sich demonstrierbarer Schnitt. ADR-001…ADR-006 sind verbindlich (ADR-005 supersediert; ADR-001 und ADR-003 tragen datierte Ergänzungen zum Vier-Diagramm-Stand und zur Vier-Slice-Erstanzeige — OQ-008: bestätigt per Messwerten, kein Formatwechsel). Die „Verifikation" je Aufgabe ist zugleich der Testentwurf-Samen für Stufe 3; geprüft wird das Verhalten des Codes, nie der Inhalt mitgelieferter Dateien. Der Build-Schritt (FR-009, `oilstats/`, `scripts/build_data.py`) bleibt unberührt: alle vier Slices existieren bereits, nur der Browser lädt sie künftig alle in der Erstanfrage.

## Obsolet durch OQ-007 (Arbeitsgrundlage für QA und Engineer)

Umsetzungsteile, die T10/T11 ersatzlos streichen (Vorhandenheit im Stand vom 2026-12-20 verifiziert):

| Ort | Obsolet |
|---|---|
| `site/index.html` | Metrik-Tabs (`.metric-tab` ×4 mit `#metric-heading`), Start-/Endjahr-Felder (`#start-year`, `#end-year`, `#period-error`), Top-10-Abschnitt (`#top10-heading`, `#top10-caption`, `#top10-list`), Rang-Spalte der Vergleichstabelle, einwertiger Sortier-Kopf `#sort-value`/`#sort-label`/`#sort-indicator` |
| `site/scripts/app.js` | `elements.tabs`, `renderTabs()`, `selectMetric()`, `showPeriodError()`, `renderPeriodInputs()`, `handlePeriodInput()`, `renderTop10()`, `state.metric`/`state.startYear`/`state.endYear`; Einwert-Logik `sortedRowsForYear()` (Tabelle zeigt künftig nur die gewählten Länder/Regionen, nicht mehr alle) |
| `site/scripts/chart.js` | nichts — `createChart()`/`updateChart()` werden je Canvas wiederverwendet |
| `site/scripts/data.js` | nichts — `loadSlice()` bleibt (inkl. Cache); `init()` lädt alle vier Slices |
| `site/styles/main.css` | Regeln `.metric-tabs`/`.metric-tab*`, `.period-fields`, `.top10-*` |

Testfälle (`docs/test_design.md`, `tests/l2/`), die obsolet werden bzw. umgeschrieben werden müssen:

- **Umschreiben:** TD-T1-06/07/08 (ein Diagramm → vier; Anfrageliste um consumption/import/export erweitert), TD-T4-01/02 (Start-/Endjahr-Felder → rollendes Dropdown mit drei Optionen), TD-T5-01/02/03/05/06 (Vier-Spalten-Tabelle, Sortierung je Spalte, OQ-009-Regeln), TD-T9-11/15/16 (Kosovo-Lücke künftig in allen vier Diagrammen gleichzeitig sichtbar; Slices in der Erstanfrage statt lazy).
- **Entfallen:** TD-T2-01…04 (Metrik-Tabs, Lazy-Loading — ADR-003-Ergänzung kehrt TD-T2-01 ins Gegenteil), TD-T4-06 (Zeitraum je aktiver Metrik), TD-T5-04 (Top-10) sowie die Top-10-Anteile von TD-T5-01/05.
- **Test-Helfer (`tests/l2/helpers.mjs`):** `waitMetricActive()` und `top10Rows()` entfallen; `setPeriod()` wird durch eine Dropdown-Auswahl ersetzt; `chartInfo()` parametrisiert je Metrik-Canvas; `tableRows()` auf fünf Spalten (Land/Region + vier Werte).
- **Unberührt:** alle L1-Build-Tests (`tests/test_T1_owid_build.py`, `tests/test_T9_comtrade.py`, `tests/test_T8_publish.py`, `tests/test_TS_hygiene.py`) — der Build ändert sich nicht; TD-TS-*; TD-T8-01/02.

## T10 — Vier-Diagramm-Ansicht mit rollendem Zeitraum-Fenster

**Blocked by:** keine (baut auf dem veröffentlichten Stand auf).
**Liefert:** `site/index.html` ohne Metrik-Tabs und ohne Start-/Endjahr-Felder; stattdessen Zeitraum-Dropdown `#period-select` (**neu**) mit genau drei Optionen 100/50/25 Jahre (Standard 100) und vier übereinander gestapelte Diagramm-Paneele in fester Reihenfolge Ölproduktion, Ölverbrauch, Ölimport, Ölexport mit je einem Canvas (`#chart-production`, `#chart-consumption`, `#chart-import`, `#chart-export` — **neu**) und je einem Hinweis-Element für den Leerzustand (Muster des bestehenden `#chart-empty`); `#app-status` bleibt als Statusmeldung für Lade-/Initialisierungsfehler. `site/scripts/app.js`: `init()` lädt `countries.json`, `metadata.json` und **alle vier** Metrik-Slices (`loadSlice()` je Metrik in einem `Promise.all` — ADR-003-Ergänzung); Fensterende = Maximum aus `latestYearWithData()` über alle vier Slices (ein gemeinsames Ende, da der Zeitraum für alle vier Diagramme gilt); Fenster = Ende − N + 1 … Ende, ohne Begrenzung am Datensatz-Beginn (Jahre vor Serienbeginn bleiben FR-004-Lücke); Vorwahl unverändert `defaultSelectedFor()` (fünf größte Länder nach Ölproduktion im gemeinsamen Ende); Länderauswahl, Fenster und Einheit (FR-008) gelten über `renderCharts()` (**neu**, ersetzt `renderChart()`) für alle vier Diagramme gemeinsam; je Achsentitel `${METRIC_LABELS[metrik]} (${unitLabel(einheit)})`. `site/scripts/chart.js`: `createChart()`/`updateChart()` unverändert wiederverwendet, je Canvas eine Instanz; `SERIES_COLORS`-Zuordnung nach Auswahlreihenfolge bleibt über alle vier Diagramme konsistent; Tooltip je Diagramm; `spanGaps: false` (Lücken). `site/styles/main.css`: Layout der vier Paneele, Entfall der `.metric-tab*`- und `.period-fields`-Regeln.
**Bezüge:** FR-003, FR-004, FR-002 (Vorwahl unverändert), FR-008 (Einheit für alle vier), FR-001-Entfall; NFR-001, NFR-003; ADR-001-Ergänzung, ADR-003-Ergänzung (OQ-008); C-004.
**Verifikation:** Erstanfrage lädt countries, metadata und alle vier Slices; Volumen HTML+CSS+JSON ≈ 261 KB (Live-Maß) bzw. Fixture-Entsprechung ≪ 1,5 MB. Dropdown hat genau drei Optionen, Standard 100; Fenster 100/50/25 → Ende − N + 1 … Ende mit Ende aus dem Datensatz (Fixture: Ende 2020 → 1921/1971/1996–2020; Jahre vor 1965 bleiben Lücke). Alle vier Diagramme führen identische x-Achse und dieselben Serien; Einheitswechsel stellt alle vier Achsen und Tooltips gleichzeitig um; Jahre ohne Wert bleiben Lücke (Fixture Germany 1990–1999).
- [ ] Erstanfrage enthält alle vier Metrik-Slices; Volumen HTML+CSS+JSON ≤ 1,5 MB
- [ ] Genau drei Zeitraum-Optionen, Standard 100 Jahre; Fenster = Ende − N + 1 … Ende, identisch in allen vier Diagrammen
- [ ] Vier Diagramme mit je eigener Achsenbeschriftung inkl. Einheit; Auswahl, Fenster und Einheit gelten gemeinsam
- [ ] Kein Metrik-Umschalter, keine Start-/Endjahr-Felder im DOM

## T11 — Vier-Spalten-Vergleichstabelle mit OQ-009-Regeln

**Blocked by:** T10 (gemeinsamer Zustand für Fenster, Auswahl, Slices).
**Liefert:** Vergleichstabelle mit Zeilen = ausschließlich den im Country-Picker gewählten Ländern bzw. Regionen (1–10) und vier Wertespalten Ölproduktion/Ölverbrauch/Ölimport/Ölexport (Spaltenköpfe mit `METRIC_LABELS` + Anzeigeeinheit, je Kopf ein Sortier-Knopf mit `aria-sort` — **neu**); Referenzjahr über das bestehende Jahr-Feld `#year-select` (Optionsbereich = Datensatz-Spanne über alle vier Slices), Standard = gemeinsames Fensterende. Sortierregeln (OQ-009, entschieden 2026-12-20): Initialsortierung absteigend nach Ölproduktion, Gleichstand → Name alphabetisch aufsteigend (`compareNames()` bleibt); jede Spalte per Klick auf- und absteigend sortierbar, inaktive Spalte startet absteigend, aktive Spalte wechselt die Richtung; Gleichstands-Regel gilt auch bei Nutzersortierung in jeder Spalte und Richtung; Zelle ohne Wert im Referenzjahr → sichtbar „–", für Hilfsmittel „keine Daten" (visuell ausgeblendeter Text, `.visually-hidden` — **neu** in `site/styles/main.css`), Leerwerte sortieren in beide Richtungen ans Ende (Realfall Kosovo in Ölimport/Ölexport); keine Rang-Spalte. Top-10-Abschnitt entfällt; Einheitswechsel stellt alle vier Spalten um. Dateien: `site/index.html` (thead mit vier Sort-Köpfen, Top-10 entfernt), `site/scripts/app.js` (`renderTable()` neu: Zeilen aus `state.selected`, je Zeile vier Werte über `valueAt()` + `convertValue()`; Sortierung mit Gleichstands- und Leerwert-Regeln; `renderTop10()` und `elements.top10*` entfallen), `site/styles/main.css` (`.visually-hidden`, Tabellenlayout).
**Bezüge:** FR-005, OQ-009 (beide Regeln), FR-006-Entfall, FR-008; NFR-002 (sortierbare Köpfe per Tastatur).
**Verifikation:** Initialsortierung absteigend nach Ölproduktion, Gleichstand alphabetisch (Fixture: zwei Länder mit gleichem Produktionswert → Name aufsteigend). Jede der vier Spalten sortiert per Mausklick und Tastatur auf/ab, `aria-sort` je Kopf korrekt. Kosovo-Zeile zeigt „–"/„keine Daten" in Ölimport und Ölexport und steht bei Sortierung dieser Spalten zuletzt — auf- wie absteigend. Keine Rang-Spalte, kein Top-10 im DOM; Referenzjahr-Standard ist das gemeinsame Ende.
- [ ] Vier sortierbare Wertespalten mit Einheit im Kopf; Initialsortierung Ölproduktion absteigend, Gleichstand Name alphabetisch aufsteigend
- [ ] Gleichstands-Regel gilt auch bei Nutzersortierung, in jeder Spalte und Richtung
- [ ] Leere Zellen: „–" sichtbar, „keine Daten" für Hilfsmittel, sortieren ans Ende (Kosovo in Ölimport/Ölexport)
- [ ] Keine Rang-Spalte, kein Top-10; Zeilen sind nur die gewählten Länder/Regionen

## T12 — Zugänglichkeit und Reaktionsfähigkeit der Vier-Diagramm-Ansicht

**Blocked by:** T10, T11.
**Liefert:** je Verlaufsdiagramm eine visuell ausgeblendete, für Hilfsmittel zugängliche Datentabelle (**neu**: `renderChartTables()` in `site/scripts/app.js`; Zeilen = Jahre des Fensters, Spalten = gewählte Länder bzw. Regionen, Werte in der Anzeigeeinheit, Leerwerte wie T11 „–"/„keine Daten", Caption nennt Metrik, Einheit und Fenster; Aktualisierung bei jeder Auswahl-, Fenster- und Einheitsänderung) — NFR-002; je Canvas `role="img"` + `aria-label` (Metrik, Einheit, Fenster, Auswahl). Tastaturpfad: Picker → `#period-select` → Einheiten-Radios → `#year-select` → vier Sortier-Köpfe; axe-core Stufen A und AA melden 0 Verletzungen über die Ansichtsmatrix (2 Einheiten × 3 Fenster × Leerzustand); Textkontrast ≥ 4,5:1; 320–1920 px ohne horizontales Scrollen bei vier gestapelten Diagrammen (Paneelhöhen responsiv); Browsermatrix Chromium/WebKit erneut. Dateien: `site/index.html` (vier ausgeblendete Tabellen), `site/scripts/app.js` (`renderChartTables()` — **neu geplant**, noch nicht vorhanden), `site/styles/main.css` (Paneelhöhen, `.visually-hidden`), `tests/l2/a11y.test.mjs` (Matrix ohne Metrik-Dimension, Tastaturpfad ohne Start-/Endjahr-Eingaben).
**Bezüge:** NFR-002, NFR-004; FR-004, FR-005; C-005; ADR-001-Ergänzung.
**Verifikation:** Inhalt der vier ausgeblendeten Tabellen stimmt mit den Diagrammdaten überein (Fixture: Germany-Lücke 1990–1999 als „–"); axe-core 0 Verletzungen je Ansicht; Tastaturdurchlauf ohne Maus über alle neuen Bedienelemente; Breitensweep 320/375/768/1280/1920 ohne horizontale Scrollleiste.
- [ ] Je Diagramm eine ausgeblendete Datentabelle mit Caption (Metrik, Einheit, Fenster); Werte stimmen mit dem Diagramm überein, Lücken als „–"
- [ ] axe-core Stufe A und AA: 0 Verletzungen je Ansicht (Einheit × Fenster × Leerzustand)
- [ ] Kein horizontales Scrollen ab 320 px; vier gestapelte Diagramme bleiben bedienbar
- [ ] Alle neuen Bedienelemente (Dropdown, vier Sortier-Köpfe) per Tastatur erreichbar und bedienbar

## T13 — Veröfentlichtung und Lastnachweis des umgebauten Standes

**Blocked by:** T12.
**Liefert:** Veröfentlichtung mit dem unveränderten Kommando `python3 scripts/build_data.py --publish` (ADR-004); Lighthouse (Mobile-Profil) gegen die veröfentlichte URL: unter 2 Sekunden interaktiv, Erstanfrage-Volumen ≤ 1,5 MB (erwartet rund 0,49 MB inklusive Chart.js — ADR-003-Ergänzung); Netzwerkprotokoll der geladenen Seite ohne Anfragen an Drittsysteme; veröfentlichtes Verzeichnis < 100 MB.
**Bezüge:** C-001, C-002; NFR-001, NFR-003; FR-010; ADR-004.
**Verifikation:** gh-pages-Stand entspricht `publish/` (`.nojekyll` in der Wurzel); Lighthouse-Bericht; Netzwerkprotokoll nach Erstladung.
- [ ] gh-pages enthält den umgebauten Stand; Lighthouse Mobile: unter 2 s interaktiv
- [ ] Erstanfrage-Volumen ≤ 1,5 MB (gemessen; Soll ≈ 0,49 MB)
- [ ] Keine Anfragen an Drittsysteme nach dem Laden; Verzeichnisgröße < 100 MB
