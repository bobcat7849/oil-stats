"""L1 Build-Unit-Tests T1: OWID-Produktion von der Quelle bis zum Slice."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from support import (
    csv_without_column,
    run_build,
)

from oilstats.config import KOSOVO, OWID_RELEASE_URL


class T1OwidBuildTests(unittest.TestCase):
    def test_T1_01_pflichtspalte_fehlt_kontrollierter_abbruch(self) -> None:
        columns = (
            "country",
            "year",
            "iso_code",
            "oil_production_twh",
            "oil_energy_twh",
        )
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            for column in columns:
                with self.subTest(column=column):
                    csv_path = tmp / f"missing_{column}.csv"
                    csv_path.write_text(csv_without_column(column), encoding="utf-8")
                    out_dir = tmp / f"out_{column}"
                    result = run_build(out_dir, owid_csv=csv_path)
                    self.assertNotEqual(result.returncode, 0, result.stderr)
                    self.assertIn(column, result.stderr)
                    self.assertFalse(
                        out_dir.exists(), "Teilausgabe bei Abbruch hinterlassen"
                    )
                    self.assertEqual(list(tmp.glob(f".out_{column}.tmp-*")), [])

    def test_T1_02_determinismus_byte_identisch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out1 = tmp / "out1"
            out2 = tmp / "out2"
            result1 = run_build(out1)
            result2 = run_build(out2)
            self.assertEqual(result1.returncode, 0, result1.stderr)
            self.assertEqual(result2.returncode, 0, result2.stderr)
            for name in ("production.json", "countries.json", "metadata.json"):
                bytes1 = (out1 / "data" / name).read_bytes()
                bytes2 = (out2 / "data" / name).read_bytes()
                self.assertEqual(bytes1, bytes2, f"{name} ist nicht byte-identisch")
            self.assertEqual(
                (out1 / ".nojekyll").read_bytes(), (out2 / ".nojekyll").read_bytes()
            )

    def test_T1_03_slice_format_luecken_rundung(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            result = run_build(out)
            self.assertEqual(result.returncode, 0, result.stderr)
            production = json.loads(
                (out / "data" / "production.json").read_text(encoding="utf-8")
            )
            names = [entry["n"] for entry in production]
            self.assertEqual(names, sorted(names))
            for entry in production:
                self.assertEqual(set(entry.keys()), {"n", "s", "v"})
            germany = next(entry for entry in production if entry["n"] == "Germany")
            self.assertEqual(germany["s"], 1965)
            self.assertEqual(set(germany.keys()), {"n", "s", "v"})
            self.assertEqual(germany["v"][0], 123.457)
            self.assertEqual(germany["v"][1], 0.0)
            for year in range(1990, 2000):
                self.assertIsNone(
                    germany["v"][year - 1965], f"Jahr {year} muss null sein"
                )
            self.assertEqual(germany["v"][2020 - 1965], 4.0)
            raw = (out / "data" / "production.json").read_text(encoding="utf-8")
            self.assertIn("null", raw)
            self.assertNotIn("population", raw)
            self.assertNotIn("coal_energy_twh", raw)
            self.assertNotIn("123.4567", raw)

    def test_T1_04_countries_regionen_und_kosovo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            result = run_build(out)
            self.assertEqual(result.returncode, 0, result.stderr)
            countries = json.loads(
                (out / "data" / "countries.json").read_text(encoding="utf-8")
            )
            by_name = {entry["n"]: entry for entry in countries}
            self.assertIs(by_name["World"]["r"], True)
            self.assertIs(by_name["Europe"]["r"], True)
            self.assertIs(by_name["Germany"]["r"], False)
            self.assertEqual(by_name["Germany"]["i"], "DEU")
            self.assertEqual(by_name["Kosovo"]["i"], KOSOVO["iso_code"])
            self.assertIs(by_name["Kosovo"]["r"], False)
            self.assertEqual(by_name["Europe"]["i"], "")
            names = [entry["n"] for entry in countries]
            self.assertEqual(names, sorted(names))

    def test_T1_05_metadata_datenstand_und_lizenz(self) -> None:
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
            self.assertEqual(owid["license"], "CC BY 4.0")
            self.assertEqual(owid["attribution"], "Our World in Data, CC BY 4.0")
            self.assertIn("creativecommons.org/licenses/by/4.0", owid["license_url"])
            serialized = json.dumps(metadata).lower()
            self.assertNotIn("checksum", serialized)
            self.assertNotIn("sha256", serialized)


if __name__ == "__main__":
    unittest.main()
