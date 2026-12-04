"""Automated validation matrix (nop, oracle, mutation, and Harbor Docker runner)."""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
import uuid

from .blueprints import CLICK_BLUEPRINTS, FeatureBlueprint


@dataclasses.dataclass
class ValidationResult:
    """Validation outcome for a single generated Harbor task package."""

    task_id: str
    structure_ok: bool
    nop_reward: float | None
    oracle_reward: float | None
    regression_passed: int
    regression_failed: int
    feature_passed_nop: int
    feature_failed_nop: int
    feature_passed_oracle: int
    feature_failed_oracle: int
    mutations_total: int
    mutations_killed: int
    errors: list[str]

    @property
    def passed(self) -> bool:
        return (
            self.structure_ok
            and self.nop_reward == 0.0
            and self.oracle_reward == 1.0
            and self.regression_failed == 0
            and self.mutations_killed == self.mutations_total
            and not self.errors
        )


def _check_structure(task_dir: pathlib.Path) -> tuple[bool, list[str], dict]:
    errors: list[str] = []
    required = [
        task_dir / "instruction.md",
        task_dir / "task.toml",
        task_dir / "environment" / "Dockerfile",
        task_dir / "solution" / "solve.sh",
        task_dir / "solution" / "patch.diff",
        task_dir / "tests" / "test.sh",
        task_dir / "tests" / "fail_to_pass.json",
        task_dir / "tests" / "pass_to_pass.json",
    ]
    for path in required:
        if not path.exists():
            errors.append(f"Missing required file: {path.name}")
    meta: dict = {}
    toml_path = task_dir / "task.toml"
    if toml_path.exists():
        meta = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        base_commit = meta.get("metadata", {}).get("base_commit", "")
        if len(base_commit) != 40:
            errors.append(f"Invalid base_commit in task.toml: {base_commit!r}")
    return (len(errors) == 0), errors, meta


def _run_pytest_target(
    wt_dir: pathlib.Path,
    target: str,
    python_exe: str,
) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(wt_dir / "src")
    proc = subprocess.run(
        [
            python_exe,
            "-m",
            "pytest",
            "-c",
            str(wt_dir / "pyproject.toml"),
            target,
            "-q",
            "--no-header",
        ],
        cwd=str(wt_dir),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode, proc.stdout + "\n" + proc.stderr


def _find_feature_test(task_dir: pathlib.Path) -> pathlib.Path:
    tests = sorted((task_dir / "tests").glob("test_feature_*.py"))
    if not tests:
        raise FileNotFoundError(f"No test_feature_*.py found in {task_dir / 'tests'}")
    return tests[0]


def validate_task_local(
    task_dir: pathlib.Path,
    repo_path: pathlib.Path,
    python_exe: str | None = None,
    run_mutations: bool = True,
    run_full_regression: bool = True,
) -> ValidationResult:
    """Validate a Harbor task package locally in an isolated Git worktree."""
    exe = python_exe or sys.executable
    structure_ok, errors, meta = _check_structure(task_dir)
    task_id = task_dir.name
    if not structure_ok:
        return ValidationResult(
            task_id=task_id,
            structure_ok=False,
            nop_reward=None,
            oracle_reward=None,
            regression_passed=0,
            regression_failed=0,
            feature_passed_nop=0,
            feature_failed_nop=0,
            feature_passed_oracle=0,
            feature_failed_oracle=0,
            mutations_total=0,
            mutations_killed=0,
            errors=errors,
        )

    base_commit = meta["metadata"]["base_commit"]
    feature_test = _find_feature_test(task_dir)
    bp_map: dict[str, FeatureBlueprint] = {bp.task_id: bp for bp in CLICK_BLUEPRINTS}
    bp = bp_map.get(task_id)

    wt_dir = pathlib.Path(tempfile.gettempdir()) / f"harbor_val_{uuid.uuid4().hex[:10]}"
    nop_reward: float | None = None
    oracle_reward: float | None = None
    reg_passed = 0
    reg_failed = 0
    feat_pass_nop = 0
    feat_fail_nop = 0
    feat_pass_oracle = 0
    feat_fail_oracle = 0
    mut_total = 0
    mut_killed = 0

    try:
        subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "add", "--detach", str(wt_dir), base_commit],
            check=True,
            capture_output=True,
            text=True,
        )

        # 1. Baseline (nop) check: feature tests MUST fail
        rc_nop_feat, out_nop_feat = _run_pytest_target(wt_dir, str(feature_test), exe)
        if rc_nop_feat != 0:
            nop_reward = 0.0
            feat_fail_nop = 1
        else:
            nop_reward = 1.0
            feat_pass_nop = 1
            errors.append(f"NOP check failed: feature tests passed without solution!\n{out_nop_feat}")

        # 2. Apply solution/patch.diff (oracle)
        patch_path = task_dir / "solution" / "patch.diff"
        subprocess.run(
            ["git", "-C", str(wt_dir), "apply", str(patch_path)],
            check=True,
            capture_output=True,
            text=True,
        )

        # 3. Oracle feature tests MUST pass
        rc_ora_feat, out_ora_feat = _run_pytest_target(wt_dir, str(feature_test), exe)
        if rc_ora_feat == 0:
            feat_pass_oracle = 1
        else:
            feat_fail_oracle = 1
            errors.append(f"Oracle feature tests failed:\n{out_ora_feat}")

        # 4. Oracle regression tests MUST pass
        if run_full_regression:
            rc_reg, out_reg = _run_pytest_target(wt_dir, "tests", exe)
            if rc_reg == 0:
                reg_passed = 1
            else:
                reg_failed = 1
                errors.append(f"Oracle regression suite failed:\n{out_reg[-1200:]}")
        else:
            reg_passed = 1

        oracle_reward = 1.0 if (rc_ora_feat == 0 and reg_failed == 0) else 0.0

        # 5. Mutation testing on patched worktree
        if run_mutations and bp is not None:
            for mut in bp.mutations:
                mut_total += 1
                target_file = wt_dir / mut.rel_path
                original = target_file.read_text(encoding="utf-8")
                if mut.target not in original:
                    errors.append(f"Mutation target not found for {mut.description}")
                    continue
                target_file.write_text(
                    original.replace(mut.target, mut.replacement, 1),
                    encoding="utf-8",
                )
                rc_mut, _ = _run_pytest_target(wt_dir, str(feature_test), exe)
                if rc_mut != 0:
                    mut_killed += 1
                else:
                    errors.append(f"Mutation survived: {mut.description}")
                target_file.write_text(original, encoding="utf-8")

    except Exception as exc:
        errors.append(f"Validation exception: {exc}")
    finally:
        subprocess.run(
            ["git", "-C", str(repo_path), "worktree", "remove", "--force", str(wt_dir)],
            capture_output=True,
            text=True,
        )
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)

    return ValidationResult(
        task_id=task_id,
        structure_ok=structure_ok,
        nop_reward=nop_reward,
        oracle_reward=oracle_reward,
        regression_passed=reg_passed,
        regression_failed=reg_failed,
        feature_passed_nop=feat_pass_nop,
        feature_failed_nop=feat_fail_nop,
        feature_passed_oracle=feat_pass_oracle,
        feature_failed_oracle=feat_fail_oracle,
        mutations_total=mut_total,
        mutations_killed=mut_killed,
        errors=errors,
    )


def run_harbor_validation(task_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, int]:
    """Run Harbor 0.25.x Docker-based nop and oracle checks."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, int] = {}
    for agent in ("nop", "oracle"):
        agent_out = out_dir / task_dir.name / agent
        proc = subprocess.run(
            [
                "harbor",
                "run",
                "-p",
                str(task_dir),
                "-a",
                agent,
                "-k",
                "1",
                "-o",
                str(agent_out),
                "--no-delete",
                "-y",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        results[agent] = proc.returncode
    return results


def write_validation_report(
    results: list[ValidationResult],
    report_path: pathlib.Path,
) -> None:
    payload = [
        {
            **dataclasses.asdict(r),
            "passed": r.passed,
        }
        for r in results
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
