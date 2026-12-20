# Implementierungs-Aufgaben — oil-stats

Acht vertikale Schnitte in Abhängigkeitsreihenfolge; jeder ist für sich demonstrierbar. ADR-001…ADR-006 sind verbindlich (ADR-005 supersediert; T6 entfallen mit der EIA, die Nummer wird nicht wiederverwendet). Die „Verifikation" je Aufgabe ist zugleich der Testentwurf für Stufe 3; Build-Tests laufen offline mit Fixture-CSV und konservierten Comtrade-Antworten — geprüft wird das Verhalten des Codes, nie der Inhalt mitgelieferter Dateien.

## T1 — Tracer Bullet: Ölproduktion von der Quelle bis ins Diagramm
**Blocked by:** keine.
**Liefert:** `python3 scripts/build_data.py` erzeugt aus der OWID-CSV deterministisch `production.json`, `countries.json` und `metadata.json` und kopiert die Seite nach `publish/`; die Seite zeigt das Verlaufsdiagramm Ölproduktion mit den fünf größten Ländern (nach jüngstem Jahr mit Daten) vorgewählt, Tooltip mit Land bzw. Region, Jahr und Wert, Achsen Jahr × Anzeigeeinheit, und den Quellen-Footer (Our World in Data, CC BY 4.0, Datenstand).
**Bezüge:** FR-002 (Vorwahl), FR-004, FR-009, FR-010; NFR-001, NFR-003, NFR-005; C-002, C-004.
**Verifikation:** Fixture-CSV: fehlende Pflichtspalte → Abbruch mit Spaltenname; zweiter Lauf → byte-identische Ausgaben. Seite lokal: Diagramm rendert aus `publish/`, keine Drittanfragen, `lang="de"`.
- [ ] Build-Schritt bricht kontrolliert ab, wenn `country`, `year`, `iso_code`, `oil_production_twh` oder `oil_energy_twh` fehlt (Meldung nennt die Spalte)
- [ ] Zwei Läufe mit gleicher Fixture erzeugen byte-identische Ausgaben
- [ ] Diagramm zeigt die Top-5-Produzenten mit sichtbaren Lücken für fehlende Jahre

## T2 — Ölverbrauch, Metrik-Umschalter, Lazy-Loading
**Blocked by:** T1.
**Liefert:** Metrik-Tabs Ölproduktion/Ölverbrauch (Ölproduktion vorgewählt); `consumption.json` wird erst beim ersten Wechsel geladen und gecacht; Diagramm und Achsen folgen der aktiven Metrik.
**Bezüge:** FR-001, FR-004; NFR-001.
**Verifikation:** Netzwerkprotokoll lokal: Erstanfrage lädt nur countries/production/metadata; der Wechsel lädt consumption genau einmal (zweiter Wechsel aus dem Cache).
- [ ] Erstanfrage überträgt kein consumption-/import-/export-JSON
- [ ] Metrikwechsel aktualisiert Diagramm und Achsenbeschriftung
- [ ] Zweimaliger Wechsel lädt das Slice nur einmal

## T3 — Country-Picker für 1–10 Länder und Regionen
**Blocked by:** T1 (countries.json, Diagramm); parallel zu T2 möglich.
**Liefert:** Durchsuchbare Liste über `countries.json`; Auswahl von 1 bis 10 wird durchgesetzt; Regionen (Welt, Kontinente, EU) sind überall als Region gekennzeichnet; jede Auswahl ändert die Linien im Diagramm sofort; alles vollständig per Tastatur bedienbar.
**Bezüge:** FR-002, FR-004; NFR-002, NFR-004.
**Verifikation:** Tastaturdurchlauf ohne Maus (sichtbarer Fokus, Enter/Leertaste, Entfernen); Picker funktioniert ab 320 px Breite.
- [ ] 1–10-Grenze durchgesetzt, mit Hinweis bei der 11. Auswahl
- [ ] Regionen sichtbar als Region gekennzeichnet
- [ ] Nur mit Tastatur: Suche, Auswahl, Abwahl gelingen

## T4 — Zeitraum und Anzeigeeinheit
**Blocked by:** T2 (Metrik-Zustand und Achsen).
**Liefert:** Start-/Endjahr-Steuerung (Standard: vollständiger verfügbarer Zeitraum; Startjahr nach Endjahr abgelehnt mit Hinweis); Einheiten-Umschalter Tonnen ↔ Barrel mit den Glossar-Faktoren, auf der Seite ausgewiesen; Zahlen im de-DE-Format.
**Bezüge:** FR-003, FR-008; C-004.
**Verifikation:** Umrechnungsprobe im Browser: TWh-Wert × 86.000 = Tonnenanzeige, ÷ 7,33 = Barrel; Zeitraum-Grenzen spiegeln die Jahre der aktiven Metrik.
- [ ] Startjahr nach Endjahr abgelehnt (Hinweis, keine leere Darstellung)
- [ ] Umschaltung ändert Achse und Tooltip konsistent
- [ ] Umrechnungsfaktoren stehen sichtbar am Einheiten-Umschalter

## T5 — Vergleichstabelle und Top-10-Rangliste
**Blocked by:** T4 (Anzeigeeinheit der Werte).
**Liefert:** Jahr-Wahl (Standard: jüngstes Jahr mit Daten) speist Vergleichstabelle und Top-10 gemeinsam; Tabelle Rang, Land bzw. Region und Wert, nach Wert sortierbar per Kopf, Regionen nehmen teil; Top-10 nur Länder, keine Regionen.
**Bezüge:** FR-005, FR-006; NFR-002.
**Verifikation:** Tabellensemantik (Kopfzeile, sortierbare Köpfe als Tasten); Top-10 für jedes wählbare Jahr ohne Regionen.
- [ ] Tabelle sortiert auf- und absteigend per Tastatur
- [ ] Top-10 enthält keine Regionen, egal welches Jahr
- [ ] Jahr-Standard ist das jüngste Jahr mit Daten der aktiven Metrik

## T7 — Zugänglichkeit und Reaktionsfähigkeit komplett
**Blocked by:** T3, T4, T5, T9.
**Liefert:** Alle Bedienelemente per Tastatur (sichtbarer Fokus, sinnvolle Reihenfolge); Textkontrast mindestens 4,5:1; axe-core-Audit (A und AA) meldet auf jeder Ansicht 0 Verletzungen; 320–1920 px ohne horizontales Seitenscrollen; Browsermatrix Chrome/Firefox/Edge/Safari (je letzte zwei).
**Bezüge:** NFR-002, NFR-004; C-005.
**Verifikation:** axe-core je Ansicht (Metrik × Einheit × Beispielzustand); manuelle Tastaturdurchläufe; Breitensweep 320/375/768/1280/1920.
- [ ] axe-core: 0 Verletzungen Stufe A und AA auf jeder Ansicht
- [ ] Keine horizontale Seitenscrollleiste ab 320 px
- [ ] Diagrammwerte über die Vergleichstabelle zugänglich (FR-005/NFR-002)

## T8 — Veröfentlichtung auf GitHub Pages und Lastmessung
**Blocked by:** T7, T9.
**Liefert:** `--publish` baut, synchronisiert `publish/` in den gh-pages-Zweig und pusht; Pages-Einstellung „gh-pages / (root)" aktiviert, `.nojekyll` liegt in der Wurzel; Lighthouse (Mobile-Profil) bestätigt unter 2 Sekunden interaktiv und höchstens 1,5 MB Erstanfrage; das Netzwerkprotokoll der geladenen Seite zeigt nach dem Laden keine Anfragen an Drittsysteme.
**Bezüge:** C-001, C-002; NFR-001, NFR-003; FR-010.
**Verifikation:** Lighthouse-Bericht gegen die veröfentlichte URL; Netzwerkprotokoll nach Erstladung; Verzeichnisgröße gegen C-001 (100 MB).
- [ ] `--publish` endet mit gepushtem gh-pages-Stand, der `publish/` entspricht
- [ ] Lighthouse Mobile: unter 2 s interaktiv, Erstanfrage höchstens 1,5 MB
- [ ] Keine Anfrage an Dritte nach dem Laden

## T9 — Comtrade-Handel: Ölimport und Ölexport
**Blocked by:** T1 (Build-Pipeline), T2 (Metrik-Tabs und Lazy-Infrastruktur); parallel zu T3–T5 möglich.
**Liefert:** `oilstats/sources/comtrade.py` ersetzt `oilstats/sources/eia.py` samt deren Fixtures und Tests (EIA-Entfall per Produkteinhaber-Entscheidung, ADR-006), verifiziert vor dem Abruf je Flow Route-Annahme und HS-2709 (Preflight), fragt je Jahr per GET ohne `reporterCode`-Parameter mit `partnerCode=0` und `flowCode=M`/`X` ab, wählt je Reporter-Jahr aus der neuesten Revision die netWgt-tragende C00-Zeile (motCode-0-/partner2Code-0-Präferenz; ohne solche Zeile FR-004-Lücke statt Abbruch — ADR-006), ordnet über die keylose Reporters.json-Referenz zu (Abrufdatum in metadata.json), rechnet kg → t (÷ 1.000) und schreibt `import.json` und `export.json` in t; Kosovo liegt in beiden Handelsslices nicht vor (kein Comtrade-Reporter); die Seite hat vier Metriken, Import und Export lazy geladen; jede falsche Annahme endet im kontrollierten Abbruch mit keylosem curl.
**Bezüge:** FR-007, FR-008 (t → Barrel ÷ 7,33), FR-009, FR-010; NFR-005; C-003, C-006.
**Verifikation (Samen für den QA-Testentwurf):** offline mit `--comtrade-fixture-dir` und konservierten Antworten je Flow (inklusive reporters.json-Fixture; C00-Zeilen je Reporter-Jahr mit motCode-Varianten, Spiegel-Schätz-Zeilen und partner2-Varianten nach den Live-Befunden Äthiopien 2000, Lesotho 2000, Simbabwe 2001 und Spanien 2002, Import): Preflight ohne erwartete Felder → Abbruch mit Annahme und keylosem curl; Antwort ohne Klassifikationsrevision → Abbruch; Lücke bei nur-null-netWgt: C00-Kandidaten ohne netWgt → verworfen mit Zähler «Zeile(n) mit fehlendem netWgt verworfen», Land-Jahr fehlt als FR-004-Lücke mit Lückenzähler, kein Abbruch; motCode-0-Präferenz: mehrere netWgt-tragende C00-Zeilen mit genau einer motCode-0-Zeile → diese wird gewählt, übrige Regimezeilen mit Zähler; motCode-0-Mehrdeutigkeit per partner2 gelöst: mehrere netWgt-tragende motCode-0-Zeilen mit genau einer partner2Code-0-Zeile → diese wird gewählt (Live-Befund Lesotho 2000, Import: identisches netWgt, Unterschied nur im partner2Code 0 vs. 710 via Südafrika); Lücke bei Mehrdeutigkeit nach der Präferenz-Kette: jede nach netWgt → motCode 0 → partner2Code 0 verbleibende Mehrdeutigkeit (ohne motCode-0-Zeile, ohne partner2Code-0-Zeile, exakt identische Zeilen, beliebige andere Konstellationen) → Land-Jahr fehlt als FR-004-Lücke mit Zähler «Land-Jahr mit mehrdeutigen C00-Zeilen übersprungen», kein Abbruch (Live-Befunde Simbabwe 2001, Import: motCode 3100/3200, und Spanien 2002, Import: 34 motCode-0-Zeilen, alle mit partner2-«via»-Zerlegung, keine mit partner2Code 0); Abbruch nur noch für Strukturfehler (fehlender reporterCode, keine Klassifikationsrevision, leere Antwort, ungültiges JSON, 429 nach Backoff, fehlender `COMTRADE_SUBSCRIPTION_KEY`); gemischte Revisionen: je Reporter-Jahr gewinnt die neueste, historische Reihen bleiben erlaubt (Live-Befund Südafrika 1988 nur H5); kg→t an der live verifizierten Deutschland-2020-Zeile (30.554.440,868 kg → 30.554,441 t); Zeilen ohne Reporters.json-Treffer → Überspringen mit Zähler; zwei Läufe byte-identisch; die Seite lädt `import.json`/`export.json` erst beim ersten Wechsel zur jeweiligen Metrik; `EIA_API_KEY` wird nicht mehr gelesen.
- [ ] Preflight-Abbruch je Flow nennt Route-Annahme, HS-Code und keylosen curl
- [ ] `import.json` und `export.json` führen t; Anzeige rechnet ÷ 7,33 in Barrel (FR-008)
- [ ] Gemischte Revisionen: je Reporter-Jahr gewinnt die neueste; fehlende Revision bricht kontrolliert ab
- [ ] Lückenregelung: Reporter-Jahr ohne netWgt-tragende C00-Zeile oder mit nach der Präferenz-Kette verbleibender Mehrdeutigkeit bleibt FR-004-Lücke mit Zählern; kontrollierter Abbruch nur noch für Strukturfehler
- [ ] Erster vollständiger Live-Build mit registriertem Key prüft die Subscription-Zeilenstruktur (Import 2025: 1296 Subscription- gegen 105 Preview-Zeilen) und die Free-Tier-Quote über rund 80 Abrufe
