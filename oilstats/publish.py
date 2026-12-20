"""Veröffentlichung von publish/ in den gh-pages-Zweig (ADR-004)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .errors import BuildError


def _git(
    args: list[str], cwd: Path, *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=False,
    )
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise BuildError(f"git {' '.join(args)} fehlgeschlagen: {detail}")
    return proc


def _git_identity(repo_root: Path) -> tuple[str, str]:
    name = _git(["config", "user.name"], repo_root, check=False).stdout.strip()
    email = _git(["config", "user.email"], repo_root, check=False).stdout.strip()
    return name or "oil-stats build", email or "oil-stats-build@localhost"


def publish_to_gh_pages(repo_root: Path, publish_dir: Path) -> None:
    """Synchronisiert publish/ in den gh-pages-Zweig und pusht (ADR-004)."""
    remote = _git(["config", "--get", "remote.origin.url"], repo_root, check=False)
    remote_url = remote.stdout.strip()
    if remote.returncode != 0 or not remote_url:
        raise BuildError(
            "--publish: im Repo ist kein git-Remote 'origin' konfiguriert."
        )

    name, email = _git_identity(repo_root)
    with tempfile.TemporaryDirectory(prefix="oil-stats-gh-pages-") as tmp_name:
        tmp = Path(tmp_name)
        _git(["init", "-q"], tmp)
        _git(["remote", "add", "origin", remote_url], tmp)
        fetched = _git(["fetch", "-q", "origin", "gh-pages"], tmp, check=False)
        if fetched.returncode == 0:
            _git(["checkout", "-q", "-B", "gh-pages", "FETCH_HEAD"], tmp)
        else:
            _git(["checkout", "-q", "--orphan", "gh-pages"], tmp)

        for entry in tmp.iterdir():
            if entry.name == ".git":
                continue
            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()

        for entry in publish_dir.iterdir():
            target = tmp / entry.name
            if entry.is_dir():
                shutil.copytree(entry, target)
            else:
                shutil.copy2(entry, target)

        _git(["add", "-A"], tmp)
        changed = (
            _git(["diff", "--cached", "--quiet"], tmp, check=False).returncode != 0
        )
        if changed:
            _git(
                [
                    "-c",
                    f"user.name={name}",
                    "-c",
                    f"user.email={email}",
                    "commit",
                    "-q",
                    "-m",
                    "Publish oil-stats",
                ],
                tmp,
            )
        pushed = _git(
            ["push", "-q", "origin", "HEAD:refs/heads/gh-pages"],
            tmp,
            check=False,
        )
        if pushed.returncode != 0:
            detail = (pushed.stderr or pushed.stdout).strip()
            raise BuildError(f"--publish: Push nach gh-pages fehlgeschlagen: {detail}")
