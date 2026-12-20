"""L1 Build-Unit-Tests T9: UN Comtrade (Preflight, Abbrüche, Zuordnung, kg→t)."""

from __future__ import annotations

import contextlib
import email.message
import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from support import (
    EIA_FIXTURE_DIR,
    OWID_FIXTURE,
    run_build,
    write_json,
)

from oilstats.build import build_project
from oilstats.config import OWID_RELEASE_URL, load_dotenv
from oilstats.errors import BuildError
from oilstats.sources.comtrade import fetch_comtrade
from oilstats.sources.owid import load_owid_from_path


def comtrade_row(
    *,
    year: int,
    iso: str,
    netwgt: float | None,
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
        "flowCode": "X",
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


class T9ComtradeBuildTests(unittest.TestCase):
    def test_T9_01_preflight_vor_jahresabrufen(self) -> None:
        calls: list[str] = []
        rows = [comtrade_row(year=2020, iso="DEU", netwgt=30554440.868)]
        payload = json.dumps(comtrade_page(rows)).encode("utf-8")

        def opener(url: str) -> bytes:
            calls.append(url)
            return payload

        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                with contextlib.redirect_stdout(io.StringIO()):
                    build_project(
                        owid_csv=str(OWID_FIXTURE),
                        eia_fixture_dir=str(EIA_FIXTURE_DIR),
                        out_dir=out,
                        comtrade_api_key="test-key",
                        comtrade_opener=opener,
                    )
            self.assertGreaterEqual(len(calls), 2)
            first = urllib.parse.urlparse(calls[0])
            self.assertEqual(first.path, "/data/v1/get/C/A/HS")
            first_query = urllib.parse.parse_qs(first.query)
            self.assertEqual(first_query.get("reporterCode"), ["all"])
            self.assertEqual(first_query.get("period"), ["2020"])
            self.assertEqual(first_query.get("partnerCode"), ["0"])
            self.assertEqual(first_query.get("cmdCode"), ["2709"])
            self.assertEqual(first_query.get("flowCode"), ["X"])
            self.assertEqual(first_query.get("subscription-key"), ["test-key"])

            periods = {first_query.get("period", [""])[0]}
            for url in calls[1:]:
                parsed = urllib.parse.urlparse(url)
                self.assertEqual(parsed.path, "/data/v1/get/C/A/HS")
                query = urllib.parse.parse_qs(parsed.query)
                periods.add(query.get("period", [""])[0])
                self.assertEqual(query.get("reporterCode"), ["all"])
                self.assertEqual(query.get("partnerCode"), ["0"])
                self.assertEqual(query.get("cmdCode"), ["2709"])
                self.assertEqual(query.get("flowCode"), ["X"])
            self.assertIn("1988", periods)
            self.assertIn("2020", periods)
            self.assertEqual(len(calls), len(periods))

            metadata = json.loads(
                (out / "data" / "metadata.json").read_text(encoding="utf-8")
            )
            comtrade = metadata["sources"]["comtrade"]
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(comtrade["reporter_code"], "all")
            self.assertEqual(comtrade["flow_code"], "X")
            self.assertRegex(comtrade["retrieved"], r"^\d{4}-\d{2}-\d{2}$")

    def test_T9_02_preflight_fehler_kontrollierter_abbruch(self) -> None:
        variants: dict[str, object] = {
            "ohne_netwgt": comtrade_page(
                [
                    comtrade_row(
                        year=2020,
                        iso="DEU",
                        netwgt=None,
                        include_netwgt=False,
                    )
                ]
            ),
            "leer": comtrade_page([]),
            "ungueltiges_json": "{kaputt",
        }
        for name, payload in variants.items():
            with (
                self.subTest(variante=name),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = tmp / "comtrade"
                fixture_dir.mkdir()
                _write_fixture(fixture_dir, payload)
                out = tmp / "out"
                result = run_build(out, comtrade_fixture_dir=fixture_dir)
                self.assertNotEqual(result.returncode, 0)
                message = result.stderr
                self.assertIn("/data/v1/get/C/A/HS", message)
                self.assertIn("2709", message)
                self.assertIn("curl", message)
                self.assertIn("preview", message)
                self.assertIn("comtradeapi.un.org", message)
                self.assertFalse(out.exists())

    def test_T9_03_leere_jahresabfrage_abbruch(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []
        valid = json.dumps(
            comtrade_page([comtrade_row(year=2020, iso="DEU", netwgt=1000000.0)])
        ).encode("utf-8")
        empty = json.dumps(comtrade_page([])).encode("utf-8")

        def opener(url: str) -> bytes:
            calls.append(url)
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if query.get("period") == ["2020"]:
                return valid
            return empty

        with self.assertRaises(BuildError) as ctx:
            fetch_comtrade(
                countries,
                years=[2019, 2020],
                api_key="test-key",
                opener=opener,
            )
        self.assertEqual(len(calls), 2)
        message = str(ctx.exception)
        self.assertIn("leer", message)
        self.assertIn("data: []", message)
        self.assertIn("2709", message)
        self.assertIn("curl", message)
        self.assertIn("preview", message)

    def test_T9_04_429_backoff_dann_abbruch(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []
        sleeps: list[float] = []

        def opener(url: str) -> bytes:
            calls.append(url)
            raise urllib.error.HTTPError(
                url, 429, "Too Many Requests", email.message.Message(), None
            )

        with self.assertRaises(BuildError) as ctx:
            fetch_comtrade(
                countries,
                years=[2020],
                api_key="test-key",
                opener=opener,
                sleep=sleeps.append,
            )
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [1.0, 2.0])
        message = str(ctx.exception)
        self.assertIn("429", message)
        self.assertIn("3", message)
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

    def test_T9_06_kg_zu_t_an_deutschland_2020(self) -> None:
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
                            netwgt=30554440.868,
                        )
                    ]
                ),
            )
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            export_slice = json.loads(
                (out / "data" / "export.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in export_slice}
            germany = by_name["Germany"]
            self.assertEqual(germany["s"], 2020)
            self.assertEqual(germany["v"], [30554.441])

    def test_T9_07_iso_zuordnung_kosovo_und_zaehler(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = tmp / "comtrade"
            fixture_dir.mkdir()
            rows = [
                comtrade_row(year=2020, iso="DEU", netwgt=30554440.868),
                comtrade_row(year=2020, iso="FRA", netwgt=2000000.0),
                comtrade_row(year=2020, iso="XKX", netwgt=500000.0, reporter_code=383),
                comtrade_row(year=2020, iso="ZZZ", netwgt=1000.0),
                comtrade_row(
                    year=2019,
                    iso="FRA",
                    netwgt=None,
                    include_netwgt=False,
                ),
            ]
            _write_fixture(fixture_dir, comtrade_page(rows))
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            export_slice = json.loads(
                (out / "data" / "export.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in export_slice}
            self.assertEqual(by_name["Germany"]["v"], [30554.441])
            self.assertEqual(by_name["France"]["s"], 2020)
            self.assertEqual(by_name["France"]["v"], [2000.0])
            self.assertEqual(by_name["Kosovo"]["v"], [500.0])
            self.assertNotIn("ZZZ", by_name)
            self.assertIn("ZZZ", result.stdout)
            self.assertRegex(result.stdout, r"Comtrade: 1 Reporter-ISO")
            self.assertRegex(result.stdout, r"Comtrade: 1 Zeile\(n\) ohne netWgt")

    def test_T9_08_paginierung_laedt_folgeseite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = tmp / "comtrade"
            fixture_dir.mkdir()
            _write_fixture(
                fixture_dir,
                comtrade_page(
                    [comtrade_row(year=2020, iso="DEU", netwgt=30554440.868)],
                    count=2,
                ),
            )
            _write_fixture(
                fixture_dir,
                comtrade_page(
                    [comtrade_row(year=2020, iso="FRA", netwgt=2000000.0)],
                    count=2,
                ),
                name="data-export-offset1.json",
            )
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            export_slice = json.loads(
                (out / "data" / "export.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in export_slice}
            self.assertEqual(by_name["Germany"]["v"], [30554.441])
            self.assertEqual(by_name["France"]["v"], [2000.0])

    def test_T9_09_determinismus_byte_identisch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out1 = tmp / "out1"
            out2 = tmp / "out2"
            result1 = run_build(out1)
            result2 = run_build(out2)
            self.assertEqual(result1.returncode, 0, result1.stderr)
            self.assertEqual(result2.returncode, 0, result2.stderr)
            for name in ("export.json", "metadata.json"):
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
            owid = metadata["sources"]["owid"]
            self.assertEqual(owid["release_url"], OWID_RELEASE_URL)
            self.assertRegex(owid["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            eia = metadata["sources"]["eia"]
            self.assertRegex(eia["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(eia["facets"]["productId"], "5")
            self.assertEqual(eia["facets"]["activityId"], {"import": "3"})
            comtrade = metadata["sources"]["comtrade"]
            self.assertRegex(comtrade["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(metadata["units"]["export"], "t")


class T6DotEnvTests(unittest.TestCase):
    def test_T6_12_dotenv_laedt_key_env_hat_vorrang(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            env_file = Path(tmp_name) / ".env"
            env_file.write_text(
                "# Kommentar\n"
                "COMTRADE_SUBSCRIPTION_KEY=from-dotenv\n"
                "EIA_API_KEY=eia-from-dotenv\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                os.environ["EIA_API_KEY"] = "from-env"
                load_dotenv(env_file)
                self.assertEqual(
                    os.environ.get("COMTRADE_SUBSCRIPTION_KEY"), "from-dotenv"
                )
                self.assertEqual(os.environ.get("EIA_API_KEY"), "from-env")

    def test_T6_13_fehlende_dotenv_kein_fehler(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            missing = Path(tmp_name) / ".env"
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                load_dotenv(missing)
                self.assertNotIn("COMTRADE_SUBSCRIPTION_KEY", os.environ)

    def test_T6_14_dotenv_key_landet_nie_in_publish(self) -> None:
        key = "dotenvkey123"
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            (tmp / ".env").write_text(
                f"COMTRADE_SUBSCRIPTION_KEY={key}\n", encoding="utf-8"
            )
            out = tmp / "out"
            calls: list[str] = []
            payload = json.dumps(
                comtrade_page([comtrade_row(year=2020, iso="DEU", netwgt=1000000.0)])
            ).encode("utf-8")

            def opener(url: str) -> bytes:
                calls.append(url)
                return payload

            with (
                mock.patch.dict(os.environ, {}, clear=False),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                build_project(
                    owid_csv=str(OWID_FIXTURE),
                    eia_fixture_dir=str(EIA_FIXTURE_DIR),
                    out_dir=out,
                    comtrade_opener=opener,
                    dotenv_path=tmp / ".env",
                )
            self.assertTrue(any(f"subscription-key={key}" in url for url in calls))
            self.assertFalse((out / ".env").exists())
            for path in out.rglob("*"):
                if path.is_file():
                    raw = path.read_bytes()
                    self.assertNotIn(key.encode("utf-8"), raw, str(path))


if __name__ == "__main__":
    unittest.main()
