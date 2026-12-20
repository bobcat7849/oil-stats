# Glossary

Begriffe des Projekts «oil-stats». Anforderungen, Anwendungsfälle und Code benutzen ausschlieslich diese Namen.

| Term | Definition | Avoid |
|---|---|---|
| Besucher/in | Rollenbegriff: Person, die die Öl-Statistiken liest; ohne Konto und ohne Anmeldung. | Nutzer, Benutzer |
| Betreuer/in | Rollenbegriff: Person, die das Repo pflegt, den Build-Schritt ausführt und die Seite veröfentlicht. | Admin, Maintainer |
| Metrik | Eine der ölbezogenen Grössen der Seite: Ölproduktion, Ölverbrauch, Ölimport und Öllexport; dargestellt je Land bzw. Region und Jahr. | Indikator, Kennzahl |
| Ölproduktion | Metrik: geförderte Ölmenge (einschlieslich Rohöl, Kondensate und NGLs) je Land bzw. Region und Jahr; Quellspalte `oil_production_twh` im OWIDEnergyDatensatz, Quelleinheit TWh. | Fördermenge |
| Ölverbrauch | Metrik: verbrauchte Ölmenge (Inlandsnachfrage plus Bunker sowie Raffinerie-Eigenverbrauch und -Verluste) je Land bzw. Region und Jahr; Quellspalte `oil_energy_twh` im OWIDEnergyDatensatz, Quelleinheit TWh. |  |
| Ölimport | Metrik: importierte Ölmenge(Summe aus Rohöl und Ölprodukten) je Land bzw. Region und Jahr; Quelle: EIA International Data API, activityId «3 – Imports» auf productId «5 – Petroleum and other liquids», TBPD, live verifiziert per ADR-006). | Rohölimport |
| Öllexport | Metrik: exportierte Ölmenge (Rohöl, HS-Code 2709) je Land bzw. Region und Jahr; Quelle: UN Comtrade (https://comtradeplus.un.org), gemeldet in Kilogramm (netweight), Anzeige umgerechnet per Umrechnungsfaktor(1 Tonne = 1000 kg). | Rohölexport |
| Land | Eintrag der Quellspalte `country`, der nicht als Region geführt ist (z. B. Deutschland, Saudi-Arabien, Kosovo); nur Länder erscheinen in der Top-N-Rangliste. Führende Länderliste ist der OWIDDatensatz; EIALänder werden im Build-Schritt über den `iso_code` zugeordnet, Kosovo manuell nachgetragen. | Staat, Nation |
| Region | Eintrag der Quellspalte `country` aus der im Build-Schritt gepflegten kanonischen RegionenListe in oilstats/config.py: Welt, die Kontinente Afrika, Asien, Europa,, Nordamerika, Südamerika und Ozeanien sowie die Europäische Union und die Aggregategruppen(EIA-Ember bzw. Weltbank-Einkommensgruppen). | Aggregat |
| Jahr | Beobachtungsjahr eines Datenpunkts (Quellspalte `year`). |  |
| Zeitraum | Der von der Besucher/in gewählte Ausschnitt von Startjahr bis Endjahr; Standard ist der vollständige verfügbare Zeitraum. |  |
| Datenpunkt | Wert einer Metrik für genau ein Land bzw. eine Region und ein Jahr, in der jeweiligen Quelleinheit (TWh bei OWID, TBPD bei EIA). | Messwert |
| Terawattstunde (TWh) | Quelleinheit von Ölproduktion und Ölverbrauch im OWIDEnergyDatensatz (1 TWh = 1 Millarde Kilowattstunden); Anzeige per Umrechnungsfaktor in Tonnen bzw. Barrel pro Jahr. |  |
| Tonne | Anzeigeeinheit «Tonnen pro Jahr» für alle Metriken; Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. |  |
| Barrel | Anzeigeeinheit «Barrel pro Jahr» für alle Metriken (1 Barrel = 159 Liter); Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. | Fass |
| Umrechnungsfaktor | Fest fixierter, auf der Seite ausgewiesener Faktor zur Anzeigeumrechnung: Ölmenge in Tonnen = TWhWert × 86.000 (entsprechend 1 Million Tonnen Öl ≈ 11,63 TWh); Barrel pro Jahr = Tonnen ÷ 7,33; Näherung, da der Heizwert von Rohöl schwankt. | Konvertierungsfaktor |
| Country-Picker | Bedienelement zum Suchen und Auswählen von 1 bis 10 Ländern und Regionen (FR-002). |  |
| Build-Schritt | Kommando im Repo, das die OWID-CSV und die EIA-API zu statischem JSON im veröfentlichten Verzeichnis aufbereitet (FR-009). |  |
| Datenstand | Stand der zuletzt verarbeiteten Daten beider Quellen (OWID: Release-URL des Datensatzes plus Abrufdatum, ISO-8601; EIA: Abrufdatum, ISO-8601; Comtrade: Abrufdatum, ISO-8601 und verwendete AbrufParameter), angezeigt auf jeder Seite (FR-010). |  |
