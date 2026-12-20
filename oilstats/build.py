"""Build-Schritt: OWID-CSV + UN Comtrade -> JSON + Seite nach publish/."""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .config import PUBLISH_DIR, SITE_DIR, load_dotenv
from .emit.slices import (
    build_countries,
    build_metadata,
    build_metric_slice,
    write_json,
)
from .errors import BuildError
from .sources.comtrade import (
    COMTRADE_FLOWS,
    COMTRADE_MIN_YEAR,
    ComtradeData,
    fetch_comtrade,
)
from .sources.owid import (
    OwidData,
    load_owid_from_path,
    load_owid_live,
)


def _utc_today() -> str:
    return datetime.now(UTC).date().isoformat()


def _copy_site_to_staging(staging: Path, *, include_data: bool = True) -> None:
    if not SITE_DIR.is_dir():
        raise BuildError(f"Seitenverzeichnis fehlt: {SITE_DIR}")
    ignore = None if include_data else shutil.ignore_patterns("data")
    shutil.copytree(SITE_DIR, staging, dirs_exist_ok=True, ignore=ignore)
    (staging / ".nojekyll").write_text("", encoding="utf-8")


def assemble_site(out_dir: Path | None = None) -> None:
    """Assembliert nur die Seite nach out_dir; vorhandene Daten bleiben unangetastet."""
    out = Path(out_dir) if out_dir is not None else PUBLISH_DIR
    _copy_site_to_staging(out, include_data=False)


def _owid_years(owid: OwidData) -> list[int]:
    years: set[int] = set()
    for metric in ("production", "consumption"):
        for values in owid.series.get(metric, {}).values():
            years.update(values)
    if not years:
        return []
    start = max(COMTRADE_MIN_YEAR, min(years))
    end = max(years)
    return list(range(start, end + 1))


def build_project(
    *,
    owid_csv: str | None = None,
    comtrade_fixture_dir: str | None = None,
    out_dir: Path | None = None,
    comtrade_opener: Callable[[str], bytes] | None = None,
    comtrade_api_key: str | None = None,
    dotenv_path: Path | str | None = None,
) -> ComtradeData:
    load_dotenv(Path(dotenv_path) if dotenv_path is not None else None)
    out = Path(out_dir) if out_dir is not None else PUBLISH_DIR
    comtrade_api_key_resolved = comtrade_api_key
    if comtrade_fixture_dir is None and comtrade_api_key_resolved is None:
        comtrade_api_key_resolved = os.environ.get("COMTRADE_SUBSCRIPTION_KEY")

    # Alles einlesen und validieren, bevor ein Ausgabeverzeichnis angelegt wird.
    owid: OwidData
    if owid_csv is not None:
        csv_path = Path(owid_csv)
        try:
            owid = load_owid_from_path(csv_path)
        except FileNotFoundError as exc:
            raise BuildError(f"OWID-CSV nicht gefunden: {csv_path}") from exc
    else:
        owid = load_owid_live()

    comtrade: ComtradeData = fetch_comtrade(
        owid.countries,
        years=_owid_years(owid),
        api_key=comtrade_api_key_resolved,
        fixture_dir=comtrade_fixture_dir,
        opener=comtrade_opener,
    )

    retrieved = _utc_today()
    countries_payload = build_countries(owid.countries)
    slices = {
        "production": build_metric_slice(owid.series["production"]),
        "consumption": build_metric_slice(owid.series["consumption"]),
        "import": build_metric_slice(comtrade.series["import"]),
        "export": build_metric_slice(comtrade.series["export"]),
    }
    metadata_payload = build_metadata(
        owid_retrieved=retrieved,
        comtrade_retrieved=retrieved,
        comtrade_reference_retrieved=retrieved,
        comtrade=comtrade,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = Path(
        tempfile.mkdtemp(prefix=f".{out.name}.tmp-", dir=str(out.parent))
    )
    try:
        _copy_site_to_staging(staging_dir)
        data_dir = staging_dir / "data"
        write_json(data_dir / "countries.json", countries_payload)
        for metric, payload in slices.items():
            write_json(data_dir / f"{metric}.json", payload)
        write_json(data_dir / "metadata.json", metadata_payload)

        if out.exists():
            if out.is_dir():
                shutil.rmtree(out)
            else:
                out.unlink()
        staging_dir.rename(out)
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    print(
        f"Build abgeschlossen: {out} "
        f"(OWID: {len(countries_payload)} Einträge, "
        f"Produktion: {len(slices['production'])}, "
        f"Verbrauch: {len(slices['consumption'])}, "
        f"Import: {len(slices['import'])}, Export: {len(slices['export'])})"
    )
    for metric in COMTRADE_FLOWS:
        skipped_codes = comtrade.skipped_reporter_codes.get(metric, [])
        if skipped_codes:
            print(
                f"Comtrade ({metric}): {len(skipped_codes)} Reporter-Code(s) ohne "
                f"ISO-/OWID-Zuordnung übersprungen: {', '.join(skipped_codes)}"
            )
        else:
            print(
                f"Comtrade ({metric}): 0 Reporter-Codes ohne ISO-/OWID-Zuordnung "
                "übersprungen"
            )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_missing_netwgt.get(metric, 0)} "
            "Zeile(n) mit fehlendem netWgt verworfen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_gap_years.get(metric, 0)} "
            "Land-Jahr mit fehlendem netWgt übersprungen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_ambiguous_c00.get(metric, 0)} "
            "Land-Jahr mit mehrdeutigen C00-Zeilen übersprungen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_other_mot.get(metric, 0)} "
            "Zeile(n) anderer Transportregime (motCode) verworfen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_other_partner2.get(metric, 0)} "
            "Zeile(n) mit partner2-Zerlegung verworfen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_non_c00.get(metric, 0)} "
            "Zeile(n) ohne C00-Gesamtzeile (neueste Revision) verworfen"
        )
        print(
            f"Comtrade ({metric}): "
            f"{comtrade.skipped_no_revision.get(metric, 0)} "
            "Zeile(n) ohne Klassifikationsrevision verworfen"
        )
    return comtrade
