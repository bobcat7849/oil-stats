# Open Questions

Questions about the specification that the specification does not answer yet. A question is `Resolved` only when the answer is in the specification itself; **Resolved in** names where. Resolved and withdrawn questions stay as history.

## OQ-001: Eingefrorenes Legacy-Release oder gepflegtes Nachfolge-Release als Pipeline-Eingabe?

**Element:** C-003  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** Das bestätigte Legacy-Release (CSV unter https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv) bleibt Pipeline-Eingabe.  

**Answer:** Wechsel auf das gepflegte Nachfolge-Release `https://catalog.ourworldindata.org/energy/owid_energy/owid_energy.csv` (Spalten `oil_production_twh`, `oil_energy_twh`; Daten bis 2025).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** C-003, FR-009, Datenquellen (docs/requirements.md)  

Das bestätigte Repo github.com/owid/energy-data ist seit dem 2026-12-15 archiviert. Die CSV bleibt unter der bestätigten URL abrufbar (verifiziert am 2026-12-20: 130 Spalten, 23.377 Datenzeilen, Ölwerte bis 2024), wird aber nie wieder aktualisiert (letzter Datenstand 2026-04-27). OWID selbst verweist auf das gepflegte Nachfolge-Release (CSV owid_energy.csv, Ölwerte bis 2025, laufende Updates; Methodenwechsel auf Totalenergieangebot statt Substitutionsmethode, Werte beider Releases sind nicht direkt vergleichbar). Lesarten: (a) beim bestätigten Legacy-Release bleiben — stabil, aber Datenstand dauerhaft auf 2024 eingefroren; (b) Wechsel auf das Nachfolge-Release — aktuell und künftig aktualisierbar, Build berücksichtigt umbenannte Spalten und Methodikwechsel. Empfehlung war (b); der Produkteinhaber hat (b) bestätigt.

## OQ-002: Wie wird Öl-Außenhandel (Import/Export) bereitgestellt, den die fixierte Quelle nicht enthält?

**Element:** FR-007  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** Yes  
**Status:** Resolved  
**Assumed:** Import/Export aus der Zweitquelle EIA International Data API aufbereiten und per Umrechnungsfaktor in Tonnen bzw. Barrel umrechnen.  

**Answer:** Zweitquelle EIA International Data API (`https://api.eia.gov/v2/international/data`, activityId «Imports» bzw. «Exports», productId «Petroleum and other liquids», annual) für Öl-Import/-Export; Produktion/Verbrauch bleiben bei OWID. Verifikation am 2026-12-20 (per DEMO_KEY): Route aktiv, activityId «3 – Imports» in TBPD vorhanden für productId «78 – OECD imports» und «781–787 – … imports, by source»; activityId «Exports» und productId «5 – Petroleum and other liquids» (Gesamt-Import/-Export je Land) konnten wegen erschöpften API-Rate-Limits noch nicht abschliesend geprüft werden und sind beim Build-Schritt (FR-009) live nachzuverifizieren.  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-007, C-003, FR-009, Datenquellen (docs/requirements.md)  

Der Projektkurz legte fest, die Quelle enthalte pro Land und Jahr Öl-Produktion, -Verbrauch, -Import und -Export. Die Verifikation vom 2026-12-20 (CSV-Header des Legacy-Releases, dessen Codebuch sowie die Dokumentation des Nachfolge-Release und das SpaltenMapping) ergab: In keinem Release existieren Öl-Import/-ExportSpalten für einzelne Länder; sichtbar waren nur OECD bezogene «by source»-Importserien (productId 78, 781–787, TBPD). Lesarten: (a) Außnhandel aus MVP streichen; (b) NettoAussenhandel als Differenz Produktion − Verbrauch näherungsweise ableiten (verzerrt durch Lagerbestände und Raffineriegewinne); (c) Zweitquelle ergänzen — verstösst gegen die bestätigte Datenquellen-Entscheidung und erfordert eine ausdrückliche Freigabe. Empfehlung war (a); der Produkteinhaber hat sich für (c) mit der EIA International Data API entschieden und die Facet-Klärung beim Build eingeplant.

## OQ-003: Mit welchen festen Faktoren wird TWh in Tonnen und Barrel umgerechnet?

**Element:** Glossary: Umrechnungsfaktor  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** 1 Million Tonnen Öl ≈ 11,63 TWh (41,87 GJ/t) und 1 Tonne Öl ≈ 7,33 Barrel; Auswahl im Glossar fixiert, Anzeige auf der Seite ausgewisen.  

**Answer:** Bestätigt: 1 Million Tonnen Öl ≈ 11,63 TWh (entsprechend 41,87 GJ/t) und 1 Tonne Öl ≈ 7,33 Barrel; fest im Glossar fixiert, Anzeige auf der Seite ausgewisen.  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-008, Glossary: Umrechnungsfaktor (docs/glossary.md)  

Der OWIDDatensatz liefert alle Ölwerte in TWh; der Projektkurz verlangt die Anzeige in Tonnen bzw. Barrel. OWID dokummentiert keine öl-spezifische Rückrechnung (im Codebuch nur EJ → TWh mit 277,8), und der Heizwert von Rohöl schwankt je Sorte — jede Rückrechnung ist eine Näherung. Lesarten: (a) feste Durchschnittsfaktoren 11,63 TWh je Million Tonnen bzw. 7,33 Barrel je Tonne verwenden und auf der Seite ausweisen (empfohlen); (b) umgerechnete Werte nur im Tooltip zeigen; (c) sortenspezifische Dichtewerte je Land berücksichtigen — für das MVP überhöht. Empfehlung und Entscheidung: (a).

## OQ-004: Ländernamen auf Deutsch oder wie in der Quelle (Englisch)?

**Element:** FR-002  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** Die Länder- und Regionsnamen erscheinen im MVP wie in der Quelle (Englisch, z. B. «Germany»).  

**Answer:** Länder- und Regionsnamen erscheinen wie in der Quelle in Englsisch — bewusst ohne Zuordnungstabelle (der Katalog enthält keine deutschen Namen); UI-Texte und Beschriftungen bleiben Deutsch (C-004).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-002 (docs/requirements.md), C-004  

C-004 legt die UI-Sprache Deutsch fest; der OWIDDatensatz liefert Ländernamen nur auf Englisch. Lesarten: (a) Quellnamen unverändert zeigen — kein Zusatzaufwand, wirkt in einer deutschen UI unvollständig; (b) deutsche Namen per Zuordnungstabelle im BuildSchritt (~220 Einträge, z. B. «Germany» → «Deutschland») — Konsistenz mit der deutschen UI. Empfehlung war (b); der Produkteinhaber hat sich bewusst für (a) entschieden.
