# Glossary

Begriffe des Projekts «oil-stats». Anforderungen, Anwendungsfälle und Code benutzen ausschlieslich diese Namen.

| Term | Definition | Avoid |
|---|---|---|
| Besucher/in | Rollenbegriff: Person, die die Öl-Statistiken liest; ohne Konto und ohne Anmeldung. | Nutzer, Benutzer |
| Betreuer/in | Rollenbegriff: Person, die das Repo pflegt, den Build-Schritt ausführt und die Seite veröfentlicht. | Admin, Maintainer |
| Metrik | Eine der ölbezogenen Grössen der Seite: Ölproduktion, Ölverbrauch, Ölimport und Öllexport (Nutzerentscheid OQ-002); dargestellt je Land bzw. Region und Jahr. | Indikator, Kennzahl |
| Ölproduktion | Metrik: geförderte Ölmenge (einschlieslich Rohöl, Kondensate und NGLs) je Land bzw. Region und Jahr; Quellspalte `oil_production_twh` im OWIDEnergyDatensatz, Quelleinheit TWh (Umrechnung in Tonnen bzw. Barrel pro Jahr siehe Umrechnungsfaktor). | Fördermenge |
| Ölverbrauch | Metrik: verbrauchte Ölmenge (Inlandsnachfrage plus Bunker sowie Raffinerie-Eigenverbrauch und -Verluste) je Land bzw. Region und Jahr; Quellspalte `oil_energy_twh` im OWIDEnergyDatensatz, Quelleinheit TWh. |  |
| Ölimport | Metrik: importierte Ölmenge je Land bzw. Region und Jahr — Summe aus Rohöl und Ölprodukten; EIASerie activityId «Imports» auf productId «Petroleum and other liquids» (nähere Facet-Prüfung beim Build-Schritt ausstehend), Quelleinheit Tausend Barrel pro Tag (TBPD). | Rohölimport |
| Öllexport | Metrik: exportierte Ölmenge je Land bzw. Region und Jahr — Summe aus Rohöl und Ölprodukten; EIASerie activityId «Exports» auf productId «Petroleum and other liquids» (nähere Facet-Prüfung beim Build-Schritt ausstehend), Quelleinheit Tausend Barrel pro Tag (TBPD). | Rohölexport |
| Land | Eintrag der Quellspalte `country`, der nicht als Region geführt ist (z. B. Deutschland, Saudi-Arabien, Kosovo); nur Länder erscheinen in der Top-N-Rangliste. Führende Länderliste ist der OWIDDatensatz; EIALänder werden im Build-Schritt über den `iso_code` zugeordnet, Kosovo manuell nachgetragen. | Staat, Nation |
| Region | Eintrag der Quellspalte `country` aus der im Build-Schritt gepflegten RegionenListe: Welt, die Kontinente Afrika, Asien, Europa, Nordamerika, Südamerika und Ozeanien sowie die Europäische Union; Regionen sind gekennzeichnet und nehmen nicht an der Top-N-Rangliste teil. | Aggregat |
| Jahr | Beobachtungsjahr eines Datenpunkts (Quellspalte `year`). |  |
| Zeitraum | Der von der Besucher/in gewählte Ausschnitt von Startjahr bis Endjahr; Standard ist der vollständige verfügbare Zeitraum. |  |
| Datenpunkt | Wert einer Metrik für genau ein Land bzw. eine Region und ein Jahr, in der jeweiligen Quelleinheit (TWh bei OWID, TBPD bei EIA). | Messwert |
| Terawattstunde (TWh) | Quelleinheit von Ölproduktion und Ölverbrauch im OWIDDatensatz (1 TWh = 1 Millarde Kilowattstunden); Anzeige per Umrechnungsfaktor in Tonnen bzw. Barrel pro Jahr. |  |
| Tonne | Anzeigeeinheit «Tonnen pro Jahr» für alle Metriken; Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. |  |
| Barrel | Anzeigeeinheit «Barrel pro Jahr» für alle Metriken (1 Barrel = 159 Liter); Umrechnung aus der jeweiligen Quelleinheit über den Umrechnungsfaktor. | Fass |
| Umrechnungsfaktor | Fest fixierter, auf der Seite ausgewiesener Faktor zur Anzeigeumrechnung: Ölmenge in Tonnen = TWh-Wert × 86.000 (entsprechend 1 Million Tonnen Öl ≈ 11,63 TWh); Barrel pro Jahr = Tonnen ÷ 7,33; Näherung, da der Heizwert von Rohöl schwankt (Nutzerentscheid OQ-003). | Konvertierungsfaktor |
| Country-Picker | Bedienelement zum Suchen und Auswählen von 1 bis 10 Ländern und Regionen (FR-002). |  |
| Build-Schritt | Kommando im Repo, das die OWIDCSV und die EIAAPI zu statischem JSON im veröfentlichten Verzeichnis aufbereitet (FR-009). |  |
| Datenstand | Stand der zuletzt verarbeiteten Daten beider Quellen (OWID: Release-URL des Datensatzes plus Abrufdatum, ISO-8601; EIA: Abrufdatum, ISO-8601), angezeigt auf jeder Seite (FR-010). |  |
