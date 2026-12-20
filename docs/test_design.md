# Test-Design — oil-stats (Stage 3, QA)

Design der Tests für die Tasks T1–T8 (docs/architecture/tasks.md). Grundlage: docs/requirements.md, docs/glossary.md, docs/architecture/overview.md, ADR-001…ADR-005. Der Entwurf ist vor der Implementierung entstanden; er prüft Code-Verhalten, nie den Inhalt mitgelieferter oder Live-Daten (kein Shipped-Data-Assertion, keine Netz-Zugriffe in Tests).

## 0. Teststufen und Werkzeuge

| Stufe | Gegenstand | Werkzeug | Offline-Garantie |
|---|---|---|---|
| **L1 Build-Unit** | `oilstats/`-Module und `scripts/build_data.py` | `python3 -m unittest discover tests` (nur Standardbibliothek, ADR-002) | HTTP-Schicht gepatcht; ein Opener, der bei jedem echten Socket-Versuch mit `AssertionError` abbricht, verhindert unabsichtliche Netzrequests |
| **L2 DOM/Integration** | `site/` im Browser gegen Build-Ausgabe aus Fixture | Playwright (Chromium + WebKit) gegen `python3 -m http.server` auf einem `publish/`-Verzeichnis, das der Test **vorher aus der Fixture-CSV/EIA-Fixtures baut** | Request-Interception loggt und blockiert alle URLs außer same-origin |
| **L3 a11y/visuell** | Kontrast, axe-core, Tastatur, Breitensweep | axe-core (playwright-Plugin), berechnete Styles, Viewport-Sweep | same-origin, URLs unterbundener Drittsysteme müssen 0 Treffer zeigen |
| **L4 Veröffentlicht** | Lighthouse, Netzwerkprotokoll, gh-pages-Stand | Lighthouse CLI (Mobile-Profil) gegen die veröfentlichte URL; `--publish`-Test gegen einen **lokalen bare git-Remote** | echtes Push-Ziel nur beim manuellen Verifizieren der Betreuer/in (T8) |

Gemeinsame Fixtures (nur in `tests/`):
- `tests/fixtures/owid_min.csv` — kleine CSV mit allen Pflichtspalten (`country`, `year`, `iso_code`, `oil_production_twh`, `oil_energy_twh`) plus ein bis zwei Nebenspalten, Zeilen: `Germany,DEU` 1965–2020 (Lücke 1990–1999 als `null`-Fall), `France,FRA` 2015–2020, `World,OWID_WRL` 1965–2020 (Region), `Kosovo,` (leeres `iso_code`, Eintrag kommt aus `oilstats/config.py`), Werte so gewählt, dass Rundung auf 3 Dezimalstellen greift (z. B. `123.4567`, `0.0000004`). TD-T5-03 ergänzt eine Zeile `Belgium,BEL` mit Wert 4,0 für 2020 (Gleichstand mit Germany, siehe dort).
- `tests/fixtures/eia/*.json` — konservierte EIA-Antworten (Facet-Listen für `productId`/`activityId`, Datenseiten mit Paging-Markern, Fehlerkörper); der Test patcht `urllib.request` über einen injizierten Opener, der URL-Muster auf Fixtures mappt und für jede andere URL abbricht.
- Vor jedem L2–L4-Lauf baut der Test `publish/` aus den Fixtures (`python3 scripts/build_data.py --owid-csv tests/fixtures/owid_min.csv --eia-fixture-dir tests/fixtures/eia` — wenn das Kommando anders aufgebaut ist, über die im Code vorhandene Einspeisemöglichkeit; andernfalls ist die Fixture-Einspeisung als Frage **FQ-1** zu klären).

Konvention: Jeder Test trägt die Task-ID im Namen (`test_T1_...`).

## 1. T1 — Tracer Bullet Ölproduktion

**Verhalten:** Build erzeugt aus OWID-CSV deterministisch `production.json`, `countries.json`, `metadata.json` (ADR-003-Format: `{"n":…,"s":<Startjahr>,"v":[…]}`, `null` als Lücke; Werte auf 3 Dezimalstellen gerundet, Länder sortiert nach Name, feste Feldreihenfolge); Seite zeigt Verlaufsdiagramm mit Top-5-Produzenten des jüngsten Jahres mit Daten vorgewählt, `lang="de"`, Quellen-Footer.

| Test | Stufe | Ablauf / Daten | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T1-01 Pflichtspalte fehlt → kontrollierter Abbruch | L1 | Je einmal Fixture ohne `country`, ohne `year`, ohne `iso_code`, ohne `oil_production_twh`, ohne `oil_energy_twh` (5 Läufe) | Exit-Code ≠ 0; Fehlermeldung nennt **jeweils die fehlende Spalte**; kein Teilausgabe-Verzeichnis bleibt zurück | NFR-005, FR-009 |
| TD-T1-02 Determinismus | L1 | Zwei Läufe am selben Tag gegen `owid_min.csv` | byte-identische `production.json`, `countries.json`, `metadata.json` (Vergleich per Datei-Hash) | NFR-005, ADR-003 |
| TD-T1-03 Slice-Format und Lücken | L1 | `owid_min.csv` (Germany mit Lücke 1990–1999) | `production.json` enthält `{"n":"Germany","s":1965,"v":[…]}`; Indizes 1990–1999 sind `null`; Länder aufsteigend nach Name; `123.4567` → `123.457`; `0.0000004` → `0.0`; Nebenspalten fehlen | FR-009, FR-004, ADR-003 |
| TD-T1-04 countries.json — Regionen und Kosovo | L1 | `owid_min.csv` + `oilstats/config.py` | `World` als `"r":true`; Kontinente/EU (sofern in der Fixture) `r:true`; `Kosovo` mit leeref `iso_code` erscheint mit dem konfigurierten `i`-Wert (aus config, nicht aus CSV) | FR-002, Glossar Land/Region |
| TD-T1-05 metadata.json — Datenstand und Lizenz | L1 | `owid_min.csv` | metadata führt OWID-Datenstand (Release-URL plus Abrufdatum, ISO-8601 — gemäß overview.md; keine CSV-Prüfsumme als Datenstand) sowie Quelle/Lizenz «Our World in Data, CC BY 4.0» | FR-010, C-002 |
| TD-T1-06 Diagramm rendert Top-5 aus Fixture | L2 | `publish/` aus Fixture servieren; jüngstes Jahr 2020: World-Wert größer als Germany-Wert größer als France-Wert | Linien für die 5 größten **Länder** des Jahres 2020 (Regionen nicht in der Vorwahl, FR-002); im Testfall genügt: Germany und France sichtbar, `World` nicht vorgewählt | FR-002, FR-004 |
| TD-T1-07 Achsen, Tooltip, Lücke sichtbar | L2 | Fixture: Germany-Lücke 1990–1999 | X-Achse «Jahr», Y-Achse Einheit (Standard Tonnen pro Jahr); Hover/Tooltip auf 2020 zeigt «Germany», «2020», Wert im de-DE-Format; Segment 1990–1999 unterbrochen (Chart.js-`null`) | FR-004, C-004 |
| TD-T1-08 Seite lädt offline | L2 | Request-Log der Seitenladung | Anfragen nur an same-origin (HTML, CSS, JS, `chart.umd.min.js`, countries/production/metadata.json); `html[lang="de"]`; keine Anfrage an Drittsysteme | NFR-003, C-004 |
| TD-T1-09 Quellen-Footer | L2 | Fuß der Seite | «Our World in Data, CC BY 4.0» (verlinkt) plus Datenstand aus `metadata.json` angezeigt | FR-010, C-002 |

## 2. T2 — Verbrauch, Metrik-Tabs, Lazy-Loading

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T2-01 Erstanfrage ohne_lazy-Slices | L2 | publish aus Fixture; Seite laden | Angefragt: `countries.json`, `production.json`, `metadata.json`; **kein** `consumption.json`/`import.json`/`export.json` | NFR-001, ADR-003 |
| TD-T2-02 Wechsel lädt genau einmal | L2 | Tab «Ölverbrauch» klicken, zurück zu «Ölproduktion», wieder vor | Genau 1 Request auf `consumption.json` insgesamt; zweiter Wechsel aus dem Cache (Request-Zähler unverändert); Diagramm/Daten von Verbrauch zeigen die Länder der Fixture | FR-001, ADR-003 |
| TD-T2-03 Wechsel aktualisiert Diagramm und Achsen | L2 | Wechsel Produktion → Verbrauch | Liniensätze und Y-Achsenbeschriftung folgen der Metrik (Verbrauchswerte der Fixture sichtbar) | FR-004 |
| TD-T2-04 Ölproduktion vorgewählt | L2 | frisches Laden | aktiver Tab «Ölproduktion», Diagramm zeigt Produktion | FR-001 |

## 3. T3 — Country-Picker (1–10)

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T3-01 Suche filtert | L2 | `publish/` aus Fixture; in der Suche `Germany` eingeben | Trefferliste zeigt `Germany`; Treffer nicht vorab nur an Buchstaben-Anfangsposition | FR-002 |
| TD-T3-02 1–10-Grenze oben | L2 | 10 Länder wählen, 11. anklicken | 11. Auswahl wird abgelehnt, sichtbarer Hinweis (Fehlermeldung/Tooltipp), Auswahl bleibt bei 10 | FR-002 |
| TD-T3-03 1-Grenze unten | L2 | letzte Auswahl entfernen | Entfernen der letzten verbleibenden Auswahl wird abgelehnt (mind. 1) mit Hinweis | FR-002 |
| TD-T3-04 Regionen gekennzeichnet | L2 | Picker öffnen | `World` (und Fixture-Regionen) mit sichtbarer Regionskennzeichnung an Picker, Diagrammlegende und Tabelle | FR-002 |
| TD-T3-05 Auswahl ändert Diagramm sofort | L2 | France zusätzlich wählen, Germany entfernen | Diagramm-LineNumber ändert sich ohne Reload | FR-002, FR-004 |
| TD-T3-06 Tastaturdurchlauf | L2 | Nur Tastatur: Fokus sichtbar, Suche per Tasten, Auswahl/Abwahl per Enter/Leertaste, Entfernen per Taste | Alle Schritte gelingen; Fokusordnung logisch; kein Punkt nur mit Maus erreichbar | NFR-002 |
| TD-T3-07 Picker ab 320 px | L2 | Viewport 320 × 640 | Picker vollständig bedienbar; `scrollWidth` ≤ 320 | FR-002, NFR-004 |

## 4. T4 — Zeitraum und Anzeigeeinheit

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T4-01 Standardzeitraum | L2 | Seite laden (Fixture Germany 1965–2020) | Startjahr 1965, Endjahr 2020 (vollständiger verfügbarer Zeitraum der aktiven Metrik) | FR-003 |
| TD-T4-02 Startjahr nach Endjahr abgelehnt | L2 | Start 2020, End 1965 | Ablehnung mit sichtbarem Hinweis; vorherige Darstellung bleibt erhalten (kein leeres Diagramm) | FR-003 |
| TD-T4-03 Umrechnung TWh → Tonnen → Barrel | L2 | Fixture Germany 2020 = 1,0 TWh | Tonnen-Anzeige = 86.000 (de-DE-Format «86.000»); Barrel-Anzeige = 86.000 ÷ 7,33 (= 11.732,6, entsprechend gerundet); Achse und Tooltip tragen jeweils die Einheit | FR-008, C-004, Glossar Umrechnungsfaktor |
| TD-T4-04 Umrechnung TBPD (Platzhalter bis T6) | L2 | nach T6: Fixture-EIA-Wert 1,0 TBPD | Barrel/Jahr = 365.000; Tonnen = 365.000 ÷ 7,33 | FR-008, ADR-005 |
| TD-T4-05 Faktoren sichtbar am Umschalter | L2 | Umschalter ansehen | Faktoren (TWh × 86.000; ÷ 7,33; TBPD × 365.000) stehen sichtbar am Bedienelement | FR-008, OQ-003 |
| TD-T4-06 Zeitraum spiegelt aktive Metrik | L2 | nach T6: auf Ölimport wechseln | Zeitraum-Grenzen umfassen die Jahre der EIA-Serie (nicht 1965) | FR-003 |
| TD-T4-07 de-DE-Zahlenformat | L2 | Tooltip und Tabelle mit Fixture-Wert `123.457` | Anzeige «123.457» bzw. tausendertrennt, Dezimaltrennzeichen Komma | C-004 |

## 5. T5 — Vergleichstabelle und Top-10

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T5-01 Jahr-Standard | L2 | Seite laden (Fixture: jüngstes Jahr mit Daten 2020) | Jahr-Wahl steht auf 2020 (jüngstes Jahr **mit Daten** — nicht das letzte Kalenderjahr); Tabelle und Top-10 speisen sich daraus | FR-005, FR-006 |
| TD-T5-02 Startrichtung absteigend, Umschaltung per Kopf | L2 | Seite laden (Fixture 2020: World 10,0; Germany 4,0; France 1,0); dann Kopf «Wert» per Tastatur klicken | Initial absteigend nach Wert sortiert: Rang 1 = World (größter Wert), dann Germany, dann France; nach Kopf-Klick wechselt die Sortierung auf-/absteigend nach Wert, aktive Richtung erkennbar, Kopf ist per Tastatur aktivierbar | FR-005, NFR-002 |
| TD-T5-03 Tabellenzeilen und alphabetischer Tie-Break | L2 | Fixture-Zeile `Belgium,BEL` mit 2020-Wert 4,0 ergänzt (Gleichstand mit Germany); Tabelle für 2020 lesen | Reihenfolge initial: World (10,0), dann **Belgium vor Germany** (beide 4,0 — bei gleichem Wert entscheidet der Ländername alphabetisch aufsteigend), dann France (1,0); jede Zeile enthält Rang, Land bzw. Region und Wert; Rang 1 = größter Wert; Regionen nehmen an der Tabelle teil | FR-005 |
| TD-T5-04 Top-10 ohne Regionen | L2 | Jahr 2020; dann auch 2015 (nur France in der Fixture) | Rangliste enthält ausschließlich Länder (kein `World`), unabhängig vom gewählten Jahr | FR-006 |
| TD-T5-05 Einheit folgt Umschalter | L2 | nach T4: Einheit wechseln | Tabellen- und Top-10-Werte wechseln die Einheit mit | FR-005, FR-008 |
| TD-T5-06 Tabellensemantik | L3 | DOM-Prüfung | Echtes `<table>` mit Kopfzeile (`<th scope>`), sortierbare Köpfe als Buttons/Fokusziele | NFR-002, FR-004-Kompensation (ADR-001) |

## 6. T6 — EIA-Integration

**Prinzip:** alle EIA-Interaktion über konservierte Fixtures in `tests/fixtures/eia/` und gepatchte HTTP-Schicht; **kein Test spricht die Live-API an.** Der Live-Check der Exports-Annahme (OQ-002) ist bewusst **kein** automatisierter Test, sondern der erste manuelle Build der Betreuer/in; sein Ergebnis ist ein Konstanten-Eintrag, den die Fixture-Tests dann verankern.

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T6-01 Facet-Verifikation vor dem Abruf | L1 | Opener-Lauf: Facet-Route antwortet mit recorded Liste (productId-Liste enthält «5», activityId-Liste enthält Imports- und angenommenen Exports-Wert) | Erst Facet-Prüfung, dann Datenabruf; beide verwendeten Facet-Werte landen in `metadata.json` | ADR-005, FR-007 |
| TD-T6-02 Unbekannter Facet-Wert → Abbruch | L1 | Recorded Facet-Liste **ohne** den erwarteten Exports-Wert | kontrollierter Abbruch (Exit ≠ 0): Meldung nennt Facet-Id, erwarteten Wert, die gefundenen Werte und den curl zur Nachprüfung | NFR-005, ADR-005, OQ-002 |
| TD-T6-03 Leere Antwort → Abbruch | L1 | Datenseite `rows: []` trotz gültigen Facets | kontrollierter Abbruch mit Hinweis auf die leere Abfrage | NFR-005 |
| TD-T6-04 429 → Backoff, dann Abbruch | L1 | Opener liefert zweimal 429, danach 429 | Retry mit Backoff (Zahl der Versuche begrenzt), dann kontrollierter Abbruch; `time.sleep`-Dauer wird gemessen/gespyt, kein echter Warteeinstatz im Test | NFR-005, ADR-005 |
| TD-T6-05 Fehlender Key → Abbruch | L1 | `EIA_API_KEY` nicht gesetzt | kontrollierter Abbruch **vor** dem ersten Request; Opener bricht Assertion bei jedem Request (Beweis: kein Request gefeuert) | C-006, NFR-005 |
| TD-T6-06 Paging | L1 | Recorded Datenseiten: Seite 1 mit Pagination-Marker, Seite 2 ohne | beide Seiten werden geladen und zusammengeführt; serienlänge entspricht der Fixture | FR-007, ADR-005 |
| TD-T6-07 iso_code-Zuordnung und Kosovo | L1 | EIA-Testseite mit Codes `DEU`, `FRA`, unbekanntem `ZZZ`; `oilstats/config.py` mit Kosovo-Eintrag | `import.json` enthält Germany/France (Werte in TBPD, Quelleinheit); Kosovo aus config; `ZZZ` entfällt und wird im Build-Protokoll mit Zähler genannt | FR-007, Glossar Land |
| TD-T6-08 metadata führt Facet-Werte und Abrufdatum | L1 | Normaler Fixtur-Lauf | `metadata.json` enthält verwendete `productId`/`activityId`-Werte und EIA-Abrufdatum | FR-010, ADR-005 |
| TD-T6-09 Vier Metriken im UI | L2 | publish aus OWID+EIA-Fixtures; alle vier Tabs durch | Import/Export laden lazy (Muster wie TD-T2-02), Diagramm zeigt TBPD-basierte Serien, Achse mit Einheit | FR-007, FR-001 |
| TD-T6-10 Einheiten für TBPD | L2 | nach T4-Muster | Barrel/Jahr = TBPD × 365.000; Tonnen = ÷ 7,33; Anzeige konsistent in Achse, Tooltip, Tabelle | FR-008, ADR-005 |

## 7. T7 — Zugänglichkeit und Reaktionsfähigkeit

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T7-01 axe-core 0 Verletzungen | L3 | Ansichtsmatrix: 4 Metriken × 2 Einheiten, je mit Standardauswahl und mit zeitweilig leerer Ergebnisfläche | axe-core (Stufen A + AA) meldet 0 Verletzungen je Ansicht | NFR-002 |
| TD-T7-02 Tastatur komplett | L3 | Nur Tastatur durch alle Bedienelemente (Picker, Zeitraum, Einheit, Sortierung, Jahr) | sichtbarer Fokus überall, sinnvolle Reihenfolge, alle Aktionen erreichbar | NFR-002 |
| TD-T7-03 Kontrast | L3 | berechnete Styles aller Text-/Hintergrundpaare | Kontrast ≥ 4,5:1 (inkl. Hinweis-/Fehlertext) | NFR-002 |
| TD-T7-04 Diagramm-Alternative | L3 | Canvas-Rollen prüfen | Canvas trägt `role="img"` + sprechendes `aria-label`; alle Diagrammwerte der gewählten Ansicht sind in der Vergleichstabelle (TD-T5-03) lesbar | NFR-002, ADR-001 |
| TD-T7-05 Breitensweep | L3 | 320 / 375 / 768 / 1280 / 1920 px | `scrollWidth` ≤ Viewportbreite (kein horizontales Scrollen); Diagramm resizes | NFR-004 |
| TD-T7-06 Browsermatrix | L2/L4 | Playwright Chromium und WebKit vollständig; Firefox/Edge/Safari (letzte zwei) manuell nach Anleitung | Kernpfade (T2–T5-Prüfliste) bestehen in Chromium/WebKit; manuelle Liste für Safari/Edge/Firefox ausgefüllt | C-005 |

## 8. T8 — Veröfentlichung

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T8-01 `--publish` synchronisiert korrekt | L1 (Integration) | Test-Repo mit bare Remote; `--publish` laufen lassen | gh-pages-Zweig am Remote enthält exakt die Dateien aus `publish/` (Vergleich der Dateiliste + Byte-Vergleich je Datei); `.nojekyll` liegt in der Wurzel; `publish/` bleibt auf main durch `.gitignore` ignoriert | C-001, ADR-004 |
| TD-T8-02 Verzeichnisgröße | L1 | veröffentlichtes Verzeichnis messen | Größe < 100 MB (C-001) | C-001 |
| TD-T8-03 Lighthouse Mobile | L4 | Lighthouse (Mobile-Profil) gegen die veröfentlichte URL nach dem echten Push | Performance: interaktiv unter 2 s; Erstanfrage (HTML+CSS+JS+JSON+Chart.js) ≤ 1,5 MB | NFR-001 |
| TD-T8-04 Kein Drittraffic nach Laden | L4 | Netzwerkprotokoll einer geladenen veröfentlichten Seite (Playwright/Lighthouse-Netzwerkprotokoll) | nach Abschluss der Erstanfrage 0 Anfragen an Drittsysteme (NFR-003); das Netzwerkprotokoll wird als Nachweis gesichert | NFR-003 |
| TD-T8-05 Seitenquellen-Origin | L2 | Anfragen der veröfentlichten Seite | alle Datenanfragen same-origin; `chart.umd.min.js` lokal (Version im Dateikopf), kein CDN | NFR-003, ADR-001 |

## 9. Abdeckung FR / NFR / C

| Anforderung | Deckende Tests |
|---|---|
| FR-001 | TD-T2-02/04, TD-T6-09 |
| FR-002 | TD-T1-06, TD-T3-01…07 |
| FR-003 | TD-T4-01/02/06 |
| FR-004 | TD-T1-03/07, TD-T2-03, TD-T5-06 |
| FR-005 | TD-T5-01…03/05 |
| FR-006 | TD-T5-01/04 |
| FR-007 | TD-T6-01/06/07/09 |
| FR-008 | TD-T4-03…05, TD-T5-05, TD-T6-10 |
| FR-009 | TD-T1-01…05, TD-T6-01/02/03/04/05/06/07/08 |
| FR-010 | TD-T1-05/09, TD-T6-08, TD-T8-04 |
| NFR-001 | TD-T2-01, TD-T8-03 |
| NFR-002 | TD-T3-06, TD-T5-02/06, TD-T7-01…04 |
| NFR-003 | TD-T1-08, TD-T8-04/05 |
| NFR-004 | TD-T3-07, TD-T7-05 |
| NFR-005 | TD-T1-01/02, TD-T6-02…05 |
| C-001 | TD-T8-01/02 |
| C-002 | TD-T1-05/09 |
| C-003 | TD-T6-01/05 (nur EIA/OWID im Build; keine dritte Quelle im Request-Log, TD-T1-08) |
| C-004 | TD-T1-07/08, TD-T4-03/07 |
| C-005 | TD-T7-06 |
| C-006 | TD-T6-05; zusätzlich Statischer Scan (L1): Schlüssel/Muster aus `EIA_API_KEY` erscheint in keinem committeten File; der Test selbst liest den Key nur aus der Umgebungsvariablen |

## 10. Grenzen des Tests (nicht beobachtbar oder nicht vollständig honorierbar)

- **NFR-001 «unter 2 Sekunden interaktiv»: nur auf der veröfentlichten URL (TD-T8-03) mit Lighthouse approximierbar; «Standard-Breitband» ist eine Throttling-Einstellung des Werkzeugs, kein messbarer Netzstandard.** Lokal wird nur die Volumenbedingung (≤ 1,5 MB, TD-T2-01) hart geprüft.
- **C-005 Safari und Edge:** auf Linux-Umgebung nicht als echte Safari/Edge-Instanzen automatisierbar — WebKit/Chromium über Playwright nähern an (TD-T7-06); die „letzten zwei Hauptversionen“ auf echten Systemen bleiben manuelle Prüfliste.
- **C-006 «niemals committet»:** als Verhaltens-Td nur im Umfang TD-T6-05 plus Scan prüfbar; der Rest ist Prozessregel (Review), kein Testfall.
- **NFR-005 «zwei Läufe byte-identisch»:** literal formuliert, aber ADR-003 legt fest, dass nur Läufe am selben Tag byte-identisch sein müssen (Abrufdatum in metadata). Der Test folgt ADR-003 (TD-T1-02).
- **OQ-002 Exports-Annahme:** der Live-Verifikationslauf (ADR-005) ist dem ersten manuellen Build vorbehalten; Automatisierung endet am kontrollierten Abbruch (TD-T6-02).

## 11. Gelöste Fragen (FQ)

Alle drei FQ sind 2026-12-20 gelöst: FQ-1 durch ADR-002 (Kommando-Flags `--owid-csv`/`--eia-fixture-dir`, nur Quelle, nie Verhalten); FQ-2 durch die Glossar-Zeile «Datenstand» (je Quelle Release-URL/Abrufdatum, ISO-8601 — keine CSV-Prüfsumme als Datenstand); FQ-3 durch die genehmigte FR-005-Klausel (initial absteigend, Rang 1 = größter Wert, Tie-Break alphabetisch aufsteigend, benutzersortierbar — abgedeckt von TD-T5-02/03).
