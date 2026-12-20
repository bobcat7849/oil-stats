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
**Blocking:** No  
**Status:** Resolved  

**Assumed:** Öl-Außenhandel komplett über die Zweitquelle EIA International Data API (activityId «Imports» bzw. «Exports», productId «Petroleum and other liquids»).  

**Answer:** Öl-Import und Öl-Export kommen aus UN Comtrade (HS-Code 2709, nur Rohöl, flowCode «M» bzw. «X», kg, im Build-Schritt zu Tonnen umgerechnet — ADR-006). Weg zur Entscheidung: zunächst Option (b) (Öl-Import EIA, Öl-Export Comtrade), korrigiert nach dem Live-Befund vom 2026-12-20 — die EIA-v2-Route liefert unter activityId «3 – Imports» keine Erdöl-Reihen (productId 5 und 53 × activityId 3 leer, Facetliste vollständig mit nur 1/2/3/5, Petroleum-Routen nur für die USA); Produkteinhaber-Entscheidung: beide Handelsflüsse aus UN Comtrade, EIA vollständig entfernt.  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-007, C-003, FR-009, FR-010, C-002, C-006, ADR-006, OQ-005  

Bisheriger Stand (Produkteinhaber-Entscheid vom 2026-12-20): Öl-Außenhandel komplett über die Zweitquelle EIA International Data API (`https://api.eia.gov/v2/international/data`, frequency=annual, activityId «Imports» bzw. «Exports», productId «Petroleum and other liquids»). Aktueller Stand (Engineer-Recherche, 2026-12-20): Für activityId sind nur die Werte `1 Production`, `2 Consumption`, `3 Imports` und `5 Stocks, OECD` verifiziert — ein Wert `Exports` fehlt in der Facetliste. Die APIv2-Doku belegt, dass ungültige Facet-Werte keine Fehlermeldung, sondern leere Ergebnismengen liefern und Facet-Abfragen auf ~5000 Zeilen begrenzt sind; die v1-Serienliste des EIA-Katalogs führt jedoch Export-Serien („Exports of Crude Oil and Petroleum Products by Destination"), d.h. Exports dürften unter bislang nicht verifizierten IDs/Produkten existieren. Optionen für den Produkteinhaber: (a) Exports über weitere Facet-Seiten bzw. andere productId-Varianten mit einem registrierten EIA-API-Key verifizieren, sobald das 429-Rate-Limit resettet ist; (b) Exports über eine dritte Quelle ergänzen (UN Comtrade, Warengruppe HS-Code 2709); (c) Export-Metrik MVP-seitig streichen und FR-007 auf nur Import einschränken. Empfehlung: erst (a) klären, sonst (b), sonst (c).

## OQ-003: Mit welchen festen Faktoren wird TWh in Tonnen und Barrel umgerechnet?

**Element:** Glossary: Umrechnungsfaktor  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** 1 Million Tonnen Öl ≈ 11,63 TWh (41,87 GJ/t) und 1 Tonne Öl ≈ 7,33 Barrel; Auswahl im Glossar fixiert, Anzeige auf der Seite ausgewiesen.  

**Answer:** Bestätigt: 1 Million Tonnen Öl ≈ 11,63 TWh (entsprechend 41,87 GJ/t) und 1 Tonne Öl ≈ 7,33 Barrel; fest im Glossar fixiert, Anzeige auf der Seite ausgewiesen.  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-008, Glossary: Umrechnungsfaktor (docs/glossary.md)  

Der OWID-Datensatz liefert alle Ölwerte in TWh; der Projektkurz verlangt die Anzeige in Tonnen bzw. Barrel. OWID dokumentiert keine öl-spezifische Rückrechnung (im Codebuch nur EJ → TWh mit 277,8), und der Heizwert von Rohöl schwankt je Sorte — jede Rückrechnung ist eine Näherung. Lesarten: (a) feste Durchschnittsfaktoren 11,63 TWh je Million Tonnen bzw. 7,33 Barrel je Tonne verwenden und auf der Seite ausweisen (empfohlen); (b) umgerechnete Werte nur im Tooltip zeigen; (c) sortenspezifische Dichtewerte je Land berücksichtigen — für das MVP überhöht. Empfehlung und Entscheidung: (a).

## OQ-004: Ländernamen auf Deutsch oder wie in der Quelle (Englisch)?

**Element:** FR-002  
**Raised by:** /requirements, 2026-12-20  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** Die Länder- und Regionsnamen erscheinen im MVP wie in der Quelle (Englisch, z. B. «Germany»).  

**Answer:** Länder- und Regionsnamen erscheinen wie in der Quelle in Englisch — bewusst ohne Zuordnungstabelle (der Katalog enthält keine deutschen Namen); UI-Texte und Beschriftungen bleiben Deutsch (C-004).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-002 (docs/requirements.md), C-004  

C-004 legt die UI-Sprache Deutsch fest; der OWID-Datensatz liefert Ländernamen nur auf Englisch. Lesarten: (a) Quellnamen unverändert zeigen — kein Zusatzaufwand, wirkt in einer deutschen UI unvollständig; (b) deutsche Namen per Zuordnungstabelle im Build-Schritt (~220 Einträge, z. B. «Germany» → «Deutschland») — Konsistenz mit der deutschen UI. Empfehlung war (b); der Produkteinhaber hat sich bewusst für (a) entschieden.

## OQ-005: Mit welchen HS-Codes wird der Öl-Außenhandel abgedeckt?

**Element:** FR-007  
**Raised by:** /requirements, 2026-12-20 (teilweise geklärt nach Implementierungs- und Verifikationsrunde)  
**Blocking:** No  
**Status:** Resolved  
**Assumed:** Export-Metrik umfasst nur Rohöl (HS-Code 2709); die ergänzende Abdeckung um HS-Code 2710 (raffinierte Produkte) wurde abgelehnt.  

**Answer:** Nur Rohöl (HS-Code 2709) als Handelsmetrik — Import und Export; alternative ergänzende HS-2710-Abdeckung abgelehnt. Der Umfangsunterschied zu den OWID-Metriken (Ölverbrauch und -produktion umfassen mehr als Rohöl) wird im Footer/Quellenbereich der Seite ausgewiesen (siehe FR-010).  
**Answered by:** Produkteinhaber, 2026-12-20  
**Resolved in:** FR-007, C-003, FR-009, FR-010, docs/glossary.md (Region)  

Offener Punkt (NICHT blockierend): die Subscription-Route ist seit dem 2026-12-20 live verifiziert (Orchestrator-Lauf mit Produktions-Key, ADR-006); der verbleibende Beobachtungspunkt (vollständiger Free-Tier-Quoten-Lauf) trägt OQ-006 — die Subscription-Zeilenstruktur ist durch den dritten und vierten Live-Build geklärt (OQ-006, Resolved); der Build bricht bei Abweichung kontrolliert ab (nach dem ADR-006-Muster).

## OQ-006: Welche Comtrade-Annahmen prüft der erste Live-Build?

**Element:** FR-009  
**Raised by:** /requirements, 2026-12-20 (nach ADR-006 und Spec-Review Runde 2)  
**Blocking:** No  
**Status:** Open  

Live verifiziert am 2026-12-20 (Orchestrator-Lauf mit Produktions-Key, dokumentiert in ADR-006): Subscription-Route GET `https://comtradeapi.un.org/data/v1/get/C/A/HS` mit `Ocp-Apim-Subscription-Key`-Header (`COMTRADE_SUBSCRIPTION_KEY`); Query `cmdCode=2709&flowCode=M` bzw. `X&period={jahr}&partnerCode=0` ohne `reporterCode`-Parameter — dessen Weglassen liefert alle Reporter (Import 2025: count 1296; `reporterCode=all` ist ungültig); ISO-Zuordnung über die keylose Referenzdatei `Reporters.json` (256 Einträge, reporterCode → ISO-3, gegen den OWID-`iso_code`); je Reporter-Jahr gewinnt die neueste vorhandene Revision (H6 dominant; historische Jahre können legitim ältere Revisionen führen — Live-Belege 2026-12-20: H1 Äthiopien-2000, H0 Lesotho-2000, H5 Südafrika-1988); die C00-Welt-Aggregatzeile führt `netWgt` in Kilogramm und rechnet zu Tonnen um (1 Tonne = 1000 kg); Kosovo hat keine Comtrade-Ölhandelsserie (bleibt nur in den OWID-Metriken sichtbar). Die drei früheren Annahmen sind damit falsifiziert und ersetzt: «all-Chunk ≤ 500» (`reporterCode=all` ungültig — Weglassen liefert alle Reporter), reporterISO-Belegung (Feld null — Zuordnung via Reporters.json), Kosovo «383/XKX» (kein Kosovo-Eintrag in der Reporter-Referenz).

**Answer (Punkt 1 — Zeilenstruktur des Subscription-Payloads):** Der dritte Live-Build vom 2026-12-20 (Äthiopien 2000: mehrere C00-Zeilen je Transportregime, zusätzlich Spiegel-Schätz-Zeilen ohne `netWgt`) beantwortet die Zeilenstruktur-Frage (ADR-006): Je Reporter-Jahr gewinnt die neueste vorhandene Revision; bei mehreren C00-Zeilen wählt der Build die C00-Gesamtzeile und verwirft die übrigen Transportregime mit Zähler im Build-Protokoll; Schätz-Zeilen ohne `netWgt` entfallen mit Zähler, fehlende Reporter-Jahre bleiben als Lücke sichtbar (FR-004).  
**Answered by:** Produkteinhaber, 2026-12-20 (Lückenregelung)  
**Resolved in:** ADR-006, Datenquellen-Abschnitt und FR-009 (docs/requirements.md)  

Verbleibender offener Punkt (NICHT blockierend): der vollständige Free-Tier-Quoten-Lauf (rund 80 Abrufe, 40 Jahre × 2 Flows bei 1 Abruf/s) — der erste vollständige Live-Build beobachtet die Quote, mit kontrolliertem Abbruch bei 429 (NFR-005, ADR-006); die Korrektur ist im Abbruchsfall je ein Konstanten-Eintrag plus erneuter Build (ADR-006).
