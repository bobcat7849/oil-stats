# ADR-002: Build-Schritt in Python mit Standardbibliothek

**Status:** Akzeptiert, 2026-12-20
**Dient:** FR-009, NFR-005, C-006

## Kontext

Der Build-Schritt lädt eine CSV (verifiziert: 19.494 Datenzeilen × 130 Spalten) und eine JSON-API mit Paging, prüft Pflichtspalten und Facet-Werte, rechnet nicht um (gespeichert wird die Quelleinheit) und schreibt deterministisches JSON (NFR-005). Er läuft lokal und manuell, ohne CI. Die Seite selbst ist ungebundeltes ES-Modul-JavaScript — es gibt keinen Node-Werkzeugkasten, den ein Node-Build wiederverwenden würde. Der Review-Gate der Fleet (ruff, pyright) deckt Python ab.

## Entscheidung

Python 3.11+, ausschließlich Standardbibliothek (`csv`, `json`, `urllib.request`, `hashlib`, `pathlib`). Einstieg `scripts/build_data.py`, Logik im Paket `oilstats/` (Quellen: `sources/owid.py`, `sources/eia.py`; Ausgabe: `emit/slices.py`; Konstanten: `config.py`). Tests mit Fixture-CSV und konservierten EIA-Antworten, ohne Netz. Der EIA-API-Key wird nur aus der Umgebungsvariable `EIA_API_KEY` gelesen, nie geschrieben oder committet (C-006).

## Konsequenzen

- Keine pip-Abhängigkeiten, kein Environment-Setup: ein Python-3-Interpreter genügt — maximale Reproduzierbarkeit des dokumentierten Kommandos (NFR-005, FR-009).
- Akzeptierter Trade-off: kein pandas-Komfort; bei 19,5k Zeilen ist das csv-Modul einfacher als ein Datenrahmen-Konzept. Alternativ Node (eine Sprache für Repo und Seite) — abgelehnt, weil CSV- und Zahlenbehandlung in der Python-Standardbibliothek weniger Eigencode braucht und die Review-Gates Python decken.
- Zwei Sprachen im Repo (Python für den Build-Schritt, JavaScript für die Seite) — bewusst: die Seite läuft ohne jeden Build im Browser, nur der Datenschritt ist Werkzeug.
