"""Gemeinsame Helfer der L1-Build-Tests (ohne Netz)."""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FIXTURES = ROOT / "tests" / "fixtures"
OWID_FIXTURE = FIXTURES / "owid_min.csv"
EIA_FIXTURE_DIR = FIXTURES / "eia"
COMTRADE_FIXTURE_DIR = FIXTURES / "comtrade"
BUILD_SCRIPT = ROOT / "scripts" / "build_data.py"


def clean_env(**overrides: str | None) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("EIA_API_KEY", None)
    env.pop("COMTRADE_SUBSCRIPTION_KEY", None)
    for key, value in overrides.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    return env


def run_build(
    out_dir: Path,
    *,
    owid_csv: Path | str | None = OWID_FIXTURE,
    eia_fixture_dir: Path | str | None = EIA_FIXTURE_DIR,
    comtrade_fixture_dir: Path | str | None = COMTRADE_FIXTURE_DIR,
    extra_args: Iterable[str] = (),
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(BUILD_SCRIPT), "--out-dir", str(out_dir)]
    if owid_csv is not None:
        cmd.extend(["--owid-csv", str(owid_csv)])
    if eia_fixture_dir is not None:
        cmd.extend(["--eia-fixture-dir", str(eia_fixture_dir)])
    if comtrade_fixture_dir is not None:
        cmd.extend(["--comtrade-fixture-dir", str(comtrade_fixture_dir)])
    cmd.extend(extra_args)
    return subprocess.run(
        cmd,
        cwd=str(cwd or ROOT),
        text=True,
        capture_output=True,
        env=env if env is not None else clean_env(),
        check=False,
    )


def csv_without_column(column: str) -> str:
    text = OWID_FIXTURE.read_text(encoding="utf-8")
    reader = csv.DictReader(io.StringIO(text))
    assert reader.fieldnames is not None
    fields = [field for field in reader.fieldnames if field != column]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in reader:
        writer.writerow({key: row[key] for key in fields})
    return out.getvalue()


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def eia_row(
    *,
    period: int | str,
    country_code: str,
    country_name: str,
    activity_id: str,
    activity_name: str,
    value: str | float,
    product_id: str = "5",
) -> dict[str, object]:
    return {
        "period": str(period),
        "productId": product_id,
        "productName": "Petroleum and other liquids",
        "activityId": activity_id,
        "activityName": activity_name,
        "countryRegionId": country_code,
        "countryRegionName": country_name,
        "countryRegionTypeId": "c",
        "countryRegionTypeName": "Country",
        "dataFlagId": None,
        "dataFlagDescription": None,
        "unitName": "thousand barrels per day",
        "unit": "TBPD",
        "value": str(value),
    }


def eia_page(
    rows: list[dict[str, object]], *, total: int | None = None
) -> dict[str, object]:
    return {
        "response": {
            "total": str(total if total is not None else len(rows)),
            "dateFormat": "YYYY",
            "frequency": "annual",
            "data": rows,
        },
        "request": {"command": "/v2/international/data/"},
        "apiVersion": "2.1.14",
    }
