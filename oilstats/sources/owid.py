"""OWID-CSV laden, Pflichtspalten prüfen, Öl-Serien extrahieren (FR-009, NFR-005)."""

from __future__ import annotations

import csv
import io
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..config import (
    HTTP_TIMEOUT_SECONDS,
    KOSOVO,
    OWID_CSV_URL,
    OWID_METRIC_COLUMNS,
    OWID_REQUIRED_COLUMNS,
    REGION_NAMES,
)
from ..errors import BuildError


@dataclass(frozen=True)
class Country:
    name: str
    iso_code: str
    is_region: bool


@dataclass
class OwidData:
    countries: list[Country] = field(default_factory=list)
    # metric -> country name -> {year: value in source unit (TWh)}
    series: dict[str, dict[str, dict[int, float]]] = field(default_factory=dict)


def fetch_owid_csv_bytes(url: str = OWID_CSV_URL) -> bytes:
    """Live-Download der OWID-Nachfolger-CSV."""
    try:
        with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
            return response.read()
    except (urllib.error.HTTPError, urllib.error.URLError, OSError) as exc:
        raise BuildError(
            f"OWID-CSV konnte nicht geladen werden ({url}): {exc}"
        ) from exc


def _parse_value(raw: str, column: str, country: str, year: int) -> float | None:
    text = (raw or "").strip()
    if text == "" or text.lower() in {"na", "nan", "null", "none"}:
        return None
    try:
        return float(text)
    except ValueError as exc:
        raise BuildError(
            f"OWID-CSV: ungültiger Wert in Spalte '{column}' "
            f"für {country!r} im Jahr {year}: {raw!r}"
        ) from exc


def parse_owid_csv(data: bytes | str) -> OwidData:
    """Parst die OWID-CSV und validiert die Pflichtspalten."""
    if isinstance(data, bytes):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise BuildError(f"OWID-CSV ist kein gültiges UTF-8: {exc}") from exc
    else:
        text = data

    reader = csv.DictReader(io.StringIO(text))
    columns = reader.fieldnames or []
    missing = [column for column in OWID_REQUIRED_COLUMNS if column not in columns]
    if missing:
        raise BuildError(
            f"OWID-CSV: Pflichtspalte(n) fehlen: {', '.join(missing)}. "
            f"Gefundene Spalten: {', '.join(columns)}"
        )

    entries: dict[str, Country] = {}
    series: dict[str, dict[str, dict[int, float]]] = {
        metric: {} for metric in OWID_METRIC_COLUMNS
    }

    for line_number, row in enumerate(reader, start=2):
        country = (row.get("country") or "").strip()
        if not country:
            raise BuildError(f"OWID-CSV: leere country-Spalte in Zeile {line_number}")
        year_raw = (row.get("year") or "").strip()
        try:
            year = int(year_raw)
        except ValueError as exc:
            raise BuildError(
                f"OWID-CSV: ungültiges Jahr in Zeile {line_number} für {country!r}: {year_raw!r}"
            ) from exc

        iso_code = (row.get("iso_code") or "").strip()

        if country not in entries:
            effective_iso = iso_code
            if country == KOSOVO["name"] and not effective_iso:
                effective_iso = str(KOSOVO["iso_code"])
            entries[country] = Country(
                name=country,
                iso_code=effective_iso,
                is_region=country in REGION_NAMES,
            )
        elif iso_code and not entries[country].iso_code:
            current = entries[country]
            entries[country] = Country(
                name=current.name,
                iso_code=iso_code,
                is_region=current.is_region,
            )

        for metric, column in OWID_METRIC_COLUMNS.items():
            value = _parse_value(row.get(column, ""), column, country, year)
            if value is not None:
                series[metric].setdefault(country, {})[year] = value

    with_oil_data = set(series["production"]) | set(series["consumption"])
    countries = sorted(
        (entry for name, entry in entries.items() if name in with_oil_data),
        key=lambda entry: entry.name,
    )

    return OwidData(countries=countries, series=series)


def load_owid_from_path(path: Path | str) -> OwidData:
    return parse_owid_csv(Path(path).read_bytes())


def load_owid_live(url: str = OWID_CSV_URL) -> OwidData:
    return parse_owid_csv(fetch_owid_csv_bytes(url))
