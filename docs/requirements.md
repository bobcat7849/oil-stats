# Requirements — oil-stats: Erdöl-Statistiken pro Land

Projekt: Öffentliche, deutschsprachige Info-Seite mit Erdöl-Statistiken pro Land und zeitlichem Verlauf. Ölproduktion und -verbrauch stammen aus dem gepflegten OWID-Energy-Datensatz, Öl-Import und -Export aus der EIA International Data API (Produkteinhaber-Entscheid OQ-002, 2026-12-20), dargestellt als Verlaufsdiagramm, Vergleichstabelle und Top-N-Rangliste. Die Datenaufbereitung erfolgt im Repo als Build-Schritt zu statischem JSON (FR-009); die Seite läuft komplett ohne Backend auf GitHub Pages (Repo bobcat7849/oil-stats). Begriffe folgen `docs/glossary.md`.

## Datenquellen (verifiziert am 2026-12-20)

- **OWID-Energy-Datensatz (Ölproduktion, Ölverbrauch):** gepflegtes Nachfolge-Release unter https://catalog.ourworldindata.org/energy/owid_energy/ (CSV `owid_energy.csv`, CC BY 4.0). Live verifiziert: 19.494 Datenzeilen × 130 Spalten; Metrik-Spalten `oil_production_twh` (Ölproduktion) und `oil_energy_twh` (Ölverbrauch) in TWh, je Land bzw. Region und Jahr; Ölwerte bis einschließlich 2025 (Welt-Produktion 1900–2025, Welt-Verbrauch 1800–2025). Das ursprünglich bestätigte GitHub-Repo github.com/owid/energy-data ist seit dem 2026-12-15 archiviert und eingefroren (Öl-Daten bis 2024) — Grund des Wechsels auf das Nachfolge-Release (OQ-001).
- **EIA International Data API (Öl-Import, Öl-Export):** `https://api.eia.gov/v2/international/data` (EIA OpenData, Key erforderlich). Live verifiziert mit DEMO_KEY: Route aktiv; Facets `productId`, `activityId`, `countryRegionId`, `countryRegionTypeId`, `dataFlagId`, `unit`; activityId „3 – Imports" vorhanden (TBPD) für die Produkte „78 – OECD imports" und „781–787 – … imports, by source" (Importe nach Herkunftsland). Offen (Rate-Limit bei der Verifikation erschöpft): activityId „Exports" und productId „5 – Petroleum and other liquids" (Gesamt-Import/-Export je Land) ist noch nicht live geprüft und beim Build-Schritt (FR-009) erneut zu verifizieren (OQ-002).
- **Länder-Matching:** Führende Länderliste ist der OWID-Datensatz; EIA-Länder werden im Build-Schritt über den `iso_code` zugeordnet (z. B. DEU für Deutschland); Kosovo und die Regionen Welt, Kontinente und EU werden manuell gepflegt, da Kosovo ohne `iso_code` daher.

## Funktionale Anforderungen

| ID | Titel | User Story | Priorität | Status |
|---|---|---|---|---|
| FR-001 | Metrik wählen | Als Besucher/in möchte ich zwischen den vier Metriken Ölproduktion, Ölverbrauch, Ölimport und Ölexport wechseln, damit ich die für mich relevante Metrik im Blick behalte; beim Laden ist Ölproduktion vorgewählt. | High | Offen |
| FR-002 | Länder und Regionen wählen | Als Besucher/in möchte ich im Country-Picker eine oder mehrere Länder bzw. Regionen suchen und zwischen1 und 10 davon auswählen, damit ich sie vergleichen kann; Regionen (Welt, Kontinente, Europäische Union) sind überall eindeutig als Region gekennzeichnet, und beim Laden sind die fünf größten Länder der Standardmetrik vorgewählt. Länder- und Regionsnamen erscheinen in der Quellsprache Englisch (Produkteinhaber-Entscheid OQ-004). | High | Offen |
| FR-003 | Zeitraum wählen | Als Besucher/in möchte ich einen Zeitraum von Startjahr bis Endjahr wählen, damit ich den Verlauf auf die für mich relevanten Jahre begrenze; Standard ist der vollständige verfügbare Zeitraum, und Startjahr nach Endjahr wird abgelehnt. | High | Offen |
| FR-004 | Verlaufsdiagramm anzeigen | Als Besucher/in möchte ich für die gewählte Metrik, Länder bzw. Regionen und den Zeitraum ein Liniendiagramm mit einer Linie je Land bzw. Region sehe, damit ich Entwicklungen und Brüche erkenne; Achsen sind mit Jahr und Anzeigeeinheit beschriftet, der Tooltip zeigt Land bzw. Region, Jahr und Wert, und Jahre ohne Wert bleiben als Lücke sichtbar. | High | Offen |
| FR-005 | Vergleichstabelle anzeigen | Als Besucher/in möchte ich für die gewählte Metrik und ein wählbares Jahr (Standard: jüngstes Jahr mit Daten) eine Tabelle mit Rang, Land bzw. Region und Wert sehen, initial absteigend nach Wert sortiert (Rang 1 = größter Wert, bei Gleichstand entscheidet der Ländername alphabetisch aufsteigend) und benutzersortierbar, damit ich Länder punktgenau vergleichen kann. | High | Offen |
| FR-006 | Top-N-Länder anzeigen | Als Besucher/in möchte ich für die gewählte Metrik und Jahr die zehn größten Länder als Rangliste sehen, damit ich die wichtigsten Ölländer auf einen Blick erkenne; Regionen nehmen nicht teil. Die Rangfolge ist initial genauso sortiert wie die Vergleichstabelle (FR-005). | Medium | Offen |
| FR-007 | Öl-Außenhandel anzeigen | Als Besucher/in möchte ich Öl-Importe und Öl-Exporte je Land und Jahr sehen, damit ich Handelsströme vergleichen kann; die Importwerte stammen aus der EIA International Data API (`https://api.eia.gov/v2/international/data`, frequency=annual, activityId «3 – Imports» auf productId «5 – Petroleum and other liquids», TBPD, live verifiziert per ADR-006), die Exportwerte aus UN Comtrade (HS-Code 2709, gemeldet in Kilogramm [netweight], umgerechnet per Umrechnungsfaktor [1 Tonne = 1000 kg]). | High | Offen |
| FR-008 | Anzeigeeinheit umschalten | Als Besucher/in möchte ich die Anzeigeeinheit zwischen Tonnen pro Jahr und Barrel pro Jahr umschalten, damit ich in der mir geläufigen Einheit lese; umgerechnet wird aus den Quelleinheiten TWh (OWID) bzw. Tausend Barrel pro Tag (EIA) mit den im Glossar fixierten, auf der Seite ausgewiesenen Umrechnungsfaktoren (OQ-003). | Medium | Offen |
| FR-009 | Datensatz aufbereiten | Als Betreuer/in möchte ich mit einem Kommando (Build-Schritt) die OWID-CSV und die EIA-API bezieht und zu statischem JSON im veröffentlichten Verzeichnis aufbereiten, damit die Seite ohne Backend Daten zeigt; extrahiert werden `country`, `year`, `iso_code`, `oil_production_twh` und `oil_energy_twh` aus der OWID-CSV sowie die EIA-Importe (activityId 3) und die Comtrade-Exporte (HS-Code 2709); das Ergebnis ist deterministisch, und der Datenstand beider Quellen wird in einer Metadaten-Datei festgehalten. | High | Offen |
| FR-010 | Quellenangabe und Datenstand | Als Besucher/in möchte ich auf jeder Seite Datenquelle und Lizenz (Our World in Data, CC BY 4.0 bzw. EIA OpenData bzw. UN Comtrade, mit Unterquellen) sowie den Datenstand beider Quellen (je Abrufdatum, ISO-8601) sehe, damit ich die Zahlen einordnen und die Namensnennung erfüllt ist. | High | Offen |

## Nichtfunktionale Anforderungen

| ID | Titel | Requirement | Category | Priorität | Status |
|---|---|---|---|---|
| NFR-001 | Ladezeit | Die Startseite ist bei Standard-Breitband in unter 2 Sekunden interaktiv (Lighthouse, MobileProfil); das initial übertragene Volumen aus HTML, CSS und JSON der Erstanzeige beträgt höchstens 1,5 MB; JSON weiterer Ansichten wird erst auf Abruf geladen. | Performance | High | Offen |
| NFR-002 | Zugänglichkeit | Alle Bedienelemente (Country-Picker, Zeitraum, Einheiten-Umschaltung, Sortierung) sind vollständig per Tastatur bedienbar; der Textkontrast beträgt mindestens 4,5:1; ein axe-coreAudit der Stufen A und AA meldet auf jeder Ansicht 0 Verletzungen; Diagrammwerte sind zusätzlich als Tabelle (FR-005) zugänglich. | Usability | High | Offen |
| NFR-003 | Ohne Backend lauffähig | Die Seite funktioniert vollständig aus statischen Dateien: Nach dem initialen Laden gehen keine Anfragen an Drittsysteme, alle Daten stammen aus same-origin JSONDateien; nachgewiesen über das Netzwerkprotokoll einer geladenen Seite. | Portability | High | Offen |
| NFR-004 | Reaktionsfähigkeit | Die Seite ist zwischen320 px und1920 px Breite voll bedienbar; ab320 px entsteht kein horizontales Scrollen. | Usability | Medium | Offen |
| NFR-005 | Reproduzierbarer Build | Der Build-Schritt läuft mit einem dokumentierten Kommando, ist deterministisch (zwei Läufe erzeugen byte-identische Ausgaben) und bricht mit Fehlermeldung ab, wenn eine erwartete Spalte (`country`, `year`, `oil_production_twh`, `oil_energy_twh`) fehlt oder die EIAAbfrage leer oder fehlerhaft ist. | Maintainability | Medium | Offen |

## Constraints

| ID | Titel | Constraint | Category | Source | Priorität | Status |
|---|---|---|---|---|---|
| C-001 | Hosting ohne Backend | Ausgeliefert wird eine statische Seite über GitHub Pages des Repos bobcat7849/oil-stats (Veröfentlichung aus dem /docs-Verzeichnis auf main oder einem gh-pagesBranch, Festlegung bei Aktivierung); Servercode, Datenbanken und serverseitiges Rendering sind ausgeschlossen, und das veröfentlichte Verzeichnis inklusive aller JSON-Dateien bleibt unter 100 MB. | Operational | | High | Offen |
| C-002 | Namensnennung CC BY 4.0 | Alle Daten stammen aus dem unter CC BY 4.0 stehenden OWIDEnergyDatensatz bzw. den EIAOpenData-Daten; jede Seite nennt Quelle und Lizenz mit Verlinkung (FR-010). | Regulatory | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0) | High | Offen |
| C-003 | Fixierte Datenquellen | Datenbasis sind genau drei benannte Quellen: der OWIDEnergyDatensatz (Ölproduktion, Ölverbrauch) aus dem Nachfolge-Release, die EIA-API (Ölimport, TBPD) und UN Comtrade (Ölexport, HS-Code 2709); Nutzerentscheid OQ-002 vom 6-12-20. Eine vierte Datenquelle erfordert eine ausdrückliche Entscheidung des Produkteinhabers. | Business | | High | Offen |
| C-004 | UI-Sprache Deutsch | Die Benutzeroberfläche ist vollständig Deutsch (deDE): Beschriftungen, Achsenbeschriftung, Zahlenformat (z. B. 1.234,5) und `lang="de"`; die Sprache der Ländernamen klärt OQ-004. | Business | | High | Offen |
| C-005 | Browserunterstützung | Die Seite unterstützt Chrome, Firefox, Edge und Safari, jeweils die letzten zwei Hauptversionen. | Technical | | High | Offen |
| C-006 | EIA-API-Key nur im Build-Schritt | Der Build-Schritt benötigt einen EIA-APIKey (Umgebungsvariable `EIA_API_KEY`), der ausschließlich über ein RepoSecret bzw. die Umgebung bereitgestellt und niemals ins Repo committet wird; die veröfentlichte Seite selbst läuft ohne Key, da alle Daten statisch eingebacken sind. | Technical | | High | Offen |

## Nicht-Ziele

- Kein Backend und keine serverseitige Verarbeitung (C-001).
- Keine weiteren Energieträger, keine Pro-KopfWerte, Anteile am EnergieMix oder Veränderungsraten — der OWIDDatensatz enthält sie zwar, sie bleiben aber außerhalb des MVP.
- Keine Prognosen oder Hochrechnungen.
- Kein Login, keine Verwaltung von Besucherdaten, kein Tracking.
- Kein automatischer DatenRefresh per CI: der Build-Schritt wird von der Betreuer/in manuell ausgelöst (FR-009).
