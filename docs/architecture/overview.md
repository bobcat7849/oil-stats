# Architektur-Übersicht — oil-stats

Komplett statische, deutschsprachige Info-Seite auf GitHub Pages (C-001): drei Datenquellen — OWID (Ölproduktion, Ölverbrauch), EIA (Ölimport), UN Comtrade (Ölexport) —, ein lokal laufender Build-Schritt zu statischem JSON (FR-009), Interaktion im Browser ohne Backend (NFR-003). Einzelentscheidungen mit Begründung und Trade-off: `docs/architecture/decisions/` (ADR-001…ADR-006). Aufgaben: `docs/architecture/tasks.md`.

## Modul- und Dateilayout

**Arbeitszweig main — Spezifikation und Quellen, nichts davon wird ausgeliefert:**

| Pfad | Verantwortung | Bezüge |
|---|---|---|
| `docs/` | AUP-Spezifikation (requirements, glossary, open questions, architecture) | — |
| `scripts/build_data.py` | Einstiegspunkt des Build-Schritts, ein Kommando; `--publish` veröfentlicht nach gh-pages | FR-009, C-001 |
| `oilstats/config.py` | Regionen-Liste, Kosovo-Eintrag, Rundierungsregel — die einzigen manuell gepflegten Konstanten | FR-002 |
| `oilstats/sources/owid.py` | OWID-CSV laden, Pflichtspalten prüfen, Öl-Serien extrahieren | FR-009, NFR-005 |
| `oilstats/sources/eia.py` | EIA-Facet-Verifikation, Paging, 429/Leer-Behandlung, Facet-Konstanten, iso_code-Zuordnung | FR-007, NFR-005, C-006 |
| `oilstats/sources/comtrade.py` | Comtrade: Preflight-Verifikation, Jahresabrufe (HS 2709, partnerCode=0), kg → t, reporterISO-Zuordnung | FR-007, FR-009, NFR-005, C-006 |
| `oilstats/emit/slices.py` | countries.json, Metrik-Slices, metadata.json; deterministische JSON-Ausgabe | FR-009, FR-010, NFR-005 |
| `site/index.html` | Eine Seite, `lang="de"`: Metrik-Tabs, Country-Picker, Zeitraum, Einheiten-Umschalter, Diagramm, Jahr-Wahl, Vergleichstabelle, Top-10, Quellen-Footer | FR-001…FR-010, C-004 |
| `site/styles/main.css` | Ein Stylesheet: responsive 320–1920 px, Kontrast ≥ 4,5:1, Systemfontschrift | NFR-001, NFR-002, NFR-004 |
| `site/scripts/data.js` | Einziger Ort für Slice-Laden (lazy + Cache), Einheitenumrechnung, de-DE-Zahlenformat | FR-008, NFR-001 |
| `site/scripts/chart.js` | Chart.js-Konfiguration des Verlaufsdiagramms (Linien, Achsen, Tooltip, Lücken) | FR-004 |
| `site/scripts/app.js` | Zustand und DOM-Verdrahtung: Metrik, Länder 1–10, Zeitraum, Einheit, Jahr, Tabelle, Top-10 | FR-001…FR-006 |
| `site/lib/chart.umd.min.js` | Chart.js v4, vendiert (Version im Dateikopf) — gleiche Herkunft, kein CDN | NFR-003 |
| `tests/` | Build-Tests mit Fixture-CSV und konservierten EIA-Antworten, ohne Netz | NFR-005 |
| `publish/` | Build-Ausgabe, auf main per `.gitignore` ignoriert | — |

**Veröffentlicht (Wurzel des gh-pages-Zweigs):** `index.html`, `styles/main.css`, `scripts/{data,chart,app}.js`, `lib/chart.umd.min.js`, `data/*.json`, `.nojekyll`.

## Datenfluss

```mermaid
flowchart LR
  OWID["OWID-Katalog CSV, CC BY 4.0"] --> B["Build-Schritt, lokal: python3 scripts/build_data.py"]
  EIA["EIA International Data API, Ölimport, EIA_API_KEY aus env"] --> B
  COM["UN Comtrade, Ölexport, HS 2709, COMTRADE_SUBSCRIPTION_KEY aus env"] --> B
  SITEQ["site/ Seiten-Quellen"] --> B
  B --> P["publish/"]
  P -->|"--publish: gh-pages-Worktree, Commit, Push"| GH["gh-pages-Zweig"]
  GH --> PAGES["GitHub Pages"]
  PAGES --> S0["Erstanfrage: HTML, CSS, JS, countries.json, production.json, metadata.json"]
  S0 --> S1["bei erstem Metrikwechsel: consumption.json, import.json (EIA), export.json (Comtrade)"]
```

Der Build-Schritt läuft lokal bei der Betreuer/in — manuell, kein CI (Nicht-Ziel). Python 3.11+, nur Standardbibliothek (ADR-002). Ablauf: OWID-CSV laden und die Pflichtspalten `country`, `year`, `iso_code`, `oil_production_twh`, `oil_energy_twh` prüfen; Öl-Serien extrahieren; Regionen und Kosovo aus `oilstats/config.py` eintragen. EIA: Facet-Werte verifizieren, Import-Serien mit Paging laden, Länder über `iso_code` zuordnen (ADR-005). UN Comtrade: Preflight-Verifikation von Route-Annahme und HS-2709, Jahresabrufe mit `partnerCode=0`, Zuordnung über `reporterISO` (Kosovo-Konstante), kg → t im Build-Schritt (ADR-006). Danach deterministisch schreiben (Länder sortiert nach Name, Werte auf 3 Dezimalstellen gerundet, feste Feldreihenfolge) und `site/` nach `publish/` kopieren. Kontrollierte Abbrüche, jeweils mit benanntem zu prüfendem Wert: Pflichtspalte fehlt; fehlender Key im Live-Modus (`EIA_API_KEY` bzw. `COMTRADE_SUBSCRIPTION_KEY`); Facet- bzw. Preflight-Verifikation scheitert; Antwort leer oder fehlerhaft; 429 nach Retry (NFR-005).

Offline-Einspeisung für Tests über explizite Flags (ADR-002): `--owid-csv <pfad>`, `--eia-fixture-dir <verzeichnis>` und `--comtrade-fixture-dir <verzeichnis>` ersetzen nur die Quelle — ohne Flags läuft der Live-Abruf nach FR-009, mit Flags laufen dieselben Code-Pfade gegen konservierte Eingaben; mit einem Fixture-Flag stellt der Build-Schritt keine Netz-Anfragen an die betreffende Quelle und braucht deren Key nicht.

## JSON-Slices in publish/data

| Datei | Inhalt | Laden |
|---|---|---|
| `countries.json` | Land-/Region-Liste, Basis des Country-Picker | Start (FR-002) |
| `production.json` | Ölproduktion je Land/Region und Jahr, Quelleinheit TWh | Start (Metrik vorgewählt, FR-001) |
| `consumption.json` | Ölverbrauch, Quelleinheit TWh | lazy beim ersten Wechsel |
| `import.json` | Ölimport, Quelleinheit TBPD (EIA) | lazy beim ersten Wechsel (FR-007) |
| `export.json` | Ölexport, Quelleinheit t — UN Comtrade, HS 2709, kg im Build-Schritt nach t umgerechnet | lazy beim ersten Wechsel (FR-007) |
| `metadata.json` | Datenstand aller Quellen (OWID, EIA, UN Comtrade), verwendete EIA-Facet-Werte und Comtrade-Annahmen, Quellen/Lizenzen, Umrechnungsfaktoren | Start (FR-010) |

Eintrag in `countries.json`: `{"n":"Germany","i":"DEU","r":false}` — Name englisch wie Quelle (OQ-004), `r` kennzeichnet Regionen (Welt, Kontinente, EU; FR-002). Eintrag in einem Metrik-Slice: `{"n":"Germany","s":1965,"v":[null,123.4,…]}` — Startjahr plus Werte-Array in Quelleinheit, `null` für Jahre ohne Wert, damit die Lücke sichtbar bleibt (FR-004). Größenordnung je Slice 100–200 KB; die Erstanfrage bleibt damit weit unter dem 1,5-MB-Budget (NFR-001). Die Umrechnung in Tonnen bzw. Barrel pro Jahr geschieht erst bei der Anzeige mit den Glossar-Faktoren (FR-008): Tonnen = TWh × 86.000; Barrel = Tonnen ÷ 7,33; Barrel/Jahr = TBPD × 365.000; Tonnen/Jahr = Barrel ÷ 7,33; der Export-Slice führt bereits Tonnen (kg → t im Build-Schritt, Produkteinhaber-Entscheidung, ADR-006). Determinismus (NFR-005): gleiche Quellstände erzeugen byte-identische Slices; zwei Läufe am selben Tag gegen dieselben Quellen sind byte-identisch. Datenstand (FR-010) in `metadata.json` je Quelle: OWID — Release-URL des Datensatzes plus Abrufdatum (ISO-8601); EIA — Abrufdatum (ISO-8601) plus verwendete Facet-Werte; UN Comtrade — Abrufdatum (ISO-8601) plus verwendete Annahmen (Route, HS-2709, partnerCode=0). Eine CSV-Prüfsumme wird nicht als Datenstand geführt; Prüfsummen-Vergleiche bleiben den Determinismus-Tests vorbehalten (NFR-005).

## Deployment

gh-pages-Zweig (ADR-004): C-001 lässt /docs auf main oder gh-pages zur Wahl; `docs/` ist hier das Spezifikationsverzeichnis des AUP-Workflows, Pages aus /docs würde die Spezifikation mit veröfentlichen und die Site-Dateien zwischen ihr ablegen. `python3 scripts/build_data.py --publish` baut, synchronisiert `publish/` in ein gh-pages-Worktree, committet und pusht; die Pages-Einstellung wird einmalig auf „Deploy from a branch: gh-pages / (root)" gesetzt. Veröfentlichtes Verzeichnis ~1 MB — weit unter C-001 (100 MB) und dem Pages-Limit von 1 GB. Kein Actions-Workflow: steht nicht in C-001 zur Wahl und bedeutete CI-Maschinerie, die das Projekt ausdrücklich nicht haben will (Nicht-Ziel: kein CI-Refresh; FR-009: manueller Build).
