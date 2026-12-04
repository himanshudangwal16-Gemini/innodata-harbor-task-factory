"""Repository analyzer for extracting baseline metadata and test inventories."""

from __future__ import annotations

import dataclasses
import pathlib
import subprocess
import sys


@dataclasses.dataclass(frozen=True)
class RepoAnalysis:
    """Metadata and test inventory extracted from a local Git repository."""

    repo_path: pathlib.Path
    repo_url: str
    repo_name: str
    language: str
    test_runner: str
    license_name: str
    base_commit: str
    pass_to_pass: list[str]
    source_modules: list[str]


def _run_git(repo_path: pathlib.Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_path), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip()


def collect_pytest_node_ids(
    repo_path: pathlib.Path,
    python_exe: str | None = None,
    max_items: int | None = None,
) -> list[str]:
    """Collect existing pytest node IDs from the repository without running tests."""
    exe = python_exe or sys.executable
    proc = subprocess.run(
        [exe, "-m", "pytest", "--collect-only", "-q"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode not in (0, 5):
        raise RuntimeError(
            f"pytest --collect-only failed (exit {proc.returncode}):\n{proc.stderr}\n{proc.stdout}"
        )
    node_ids: list[str] = []
    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line or "::" not in line:
            continue
        if line.startswith(("=", "-", "no tests", "WARNING")):
            continue
        node_ids.append(line)
        if max_items is not None and len(node_ids) >= max_items:
            break
    return node_ids


def analyze_repository(
    repo_path: pathlib.Path,
    python_exe: str | None = None,
    require_clean: bool = True,
) -> RepoAnalysis:
    """Analyze a local Git repository and verify it is at a clean baseline commit."""
    repo_path = repo_path.resolve()
    if not (repo_path / ".git").exists():
        raise ValueError(f"Not a Git repository: {repo_path}")

    if require_clean:
        status = _run_git(repo_path, "status", "--porcelain")
        if status:
            raise ValueError(
                f"Repository working tree is not clean at {repo_path}:\n{status}"
            )

    base_commit = _run_git(repo_path, "rev-parse", "HEAD")
    if len(base_commit) != 40:
        raise ValueError(f"Expected 40-character commit hash, got: {base_commit!r}")

    try:
        repo_url = _run_git(repo_path, "remote", "get-url", "origin")
    except subprocess.CalledProcessError:
        repo_url = "https://github.com/pallets/click"

    repo_name = repo_path.name
    src_dir = repo_path / "src" / "click"
    source_modules = (
        sorted(p.name for p in src_dir.glob("*.py")) if src_dir.exists() else []
    )
    pass_to_pass = collect_pytest_node_ids(repo_path, python_exe=python_exe)

    return RepoAnalysis(
        repo_path=repo_path,
        repo_url=repo_url,
        repo_name=repo_name,
        language="python",
        test_runner="pytest",
        license_name="BSD-3-Clause",
        base_commit=base_commit,
        pass_to_pass=pass_to_pass,
        source_modules=source_modules,
    )
