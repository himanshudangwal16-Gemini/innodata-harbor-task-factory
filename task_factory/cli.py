"""Command-line interface for the Harbor Automated Task Factory."""

from __future__ import annotations

import argparse
import pathlib
import sys

from .analyzer import analyze_repository
from .blueprints import CLICK_BLUEPRINTS
from .packager import build_task_package
from .validator import run_harbor_validation, validate_task_local, write_validation_report


def cmd_generate(args: argparse.Namespace) -> int:
    repo_path = pathlib.Path(args.repo).resolve()
    out_dir = pathlib.Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[analyze] Inspecting repository at {repo_path} ...")
    analysis = analyze_repository(repo_path, python_exe=sys.executable)
    print(
        f"[analyze] base_commit={analysis.base_commit} | "
        f"regression_tests={len(analysis.pass_to_pass)} | "
        f"modules={len(analysis.source_modules)}"
    )

    blueprints = CLICK_BLUEPRINTS
    if args.limit is not None:
        blueprints = blueprints[: args.limit]

    for bp in blueprints:
        task_dir = build_task_package(analysis, bp, out_dir)
        print(f"[generate] Built Harbor 0.25.x task package: {task_dir}")

    print(f"[done] Generated {len(blueprints)} task packages in {out_dir}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    repo_path = pathlib.Path(args.repo).resolve()
    tasks_dir = pathlib.Path(args.tasks_dir).resolve()
    task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.toml").exists())
    if not task_dirs:
        print(f"[error] No Harbor task packages found in {tasks_dir}", file=sys.stderr)
        return 1

    results = []
    for task_dir in task_dirs:
        print(f"[validate] Running local matrix for {task_dir.name} ...")
        res = validate_task_local(
            task_dir=task_dir,
            repo_path=repo_path,
            python_exe=sys.executable,
            run_mutations=args.mutate,
            run_full_regression=not args.skip_regression,
        )
        results.append(res)
        status = "PASS" if res.passed else "FAIL"
        print(
            f"  -> {status} | nop={res.nop_reward} | oracle={res.oracle_reward} | "
            f"mutations={res.mutations_killed}/{res.mutations_total}"
        )
        for err in res.errors:
            print(f"     ERROR: {err}", file=sys.stderr)

        if args.harbor:
            harbor_out = tasks_dir.parent / "harbor_runs"
            print(f"[harbor] Running Docker nop/oracle for {task_dir.name} ...")
            h_res = run_harbor_validation(task_dir, harbor_out)
            print(f"  -> harbor exit codes: {h_res}")

    report_path = pathlib.Path(args.report).resolve()
    write_validation_report(results, report_path)
    print(f"[report] Wrote validation report to {report_path}")

    return 0 if all(r.passed for r in results) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="task_factory",
        description="Automated Harbor 0.25.x Task Factory Pipeline",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate Harbor task packages from a repo")
    gen.add_argument("--repo", required=True, help="Path to local Git repository clone")
    gen.add_argument("--out", required=True, help="Output directory for task packages")
    gen.add_argument("--limit", type=int, default=None, help="Optional max tasks to generate")
    gen.set_defaults(func=cmd_generate)

    val = sub.add_parser("validate", help="Validate generated Harbor task packages")
    val.add_argument("--tasks-dir", required=True, help="Directory of task packages")
    val.add_argument("--repo", required=True, help="Path to local Git repository clone")
    val.add_argument("--mutate", action="store_true", help="Run mutation testing")
    val.add_argument("--skip-regression", action="store_true", help="Skip full regression suite")
    val.add_argument("--harbor", action="store_true", help="Also run Harbor Docker nop/oracle")
    val.add_argument(
        "--report",
        default="validation_report.json",
        help="Path to write JSON validation report",
    )
    val.set_defaults(func=cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
