# Architektur-Übersicht — oil-stats

Komplett statische, deutschsprachige Info-Seite auf GitHub Pages (C-001): zwei Datenquellen — OWID (Ölproduktion, Ölverbrauch) und UN Comtrade (Ölimport, Ölexport) —, ein lokal laufender Build-Schritt zu statischem JSON (FR-009), Interaktion im Browser ohne Backend (NFR-003). Einzelentscheidungen mit Begründung und Trade-off: `docs/architecture/decisions/` (ADR-001…ADR-006; ADR-005 supersediert). Aufgaben: `docs/architecture/tasks.md`.

## Modul- und Dateilayout

**Arbeitszweig main — Spezifikation und Quellen, nichts davon wird ausgeliefert:**

| Pfad | Verantwortung | Bezüge |
|---|---|---|
| `docs/` | AUP-Spezifikation (requirements, glossary, open questions, architecture) | — |
| `scripts/build_data.py` | Einstiegspunkt des Build-Schritts, ein Kommando; `--publish` veröfentlicht nach gh-pages | FR-009, C-001 |
| `oilstats/config.py` | Regionen-Liste, Kosovo-Eintrag, Rundierungsregel — die einzigen manuell gepflegten Konstanten | FR-002 |
| `oilstats/sources/owid.py` | OWID-CSV laden, Pflichtspalten prüfen, Öl-Serien extrahieren | FR-009, NFR-005 |
| `oilstats/sources/comtrade.py` | Comtrade: Preflight je Flow, Jahresabrufe (GET ohne reporterCode-Parameter, HS 2709, flowCode M/X, partnerCode=0), Zeilenauswahl je Reporter-Jahr (neueste Revision, netWgt-tragende C00-Zeile mit motCode-0-/partner2Code-0-Präferenz, sonst FR-004-Lücke), kg → t, ISO-Zuordnung über Reporters.json | FR-007, FR-009, NFR-005, C-006 |
| `oilstats/emit/slices.py` | countries.json, Metrik-Slices, metadata.json; deterministische JSON-Ausgabe | FR-009, FR-010, NFR-005 |
| `site/index.html` | Eine Seite, `lang="de"`: Country-Picker, Zeitraum-Dropdown (100/50/25 Jahre, rollend), Einheiten-Umschalter, vier Diagramm-Paneele (je Metrik eines, übereinander gestapelt), Jahr-Feld, Vier-Spalten-Vergleichstabelle, Quellen-Footer | FR-002…FR-005, FR-008, FR-010, NFR-002, C-004 |
| `site/styles/main.css` | Ein Stylesheet: responsive 320–1920 px, Kontrast ≥ 4,5:1, Systemfontschrift | NFR-001, NFR-002, NFR-004 |
| `site/scripts/data.js` | Einziger Ort für Slice-Laden (alle vier Metrik-Slices in der Erstanzeige + Cache), Einheitenumrechnung, de-DE-Zahlenformat | FR-004, FR-008, NFR-001 |
| `site/scripts/chart.js` | Chart.js-Konfiguration der vier Verlaufsdiagramme (Linien, je Metrik eigener Achsentitel inkl. Einheit, Tooltip je Diagramm, Lücken) | FR-004, ADR-001-Ergänzung |
| `site/scripts/app.js` | Zustand und DOM-Verdrahtung: Länder 1–10, rollendes Fenster, Einheit, Referenzjahr, Vier-Spalten-Tabelle (Sortierung mit Gleichstands- und Leerwert-Regeln, OQ-009) | FR-002…FR-005, FR-008 |
| `site/lib/chart.umd.min.js` | Chart.js v4, vendiert (Version im Dateikopf) — gleiche Herkunft, kein CDN | NFR-003 |
| `tests/` | Build-Tests mit Fixture-CSV und konservierten Comtrade-Antworten, ohne Netz | NFR-005 |
| `publish/` | Build-Ausgabe, auf main per `.gitignore` ignoriert | — |

**Veröffentlicht (Wurzel des gh-pages-Zweigs):** `index.html`, `styles/main.css`, `scripts/{data,chart,app}.js`, `lib/chart.umd.min.js`, `data/*.json`, `.nojekyll`.

## Datenfluss

```mermaid
flowchart LR
  OWID["OWID-Katalog CSV, CC BY 4.0"] --> B["Build-Schritt, lokal: python3 scripts/build_data.py"]
  COM["UN Comtrade, Ölimport und Ölexport, HS 2709, COMTRADE_SUBSCRIPTION_KEY aus env"] --> B
  REF["UN Comtrade Reporters.json, keyless, ISO-Referenz"] --> B
  SITEQ["site/ Seiten-Quellen"] --> B
  B --> P["publish/"]
  P -->|"--publish: gh-pages-Worktree, Commit, Push"| GH["gh-pages-Zweig"]
  GH --> PAGES["GitHub Pages"]
  PAGES --> S0["Erstanfrage: HTML, CSS, JS, countries.json, metadata.json und alle vier Metrik-Slices (production, consumption, import, export) — ADR-003-Ergänzung"]
```

Der Build-Schritt läuft lokal bei der Betreuer/in — manuell, kein CI (Nicht-Ziel). Python 3.11+, nur Standardbibliothek (ADR-002). Ablauf: OWID-CSV laden und die Pflichtspalten `country`, `year`, `iso_code`, `oil_production_twh`, `oil_energy_twh` prüfen; Öl-Serien extrahieren; Regionen und Kosovo aus `oilstats/config.py` eintragen. UN Comtrade: Preflight-Verifikation von Route-Annahme und HS-2709 je Flow, Jahresabrufe per GET ohne `reporterCode`-Parameter mit `partnerCode=0` und flowCode M/X, Zeilenauswahl je Reporter-Jahr aus der neuesten Klassifikationsrevision (H6 dominant, historische Reihen erlaubt), C00-Wahl nach netWgt-, motCode-0- und partner2Code-0-Regel, ISO-Zuordnung über die keylose Referenzdatei Reporters.json (Abrufdatum in `metadata.json`), kg → t im Build-Schritt (ADR-006). Danach deterministisch schreiben (Länder sortiert nach Name, Werte auf 3 Dezimalstellen gerundet, feste Feldreihenfolge) und `site/` nach `publish/` kopieren. Reporter-Jahre ohne netWgt-tragende C00-Zeile — Comtrade führt je Transportregime (motCode) mehrere C00-Zeilen je Reporter-Jahr, Spiegel-Schätz-Zeilen (isReported: false, legacyEstimationFlag 6) tragen häufig netWgt null — fehlen als FR-004-Lücke in import.json/export.json; ebenso Reporter-Jahre, deren C00-Zeilen nach der Präferenz-Kette (motCode 0, partner2Code 0) mehrdeutig bleiben (Zähler, kein Abbruch); das Build-Protokoll zählt verworfene Zeilen und Land-Jahr-Lücken (ADR-006). Kontrollierte Abbrüche, jeweils mit benanntem zu prüfendem Wert — ausschließlich Strukturfehler (ADR-006): Pflichtspalte fehlt; fehlender `COMTRADE_SUBSCRIPTION_KEY` (Live-Modus); Preflight-Verifikation scheitert; fehlender reporterCode; keine Klassifikationsrevision in einer Flow-Jahr-Antwort; Antwort leer oder fehlerhaft; 429 nach Retry (NFR-005).

Offline-Einspeisung für Tests über explizite Flags (ADR-002): `--owid-csv <pfad>` und `--comtrade-fixture-dir <verzeichnis>` ersetzen nur die Quelle — ohne Flags läuft der Live-Abruf nach FR-009, mit Flags laufen dieselben Code-Pfade gegen konservierte Eingaben; mit `--comtrade-fixture-dir` stellt der Build-Schritt keine Comtrade-Netz-Anfragen und braucht keinen `COMTRADE_SUBSCRIPTION_KEY`.

## JSON-Slices in publish/data

| Datei | Inhalt | Laden |
|---|---|---|
| `countries.json` | Land-/Region-Liste, Basis des Country-Picker | Start (FR-002) |
| `production.json` | Ölproduktion je Land/Region und Jahr, Quelleinheit TWh | Start (FR-004: alle vier Diagramme ab Laden) |
| `consumption.json` | Ölverbrauch, Quelleinheit TWh | Start (FR-004) |
| `import.json` | Ölimport, Quelleinheit t — UN Comtrade, HS 2709, flowCode M, kg im Build-Schritt nach t umgerechnet | Start (FR-004, FR-007) |
| `export.json` | Ölexport, Quelleinheit t — UN Comtrade, HS 2709, flowCode X, kg im Build-Schritt nach t umgerechnet | Start (FR-004, FR-007) |
| `metadata.json` | Datenstand beider Quellen (OWID, UN Comtrade), verwendete Comtrade-Annahmen, Quellen/Lizenzen, Umrechnungsfaktoren | Start (FR-010) |

Eintrag in `countries.json`: `{"n":"Germany","i":"DEU","r":false}` — Name englisch wie Quelle (OQ-004), `r` kennzeichnet Regionen (Welt, Kontinente, EU; FR-002). Eintrag in einem Metrik-Slice: `{"n":"Germany","s":1965,"v":[null,123.4,…]}` — Startjahr plus Werte-Array in Quelleinheit, `null` für Jahre ohne Wert, damit die Lücke sichtbar bleibt (FR-004). Gemessen im Live-Build 2026-12-20 (`publish/data/`, unkomprimiert): production 103.287 B, consumption 49.462 B, import 47.502 B, export 37.342 B, countries 9.436 B, metadata 973 B — JSON gesamt 248.002 B; die Erstanzeige überträgt HTML (5.920 B) + CSS (7.469 B) + JSON = 261.391 B ≈ 0,26 MB, rund 17 % des 1,5-MB-Budgets, inklusive Chart.js und Site-Skripten rund 0,49 MB (NFR-001; ADR-003-Ergänzung, OQ-008). Die Umrechnung in Tonnen bzw. Barrel pro Jahr geschieht erst bei der Anzeige mit den Glossar-Faktoren (FR-008): Tonnen = TWh × 86.000; Barrel = Tonnen ÷ 7,33; beide Comtrade-Slices führen bereits Tonnen (kg → t im Build-Schritt, Produkteinhaber-Entscheidung, ADR-006). Determinismus (NFR-005): gleiche Quellstände erzeugen byte-identische Slices; zwei Läufe am selben Tag gegen dieselben Quellen sind byte-identisch. Datenstand (FR-010) in `metadata.json` je Quelle: OWID — Release-URL des Datensatzes plus Abrufdatum (ISO-8601); UN Comtrade — Abrufdatum der Daten und der Reporters.json-ISO-Referenz (ISO-8601) plus verwendete Annahmen (Route, HS-2709, partnerCode=0, flowCode M/X, Revision H6). Eine CSV-Prüfsumme wird nicht als Datenstand geführt; Prüfsummen-Vergleiche bleiben den Determinismus-Tests vorbehalten (NFR-005).

## Deployment

gh-pages-Zweig (ADR-004): C-001 lässt /docs auf main oder gh-pages zur Wahl; `docs/` ist hier das Spezifikationsverzeichnis des AUP-Workflows, Pages aus /docs würde die Spezifikation mit veröfentlichen und die Site-Dateien zwischen ihr ablegen. `python3 scripts/build_data.py --publish` baut, synchronisiert `publish/` in ein gh-pages-Worktree, committet und pusht; die Pages-Einstellung wird einmalig auf „Deploy from a branch: gh-pages / (root)" gesetzt. Veröfentlichtes Verzeichnis rund 0,5 MB — weit unter C-001 (100 MB) und dem Pages-Limit von 1 GB. Kein Actions-Workflow: steht nicht in C-001 zur Wahl und bedeutete CI-Maschinerie, die das Projekt ausdrücklich nicht haben will (Nicht-Ziel: kein CI-Refresh; FR-009: manueller Build).
