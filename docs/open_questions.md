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

## OQ-002: Wie ist der Öl-Außenhandel umzusetzen, da die EIA-API keine Exports liefert?

**Element:** FR-007  
**Raised by:** /requirements, 2026-12-20 (erneut geöffnet nach Engineer-Umsetzung T1–T8)  
**Blocking:** Yes  
**Status:** Open  

Bisheriger Stand (Produkteinhaber-Entscheid vom 2026-12-20): Öl-Außenhandel komplett über die Zweitquelle EIA International Data API (`https://api.eia.gov/v2/international/data`, frequency=annual, activityId «Imports» bzw. «Exports», productId «Petroleum and other liquids»). Aktueller Stand (Engineer-Recherche, 2026-12-20): Für activityId sind nur die Werte `1 Production`, `2 Consumption`, `3 Imports` und `5 Stocks, OECD` verifiziert — ein Wert `Exports` fehlt in der Facetliste. Die APIv2-Doku belegt, dass ungültige Facet-Werte keine Fehlermeldung, sondern leere Ergebnismengen liefern und FacetAbfragen auf ~5000 Zeilen begrenzt sind; die v1-Serienliste des EIA-Katalogs führt jedoch ExportSerien („Exports of Crude Oil and Petroleum Products by Destination"), d.h. Exports dürften unter bislang nicht verifizierten IDs/Produkten existieren. Optionen für den Produkteinhaber: (a) Exports über weitere Facetseiten bzw. andere productIdVarianten mit einem registrierten EIA-APIKey verifizieren, sobald das 429-RateLimit resettet ist; (b) Exports über eine dritte Quelle ergänzen (UN Comtrade, Warengruppe HS-Code 2709); (c) ExportMetrik MVP-seitig streichen und FR-007 auf nur Import einschränken. Empfehlung: erst (a) klären, sonst (b), sonst (c).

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

**Answer:** Länder- und Regionsnamen erscheinen wie in der Quelle in Englsich — bewusst ohne Zuordnungstabelle (der Katalog enthält keine deutschen Namen); UI-Texte und Beschriftungen bleiben Deutsch (C-004).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-002 (docs/requirements.md), C-004  

C-004 legt die UI-Sprache Deutsch fest; der OWIDDatensatz liefert Ländernamen nur auf Englisch. Lesarten: (a) Quellnamen unverändert zeigen — kein Zusatzaufwand, wirkt in einer deutschen UI unvollständig; (b) deutsche Namen per Zuordnungstabelle im BuildSchritt (~220 Einträge, z. B. «Germany» → «Deutschland») — Konsistenz mit der deutschen UI. Empfehlung war (b); der Produkteinhaber hat sich bewusst für (a) entschieden.

## OQ-005: Mit welchen HS-Codes wird der Öl-Außenhandel abgedeckt?

**Element:** FR-007  
**Raised by:** /requirements, 2026-12-20(teilweise geklärt nach Implementierungs- und Verifikationsrunde)  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** Export-Metrik umfasst nur Rohöl (HS-Code 2709); die ergänzende Abdeckung um HS-Code 2710(raffinierte Produkte) wurde abgelehnt.  

**Answer:** Nur Rohöl (HS-Code 2709) als Export-Metrik; alternative ergänzende HS-2710-Abdeckung abgelehnt. Der Umfangsunterschied zur ImportMetrik (EIA «Petroleum and other liquids» = Rohöl + Produkte) wird im Footer/Quellenbereich der Seite ausgewiesen(siehe FR-010).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-007, C-003, FR-009, FR-010, docs/glossary.md(Region)  

Offener Punkt(NICHT blockierend): die exakte ComtradeEndpunktSyntax(ExportSerienAbruf, Reporting via) ist noch nicht verifiziert — die offiziellen DokuSeiten antworteten mit 404 bzw. leerem Inhalt; der Build wird sie beim ersten Ausführen automatisch prüfen und bei falscher Route abbrechen(analog ADR-005). Falls eine eigene OQNummer dafür nötig ist, wird OQ-006 eingerichtet.
