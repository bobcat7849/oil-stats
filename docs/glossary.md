# Glossary

Begriffe des Projekts «oil-stats». Anforderungen, Anwendungsfälle und Code benutzen ausschliesslich diese Namen.

| Term | Definition | Avoid |
|---|---|---|
| Besucher/in | Rollenbegriff: Person, die die Öl-Statistiken liest; ohne Konto und ohne Anmeldung. | Nutzer, Benutzer |
| Betreuer/in | Rollenbegriff: Person, die das Repo pflegt, den Build-Schritt ausführt und die Seite veröffentlicht. | Admin, Maintainer |
| Metrik | Eine der ölbezogenen Grössen der Seite: Ölproduktion, Ölverbrauch, Ölimport und Öllexport; dargestellt je Land bzw. Region und Jahr. | Indikator, Kennzahl |
| Ölproduktion | Metrik: geförderte Ölmenge (einschliesslich Rohöl, Kondensate und NGLs) je Land bzw. Region und Jahr; Quellspalte `oil_production_twh` im OWID-Energy-Datensatz, Quelleinheit TWh. | Fördermenge |
| Ölverbrauch | Metrik: verbrauchte Ölmenge (Inlandsnachfrage plus Bunker sowie Raffinerie-Eigenverbrauch und -Verluste) je Land bzw. Region und Jahr; Quellspalte `oil_energy_twh` im OWID-Energy-Datensatz, Quelleinheit TWh. |  |
| Ölimport | Metrik: importierte Ölmenge (Rohöl, HS-Code 2709) je Land bzw. Region und Jahr; Quelle: UN Comtrade (https://comtradeplus.un.org), flowCode «M», gemeldet in Kilogramm (netweight), Anzeige umgerechnet per Umrechnungsfaktor (1 Tonne = 1000 kg). | Rohölimport |
| Öllexport | Metrik: exportierte Ölmenge (Rohöl, HS-Code 2709) je Land bzw. Region und Jahr; Quelle: UN Comtrade (https://comtradeplus.un.org), flowCode «X», gemeldet in Kilogramm (netweight), Anzeige umgerechnet per Umrechnungsfaktor (1 Tonne = 1000 kg). | Rohölexport |
| Land | Eintrag der Quellspalte `country`, der nicht als Region geführt ist (z. B. Deutschland, Saudi-Arabien, Kosovo). Führende Länderliste ist der OWID-Datensatz; Comtrade-Reporter werden im Build-Schritt über die keylose ISO-Referenzdatei `Reporters.json` (reporterCode → ISO-3) dem OWID-`iso_code` zugeordnet; Kosovo hat keine Comtrade-Ölhandelsserie und bleibt nur in den OWID-Metriken sichtbar. | Staat, Nation |
| Region | Eintrag der Quellspalte `country` aus der im Build-Schritt gepflegten kanonischen Regionen-Liste in oilstats/config.py: Welt, die Kontinente Afrika, Asien, Europa, Nordamerika, Südamerika und Ozeanien sowie die Europäische Union und die Aggregategruppen (EI/Ember bzw. Weltbank-Einkommensgruppen). | Aggregat |
| Jahr | Beobachtungsjahr eines Datenpunkts (Quellspalte `year`). |  |
| Zeitraum | Das über das Dropdown gewählte Fenster von 100, 50 oder 25 Jahren; Ende ist das neueste Jahr mit Daten im Datensatz, das Fenster läuft von Ende − N + 1 bis Ende; Standard beim Laden: 100 Jahre (FR-003). |  |
| Referenzjahr | Das über das Jahr-Feld wählbare Jahr der Vergleichstabelle, für das sie die vier Metrikwerte je gewähltem Land bzw. Region zeigt; Standard: das neueste Jahr mit Daten im Datensatz (FR-005). |  |
| Datenpunkt | Wert einer Metrik für genau ein Land bzw. eine Region und ein Jahr, in der jeweiligen Quelleinheit (TWh bei OWID, t bei UN Comtrade, kg→t im Build-Schritt). | Messwert |
| Terawattstunde (TWh) | Quelleinheit von Ölproduktion und Ölverbrauch im OWID-Energy-Datensatz (1 TWh = 1 Milliarde Kilowattstunden); Anzeige per Umrechnungsfaktor in Tonnen bzw. Barrel pro Jahr. |  |
| Tonne | Anzeigeeinheit «Tonnen pro Jahr» für alle Metriken; Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. |  |
| Barrel | Anzeigeeinheit «Barrel pro Jahr» für alle Metriken (1 Barrel = 159 Liter); Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. | Fass |
| Umrechnungsfaktor | Fest fixierter, auf der Seite ausgewiesener Faktor zur Anzeigeumrechnung: Ölmenge in Tonnen = TWh-Wert × 86.000 (entsprechend 1 Million Tonnen Öl ≈ 11,63 TWh); Barrel pro Jahr = Tonnen ÷ 7,33; Näherung, da der Heizwert von Rohöl schwankt. | Konvertierungsfaktor |
| Country-Picker | Bedienelement zum Suchen und Auswählen von 1 bis 10 Ländern und Regionen (FR-002). |  |
| Build-Schritt | Kommando im Repo, das die OWID-CSV und die Comtrade-API (Import- und Export-Flow) zu statischem JSON im veröffentlichten Verzeichnis aufbereitet (FR-009). |  |
| Datenstand | Stand der zuletzt verarbeiteten Daten der beiden Quellen (OWID: Release-URL des Datensatzes plus Abrufdatum, ISO-8601; UN Comtrade: Abrufdatum, ISO-8601 und verwendete Abruf-Parameter), angezeigt auf jeder Seite (FR-010). |  |
