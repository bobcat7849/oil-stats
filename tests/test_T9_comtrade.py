"""L1 Build-Unit-Tests T9: UN Comtrade Import/Export (Preflight, Abbrüche, kg→t)."""

from __future__ import annotations

import email.message
import json
import os
import shutil
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from support import (
    COMTRADE_FIXTURE_DIR,
    OWID_FIXTURE,
    run_build,
    write_json,
)

from oilstats.build import build_project
from oilstats.config import OWID_RELEASE_URL
from oilstats.errors import BuildError
from oilstats.sources.comtrade import fetch_comtrade
from oilstats.sources.owid import load_owid_from_path

FLOWS = (("import", "M"), ("export", "X"))


def comtrade_row(
    *,
    year: int,
    iso: str,
    netwgt: float | None,
    flow: str = "X",
    reporter_code: int = 276,
    include_netwgt: bool = True,
) -> dict[str, object]:
    row: dict[str, object] = {
        "refYear": year,
        "period": str(year),
        "reporterCode": reporter_code,
        "reporterISO": iso,
        "partnerCode": 0,
        "partner2Code": 0,
        "cmdCode": "2709",
        "flowCode": flow,
        "primaryValue": 1000000,
        "isAggregate": True,
    }
    if include_netwgt:
        row["netWgt"] = netwgt
    return row


def comtrade_page(
    rows: list[dict[str, object]],
    *,
    count: int | None = None,
    error: object = None,
) -> dict[str, object]:
    return {
        "elapsedTime": "0.010",
        "count": len(rows) if count is None else count,
        "data": rows,
        "error": error,
    }


def _write_fixture(
    directory: Path, payload: object, name: str = "data-export.json"
) -> None:
    if isinstance(payload, str):
        (directory / name).write_text(payload, encoding="utf-8")
    else:
        write_json(directory / name, payload)


def _copy_base_fixtures(target: Path) -> Path:
    shutil.copytree(COMTRADE_FIXTURE_DIR, target)
    return target


def _flow_payload(flow_code: str, year: int = 2020) -> bytes:
    netwgt = 30554440.868 if flow_code == "X" else 12345678.9
    return json.dumps(
        comtrade_page(
            [comtrade_row(year=year, iso="DEU", netwgt=netwgt, flow=flow_code)]
        )
    ).encode("utf-8")


class T9ComtradeBuildTests(unittest.TestCase):
    def test_T9_01_preflight_je_flow_vor_jahresabrufen(self) -> None:
        calls: list[str] = []

        def opener(url: str) -> bytes:
            calls.append(url)
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return _flow_payload(query["flowCode"][0])

        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                build_project(
                    owid_csv=str(OWID_FIXTURE),
                    out_dir=out,
                    comtrade_api_key="test-key",
                    comtrade_opener=opener,
                )
            by_flow: dict[str, list[str]] = {"M": [], "X": []}
            for url in calls:
                parsed = urllib.parse.urlparse(url)
                self.assertEqual(parsed.path, "/data/v1/get/C/A/HS")
                query = urllib.parse.parse_qs(parsed.query)
                self.assertEqual(query.get("reporterCode"), ["all"])
                self.assertEqual(query.get("partnerCode"), ["0"])
                self.assertEqual(query.get("cmdCode"), ["2709"])
                self.assertEqual(query.get("subscription-key"), ["test-key"])
                by_flow[query["flowCode"][0]].append(url)
            for _metric, code in FLOWS:
                self.assertEqual(len(by_flow[code]), 33)
                periods = set()
                for url in by_flow[code]:
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    periods.add(query["period"][0])
                self.assertEqual(periods, {str(year) for year in range(1988, 2021)})
                first_query = urllib.parse.parse_qs(
                    urllib.parse.urlparse(by_flow[code][0]).query
                )
                self.assertEqual(first_query["period"], ["2020"])

            metadata = json.loads(
                (out / "data" / "metadata.json").read_text(encoding="utf-8")
            )
            self.assertNotIn("eia", metadata["sources"])
            comtrade = metadata["sources"]["comtrade"]
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(comtrade["reporter_code"], "all")
            self.assertEqual(comtrade["flow_codes"], {"import": "M", "export": "X"})
            self.assertRegex(comtrade["retrieved"], r"^\d{4}-\d{2}-\d{2}$")

    def test_T9_02_preflight_fehler_je_flow(self) -> None:
        for metric, code in FLOWS:
            variants: dict[str, object] = {
                "ohne_netwgt": comtrade_page(
                    [
                        comtrade_row(
                            year=2020,
                            iso="DEU",
                            netwgt=None,
                            flow=code,
                            include_netwgt=False,
                        )
                    ]
                ),
                "leer": comtrade_page([]),
                "ungueltiges_json": "{kaputt",
            }
            for name, payload in variants.items():
                with (
                    self.subTest(flow=metric, variante=name),
                    tempfile.TemporaryDirectory() as tmp_name,
                ):
                    tmp = Path(tmp_name)
                    fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                    _write_fixture(
                        fixture_dir,
                        payload,
                        name=f"data-{metric}.json",
                    )
                    out = tmp / "out"
                    result = run_build(out, comtrade_fixture_dir=fixture_dir)
                    self.assertNotEqual(result.returncode, 0)
                    message = result.stderr
                    self.assertIn(f"Flow {metric}", message)
                    self.assertIn(f"flowCode {code}", message)
                    self.assertIn("/data/v1/get/C/A/HS", message)
                    self.assertIn("2709", message)
                    self.assertIn("curl", message)
                    self.assertIn("preview", message)
                    self.assertIn("comtradeapi.un.org", message)
                    self.assertFalse(out.exists())

    def test_T9_03_leere_jahresabfrage_je_flow(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        for metric, code in FLOWS:
            with self.subTest(flow=metric):
                calls: list[str] = []
                empty = json.dumps(comtrade_page([])).encode("utf-8")

                def opener(
                    url: str,
                    target_code: str = code,
                    calls_list: list[str] = calls,
                    empty_payload: bytes = empty,
                ) -> bytes:
                    calls_list.append(url)
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    flow_code = query["flowCode"][0]
                    period = int(query["period"][0])
                    if flow_code == target_code and period != 2020:
                        return empty_payload
                    netwgt = 30554440.868 if flow_code == "X" else 12345678.9
                    return json.dumps(
                        comtrade_page(
                            [
                                comtrade_row(
                                    year=period,
                                    iso="DEU",
                                    netwgt=netwgt,
                                    flow=flow_code,
                                )
                            ]
                        )
                    ).encode("utf-8")

                with self.assertRaises(BuildError) as ctx:
                    fetch_comtrade(
                        countries,
                        years=[2019, 2020],
                        api_key="test-key",
                        opener=opener,
                    )
                message = str(ctx.exception)
                self.assertIn(f"Flow {metric}", message)
                self.assertIn(f"flowCode {code}", message)
                self.assertIn("leer", message)
                self.assertIn("data: []", message)
                self.assertIn("2709", message)
                self.assertIn("curl", message)
                self.assertIn("preview", message)

    def test_T9_04_429_backoff_je_flow(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        for metric, code in FLOWS:
            with self.subTest(flow=metric):
                calls: list[str] = []
                sleeps: list[float] = []

                def opener(
                    url: str,
                    target_code: str = code,
                    calls_list: list[str] = calls,
                ) -> bytes:
                    calls_list.append(url)
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    flow_code = query["flowCode"][0]
                    if flow_code == target_code:
                        raise urllib.error.HTTPError(
                            url,
                            429,
                            "Too Many Requests",
                            email.message.Message(),
                            None,
                        )
                    netwgt = 30554440.868 if flow_code == "X" else 12345678.9
                    return json.dumps(
                        comtrade_page(
                            [
                                comtrade_row(
                                    year=2020,
                                    iso="DEU",
                                    netwgt=netwgt,
                                    flow=flow_code,
                                )
                            ]
                        )
                    ).encode("utf-8")

                with self.assertRaises(BuildError) as ctx:
                    fetch_comtrade(
                        countries,
                        years=[2020],
                        api_key="test-key",
                        opener=opener,
                        sleep=sleeps.append,
                    )
                target_calls = [
                    url
                    for url in calls
                    if urllib.parse.parse_qs(urllib.parse.urlparse(url).query)[
                        "flowCode"
                    ]
                    == [code]
                ]
                self.assertEqual(len(target_calls), 3)
                self.assertEqual(sleeps, [1.0, 2.0])
                message = str(ctx.exception)
                self.assertIn("429", message)
                self.assertIn("3", message)
                self.assertIn(f"Flow {metric}", message)
                self.assertIn("2709", message)
                self.assertIn("curl", message)

    def test_T9_05_fehlender_key_abbruch_ohne_request(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []

        def guard(url: str) -> bytes:
            calls.append(url)
            raise AssertionError("Es darf kein Request gefeuert werden")

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
            with self.assertRaises(BuildError) as ctx:
                fetch_comtrade(
                    countries,
                    years=[2020],
                    api_key=None,
                    opener=guard,
                )
        self.assertEqual(calls, [])
        message = str(ctx.exception)
        self.assertIn("COMTRADE_SUBSCRIPTION_KEY", message)
        self.assertIn("2709", message)
        self.assertIn("curl", message)

        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out = tmp / "out"
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                with self.assertRaises(BuildError):
                    build_project(
                        owid_csv=str(OWID_FIXTURE),
                        out_dir=out,
                        comtrade_opener=guard,
                        dotenv_path=tmp / "missing.env",
                    )
            self.assertEqual(calls, [])
            self.assertFalse(out.exists())

    def test_T9_06_kg_zu_t_je_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = tmp / "comtrade"
            fixture_dir.mkdir()
            _write_fixture(
                fixture_dir,
                comtrade_page(
                    [
                        comtrade_row(
                            year=2020,
                            iso="DEU",
                            netwgt=12345678.9,
                            flow="M",
                        )
                    ]
                ),
                name="data-import.json",
            )
            _write_fixture(
                fixture_dir,
                comtrade_page(
                    [
                        comtrade_row(
                            year=2020,
                            iso="DEU",
                            netwgt=30554440.868,
                            flow="X",
                        )
                    ]
                ),
                name="data-export.json",
            )
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_slice = json.loads(
                (out / "data" / "import.json").read_text(encoding="utf-8")
            )
            export_slice = json.loads(
                (out / "data" / "export.json").read_text(encoding="utf-8")
            )
            import_by_name = {entry["n"]: entry for entry in import_slice}
            export_by_name = {entry["n"]: entry for entry in export_slice}
            self.assertEqual(import_by_name["Germany"]["s"], 2020)
            self.assertEqual(import_by_name["Germany"]["v"], [12345.679])
            self.assertEqual(export_by_name["Germany"]["s"], 2020)
            self.assertEqual(export_by_name["Germany"]["v"], [30554.441])

    def test_T9_07_iso_zuordnung_kosovo_und_zaehler_je_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = tmp / "comtrade"
            fixture_dir.mkdir()
            for metric, code in FLOWS:
                netwgt_de = 12345678.9 if code == "M" else 30554440.868
                rows = [
                    comtrade_row(year=2020, iso="DEU", netwgt=netwgt_de, flow=code),
                    comtrade_row(
                        year=2020,
                        iso="FRA",
                        netwgt=4000000.0 if code == "M" else 2000000.0,
                        flow=code,
                    ),
                    comtrade_row(
                        year=2020,
                        iso="XKX",
                        netwgt=500000.0,
                        flow=code,
                        reporter_code=383,
                    ),
                    comtrade_row(year=2020, iso="ZZZ", netwgt=1000.0, flow=code),
                    comtrade_row(
                        year=2019,
                        iso="FRA",
                        netwgt=None,
                        flow=code,
                        include_netwgt=False,
                    ),
                ]
                _write_fixture(
                    fixture_dir,
                    comtrade_page(rows),
                    name=f"data-{metric}.json",
                )
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "import.json").read_text(encoding="utf-8")
                )
            }
            export_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "export.json").read_text(encoding="utf-8")
                )
            }
            self.assertEqual(import_by_name["Germany"]["v"], [12345.679])
            self.assertEqual(import_by_name["France"]["s"], 2020)
            self.assertEqual(import_by_name["France"]["v"], [4000.0])
            self.assertEqual(import_by_name["Kosovo"]["v"], [500.0])
            self.assertEqual(export_by_name["Germany"]["v"], [30554.441])
            self.assertEqual(export_by_name["France"]["v"], [2000.0])
            self.assertEqual(export_by_name["Kosovo"]["v"], [500.0])
            self.assertNotIn("ZZZ", import_by_name)
            self.assertNotIn("ZZZ", export_by_name)
            self.assertIn("ZZZ", result.stdout)
            for metric, _code in FLOWS:
                self.assertRegex(
                    result.stdout, rf"Comtrade \({metric}\): 1 Reporter-ISO"
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Zeile\(n\) ohne netWgt",
                )

    def test_T9_08_paginierung_je_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = tmp / "comtrade"
            fixture_dir.mkdir()
            for metric, code in FLOWS:
                de_netwgt = 12345678.9 if code == "M" else 30554440.868
                fr_netwgt = 4000000.0 if code == "M" else 2000000.0
                _write_fixture(
                    fixture_dir,
                    comtrade_page(
                        [
                            comtrade_row(
                                year=2020,
                                iso="DEU",
                                netwgt=de_netwgt,
                                flow=code,
                            )
                        ],
                        count=2,
                    ),
                    name=f"data-{metric}.json",
                )
                _write_fixture(
                    fixture_dir,
                    comtrade_page(
                        [
                            comtrade_row(
                                year=2020,
                                iso="FRA",
                                netwgt=fr_netwgt,
                                flow=code,
                            )
                        ],
                        count=2,
                    ),
                    name=f"data-{metric}-offset1.json",
                )
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "import.json").read_text(encoding="utf-8")
                )
            }
            export_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "export.json").read_text(encoding="utf-8")
                )
            }
            self.assertEqual(import_by_name["Germany"]["v"], [12345.679])
            self.assertEqual(import_by_name["France"]["v"], [4000.0])
            self.assertEqual(export_by_name["Germany"]["v"], [30554.441])
            self.assertEqual(export_by_name["France"]["v"], [2000.0])

    def test_T9_09_determinismus_byte_identisch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out1 = tmp / "out1"
            out2 = tmp / "out2"
            result1 = run_build(out1)
            result2 = run_build(out2)
            self.assertEqual(result1.returncode, 0, result1.stderr)
            self.assertEqual(result2.returncode, 0, result2.stderr)
            for name in ("import.json", "export.json", "metadata.json"):
                self.assertEqual(
                    (out1 / "data" / name).read_bytes(),
                    (out2 / "data" / name).read_bytes(),
                    f"{name} ist nicht byte-identisch",
                )

    def test_T9_10_metadata_comtrade_datenstand_und_annahmen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            result = run_build(out)
            self.assertEqual(result.returncode, 0, result.stderr)
            metadata = json.loads(
                (out / "data" / "metadata.json").read_text(encoding="utf-8")
            )
            self.assertEqual(set(metadata["sources"]), {"owid", "comtrade"})
            owid = metadata["sources"]["owid"]
            self.assertEqual(owid["release_url"], OWID_RELEASE_URL)
            self.assertRegex(owid["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            comtrade = metadata["sources"]["comtrade"]
            self.assertRegex(comtrade["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(comtrade["flow_codes"], {"import": "M", "export": "X"})
            self.assertEqual(metadata["units"]["import"], "t")
            self.assertEqual(metadata["units"]["export"], "t")


if __name__ == "__main__":
    unittest.main()
