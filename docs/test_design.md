# Test-Design — oil-stats (Stage 3, QA)

Design der Tests für die Tasks T1–T9 (docs/architecture/tasks.md). Grundlage: docs/requirements.md, docs/glossary.md, docs/architecture/overview.md, ADR-001…ADR-006. Der Entwurf ist vor der Implementierung entstanden; er prüft Code-Verhalten, nie den Inhalt mitgelieferter oder Live-Daten (kein Shipped-Data-Assertion, keine Netz-Zugriffe in Tests).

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
- `tests/fixtures/comtrade/*.json` — konservierte Comtrade-Antworten in der laut ADR-006 dokumentierten Form `{"elapsedTime","count","data":[…],"error"}`; Zeilen mit `refYear`/`period`, `reporterCode` (M49), `reporterISO`, `netWgt` (kg), `primaryValue`, `isAggregate` und `partnerCode=0`-Welt-Aggregatzeile je Reporter und Jahr; Seiten `data-export.json` plus `data-export-offset{n}.json`, einschließlich einer Zeile mit der live verifizierten Deutschland-2020-Werten (TD-T9-06); Patchmuster wie bei EIA, Einspeisung per `--comtrade-fixture-dir` (ADR-006).
- Vor jedem L2–L4-Lauf baut der Test `publish/` aus den Fixtures (`python3 scripts/build_data.py --owid-csv tests/fixtures/owid_min.csv --eia-fixture-dir tests/fixtures/eia --comtrade-fixture-dir tests/fixtures/comtrade` — wenn das Kommando anders aufgebaut ist, über die im Code vorhandene Einspeisemöglichkeit; andernfalls ist die Fixture-Einspeisung als Frage **FQ-1** zu klären).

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

**Prinzip:** alle EIA-Interaktion über konservierte Fixtures in `tests/fixtures/eia/` und gepatchte HTTP-Schicht; **kein Test spricht die Live-API an.** EIA liefert nur die Importe (activityId «3» auf productId «5 – Petroleum and other liquids», ADR-005/ADR-006): die Facet-Verifikation des Preflights prüft genau diese zwei Werte gegen die Facetliste; die EIA-Exports-Annahme aus OQ-002 ist mit ADR-006 gestrichen (Ölexport liegt bei T9/UN Comtrade). Der EIA-Live-Check der Import-Facet-Werte ist bewusst **kein** automatisierter Test, sondern Teil des ersten manuellen Builds der Betreuer/in; sein Ergebnis ist ein Konstanten-Eintrag, den die Fixture-Tests dann verankern.

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T6-01 Facet-Verifikation vor dem Abruf | L1 | Opener-Lauf: Facet-Route antwortet mit recorded Liste (productId-Liste enthält «5», activityId-Liste enthält «3») | Erst Facet-Prüfung, dann Datenabruf; die verwendeten Facet-Werte landen in `metadata.json` | ADR-005, FR-007 |
| TD-T6-02 Facet-Wert fehlt in der Facetliste → Abbruch | L1 | Recorded Facet-Liste **ohne** activityId «3» (Variante: **ohne** productId «5») | kontrollierter Abbruch (Exit ≠ 0): Meldung nennt Facet-Id, erwarteten Wert, die gefundenen Werte und den curl zur Nachprüfung; der Exports-Anteil ist Out-of-Scope für T6 — dessen Preflight-/Abbruchfälle liegen bei T9 (TD-T9-02/03) | NFR-005, ADR-005 |
| TD-T6-03 Leere Antwort → Abbruch | L1 | Datenseite `rows: []` trotz gültigen Facets | kontrollierter Abbruch mit Hinweis auf die leere Abfrage | NFR-005 |
| TD-T6-04 429 → Backoff, dann Abbruch | L1 | Opener liefert zweimal 429, danach 429 | Retry mit Backoff (Zahl der Versuche begrenzt), dann kontrollierter Abbruch; `time.sleep`-Dauer wird gemessen/gespyt, kein echter Warteeinstatz im Test | NFR-005, ADR-005 |
| TD-T6-05 Fehlender Key → Abbruch | L1 | `EIA_API_KEY` nicht gesetzt | kontrollierter Abbruch **vor** dem ersten Request; Opener bricht Assertion bei jedem Request (Beweis: kein Request gefeuert) | C-006, NFR-005 |
| TD-T6-06 Paging | L1 | Recorded Datenseiten: Seite 1 mit Pagination-Marker, Seite 2 ohne | beide Seiten werden geladen und zusammengeführt; serienlänge entspricht der Fixture | FR-007, ADR-005 |
| TD-T6-07 iso_code-Zuordnung und Kosovo | L1 | EIA-Testseite mit Codes `DEU`, `FRA`, unbekanntem `ZZZ`; `oilstats/config.py` mit Kosovo-Eintrag | `import.json` enthält Germany/France (Werte in TBPD, Quelleinheit); Kosovo aus config; `ZZZ` entfällt und wird im Build-Protokoll mit Zähler genannt | FR-007, Glossar Land |
| TD-T6-08 metadata führt Facet-Werte und Abrufdatum | L1 | Normaler Fixtur-Lauf | `metadata.json` enthält verwendete `productId`/`activityId`-Werte und EIA-Abrufdatum | FR-010, ADR-005 |
| TD-T6-09 Drei Metriken im UI; vier erst nach T9 | L2 | publish aus OWID+EIA-Fixtures; alle drei Tabs durch | Drei Metriken (Ölproduktion, Ölverbrauch, Ölimport) im UI; Import lädt lazy (Muster wie TD-T2-02), Diagramm zeigt TBPD-Serie, Achse mit Einheit; **der vollständige vier-Metriken-UI-Zustand wird erst mit T9 erreicht und dort von TD-T9-11 abgedeckt** (`export.json`, vierte Metrik Ölexport) | FR-007, FR-001 |
| TD-T6-10 Einheiten für TBPD | L2 | nach T4-Muster | Barrel/Jahr = TBPD × 365.000; Tonnen = ÷ 7,33; Anzeige konsistent in Achse, Tooltip, Tabelle | FR-008, ADR-005 |
| TD-T6-11 Statischer Scan: kein Key im Repo | L1 | Repo-Dateien (ohne `.git`/`publish`/`node_modules`) und `publish/` nach hartcodierten Keys und gesetzten Key-Werten durchsuchen; `.gitignore` auf `.env` prüfen | kein Key-Muster und kein Key-Wert in committeten Dateien oder `publish/`; `.env` ist ignoriert; `EIA_API_KEY` und `COMTRADE_SUBSCRIPTION_KEY` werden aus der Umgebung gelesen | C-006 |
| TD-T6-12 `.env` lädt Key, Umgebungsvariable hat Vorrang | L1 | `.env` mit `COMTRADE_SUBSCRIPTION_KEY` und `EIA_API_KEY`; einmal ohne Umgebungsvariable, einmal mit gesetztem `EIA_API_KEY` | Key aus `.env` wird geladen; eine bereits gesetzte Umgebungsvariable bleibt unverändert (Vorrang) | C-006 |
| TD-T6-13 Fehlende `.env` ist kein Fehler | L1 | `load_dotenv` auf einen nicht existierenden Pfad | kein Fehler, keine Variable gesetzt | C-006 |
| TD-T6-14 `.env`-Key landet nie in `publish/` | L1 | `build_project` mit `dotenv_path` auf temporäre `.env` mit Key und Live-Comtrade-Opener; Ausgabeverzeichnis scannen | Key wird für den Abruf genutzt; `.env` fehlt im Ausgabeverzeichnis, keine Ausgabedatei enthält den Key | C-006, NFR-003 |

## 6a. T9 — Comtrade-Integration: Ölexport

**Prinzip:** alle Comtrade-Interaktion über konservierte Fixtures in `tests/fixtures/comtrade/` und gepatchte HTTP-Schicht (ADR-002-Muster, `--comtrade-fixture-dir`); **kein Test spricht die Live-API an.** Die unverifizierten Live-Annahmen (ADR-006: Subscription-Route mit Key, `reporterCode=all`-Chunk unter der 500er-Grenze, `reporterISO`-Belegung, Kosovo-Reportercode) sind dem ersten manuellen Build vorbehalten; automatisiert wird nur der kontrollierte Abbruch mit handlungsfähiger Meldung.

| Test | Stufe | Ablauf | Erwartung | Bezüge |
|---|---|---|---|---|
| TD-T9-01 Preflight-Verifikation vor dem Abruf | L1 | Opener-Lauf: Recorded Antwort für das jüngste Jahr in der Form `{"elapsedTime","count","data":[…],"error"}` mit den erwarteten Feldern (`refYear`, `reporterISO`, `netWgt`, `isAggregate`) und einer `partnerCode=0`-Welt-Aggregatzeile je Reporter | Erst Preflight (Route `/data/v1/get/C/A/HS` und HS-Code 2709 geprüft), dann Jahresabrufe (`reporterCode=all&period={jahr}&partnerCode=0&flowCode=X`); verwendete Route/Annahmen landen in `metadata.json` | ADR-006, NFR-005, C-003 |
| TD-T9-02 Preflight ohne erwartete Felder → Abbruch | L1 | Variante a: Antwort ohne `netWgt`; Variante b: `data: []`; Variante c: ungültiges JSON | je kontrollierter Abbruch (Exit ≠ 0): Meldung nennt die Route-Annahme, den HS-Code 2709 und den **keylosen curl** der Preview-Route zur Nachprüfung | NFR-005, ADR-006 |
| TD-T9-03 Leere Jahresabfrage → Abbruch | L1 | Datenseite `data: []` trotz bestandenem Preflight | kontrollierter Abbruch mit Hinweis auf die leere Abfrage und dem keylosen curl | NFR-005, ADR-006 |
| TD-T9-04 429 → Backoff, dann Abbruch | L1 | Opener liefert wiederholt 429 («Rate limit is exceeded» — live am 2026-12-20 an der Preview-Route gesehen) | Retry mit Backoff (1 Abruf/s-Konvention; `time.sleep` wird gespyt, kein echter Warteeinstatz im Test), begrenzte Versuchsanzahl, dann kontrollierter Abbruch | NFR-005, ADR-006 |
| TD-T9-05 Fehlender COMTRADE_SUBSCRIPTION_KEY im Live-Modus → Abbruch | L1 | `COMTRADE_SUBSCRIPTION_KEY` nicht gesetzt | kontrollierter Abbruch **vor** dem ersten Request; Opener bricht Assertion bei jedem Request (Beweis: kein Request gefeuert) | C-006, ADR-006 |
| TD-T9-06 kg → t an der live verifizierten Zeile | L1 | Fixture-Zeile Deutschland 2020: `reporterISO:"DEU"`, `netWgt:30554440.868` (live verifiziert am 2026-12-20), `isAggregate:true`, `period/refYear:2020` | `export.json` enthält `{"n":"Germany","s":…,"v":[…30554.441…]}` — 30.554.440,868 kg ÷ 1.000 = 30.554,440868 t, gerundet auf 3 Dezimalstellen: **30.554,441 t** | FR-007, FR-009, ADR-006 |
| TD-T9-07 ISO-Matching und Kosovo-Konstante | L1 | Fixture mit `reporterISO` `DEU`, `FRA`, `XKX` (Kosovo: Konstante in `oilstats/config.py` mit Comtrade-Reportercode und erwartetem reporterISO «XKX»), unbekanntem `ZZZ` und einer Zeile ohne `netWgt` | `export.json` enthält Germany/France/Kosovo (Werte in t); die `ZZZ`-Zeile und die netWgt-lose Zeile entfallen **je mit Zähler** im Build-Protokoll | FR-007, ADR-006, Glossar Land |
| TD-T9-08 Paginierung, falls angedeutet | L1 | Fixture: `data-export.json` mit `count` > gelieferten Zeilen plus `data-export-offset{n}.json` | Folgeseite wird nachgeladen und zusammengeführt; ohne Paginierungsmarker bleibt es beim je-Jahr-Abruf (unter der 500er-Grenze laut ADR-006-Annahme) | FR-007, ADR-006 |
| TD-T9-09 Determinismus | L1 | Zwei Läufe am selben Tag gegen OWID+EIA+Comtrade-Fixtures | byte-identische `export.json` und `metadata.json` (Datei-Hash-Vergleich) | NFR-005 |
| TD-T9-10 metadata führt Comtrade-Datenstand und Annahmen | L1 | Normaler Fixtur-Lauf | `metadata.json` führt Datenstand und Annahmen **je Quelle**: OWID (Release-URL, Abrufdatum), EIA (Abrufdatum, Facet-Werte), UN Comtrade (Abrufdatum, Route, HS-2709, partnerCode=0) | FR-010, ADR-006 |
| TD-T9-11 Vierte Metrik, Slice lazy geladen | L2 | publish aus allen drei Quellen-Fixtures; Tab «Ölexport» klicken, zurück zu «Ölproduktion», wieder vor | vier Metriken im UI; `export.json` lädt **exakt einmal** (Cache-Muster wie TD-T2-02); Diagramm und Achse zeigen die t-Werte der Fixture | FR-007, FR-001, ADR-003 |
| TD-T9-12 Anzeige t → Barrel | L2 | nach T4-Muster an der DE-2020-Fixturezeile (30.554,441 t) | Barrel/Jahr ≈ 4.168,41 (30.554,441 ÷ 7,33, gerundet); Tonnen-Anzeige direkt; Einheit konsistent in Achse, Tooltip, Tabelle | FR-008, ADR-006 |
| TD-T9-13 Quellenausweis und Umfangs-Hinweis | L2 | Fuß der Seite | UN Comtrade-Attribution (Quelle/Lizenz verlinkt, C-002-Modell) **plus Hinweis auf den Umfangsunterschied**: Export nur Rohöl (HS 2709) vs. EIA-Importe Rohöl + Ölprodukte | FR-010, C-002, ADR-006 (Trade-off) |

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
| FR-001 | TD-T2-02/04, TD-T6-09, TD-T9-11 |
| FR-002 | TD-T1-06, TD-T3-01…07 |
| FR-003 | TD-T4-01/02/06 |
| FR-004 | TD-T1-03/07, TD-T2-03, TD-T5-06 |
| FR-005 | TD-T5-01…03/05 |
| FR-006 | TD-T5-01/04 |
| FR-007 | Import-Anteil TD-T6-01/06/07/09; Export-Anteil TD-T9-06/07/11 |
| FR-008 | TD-T4-03…05, TD-T5-05, TD-T6-10, TD-T9-12 |
| FR-009 | TD-T1-01…05, TD-T6-01/02/03/04/05/06/07/08, TD-T9-01…09 |
| FR-010 | TD-T1-05/09, TD-T6-08, TD-T8-04, TD-T9-10/13 |
| NFR-001 | TD-T2-01, TD-T8-03 |
| NFR-002 | TD-T3-06, TD-T5-02/06, TD-T7-01…04 |
| NFR-003 | TD-T1-08, TD-T8-04/05 |
| NFR-004 | TD-T3-07, TD-T7-05 |
| NFR-005 | TD-T1-01/02, TD-T6-02…05, TD-T9-02…05/09 |
| C-001 | TD-T8-01/02 |
| C-002 | TD-T1-05/09, TD-T9-13 |
| C-003 | Drei Quellen: EIA-Importe TD-T6-01/05, Comtrade-Exporte TD-T9-01/10; keine vierte Quelle im Request-Log, TD-T1-08 |
| C-004 | TD-T1-07/08, TD-T4-03/07 |
| C-005 | TD-T7-06 |
| C-006 | TD-T6-05 (EIA_API_KEY), TD-T9-05 (COMTRADE_SUBSCRIPTION_KEY), TD-T6-12/13/14 (`.env`: Laden, Vorrang, nie in `publish/`); zusätzlich statischer Scan TD-T6-11: Key-Muster aus `EIA_API_KEY` und `COMTRADE_SUBSCRIPTION_KEY` erscheinen in keinem committeten File; die Tests lesen die Keys nur aus der Umgebungsvariable bzw. einer temporären `.env` |

## 10. Grenzen des Tests (nicht beobachtbar oder nicht vollständig honorierbar)

- **NFR-001 «unter 2 Sekunden interaktiv»: nur auf der veröfentlichten URL (TD-T8-03) mit Lighthouse approximierbar; «Standard-Breitband» ist eine Throttling-Einstellung des Werkzeugs, kein messbarer Netzstandard.** Lokal wird nur die Volumenbedingung (≤ 1,5 MB, TD-T2-01) hart geprüft.
- **C-005 Safari und Edge:** auf Linux-Umgebung nicht als echte Safari/Edge-Instanzen automatisierbar — WebKit/Chromium über Playwright nähern an (TD-T7-06); die „letzten zwei Hauptversionen“ auf echten Systemen bleiben manuelle Prüfliste.
- **C-006 «niemals committet»:** als Verhaltens-Td nur im Umfang TD-T6-05 plus Scan prüfbar; der Rest ist Prozessregel (Review), kein Testfall.
- **NFR-005 «zwei Läufe byte-identisch»:** literal formuliert, aber ADR-003 legt fest, dass nur Läufe am selben Tag byte-identisch sein müssen (Abrufdatum in metadata). Der Test folgt ADR-003 (TD-T1-02).
- **OQ-002 Exports-Annahme:** mit ADR-006 erledigt — die EIA-Exports-Annahme ist gestrichen, TD-T6-02 prüft nur noch den EIA-Preflight der Import-Facet-Werte (activityId «3», productId «5»); die Comtrade-Preflight-/Annahme-Abbrüche des Exports liegen bei T9 (TD-T9-02/03), ihre Live-Verifikation beim ersten manuellen Build.
- **UN Comtrade (ADR-006):** die unverifizierten Live-Annahmen (Subscription-Route mit Key und Quoten, `reporterCode=all`-Chunk unter der 500er-Grenze, `reporterISO`-Belegung je Zeile, Kosovo-Reportercode) sind dem ersten manuellen Build mit registriertem Key vorbehalten (ADR-006-Konsequenz); Automatisierung endet am kontrollierten Abbruch (TD-T9-02…05). Die Fixture-Tests decken nur die am 2026-12-20 dokumentierte Antwortform (Public-Preview-Schema) ab; kein Test spricht die Live-API an. Das Gäst-Rate-Limit der Preview-Route (429, live gesehen) trägt keinen Build — der Free-Tier mit 1 Abruf/s bleibt manuellem Rahmen (FR-009, kein CI).

## 11. Gelöste Fragen (FQ)

Alle drei FQ sind 2026-12-20 gelöst: FQ-1 durch ADR-002 (Kommando-Flags `--owid-csv`/`--eia-fixture-dir`, nur Quelle, nie Verhalten); FQ-2 durch die Glossar-Zeile «Datenstand» (je Quelle Release-URL/Abrufdatum, ISO-8601 — keine CSV-Prüfsumme als Datenstand); FQ-3 durch die genehmigte FR-005-Klausel (initial absteigend, Rang 1 = größter Wert, Tie-Break alphabetisch aufsteigend, benutzersortierbar — abgedeckt von TD-T5-02/03).
