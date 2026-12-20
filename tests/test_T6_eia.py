"""L1 Build-Unit-Tests T6: EIA-Integration (Facets, Paging, Fehler, iso_code)."""

from __future__ import annotations

import contextlib
import email.message
import io
import json
import os
import re
import shutil
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from support import (
    COMTRADE_FIXTURE_DIR,
    EIA_FIXTURE_DIR,
    OWID_FIXTURE,
    ROOT,
    eia_page,
    eia_row,
    run_build,
    write_json,
)

from oilstats.build import build_project
from oilstats.errors import BuildError
from oilstats.sources.eia import fetch_eia
from oilstats.sources.owid import load_owid_from_path


def _copy_fixture_dir(target: Path) -> Path:
    shutil.copytree(EIA_FIXTURE_DIR, target)
    return target


class T6EiaBuildTests(unittest.TestCase):
    def _fake_opener_factory(self, calls: list[str]):
        def opener(url: str) -> bytes:
            calls.append(url)
            parsed = urllib.parse.urlparse(url)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)
            if path.endswith("/facet/productId/"):
                return (EIA_FIXTURE_DIR / "facet-productId.json").read_bytes()
            if path.endswith("/facet/activityId/"):
                return (EIA_FIXTURE_DIR / "facet-activityId.json").read_bytes()
            if path.endswith("/international/data/"):
                activity = query.get("facets[activityId][]", [""])[0]
                offset = query.get("offset", ["0"])[0]
                if offset != "0":
                    raise AssertionError(f"unerwartete Seite offset={offset}")
                if activity == "3":
                    return (EIA_FIXTURE_DIR / "data-import.json").read_bytes()
            raise AssertionError(f"unerwartete URL im Test-Opener: {url}")

        return opener

    def test_T6_01_facet_verifikation_vor_datenabruf(self) -> None:
        calls: list[str] = []
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                build_project(
                    owid_csv=str(OWID_FIXTURE),
                    comtrade_fixture_dir=str(COMTRADE_FIXTURE_DIR),
                    out_dir=out,
                    eia_api_key="test-key",
                    eia_opener=self._fake_opener_factory(calls),
                )
            facet_positions = [
                index
                for index, url in enumerate(calls)
                if "/facet/" in urllib.parse.urlparse(url).path
            ]
            data_positions = [
                index
                for index, url in enumerate(calls)
                if urllib.parse.urlparse(url).path.endswith("/international/data/")
            ]
            self.assertEqual(len(facet_positions), 2)
            self.assertEqual(len(data_positions), 1)
            self.assertLess(max(facet_positions), min(data_positions))
            self.assertIn("/facet/productId/", calls[0])
            self.assertIn("/facet/activityId/", calls[1])
            metadata = json.loads(
                (out / "data" / "metadata.json").read_text(encoding="utf-8")
            )
            facets = metadata["sources"]["eia"]["facets"]
            self.assertEqual(facets["productId"], "5")
            self.assertEqual(facets["activityId"], {"import": "3"})

    def test_T6_02_unbekannter_facet_wert_kontrollierter_abbruch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_fixture_dir(tmp / "eia")
            facet = json.loads(
                (fixture_dir / "facet-activityId.json").read_text(encoding="utf-8")
            )
            facet["response"]["facets"] = [
                item for item in facet["response"]["facets"] if item["id"] != "3"
            ]
            write_json(fixture_dir / "facet-activityId.json", facet)
            out = tmp / "out"
            result = run_build(out, eia_fixture_dir=fixture_dir)
            self.assertNotEqual(result.returncode, 0)
            message = result.stderr
            self.assertIn("activityId", message)
            self.assertIn("'3'", message)
            self.assertIn("Imports", message)
            self.assertIn("Production", message)
            self.assertIn("curl", message)
            self.assertIn("/facet/activityId/", message)
            self.assertFalse(out.exists())

        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_fixture_dir(tmp / "eia")
            facet = json.loads(
                (fixture_dir / "facet-productId.json").read_text(encoding="utf-8")
            )
            facet["response"]["facets"] = [
                item for item in facet["response"]["facets"] if item["id"] != "5"
            ]
            write_json(fixture_dir / "facet-productId.json", facet)
            out = tmp / "out"
            result = run_build(out, eia_fixture_dir=fixture_dir)
            self.assertNotEqual(result.returncode, 0)
            message = result.stderr
            self.assertIn("productId", message)
            self.assertIn("'5'", message)
            self.assertIn("Petroleum and other liquids", message)
            self.assertIn("53", message)
            self.assertIn("curl", message)
            self.assertFalse(out.exists())

    def test_T6_03_leere_antwort_kontrollierter_abbruch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_fixture_dir(tmp / "eia")
            write_json(
                fixture_dir / "data-import.json",
                eia_page([], total=0),
            )
            out = tmp / "out"
            result = run_build(out, eia_fixture_dir=fixture_dir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("leer", result.stderr)
            self.assertIn("rows: []", result.stderr)
            self.assertIn("curl", result.stderr)
            self.assertFalse(out.exists())

    def test_T6_04_429_backoff_dann_abbruch(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []
        sleeps: list[float] = []

        def opener(url: str) -> bytes:
            calls.append(url)
            raise urllib.error.HTTPError(
                url, 429, "Too Many Requests", email.message.Message(), None
            )

        with self.assertRaises(BuildError) as ctx:
            fetch_eia(countries, api_key="test-key", opener=opener, sleep=sleeps.append)
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [1.0, 2.0])
        message = str(ctx.exception)
        self.assertIn("429", message)
        self.assertIn("3", message)
        self.assertIn("curl", message)

    def test_T6_05_fehlender_key_abbruch_ohne_request(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []

        def guard(url: str) -> bytes:
            calls.append(url)
            raise AssertionError("Es darf kein Request gefeuert werden")

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("EIA_API_KEY", None)
            with self.assertRaises(BuildError) as ctx:
                fetch_eia(countries, api_key=None, opener=guard)
        self.assertEqual(calls, [])
        self.assertIn("EIA_API_KEY", str(ctx.exception))

        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out = tmp / "out"
            result = run_build(
                out,
                eia_fixture_dir=None,
                comtrade_fixture_dir=None,
                extra_args=["--dotenv-path", str(tmp / "missing.env")],
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("EIA_API_KEY", result.stderr)
            self.assertFalse(out.exists())

    def test_T6_11_static_scan_kein_key_im_repo(self) -> None:
        eia_key = os.environ.get("EIA_API_KEY")
        comtrade_key = os.environ.get("COMTRADE_SUBSCRIPTION_KEY")
        excluded_dirs = {".git", "publish", "node_modules", "__pycache__", ".venv"}
        text_extensions = {
            ".py",
            ".js",
            ".mjs",
            ".html",
            ".css",
            ".json",
            ".md",
            ".txt",
            ".yml",
            ".yaml",
            ".toml",
            ".cfg",
            ".ini",
        }
        hardcoded_pattern = re.compile(
            r"(?:api_key|subscription-key)=['\"]?[A-Za-z0-9]{20,}"
            r"|(?:EIA_API_KEY|COMTRADE_SUBSCRIPTION_KEY)"
            r"\s*=\s*['\"]?[A-Za-z0-9.-]{20,}"
        )
        found_env_usage = {"EIA_API_KEY": False, "COMTRADE_SUBSCRIPTION_KEY": False}
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if any(part in excluded_dirs for part in path.parts):
                continue
            if path.suffix.lower() not in text_extensions:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for env_name in found_env_usage:
                if env_name in text:
                    found_env_usage[env_name] = True
            self.assertIsNone(
                hardcoded_pattern.search(text),
                f"hartcodierter API-Key-Verdacht in {path.relative_to(ROOT)}",
            )
            for key_name, key in (
                ("EIA_API_KEY", eia_key),
                ("COMTRADE_SUBSCRIPTION_KEY", comtrade_key),
            ):
                if key:
                    self.assertNotIn(
                        key, text, f"{key_name} in {path.relative_to(ROOT)}"
                    )
        self.assertTrue(
            found_env_usage["EIA_API_KEY"],
            "EIA_API_KEY wird nicht aus der Umgebung gelesen",
        )
        self.assertTrue(
            found_env_usage["COMTRADE_SUBSCRIPTION_KEY"],
            "COMTRADE_SUBSCRIPTION_KEY wird nicht aus der Umgebung gelesen",
        )
        ignore_lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".env", ignore_lines)
        publish = ROOT / "publish"
        if publish.is_dir():
            self.assertFalse((publish / ".env").exists())
            for path in publish.rglob("*"):
                if not path.is_file():
                    continue
                self.assertNotEqual(path.name, ".env")
                raw = path.read_bytes()
                for key in (eia_key, comtrade_key):
                    if key:
                        self.assertNotIn(
                            key.encode("utf-8"),
                            raw,
                            f"Key in {path.relative_to(ROOT)}",
                        )

    def test_T6_06_paging_laedt_beide_seiten(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_fixture_dir(tmp / "eia")
            page1_rows = [
                eia_row(
                    period=2019,
                    country_code="DEU",
                    country_name="Germany",
                    activity_id="3",
                    activity_name="Imports",
                    value="1.5",
                ),
                eia_row(
                    period=2020,
                    country_code="DEU",
                    country_name="Germany",
                    activity_id="3",
                    activity_name="Imports",
                    value="2.5",
                ),
            ]
            page2_rows = [
                eia_row(
                    period=2020,
                    country_code="FRA",
                    country_name="France",
                    activity_id="3",
                    activity_name="Imports",
                    value="3.5",
                ),
            ]
            write_json(fixture_dir / "data-import.json", eia_page(page1_rows, total=3))
            write_json(
                fixture_dir / "data-import-offset2.json",
                eia_page(page2_rows, total=3),
            )
            out = tmp / "out"
            result = run_build(out, eia_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_slice = json.loads(
                (out / "data" / "import.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in import_slice}
            self.assertIn("Germany", by_name)
            self.assertIn("France", by_name)
            self.assertEqual(by_name["Germany"]["s"], 2019)
            self.assertEqual(by_name["Germany"]["v"], [1.5, 2.5])
            self.assertEqual(by_name["France"]["v"], [3.5])

    def test_T6_07_iso_code_zuordnung_und_kosovo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_fixture_dir(tmp / "eia")
            rows = [
                eia_row(
                    period=2020,
                    country_code="DEU",
                    country_name="Germany",
                    activity_id="3",
                    activity_name="Imports",
                    value="1.25",
                ),
                eia_row(
                    period=2020,
                    country_code="FRA",
                    country_name="France",
                    activity_id="3",
                    activity_name="Imports",
                    value="2.5",
                ),
                eia_row(
                    period=2020,
                    country_code="ZZZ",
                    country_name="Unbekannt",
                    activity_id="3",
                    activity_name="Imports",
                    value="9.9",
                ),
                eia_row(
                    period=2020,
                    country_code="XKX",
                    country_name="Kosovo",
                    activity_id="3",
                    activity_name="Imports",
                    value="0.75",
                ),
            ]
            write_json(fixture_dir / "data-import.json", eia_page(rows))
            out = tmp / "out"
            result = run_build(out, eia_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_slice = json.loads(
                (out / "data" / "import.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in import_slice}
            self.assertEqual(by_name["Germany"]["v"], [1.25])
            self.assertEqual(by_name["France"]["v"], [2.5])
            self.assertEqual(by_name["Kosovo"]["v"], [0.75])
            self.assertNotIn("ZZZ", by_name)
            self.assertNotIn("Unbekannt", by_name)
            self.assertIn("ZZZ", result.stdout)
            self.assertRegex(result.stdout, r"EIA: 1 Ländercode")

    def test_T6_08_metadata_facets_und_abrufdatum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            result = run_build(out)
            self.assertEqual(result.returncode, 0, result.stderr)
            metadata = json.loads(
                (out / "data" / "metadata.json").read_text(encoding="utf-8")
            )
            eia = metadata["sources"]["eia"]
            self.assertEqual(eia["facets"]["productId"], "5")
            self.assertEqual(eia["facets"]["activityId"], {"import": "3"})
            self.assertRegex(eia["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(eia["url"], "https://api.eia.gov/v2/international/data")


if __name__ == "__main__":
    unittest.main()
