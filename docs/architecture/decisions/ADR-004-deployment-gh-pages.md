# ADR-004: Veröfentlichtung über den gh-pages-Zweig

**Status:** Akzeptiert, 2026-12-20
**Dient:** C-001, FR-009, FR-010, Nicht-Ziel „kein CI-Refresh"

## Kontext

C-001 lässt zwei Wege zur Wahl („Festlegung bei Aktivierung"): /docs-Ordner auf main oder gh-pages-Zweig. Ein Actions-Workflow wurde als dritte Option angefragt, steht aber nicht in C-001 zur Wahl und bedeutete CI-Maschinerie, die das Projekt ausdrücklich nicht haben will (Nicht-Ziel: kein automatischer Daten-Refresh; FR-009: manueller Build-Schritt). In diesem Repo ist `docs/` das Spezifikationsverzeichnis des AUP-Workflows (requirements, glossary, open questions, architecture) — Pages aus /docs würde die Spezifikationsdateien mit veröfentlichen und die Site-Dateien zwischen ihnen ablegen.

## Entscheidung

gh-pages-Zweig; Pages-Einstellung einmalig auf „Deploy from a branch: gh-pages / (root)". `python3 scripts/build_data.py --publish` baut `publish/`, synchronisiert es in ein gh-pages-Worktree, committet und pusht. `.nojekyll` in der Wurzel, damit Pages die Dateien unverändert ausliefert. `publish/` bleibt auf main ignoriert.

## Konsequenzen

- Main bleibt frei von generierten Daten; Spezifikation und Veröfentlichtes sind getrennt; kein CI im Spiel.
- Preis: ein zusätzlicher Zweig und ein Sync-Schritt im dokumentierten Kommando. Build-Artefakte liegen versioniert im gh-pages-Verlauf (~1 MB je Stand — unkritisch gegen C-001: 100 MB, und gegen das Pages-Limit von 1 GB).
- Rollback ist einfach: der vorherige Commit auf gh-pages ist die letzte funktionierende Seite.
