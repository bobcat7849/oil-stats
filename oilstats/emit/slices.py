"""Deterministische JSON-Ausgabe (countries, Metrik-Slices, metadata) — FR-009/FR-010."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from ..config import (
    FACTORS,
    KOSOVO,
    METRIC_UNITS,
    OWID_DATASET_NAME,
    OWID_LICENSE,
    OWID_LICENSE_URL,
    OWID_RELEASE_URL,
    OWID_SOURCE_NAME,
    ROUNDING_DECIMALS,
)
from ..sources.comtrade import ComtradeData
from ..sources.owid import Country


def round_source_value(value: float) -> float:
    rounded = round(value, ROUNDING_DECIMALS)
    if rounded == 0:
        return 0.0
    return rounded


def build_countries(countries: list[Country]) -> list[dict[str, object]]:
    return [
        {"n": country.name, "i": country.iso_code, "r": bool(country.is_region)}
        for country in sorted(countries, key=lambda item: item.name)
    ]


def build_metric_slice(
    series: Mapping[str, Mapping[int, float]],
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for name in sorted(series):
        values_by_year = {
            year: value for year, value in series[name].items() if value is not None
        }
        if not values_by_year:
            continue
        start = min(values_by_year)
        end = max(values_by_year)
        values = [
            round_source_value(values_by_year[year]) if year in values_by_year else None
            for year in range(start, end + 1)
        ]
        entries.append({"n": name, "s": start, "v": values})
    return entries


def build_metadata(
    *,
    owid_retrieved: str,
    eia_retrieved: str,
    eia_facets: Mapping[str, object],
    comtrade_retrieved: str,
    comtrade: ComtradeData,
) -> dict[str, object]:
    raw_activity = eia_facets.get("activityId")
    activity: dict[str, str] = {}
    if isinstance(raw_activity, dict):
        activity = {str(key): str(value) for key, value in raw_activity.items()}
    return {
        "sources": {
            "owid": {
                "name": OWID_SOURCE_NAME,
                "dataset": OWID_DATASET_NAME,
                "release_url": OWID_RELEASE_URL,
                "retrieved": owid_retrieved,
                "license": OWID_LICENSE,
                "license_url": OWID_LICENSE_URL,
                "attribution": f"{OWID_SOURCE_NAME}, {OWID_LICENSE}",
            },
            "eia": {
                "name": "U.S. Energy Information Administration (EIA)",
                "dataset": "International Data API",
                "url": "https://api.eia.gov/v2/international/data",
                "retrieved": eia_retrieved,
                "facets": {
                    "productId": str(eia_facets.get("productId", "")),
                    "activityId": activity,
                },
            },
            "comtrade": {
                "name": "UN Comtrade",
                "dataset": "UN Comtrade Database",
                "url": "https://comtradeplus.un.org",
                "license": "UN Comtrade Terms of Use",
                "license_url": "https://comtradeplus.un.org/TermsOfUse",
                "attribution": "UN Comtrade Database",
                "retrieved": comtrade_retrieved,
                "route": comtrade.route,
                "hs_code": comtrade.hs_code,
                "partner_code": comtrade.partner_code,
                "reporter_code": comtrade.reporter_code,
                "flow_code": comtrade.flow_code,
                "kosovo_reporter_code": str(KOSOVO["comtrade_reporter_code"]),
                "kosovo_reporter_iso": str(KOSOVO["comtrade_iso_code"]),
            },
        },
        "units": dict(METRIC_UNITS),
        "factors": dict(FACTORS),
    }


def serialize_json(payload: object) -> str:
    """Kompakte, deterministische JSON-Darstellung mit fester Feldreihenfolge."""
    return (
        json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialize_json(payload), encoding="utf-8", newline="\n")
