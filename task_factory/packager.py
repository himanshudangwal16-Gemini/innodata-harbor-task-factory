"""Harbor 0.25.x task package compiler."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile
import uuid

from .analyzer import RepoAnalysis
from .blueprints import FeatureBlueprint, FileEdit


def _write_lf(path: pathlib.Path, content: str) -> None:
    """Write text using Unix LF line endings for Docker compatibility."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def _apply_edits(work_dir: pathlib.Path, edits: list[FileEdit]) -> None:
    for edit in edits:
        file_path = work_dir / edit.rel_path
        text = file_path.read_text(encoding="utf-8")
        if edit.target not in text:
            raise ValueError(
                f"Target snippet not found in {edit.rel_path}:\n{edit.target[:200]}"
            )
        updated = text.replace(edit.target, edit.replacement, 1)
        _write_lf(file_path, updated)


def _generate_patch_diff(
    repo_path: pathlib.Path,
    base_commit: str,
    edits: list[FileEdit],
) -> str:
    """Apply edits in an isolated temporary git worktree and return unified git diff."""
    wt_dir = pathlib.Path(tempfile.gettempdir()) / f"harbor_wt_{uuid.uuid4().hex[:10]}"
    try:
        subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "add", "--detach", str(wt_dir), base_commit],
            check=True,
            capture_output=True,
            text=True,
        )
        _apply_edits(wt_dir, edits)
        diff_proc = subprocess.run(
            ["git", "-C", str(wt_dir), "diff", "--no-color"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        diff_text = diff_proc.stdout
        if not diff_text.strip():
            raise ValueError("Generated git diff is empty.")
        return diff_text
    finally:
        subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "remove", "--force", str(wt_dir)],
            capture_output=True,
            text=True,
        )
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)


def _collect_feature_test_ids(feature_test_path: pathlib.Path, python_exe: str | None = None) -> list[str]:
    """Extract test node IDs from the generated feature test file via AST."""
    import ast

    tree = ast.parse(feature_test_path.read_text(encoding="utf-8"))
    fname = feature_test_path.name
    ids: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            ids.append(f"{fname}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                    ids.append(f"{fname}::{node.name}::{item.name}")
    return ids


def _render_task_toml(analysis: RepoAnalysis, bp: FeatureBlueprint) -> str:
    return f"""schema_version = "1.4"
artifacts = []

[metadata]
task_id = "{bp.task_id}"
title = "{bp.title}"
repo = "{analysis.repo_url}"
base_commit = "{analysis.base_commit}"
language = "{analysis.language}"
test_runner = "{analysis.test_runner}"
license = "{analysis.license_name}"
category = "{bp.category}"
difficulty = "{bp.difficulty}"

[verifier]
timeout_sec = 600.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 600.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""


def _render_dockerfile(analysis: RepoAnalysis) -> str:
    return f"""FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \\
    git \\
    less \\
    patch \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone {analysis.repo_url} /app \\
    && git checkout {analysis.base_commit}

RUN pip install --no-cache-dir pytest pytest-json-ctrf \\
    && pip install --no-cache-dir -e .
"""


def _render_solve_sh() -> str:
    return """#!/bin/bash
set -euo pipefail

cd /app
git apply /solution/patch.diff
"""


def _render_test_sh(feature_test_filename: str) -> str:
    return f"""#!/bin/bash
set -u

mkdir -p /logs/verifier
cd /app

# 1. Run existing regression test suite
pytest tests -q --no-header
export REGRESSION_EXIT=$?

# 2. Run new feature tests with CTRF report
pytest "/tests/{feature_test_filename}" --ctrf /logs/verifier/ctrf.json -q --no-header
export FEATURE_EXIT=$?

# 3. Compute Harbor reward per specification:
#    - 0.0 if any regression test fails
#    - 1.0 if all feature and regression tests pass
#    - share of passing feature tests otherwise
python3 - << 'PYEOF'
import json
import os
import pathlib

reg_exit = int(os.environ["REGRESSION_EXIT"])
feat_exit = int(os.environ["FEATURE_EXIT"])
ctrf_path = pathlib.Path("/logs/verifier/ctrf.json")
reward_path = pathlib.Path("/logs/verifier/reward.txt")

if reg_exit != 0:
    reward_path.write_text("0.0\\n", encoding="utf-8")
elif feat_exit == 0:
    reward_path.write_text("1.0\\n", encoding="utf-8")
else:
    reward = 0.0
    if ctrf_path.exists():
        try:
            data = json.loads(ctrf_path.read_text(encoding="utf-8"))
            summary = data.get("results", {{}}).get("summary", {{}})
            total = summary.get("tests", 0)
            passed = summary.get("passed", 0)
            if total > 0:
                reward = round(passed / total, 4)
        except Exception:
            reward = 0.0
    reward_path.write_text(f"{{reward}}\\n", encoding="utf-8")
PYEOF
"""


def build_task_package(
    analysis: RepoAnalysis,
    blueprint: FeatureBlueprint,
    out_root: pathlib.Path,
) -> pathlib.Path:
    """Compile a single Harbor 0.25.x task package directory."""
    task_dir = out_root / blueprint.task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)

    env_dir = task_dir / "environment"
    sol_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"
    env_dir.mkdir(parents=True, exist_ok=True)
    sol_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)

    # 1. instruction.md
    _write_lf(task_dir / "instruction.md", blueprint.instruction_md.strip() + "\n")

    # 2. task.toml
    _write_lf(task_dir / "task.toml", _render_task_toml(analysis, blueprint))

    # 3. environment/Dockerfile
    _write_lf(env_dir / "Dockerfile", _render_dockerfile(analysis))

    # 4. solution/patch.diff and solution/solve.sh
    patch_diff = _generate_patch_diff(
        analysis.repo_path, analysis.base_commit, blueprint.edits
    )
    _write_lf(sol_dir / "patch.diff", patch_diff)
    _write_lf(sol_dir / "solve.sh", _render_solve_sh())

    # 5. tests/
    feature_test_path = tests_dir / blueprint.feature_test_filename
    _write_lf(feature_test_path, blueprint.feature_test_code.strip() + "\n")
    _write_lf(tests_dir / "test.sh", _render_test_sh(blueprint.feature_test_filename))

    fail_to_pass = _collect_feature_test_ids(feature_test_path)
    _write_lf(
        tests_dir / "fail_to_pass.json",
        json.dumps(fail_to_pass, indent=2) + "\n",
    )
    _write_lf(
        tests_dir / "pass_to_pass.json",
        json.dumps(analysis.pass_to_pass, indent=2) + "\n",
    )

    return task_dir
