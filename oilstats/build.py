"""Build-Schritt: OWID-CSV + EIA-API + UN Comtrade -> JSON + Seite nach publish/."""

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
from .sources.comtrade import COMTRADE_MIN_YEAR, ComtradeData, fetch_comtrade
from .sources.eia import EiaData, fetch_eia
from .sources.owid import (
    OwidData,
    load_owid_from_path,
    load_owid_live,
)


def _utc_today() -> str:
    return datetime.now(UTC).date().isoformat()


def _copy_site_to_staging(staging: Path) -> None:
    if not SITE_DIR.is_dir():
        raise BuildError(f"Seitenverzeichnis fehlt: {SITE_DIR}")
    shutil.copytree(SITE_DIR, staging, dirs_exist_ok=True)
    (staging / ".nojekyll").write_text("", encoding="utf-8")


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
    eia_fixture_dir: str | None = None,
    comtrade_fixture_dir: str | None = None,
    out_dir: Path | None = None,
    eia_opener: Callable[[str], bytes] | None = None,
    eia_api_key: str | None = None,
    comtrade_opener: Callable[[str], bytes] | None = None,
    comtrade_api_key: str | None = None,
    dotenv_path: Path | str | None = None,
) -> EiaData:
    load_dotenv(Path(dotenv_path) if dotenv_path is not None else None)
    out = Path(out_dir) if out_dir is not None else PUBLISH_DIR
    fixture_mode = eia_fixture_dir is not None
    api_key: str | None = None
    if not fixture_mode:
        api_key = (
            eia_api_key if eia_api_key is not None else os.environ.get("EIA_API_KEY")
        )
        if not api_key:
            raise BuildError(
                "EIA_API_KEY fehlt in der Umgebung (C-006). Der Live-Modus benötigt "
                "die Umgebungsvariable EIA_API_KEY; für Offline-Läufe --eia-fixture-dir nutzen."
            )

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

    eia = fetch_eia(
        owid.countries,
        api_key=api_key,
        fixture_dir=eia_fixture_dir,
        opener=eia_opener,
    )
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
        "import": build_metric_slice(eia.series["import"]),
        "export": build_metric_slice(comtrade.series["export"]),
    }
    metadata_payload = build_metadata(
        owid_retrieved=retrieved,
        eia_retrieved=retrieved,
        eia_facets=eia.facets,
        comtrade_retrieved=retrieved,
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
    if eia.skipped_codes:
        print(
            f"EIA: {len(eia.skipped_codes)} Ländercode(s) ohne OWID-Zuordnung "
            f"übersprungen: {', '.join(eia.skipped_codes)}"
        )
    else:
        print("EIA: 0 Ländercodes ohne OWID-Zuordnung übersprungen")
    if comtrade.skipped_iso_codes:
        print(
            f"Comtrade: {len(comtrade.skipped_iso_codes)} Reporter-ISO(s) ohne "
            f"OWID-Zuordnung übersprungen: {', '.join(comtrade.skipped_iso_codes)}"
        )
    else:
        print("Comtrade: 0 Reporter-ISOs ohne OWID-Zuordnung übersprungen")
    print(
        f"Comtrade: {comtrade.skipped_missing_netwgt} Zeile(n) ohne netWgt übersprungen"
    )
    return eia
