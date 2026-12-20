"""L1 Tests TD-TS: Secrets und Hygiene (C-006, TD-TS-01…04)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from typing import Self
from unittest import mock

from support import COMTRADE_FIXTURE_DIR, OWID_FIXTURE, ROOT

from oilstats.build import build_project
from oilstats.config import load_dotenv

LEGACY_KEY_NAME = "EIA" + "_API_KEY"
REPORTERS = (COMTRADE_FIXTURE_DIR / "reporters.json").read_bytes()


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> bool:
        return False


EXCLUDED_DIRS = {".git", "publish", "node_modules", "__pycache__", ".venv", "docs"}
TEXT_EXTENSIONS = {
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


class TSHygieneTests(unittest.TestCase):
    def test_TS_01_statischer_scan_kein_key_im_repo_keine_eia_referenz(self) -> None:
        key = os.environ.get("COMTRADE_SUBSCRIPTION_KEY")
        hardcoded_pattern = re.compile(
            r"(?:api_key|subscription-key)=['\"]?[A-Za-z0-9]{20,}"
            r"|COMTRADE_SUBSCRIPTION_KEY\s*=\s*['\"]?[A-Za-z0-9.-]{20,}"
        )
        found_env_usage = False
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if any(part in EXCLUDED_DIRS for part in path.parts):
                continue
            if path.name == ".env":
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            self.assertNotIn(
                LEGACY_KEY_NAME,
                text,
                f"verbliebene EIA-Referenz in {path.relative_to(ROOT)}",
            )
            if "COMTRADE_SUBSCRIPTION_KEY" in text:
                found_env_usage = True
            self.assertIsNone(
                hardcoded_pattern.search(text),
                f"hartcodierter API-Key-Verdacht in {path.relative_to(ROOT)}",
            )
            if key:
                self.assertNotIn(
                    key,
                    text,
                    f"COMTRADE_SUBSCRIPTION_KEY in {path.relative_to(ROOT)}",
                )
        self.assertTrue(
            found_env_usage,
            "COMTRADE_SUBSCRIPTION_KEY wird nicht aus der Umgebung gelesen",
        )
        self.assertFalse((ROOT / "oilstats" / "sources" / "eia.py").exists())
        self.assertFalse((ROOT / "tests" / "fixtures" / "eia").exists())
        self.assertFalse((ROOT / "tests" / "test_T6_eia.py").exists())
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
                if key:
                    self.assertNotIn(
                        key.encode("utf-8"),
                        raw,
                        f"Key in {path.relative_to(ROOT)}",
                    )

    def test_TS_02_dotenv_laedt_key_env_hat_vorrang(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            env_file = Path(tmp_name) / ".env"
            env_file.write_text(
                "# Kommentar\n"
                "COMTRADE_SUBSCRIPTION_KEY=from-dotenv\n"
                f"{LEGACY_KEY_NAME}=legacy-from-dotenv\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                os.environ.pop(LEGACY_KEY_NAME, None)
                load_dotenv(env_file)
                self.assertEqual(
                    os.environ.get("COMTRADE_SUBSCRIPTION_KEY"), "from-dotenv"
                )
                self.assertNotIn(LEGACY_KEY_NAME, os.environ)
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ["COMTRADE_SUBSCRIPTION_KEY"] = "from-env"
                load_dotenv(env_file)
                self.assertEqual(
                    os.environ.get("COMTRADE_SUBSCRIPTION_KEY"), "from-env"
                )

    def test_TS_03_fehlende_dotenv_kein_fehler(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            missing = Path(tmp_name) / ".env"
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                load_dotenv(missing)
                self.assertNotIn("COMTRADE_SUBSCRIPTION_KEY", os.environ)

    def test_TS_04_dotenv_key_landet_nie_in_publish(self) -> None:
        key = "dotenvkey123"
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            (tmp / ".env").write_text(
                f"COMTRADE_SUBSCRIPTION_KEY={key}\n{LEGACY_KEY_NAME}=legacyvalue\n",
                encoding="utf-8",
            )
            out = tmp / "out"
            requests_seen: list[object] = []

            def fake_urlopen(request: object, timeout: float = 0) -> _FakeResponse:
                requests_seen.append(request)
                full_url = request.full_url  # pyright: ignore[reportAttributeAccessIssue]
                if urllib.parse.urlparse(full_url).path.endswith(
                    "/files/v1/app/reference/Reporters.json"
                ):
                    return _FakeResponse(REPORTERS)
                query = urllib.parse.parse_qs(urllib.parse.urlparse(full_url).query)
                flow_code = query["flowCode"][0]
                netwgt = 30554440.868 if flow_code == "X" else 12345678.9
                payload = {
                    "elapsedTime": "0.010",
                    "count": 1,
                    "data": [
                        {
                            "refYear": 2020,
                            "period": "2020",
                            "reporterCode": 276,
                            "reporterISO": None,
                            "reporterDesc": None,
                            "partnerCode": 0,
                            "customsCode": "C00",
                            "cmdCode": "2709",
                            "flowCode": flow_code,
                            "classificationCode": "H6",
                            "netWgt": netwgt,
                            "primaryValue": 1000000,
                            "isAggregate": True,
                        }
                    ],
                }
                return _FakeResponse(json.dumps(payload).encode("utf-8"))

            with (
                mock.patch.dict(os.environ, {}, clear=False),
                mock.patch(
                    "oilstats.sources.comtrade.urllib.request.urlopen",
                    side_effect=fake_urlopen,
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                os.environ.pop("COMTRADE_SUBSCRIPTION_KEY", None)
                os.environ.pop(LEGACY_KEY_NAME, None)
                build_project(
                    owid_csv=str(OWID_FIXTURE),
                    out_dir=out,
                    dotenv_path=tmp / ".env",
                )
                self.assertNotIn(LEGACY_KEY_NAME, os.environ)
            self.assertTrue(requests_seen)
            data_requests = [
                request
                for request in requests_seen
                if not urllib.parse.urlparse(
                    request.full_url  # pyright: ignore[reportAttributeAccessIssue]
                ).path.endswith("/files/v1/app/reference/Reporters.json")
            ]
            self.assertTrue(data_requests)
            for request in data_requests:
                headers = {
                    name.lower(): value
                    for name, value in request.header_items()  # pyright: ignore[reportAttributeAccessIssue]
                }
                self.assertEqual(headers.get("ocp-apim-subscription-key"), key)
                self.assertNotIn(
                    key,
                    request.full_url,  # pyright: ignore[reportAttributeAccessIssue]
                )
            self.assertFalse((out / ".env").exists())
            for path in out.rglob("*"):
                if path.is_file():
                    raw = path.read_bytes()
                    self.assertNotIn(key.encode("utf-8"), raw, str(path))
                    self.assertNotIn(LEGACY_KEY_NAME.encode("utf-8"), raw, str(path))


if __name__ == "__main__":
    unittest.main()
