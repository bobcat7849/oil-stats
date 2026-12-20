"""L1-Build-Tests: --publish-only assembliert nur die Seite und veröffentlicht optional."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from unittest import mock

from support import (
    BUILD_SCRIPT,
    COMTRADE_FIXTURE_DIR,
    OWID_FIXTURE,
    ROOT,
    run_build,
)

from oilstats.config import SITE_DIR

DATA_FILES = (
    "countries.json",
    "production.json",
    "consumption.json",
    "import.json",
    "export.json",
    "metadata.json",
)


def _load_build_data_module() -> ModuleType:
    spec = spec_from_file_location("build_data_script", BUILD_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed_data_dir(out_dir: Path) -> dict[str, bytes]:
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True)
    expected: dict[str, bytes] = {}
    for index, name in enumerate(DATA_FILES):
        payload = f'{{"fixture": {index}, "name": "{name}"}}\n'.encode()
        (data_dir / name).write_bytes(payload)
        expected[name] = payload
    return expected


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


class T8PublishOnlyTests(unittest.TestCase):
    def test_publish_only_01_site_assembliert_daten_unveraendert(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            expected_data = _seed_data_dir(out)

            result = run_build(
                out,
                owid_csv=None,
                comtrade_fixture_dir=None,
                extra_args=["--publish-only"],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            site_files = sorted(path for path in SITE_DIR.rglob("*") if path.is_file())
            self.assertTrue(site_files)
            for source in site_files:
                rel = source.relative_to(SITE_DIR)
                target = out / rel
                self.assertTrue(target.is_file(), f"Site-Datei fehlt: {rel}")
                self.assertEqual(target.read_bytes(), source.read_bytes(), str(rel))
            self.assertTrue((out / "index.html").is_file())
            self.assertTrue(any((out / "lib").iterdir()))
            self.assertTrue(any((out / "scripts").iterdir()))
            self.assertTrue(any((out / "styles").iterdir()))
            self.assertTrue((out / ".nojekyll").is_file())
            for name, payload in expected_data.items():
                self.assertEqual(
                    (out / "data" / name).read_bytes(),
                    payload,
                    f"Daten-Datei verändert: {name}",
                )

    def test_publish_only_02_mit_publish_nur_publish_schritt(self) -> None:
        module = _load_build_data_module()
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            expected_data = _seed_data_dir(out)
            with (
                mock.patch.object(module, "publish_to_gh_pages") as publish_mock,
                mock.patch.object(module, "build_project") as build_mock,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = module.run(
                    ["--out-dir", str(out), "--publish-only", "--publish"]
                )
            self.assertEqual(code, 0)
            build_mock.assert_not_called()
            publish_mock.assert_called_once_with(ROOT, out)
            self.assertTrue((out / "index.html").is_file())
            for name, payload in expected_data.items():
                self.assertEqual((out / "data" / name).read_bytes(), payload)

    def test_publish_only_03_kombination_mit_datenbezug_bricht_ab(self) -> None:
        module = _load_build_data_module()
        cases = (
            ["--owid-csv", str(OWID_FIXTURE)],
            ["--comtrade-fixture-dir", str(COMTRADE_FIXTURE_DIR)],
        )
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            for index, conflict_args in enumerate(cases):
                with self.subTest(flag=conflict_args[0]):
                    out = tmp / f"out_{index}"
                    stderr = io.StringIO()
                    with (
                        mock.patch.object(module, "build_project") as build_mock,
                        mock.patch.object(module, "assemble_site") as assemble_mock,
                        mock.patch.object(module, "publish_to_gh_pages"),
                        contextlib.redirect_stderr(stderr),
                    ):
                        exit_code: int | str | None
                        try:
                            exit_code = module.run(
                                [
                                    "--out-dir",
                                    str(out),
                                    "--publish-only",
                                    *conflict_args,
                                ]
                            )
                        except SystemExit as exc:
                            exit_code = exc.code
                    self.assertNotEqual(exit_code, 0)
                    message = stderr.getvalue()
                    self.assertIn("--publish-only", message)
                    self.assertIn(conflict_args[0], message)
                    build_mock.assert_not_called()
                    assemble_mock.assert_not_called()
                    self.assertFalse(out.exists())

    def test_publish_only_05_site_data_wird_niemals_kopiert(self) -> None:
        # Kollisionsfall: selbst wenn site/data je Datei enthielte, darf der
        # publish-only-Pfad out/data nicht überschreiben (FR-009-Garantie).
        from oilstats import build as build_module

        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            fake_site = tmp / "site"
            (fake_site / "data").mkdir(parents=True)
            (fake_site / "index.html").write_text("<html>fake</html>", encoding="utf-8")
            fake_payload = b'["fake-site"]'
            (fake_site / "data" / "countries.json").write_bytes(fake_payload)
            out = tmp / "out"
            (out / "data").mkdir(parents=True)
            echt_payload = b'["echt"]'
            (out / "data" / "countries.json").write_bytes(echt_payload)

            with mock.patch.object(build_module, "SITE_DIR", fake_site):
                build_module.assemble_site(out)

            self.assertEqual(
                (out / "data" / "countries.json").read_bytes(), echt_payload
            )
            self.assertEqual(
                (out / "index.html").read_text(encoding="utf-8"), "<html>fake</html>"
            )
            self.assertTrue((out / ".nojekyll").is_file())
            self.assertFalse((out / "data" / "production.json").exists())

    def test_publish_only_04_deterministischer_baum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out1 = tmp / "out1"
            out2 = tmp / "out2"
            _seed_data_dir(out1)
            _seed_data_dir(out2)

            result1 = run_build(
                out1,
                owid_csv=None,
                comtrade_fixture_dir=None,
                extra_args=["--publish-only"],
            )
            result2 = run_build(
                out2,
                owid_csv=None,
                comtrade_fixture_dir=None,
                extra_args=["--publish-only"],
            )

            self.assertEqual(result1.returncode, 0, result1.stderr)
            self.assertEqual(result2.returncode, 0, result2.stderr)
            self.assertEqual(_snapshot(out1), _snapshot(out2))


if __name__ == "__main__":
    unittest.main()
