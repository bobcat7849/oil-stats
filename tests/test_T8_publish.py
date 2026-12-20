"""L1-Integrationstests T8: --publish gegen lokales bare Remote, Verzeichnisgröße."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import (
    COMTRADE_FIXTURE_DIR,
    EIA_FIXTURE_DIR,
    OWID_FIXTURE,
    ROOT,
    clean_env,
)


def _git(
    args: list[str], cwd: Path, *, check: bool = True
) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} fehlgeschlagen: {proc.stderr.decode(errors='replace')}"
        )
    return proc


class T8PublishTests(unittest.TestCase):
    def test_T8_01_publish_synchronisiert_gh_pages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            repo = tmp / "repo"
            bare = tmp / "remote.git"
            repo.mkdir()
            for name in ("scripts", "oilstats", "site"):
                shutil.copytree(ROOT / name, repo / name)
            shutil.copy2(ROOT / ".gitignore", repo / ".gitignore")

            _git(["init", "-q"], repo)
            _git(["config", "user.name", "Test"], repo)
            _git(["config", "user.email", "test@example.invalid"], repo)
            _git(["add", "-A"], repo)
            _git(["commit", "-q", "-m", "initial"], repo)

            _git(["init", "--bare", "-q", str(bare)], tmp)
            _git(["remote", "add", "origin", str(bare)], repo)

            script = repo / "scripts" / "build_data.py"
            result = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--owid-csv",
                    str(OWID_FIXTURE),
                    "--eia-fixture-dir",
                    str(EIA_FIXTURE_DIR),
                    "--comtrade-fixture-dir",
                    str(COMTRADE_FIXTURE_DIR),
                    "--publish",
                ],
                cwd=str(repo),
                text=True,
                capture_output=True,
                env=clean_env(),
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            publish_dir = repo / "publish"
            self.assertTrue(publish_dir.is_dir())

            publish_files = sorted(
                str(path.relative_to(publish_dir)).replace("\\", "/")
                for path in publish_dir.rglob("*")
                if path.is_file()
            )
            tree = _git(
                ["--git-dir", str(bare), "ls-tree", "-r", "--name-only", "gh-pages"],
                tmp,
            ).stdout.decode()
            remote_files = sorted(line for line in tree.splitlines() if line)
            self.assertEqual(remote_files, publish_files)
            self.assertIn(".nojekyll", remote_files)

            for rel in publish_files:
                blob = _git(
                    ["--git-dir", str(bare), "show", f"gh-pages:{rel}"],
                    tmp,
                ).stdout
                self.assertEqual(blob, (publish_dir / rel).read_bytes(), rel)

            # publish/ bleibt auf main ignoriert
            ignore_text = (repo / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("publish/", ignore_text)
            status = _git(["status", "--porcelain"], repo).stdout.decode()
            self.assertNotIn("publish/", status)
            ignored = _git(["check-ignore", "publish"], repo, check=False)
            self.assertEqual(ignored.returncode, 0)

    def test_T8_02_veroeffentlichtes_verzeichnis_unter_100_mb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            out = Path(tmp_name) / "out"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "build_data.py"),
                    "--out-dir",
                    str(out),
                    "--owid-csv",
                    str(OWID_FIXTURE),
                    "--eia-fixture-dir",
                    str(EIA_FIXTURE_DIR),
                    "--comtrade-fixture-dir",
                    str(COMTRADE_FIXTURE_DIR),
                ],
                cwd=str(ROOT),
                text=True,
                capture_output=True,
                env=clean_env(),
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            total = sum(
                path.stat().st_size for path in out.rglob("*") if path.is_file()
            )
            self.assertLess(total, 100 * 1024 * 1024)
            self.assertTrue((out / ".nojekyll").is_file())


if __name__ == "__main__":
    unittest.main()
