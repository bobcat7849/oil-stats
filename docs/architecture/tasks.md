# Implementierungs-Aufgaben — oil-stats

Acht vertikale Schnitte in Abhängigkeitsreihenfolge; jeder ist für sich demonstrierbar. ADR-001…ADR-005 sind verbindlich. Die „Verifikation" je Aufgabe ist zugleich der Testentwurf für Stufe 3; Build-Tests laufen offline mit Fixture-CSV und konservierten EIA-Antworten — geprüft wird das Verhalten des Codes, nie der Inhalt mitgelieferter Dateien.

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

## T6 — EIA-Integration: Ölimport und Ölexport
**Blocked by:** T1 (Build-Pipeline), T2 (Metrik-Tabs); parallel zu T3–T5 möglich.
**Liefert:** Der Build-Schritt verifiziert die EIA-Facet-Werte (productId „5 – Petroleum and other liquids", activityId Imports/Exports) vor dem Abruf, lädt beide Serien mit Paging, ordnet über `iso_code` zu (Kosovo manuell) und schreibt `import.json`/`export.json` in TBPD; die Seite hat vier Metriken mit lazy geladenen Außenhandels-Slices; jede falsche Annahme aus OQ-002 endet im kontrollierten Abbruch.
**Bezüge:** FR-007, FR-009; NFR-005; C-003, C-006.
**Verifikation:** Konservierte EIA-Antworten: ungültiger Facet-Wert → Abbruch mit Facet-Name, gefundenen Werten und curl; leere Antwort → Abbruch; 429 → Backoff, dann Abbruch; fehlender Key → Abbruch. Ein Live-Lauf mit echtem Key bestätigt oder korrigiert die Exports-Annahme (ein Konstanten-Eintrag).
- [ ] Abbruchmeldungen nennen den zu prüfenden Facet-Wert
- [ ] Import/Export erscheinen als Metriken; TBPD-Umrechnung × 365.000 Barrel bzw. ÷ 7,33 Tonnen
- [ ] metadata.json führt verwendete Facet-Werte und EIA-Abrufdatum

## T7 — Zugänglichkeit und Reaktionsfähigkeit komplett
**Blocked by:** T3, T4, T5, T6.
**Liefert:** Alle Bedienelemente per Tastatur (sichtbarer Fokus, sinnvolle Reihenfolge); Textkontrast mindestens 4,5:1; axe-core-Audit (A und AA) meldet auf jeder Ansicht 0 Verletzungen; 320–1920 px ohne horizontales Seitenscrollen; Browsermatrix Chrome/Firefox/Edge/Safari (je letzte zwei).
**Bezüge:** NFR-002, NFR-004; C-005.
**Verifikation:** axe-core je Ansicht (Metrik × Einheit × Beispielzustand); manuelle Tastaturdurchläufe; Breitensweep 320/375/768/1280/1920.
- [ ] axe-core: 0 Verletzungen Stufe A und AA auf jeder Ansicht
- [ ] Keine horizontale Seitenscrollleiste ab 320 px
- [ ] Diagrammwerte über die Vergleichstabelle zugänglich (FR-005/NFR-002)

## T8 — Veröfentlichtung auf GitHub Pages und Lastmessung
**Blocked by:** T6, T7.
**Liefert:** `--publish` baut, synchronisiert `publish/` in den gh-pages-Zweig und pusht; Pages-Einstellung „gh-pages / (root)" aktiviert, `.nojekyll` liegt in der Wurzel; Lighthouse (Mobile-Profil) bestätigt unter 2 Sekunden interaktiv und höchstens 1,5 MB Erstanfrage; das Netzwerkprotokoll der geladenen Seite zeigt nach dem Laden keine Anfragen an Drittsysteme.
**Bezüge:** C-001, C-002; NFR-001, NFR-003; FR-010.
**Verifikation:** Lighthouse-Bericht gegen die veröfentlichte URL; Netzwerkprotokoll nach Erstladung; Verzeichnisgröße gegen C-001 (100 MB).
- [ ] `--publish` endet mit gepushtem gh-pages-Stand, der `publish/` entspricht
- [ ] Lighthouse Mobile: unter 2 s interaktiv, Erstanfrage höchstens 1,5 MB
- [ ] Keine Anfrage an Dritte nach dem Laden
