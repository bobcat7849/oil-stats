# ADR-002: Build-Schritt in Python mit Standardbibliothek

**Status:** Akzeptiert, 2026-12-20
**Date:** 2026-12-20
**Requirements:** FR-009, NFR-005, C-006

## Kontext

Der Build-Schritt lädt eine CSV (verifiziert: 19.494 Datenzeilen × 130 Spalten) und eine JSON-API mit Paging, prüft Pflichtspalten und Facet-Werte, rechnet nicht um (gespeichert wird die Quelleinheit) und schreibt deterministisches JSON (NFR-005). Er läuft lokal und manuell, ohne CI. Die Seite selbst ist ungebundeltes ES-Modul-JavaScript — es gibt keinen Node-Werkzeugkasten, den ein Node-Build wiederverwenden würde. Der Review-Gate der Fleet (ruff, pyright) deckt Python ab.

## Entscheidung

Python 3.11+, ausschließlich Standardbibliothek (`csv`, `json`, `urllib.request`, `pathlib`). Einstieg `scripts/build_data.py`, Logik im Paket `oilstats/` (Quellen: `sources/owid.py`, `sources/comtrade.py`; Ausgabe: `emit/slices.py`; Konstanten: `config.py`). Tests mit Fixture-CSV und konservierten Comtrade-Antworten, ohne Netz. Der Comtrade-Subscription-Key wird nur aus der Umgebungsvariable `COMTRADE_SUBSCRIPTION_KEY` gelesen, nie geschrieben oder committet (C-006-Modell).

Fixture-Einspeisung läuft über explizite Kommando-Flags, nicht über Umgebungsvariablen (explizit vor implizit): `--owid-csv <pfad>` ersetzt den OWID-Download durch eine lokale CSV, `--comtrade-fixture-dir <verzeichnis>` ersetzt die Comtrade-HTTP-Abrufe beider Flows (Import und Export) durch konservierte Antwortdateien (`data-import.json`, `data-export.json`; Folgeseiten als `data-{flow}-offset{n}.json`). Die Flags ersetzen nur die Quelle, nie das Verhalten: Ohne Flags läuft der Build-Schritt exakt nach FR-009 (Live-Quellen, `COMTRADE_SUBSCRIPTION_KEY` aus env); mit Flags durchlaufen Spaltenprüfung, Preflight-Verifikation, Abruf-Schleife, Abbrüche und Slicing dieselben Code-Pfade gegen die Fixtures. Mit `--comtrade-fixture-dir` stellt der Build-Schritt keine Comtrade-Netz-Anfragen und braucht keinen `COMTRADE_SUBSCRIPTION_KEY`.

## Konsequenzen

- Keine pip-Abhängigkeiten, kein Environment-Setup: ein Python-3-Interpreter genügt — maximale Reproduzierbarkeit des dokumentierten Kommandos (NFR-005, FR-009).
- Der Flag-Weg deckt inhaltsgetriebene Pfade (Preflight-Abgleich, leere Daten, Happy Path); Transportverhalten, das eine Antwortdatei nicht ausdrücken kann (429-Backoff, HTTP-Fehler), bleibt dem Einheitstest mit gepatchter HTTP-Schicht vorbehalten (T9-Verifikationszeile).
- Akzeptierter Trade-off: kein pandas-Komfort; bei 19,5k Zeilen ist das csv-Modul einfacher als ein Datenrahmen-Konzept. Alternativ Node (eine Sprache für Repo und Seite) — abgelehnt, weil CSV- und Zahlenbehandlung in der Python-Standardbibliothek weniger Eigencode braucht und die Review-Gates Python decken.
- Zwei Sprachen im Repo (Python für den Build-Schritt, JavaScript für die Seite) — bewusst: die Seite läuft ohne jeden Build im Browser, nur der Datenschritt ist Werkzeug.
