#!/usr/bin/env python3
"""Build-Schritt (CLI): OWID-CSV + EIA-API + UN Comtrade -> statisches JSON + Seite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from oilstats.build import build_project
from oilstats.config import PUBLISH_DIR
from oilstats.errors import BuildError
from oilstats.publish import publish_to_gh_pages


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="oil-stats Build-Schritt: Quellen aufbereiten und Seite bauen."
    )
    parser.add_argument(
        "--owid-csv",
        help="Lokale OWID-CSV statt Live-Download (ersetzt nur die Quelle).",
    )
    parser.add_argument(
        "--eia-fixture-dir",
        help="Verzeichnis mit konservierten EIA-Antworten (ersetzt nur die Quelle).",
    )
    parser.add_argument(
        "--comtrade-fixture-dir",
        help="Verzeichnis mit konservierten Comtrade-Antworten (ersetzt nur die Quelle).",
    )
    parser.add_argument(
        "--out-dir",
        default=str(PUBLISH_DIR),
        help="Ausgabeverzeichnis (Standard: publish/ im Repo).",
    )
    parser.add_argument(
        "--dotenv-path",
        help="Pfad zur .env-Datei (Standard: .env im Repo-Wurzelverzeichnis).",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="publish/ nach gh-pages synchronisieren, committen und pushen.",
    )
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    try:
        build_project(
            owid_csv=args.owid_csv,
            eia_fixture_dir=args.eia_fixture_dir,
            comtrade_fixture_dir=args.comtrade_fixture_dir,
            out_dir=out_dir,
            dotenv_path=args.dotenv_path,
        )
        if args.publish:
            publish_to_gh_pages(REPO_ROOT, out_dir)
            print("Veröffentlicht: gh-pages synchronisiert und gepusht.")
    except BuildError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    return run(argv)


if __name__ == "__main__":
    raise SystemExit(main())
