"""L1 Build-Unit-Tests T9: UN Comtrade Import/Export (ADR-006, TD-T9-01…22)."""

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
from typing import Self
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
REPORTERS = (COMTRADE_FIXTURE_DIR / "reporters.json").read_bytes()


def comtrade_row(
    *,
    year: int,
    reporter: int,
    netwgt: float | None,
    flow: str = "X",
    classification: str | None = "H6",
    customs: str = "C00",
    partner: int = 0,
    include_netwgt: bool = True,
    include_classification: bool = True,
    mot_code: int | None = 0,
    include_mot: bool = True,
    partner2_code: int | None = 0,
    is_reported: bool | None = None,
    legacy_estimation_flag: int | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {
        "refYear": year,
        "period": str(year),
        "reporterCode": reporter,
        "reporterISO": None,
        "reporterDesc": None,
        "partnerCode": partner,
        "customsCode": customs,
        "cmdCode": "2709",
        "flowCode": flow,
        "primaryValue": 1000000,
        "isAggregate": True,
    }
    if include_classification:
        row["classificationCode"] = classification
    if include_netwgt:
        row["netWgt"] = netwgt
    if include_mot:
        row["motCode"] = mot_code
    if partner2_code is not None:
        row["partner2Code"] = partner2_code
    if is_reported is not None:
        row["isReported"] = is_reported
    if legacy_estimation_flag is not None:
        row["legacyEstimationFlag"] = legacy_estimation_flag
    return row


def comtrade_page(
    rows: list[dict[str, object]],
    *,
    count: int | None = None,
) -> dict[str, object]:
    return {
        "elapsedTime": "0.010",
        "count": len(rows) if count is None else count,
        "data": rows,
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


def _is_reference_url(url: str) -> bool:
    return urllib.parse.urlparse(url).path.endswith(
        "/files/v1/app/reference/Reporters.json"
    )


def _row_payload(flow_code: str, year: int = 2020) -> dict[str, object]:
    netwgt = 30554440.868 if flow_code == "X" else 12345678.9
    return comtrade_page(
        [comtrade_row(year=year, reporter=276, netwgt=netwgt, flow=flow_code)]
    )


def _flow_payload(flow_code: str, year: int = 2020) -> bytes:
    return json.dumps(_row_payload(flow_code, year)).encode("utf-8")


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


class T9ComtradeBuildTests(unittest.TestCase):
    def test_T9_01_preflight_je_flow_vor_jahresabrufen(self) -> None:
        calls: list[str] = []

        def opener(url: str) -> bytes:
            calls.append(url)
            if _is_reference_url(url):
                return REPORTERS
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            flow_code = query["flowCode"][0]
            return _flow_payload(flow_code, int(query["period"][0]))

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
            data_calls = [url for url in calls if not _is_reference_url(url)]
            reference_calls = [url for url in calls if _is_reference_url(url)]
            self.assertEqual(len(reference_calls), 1)
            by_flow: dict[str, list[str]] = {"M": [], "X": []}
            for url in data_calls:
                parsed = urllib.parse.urlparse(url)
                self.assertEqual(parsed.path, "/data/v1/get/C/A/HS")
                query = urllib.parse.parse_qs(parsed.query)
                self.assertEqual(query.get("partnerCode"), ["0"])
                self.assertEqual(query.get("cmdCode"), ["2709"])
                self.assertNotIn("reporterCode", query)
                self.assertNotIn("subscription-key", query)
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
            self.assertEqual(set(metadata["sources"]), {"owid", "comtrade"})
            comtrade = metadata["sources"]["comtrade"]
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(comtrade["flow_codes"], {"import": "M", "export": "X"})
            self.assertEqual(
                comtrade["revision"], "H6-dominant, neueste je Reporter-Jahr"
            )
            self.assertEqual(
                comtrade["reference_url"],
                "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json",
            )
            self.assertRegex(comtrade["reference_retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(comtrade["retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertNotIn("reporter_code", comtrade)
            self.assertNotIn("kosovo_reporter_code", comtrade)

    def test_T9_02_route_und_parameter_ohne_reportercode(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        calls: list[str] = []

        def opener(url: str) -> bytes:
            calls.append(url)
            if _is_reference_url(url):
                return REPORTERS
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return _flow_payload(query["flowCode"][0], int(query["period"][0]))

        fetch_comtrade(
            countries,
            years=[2020],
            api_key="test-key",
            opener=opener,
        )
        data_calls = [url for url in calls if not _is_reference_url(url)]
        self.assertEqual(len(data_calls), 2)
        for url in calls:
            query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            self.assertNotIn("reporterCode", query)
            self.assertNotIn("subscription-key", query)
        for url in data_calls:
            parsed = urllib.parse.urlparse(url)
            self.assertEqual(parsed.path, "/data/v1/get/C/A/HS")
            query = urllib.parse.parse_qs(parsed.query)
            self.assertEqual(query.get("cmdCode"), ["2709"])
            self.assertEqual(query.get("period"), ["2020"])
            self.assertEqual(query.get("partnerCode"), ["0"])
            self.assertIn(query.get("flowCode"), (["M"], ["X"]))

        requests_seen: list[object] = []

        def fake_urlopen(request: object, timeout: float = 0) -> _FakeResponse:
            requests_seen.append(request)
            full_url = request.full_url  # pyright: ignore[reportAttributeAccessIssue]
            if _is_reference_url(full_url):
                return _FakeResponse(REPORTERS)
            query = urllib.parse.parse_qs(urllib.parse.urlparse(full_url).query)
            return _FakeResponse(_flow_payload(query["flowCode"][0], 2020))

        with mock.patch(
            "oilstats.sources.comtrade.urllib.request.urlopen",
            side_effect=fake_urlopen,
        ):
            fetch_comtrade(countries, years=[2020], api_key="secret-key")
        data_requests = [
            request
            for request in requests_seen
            if not _is_reference_url(
                request.full_url  # pyright: ignore[reportAttributeAccessIssue]
            )
        ]
        self.assertEqual(len(data_requests), 2)
        for request in data_requests:
            headers = {
                key.lower(): value
                for key, value in request.header_items()  # pyright: ignore[reportAttributeAccessIssue]
            }
            self.assertEqual(headers.get("ocp-apim-subscription-key"), "secret-key")
            self.assertNotIn(
                "secret-key",
                request.full_url,  # pyright: ignore[reportAttributeAccessIssue]
            )

    def test_T9_03_preflight_fehler_je_flow(self) -> None:
        for metric, code in FLOWS:
            variants: dict[str, object] = {
                "ohne_netwgt": comtrade_page(
                    [
                        comtrade_row(
                            year=2020,
                            reporter=276,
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
                    self.assertFalse(out.exists())

    def test_T9_04_h6_filter_und_fehlende_revision(self) -> None:
        for metric, code in FLOWS:
            with (
                self.subTest(flow=metric, fall="normal"),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                rows = [
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=1000000.0,
                        flow=code,
                        classification="H6",
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=9000000.0,
                        flow=code,
                        classification="H5",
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
                by_name = {
                    entry["n"]: entry
                    for entry in json.loads(
                        (out / "data" / f"{metric}.json").read_text(encoding="utf-8")
                    )
                }
                self.assertEqual(by_name["Germany"]["v"], [1000.0])

            with (
                self.subTest(flow=metric, fall="ohne_revision"),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                rows = [
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=1000000.0,
                        flow=code,
                        classification=None,
                    )
                ]
                _write_fixture(
                    fixture_dir,
                    comtrade_page(rows),
                    name=f"data-{metric}.json",
                )
                out = tmp / "out"
                result = run_build(out, comtrade_fixture_dir=fixture_dir)
                self.assertNotEqual(result.returncode, 0)
                message = result.stderr
                self.assertIn(f"Flow {metric}", message)
                self.assertIn("2020", message)
                self.assertIn("Klassifikationsrevision", message)
                self.assertIn("curl", message)
                self.assertFalse(out.exists())

            with (
                self.subTest(flow=metric, fall="nur_h5_altjahr"),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                # Live-Befund 2026-12-20: historische Jahre haben legitim nur
                # H5-Zeilen — die neueste vorhandene Revision gewinnt, kein
                # Abbruch.
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                rows = [
                    comtrade_row(
                        year=2020,
                        reporter=4,
                        netwgt=500000.0,
                        flow=code,
                        classification="H5",
                    ),
                ]
                _write_fixture(
                    fixture_dir,
                    comtrade_page(rows),
                    name=f"data-{metric}.json",
                )
                owid_csv = tmp / "owid.csv"
                extra = "Afghanistan,2020,AFG,38000000,0.05,0.05,1.0\n"
                owid_csv.write_text(
                    OWID_FIXTURE.read_text(encoding="utf-8").rstrip("\n")
                    + "\n"
                    + extra,
                    encoding="utf-8",
                )
                out = tmp / "out"
                result = run_build(
                    out,
                    owid_csv=owid_csv,
                    comtrade_fixture_dir=fixture_dir,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                by_name = {
                    entry["n"]: entry
                    for entry in json.loads(
                        (out / "data" / f"{metric}.json").read_text(encoding="utf-8")
                    )
                }
                self.assertEqual(by_name["Afghanistan"]["v"], [500.0])

    def test_T9_05_c00_gesamtzeile_und_regimezeilen(self) -> None:
        with (
            self.subTest(fall="normal"),
            tempfile.TemporaryDirectory() as tmp_name,
        ):
            tmp = Path(tmp_name)
            fixture_dir = _copy_base_fixtures(tmp / "comtrade")
            for metric, code in FLOWS:
                rows = [
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=1000000.0,
                        flow=code,
                        customs="C00",
                        mot_code=0,
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=900000.0,
                        flow=code,
                        customs="C00",
                        mot_code=1000,
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=500000.0,
                        flow=code,
                        customs="C10",
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=250000.0,
                        flow=code,
                        customs="C90",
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
            self.assertEqual(import_by_name["Germany"]["v"], [1000.0])
            self.assertEqual(export_by_name["Germany"]["v"], [1000.0])
            for metric, _code in FLOWS:
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 2 Zeile\(n\) ohne C00-Gesamtzeile",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Zeile\(n\) anderer "
                    r"Transportregime \(motCode\) verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 0 Zeile\(n\) mit fehlendem "
                    "netWgt verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 0 Land-Jahr mit fehlendem "
                    "netWgt übersprungen",
                )

    def test_T9_06_reporters_matching_und_kosovo_abwesend(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            owid_csv = tmp / "owid.csv"
            extra = (
                "Belgium,2020,BEL,11500000,0.1,0.1,1.0\n"
                "Afghanistan,2020,AFG,38000000,0.05,0.05,1.0\n"
            )
            owid_csv.write_text(
                OWID_FIXTURE.read_text(encoding="utf-8").rstrip("\n") + "\n" + extra,
                encoding="utf-8",
            )
            fixture_dir = _copy_base_fixtures(tmp / "comtrade")
            for metric, code in FLOWS:
                de_netwgt = 12345678.9 if code == "M" else 30554440.868
                rows = [
                    comtrade_row(year=2020, reporter=276, netwgt=de_netwgt, flow=code),
                    comtrade_row(year=2020, reporter=56, netwgt=4000000.0, flow=code),
                    comtrade_row(year=2020, reporter=4, netwgt=2000000.0, flow=code),
                    comtrade_row(year=2020, reporter=999, netwgt=1000000.0, flow=code),
                    comtrade_row(
                        year=2019,
                        reporter=276,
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
            result = run_build(
                out,
                owid_csv=owid_csv,
                comtrade_fixture_dir=fixture_dir,
            )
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
            self.assertEqual(import_by_name["Belgium"]["v"], [4000.0])
            self.assertEqual(import_by_name["Afghanistan"]["v"], [2000.0])
            self.assertEqual(export_by_name["Germany"]["v"], [30554.441])
            self.assertEqual(export_by_name["Belgium"]["v"], [4000.0])
            self.assertEqual(export_by_name["Afghanistan"]["v"], [2000.0])
            self.assertNotIn("Kosovo", import_by_name)
            self.assertNotIn("Kosovo", export_by_name)
            self.assertIn("999", result.stdout)
            for metric, _code in FLOWS:
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Reporter-Code",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Zeile\(n\) mit fehlendem "
                    "netWgt verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Land-Jahr mit fehlendem "
                    "netWgt übersprungen",
                )

    def test_T9_06b_reporters_payload_mit_results_huelle(self) -> None:
        # Live-Referenz liefert {"results": [...]} (Orchestrator-Verifikation
        # 2026-12-20), das Basis-Fixture eine flache Liste — beides muss gehen.
        wrapped = json.dumps({"results": json.loads(REPORTERS)}).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_base_fixtures(tmp / "comtrade")
            (fixture_dir / "reporters.json").write_bytes(wrapped)
            out = tmp / "out"
            result = run_build(out, comtrade_fixture_dir=fixture_dir)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Reporters.json fehlerhaft", result.stdout)
            self.assertNotIn("Reporters.json fehlerhaft", result.stderr)

    def test_T9_07_leere_jahresabfrage_je_flow(self) -> None:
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
                    if _is_reference_url(url):
                        return REPORTERS
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    flow_code = query["flowCode"][0]
                    period = int(query["period"][0])
                    if flow_code == target_code and period != 2020:
                        return empty_payload
                    return _flow_payload(flow_code, period)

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

    def test_T9_08_429_backoff_dann_abbruch(self) -> None:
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
                    if _is_reference_url(url):
                        return REPORTERS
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
                    return _flow_payload(flow_code, 2020)

                with self.assertRaises(BuildError) as ctx:
                    fetch_comtrade(
                        countries,
                        years=[2020],
                        api_key="test-key",
                        opener=opener,
                        sleep=sleeps.append,
                    )
                target_calls = []
                for url in calls:
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    if query.get("flowCode") == [code]:
                        target_calls.append(url)
                self.assertEqual(len(target_calls), 3)
                self.assertEqual(sleeps, [1.0, 2.0])
                message = str(ctx.exception)
                self.assertIn("429", message)
                self.assertIn("3", message)
                self.assertIn(f"Flow {metric}", message)
                self.assertIn("2709", message)
                self.assertIn("curl", message)

    def test_T9_08b_timeout_backoff_dann_erfolg_und_abbruch(self) -> None:
        countries = load_owid_from_path(OWID_FIXTURE).countries
        # Variante a: Timeout auf den ersten beiden Zielläufen, Erfolg im
        # dritten — derselbe Backoff wie bei 429 (live verifiziert im siebten
        # Live-Build 2026-12-20: transienter Lese-Timeout).
        for metric, code in FLOWS:
            with self.subTest(flow=metric, variante="erfolg"):
                calls: list[str] = []
                sleeps: list[float] = []
                target_seen: list[int] = []

                def opener_retry(
                    url: str,
                    target_code: str = code,
                    calls_list: list[str] = calls,
                    seen: list[int] = target_seen,
                ) -> bytes:
                    calls_list.append(url)
                    if _is_reference_url(url):
                        return REPORTERS
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    flow_code = query["flowCode"][0]
                    if flow_code == target_code:
                        seen.append(1)
                        if len(seen) < 3:
                            raise TimeoutError("timed out")
                    return _flow_payload(flow_code, 2020)

                out_bytes = fetch_comtrade(
                    countries,
                    years=[2020],
                    api_key="test-key",
                    opener=opener_retry,
                    sleep=sleeps.append,
                )
                self.assertEqual(sleeps, [1.0, 2.0])
                self.assertIsNotNone(out_bytes)

        # Variante b: Timeout auf allen drei Zielläufen → kontrollierter
        # Abbruch (Strukturklasse: transienter Transport, ADR-006-Muster).
        for metric, code in FLOWS:
            with self.subTest(flow=metric, variante="abbruch"):
                calls: list[str] = []
                sleeps: list[float] = []

                def opener_timeout(
                    url: str,
                    target_code: str = code,
                    calls_list: list[str] = calls,
                ) -> bytes:
                    calls_list.append(url)
                    if _is_reference_url(url):
                        return REPORTERS
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    flow_code = query["flowCode"][0]
                    if flow_code == target_code:
                        raise TimeoutError("timed out")
                    return _flow_payload(flow_code, 2020)

                with self.assertRaises(BuildError) as ctx:
                    fetch_comtrade(
                        countries,
                        years=[2020],
                        api_key="test-key",
                        opener=opener_timeout,
                        sleep=sleeps.append,
                    )
                target_calls = []
                for url in calls:
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                    if query.get("flowCode") == [code]:
                        target_calls.append(url)
                self.assertEqual(len(target_calls), 3)
                self.assertEqual(sleeps, [1.0, 2.0])
                message = str(ctx.exception)
                self.assertIn("nicht erreichbar", message)
                self.assertIn("Timeout", message)
                self.assertIn("3", message)
                self.assertIn(f"Flow {metric}", message)
                self.assertIn("curl", message)

    def test_T9_09_fehlender_key_abbruch_ohne_request(self) -> None:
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

    def test_T9_10_kg_zu_t_je_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_base_fixtures(tmp / "comtrade")
            _write_fixture(
                fixture_dir,
                comtrade_page(
                    [
                        comtrade_row(
                            year=2020,
                            reporter=276,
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
                            reporter=276,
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
            self.assertEqual(import_by_name["Germany"]["s"], 2020)
            self.assertEqual(import_by_name["Germany"]["v"], [12345.679])
            self.assertEqual(export_by_name["Germany"]["s"], 2020)
            self.assertEqual(export_by_name["Germany"]["v"], [30554.441])

    def test_T9_12_paginierung_je_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fixture_dir = _copy_base_fixtures(tmp / "comtrade")
            for metric, code in FLOWS:
                de_netwgt = 12345678.9 if code == "M" else 30554440.868
                fr_netwgt = 4000000.0 if code == "M" else 2500000.0
                _write_fixture(
                    fixture_dir,
                    comtrade_page(
                        [
                            comtrade_row(
                                year=2020,
                                reporter=276,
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
                                reporter=251,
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
            self.assertEqual(export_by_name["France"]["v"], [2500.0])

    def test_T9_13_determinismus_byte_identisch(self) -> None:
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

    def test_T9_14_metadata_comtrade_datenstand_und_annahmen(self) -> None:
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
            self.assertRegex(comtrade["reference_retrieved"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(comtrade["route"], "/data/v1/get/C/A/HS")
            self.assertEqual(comtrade["hs_code"], "2709")
            self.assertEqual(comtrade["partner_code"], "0")
            self.assertEqual(comtrade["flow_codes"], {"import": "M", "export": "X"})
            self.assertEqual(
                comtrade["revision"], "H6-dominant, neueste je Reporter-Jahr"
            )
            self.assertEqual(metadata["units"]["import"], "t")
            self.assertEqual(metadata["units"]["export"], "t")

    def test_T9_18_luecke_bei_nur_null_netwgt(self) -> None:
        for metric, code in FLOWS:
            with (
                self.subTest(flow=metric, variante="a_nur_null_netwgt"),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                rows = [
                    # Live-Befund Reporter 231 = Äthiopien, Jahr 2000:
                    # C00-Zeilen je Transportregime plus Spiegel-Schätz-Zeilen
                    # (isReported false, legacyEstimationFlag 6) ohne netWgt.
                    comtrade_row(
                        year=2000,
                        reporter=276,
                        netwgt=None,
                        flow=code,
                        mot_code=0,
                        is_reported=False,
                        legacy_estimation_flag=6,
                    ),
                    comtrade_row(
                        year=2000,
                        reporter=276,
                        netwgt=None,
                        flow=code,
                        mot_code=1000,
                        is_reported=False,
                        legacy_estimation_flag=6,
                    ),
                    comtrade_row(
                        year=2000,
                        reporter=276,
                        netwgt=None,
                        flow=code,
                        mot_code=9900,
                        is_reported=False,
                        legacy_estimation_flag=6,
                    ),
                    comtrade_row(
                        year=1999,
                        reporter=276,
                        netwgt=5000000.0,
                        flow=code,
                    ),
                    comtrade_row(
                        year=2001,
                        reporter=276,
                        netwgt=7000000.0,
                        flow=code,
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
                by_name = {
                    entry["n"]: entry
                    for entry in json.loads(
                        (out / "data" / f"{metric}.json").read_text(encoding="utf-8")
                    )
                }
                self.assertEqual(by_name["Germany"]["s"], 1999)
                self.assertEqual(by_name["Germany"]["v"], [5000.0, None, 7000.0])
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 3 Zeile\(n\) mit fehlendem "
                    "netWgt verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Land-Jahr mit fehlendem "
                    "netWgt übersprungen",
                )

            with (
                self.subTest(flow=metric, variante="b_keine_c00_zeile"),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                rows = [
                    comtrade_row(
                        year=2000,
                        reporter=276,
                        netwgt=1000000.0,
                        flow=code,
                        customs="C10",
                    ),
                    comtrade_row(
                        year=1999,
                        reporter=276,
                        netwgt=5000000.0,
                        flow=code,
                    ),
                    comtrade_row(
                        year=2001,
                        reporter=276,
                        netwgt=7000000.0,
                        flow=code,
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
                by_name = {
                    entry["n"]: entry
                    for entry in json.loads(
                        (out / "data" / f"{metric}.json").read_text(encoding="utf-8")
                    )
                }
                self.assertEqual(by_name["Germany"]["s"], 1999)
                self.assertEqual(by_name["Germany"]["v"], [5000.0, None, 7000.0])
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 0 Zeile\(n\) mit fehlendem "
                    "netWgt verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Land-Jahr mit fehlendem "
                    "netWgt übersprungen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Zeile\(n\) ohne "
                    "C00-Gesamtzeile",
                )

    def test_T9_19_motcode_0_praeferenz(self) -> None:
        for metric, code in FLOWS:
            with (
                self.subTest(flow=metric),
                tempfile.TemporaryDirectory() as tmp_name,
            ):
                tmp = Path(tmp_name)
                fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                expected = 12345.679 if code == "M" else 30554.441
                netwgt_zero = 12345678.9 if code == "M" else 30554440.868
                rows = [
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=netwgt_zero,
                        flow=code,
                        mot_code=0,
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=9000000.0,
                        flow=code,
                        mot_code=1000,
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=7000000.0,
                        flow=code,
                        mot_code=9900,
                    ),
                    comtrade_row(
                        year=2020,
                        reporter=276,
                        netwgt=None,
                        flow=code,
                        mot_code=0,
                        is_reported=False,
                        legacy_estimation_flag=6,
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
                by_name = {
                    entry["n"]: entry
                    for entry in json.loads(
                        (out / "data" / f"{metric}.json").read_text(encoding="utf-8")
                    )
                }
                self.assertEqual(by_name["Germany"]["s"], 2020)
                self.assertEqual(by_name["Germany"]["v"], [expected])
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 1 Zeile\(n\) mit fehlendem "
                    "netWgt verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 2 Zeile\(n\) anderer "
                    r"Transportregime \(motCode\) verworfen",
                )
                self.assertRegex(
                    result.stdout,
                    rf"Comtrade \({metric}\): 0 Land-Jahr mit fehlendem "
                    "netWgt übersprungen",
                )

    def test_T9_20_mehrdeutige_netwgt_zeilen_werden_luecke(self) -> None:
        for metric, code in FLOWS:
            for variante, rows in (
                (
                    "mehrere_motcode_0",
                    [
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=1000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=0,
                        ),
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=2000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=0,
                        ),
                    ],
                ),
                (
                    "mehrere_motcode_0_ohne_partner2_0",
                    [
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=1000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=710,
                        ),
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=2000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=999,
                        ),
                    ],
                ),
                (
                    "identische_motcode_0_zeilen",
                    [
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=1000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=0,
                        ),
                        comtrade_row(
                            year=2020,
                            reporter=276,
                            netwgt=1000000.0,
                            flow=code,
                            mot_code=0,
                            partner2_code=0,
                        ),
                    ],
                ),
            ):
                with (
                    self.subTest(flow=metric, variante=variante),
                    tempfile.TemporaryDirectory() as tmp_name,
                ):
                    tmp = Path(tmp_name)
                    fixture_dir = _copy_base_fixtures(tmp / "comtrade")
                    _write_fixture(
                        fixture_dir,
                        comtrade_page(rows),
                        name=f"data-{metric}.json",
                    )
                    out = tmp / "out"
                    result = run_build(out, comtrade_fixture_dir=fixture_dir)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    by_name = {
                        entry["n"]: entry
                        for entry in json.loads(
                            (out / "data" / f"{metric}.json").read_text(
                                encoding="utf-8"
                            )
                        )
                    }
                    self.assertNotIn("Germany", by_name)
                    self.assertNotIn("mehrdeutige C00-Gesamtzeile", result.stderr)
                    self.assertRegex(
                        result.stdout,
                        rf"Comtrade \({metric}\): 1 Land-Jahr mit mehrdeutigen "
                        "C00-Zeilen übersprungen",
                    )

    def test_T9_21_partner2code_0_praeferenz(self) -> None:
        # Live-Befund Reporter 426 = Lesotho, Jahr 2000, Flow Import:
        # zwei netWgt-tragende motCode-0-C00-Zeilen auf H0 (partner2Code
        # 0 vs. 710 = via Südafrika) mit identischem netWgt.
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            owid_csv = tmp / "owid.csv"
            extra = "Lesotho,2000,LSO,2000000,0.1,0.1,1.0\n"
            owid_csv.write_text(
                OWID_FIXTURE.read_text(encoding="utf-8").rstrip("\n") + "\n" + extra,
                encoding="utf-8",
            )
            out = tmp / "out"
            result = run_build(out, owid_csv=owid_csv)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "import.json").read_text(encoding="utf-8")
                )
            }
            self.assertEqual(import_by_name["Lesotho"]["s"], 2000)
            self.assertEqual(import_by_name["Lesotho"]["v"], [2226.961])
            self.assertRegex(
                result.stdout,
                r"Comtrade \(import\): 1 Zeile\(n\) mit partner2-Zerlegung "
                "verworfen",
            )

    def test_T9_22_luecke_bei_mehrdeutigen_regime_zeilen(self) -> None:
        # Live-Befund Reporter 716 = Simbabwe, Jahr 2001, Flow Import:
        # zwei netWgt-tragende C00-Zeilen auf H1 (motCode 3100/3200,
        # netWgt 5.400,0 / 53,0 kg), keine motCode-0-Gesamtzeile → FR-004-Lücke.
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            owid_csv = tmp / "owid.csv"
            extra = "Zimbabwe,2001,ZWE,15000000,0.1,0.1,1.0\n"
            owid_csv.write_text(
                OWID_FIXTURE.read_text(encoding="utf-8").rstrip("\n") + "\n" + extra,
                encoding="utf-8",
            )
            out = tmp / "out"
            result = run_build(out, owid_csv=owid_csv)
            self.assertEqual(result.returncode, 0, result.stderr)
            import_by_name = {
                entry["n"]: entry
                for entry in json.loads(
                    (out / "data" / "import.json").read_text(encoding="utf-8")
                )
            }
            self.assertNotIn("Zimbabwe", import_by_name)
            self.assertEqual(import_by_name["France"]["v"], [4000.0])
            self.assertEqual(import_by_name["Germany"]["s"], 2010)
            self.assertEqual(import_by_name["Germany"]["v"][-1], 12345.679)
            self.assertRegex(
                result.stdout,
                r"Comtrade \(import\): 2 Land-Jahr mit mehrdeutigen "
                "C00-Zeilen übersprungen",
            )

    def test_T9_23_luecke_spanien_2002_nach_voller_praeferenzkette(self) -> None:
        # Live-Befund Reporter 724 = Spanien, Jahr 2002, Flow Import:
        # drei netWgt-tragende motCode-0-C00-Zeilen auf H2 mit partner2Code
        # 842/170/760 und unterschiedlichem netWgt, keine partner2-0-Zeile.
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            owid_csv = tmp / "owid.csv"
            extra = "Spain,2002,ESP,30000000,0.1,0.1,1.0\n"
            owid_csv.write_text(
                OWID_FIXTURE.read_text(encoding="utf-8").rstrip("\n") + "\n" + extra,
                encoding="utf-8",
            )
            out = tmp / "out"
            result = run_build(out, owid_csv=owid_csv)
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
            self.assertNotIn("Spain", import_by_name)
            self.assertEqual(import_by_name["France"]["v"], [4000.0])
            self.assertEqual(import_by_name["Germany"]["s"], 2010)
            self.assertEqual(import_by_name["Germany"]["v"][0], 10000.0)
            self.assertEqual(import_by_name["Germany"]["v"][-1], 12345.679)
            self.assertEqual(export_by_name["France"]["v"], [2500.0])
            self.assertEqual(export_by_name["Germany"]["s"], 2010)
            self.assertEqual(export_by_name["Germany"]["v"][0], 20000.0)
            self.assertEqual(export_by_name["Germany"]["v"][-1], 30554.441)
            self.assertRegex(
                result.stdout,
                r"Comtrade \(import\): 2 Land-Jahr mit mehrdeutigen "
                "C00-Zeilen übersprungen",
            )
            self.assertRegex(
                result.stdout,
                r"Comtrade \(export\): 0 Land-Jahr mit mehrdeutigen "
                "C00-Zeilen übersprungen",
            )


if __name__ == "__main__":
    unittest.main()
